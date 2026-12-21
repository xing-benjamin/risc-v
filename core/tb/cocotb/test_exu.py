"""Cocotb unit tests for core/src/exu.sv."""

from __future__ import annotations

import cocotb
from cocotb.triggers import Timer

from runner_utils import CORE_SRC_DIR, run_cocotb_test


@cocotb.test()
async def test_exu_ops(dut) -> None:
    dut.vld.value = 1
    dut.pc.value = 0x100
    dut.pc_plus4.value = 0x104
    dut.rs1_data.value = 10
    dut.rs2_data.value = 25
    dut.imm.value = 0x2000
    dut.alu_op.value = 0b0000  # ADD
    dut.is_branch.value = 0
    dut.is_jal.value = 0
    dut.is_jalr.value = 0
    dut.branch_fn.value = 0

    # R-type ADD
    dut.op1_sel.value = 0
    dut.op2_sel.value = 0
    await Timer(1, unit="ns")
    assert int(dut.result.value) == 35
    assert int(dut.redirect_vld.value) == 0

    # LUI (0 + imm)
    dut.op1_sel.value = 2
    dut.op2_sel.value = 1
    await Timer(1, unit="ns")
    assert int(dut.result.value) == 0x2000

    # AUIPC (pc + imm)
    dut.op1_sel.value = 1
    dut.op2_sel.value = 1
    await Timer(1, unit="ns")
    assert int(dut.result.value) == 0x2100

    # JAL link result + redirect
    dut.is_jal.value = 1
    dut.imm.value = 0x40
    await Timer(1, unit="ns")
    assert int(dut.result.value) == 0x104
    assert int(dut.redirect_vld.value) == 1
    assert int(dut.redirect_pc.value) == 0x140

    # Branch taken redirect
    dut.is_jal.value = 0
    dut.is_branch.value = 1
    dut.branch_fn.value = 0b001  # BNE
    await Timer(1, unit="ns")
    assert int(dut.redirect_vld.value) == 1
    assert int(dut.redirect_pc.value) == 0x140


def test_exu() -> None:
    run_cocotb_test(
        sources=[
            CORE_SRC_DIR / "riscv_pkg.sv",
            CORE_SRC_DIR / "core_types_pkg.sv",
            CORE_SRC_DIR / "alu.sv",
            CORE_SRC_DIR / "bru.sv",
            CORE_SRC_DIR / "exu.sv",
        ],
        toplevel="exu",
        test_module="test_exu",
        build_name="exu",
        use_design_lib=True,
    )
