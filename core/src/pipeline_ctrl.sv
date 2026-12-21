//--------------------------------------------------------------
/*
    Filename: pipeline_ctrl.sv

    Centralized hazard detection, EX forwarding selection, and
    pipeline stall / flush controller.
*/
//--------------------------------------------------------------

import core_types_pkg::*;

module pipeline_ctrl (
    // ID stage consumer info
    input  logic                    id_vld,
    input  logic [RF_IDX_WIDTH-1:0] id_rs1,
    input  logic [RF_IDX_WIDTH-1:0] id_rs2,
    input  logic                    id_rs1_vld,
    input  logic                    id_rs2_vld,
    // EX stage info
    input  logic                    ex_vld,
    input  logic [RF_IDX_WIDTH-1:0] ex_rs1,
    input  logic [RF_IDX_WIDTH-1:0] ex_rs2,
    input  logic                    ex_rs1_vld,
    input  logic                    ex_rs2_vld,
    input  logic [RF_IDX_WIDTH-1:0] ex_rd,
    input  logic                    ex_is_load,
    input  logic                    ex_redirect_vld,
    // MEM stage producer info
    input  logic                    mem_vld,
    input  logic [RF_IDX_WIDTH-1:0] mem_rd,
    input  logic                    mem_rd_wr_en,
    input  logic                    mem_is_load,
    // WB stage producer info
    input  logic                    wb_vld,
    input  logic [RF_IDX_WIDTH-1:0] wb_rd,
    input  logic                    wb_rd_wr_en,
    // Unit stalls
    input  logic                    ifu_stall,
    input  logic                    lsu_mem_stall,
    input  logic                    lsu_ex_stall,
    // Forwarding mux selects (to EX)
    output logic [1:0]              fwd_a_sel,
    output logic [1:0]              fwd_b_sel,
    // Stage stalls and flushes
    output logic                    stall_if,
    output logic                    stall_if_id,
    output logic                    stall_id_ex,
    output logic                    stall_ex_mem,
    output logic                    flush_if_id,
    output logic                    flush_id_ex,
    output logic                    flush_ex_mem,
    output logic                    flush_mem_wb,
    output logic                    ifu_redirect_vld
);

    logic load_use_stall;

    // EX operand forwarding (MEM has priority over WB; never forward x0).
    always_comb begin
        if (ex_rs1_vld && (ex_rs1 != '0) && mem_vld && mem_rd_wr_en &&
            !mem_is_load && (mem_rd == ex_rs1)) begin
            fwd_a_sel = FWD_MEM;
        end else if (ex_rs1_vld && (ex_rs1 != '0) && wb_vld && wb_rd_wr_en &&
                     (wb_rd == ex_rs1)) begin
            fwd_a_sel = FWD_WB;
        end else begin
            fwd_a_sel = FWD_NONE;
        end
    end

    always_comb begin
        if (ex_rs2_vld && (ex_rs2 != '0) && mem_vld && mem_rd_wr_en &&
            !mem_is_load && (mem_rd == ex_rs2)) begin
            fwd_b_sel = FWD_MEM;
        end else if (ex_rs2_vld && (ex_rs2 != '0) && wb_vld && wb_rd_wr_en &&
                     (wb_rd == ex_rs2)) begin
            fwd_b_sel = FWD_WB;
        end else begin
            fwd_b_sel = FWD_NONE;
        end
    end

    assign load_use_stall = id_vld && ex_vld && ex_is_load && (ex_rd != '0) &&
                            ((id_rs1_vld && (id_rs1 == ex_rd)) ||
                             (id_rs2_vld && (id_rs2 == ex_rd)));

    assign stall_ex_mem     = lsu_mem_stall;
    assign stall_id_ex      = lsu_mem_stall || lsu_ex_stall;
    assign stall_if_id      = stall_id_ex || (load_use_stall && !ex_redirect_vld);
    assign stall_if         = stall_if_id || ifu_stall;

    assign ifu_redirect_vld = ex_redirect_vld && !stall_id_ex;

    assign flush_if_id      = ifu_redirect_vld;
    assign flush_id_ex      = ifu_redirect_vld || (load_use_stall && !stall_id_ex);
    assign flush_ex_mem     = lsu_ex_stall && !lsu_mem_stall;
    assign flush_mem_wb     = lsu_mem_stall;

endmodule : pipeline_ctrl
