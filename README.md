# Constraint-Aware I/O Pin Optimizer

Automated, constraint-aware I/O pin assignment and optimization framework for VLSI physical design. Features an OpenROAD/KLayout-style interactive **EDA Workbench** (`studio/index.html`), a Python optimization CLI, Verilog RTL & Yosys JSON parsing, DEF 5.8 / OpenROAD TCL exporters, and ready-to-run **Yosys + OpenROAD** scripts.

---

## Visual Preview (Baseline vs. Optimized)

### Mini RISC-V Core (`riscv_mini_top` — 111 I/O Pins, 6 Macros)
| Sequential Baseline (Before) | Simulated Annealing Optimized (After) |
| :---: | :---: |
| ![riscv_mini_top baseline](outputs/riscv_mini_top/layout_baseline.svg) | ![riscv_mini_top optimized](outputs/riscv_mini_top/layout_optimized.svg) |

### Mini-SoC (`soc_top` — 78 I/O Pins, 6 Macros)
| Sequential Baseline (Before) | Simulated Annealing Optimized (After) |
| :---: | :---: |
| ![soc_top baseline](outputs/soc_top/layout_baseline.svg) | ![soc_top optimized](outputs/soc_top/layout_optimized.svg) |

---

## Benchmark Results (vs. Sequential Baseline)

| Design | I/O Pins | Sub-Blocks | Total HPWL Reduction | Worst RC Delay Reduction | Flyline Crossing Reduction | DRC Violations |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `alu_8bit` | 34 | 4 | **-4.3%** | **-4.9%** | `0 → 0` | **0** |
| `soc_top` | 78 | 6 | **-42.1%** | **-43.7%** | **-98.9%** (`352 → 4`) | **0** |
| `riscv_mini_top` | 111 | 6 | **-58.2%** | **-55.4%** | **-99.3%** (`1777 → 12`) | **0** |
| `aes128_top` | 120 | 5 | **-55.3%** | **-50.5%** | **-99.4%** (`1079 → 7`) | **0** |

---

## Features

- **Interactive EDA Workbench (`studio/index.html`)** — Upload-only, zero-dependency CAD UI (runs offline or on GitHub Pages):
  - Drag & drop any Verilog (`.v` / `.sv`) or Yosys JSON (`.json`) netlist
  - X/Y micrometer rulers, standard-cell row striping, PDN mesh, corner keep-out hazard zones, macro halos & pin-1 chamfer markers
  - Rectangular metal I/O pads (`metal2` horizontal / `metal3` vertical) with orthogonal Manhattan routing and via markers
  - Layer visibility panel, mouse-wheel zoom & pan, live `(X, Y µm)` cursor coordinates, congestion heatmap, Split Compare slider, and OpenROAD-style TCL console
  - Interactive physical rule sliders and per-block side locks (`N` / `S` / `E` / `W`)
  - One-click export to OpenROAD `.tcl`, DEF 5.8 `.def`, `.csv`, and printable layout
- **Python CLI Engine (`run_project.py`)** — Compares 4 placement strategies (`Random`, `Sequential`, `Greedy Connectivity`, and `Simulated Annealing`) across all designs and exports complete artifacts
- **Sample Inputs (`inputs/`)** — 5 ready-to-upload Verilog designs (`alu_8bit.v`, `iot_sensor_hub.v`, `soc_top.v`, `riscv_mini_top.v`, `aes128_top.v`)
- **Verified RTL Testbenches (`rtl/tb/`)** — Self-checking testbenches verified with Icarus Verilog (`alu_8bit`: `8/8` passed, `soc_top`: `6/6` passed)
- **OpenROAD & Yosys Flow (`openroad_flow/`)** — Drop-in synthesis, floorplan, pin placement, routing, and STA scripts for Linux / WSL2 / Docker

---

## Repository Structure

```text
constraint-aware-io-pin-optimizer/
├── studio/
│   └── index.html              # Interactive EDA Workbench (GitHub Pages ready)
├── inputs/                     # Ready-to-upload sample Verilog files
│   ├── alu_8bit.v              # 34 I/O pins
│   ├── iot_sensor_hub.v        # 54 I/O pins (I2C, SPI, ADC, GPIO)
│   ├── soc_top.v               # 78 I/O pins
│   ├── riscv_mini_top.v        # 111 I/O pins
│   └── aes128_top.v            # 120 I/O pins
├── rtl/
│   ├── alu_8bit.v
│   ├── soc_top.v
│   ├── riscv_mini_top.v
│   ├── aes128_top.v
│   └── tb/
│       ├── tb_alu_8bit.v
│       └── tb_soc_top.v
├── src/
│   ├── verilog_parser.py       # Verilog RTL & Yosys JSON extractor
│   ├── floorplan.py            # Die/core bounds, blocks, slots, DRC rules
│   ├── pin_optimizer.py        # Random, Sequential, Greedy & Simulated Annealing
│   ├── metrics.py              # HPWL, Elmore RC delay, crossings, violations
│   ├── exporters.py            # OpenROAD TCL, DEF 5.8, CSV/JSON exporters
│   └── visualizer.py           # SVG & batch HTML dashboard generator
├── openroad_flow/
│   ├── synth.ys                # Yosys synthesis script
│   ├── run_openroad.tcl        # OpenROAD floorplan/pin/route/STA script
│   └── run_all.sh              # One-click runner for Linux / WSL2 / Docker
├── outputs/                    # Generated TCL, DEF, CSV, JSON, SVG & dashboard
├── launch_studio.py            # Opens the EDA workbench in your default browser
├── run_project.py              # Runs all benchmarks & regenerates outputs/
├── LICENSE                     # MIT License
└── .gitignore
```

---

## Quick Start

### 1. Launch the Interactive EDA Workbench
```bash
python launch_studio.py
```
*(Or open `studio/index.html` directly in any browser and upload a `.v` or `.json` file from `inputs/`.)*

### 2. Run the Python Batch Pipeline
```bash
python run_project.py
```

### 3. Run Verilog Functional Simulations (Icarus Verilog)
```bash
iverilog -o outputs/tb_alu_8bit.vvp rtl/alu_8bit.v rtl/tb/tb_alu_8bit.v && vvp outputs/tb_alu_8bit.vvp
iverilog -o outputs/tb_soc_top.vvp rtl/alu_8bit.v rtl/soc_top.v rtl/tb/tb_soc_top.v && vvp outputs/tb_soc_top.vvp
```

### 4. Run Inside OpenROAD (Optional — Linux / WSL2 / Docker)
```bash
export PDK_TECH_LEF=/path/to/tech.lef
export PDK_CELL_LEF=/path/to/cell.lef
export PDK_LIBERTY=/path/to/liberty.lib
bash openroad_flow/run_all.sh
```

---

## License

This project is licensed under the [MIT License](LICENSE).
