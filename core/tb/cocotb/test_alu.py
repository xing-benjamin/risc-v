"""Cocotb unit tests for core/src/alu.sv."""

from __future__ import annotations

import random

import cocotb
from cocotb.triggers import Timer

from runner_utils import CORE_SRC_DIR, run_cocotb_test

MASK32 = 0xFFFFFFFF

ALU_ADD = 0b0000
ALU_SUB = 0b0001
ALU_SLL = 0b0010
ALU_SLT = 0b0100
ALU_SLTU = 0b0110
ALU_XOR = 0b1000
ALU_SRL = 0b1010
ALU_SRA = 0b1011
ALU_OR = 0b1100
ALU_AND = 0b1110


def to_s32(val: int) -> int:
    val &= MASK32
    return val - 0x100000000 if val & 0x80000000 else val


def ref_alu(op: int, a: int, b: int) -> int:
    a &= MASK32
    b &= MASK32
    shamt = b & 0x1F
    if op == ALU_ADD:
        return (a + b) & MASK32
    if op == ALU_SUB:
        return (a - b) & MASK32
    if op == ALU_SLL:
        return (a << shamt) & MASK32
    if op == ALU_SLT:
        return 1 if to_s32(a) < to_s32(b) else 0
    if op == ALU_SLTU:
        return 1 if a < b else 0
    if op == ALU_XOR:
        return a ^ b
    if op == ALU_SRL:
        return a >> shamt
    if op == ALU_SRA:
        return (to_s32(a) >> shamt) & MASK32
    if op == ALU_OR:
        return a | b
    if op == ALU_AND:
        return a & b
    raise ValueError(f"Unknown alu_op {op:#b}")


@cocotb.test()
async def test_alu_ops_and_flags(dut) -> None:
    corner_vals = [0, 1, 2, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFE, 0xFFFFFFFF]
    all_ops = [
        ALU_ADD, ALU_SUB, ALU_SLL, ALU_SLT, ALU_SLTU,
        ALU_XOR, ALU_SRL, ALU_SRA, ALU_OR, ALU_AND,
    ]
    pairs = [(a, b) for a in corner_vals for b in corner_vals]
    rng = random.Random(42)
    pairs.extend(
        (rng.getrandbits(32), rng.getrandbits(32)) for _ in range(100)
    )

    for a, b in pairs:
        for op in all_ops:
            dut.alu_op.value = op
            dut.in0.value = a
            dut.in1.value = b
            await Timer(1, unit="ns")
            exp = ref_alu(op, a, b)
            got = int(dut.out.value)
            assert got == exp, (
                f"op={op:#06b} a={a:#010x} b={b:#010x}: "
                f"got {got:#010x} exp {exp:#010x}"
            )
            if op in (ALU_SUB, ALU_SLT, ALU_SLTU):
                assert int(dut.eq.value) == int(a == b), (
                    f"eq fail a={a:#010x} b={b:#010x}"
                )
                assert int(dut.lt.value) == int(to_s32(a) < to_s32(b)), (
                    f"lt fail a={a:#010x} b={b:#010x}"
                )
                assert int(dut.ltu.value) == int(a < b), (
                    f"ltu fail a={a:#010x} b={b:#010x}"
                )


def test_alu() -> None:
    run_cocotb_test(
        sources=[CORE_SRC_DIR / "core_types_pkg.sv", CORE_SRC_DIR / "alu.sv"],
        toplevel="alu",
        test_module="test_alu",
        build_name="alu",
        use_design_lib=True,
    )
