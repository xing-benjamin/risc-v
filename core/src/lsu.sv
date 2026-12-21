//--------------------------------------------------------------
/*
    Filename: lsu.sv

    Load-store unit (baseline word-aligned LW/SW interface).
    Launches dmem requests from EX and returns load data in MEM.
*/
//--------------------------------------------------------------

import core_types_pkg::*;
import memory_types_pkg::*;

module lsu (
    input  logic                clk,
    input  logic                rst_n,
    // EX stage request interface
    input  logic                ex_vld,
    input  logic                ex_is_load,
    input  logic                ex_is_store,
    input  logic [1:0]          ex_mem_size,
    input  logic [N_BITS-1:0]   ex_addr,
    input  logic [N_BITS-1:0]   ex_store_data,
    // MEM stage response interface
    input  logic                mem_vld,
    input  logic                mem_is_load,
    input  logic [1:0]          mem_size,
    input  logic                mem_load_unsigned,
    // Data memory port
    output logic                dmem_req_vld,
    input  logic                dmem_req_rdy,
    output mem_pkt_t            dmem_req,
    input  logic                dmem_rsp_vld,
    output logic                dmem_rsp_rdy,
    input  mem_pkt_t            dmem_rsp,
    // Outputs to pipeline
    output logic [N_BITS-1:0]   load_data,
    output logic                lsu_stall
);

    // Baseline: word-only requests (len = 2'd0); sub-word handling added later.
    assign dmem_req_vld   = rst_n && ex_vld && (ex_is_load || ex_is_store);
    assign dmem_req.mtype = ex_is_store ? WRITE : READ;
    assign dmem_req.addr  = ex_addr;
    assign dmem_req.len   = 2'd0;
    assign dmem_req.data  = ex_store_data;
    assign dmem_rsp_rdy   = 1'b1;

    assign load_data = dmem_rsp.data;
    assign lsu_stall = 1'b0;

endmodule : lsu
