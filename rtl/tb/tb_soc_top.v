// Testbench for soc_top
`timescale 1ns/1ps

module tb_soc_top;
    reg        clk;
    reg        rst_n;
    reg        scan_en;
    reg  [1:0] mode_sel;
    reg        irq_in;
    wire       irq_ack;

    reg        alu_en;
    reg  [7:0] alu_a;
    reg  [7:0] alu_b;
    reg  [2:0] alu_op;
    wire [7:0] alu_out;
    wire       alu_carry;
    wire       alu_zero;

    reg        mem_we;
    reg        mem_re;
    reg  [3:0] mem_addr;
    reg  [7:0] mem_wdata;
    wire [7:0] mem_rdata;
    wire       mem_ready;

    reg        uart_rx;
    reg        uart_tx_start;
    wire       uart_tx;
    wire       uart_tx_busy;
    wire       uart_rx_valid;

    reg        spi_en;
    reg        spi_miso;
    wire       spi_sclk;
    wire       spi_cs_n;
    wire       spi_mosi;
    wire       spi_done;

    reg        tmr_en;
    reg  [3:0] pwm_duty;
    wire       pwm_out;
    wire       tmr_overflow;

    integer pass_cnt = 0;
    integer fail_cnt = 0;

    soc_top dut (
        .clk(clk), .rst_n(rst_n), .scan_en(scan_en), .mode_sel(mode_sel),
        .irq_in(irq_in), .irq_ack(irq_ack),
        .alu_en(alu_en), .alu_a(alu_a), .alu_b(alu_b), .alu_op(alu_op),
        .alu_out(alu_out), .alu_carry(alu_carry), .alu_zero(alu_zero),
        .mem_we(mem_we), .mem_re(mem_re), .mem_addr(mem_addr),
        .mem_wdata(mem_wdata), .mem_rdata(mem_rdata), .mem_ready(mem_ready),
        .uart_rx(uart_rx), .uart_tx_start(uart_tx_start),
        .uart_tx(uart_tx), .uart_tx_busy(uart_tx_busy), .uart_rx_valid(uart_rx_valid),
        .spi_en(spi_en), .spi_miso(spi_miso),
        .spi_sclk(spi_sclk), .spi_cs_n(spi_cs_n), .spi_mosi(spi_mosi), .spi_done(spi_done),
        .tmr_en(tmr_en), .pwm_duty(pwm_duty), .pwm_out(pwm_out), .tmr_overflow(tmr_overflow)
    );

    initial clk = 0;
    always #5 clk = ~clk;

    initial begin
        rst_n = 0; scan_en = 0; mode_sel = 2'b01; irq_in = 0;
        alu_en = 0; alu_a = 0; alu_b = 0; alu_op = 0;
        mem_we = 0; mem_re = 0; mem_addr = 0; mem_wdata = 0;
        uart_rx = 1; uart_tx_start = 0;
        spi_en = 0; spi_miso = 0;
        tmr_en = 0; pwm_duty = 4'd8;

        #12;
        rst_n = 1;
        @(posedge clk); #1; // sys_en becomes 1

        // 1. Test Control IRQ
        irq_in = 1;
        @(posedge clk); #1;
        if (irq_ack === 1'b1) pass_cnt = pass_cnt + 1;
        else begin $display("FAIL: irq_ack"); fail_cnt = fail_cnt + 1; end
        irq_in = 0;

        // 2. Test ALU ADD
        alu_en = 1; alu_a = 8'd100; alu_b = 8'd55; alu_op = 3'b000;
        @(posedge clk); #1;
        if (alu_out === 8'd155) pass_cnt = pass_cnt + 1;
        else begin $display("FAIL: alu_out=%0d", alu_out); fail_cnt = fail_cnt + 1; end
        alu_en = 0;

        // 3. Test Memory Write/Read
        mem_we = 1; mem_addr = 4'h3; mem_wdata = 8'hC7;
        @(posedge clk); #1;
        mem_we = 0; mem_re = 1; mem_addr = 4'h3;
        @(posedge clk); #1;
        if (mem_rdata === 8'hC7 && mem_ready === 1'b1) pass_cnt = pass_cnt + 1;
        else begin $display("FAIL: mem_rdata=%h", mem_rdata); fail_cnt = fail_cnt + 1; end
        mem_re = 0;

        // 4. Test UART TX start
        uart_tx_start = 1;
        @(posedge clk); #1;
        if (uart_tx_busy === 1'b1) pass_cnt = pass_cnt + 1;
        else begin $display("FAIL: uart_tx_busy"); fail_cnt = fail_cnt + 1; end
        uart_tx_start = 0;

        // 5. Test SPI transaction
        spi_en = 1; spi_miso = 1;
        @(posedge clk); #1;
        if (spi_cs_n === 1'b0 && spi_done === 1'b1 && spi_mosi === 1'b1) pass_cnt = pass_cnt + 1;
        else begin $display("FAIL: spi"); fail_cnt = fail_cnt + 1; end
        spi_en = 0;

        // 6. Test Timer / PWM
        tmr_en = 1;
        @(posedge clk); #1;
        if (pwm_out === 1'b1) pass_cnt = pass_cnt + 1;
        else begin $display("FAIL: pwm_out"); fail_cnt = fail_cnt + 1; end

        $display("SOC_TOP_SIMULATION_COMPLETE: PASSED=%0d FAILED=%0d", pass_cnt, fail_cnt);
        $finish;
    end
endmodule
