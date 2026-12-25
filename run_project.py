"""
Master End-to-End Pipeline Runner
Constraint-Aware Automated I/O Pin Assignment and Optimization for VLSI Physical Design

Runs:
1. Parses Verilog RTL (or Yosys JSON netlist if --yosys-json is supplied)
2. Extracts I/O pins, bus groups, sub-blocks, and connectivity graph
3. Builds physical floorplan & boundary/spacing/keep-out constraints
4. Evaluates 4 pin assignment strategies:
   - Random Baseline
   - Sequential Baseline
   - Greedy Connectivity Grouping
   - Simulated Annealing (Proposed Algorithm)
5. Exports OpenROAD TCL pin constraints, DEF 5.8 PINS file, CSV/JSON reports
6. Generates crisp SVG layout diagrams + interactive HTML dashboard
"""
from __future__ import annotations

import argparse
import webbrowser
from pathlib import Path
from typing import Dict, List

from src.exporters import (
    export_def_pins,
    export_metrics_comparison,
    export_openroad_tcl,
    export_pin_csv,
)
from src.floorplan import build_floorplan
from src.metrics import evaluate_assignment
from src.pin_optimizer import (
    greedy_connectivity_assignment,
    random_baseline,
    sequential_baseline,
    simulated_annealing_optimize,
)
from src.verilog_parser import parse_verilog, parse_yosys_json
from src.visualizer import generate_dashboard_html, render_floorplan_svg

ROOT = Path(__file__).resolve().parent


def run_benchmark(
    source_path: Path,
    top_module: str,
    iterations: int = 8000,
    is_yosys_json: bool = False,
) -> Dict:
    print(f"\n{'=' * 72}")
    print(f"Processing Design: {top_module} ({source_path.name})")
    print(f"{'=' * 72}")

    design = (
        parse_yosys_json(source_path, top_module=top_module)
        if is_yosys_json
        else parse_verilog(source_path, top_module=top_module)
    )
    fp = build_floorplan(design.top_module, design.blocks, len(design.pins))
    print(
        f"  Extracted {len(design.pins)} I/O pins | {len(design.blocks)} sub-blocks | "
        f"Die: {fp.die_w:.0f} x {fp.die_h:.0f} um | Legal slots: {len(fp.slots)}"
    )

    assignments = {
        "Random Baseline": random_baseline(design, fp, seed=42),
        "Sequential Baseline": sequential_baseline(design, fp),
        "Greedy Connectivity": greedy_connectivity_assignment(design, fp),
    }

    sa_res = simulated_annealing_optimize(design, fp, iterations=iterations, seed=42)
    assignments["Simulated Annealing (Proposed)"] = sa_res.assignment

    metrics_list = []
    for name, assign in assignments.items():
        m = evaluate_assignment(name, design, fp, assign)
        metrics_list.append(m)
        print(
            f"  [{name:<30}] HPWL={m.total_hpwl_um:8.1f} um | "
            f"WorstDly={m.est_worst_delay_ps:5.2f} ps | "
            f"BusSprd={m.bus_spread_avg_um:6.1f} um | "
            f"Cross={m.flyline_crossings:4d} | Viol={m.violations}"
        )

    out_dir = ROOT / "outputs" / design.top_module
    out_dir.mkdir(parents=True, exist_ok=True)

    # Export OpenROAD & DEF artifacts for both Sequential Baseline and Optimized
    export_openroad_tcl(
        out_dir / "io_constraints_baseline.tcl",
        design, fp, assignments["Sequential Baseline"], tag="baseline",
    )
    export_openroad_tcl(
        out_dir / "io_constraints_optimized.tcl",
        design, fp, assignments["Simulated Annealing (Proposed)"], tag="optimized",
    )
    export_def_pins(
        out_dir / "pins_baseline.def",
        design, fp, assignments["Sequential Baseline"],
    )
    export_def_pins(
        out_dir / "pins_optimized.def",
        design, fp, assignments["Simulated Annealing (Proposed)"],
    )
    export_pin_csv(
        out_dir / "pin_assignment_optimized.csv",
        design, fp, assignments["Simulated Annealing (Proposed)"],
    )
    export_metrics_comparison(out_dir, metrics_list)

    # Save standalone SVG diagrams for PPT/report embedding
    (out_dir / "layout_baseline.svg").write_text(
        render_floorplan_svg(
            f"{design.top_module} — Sequential Baseline", design, fp, assignments["Sequential Baseline"]
        ),
        encoding="utf-8",
    )
    (out_dir / "layout_optimized.svg").write_text(
        render_floorplan_svg(
            f"{design.top_module} — Proposed SA Optimized", design, fp, assignments["Simulated Annealing (Proposed)"]
        ),
        encoding="utf-8",
    )

    seq_m = metrics_list[1]
    opt_m = metrics_list[-1]
    print(f"\n  --> Improvement vs. Sequential Baseline:")
    print(f"      HPWL Wire Length : {((seq_m.total_hpwl_um - opt_m.total_hpwl_um) / max(1e-6, seq_m.total_hpwl_um)) * 100:+.1f}%")
    print(f"      Est. Worst Delay : {((seq_m.est_worst_delay_ps - opt_m.est_worst_delay_ps) / max(1e-6, seq_m.est_worst_delay_ps)) * 100:+.1f}%")
    print(f"      Bus Spread       : {((seq_m.bus_spread_avg_um - opt_m.bus_spread_avg_um) / max(1e-6, seq_m.bus_spread_avg_um)) * 100:+.1f}%")
    print(f"      Flyline Crossings: {((seq_m.flyline_crossings - opt_m.flyline_crossings) / max(1e-6, seq_m.flyline_crossings)) * 100:+.1f}%")
    print(f"      Violations       : {opt_m.violations}")
    print(f"  --> Saved artifacts to: {out_dir}")

    return {
        "design": design,
        "floorplan": fp,
        "assignments": assignments,
        "metrics": metrics_list,
        "cost_history": sa_res.cost_history,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Constraint-Aware Automated I/O Pin Assignment Framework")
    parser.add_argument("--studio", action="store_true", help="Open the interactive PinOpt EDA workbench in your browser")
    parser.add_argument("--iterations", type=int, default=8000, help="Simulated annealing iterations per design")
    parser.add_argument("--yosys-json", type=str, default=None, help="Optional Yosys write_json netlist path")
    parser.add_argument("--top", type=str, default=None, help="Top module name when using --yosys-json")
    args = parser.parse_args()

    if args.studio:
        studio_html = ROOT / "studio" / "index.html"
        print(f"Opening PinOpt EDA Workbench: {studio_html}")
        webbrowser.open(studio_html.as_uri())
        return

    results: List[Dict] = []
    if args.yosys_json:
        jpath = Path(args.yosys_json)
        results.append(run_benchmark(jpath, args.top or jpath.stem, args.iterations, is_yosys_json=True))
    else:
        benchmarks = [
            (ROOT / "rtl" / "alu_8bit.v", "alu_8bit"),
            (ROOT / "rtl" / "soc_top.v", "soc_top"),
            (ROOT / "rtl" / "riscv_mini_top.v", "riscv_mini_top"),
            (ROOT / "rtl" / "aes128_top.v", "aes128_top"),
        ]
        for vpath, top in benchmarks:
            results.append(run_benchmark(vpath, top, args.iterations, is_yosys_json=False))

    dash_path = ROOT / "outputs" / "dashboard.html"
    generate_dashboard_html(dash_path, results)
    print(f"\n{'=' * 72}")
    print(f"DONE! Interactive dashboard generated at: {dash_path}")
    print(f"{'=' * 72}\n")


if __name__ == "__main__":
    main()
