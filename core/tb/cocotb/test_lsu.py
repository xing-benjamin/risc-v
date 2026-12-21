"""Cocotb unit tests for core/src/lsu.sv."""

from __future__ import annotations

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer

from runner_utils import CORE_MEM_DIR, CORE_SRC_DIR, run_cocotb_test


def pack_mem_pkt(mtype: int, addr: int, length: int, data: int) -> int:
    return ((mtype & 0x7) << 66) | ((addr & 0xFFFFFFFF) << 34) | ((length & 0x3) << 32) | (data & 0xFFFFFFFF)


def unpack_mem_pkt(val: int) -> tuple[int, int, int, int]:
    return ((val >> 66) & 0x7, (val >> 34) & 0xFFFFFFFF, (val >> 32) & 0x3, val & 0xFFFFFFFF)


@cocotb.test()
async def test_lsu_lw_sw(dut) -> None:
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst_n.value = 1
    dut.ex_vld.value = 0
    dut.ex_is_load.value = 0
    dut.ex_is_store.value = 0
    dut.ex_mem_size.value = 2
    dut.ex_addr.value = 0
    dut.ex_store_data.value = 0
    dut.mem_vld.value = 0
    dut.mem_is_load.value = 0
    dut.mem_size.value = 2
    dut.mem_load_unsigned.value = 0
    dut.dmem_req_rdy.value = 1
    dut.dmem_rsp_vld.value = 0
    dut.dmem_rsp.value = 0
    await Timer(1, unit="ns")
    assert int(dut.dmem_req_vld.value) == 0

    # Word store request
    dut.ex_vld.value = 1
    dut.ex_is_store.value = 1
    dut.ex_addr.value = 0x100
    dut.ex_store_data.value = 0xDEADBEEF
    await Timer(1, unit="ns")
    assert int(dut.dmem_req_vld.value) == 1
    assert unpack_mem_pkt(int(dut.dmem_req.value)) == (1, 0x100, 0, 0xDEADBEEF)

    # Word load request + response
    dut.ex_is_store.value = 0
    dut.ex_is_load.value = 1
    dut.ex_addr.value = 0x104
    dut.mem_vld.value = 1
    dut.mem_is_load.value = 1
    dut.dmem_rsp_vld.value = 1
    dut.dmem_rsp.value = pack_mem_pkt(0, 0x100, 0, 0xCAFEBABE)
    await Timer(1, unit="ns")
    assert int(dut.dmem_req_vld.value) == 1
    assert unpack_mem_pkt(int(dut.dmem_req.value))[:3] == (0, 0x104, 0)
    assert int(dut.load_data.value) == 0xCAFEBABE
    assert int(dut.lsu_mem_stall.value) == 0
    assert int(dut.lsu_ex_stall.value) == 0


@cocotb.test()
async def test_lsu_subword_extend_and_len(dut) -> None:
    dut.rst_n.value = 1
    dut.ex_vld.value = 1
    dut.ex_is_load.value = 0
    dut.ex_is_store.value = 1
    dut.ex_addr.value = 0x201
    dut.ex_store_data.value = 0xAB
    dut.dmem_req_rdy.value = 1
    dut.dmem_rsp_vld.value = 1
    dut.mem_vld.value = 1
    dut.mem_is_load.value = 1

    # SB -> len=1, LB/LBU
    dut.ex_mem_size.value = 0
    dut.mem_size.value = 0
    dut.dmem_rsp.value = pack_mem_pkt(0, 0x201, 1, 0x85)
    dut.mem_load_unsigned.value = 0
    await Timer(1, unit="ns")
    assert unpack_mem_pkt(int(dut.dmem_req.value))[2] == 1
    assert int(dut.load_data.value) == 0xFFFFFF85
    dut.mem_load_unsigned.value = 1
    await Timer(1, unit="ns")
    assert int(dut.load_data.value) == 0x00000085

    # SH -> len=2, LH/LHU
    dut.ex_mem_size.value = 1
    dut.mem_size.value = 1
    dut.dmem_rsp.value = pack_mem_pkt(0, 0x202, 2, 0x8001)
    dut.mem_load_unsigned.value = 0
    await Timer(1, unit="ns")
    assert unpack_mem_pkt(int(dut.dmem_req.value))[2] == 2
    assert int(dut.load_data.value) == 0xFFFF8001
    dut.mem_load_unsigned.value = 1
    await Timer(1, unit="ns")
    assert int(dut.load_data.value) == 0x00008001


@cocotb.test()
async def test_lsu_handshaking_stalls(dut) -> None:
    dut.rst_n.value = 1
    dut.ex_vld.value = 1
    dut.ex_is_load.value = 1
    dut.ex_is_store.value = 0
    dut.ex_mem_size.value = 2
    dut.mem_vld.value = 1
    dut.mem_is_load.value = 1

    # MEM waiting on dmem_rsp_vld blocks EX req launch
    dut.dmem_rsp_vld.value = 0
    dut.dmem_req_rdy.value = 1
    await Timer(1, unit="ns")
    assert int(dut.lsu_mem_stall.value) == 1
    assert int(dut.lsu_ex_stall.value) == 1
    assert int(dut.dmem_req_vld.value) == 0

    # MEM rsp arrives while EX req is backpressured -> only EX stalls
    dut.dmem_rsp_vld.value = 1
    dut.dmem_req_rdy.value = 0
    await Timer(1, unit="ns")
    assert int(dut.lsu_mem_stall.value) == 0
    assert int(dut.lsu_ex_stall.value) == 1
    assert int(dut.dmem_req_vld.value) == 1


def test_lsu() -> None:
    run_cocotb_test(
        sources=[
            CORE_SRC_DIR / "core_types_pkg.sv",
            CORE_MEM_DIR / "memory_types_pkg.sv",
            CORE_SRC_DIR / "lsu.sv",
        ],
        toplevel="lsu",
        test_module="test_lsu",
        build_name="lsu",
    )
