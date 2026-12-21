//--------------------------------------------------------------
/*
    Filename: decoder.sv

    Pure combinational RV32I instruction decoder and immediate
    generator.
*/
//--------------------------------------------------------------

import riscv_pkg::*;
import core_types_pkg::*;

module decoder (
    input  logic [N_BITS-1:0]       instr,
    output logic [RF_IDX_WIDTH-1:0] rs1,
    output logic [RF_IDX_WIDTH-1:0] rs2,
    output logic [RF_IDX_WIDTH-1:0] rd,
    output logic                    rs1_vld,
    output logic                    rs2_vld,
    output logic                    rd_wr_en,
    output logic [N_BITS-1:0]       imm,
    output logic [3:0]              alu_op,
    output logic [1:0]              op1_sel,
    output logic                    op2_sel,
    output logic                    is_branch,
    output logic                    is_jal,
    output logic                    is_jalr,
    output logic [2:0]              branch_fn,
    output logic                    is_load,
    output logic                    is_store,
    output logic [1:0]              mem_size,
    output logic                    load_unsigned,
    output logic                    wb_src,
    output logic                    illegal_instr
);

    logic [6:0] opcode;
    logic [2:0] funct3;

    assign opcode    = instr[6:0];
    assign rd        = instr[11:7];
    assign funct3    = instr[14:12];
    assign rs1       = instr[19:15];
    assign rs2       = instr[24:20];
    assign branch_fn = funct3;
    assign mem_size  = funct3[1:0];
    assign load_unsigned = funct3[2];

    logic [N_BITS-1:0] imm_i, imm_s, imm_b, imm_u, imm_j;
    assign imm_i = {{21{instr[31]}}, instr[30:20]};
    assign imm_s = {{21{instr[31]}}, instr[30:25], instr[11:7]};
    assign imm_b = {{20{instr[31]}}, instr[7], instr[30:25], instr[11:8], 1'b0};
    assign imm_u = {instr[31:12], 12'b0};
    assign imm_j = {{12{instr[31]}}, instr[19:12], instr[20], instr[30:21], 1'b0};

    always_comb begin
        rs1_vld       = 1'b0;
        rs2_vld       = 1'b0;
        rd_wr_en      = 1'b0;
        imm           = 32'b0;
        alu_op        = ALU_OP_ADD;
        op1_sel       = OP1_RS1;
        op2_sel       = OP2_IMM;
        is_branch     = 1'b0;
        is_jal        = 1'b0;
        is_jalr       = 1'b0;
        is_load       = 1'b0;
        is_store      = 1'b0;
        wb_src        = WB_EXU;
        illegal_instr = 1'b0;

        case (opcode)
            LUI: begin
                rd_wr_en = 1'b1;
                op1_sel  = OP1_ZERO;
                op2_sel  = OP2_IMM;
                imm      = imm_u;
            end
            AUIPC: begin
                rd_wr_en = 1'b1;
                op1_sel  = OP1_PC;
                op2_sel  = OP2_IMM;
                imm      = imm_u;
            end
            JAL: begin
                rd_wr_en = 1'b1;
                is_jal   = 1'b1;
                imm      = imm_j;
            end
            JALR: begin
                rs1_vld  = 1'b1;
                rd_wr_en = 1'b1;
                is_jalr  = 1'b1;
                imm      = imm_i;
            end
            BRANCH: begin
                rs1_vld   = 1'b1;
                rs2_vld   = 1'b1;
                is_branch = 1'b1;
                imm       = imm_b;
            end
            LOAD: begin
                rs1_vld  = 1'b1;
                rd_wr_en = 1'b1;
                is_load  = 1'b1;
                wb_src   = WB_LSU;
                imm      = imm_i;
            end
            STORE: begin
                rs1_vld  = 1'b1;
                rs2_vld  = 1'b1;
                is_store = 1'b1;
                imm      = imm_s;
            end
            RI: begin
                rs1_vld  = 1'b1;
                rd_wr_en = 1'b1;
                op1_sel  = OP1_RS1;
                op2_sel  = OP2_IMM;
                alu_op   = {funct3, (funct3 == 3'b101) ? instr[30] : 1'b0};
                imm      = imm_i;
            end
            RR: begin
                rs1_vld  = 1'b1;
                rs2_vld  = 1'b1;
                rd_wr_en = 1'b1;
                op1_sel  = OP1_RS1;
                op2_sel  = OP2_RS2;
                alu_op   = {funct3, instr[30]};
            end
            FENCE: begin
                // Treated as NOP in this single-hart in-order core.
            end
            default: begin
                illegal_instr = 1'b1;
            end
        endcase
    end

endmodule : decoder
