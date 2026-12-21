//--------------------------------------------------------------
/*
    Filename: bru.sv

    Branch and control-transfer resolution unit.
    Evaluates RV32I branch conditions and computes branch/JAL/
    JALR redirect targets (clearing JALR target bit 0).
*/
//--------------------------------------------------------------

import riscv_pkg::*;
import core_types_pkg::*;

module bru (
    input  logic                vld,
    input  logic [N_BITS-1:0]   pc,
    input  logic [N_BITS-1:0]   imm,
    input  logic [N_BITS-1:0]   rs1_data,
    input  logic [N_BITS-1:0]   rs2_data,
    input  logic                is_branch,
    input  logic                is_jal,
    input  logic                is_jalr,
    input  logic [2:0]          branch_fn,
    output logic                branch_taken,
    output logic                redirect_vld,
    output logic [N_BITS-1:0]   redirect_pc
);

    logic [N_BITS-1:0] jalr_target;

    always_comb begin
        case (branch_fn)
            BR_BEQ:  branch_taken = (rs1_data == rs2_data);
            BR_BNE:  branch_taken = (rs1_data != rs2_data);
            BR_BLT:  branch_taken = ($signed(rs1_data) < $signed(rs2_data));
            BR_BGE:  branch_taken = ($signed(rs1_data) >= $signed(rs2_data));
            BR_BLTU: branch_taken = (rs1_data < rs2_data);
            BR_BGEU: branch_taken = (rs1_data >= rs2_data);
            default: branch_taken = 1'b0;
        endcase
    end

    assign jalr_target  = (rs1_data + imm) & 32'hFFFF_FFFE;
    assign redirect_pc  = is_jalr ? jalr_target : (pc + imm);
    assign redirect_vld = vld && (is_jal || is_jalr || (is_branch && branch_taken));

endmodule : bru
