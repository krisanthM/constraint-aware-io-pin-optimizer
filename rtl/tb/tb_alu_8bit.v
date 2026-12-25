// Testbench for alu_8bit
`timescale 1ns/1ps

module tb_alu_8bit;
    reg        clk;
    reg        rst_n;
    reg        en;
    reg  [7:0] op_a;
    reg  [7:0] op_b;
    reg  [2:0] opcode;
    wire [7:0] result;
    wire       carry_out;
    wire       zero_flag;
    wire       overflow_flag;
    wire       valid_out;

    integer pass_cnt = 0;
    integer fail_cnt = 0;

    alu_8bit dut (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .op_a(op_a),
        .op_b(op_b),
        .opcode(opcode),
        .result(result),
        .carry_out(carry_out),
        .zero_flag(zero_flag),
        .overflow_flag(overflow_flag),
        .valid_out(valid_out)
    );

    initial clk = 0;
    always #5 clk = ~clk;

    task check_op;
        input [2:0] op;
        input [7:0] a;
        input [7:0] b;
        input [7:0] exp;
        input [63:0] label;
        begin
            opcode = op;
            op_a   = a;
            op_b   = b;
            en     = 1'b1;
            @(posedge clk);
            #1;
            if (result === exp && valid_out === 1'b1) begin
                pass_cnt = pass_cnt + 1;
            end else begin
                $display("FAIL [%0s]: op=%b a=%0d b=%0d got=%0d exp=%0d", label, op, a, b, result, exp);
                fail_cnt = fail_cnt + 1;
            end
        end
    endtask

    initial begin
        rst_n  = 0;
        en     = 0;
        op_a   = 0;
        op_b   = 0;
        opcode = 0;
        #12;
        rst_n  = 1;

        check_op(3'b000, 8'd25, 8'd17, 8'd42, "ADD");
        check_op(3'b001, 8'd50, 8'd20, 8'd30, "SUB");
        check_op(3'b010, 8'hF0, 8'h0F, 8'h00, "AND");
        check_op(3'b011, 8'hA0, 8'h05, 8'hA5, "OR");
        check_op(3'b100, 8'hFF, 8'h0F, 8'hF0, "XOR");
        check_op(3'b101, 8'hAA, 8'h00, 8'h55, "NOT");
        check_op(3'b110, 8'h41, 8'h00, 8'h82, "SHL");
        check_op(3'b111, 8'h84, 8'h00, 8'h42, "SHR");

        $display("ALU_8BIT_SIMULATION_COMPLETE: PASSED=%0d FAILED=%0d", pass_cnt, fail_cnt);
        $finish;
    end
endmodule
