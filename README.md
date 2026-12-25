# PinOpt Studio — Constraint-Aware Automated I/O Pin Assignment for VLSI Physical Design

Automated, constraint-aware I/O pin assignment and optimization framework with an interactive **Live Studio Web App**, Python optimization CLI, verified Verilog RTL benchmarks, and ready-to-run **Yosys + OpenROAD** scripts.

> **Team:** Hari Hara Sudhan R (24VL0018) & Krisanth M (24VL0027)  
> **Mentor:** Dr. K. Thiruvengadam  
> **Department:** Electronics Engineering (VLSI Design & Technology), Chennai Institute of Technology

---

## Features

- **PinOpt EDA Workbench (`studio/index.html`)** — Realistic, OpenROAD/KLayout-style docked CAD interface (upload-only, zero presets, works offline & on GitHub Pages):
  - **Open / Drag & Drop ANY Verilog (`.v` / `.sv`) or Yosys JSON (`.json`) netlist** (sample designs included in `inputs/`)
  - **Authentic Physical Layout Rendering:** X/Y micrometer rulers, standard-cell row striping, PDN grid, corner keep-out hazard zones, macro placement halos with pin-1 markers, rectangular metal I/O pads (`metal2` / `metal3`) seated flush on the die boundary, and orthogonal Manhattan routing with via markers
  - **Layer Visibility Panel** + mouse-wheel **Zoom & Pan** + live `(X, Y)` cursor readout in µm
  - **Live Animated Simulated Annealing** with convergence curve, Split Compare slider, and congestion heatmap
  - **OpenROAD-Style TCL / Log Console** + searchable pin coordinate table
  - **One-Click Exports:** OpenROAD `.tcl`, DEF 5.8 `.def`, `.csv`, and printable layout
- **Python CLI Engine (`run_project.py`)** — Compares 4 algorithms across all benchmarks (`Random`, `Sequential`, `Greedy`, and **Simulated Annealing**)
- **Sample Inputs (`inputs/`)** — 5 ready-to-upload Verilog files: `alu_8bit.v`, `soc_top.v`, `riscv_mini_top.v`, `aes128_top.v`, `iot_sensor_hub.v`
- **Verified RTL Testbenches (`rtl/tb/`)** — Self-checking testbenches verified in Icarus Verilog (`8/8` and `6/6` passed)
- **OpenROAD & Yosys Flow (`openroad_flow/`)** — Drop-in scripts for full physical-design & STA evaluation on Linux/WSL2/Docker.

---

## Repository Structure

```text
VPD-Project/
├── studio/
│   └── index.html              # Live Interactive PinOpt Studio (GitHub Pages ready)
├── inputs/                     # Ready-to-upload sample Verilog files
│   ├── alu_8bit.v              # 34 I/O pins
│   ├── soc_top.v               # 78 I/O pins
│   ├── iot_sensor_hub.v        # 54 I/O pins (I2C, SPI, ADC, GPIO)
│   ├── riscv_mini_top.v        # 111 I/O pins
│   └── aes128_top.v            # 120 I/O pins
├── rtl/
│   ├── alu_8bit.v              # 8-bit ALU (34 I/O pins)
│   ├── soc_top.v               # Multi-block Mini-SoC (78 I/O pins)
│   ├── riscv_mini_top.v        # Mini RISC-V Core wrapper (107 I/O pins)
│   ├── aes128_top.v            # AES-128 Crypto Engine wrapper (116 I/O pins)
│   └── tb/
│       ├── tb_alu_8bit.v       # Self-checking testbench
│       └── tb_soc_top.v        # Self-checking testbench
├── src/
│   ├── verilog_parser.py       # Verilog RTL & Yosys JSON extractor
│   ├── floorplan.py            # Die/core bounds, blocks, slots, DRC rules
│   ├── pin_optimizer.py        # Random, Sequential, Greedy & Simulated Annealing
│   ├── metrics.py              # HPWL, Elmore RC delay, crossings, violations
│   ├── exporters.py            # OpenROAD TCL, DEF 5.8, CSV/JSON exporters
│   └── visualizer.py           # Static SVG & batch HTML dashboard generator
├── openroad_flow/
│   ├── synth.ys                # Yosys synthesis script
│   ├── run_openroad.tcl        # OpenROAD floorplan/pin/route/STA script
│   └── run_all.sh              # One-click runner for Linux / WSL2 / Docker
├── docs/
│   └── VPD_Presentation.pptx   # Project presentation
├── outputs/                    # Generated TCL, DEF, CSV, JSON, SVG & dashboard
├── launch_studio.py            # Opens PinOpt Studio in your default browser
├── run_project.py              # Runs all benchmarks & generates outputs/
└── .gitignore
```

---

## Quick Start

### 1. Launch the Live Interactive Studio (Best for Demos)
```bash
python launch_studio.py
```
*(Or simply double-click `studio/index.html` in any browser!)*

### 2. Run the Full Python Batch Pipeline (All 4 Benchmarks)
```bash
python run_project.py
```
Generated reports and OpenROAD files are saved under `outputs/`.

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
