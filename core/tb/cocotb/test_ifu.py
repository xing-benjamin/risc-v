"""Cocotb unit tests for core/src/ifu.sv."""

from __future__ import annotations

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

from runner_utils import CORE_MEM_DIR, CORE_SRC_DIR, run_cocotb_test


def pack_mem_pkt(mtype: int, addr: int, length: int, data: int) -> int:
    return ((mtype & 0x7) << 66) | ((addr & 0xFFFFFFFF) << 34) | ((length & 0x3) << 32) | (data & 0xFFFFFFFF)


@cocotb.test()
async def test_ifu_sequential_stall_redirect(dut) -> None:
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst_n.value = 0
    dut.stall.value = 0
    dut.redirect_vld.value = 0
    dut.redirect_pc.value = 0
    dut.imem_req_rdy.value = 1
    dut.imem_rsp_vld.value = 0
    dut.imem_rsp.value = 0
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)

    def imem_data(addr: int) -> int:
        return 0xA0000000 | (addr & 0xFFFF)

    async def imem_model() -> None:
        while True:
            await RisingEdge(dut.clk)
            if int(dut.rst_n.value) == 0:
                dut.imem_rsp_vld.value = 0
                continue
            if int(dut.imem_req_vld.value) and int(dut.imem_req_rdy.value):
                addr = (int(dut.imem_req.value) >> 34) & 0xFFFFFFFF
                dut.imem_rsp_vld.value = 1
                dut.imem_rsp.value = pack_mem_pkt(0, addr, 0, imem_data(addr))
            else:
                dut.imem_rsp_vld.value = 0

    cocotb.start_soon(imem_model())
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1

    seen = []
    # Cycle map (0 = first active cycle issuing PC=0x0)
    for cyc in range(10):
        await FallingEdge(dut.clk)
        dut.stall.value = 1 if cyc in (3, 4) else 0
        if cyc == 7:
            dut.redirect_vld.value = 1
            dut.redirect_pc.value = 0x40
        else:
            dut.redirect_vld.value = 0
        await Timer(1, unit="ns")
        if int(dut.if_vld.value) and not int(dut.stall.value):
            seen.append((int(dut.if_pc.value), int(dut.if_instr.value)))
        await RisingEdge(dut.clk)

    assert seen == [
        (0x00, imem_data(0x00)),
        (0x04, imem_data(0x04)),
        (0x08, imem_data(0x08)),
        (0x0C, imem_data(0x0C)),
        (0x10, imem_data(0x10)),
        (0x40, imem_data(0x40)),
    ], f"unexpected fetch trace: {[(hex(p), hex(i)) for p, i in seen]}"


@cocotb.test()
async def test_ifu_variable_latency_and_redirect(dut) -> None:
    import random

    rng = random.Random(7)
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst_n.value = 0
    dut.stall.value = 0
    dut.redirect_vld.value = 0
    dut.redirect_pc.value = 0
    dut.imem_req_rdy.value = 1
    dut.imem_rsp_vld.value = 0
    dut.imem_rsp.value = 0
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)

    def imem_data(addr: int) -> int:
        return 0xB0000000 | (addr & 0xFFFF)

    pending = []
    cyc = 0

    async def var_imem() -> None:
        nonlocal cyc
        while True:
            await RisingEdge(dut.clk)
            cyc += 1
            if int(dut.rst_n.value) == 0:
                pending.clear()
                dut.imem_rsp_vld.value = 0
                dut.imem_req_rdy.value = 1
                continue
            if int(dut.imem_req_vld.value) and int(dut.imem_req_rdy.value):
                addr = (int(dut.imem_req.value) >> 34) & 0xFFFFFFFF
                pending.append((cyc + rng.randint(1, 3) - 1, addr))
            idx = next((i for i, (d, _) in enumerate(pending) if d <= cyc), None)
            if idx is not None:
                _, addr = pending.pop(idx)
                dut.imem_rsp_vld.value = 1
                dut.imem_rsp.value = pack_mem_pkt(0, addr, 0, imem_data(addr))
            else:
                dut.imem_rsp_vld.value = 0
            dut.imem_req_rdy.value = 1 if rng.random() < 0.6 else 0

    cocotb.start_soon(var_imem())
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1

    seen = []
    redirected = False
    for step in range(40):
        await FallingEdge(dut.clk)
        dut.stall.value = 1 if step in (6, 7, 15) else 0
        # Trigger a redirect once mid-flight while waiting on a response
        if not redirected and step >= 10 and int(dut.imem_rsp_vld.value) == 0:
            dut.redirect_vld.value = 1
            dut.redirect_pc.value = 0x80
            redirected = True
        else:
            dut.redirect_vld.value = 0
        await Timer(1, unit="ns")
        if int(dut.if_vld.value) and not int(dut.stall.value):
            pc = int(dut.if_pc.value)
            ins = int(dut.if_instr.value)
            assert ins == imem_data(pc), f"mismatch pc={pc:#x} ins={ins:#x}"
            seen.append(pc)
        await RisingEdge(dut.clk)

    assert redirected
    assert 0x80 in seen and 0x84 in seen, f"redirect target missing: {[hex(p) for p in seen]}"
    idx80 = seen.index(0x80)
    pre = seen[:idx80]
    post = seen[idx80:]
    assert pre == [i * 4 for i in range(len(pre))], f"bad pre-redirect PCs: {pre}"
    assert post == [0x80 + i * 4 for i in range(len(post))], f"bad post-redirect PCs: {post}"


def test_ifu() -> None:
    run_cocotb_test(
        sources=[
            CORE_SRC_DIR / "core_types_pkg.sv",
            CORE_MEM_DIR / "memory_types_pkg.sv",
            CORE_SRC_DIR / "ifu.sv",
        ],
        toplevel="ifu",
        test_module="test_ifu",
        build_name="ifu",
    )
