// =============================================================================
// Design: Mini RISC-V 32-bit Core Top Wrapper (riscv_mini_top)
// Sub-blocks:
//   - u_fetch   : Instruction Fetch Unit (PC / I-Cache iface)
//   - u_decode  : Instruction Decoder & Branch Control
//   - u_regfile : 32x32 Register File Interface
//   - u_alu     : Execution / ALU Datapath
//   - u_lsu     : Load/Store Memory Interface
//   - u_csr     : Control & Status / Interrupt Unit
// =============================================================================
`timescale 1ns/1ps

module riscv_mini_top (
    // Global / CSR (u_csr)
    input  wire        clk,
    input  wire        rst_n,
    input  wire        ext_irq,
    input  wire        timer_irq,
    input  wire        halt_req,
    output wire        irq_ack,
    output wire        trap_flag,

    // Instruction Fetch (u_fetch)
    output wire [15:0] imem_addr,
    input  wire [15:0] imem_rdata,
    output wire        imem_req,
    input  wire        imem_valid,

    // Decoder / Branch Control (u_decode)
    input  wire [3:0]  branch_hint,
    input  wire        stall_in,
    output wire        branch_taken,
    output wire        decode_err,

    // Register File Debug Port (u_regfile)
    input  wire [4:0]  dbg_raddr,
    output wire [7:0]  dbg_rdata,
    input  wire        dbg_we,

    // ALU / Execution Telemetry (u_alu)
    output wire [15:0] alu_result,
    output wire        alu_zero,
    output wire        alu_ovf,

    // Load/Store Data Memory (u_lsu)
    output wire [11:0] dmem_addr,
    output wire [7:0]  dmem_wdata,
    input  wire [7:0]  dmem_rdata,
    output wire        dmem_we,
    output wire        dmem_re,
    input  wire        dmem_ready
);

    wire [15:0] pc_next;
    wire [15:0] exec_data;
    wire        mem_busy;

    rv_csr u_csr (
        .clk(clk), .rst_n(rst_n),
        .ext_irq(ext_irq), .timer_irq(timer_irq), .halt_req(halt_req),
        .irq_ack(irq_ack), .trap_flag(trap_flag)
    );

    rv_fetch u_fetch (
        .clk(clk), .rst_n(rst_n),
        .imem_addr(imem_addr), .imem_rdata(imem_rdata),
        .imem_req(imem_req), .imem_valid(imem_valid),
        .pc_next(pc_next)
    );

    rv_decode u_decode (
        .clk(clk), .rst_n(rst_n),
        .branch_hint(branch_hint), .stall_in(stall_in),
        .branch_taken(branch_taken), .decode_err(decode_err)
    );

    rv_regfile u_regfile (
        .clk(clk), .rst_n(rst_n),
        .dbg_raddr(dbg_raddr), .dbg_rdata(dbg_rdata), .dbg_we(dbg_we)
    );

    rv_alu u_alu (
        .clk(clk), .rst_n(rst_n),
        .alu_result(alu_result), .alu_zero(alu_zero), .alu_ovf(alu_ovf),
        .exec_data(exec_data)
    );

    rv_lsu u_lsu (
        .clk(clk), .rst_n(rst_n),
        .dmem_addr(dmem_addr), .dmem_wdata(dmem_wdata), .dmem_rdata(dmem_rdata),
        .dmem_we(dmem_we), .dmem_re(dmem_re), .dmem_ready(dmem_ready),
        .mem_busy(mem_busy)
    );

endmodule
