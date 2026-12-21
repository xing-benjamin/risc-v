//--------------------------------------------------------------
/*
    Filename: alu.v

    RV32I arithmetic logic unit.

               |  opcode    aux_sel
       alu_op  |  3  2  1   0
    -----------|--------------------
        ADD    |  0  0  0   0
        SUB    |  0  0  0   1
        SLL    |  0  0  1   x
        SLT    |  0  1  0   x
        SLTU   |  0  1  1   x
        XOR    |  1  0  0   x
        SRL    |  1  0  1   0
        SRA    |  1  0  1   1
        OR     |  1  1  0   x
        AND    |  1  1  1   x

    The aux_sel bit is used to differentiate between ADD and SUB
    operations as well as SRL and SRA operations. For all other
    ALU operations aux_sel is don't care (1'bx).
*/
//--------------------------------------------------------------

import core_types_pkg::*;

module alu (
    input  alu_op_t             alu_op,
    input  logic [N_BITS-1:0]   in0,
    input  logic [N_BITS-1:0]   in1,
    output logic [N_BITS-1:0]   out,
    output logic                eq,     // in0 == in1
    output logic                lt,     // in0 < in1
    output logic                ltu     // unsigned(in0) < unsigned(in1)
);

    //================
    //    ADD, SUB
    //================
    logic               is_sub;
    logic [N_BITS-1:0]  alu_adder_sum;
    logic               alu_adder_ovfl;

    assign is_sub = (alu_op == ALU_OP_SUB) ||
                    (alu_op.funct == ALU_FN_SLT) ||
                    (alu_op.funct == ALU_FN_SLTU);

    assign {alu_adder_ovfl, alu_adder_sum} = is_sub ?
        ({1'b0, in0} + {1'b0, ~in1} + {{N_BITS{1'b0}}, 1'b1}) :
        ({1'b0, in0} + {1'b0, in1});

    //===================
    // branch cmp flags
    //===================
    logic sign0;
    logic sign1;
    assign sign0 = in0[N_BITS-1]; // 0 = positive, 1 = negative
    assign sign1 = in1[N_BITS-1];

    assign eq = (alu_adder_sum == '0);
    assign lt = (sign0 != sign1) ? sign0 : alu_adder_sum[N_BITS-1];
    assign ltu = !alu_adder_ovfl;

    //=================
    //    SLT, SLTU
    //=================
    logic [N_BITS-1:0]  alu_slt_out;
    logic [N_BITS-1:0]  alu_sltu_out;
    assign alu_slt_out = {{(N_BITS-1){1'b0}}, lt};
    assign alu_sltu_out = {{(N_BITS-1){1'b0}}, ltu};

    //=================
    //  SLL, SRL, SRA
    //=================
    logic [N_BITS-1:0] alu_rshift_out;
    logic [N_BITS-1:0] alu_lshift_out;

    dl_lshift #(
        .NUM_BITS   (N_BITS)
    ) alu_lshift (
        .in         (in0),
        .shamt      (in1[N_BITS_LOG2-1:0]),
        .out        (alu_lshift_out)
    );

    dl_rshift #(
        .NUM_BITS   (N_BITS)
    ) alu_rshift (
        .sh_type    (alu_op.aux_sel),
        .in         (in0),
        .shamt      (in1[N_BITS_LOG2-1:0]),
        .out        (alu_rshift_out)
    );

    //================
    //  XOR, OR, AND
    //================
    logic [N_BITS-1:0]  alu_xor_out;
    logic [N_BITS-1:0]  alu_or_out;
    logic [N_BITS-1:0]  alu_and_out;

    dl_xor #(
        .NUM_BITS   (N_BITS)
    ) alu_xor (
        .in0         (in0),
        .in1         (in1),
        .out         (alu_xor_out)
    );

    dl_or #(
        .NUM_BITS   (N_BITS)
    ) alu_or (
        .in0         (in0),
        .in1         (in1),
        .out         (alu_or_out)
    );

    dl_and #(
        .NUM_BITS   (N_BITS)
    ) alu_and (
        .in0         (in0),
        .in1         (in1),
        .out         (alu_and_out)
    );

    //================
    // ALU OUTPUT MUX
    //================
    dl_mux8 #(
        .NUM_BITS   (N_BITS)
    ) alu_output_mux (
        .in0    (alu_adder_sum),
        .in1    (alu_lshift_out),
        .in2    (alu_slt_out),
        .in3    (alu_sltu_out),
        .in4    (alu_xor_out),
        .in5    (alu_rshift_out),
        .in6    (alu_or_out),
        .in7    (alu_and_out),
        .sel    (alu_op.funct),
        .out    (out)
    );

endmodule
