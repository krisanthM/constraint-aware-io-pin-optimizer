// =============================================================================
// Design: AES-128 Crypto Engine Top Wrapper (aes128_top)
// Sub-blocks:
//   - u_ctrl   : Round Controller & Handshake FSM
//   - u_keyexp : Key Expansion Engine
//   - u_sbox   : SubBytes S-Box Array
//   - u_mixcol : ShiftRows & MixColumns Datapath
//   - u_outbuf : Ciphertext Output Buffer & Status
// =============================================================================
`timescale 1ns/1ps

module aes128_top (
    // Control (u_ctrl)
    input  wire        clk,
    input  wire        rst_n,
    input  wire        start,
    input  wire        enc_dec_n,
    input  wire [1:0]  key_mode,
    output wire        busy,
    output wire        round_active,

    // Key Expansion (u_keyexp)
    input  wire [31:0] key_in,
    input  wire        key_load,
    output wire        key_ready,
    output wire [3:0]  round_idx,

    // S-Box / Plaintext Input (u_sbox)
    input  wire [31:0] data_in,
    input  wire        data_valid_in,
    output wire        data_ready_in,

    // MixColumns Debug / Parity (u_mixcol)
    output wire [3:0]  mix_parity,
    input  wire        bypass_mix,

    // Output Buffer (u_outbuf)
    output wire [31:0] data_out,
    output wire        data_valid_out,
    input  wire        data_ready_out,
    output wire        done_irq
);

    aes_ctrl u_ctrl (
        .clk(clk), .rst_n(rst_n),
        .start(start), .enc_dec_n(enc_dec_n), .key_mode(key_mode),
        .busy(busy), .round_active(round_active)
    );

    aes_keyexp u_keyexp (
        .clk(clk), .rst_n(rst_n),
        .key_in(key_in), .key_load(key_load),
        .key_ready(key_ready), .round_idx(round_idx)
    );

    aes_sbox u_sbox (
        .clk(clk), .rst_n(rst_n),
        .data_in(data_in), .data_valid_in(data_valid_in),
        .data_ready_in(data_ready_in)
    );

    aes_mixcol u_mixcol (
        .clk(clk), .rst_n(rst_n),
        .mix_parity(mix_parity), .bypass_mix(bypass_mix)
    );

    aes_outbuf u_outbuf (
        .clk(clk), .rst_n(rst_n),
        .data_out(data_out), .data_valid_out(data_valid_out),
        .data_ready_out(data_ready_out), .done_irq(done_irq)
    );

endmodule
