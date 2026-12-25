// =============================================================================
// Design: 8-bit ALU (alu_8bit)
// Project: Constraint-Aware Automated I/O Pin Assignment for VLSI Physical Design
// =============================================================================
`timescale 1ns/1ps

module alu_8bit (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       en,
    input  wire [7:0] op_a,
    input  wire [7:0] op_b,
    input  wire [2:0] opcode,
    output reg  [7:0] result,
    output reg        carry_out,
    output reg        zero_flag,
    output reg        overflow_flag,
    output reg        valid_out
);

    reg [8:0] arith_res;
    reg [7:0] logic_res;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            result        <= 8'd0;
            carry_out     <= 1'b0;
            zero_flag     <= 1'b1;
            overflow_flag <= 1'b0;
            valid_out     <= 1'b0;
            arith_res     <= 9'd0;
            logic_res     <= 8'd0;
        end else if (en) begin
            carry_out     <= 1'b0;
            overflow_flag <= 1'b0;
            valid_out     <= 1'b1;
            case (opcode)
                3'b000: begin // ADD
                    arith_res     = {1'b0, op_a} + {1'b0, op_b};
                    result        <= arith_res[7:0];
                    carry_out     <= arith_res[8];
                    overflow_flag <= (~(op_a[7] ^ op_b[7])) & (op_a[7] ^ arith_res[7]);
                    zero_flag     <= (arith_res[7:0] == 8'd0);
                end
                3'b001: begin // SUB
                    arith_res     = {1'b0, op_a} - {1'b0, op_b};
                    result        <= arith_res[7:0];
                    carry_out     <= arith_res[8];
                    overflow_flag <= (op_a[7] ^ op_b[7]) & (op_a[7] ^ arith_res[7]);
                    zero_flag     <= (arith_res[7:0] == 8'd0);
                end
                3'b010: begin // AND
                    logic_res  = op_a & op_b;
                    result     <= logic_res;
                    zero_flag  <= (logic_res == 8'd0);
                end
                3'b011: begin // OR
                    logic_res  = op_a | op_b;
                    result     <= logic_res;
                    zero_flag  <= (logic_res == 8'd0);
                end
                3'b100: begin // XOR
                    logic_res  = op_a ^ op_b;
                    result     <= logic_res;
                    zero_flag  <= (logic_res == 8'd0);
                end
                3'b101: begin // NOT A
                    logic_res  = ~op_a;
                    result     <= logic_res;
                    zero_flag  <= (logic_res == 8'd0);
                end
                3'b110: begin // Shift Left
                    logic_res  = op_a << 1;
                    result     <= logic_res;
                    carry_out  <= op_a[7];
                    zero_flag  <= (logic_res == 8'd0);
                end
                3'b111: begin // Shift Right
                    logic_res  = op_a >> 1;
                    result     <= logic_res;
                    carry_out  <= op_a[0];
                    zero_flag  <= (logic_res == 8'd0);
                end
                default: begin
                    result    <= 8'd0;
                    zero_flag <= 1'b1;
                end
            endcase
        end else begin
            valid_out <= 1'b0;
        end
    end

endmodule
