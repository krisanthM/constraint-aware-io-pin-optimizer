// =============================================================================
// Sample Input: Multi-Peripheral IoT Sensor Hub (iot_sensor_hub)
// Ready to upload into PinOpt EDA or run through openroad_flow/
// =============================================================================
`timescale 1ns/1ps

module iot_sensor_hub (
    // Clock & Power Control (u_pwr)
    input  wire       clk,
    input  wire       rst_n,
    input  wire       sleep_req,
    output wire       pwr_ok,
    output wire       wakeup_irq,

    // I2C Sensor Bus (u_i2c)
    input  wire       i2c_scl_in,
    input  wire       i2c_sda_in,
    output wire       i2c_scl_oe,
    output wire       i2c_sda_oe,
    output wire       i2c_done,

    // SPI Flash Interface (u_spi)
    input  wire       spi_miso,
    output wire       spi_mosi,
    output wire       spi_sclk,
    output wire       spi_cs_n,
    input  wire       spi_en,

    // ADC Data Acquisition (u_adc)
    input  wire [9:0] adc_data,
    input  wire       adc_eoc,
    output wire       adc_soc,
    output wire [2:0] adc_ch_sel,

    // GPIO Bank (u_gpio)
    input  wire [7:0] gpio_in,
    output wire [7:0] gpio_out,
    output wire [7:0] gpio_oe
);

    pwr_ctrl u_pwr (.clk(clk), .rst_n(rst_n), .sleep_req(sleep_req), .pwr_ok(pwr_ok), .wakeup_irq(wakeup_irq));
    i2c_master u_i2c (.clk(clk), .rst_n(rst_n), .i2c_scl_in(i2c_scl_in), .i2c_sda_in(i2c_sda_in), .i2c_scl_oe(i2c_scl_oe), .i2c_sda_oe(i2c_sda_oe), .i2c_done(i2c_done));
    spi_master u_spi (.clk(clk), .rst_n(rst_n), .spi_miso(spi_miso), .spi_mosi(spi_mosi), .spi_sclk(spi_sclk), .spi_cs_n(spi_cs_n), .spi_en(spi_en));
    adc_iface u_adc (.clk(clk), .rst_n(rst_n), .adc_data(adc_data), .adc_eoc(adc_eoc), .adc_soc(adc_soc), .adc_ch_sel(adc_ch_sel));
    gpio_bank u_gpio (.clk(clk), .rst_n(rst_n), .gpio_in(gpio_in), .gpio_out(gpio_out), .gpio_oe(gpio_oe));

endmodule
