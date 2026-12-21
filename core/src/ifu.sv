//--------------------------------------------------------------
/*
    Filename: ifu.sv

    Instruction fetch unit with full imem valid/ready handshake
    and variable-latency support (at most 1 outstanding request).
    Tracks discard_rsp_q so redirects during an in-flight fetch
    safely drop the stale response before requesting redirect_pc.
*/
//--------------------------------------------------------------

import core_types_pkg::*;
import memory_types_pkg::*;

module ifu (
    input  logic                clk,
    input  logic                rst_n,
    input  logic                stall,
    input  logic                redirect_vld,
    input  logic [N_BITS-1:0]   redirect_pc,
    // Instruction memory port
    output logic                imem_req_vld,
    input  logic                imem_req_rdy,
    output mem_pkt_t            imem_req,
    input  logic                imem_rsp_vld,
    output logic                imem_rsp_rdy,
    input  mem_pkt_t            imem_rsp,
    // Output to IF/ID pipeline register
    output logic                if_vld,
    output logic [N_BITS-1:0]   if_pc,
    output logic [N_BITS-1:0]   if_pc_plus4,
    output logic [N_BITS-1:0]   if_instr,
    output logic                ifu_stall
);

    logic [N_BITS-1:0] pc_q;
    logic              req_pending_q;
    logic [N_BITS-1:0] req_pc_q;
    logic              discard_rsp_q;
    logic              buf_vld_q;
    logic [N_BITS-1:0] buf_pc_q;
    logic [N_BITS-1:0] buf_instr_q;

    logic rsp_hit;
    logic req_fire;

    assign rsp_hit = req_pending_q && !discard_rsp_q && imem_rsp_vld;

    // Fetch output mux: prefer buffered instruction over fresh response.
    assign if_vld      = (buf_vld_q || rsp_hit) && !redirect_vld;
    assign if_pc       = buf_vld_q ? buf_pc_q : req_pc_q;
    assign if_pc_plus4 = if_pc + 32'd4;
    assign if_instr    = buf_vld_q ? buf_instr_q : imem_rsp.data;

    assign imem_req_vld = rst_n && !redirect_vld && !stall &&
                          (!req_pending_q || imem_rsp_vld) && !discard_rsp_q;
    assign imem_req.mtype = READ;
    assign imem_req.addr  = pc_q;
    assign imem_req.len   = 2'd0;
    assign imem_req.data  = 32'd0;
    assign imem_rsp_rdy   = 1'b1;
    assign ifu_stall      = 1'b0;

    assign req_fire = imem_req_vld && imem_req_rdy;

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            pc_q          <= PC_RESET;
            req_pending_q <= 1'b0;
            req_pc_q      <= PC_RESET;
            discard_rsp_q <= 1'b0;
            buf_vld_q     <= 1'b0;
            buf_pc_q      <= PC_RESET;
            buf_instr_q   <= 32'd0;
        end else if (redirect_vld) begin
            pc_q      <= redirect_pc;
            buf_vld_q <= 1'b0;
            if (req_pending_q && !imem_rsp_vld) begin
                discard_rsp_q <= 1'b1;
            end else begin
                req_pending_q <= 1'b0;
                discard_rsp_q <= 1'b0;
            end
        end else begin
            if (req_fire) begin
                req_pc_q      <= pc_q;
                req_pending_q <= 1'b1;
                discard_rsp_q <= 1'b0;
                pc_q          <= pc_q + 32'd4;
            end else if (req_pending_q && imem_rsp_vld) begin
                req_pending_q <= 1'b0;
                discard_rsp_q <= 1'b0;
            end

            if (stall) begin
                if (!buf_vld_q && rsp_hit) begin
                    buf_vld_q   <= 1'b1;
                    buf_pc_q    <= req_pc_q;
                    buf_instr_q <= imem_rsp.data;
                end
            end else begin
                buf_vld_q <= 1'b0;
            end
        end
    end

endmodule : ifu
