// =============================================================================
// Design: Multi-Block Mini-SoC Top (soc_top)
// Project: Constraint-Aware Automated I/O Pin Assignment for VLSI Physical Design
// Sub-blocks:
//   - u_ctrl   : System Clock/Reset/Mode Controller
//   - u_alu    : 8-bit Arithmetic Logic Unit
//   - u_mem    : 16x8 Register File / SRAM Wrapper
//   - u_uart   : UART TX/RX Serial Peripheral
//   - u_spi    : SPI Master Interface
//   - u_timer  : 8-bit Timer / PWM Generator
// =============================================================================
`timescale 1ns/1ps

module ctrl_block (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       scan_en,
    input  wire [1:0] mode_sel,
    input  wire       irq_in,
    output reg        irq_ack,
    output reg        sys_en,
    output reg  [1:0] active_mode
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            irq_ack     <= 1'b0;
            sys_en      <= 1'b0;
            active_mode <= 2'b00;
        end else begin
            sys_en      <= ~scan_en;
            active_mode <= mode_sel;
            irq_ack     <= irq_in;
        end
    end
endmodule

module mem_block (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       mem_we,
    input  wire       mem_re,
    input  wire [3:0] mem_addr,
    input  wire [7:0] mem_wdata,
    output reg  [7:0] mem_rdata,
    output reg        mem_ready
);
    reg [7:0] rf [0:15];
    integer i;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            mem_rdata <= 8'd0;
            mem_ready <= 1'b0;
            for (i = 0; i < 16; i = i + 1)
                rf[i] <= 8'd0;
        end else begin
            mem_ready <= (mem_we | mem_re);
            if (mem_we)
                rf[mem_addr] <= mem_wdata;
            if (mem_re)
                mem_rdata <= rf[mem_addr];
        end
    end
endmodule

module uart_block (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       uart_rx,
    input  wire       uart_tx_start,
    input  wire [7:0] uart_tx_data,
    output reg        uart_tx,
    output reg        uart_tx_busy,
    output reg        uart_rx_valid
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            uart_tx       <= 1'b1;
            uart_tx_busy  <= 1'b0;
            uart_rx_valid <= 1'b0;
        end else begin
            uart_rx_valid <= ~uart_rx;
            if (uart_tx_start) begin
                uart_tx      <= uart_tx_data[0];
                uart_tx_busy <= 1'b1;
            end else begin
                uart_tx      <= 1'b1;
                uart_tx_busy <= 1'b0;
            end
        end
    end
endmodule

module spi_block (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       spi_en,
    input  wire       spi_miso,
    output reg        spi_sclk,
    output reg        spi_cs_n,
    output reg        spi_mosi,
    output reg        spi_done
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            spi_sclk <= 1'b0;
            spi_cs_n <= 1'b1;
            spi_mosi <= 1'b0;
            spi_done <= 1'b0;
        end else if (spi_en) begin
            spi_sclk <= ~spi_sclk;
            spi_cs_n <= 1'b0;
            spi_mosi <= spi_miso;
            spi_done <= 1'b1;
        end else begin
            spi_cs_n <= 1'b1;
            spi_done <= 1'b0;
        end
    end
endmodule

module timer_block (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       tmr_en,
    input  wire [3:0] pwm_duty,
    output reg        pwm_out,
    output reg        tmr_overflow,
    output reg  [3:0] tmr_count
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            tmr_count    <= 4'd0;
            pwm_out      <= 1'b0;
            tmr_overflow <= 1'b0;
        end else if (tmr_en) begin
            tmr_count    <= tmr_count + 4'd1;
            pwm_out      <= (tmr_count < pwm_duty);
            tmr_overflow <= (tmr_count == 4'hF);
        end
    end
endmodule

module soc_top (
    // Global / Control (u_ctrl)
    input  wire       clk,
    input  wire       rst_n,
    input  wire       scan_en,
    input  wire [1:0] mode_sel,
    input  wire       irq_in,
    output wire       irq_ack,

    // ALU interface (u_alu)
    input  wire       alu_en,
    input  wire [7:0] alu_a,
    input  wire [7:0] alu_b,
    input  wire [2:0] alu_op,
    output wire [7:0] alu_out,
    output wire       alu_carry,
    output wire       alu_zero,

    // Memory / RegFile interface (u_mem)
    input  wire       mem_we,
    input  wire       mem_re,
    input  wire [3:0] mem_addr,
    input  wire [7:0] mem_wdata,
    output wire [7:0] mem_rdata,
    output wire       mem_ready,

    // UART interface (u_uart)
    input  wire       uart_rx,
    input  wire       uart_tx_start,
    output wire       uart_tx,
    output wire       uart_tx_busy,
    output wire       uart_rx_valid,

    // SPI interface (u_spi)
    input  wire       spi_en,
    input  wire       spi_miso,
    output wire       spi_sclk,
    output wire       spi_cs_n,
    output wire       spi_mosi,
    output wire       spi_done,

    // Timer / PWM interface (u_timer)
    input  wire       tmr_en,
    input  wire [3:0] pwm_duty,
    output wire       pwm_out,
    output wire       tmr_overflow
);

    wire       sys_en;
    wire [1:0] active_mode;
    wire       alu_ovf_unused;
    wire       alu_valid_unused;
    wire [3:0] tmr_count_unused;

    ctrl_block u_ctrl (
        .clk(clk),
        .rst_n(rst_n),
        .scan_en(scan_en),
        .mode_sel(mode_sel),
        .irq_in(irq_in),
        .irq_ack(irq_ack),
        .sys_en(sys_en),
        .active_mode(active_mode)
    );

    alu_8bit u_alu (
        .clk(clk),
        .rst_n(rst_n),
        .en(alu_en & sys_en),
        .op_a(alu_a),
        .op_b(alu_b),
        .opcode(alu_op),
        .result(alu_out),
        .carry_out(alu_carry),
        .zero_flag(alu_zero),
        .overflow_flag(alu_ovf_unused),
        .valid_out(alu_valid_unused)
    );

    mem_block u_mem (
        .clk(clk),
        .rst_n(rst_n),
        .mem_we(mem_we & sys_en),
        .mem_re(mem_re & sys_en),
        .mem_addr(mem_addr),
        .mem_wdata(mem_wdata),
        .mem_rdata(mem_rdata),
        .mem_ready(mem_ready)
    );

    uart_block u_uart (
        .clk(clk),
        .rst_n(rst_n),
        .uart_rx(uart_rx),
        .uart_tx_start(uart_tx_start & sys_en),
        .uart_tx_data(alu_out),
        .uart_tx(uart_tx),
        .uart_tx_busy(uart_tx_busy),
        .uart_rx_valid(uart_rx_valid)
    );

    spi_block u_spi (
        .clk(clk),
        .rst_n(rst_n),
        .spi_en(spi_en & sys_en),
        .spi_miso(spi_miso),
        .spi_sclk(spi_sclk),
        .spi_cs_n(spi_cs_n),
        .spi_mosi(spi_mosi),
        .spi_done(spi_done)
    );

    timer_block u_timer (
        .clk(clk),
        .rst_n(rst_n),
        .tmr_en(tmr_en & sys_en),
        .pwm_duty(pwm_duty),
        .pwm_out(pwm_out),
        .tmr_overflow(tmr_overflow),
        .tmr_count(tmr_count_unused)
    );

endmodule
