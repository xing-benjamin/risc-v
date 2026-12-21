"""Cocotb unit tests for core/src/bru.sv."""

from __future__ import annotations

import cocotb
from cocotb.triggers import Timer

from runner_utils import CORE_SRC_DIR, run_cocotb_test

MASK32 = 0xFFFFFFFF


def s32(x: int) -> int:
    x &= MASK32
    return x - 0x100000000 if x & 0x80000000 else x


@cocotb.test()
async def test_bru_branches_and_jumps(dut) -> None:
    branch_ops = {
        0b000: lambda a, b: a == b,
        0b001: lambda a, b: a != b,
        0b100: lambda a, b: s32(a) < s32(b),
        0b101: lambda a, b: s32(a) >= s32(b),
        0b110: lambda a, b: a < b,
        0b111: lambda a, b: a >= b,
    }
    vals = [0, 1, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF]

    dut.vld.value = 1
    dut.pc.value = 0x1000
    dut.imm.value = 0x20
    dut.is_branch.value = 1
    dut.is_jal.value = 0
    dut.is_jalr.value = 0
    for fn, pred in branch_ops.items():
        for a in vals:
            for b in vals:
                dut.branch_fn.value = fn
                dut.rs1_data.value = a
                dut.rs2_data.value = b
                await Timer(1, unit="ns")
                exp_t = int(pred(a, b))
                assert int(dut.branch_taken.value) == exp_t
                assert int(dut.redirect_vld.value) == exp_t
                assert int(dut.redirect_pc.value) == 0x1020

    # JAL
    dut.is_branch.value = 0
    dut.is_jal.value = 1
    dut.imm.value = (-16) & MASK32
    await Timer(1, unit="ns")
    assert int(dut.redirect_vld.value) == 1
    assert int(dut.redirect_pc.value) == 0x0FF0

    # JALR clears bit 0
    dut.is_jal.value = 0
    dut.is_jalr.value = 1
    dut.rs1_data.value = 0x2001
    dut.imm.value = 4
    await Timer(1, unit="ns")
    assert int(dut.redirect_vld.value) == 1
    assert int(dut.redirect_pc.value) == 0x2004

    # vld = 0 gates redirect_vld
    dut.vld.value = 0
    await Timer(1, unit="ns")
    assert int(dut.redirect_vld.value) == 0


def test_bru() -> None:
    run_cocotb_test(
        sources=[
            CORE_SRC_DIR / "riscv_pkg.sv",
            CORE_SRC_DIR / "core_types_pkg.sv",
            CORE_SRC_DIR / "bru.sv",
        ],
        toplevel="bru",
        test_module="test_bru",
        build_name="bru",
    )
