//--------------------------------------------------------------
/*
    Filename: core.sv

    RV32I 5-stage pipelined core organized by functional units.
    Pipeline boundary registers live at the top level (Option A)
    while stateful units own only their architectural/bus state.
*/
//--------------------------------------------------------------

import memory_types_pkg::*;
import core_types_pkg::*;

module core (
    input  logic                clk,
    input  logic                rst_n,
    // imem port
    output logic                imem_req_vld,
    input  logic                imem_req_rdy,
    output mem_pkt_t            imem_req,
    input  logic                imem_rsp_vld,
    output logic                imem_rsp_rdy,
    input  mem_pkt_t            imem_rsp,
    // dmem port
    output logic                dmem_req_vld,
    input  logic                dmem_req_rdy,
    output mem_pkt_t            dmem_req,
    input  logic                dmem_rsp_vld,
    output logic                dmem_rsp_rdy,
    input  mem_pkt_t            dmem_rsp
);

    // Pipeline boundary registers
    if_id_t  if_id_q,  if_id_d;
    id_ex_t  id_ex_q,  id_ex_d;
    ex_mem_t ex_mem_q, ex_mem_d;
    mem_wb_t mem_wb_q, mem_wb_d;

    // IFU signals
    logic [N_BITS-1:0]       if_pc;
    logic [N_BITS-1:0]       if_pc_plus4;
    logic [N_BITS-1:0]       if_instr;
    logic                    if_vld;
    logic                    ifu_stall;

    // Decoder & regfile signals
    logic [RF_IDX_WIDTH-1:0] dec_rs1, dec_rs2, dec_rd;
    logic                    dec_rs1_vld, dec_rs2_vld, dec_rd_wr_en;
    logic [N_BITS-1:0]       dec_imm;
    logic [3:0]              dec_alu_op;
    logic [1:0]              dec_op1_sel;
    logic                    dec_op2_sel;
    logic                    dec_is_branch, dec_is_jal, dec_is_jalr;
    logic [2:0]              dec_branch_fn;
    logic                    dec_is_load, dec_is_store;
    logic [1:0]              dec_mem_size;
    logic                    dec_load_unsigned;
    logic                    dec_wb_src;
    logic [N_BITS-1:0]       rf_rd0_data, rf_rd1_data;
    logic                    rf_wr_en;
    logic [RF_IDX_WIDTH-1:0] rf_wr_idx;
    logic [N_BITS-1:0]       rf_wr_data;

    // EXU, forwarding, and LSU signals
    logic [1:0]              fwd_a_sel, fwd_b_sel;
    logic [N_BITS-1:0]       ex_fwd_rs1, ex_fwd_rs2;
    logic [N_BITS-1:0]       ex_alu_out, ex_result, ex_redirect_pc;
    logic                    ex_redirect_vld;
    logic [N_BITS-1:0]       lsu_load_data;
    logic                    lsu_mem_stall, lsu_ex_stall;

    // Pipeline control signals
    logic                    stall_if, stall_if_id, stall_id_ex, stall_ex_mem;
    logic                    flush_if_id, flush_id_ex, flush_ex_mem, flush_mem_wb;
    logic                    ifu_redirect_vld;

    // WBU retire trace signals (observable in cocotb)
    logic                    retire_vld;
    logic [N_BITS-1:0]       retire_pc;
    logic [RF_IDX_WIDTH-1:0] retire_rd;
    logic                    retire_rd_wr_en;
    logic [N_BITS-1:0]       retire_data;

    //====================
    //  Functional Units
    //====================
    ifu ifu_inst (
        .clk          (clk),
        .rst_n        (rst_n),
        .stall        (stall_if),
        .redirect_vld (ifu_redirect_vld),
        .redirect_pc  (ex_redirect_pc),
        .imem_req_vld (imem_req_vld),
        .imem_req_rdy (imem_req_rdy),
        .imem_req     (imem_req),
        .imem_rsp_vld (imem_rsp_vld),
        .imem_rsp_rdy (imem_rsp_rdy),
        .imem_rsp     (imem_rsp),
        .if_vld       (if_vld),
        .if_pc        (if_pc),
        .if_pc_plus4  (if_pc_plus4),
        .if_instr     (if_instr),
        .ifu_stall    (ifu_stall)
    );

    decoder decoder_inst (
        .instr         (if_id_q.instr),
        .rs1           (dec_rs1),
        .rs2           (dec_rs2),
        .rd            (dec_rd),
        .rs1_vld       (dec_rs1_vld),
        .rs2_vld       (dec_rs2_vld),
        .rd_wr_en      (dec_rd_wr_en),
        .imm           (dec_imm),
        .alu_op        (dec_alu_op),
        .op1_sel       (dec_op1_sel),
        .op2_sel       (dec_op2_sel),
        .is_branch     (dec_is_branch),
        .is_jal        (dec_is_jal),
        .is_jalr       (dec_is_jalr),
        .branch_fn     (dec_branch_fn),
        .is_load       (dec_is_load),
        .is_store      (dec_is_store),
        .mem_size      (dec_mem_size),
        .load_unsigned (dec_load_unsigned),
        .wb_src        (dec_wb_src),
        .illegal_instr ()
    );

    regfile #(
        .N_BITS (N_BITS),
        .N_REGS (RF_N_REGS)
    ) gprf (
        .clk      (clk),
        .rst_n    (rst_n),
        .rd0_idx  (dec_rs1),
        .rd1_idx  (dec_rs2),
        .rd0_data (rf_rd0_data),
        .rd1_data (rf_rd1_data),
        .wr_en    (rf_wr_en),
        .wr_idx   (rf_wr_idx),
        .wr_data  (rf_wr_data)
    );

    // EX forwarding muxes
    always_comb begin
        case (fwd_a_sel)
            FWD_MEM: ex_fwd_rs1 = ex_mem_q.exu_result;
            FWD_WB:  ex_fwd_rs1 = rf_wr_data;
            default: ex_fwd_rs1 = id_ex_q.rs1_data;
        endcase
        case (fwd_b_sel)
            FWD_MEM: ex_fwd_rs2 = ex_mem_q.exu_result;
            FWD_WB:  ex_fwd_rs2 = rf_wr_data;
            default: ex_fwd_rs2 = id_ex_q.rs2_data;
        endcase
    end

    exu exu_inst (
        .vld          (id_ex_q.vld),
        .pc           (id_ex_q.pc),
        .pc_plus4     (id_ex_q.pc_plus4),
        .rs1_data     (ex_fwd_rs1),
        .rs2_data     (ex_fwd_rs2),
        .imm          (id_ex_q.imm),
        .alu_op       (id_ex_q.alu_op),
        .op1_sel      (id_ex_q.op1_sel),
        .op2_sel      (id_ex_q.op2_sel),
        .is_branch    (id_ex_q.is_branch),
        .is_jal       (id_ex_q.is_jal),
        .is_jalr      (id_ex_q.is_jalr),
        .branch_fn    (id_ex_q.branch_fn),
        .alu_out      (ex_alu_out),
        .result       (ex_result),
        .redirect_vld (ex_redirect_vld),
        .redirect_pc  (ex_redirect_pc)
    );

    lsu lsu_inst (
        .clk               (clk),
        .rst_n             (rst_n),
        .ex_vld            (id_ex_q.vld),
        .ex_is_load        (id_ex_q.is_load),
        .ex_is_store       (id_ex_q.is_store),
        .ex_mem_size       (id_ex_q.mem_size),
        .ex_addr           (ex_alu_out),
        .ex_store_data     (ex_fwd_rs2),
        .mem_vld           (ex_mem_q.vld),
        .mem_is_load       (ex_mem_q.is_load),
        .mem_size          (ex_mem_q.mem_size),
        .mem_load_unsigned (ex_mem_q.load_unsigned),
        .dmem_req_vld      (dmem_req_vld),
        .dmem_req_rdy      (dmem_req_rdy),
        .dmem_req          (dmem_req),
        .dmem_rsp_vld      (dmem_rsp_vld),
        .dmem_rsp_rdy      (dmem_rsp_rdy),
        .dmem_rsp          (dmem_rsp),
        .load_data         (lsu_load_data),
        .lsu_mem_stall     (lsu_mem_stall),
        .lsu_ex_stall      (lsu_ex_stall)
    );

    wbu wbu_inst (
        .wb_vld          (mem_wb_q.vld),
        .wb_pc           (mem_wb_q.pc),
        .wb_rd           (mem_wb_q.rd),
        .wb_rd_wr_en     (mem_wb_q.rd_wr_en),
        .wb_data         (mem_wb_q.data),
        .rf_wr_en        (rf_wr_en),
        .rf_wr_idx       (rf_wr_idx),
        .rf_wr_data      (rf_wr_data),
        .retire_vld      (retire_vld),
        .retire_pc       (retire_pc),
        .retire_rd       (retire_rd),
        .retire_rd_wr_en (retire_rd_wr_en),
        .retire_data     (retire_data)
    );

    pipeline_ctrl pipeline_ctrl_inst (
        .id_vld           (if_id_q.vld),
        .id_rs1           (dec_rs1),
        .id_rs2           (dec_rs2),
        .id_rs1_vld       (dec_rs1_vld),
        .id_rs2_vld       (dec_rs2_vld),
        .ex_vld           (id_ex_q.vld),
        .ex_rs1           (id_ex_q.rs1),
        .ex_rs2           (id_ex_q.rs2),
        .ex_rs1_vld       (id_ex_q.rs1_vld),
        .ex_rs2_vld       (id_ex_q.rs2_vld),
        .ex_rd            (id_ex_q.rd),
        .ex_is_load       (id_ex_q.is_load),
        .ex_redirect_vld  (ex_redirect_vld),
        .mem_vld          (ex_mem_q.vld),
        .mem_rd           (ex_mem_q.rd),
        .mem_rd_wr_en     (ex_mem_q.rd_wr_en),
        .mem_is_load      (ex_mem_q.is_load),
        .wb_vld           (mem_wb_q.vld),
        .wb_rd            (mem_wb_q.rd),
        .wb_rd_wr_en      (mem_wb_q.rd_wr_en),
        .ifu_stall        (ifu_stall),
        .lsu_mem_stall    (lsu_mem_stall),
        .lsu_ex_stall     (lsu_ex_stall),
        .fwd_a_sel        (fwd_a_sel),
        .fwd_b_sel        (fwd_b_sel),
        .stall_if         (stall_if),
        .stall_if_id      (stall_if_id),
        .stall_id_ex      (stall_id_ex),
        .stall_ex_mem     (stall_ex_mem),
        .flush_if_id      (flush_if_id),
        .flush_id_ex      (flush_id_ex),
        .flush_ex_mem     (flush_ex_mem),
        .flush_mem_wb     (flush_mem_wb),
        .ifu_redirect_vld (ifu_redirect_vld)
    );

    //======================
    //  Pipeline Registers
    //======================
    always_comb begin
        if_id_d.vld      = if_vld;
        if_id_d.pc       = if_pc;
        if_id_d.pc_plus4 = if_pc_plus4;
        if_id_d.instr    = if_instr;

        id_ex_d.vld           = if_id_q.vld;
        id_ex_d.pc            = if_id_q.pc;
        id_ex_d.pc_plus4      = if_id_q.pc_plus4;
        // WB -> ID bypass avoids losing writes occurring in the same cycle.
        id_ex_d.rs1_data      = (rf_wr_en && (rf_wr_idx == dec_rs1)) ? rf_wr_data : rf_rd0_data;
        id_ex_d.rs2_data      = (rf_wr_en && (rf_wr_idx == dec_rs2)) ? rf_wr_data : rf_rd1_data;
        id_ex_d.imm           = dec_imm;
        id_ex_d.rs1           = dec_rs1;
        id_ex_d.rs2           = dec_rs2;
        id_ex_d.rd            = dec_rd;
        id_ex_d.rs1_vld       = dec_rs1_vld;
        id_ex_d.rs2_vld       = dec_rs2_vld;
        id_ex_d.rd_wr_en      = dec_rd_wr_en;
        id_ex_d.alu_op        = dec_alu_op;
        id_ex_d.op1_sel       = dec_op1_sel;
        id_ex_d.op2_sel       = dec_op2_sel;
        id_ex_d.is_branch     = dec_is_branch;
        id_ex_d.is_jal        = dec_is_jal;
        id_ex_d.is_jalr       = dec_is_jalr;
        id_ex_d.branch_fn     = dec_branch_fn;
        id_ex_d.is_load       = dec_is_load;
        id_ex_d.is_store      = dec_is_store;
        id_ex_d.mem_size      = dec_mem_size;
        id_ex_d.load_unsigned = dec_load_unsigned;
        id_ex_d.wb_src        = dec_wb_src;

        ex_mem_d.vld           = id_ex_q.vld;
        ex_mem_d.pc            = id_ex_q.pc;
        ex_mem_d.exu_result    = ex_result;
        ex_mem_d.rd            = id_ex_q.rd;
        ex_mem_d.rd_wr_en      = id_ex_q.rd_wr_en;
        ex_mem_d.is_load       = id_ex_q.is_load;
        ex_mem_d.mem_size      = id_ex_q.mem_size;
        ex_mem_d.load_unsigned = id_ex_q.load_unsigned;
        ex_mem_d.wb_src        = id_ex_q.wb_src;

        mem_wb_d.vld      = ex_mem_q.vld;
        mem_wb_d.pc       = ex_mem_q.pc;
        mem_wb_d.data     = (ex_mem_q.wb_src == WB_LSU) ? lsu_load_data : ex_mem_q.exu_result;
        mem_wb_d.rd       = ex_mem_q.rd;
        mem_wb_d.rd_wr_en = ex_mem_q.rd_wr_en;
    end

    always_ff @(posedge clk) begin
        if (!rst_n || flush_if_id)      if_id_q <= if_id_t'(0);
        else if (!stall_if_id)          if_id_q <= if_id_d;
    end

    always_ff @(posedge clk) begin
        if (!rst_n || flush_id_ex) begin
            id_ex_q <= id_ex_t'(0);
        end else if (stall_id_ex) begin
            // Capture active forwarding before MEM/WB drains while EX stalls.
            id_ex_q.rs1_data <= ex_fwd_rs1;
            id_ex_q.rs2_data <= ex_fwd_rs2;
        end else begin
            id_ex_q <= id_ex_d;
        end
    end

    always_ff @(posedge clk) begin
        if (!rst_n || flush_ex_mem)     ex_mem_q <= ex_mem_t'(0);
        else if (!stall_ex_mem)         ex_mem_q <= ex_mem_d;
    end

    always_ff @(posedge clk) begin
        if (!rst_n || flush_mem_wb)     mem_wb_q <= mem_wb_t'(0);
        else                            mem_wb_q <= mem_wb_d;
    end

endmodule : core
