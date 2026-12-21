//--------------------------------------------------------------
/*
    Filename: exu.sv

    Execute unit combining operand selection, ALU, and BRU.
*/
//--------------------------------------------------------------

import core_types_pkg::*;

module exu (
    input  logic                vld,
    input  logic [N_BITS-1:0]   pc,
    input  logic [N_BITS-1:0]   pc_plus4,
    input  logic [N_BITS-1:0]   rs1_data,
    input  logic [N_BITS-1:0]   rs2_data,
    input  logic [N_BITS-1:0]   imm,
    input  logic [3:0]          alu_op,
    input  logic [1:0]          op1_sel,
    input  logic                op2_sel,
    input  logic                is_branch,
    input  logic                is_jal,
    input  logic                is_jalr,
    input  logic [2:0]          branch_fn,
    output logic [N_BITS-1:0]   alu_out,
    output logic [N_BITS-1:0]   result,
    output logic                redirect_vld,
    output logic [N_BITS-1:0]   redirect_pc
);

    logic [N_BITS-1:0] op1;
    logic [N_BITS-1:0] op2;

    always_comb begin
        case (op1_sel)
            OP1_RS1:  op1 = rs1_data;
            OP1_PC:   op1 = pc;
            OP1_ZERO: op1 = '0;
            default:  op1 = rs1_data;
        endcase
    end

    assign op2 = (op2_sel == OP2_IMM) ? imm : rs2_data;

    alu alu_inst (
        .alu_op (alu_op_t'(alu_op)),
        .in0    (op1),
        .in1    (op2),
        .out    (alu_out),
        .eq     (),
        .lt     (),
        .ltu    ()
    );

    bru bru_inst (
        .vld          (vld),
        .pc           (pc),
        .imm          (imm),
        .rs1_data     (rs1_data),
        .rs2_data     (rs2_data),
        .is_branch    (is_branch),
        .is_jal       (is_jal),
        .is_jalr      (is_jalr),
        .branch_fn    (branch_fn),
        .branch_taken (),
        .redirect_vld (redirect_vld),
        .redirect_pc  (redirect_pc)
    );

    assign result = (is_jal || is_jalr) ? pc_plus4 : alu_out;

endmodule : exu
