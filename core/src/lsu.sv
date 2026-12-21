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
    output logic                lsu_mem_stall,
    output logic                lsu_ex_stall
);

    logic [1:0] req_len;

    always_comb begin
        case (ex_mem_size)
            2'b00:   req_len = 2'd1; // byte
            2'b01:   req_len = 2'd2; // halfword
            default: req_len = 2'd0; // word
        endcase
    end

    // Hold MEM until load response arrives; block launching a new request while waiting.
    assign lsu_mem_stall  = mem_vld && mem_is_load && !dmem_rsp_vld;
    assign dmem_req_vld   = rst_n && ex_vld && (ex_is_load || ex_is_store) && !lsu_mem_stall;
    assign lsu_ex_stall   = ex_vld && (ex_is_load || ex_is_store) &&
                            (lsu_mem_stall || !dmem_req_rdy);
    assign dmem_req.mtype = ex_is_store ? WRITE : READ;
    assign dmem_req.addr  = ex_addr;
    assign dmem_req.len   = req_len;
    assign dmem_req.data  = ex_store_data;
    assign dmem_rsp_rdy   = 1'b1;

    always_comb begin
        case (mem_size)
            2'b00:   load_data = mem_load_unsigned ? {24'b0, dmem_rsp.data[7:0]}
                                                   : {{24{dmem_rsp.data[7]}}, dmem_rsp.data[7:0]};
            2'b01:   load_data = mem_load_unsigned ? {16'b0, dmem_rsp.data[15:0]}
                                                   : {{16{dmem_rsp.data[15]}}, dmem_rsp.data[15:0]};
            default: load_data = dmem_rsp.data;
        endcase
    end

endmodule : lsu
