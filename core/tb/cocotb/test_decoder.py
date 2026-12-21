"""Cocotb unit tests for core/src/decoder.sv."""

from __future__ import annotations

import cocotb
from cocotb.triggers import Timer

from runner_utils import CORE_SRC_DIR, run_cocotb_test


def enc_r(funct7: int, rs2: int, rs1: int, funct3: int, rd: int, op: int = 0x33) -> int:
    return (funct7 << 25) | (rs2 << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | op


def enc_i(imm: int, rs1: int, funct3: int, rd: int, op: int) -> int:
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | op


def enc_s(imm: int, rs2: int, rs1: int, funct3: int, op: int = 0x23) -> int:
    imm &= 0xFFF
    return (((imm >> 5) & 0x7F) << 25) | (rs2 << 20) | (rs1 << 15) | (funct3 << 12) | ((imm & 0x1F) << 7) | op


def enc_b(imm: int, rs2: int, rs1: int, funct3: int, op: int = 0x63) -> int:
    imm &= 0x1FFF
    return (
        (((imm >> 12) & 1) << 31)
        | (((imm >> 5) & 0x3F) << 25)
        | (rs2 << 20)
        | (rs1 << 15)
        | (funct3 << 12)
        | (((imm >> 1) & 0xF) << 8)
        | (((imm >> 11) & 1) << 7)
        | op
    )


def enc_u(imm20: int, rd: int, op: int) -> int:
    return ((imm20 & 0xFFFFF) << 12) | (rd << 7) | op


def enc_j(imm: int, rd: int, op: int = 0x6F) -> int:
    imm &= 0x1FFFFF
    return (
        (((imm >> 20) & 1) << 31)
        | (((imm >> 1) & 0x3FF) << 21)
        | (((imm >> 11) & 1) << 20)
        | (((imm >> 12) & 0xFF) << 12)
        | (rd << 7)
        | op
    )


@cocotb.test()
async def test_decoder_rv32i(dut) -> None:
    async def check(instr: int, **exp) -> None:
        dut.instr.value = instr
        await Timer(1, unit="ns")
        for name, val in exp.items():
            got = int(getattr(dut, name).value)
            assert got == (val & 0xFFFFFFFF), (
                f"instr={instr:#010x} {name}: got {got:#x} exp {val & 0xFFFFFFFF:#x}"
            )

    # R-type SUB
    await check(enc_r(0x20, 2, 1, 0, 3), rs1=1, rs2=2, rd=3, rs1_vld=1, rs2_vld=1,
                rd_wr_en=1, alu_op=0b0001, op1_sel=0, op2_sel=0, illegal_instr=0)
    # I-type negative ADDI (bit 30 is 1, must NOT set aux_sel!)
    await check(enc_i(-5, 4, 0, 5, 0x13), rs1=4, rd=5, rs1_vld=1, rs2_vld=0,
                rd_wr_en=1, imm=-5, alu_op=0b0000, op2_sel=1)
    # I-type negative SLTI/XORI/ORI/ANDI (bit 30 is 1, aux_sel must be 0!)
    for f3 in (0b010, 0b011, 0b100, 0b110, 0b111):
        await check(enc_i(-1, 1, f3, 2, 0x13), alu_op=(f3 << 1), imm=-1)
    # I-type SRAI vs SRLI
    await check(enc_i(0x405, 1, 0b101, 2, 0x13), alu_op=0b1011)
    await check(enc_i(0x005, 1, 0b101, 2, 0x13), alu_op=0b1010)
    # LUI / AUIPC
    await check(enc_u(0x12345, 7, 0x37), rd=7, rd_wr_en=1, op1_sel=2, op2_sel=1, imm=0x12345000)
    await check(enc_u(0xABCDE, 8, 0x17), rd=8, rd_wr_en=1, op1_sel=1, op2_sel=1, imm=0xABCDE000)
    # JAL / JALR
    await check(enc_j(-16, 1), rd=1, is_jal=1, rd_wr_en=1, imm=-16)
    await check(enc_i(-8, 3, 0, 1, 0x67), rs1=3, rd=1, is_jalr=1, rs1_vld=1, rd_wr_en=1, imm=-8)
    # BRANCH
    await check(enc_b(-12, 2, 1, 0b100), is_branch=1, branch_fn=0b100, rs1_vld=1, rs2_vld=1, rd_wr_en=0, imm=-12)
    # LOAD LBU / STORE SH
    await check(enc_i(4, 1, 0b100, 2, 0x03), is_load=1, wb_src=1, mem_size=0, load_unsigned=1, rd_wr_en=1, imm=4)
    await check(enc_s(-4, 2, 1, 0b001), is_store=1, rs1_vld=1, rs2_vld=1, rd_wr_en=0, mem_size=1, imm=-4)
    # FENCE = NOP, EXCPT = illegal
    await check(0x0000000F, rd_wr_en=0, is_load=0, is_store=0, is_branch=0, illegal_instr=0)
    await check(0x00000073, illegal_instr=1)


def test_decoder() -> None:
    run_cocotb_test(
        sources=[
            CORE_SRC_DIR / "riscv_pkg.sv",
            CORE_SRC_DIR / "core_types_pkg.sv",
            CORE_SRC_DIR / "decoder.sv",
        ],
        toplevel="decoder",
        test_module="test_decoder",
        build_name="decoder",
    )
