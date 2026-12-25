"""
Interactive Standalone HTML + SVG Visualizer.

Generates:
- Individual crisp SVG layout diagrams (baseline vs. optimized) for PPT/reports
- Standalone interactive HTML dashboard (`outputs/dashboard.html`) with:
  * Side-by-side floorplan + I/O pin + flyline comparison
  * Simulated Annealing convergence curve
  * Metric comparison bar charts (HPWL, Delay, Bus Spread, Crossings, Violations)
  * Searchable/filterable pin assignment table
"""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Dict, List, Tuple

from .floorplan import Floorplan, PinSlot
from .metrics import EvaluationMetrics
from .verilog_parser import ExtractedDesign

GROUP_COLORS = [
    "#2563eb",  # blue
    "#16a34a",  # green
    "#dc2626",  # red
    "#9333ea",  # purple
    "#ea580c",  # orange
    "#0891b2",  # cyan
    "#ca8a04",  # amber
    "#db2777",  # pink
]


def _color_map(blocks: List[str]) -> Dict[str, str]:
    return {b: GROUP_COLORS[i % len(GROUP_COLORS)] for i, b in enumerate(blocks)}


def render_floorplan_svg(
    title: str,
    design: ExtractedDesign,
    floorplan: Floorplan,
    assignment: Dict[str, PinSlot],
    size: int = 480,
    show_flylines: bool = True,
) -> str:
    pad = 58
    scale = (size - 2 * pad) / max(floorplan.die_w, floorplan.die_h)
    cmap = _color_map(design.blocks)

    def sx(x: float) -> float:
        return pad + x * scale

    def sy(y: float) -> float:
        # Flip Y so (0,0) is bottom-left like standard VLSI floorplans
        return size - pad - y * scale

    cx0, cy0, cx1, cy1 = floorplan.core_bounds
    parts: List[str] = [
        f'<svg viewBox="0 0 {size} {size}" width="100%" style="max-width:{size}px;background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;" xmlns="http://www.w3.org/2000/svg">',
        f'<text x="{size/2}" y="24" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-size="14" font-weight="700" fill="#0f172a">{html.escape(title)}</text>',
        # Die boundary
        f'<rect x="{sx(0):.1f}" y="{sy(floorplan.die_h):.1f}" width="{floorplan.die_w*scale:.1f}" height="{floorplan.die_h*scale:.1f}" fill="#f8fafc" stroke="#1e293b" stroke-width="2.2"/>',
        # Core boundary
        f'<rect x="{sx(cx0):.1f}" y="{sy(cy1):.1f}" width="{(cx1-cx0)*scale:.1f}" height="{(cy1-cy0)*scale:.1f}" fill="#f1f5f9" stroke="#64748b" stroke-width="1" stroke-dasharray="5,4"/>',
    ]

    # Side labels
    parts.append(f'<text x="{size/2}" y="{size-10}" text-anchor="middle" font-size="10" fill="#64748b" font-family="Segoe UI,Arial,sans-serif">SOUTH (metal2)</text>')
    parts.append(f'<text x="{size/2}" y="42" text-anchor="middle" font-size="10" fill="#64748b" font-family="Segoe UI,Arial,sans-serif">NORTH (metal2)</text>')

    # Blocks
    for bname, blk in floorplan.blocks.items():
        col = cmap.get(bname, "#334155")
        bx = sx(blk.x - blk.w / 2)
        by = sy(blk.y + blk.h / 2)
        bw = blk.w * scale
        bh = blk.h * scale
        parts.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
            f'rx="5" fill="{col}" fill-opacity="0.16" stroke="{col}" stroke-width="1.6"/>'
        )
        parts.append(
            f'<text x="{sx(blk.x):.1f}" y="{sy(blk.y)+4:.1f}" text-anchor="middle" '
            f'font-family="Segoe UI,Arial,sans-serif" font-size="10" font-weight="700" fill="{col}">{html.escape(bname)}</text>'
        )

    # Flylines
    if show_flylines:
        for pin in design.pins:
            slot = assignment[pin.name]
            cx, cy = floorplan.block_centroid(pin.connected_blocks)
            col = cmap.get(pin.group, "#475569")
            parts.append(
                f'<line x1="{sx(slot.x):.1f}" y1="{sy(slot.y):.1f}" x2="{sx(cx):.1f}" y2="{sy(cy):.1f}" '
                f'stroke="{col}" stroke-opacity="0.38" stroke-width="1.15"/>'
            )

    # Pins
    for pin in design.pins:
        slot = assignment[pin.name]
        col = cmap.get(pin.group, "#0f172a")
        px, py = sx(slot.x), sy(slot.y)
        tip = f"{pin.name} ({pin.direction}) | {slot.side} ({slot.x:.1f},{slot.y:.1f}) um | {slot.layer} -> {','.join(pin.connected_blocks)}"
        parts.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.0" fill="{col}" stroke="#ffffff" stroke-width="1">'
            f'<title>{html.escape(tip)}</title></circle>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def render_convergence_svg(cost_history: List[Tuple[int, float]], width: int = 520, height: int = 230) -> str:
    if not cost_history:
        return ""
    pl, pr, pt, pb = 62, 22, 28, 38
    xs = [p[0] for p in cost_history]
    ys = [p[1] for p in cost_history]
    xmin, xmax = min(xs), max(xs) or 1
    ymin, ymax = min(ys), max(ys)
    yrange = (ymax - ymin) or 1.0

    def tx(x: float) -> float:
        return pl + (x - xmin) / (xmax - xmin) * (width - pl - pr)

    def ty(y: float) -> float:
        return height - pb - (y - ymin) / yrange * (height - pt - pb)

    pts = " ".join(f"{tx(x):.1f},{ty(y):.1f}" for x, y in cost_history)
    return f"""
<svg viewBox="0 0 {width} {height}" width="100%" style="background:#fff;border:1px solid #e2e8f0;border-radius:10px;" xmlns="http://www.w3.org/2000/svg">
  <text x="{width/2}" y="18" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-size="13" font-weight="700" fill="#0f172a">Simulated Annealing Cost Convergence</text>
  <line x1="{pl}" y1="{pt}" x2="{pl}" y2="{height-pb}" stroke="#94a3b8" stroke-width="1.2"/>
  <line x1="{pl}" y1="{height-pb}" x2="{width-pr}" y2="{height-pb}" stroke="#94a3b8" stroke-width="1.2"/>
  <polyline fill="none" stroke="#2563eb" stroke-width="2.4" points="{pts}"/>
  <text x="{pl-6}" y="{pt+6}" text-anchor="end" font-size="10" fill="#475569" font-family="Segoe UI,Arial,sans-serif">{ymax:.0f}</text>
  <text x="{pl-6}" y="{height-pb}" text-anchor="end" font-size="10" fill="#475569" font-family="Segoe UI,Arial,sans-serif">{ymin:.0f}</text>
  <text x="{pl}" y="{height-18}" font-size="10" fill="#475569" font-family="Segoe UI,Arial,sans-serif">0</text>
  <text x="{width-pr}" y="{height-18}" text-anchor="end" font-size="10" fill="#475569" font-family="Segoe UI,Arial,sans-serif">{xmax} iters</text>
  <text x="{width/2}" y="{height-6}" text-anchor="middle" font-size="10" fill="#64748b" font-family="Segoe UI,Arial,sans-serif">Iteration</text>
</svg>
"""


def render_bar_chart_svg(title: str, labels: List[str], values: List[float], unit: str = "", width: int = 400, height: int = 230) -> str:
    pl, pr, pt, pb = 54, 16, 32, 46
    vmax = max(values) if values and max(values) > 0 else 1.0
    n = len(values)
    slot_w = (width - pl - pr) / max(1, n)
    bar_w = slot_w * 0.56
    bar_colors = ["#94a3b8", "#64748b", "#38bdf8", "#16a34a"]

    bars = []
    for i, (lbl, val) in enumerate(zip(labels, values)):
        bh = (val / vmax) * (height - pt - pb)
        x = pl + i * slot_w + (slot_w - bar_w) / 2
        y = height - pb - bh
        col = bar_colors[i % len(bar_colors)]
        short_lbl = lbl.replace(" Baseline", "").replace(" (Proposed)", "*")
        bars.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="4" fill="{col}"/>'
            f'<text x="{x+bar_w/2:.1f}" y="{y-5:.1f}" text-anchor="middle" font-size="10" font-weight="700" fill="#0f172a" font-family="Segoe UI,Arial,sans-serif">{val:.1f}</text>'
            f'<text x="{x+bar_w/2:.1f}" y="{height-pb+16:.1f}" text-anchor="middle" font-size="10" fill="#334155" font-family="Segoe UI,Arial,sans-serif">{html.escape(short_lbl)}</text>'
        )

    return f"""
<svg viewBox="0 0 {width} {height}" width="100%" style="background:#fff;border:1px solid #e2e8f0;border-radius:10px;" xmlns="http://www.w3.org/2000/svg">
  <text x="{width/2}" y="19" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-size="12.5" font-weight="700" fill="#0f172a">{html.escape(title)} {f"({unit})" if unit else ""}</text>
  <line x1="{pl}" y1="{pt}" x2="{pl}" y2="{height-pb}" stroke="#cbd5e1"/>
  <line x1="{pl}" y1="{height-pb}" x2="{width-pr}" y2="{height-pb}" stroke="#cbd5e1"/>
  {''.join(bars)}
</svg>
"""


def generate_dashboard_html(
    out_path: Path,
    results_by_design: List[Dict],
) -> None:
    """Create a rich, zero-dependency interactive HTML dashboard for all benchmarks."""
    sections_html = []
    for item in results_by_design:
        design: ExtractedDesign = item["design"]
        fp: Floorplan = item["floorplan"]
        metrics: List[EvaluationMetrics] = item["metrics"]
        baseline_assign = item["assignments"]["Sequential Baseline"]
        opt_assign = item["assignments"]["Simulated Annealing (Proposed)"]
        cost_history = item["cost_history"]

        seq_m = metrics[1]
        opt_m = metrics[-1]
        hpwl_impr = ((seq_m.total_hpwl_um - opt_m.total_hpwl_um) / max(1e-6, seq_m.total_hpwl_um)) * 100.0
        delay_impr = ((seq_m.est_worst_delay_ps - opt_m.est_worst_delay_ps) / max(1e-6, seq_m.est_worst_delay_ps)) * 100.0
        bus_impr = ((seq_m.bus_spread_avg_um - opt_m.bus_spread_avg_um) / max(1e-6, seq_m.bus_spread_avg_um)) * 100.0
        cross_impr = ((seq_m.flyline_crossings - opt_m.flyline_crossings) / max(1e-6, seq_m.flyline_crossings)) * 100.0

        svg_base = render_floorplan_svg(f"{design.top_module}: Sequential Baseline (HPWL {seq_m.total_hpwl_um:.0f} um)", design, fp, baseline_assign)
        svg_opt = render_floorplan_svg(f"{design.top_module}: Proposed SA Optimized (HPWL {opt_m.total_hpwl_um:.0f} um)", design, fp, opt_assign)
        svg_conv = render_convergence_svg(cost_history)

        labels = [m.strategy for m in metrics]
        svg_hpwl = render_bar_chart_svg("Total HPWL", labels, [m.total_hpwl_um for m in metrics], "um")
        svg_delay = render_bar_chart_svg("Est. Worst Delay", labels, [m.est_worst_delay_ps for m in metrics], "ps")
        svg_bus = render_bar_chart_svg("Avg Bus Spread", labels, [m.bus_spread_avg_um for m in metrics], "um")
        svg_cross = render_bar_chart_svg("Flyline Crossings", labels, [float(m.flyline_crossings) for m in metrics], "count")

        # Metrics table rows
        m_rows = []
        for m in metrics:
            highlight = ' style="background:#eff6ff;font-weight:600;"' if "Proposed" in m.strategy else ""
            m_rows.append(
                f"<tr{highlight}>"
                f"<td>{html.escape(m.strategy)}</td>"
                f"<td>{m.total_hpwl_um:.2f}</td>"
                f"<td>{m.weighted_hpwl_um:.2f}</td>"
                f"<td>{m.avg_wire_length_um:.2f}</td>"
                f"<td>{m.est_worst_delay_ps:.2f}</td>"
                f"<td>{m.bus_spread_avg_um:.2f}</td>"
                f"<td>{m.flyline_crossings}</td>"
                f"<td>{m.edge_balance_std:.2f}</td>"
                f"<td>{m.violations}</td>"
                f"</tr>"
            )

        # Pin table rows (optimized)
        p_rows = []
        for p in design.pins:
            s = opt_assign[p.name]
            cx, cy = fp.block_centroid(p.connected_blocks)
            wl = abs(s.x - cx) + abs(s.y - cy)
            p_rows.append(
                f"<tr><td><code>{html.escape(p.name)}</code></td>"
                f"<td>{html.escape(p.direction)}</td>"
                f"<td>{html.escape(p.group)}</td>"
                f"<td>{html.escape(s.side)}</td>"
                f"<td>({s.x:.1f}, {s.y:.1f})</td>"
                f"<td>{html.escape(s.layer)}</td>"
                f"<td>{wl:.1f}</td></tr>"
            )

        sections_html.append(f"""
<section class="card">
  <h2>Benchmark: <code>{html.escape(design.top_module)}</code> &nbsp;<span class="pill">{len(design.pins)} I/O Pins</span> <span class="pill">{len(design.blocks)} Sub-Blocks</span> <span class="pill">{fp.die_w:.0f}×{fp.die_h:.0f} µm Die</span></h2>
  <div class="kpi-row">
    <div class="kpi"><div class="kpi-val">{hpwl_impr:+.1f}%</div><div class="kpi-lbl">HPWL Wire Length Reduction</div></div>
    <div class="kpi"><div class="kpi-val">{delay_impr:+.1f}%</div><div class="kpi-lbl">Worst RC Delay Reduction</div></div>
    <div class="kpi"><div class="kpi-val">{bus_impr:+.1f}%</div><div class="kpi-lbl">Bus Spread Reduction</div></div>
    <div class="kpi"><div class="kpi-val">{cross_impr:+.1f}%</div><div class="kpi-lbl">Flyline Crossing Reduction</div></div>
    <div class="kpi green"><div class="kpi-val">{opt_m.violations}</div><div class="kpi-lbl">Constraint Violations</div></div>
  </div>
  <div class="grid-2">
    <div>{svg_base}</div>
    <div>{svg_opt}</div>
  </div>
  <div class="grid-2" style="margin-top:16px;">
    <div>{svg_conv}</div>
    <div class="grid-2">
      <div>{svg_hpwl}</div>
      <div>{svg_delay}</div>
    </div>
  </div>
  <div class="grid-2" style="margin-top:16px;">
    <div>{svg_bus}</div>
    <div>{svg_cross}</div>
  </div>
  <h3>Quantitative Comparison Table</h3>
  <div class="table-wrap">
    <table>
      <thead>
        <tr><th>Strategy</th><th>Total HPWL (µm)</th><th>Weighted HPWL</th><th>Avg WL (µm)</th><th>Worst Delay (ps)</th><th>Bus Spread (µm)</th><th>Crossings</th><th>Edge Std</th><th>Violations</th></tr>
      </thead>
      <tbody>{''.join(m_rows)}</tbody>
    </table>
  </div>
  <details style="margin-top:14px;">
    <summary style="cursor:pointer;font-weight:600;color:#1e40af;">Show Optimized Pin Assignment Table ({len(design.pins)} pins)</summary>
    <div class="table-wrap" style="margin-top:8px;">
      <table>
        <thead><tr><th>Pin</th><th>Dir</th><th>Group</th><th>Side</th><th>Location (µm)</th><th>Layer</th><th>WL to Block (µm)</th></tr></thead>
        <tbody>{''.join(p_rows)}</tbody>
      </table>
    </div>
  </details>
</section>
""")

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>VPD Project — Constraint-Aware Automated I/O Pin Assignment</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family:'Segoe UI',system-ui,Arial,sans-serif; background:#f1f5f9; color:#0f172a; }}
  header {{ background:linear-gradient(135deg,#0f172a,#1e3a8a); color:#fff; padding:26px 32px; }}
  header h1 {{ margin:0 0 6px 0; font-size:22px; }}
  header p {{ margin:0; opacity:0.88; font-size:13.5px; }}
  main {{ max-width:1280px; margin:22px auto; padding:0 18px 40px; }}
  .card {{ background:#fff; border-radius:14px; padding:22px; margin-bottom:24px; box-shadow:0 2px 10px rgba(15,23,42,0.06); border:1px solid #e2e8f0; }}
  .card h2 {{ margin:0 0 14px 0; font-size:18px; display:flex; align-items:center; flex-wrap:wrap; gap:8px; }}
  .pill {{ background:#e0e7ff; color:#1e40af; padding:2px 9px; border-radius:999px; font-size:11.5px; font-weight:600; }}
  .kpi-row {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin-bottom:18px; }}
  .kpi {{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:12px 14px; text-align:center; }}
  .kpi.green {{ background:#f0fdf4; border-color:#bbf7d0; }}
  .kpi-val {{ font-size:22px; font-weight:800; color:#1d4ed8; }}
  .kpi.green .kpi-val {{ color:#15803d; }}
  .kpi-lbl {{ font-size:11.5px; color:#475569; margin-top:2px; }}
  .grid-2 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(320px,1fr)); gap:14px; align-items:start; }}
  .table-wrap {{ overflow-x:auto; }}
  table {{ width:100%; border-collapse:collapse; font-size:12.5px; }}
  th, td {{ border:1px solid #e2e8f0; padding:7px 10px; text-align:left; }}
  th {{ background:#f1f5f9; font-weight:700; color:#334155; }}
  code {{ background:#f1f5f9; padding:1px 5px; border-radius:4px; font-size:12px; }}
  footer {{ text-align:center; font-size:12px; color:#64748b; padding:12px; }}
</style>
</head>
<body>
<header>
  <h1>Constraint-Aware Automated I/O Pin Assignment &amp; Optimization</h1>
  <p>VLSI Physical Design Project Dashboard &bull; Hari Hara Sudhan R (24VL0018) &amp; Krisanth M (24VL0027) &bull; Mentor: Dr. K. Thiruvengadam</p>
</header>
<main>
  {''.join(sections_html)}
</main>
<footer>Generated automatically by <code>run_project.py</code> &bull; Hover over any pin circle in the floorplan SVGs to inspect exact coordinates, layer, and block connectivity.</footer>
</body>
</html>
"""
    out_path.write_text(doc, encoding="utf-8")
