# =============================================================================
# OpenROAD Physical Design Evaluation Script
# Compares Baseline vs. Optimized I/O Pin Assignment inside OpenROAD
#
# Usage (inside OpenROAD / OpenROAD-flow-scripts / OpenLane environment):
#   openroad -exit openroad_flow/run_openroad.tcl
# =============================================================================

set design   "soc_top"
set mode     [expr {[info exists ::env(PIN_MODE)] ? $::env(PIN_MODE) : "optimized"}]
set netlist  "outputs/${design}/${design}_synth.v"
set pin_tcl  "outputs/${design}/io_constraints_${mode}.tcl"
set out_def  "outputs/${design}/${design}_${mode}_routed.def"

# Update these 2 paths to match your installed PDK (e.g., nangate45 or sky130hd)
set tech_lef "$::env(PDK_TECH_LEF)"
set cell_lef "$::env(PDK_CELL_LEF)"
set liberty  "$::env(PDK_LIBERTY)"

read_lef $tech_lef
read_lef $cell_lef
read_liberty $liberty
read_verilog $netlist
link_design $design

# Basic timing constraint (100 MHz clock)
create_clock -name clk -period 10.0 [get_ports clk]

# Floorplan matching the Python optimizer die dimensions
initialize_floorplan -die_area {0 0 184 184} -core_area {14 14 170 170} -site FreePDK45_38x28_10R_NP_162NW_34O

# Apply generated I/O pin assignment (baseline or optimized)
if {$mode eq "optimized" || $mode eq "baseline"} {
    puts "Applying ${mode} I/O pin constraints from: ${pin_tcl}"
    source $pin_tcl
} else {
    place_pins -hor_layers metal2 -ver_layers metal3
}

# Placement & Global Routing
global_placement -density 0.55
detailed_placement
global_route -guide_file outputs/${design}/${design}_${mode}.guide

# Report key physical-design metrics for comparison
puts "===== METRICS REPORT (${mode}) ====="
report_worst_slack -max
report_tns
report_wns
report_wire_length -summary

write_def $out_def
puts "Saved routed DEF to: ${out_def}"
