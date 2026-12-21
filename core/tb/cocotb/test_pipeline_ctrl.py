"""Cocotb unit tests for core/src/pipeline_ctrl.sv."""

from __future__ import annotations

import cocotb
from cocotb.triggers import Timer

from runner_utils import CORE_SRC_DIR, run_cocotb_test


def clear_inputs(dut) -> None:
    for sig in (
        "id_vld", "id_rs1", "id_rs2", "id_rs1_vld", "id_rs2_vld",
        "ex_vld", "ex_rs1", "ex_rs2", "ex_rs1_vld", "ex_rs2_vld",
        "ex_rd", "ex_is_load", "ex_redirect_vld",
        "mem_vld", "mem_rd", "mem_rd_wr_en", "mem_is_load",
        "wb_vld", "wb_rd", "wb_rd_wr_en",
        "ifu_stall", "lsu_mem_stall", "lsu_ex_stall",
    ):
        getattr(dut, sig).value = 0


@cocotb.test()
async def test_pipeline_ctrl_hazards(dut) -> None:
    # Forwarding priority: MEM beats WB
    clear_inputs(dut)
    dut.ex_vld.value = 1
    dut.ex_rs1_vld.value = 1
    dut.ex_rs1.value = 5
    dut.mem_vld.value = 1
    dut.mem_rd_wr_en.value = 1
    dut.mem_rd.value = 5
    dut.wb_vld.value = 1
    dut.wb_rd_wr_en.value = 1
    dut.wb_rd.value = 5
    await Timer(1, unit="ns")
    assert int(dut.fwd_a_sel.value) == 1  # FWD_MEM

    # MEM invalid -> fall back to WB
    dut.mem_vld.value = 0
    await Timer(1, unit="ns")
    assert int(dut.fwd_a_sel.value) == 2  # FWD_WB

    # x0 must never be forwarded
    dut.ex_rs1.value = 0
    dut.wb_rd.value = 0
    await Timer(1, unit="ns")
    assert int(dut.fwd_a_sel.value) == 0  # FWD_NONE

    # Load-use stall
    clear_inputs(dut)
    dut.id_vld.value = 1
    dut.id_rs2_vld.value = 1
    dut.id_rs2.value = 7
    dut.ex_vld.value = 1
    dut.ex_is_load.value = 1
    dut.ex_rd.value = 7
    await Timer(1, unit="ns")
    assert int(dut.stall_if.value) == 1
    assert int(dut.stall_if_id.value) == 1
    assert int(dut.flush_id_ex.value) == 1
    assert int(dut.flush_if_id.value) == 0

    # Branch redirect overrides load-use stall
    dut.ex_redirect_vld.value = 1
    await Timer(1, unit="ns")
    assert int(dut.ifu_redirect_vld.value) == 1
    assert int(dut.flush_if_id.value) == 1
    assert int(dut.flush_id_ex.value) == 1
    assert int(dut.stall_if_id.value) == 0

    # LSU MEM stall blocks redirect and flushes MEM/WB to avoid duplicate retire
    dut.lsu_mem_stall.value = 1
    await Timer(1, unit="ns")
    assert int(dut.ifu_redirect_vld.value) == 0
    assert int(dut.stall_ex_mem.value) == 1
    assert int(dut.stall_id_ex.value) == 1
    assert int(dut.stall_if_id.value) == 1
    assert int(dut.flush_ex_mem.value) == 0
    assert int(dut.flush_mem_wb.value) == 1

    # LSU EX-only stall lets MEM drain while flushing EX/MEM and holding EX
    dut.lsu_mem_stall.value = 0
    dut.lsu_ex_stall.value = 1
    await Timer(1, unit="ns")
    assert int(dut.ifu_redirect_vld.value) == 0
    assert int(dut.stall_ex_mem.value) == 0
    assert int(dut.flush_mem_wb.value) == 0
    assert int(dut.flush_ex_mem.value) == 1
    assert int(dut.stall_id_ex.value) == 1


def test_pipeline_ctrl() -> None:
    run_cocotb_test(
        sources=[
            CORE_SRC_DIR / "core_types_pkg.sv",
            CORE_SRC_DIR / "pipeline_ctrl.sv",
        ],
        toplevel="pipeline_ctrl",
        test_module="test_pipeline_ctrl",
        build_name="pipeline_ctrl",
    )
