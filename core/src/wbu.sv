//--------------------------------------------------------------
/*
    Filename: wbu.sv

    Writeback / commit unit.
    Gates register file writes (never writing x0 or invalid ops)
    and exposes retire signals for verification.
*/
//--------------------------------------------------------------

import core_types_pkg::*;

module wbu (
    input  logic                    wb_vld,
    input  logic [N_BITS-1:0]       wb_pc,
    input  logic [RF_IDX_WIDTH-1:0] wb_rd,
    input  logic                    wb_rd_wr_en,
    input  logic [N_BITS-1:0]       wb_data,
    // Register file write port
    output logic                    rf_wr_en,
    output logic [RF_IDX_WIDTH-1:0] rf_wr_idx,
    output logic [N_BITS-1:0]       rf_wr_data,
    // Commit / retire trace interface
    output logic                    retire_vld,
    output logic [N_BITS-1:0]       retire_pc,
    output logic [RF_IDX_WIDTH-1:0] retire_rd,
    output logic                    retire_rd_wr_en,
    output logic [N_BITS-1:0]       retire_data
);

    assign rf_wr_en   = wb_vld && wb_rd_wr_en && (wb_rd != '0);
    assign rf_wr_idx  = wb_rd;
    assign rf_wr_data = wb_data;

    assign retire_vld      = wb_vld;
    assign retire_pc       = wb_pc;
    assign retire_rd       = wb_rd;
    assign retire_rd_wr_en = rf_wr_en;
    assign retire_data     = wb_data;

endmodule : wbu
