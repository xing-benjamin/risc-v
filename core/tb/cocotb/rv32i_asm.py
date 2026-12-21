"""Minimal RV32I instruction encoder helpers for cocotb tests."""

from __future__ import annotations


def r_type(funct7: int, rs2: int, rs1: int, funct3: int, rd: int, op: int = 0x33) -> int:
    return (funct7 << 25) | (rs2 << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | op


def i_type(imm: int, rs1: int, funct3: int, rd: int, op: int) -> int:
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | op


def s_type(imm: int, rs2: int, rs1: int, funct3: int, op: int = 0x23) -> int:
    imm &= 0xFFF
    return (((imm >> 5) & 0x7F) << 25) | (rs2 << 20) | (rs1 << 15) | (funct3 << 12) | ((imm & 0x1F) << 7) | op


def b_type(imm: int, rs2: int, rs1: int, funct3: int, op: int = 0x63) -> int:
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


def u_type(imm20: int, rd: int, op: int) -> int:
    return ((imm20 & 0xFFFFF) << 12) | (rd << 7) | op


def j_type(imm: int, rd: int, op: int = 0x6F) -> int:
    imm &= 0x1FFFFF
    return (
        (((imm >> 20) & 1) << 31)
        | (((imm >> 1) & 0x3FF) << 21)
        | (((imm >> 11) & 1) << 20)
        | (((imm >> 12) & 0xFF) << 12)
        | (rd << 7)
        | op
    )


NOP = 0x00000013  # addi x0, x0, 0
HALT = j_type(0, 0)  # jal x0, 0

ADD = lambda rd, rs1, rs2: r_type(0x00, rs2, rs1, 0, rd)
SUB = lambda rd, rs1, rs2: r_type(0x20, rs2, rs1, 0, rd)
SLL = lambda rd, rs1, rs2: r_type(0x00, rs2, rs1, 1, rd)
SLT = lambda rd, rs1, rs2: r_type(0x00, rs2, rs1, 2, rd)
SLTU = lambda rd, rs1, rs2: r_type(0x00, rs2, rs1, 3, rd)
XOR = lambda rd, rs1, rs2: r_type(0x00, rs2, rs1, 4, rd)
SRL = lambda rd, rs1, rs2: r_type(0x00, rs2, rs1, 5, rd)
SRA = lambda rd, rs1, rs2: r_type(0x20, rs2, rs1, 5, rd)
OR = lambda rd, rs1, rs2: r_type(0x00, rs2, rs1, 6, rd)
AND = lambda rd, rs1, rs2: r_type(0x00, rs2, rs1, 7, rd)

ADDI = lambda rd, rs1, imm: i_type(imm, rs1, 0, rd, 0x13)
SLTI = lambda rd, rs1, imm: i_type(imm, rs1, 2, rd, 0x13)
SLTIU = lambda rd, rs1, imm: i_type(imm, rs1, 3, rd, 0x13)
XORI = lambda rd, rs1, imm: i_type(imm, rs1, 4, rd, 0x13)
ORI = lambda rd, rs1, imm: i_type(imm, rs1, 6, rd, 0x13)
ANDI = lambda rd, rs1, imm: i_type(imm, rs1, 7, rd, 0x13)
SLLI = lambda rd, rs1, sh: i_type(sh & 0x1F, rs1, 1, rd, 0x13)
SRLI = lambda rd, rs1, sh: i_type(sh & 0x1F, rs1, 5, rd, 0x13)
SRAI = lambda rd, rs1, sh: i_type(0x400 | (sh & 0x1F), rs1, 5, rd, 0x13)

LUI = lambda rd, imm20: u_type(imm20, rd, 0x37)
AUIPC = lambda rd, imm20: u_type(imm20, rd, 0x17)
JAL = lambda rd, imm: j_type(imm, rd)
JALR = lambda rd, rs1, imm: i_type(imm, rs1, 0, rd, 0x67)

BEQ = lambda rs1, rs2, imm: b_type(imm, rs2, rs1, 0)
BNE = lambda rs1, rs2, imm: b_type(imm, rs2, rs1, 1)
BLT = lambda rs1, rs2, imm: b_type(imm, rs2, rs1, 4)
BGE = lambda rs1, rs2, imm: b_type(imm, rs2, rs1, 5)
BLTU = lambda rs1, rs2, imm: b_type(imm, rs2, rs1, 6)
BGEU = lambda rs1, rs2, imm: b_type(imm, rs2, rs1, 7)

LB = lambda rd, rs1, imm: i_type(imm, rs1, 0, rd, 0x03)
LH = lambda rd, rs1, imm: i_type(imm, rs1, 1, rd, 0x03)
LW = lambda rd, rs1, imm: i_type(imm, rs1, 2, rd, 0x03)
LBU = lambda rd, rs1, imm: i_type(imm, rs1, 4, rd, 0x03)
LHU = lambda rd, rs1, imm: i_type(imm, rs1, 5, rd, 0x03)

SB = lambda rs2, rs1, imm: s_type(imm, rs2, rs1, 0)
SH = lambda rs2, rs1, imm: s_type(imm, rs2, rs1, 1)
SW = lambda rs2, rs1, imm: s_type(imm, rs2, rs1, 2)
