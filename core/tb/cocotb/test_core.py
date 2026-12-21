"""Cocotb integration tests for the rewritten RV32I core."""

from __future__ import annotations

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

import rv32i_asm as asm
from runner_utils import CORE_MEM_DIR, CORE_SRC_DIR, run_cocotb_test

MASK32 = 0xFFFFFFFF


def pack_mem_pkt(mtype: int, addr: int, length: int, data: int) -> int:
    return ((mtype & 0x7) << 66) | ((addr & MASK32) << 34) | ((length & 0x3) << 32) | (data & MASK32)


def unpack_mem_pkt(val: int) -> tuple[int, int, int, int]:
    return ((val >> 66) & 0x7, (val >> 34) & MASK32, (val >> 32) & 0x3, val & MASK32)


class MemoryPort:
    """Word-addressed memory model matching memory_model.sv byte-shift semantics."""

    def __init__(self, words: dict[int, int] | None = None, min_lat: int = 1, max_lat: int = 1,
                 rdy_prob: float = 1.0, seed: int = 0):
        self.mem: dict[int, int] = dict(words or {})
        self.min_lat = min_lat
        self.max_lat = max_lat
        self.rdy_prob = rdy_prob
        self.rng = random.Random(seed)
        self.pending: list[tuple[int, int]] = []  # (due_cycle, rsp_pkt)

    def _access(self, mtype: int, addr: int, length: int, data: int) -> int | None:
        waddr = addr & ~3
        off = addr & 3
        mask_map = {0: 0xFFFFFFFF, 1: 0xFF, 2: 0xFFFF}
        bmask = mask_map[length]
        word = self.mem.get(waddr, 0)
        if mtype == 0:  # READ
            rd = (word >> (8 * off)) & bmask
            return pack_mem_pkt(0, addr, length, rd)
        # WRITE
        shifted_mask = (bmask << (8 * off)) & MASK32
        shifted_data = (data << (8 * off)) & MASK32
        self.mem[waddr] = (word & ~shifted_mask) | (shifted_data & shifted_mask)
        return None

    async def run(self, dut, prefix: str) -> None:
        req_vld = getattr(dut, f"{prefix}_req_vld")
        req_rdy = getattr(dut, f"{prefix}_req_rdy")
        req = getattr(dut, f"{prefix}_req")
        rsp_vld = getattr(dut, f"{prefix}_rsp_vld")
        rsp_rdy = getattr(dut, f"{prefix}_rsp_rdy")
        rsp = getattr(dut, f"{prefix}_rsp")
        cyc = 0
        rsp_vld.value = 0
        rsp.value = 0
        req_rdy.value = 1

        while True:
            await RisingEdge(dut.clk)
            cyc += 1
            if int(dut.rst_n.value) == 0:
                self.pending.clear()
                rsp_vld.value = 0
                req_rdy.value = 1
                continue

            if int(req_vld.value) and int(req_rdy.value):
                mtype, addr, length, data = unpack_mem_pkt(int(req.value))
                pkt = self._access(mtype, addr, length, data)
                if pkt is not None:
                    lat = self.rng.randint(self.min_lat, self.max_lat)
                    self.pending.append((cyc + lat - 1, pkt))

            ready_idx = next((i for i, (due, _) in enumerate(self.pending) if due <= cyc), None)
            if ready_idx is not None:
                _, pkt = self.pending.pop(ready_idx)
                rsp_vld.value = 1
                rsp.value = pkt
            else:
                rsp_vld.value = 0

            req_rdy.value = 1 if self.rng.random() < self.rdy_prob else 0


async def run_program(dut, prog: list[int], dmem_init: dict[int, int] | None = None,
                      cycles: int = 80,
                      imem_cfg: dict | None = None,
                      dmem_cfg: dict | None = None) -> tuple[dict[int, int], dict[int, int]]:
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    imem_words = {i * 4: ins for i, ins in enumerate(prog)}
    imem = MemoryPort(imem_words, **(imem_cfg or {}))
    dmem = MemoryPort(dmem_init, **(dmem_cfg or {}))
    cocotb.start_soon(imem.run(dut, "imem"))
    cocotb.start_soon(dmem.run(dut, "dmem"))

    dut.rst_n.value = 0
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1

    regs = {i: 0 for i in range(32)}
    for _ in range(cycles):
        await FallingEdge(dut.clk)
        await Timer(1, unit="ns")
        if int(dut.retire_vld.value) and int(dut.retire_rd_wr_en.value):
            rd = int(dut.retire_rd.value)
            if rd != 0:
                regs[rd] = int(dut.retire_data.value)
        await RisingEdge(dut.clk)
    return regs, dmem.mem


@cocotb.test()
async def test_core_alu_and_forwarding(dut) -> None:
    prog = [
        asm.ADDI(1, 0, 10),
        asm.ADDI(2, 1, -3),       # EX->EX fwd, negative ADDI imm -> 7
        asm.ADD(3, 1, 2),         # MEM->EX & EX->EX fwd -> 17
        asm.SUB(4, 3, 1),         # EX->EX & WB->ID fwd -> 7
        asm.LUI(5, 0x12345),      # 0x12345000
        asm.AUIPC(6, 1),          # PC=0x14 -> 0x1014
        asm.SLTI(7, 2, -1),       # negative SLTI imm (bit 30=1) -> 0
        asm.SRAI(8, 2, 1),        # 7 >> 1 = 3
        asm.SLLI(9, 2, 2),        # 7 << 2 = 28
        asm.ADDI(0, 1, 55),       # x0 must remain 0
        asm.HALT,
    ]
    regs, _ = await run_program(dut, prog, cycles=40)
    assert regs[0] == 0
    assert regs[1] == 10
    assert regs[2] == 7
    assert regs[3] == 17
    assert regs[4] == 7
    assert regs[5] == 0x12345000
    assert regs[6] == 0x1014
    assert regs[7] == 0
    assert regs[8] == 3
    assert regs[9] == 28


@cocotb.test()
async def test_core_load_use_and_memory(dut) -> None:
    prog = [
        asm.ADDI(1, 0, 0x100),
        asm.ADDI(2, 0, 0x55),
        asm.SW(2, 1, 0),
        asm.LW(3, 1, 0),          # 0x55
        asm.ADDI(4, 3, 1),        # immediate load-use hazard -> 0x56
        asm.SW(4, 1, 4),          # store forwarded result
        asm.LW(5, 1, 4),
        asm.SW(5, 1, 8),          # immediate load-use into store data -> 0x56
        asm.HALT,
    ]
    regs, mem = await run_program(dut, prog, cycles=50)
    assert regs[3] == 0x55
    assert regs[4] == 0x56
    assert regs[5] == 0x56
    assert mem[0x100] == 0x55
    assert mem[0x104] == 0x56
    assert mem[0x108] == 0x56


@cocotb.test()
async def test_core_branches_and_jumps(dut) -> None:
    prog = [
        asm.ADDI(1, 0, -2),
        asm.ADDI(2, 0, 3),
        asm.BEQ(1, 2, 8),         # not taken
        asm.ADDI(10, 0, 1),
        asm.BNE(1, 2, 8),         # taken -> skip next
        asm.ADDI(10, 0, 99),
        asm.BLT(1, 2, 8),         # taken (-2 < 3 signed)
        asm.ADDI(10, 0, 99),
        asm.BGE(1, 2, 8),         # not taken
        asm.ADDI(11, 0, 1),
        asm.BLTU(1, 2, 8),        # not taken (0xFFFFFFFE > 3 unsigned)
        asm.ADDI(12, 0, 1),
        asm.BGEU(1, 2, 8),        # taken
        asm.ADDI(12, 0, 99),
        asm.JAL(13, 8),           # PC=0x38 -> link=0x3C, jump 0x40
        asm.ADDI(10, 0, 99),
        asm.ADDI(14, 0, 0x4D),    # odd target to test JALR bit-0 clearing
        asm.JALR(15, 14, 0),      # PC=0x44 -> link=0x48, jump 0x4C
        asm.ADDI(10, 0, 99),
        asm.ADDI(16, 0, 42),      # PC=0x4C
        asm.HALT,
    ]
    regs, _ = await run_program(dut, prog, cycles=60)
    assert regs[10] == 1
    assert regs[11] == 1
    assert regs[12] == 1
    assert regs[13] == 0x3C
    assert regs[15] == 0x48
    assert regs[16] == 42


@cocotb.test()
async def test_core_sum_loop(dut) -> None:
    prog = [
        asm.ADDI(1, 0, 10),       # n = 10
        asm.ADDI(2, 0, 0),        # acc = 0
        asm.ADD(2, 2, 1),         # loop (0x08): acc += n
        asm.ADDI(1, 1, -1),       # n -= 1
        asm.BNE(1, 0, -8),        # if n != 0 goto 0x08
        asm.SW(2, 0, 0x200),      # mem[0x200] = 55
        asm.HALT,
    ]
    regs, mem = await run_program(dut, prog, cycles=120)
    assert regs[2] == 55
    assert mem[0x200] == 55


@cocotb.test()
async def test_core_subword_loads_stores(dut) -> None:
    init = {0x100: 0x00000000}
    prog = [
        asm.ADDI(1, 0, 0x100),
        asm.ADDI(2, 0, -0x7B),    # 0xFFFFFF85
        asm.SB(2, 1, 0),          # byte 0 = 0x85
        asm.ADDI(3, 0, 0x7F),
        asm.SB(3, 1, 1),          # byte 1 = 0x7F
        asm.LUI(4, 0x00008),
        asm.ADDI(4, 4, 0x012),    # 0x8012
        asm.SH(4, 1, 2),          # half 1 = 0x8012
        asm.LB(5, 1, 0),          # sign-ext 0xFFFFFF85
        asm.LBU(6, 1, 0),         # zero-ext 0x00000085
        asm.LB(7, 1, 1),          # sign-ext 0x0000007F
        asm.LH(8, 1, 2),          # sign-ext 0xFFFF8012
        asm.LHU(9, 1, 2),         # zero-ext 0x00008012
        asm.LW(10, 1, 0),         # 0x80127F85
        asm.HALT,
    ]
    regs, mem = await run_program(dut, prog, dmem_init=init, cycles=60)
    assert mem[0x100] == 0x80127F85
    assert regs[5] == 0xFFFFFF85
    assert regs[6] == 0x00000085
    assert regs[7] == 0x0000007F
    assert regs[8] == 0xFFFF8012
    assert regs[9] == 0x00008012
    assert regs[10] == 0x80127F85


@cocotb.test()
async def test_core_variable_imem(dut) -> None:
    prog = [
        asm.ADDI(1, 0, 8),
        asm.ADDI(2, 0, 0),
        asm.ADD(2, 2, 1),
        asm.ADDI(1, 1, -1),
        asm.BNE(1, 0, -8),
        asm.SW(2, 0, 0x200),
        asm.HALT,
    ]
    regs, mem = await run_program(
        dut, prog, cycles=300,
        imem_cfg={"min_lat": 1, "max_lat": 3, "rdy_prob": 0.6, "seed": 11},
    )
    assert regs[2] == 36
    assert mem[0x200] == 36


@cocotb.test()
async def test_core_variable_imem_and_dmem(dut) -> None:
    prog = [
        asm.ADDI(1, 0, 0x100),
        asm.ADDI(2, 0, 5),        # loop counter
        asm.ADDI(3, 0, 0),        # accumulator
        asm.SW(2, 1, 0),          # loop (0x0C): store counter
        asm.LW(4, 1, 0),          # immediate back-to-back load
        asm.ADD(3, 3, 4),         # load-use add
        asm.SW(3, 1, 4),          # store running sum
        asm.LW(5, 1, 4),          # read back running sum
        asm.ADDI(2, 2, -1),
        asm.BNE(2, 0, -24),       # branch to 0x0C
        asm.SW(5, 1, 8),          # final sum = 15
        asm.HALT,
    ]
    regs, mem = await run_program(
        dut, prog, cycles=600,
        imem_cfg={"min_lat": 1, "max_lat": 3, "rdy_prob": 0.65, "seed": 21},
        dmem_cfg={"min_lat": 1, "max_lat": 4, "rdy_prob": 0.55, "seed": 37},
    )
    assert regs[3] == 15
    assert regs[5] == 15
    assert mem[0x104] == 15
    assert mem[0x108] == 15


def test_core() -> None:
    run_cocotb_test(
        sources=[
            CORE_SRC_DIR / "riscv_pkg.sv",
            CORE_SRC_DIR / "core_types_pkg.sv",
            CORE_MEM_DIR / "memory_types_pkg.sv",
            CORE_SRC_DIR / "alu.sv",
            CORE_SRC_DIR / "bru.sv",
            CORE_SRC_DIR / "exu.sv",
            CORE_SRC_DIR / "decoder.sv",
            CORE_SRC_DIR / "regfile.sv",
            CORE_SRC_DIR / "ifu.sv",
            CORE_SRC_DIR / "lsu.sv",
            CORE_SRC_DIR / "wbu.sv",
            CORE_SRC_DIR / "pipeline_ctrl.sv",
            CORE_SRC_DIR / "core.sv",
        ],
        toplevel="core",
        test_module="test_core",
        build_name="core",
        use_design_lib=True,
    )
