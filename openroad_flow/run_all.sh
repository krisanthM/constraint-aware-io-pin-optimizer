#!/usr/bin/env bash
# One-click runner for Linux / WSL2 / Docker with Yosys + OpenROAD installed
set -euo pipefail

echo "[1/4] Synthesizing soc_top with Yosys..."
yosys -s openroad_flow/synth.ys

echo "[2/4] Running Python Constraint-Aware I/O Pin Optimizer..."
python3 run_project.py --yosys-json outputs/soc_top/soc_top_yosys.json --top soc_top

echo "[3/4] Running OpenROAD evaluation (BASELINE)..."
PIN_MODE=baseline openroad -exit openroad_flow/run_openroad.tcl

echo "[4/4] Running OpenROAD evaluation (OPTIMIZED)..."
PIN_MODE=optimized openroad -exit openroad_flow/run_openroad.tcl

echo "Done! Compare baseline vs. optimized reports in outputs/soc_top/ and open outputs/dashboard.html"
