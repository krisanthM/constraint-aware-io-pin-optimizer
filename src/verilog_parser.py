"""
Netlist & Verilog RTL I/O Extractor and Connectivity Analyzer.

Supports:
1. Synthesizable Verilog RTL (.v) — parses top module ports, bit widths,
   sub-module instances, and port-to-instance connectivity nets.
2. Yosys JSON netlist (.json) — directly reads `write_json` output from Yosys
   for seamless integration with the open-source Yosys -> OpenROAD flow.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class IOPin:
    name: str                  # e.g., "alu_a[3]" or "clk"
    bus_name: str              # e.g., "alu_a" or "clk"
    bit_index: Optional[int]   # e.g., 3 or None for scalar
    direction: str             # "input" | "output" | "inout"
    group: str = "misc"        # connectivity/functional group (e.g., "u_alu")
    connected_blocks: List[str] = field(default_factory=list)
    weight: float = 1.0        # timing/criticality weight (clk/rst higher)
    preferred_layer: str = "metal3"
    locked_side: Optional[str] = None  # optional constraint: N, S, E, W


@dataclass
class MacroBlock:
    name: str
    x: float  # center X in um
    y: float  # center Y in um
    w: float  # width in um
    h: float  # height in um
    kind: str = "logic"


@dataclass
class ExtractedDesign:
    top_module: str
    source_path: str
    pins: List[IOPin]
    blocks: List[str]
    pin_to_block_edges: List[Tuple[str, str, float]]  # (pin_name, block_name, weight)


def _strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//.*", "", text)
    return text


def _expand_range(range_str: Optional[str]) -> List[Optional[int]]:
    if not range_str:
        return [None]
    m = re.match(r"\[\s*(\d+)\s*:\s*(\d+)\s*\]", range_str.strip())
    if not m:
        return [None]
    hi, lo = int(m.group(1)), int(m.group(2))
    step = -1 if hi >= lo else 1
    return list(range(hi, lo + step, step))


def _infer_signal_weight(bus_name: str, direction: str) -> float:
    low = bus_name.lower()
    if low in ("clk", "clock"):
        return 3.0
    if low in ("rst", "rst_n", "reset", "reset_n"):
        return 2.5
    if "irq" in low or "valid" in low or "ready" in low:
        return 1.6
    if "sclk" in low or "cs_n" in low:
        return 1.5
    if direction == "output":
        return 1.15
    return 1.0


def _infer_layer(direction: str, side: Optional[str] = None) -> str:
    if side in ("N", "S"):
        return "metal2"
    if side in ("E", "W"):
        return "metal3"
    return "metal2" if direction == "input" else "metal3"


def parse_verilog(verilog_path: str | Path, top_module: Optional[str] = None) -> ExtractedDesign:
    """Parse Verilog RTL file to extract I/O pins and sub-block connectivity."""
    path = Path(verilog_path)
    raw = _strip_comments(path.read_text(encoding="utf-8", errors="ignore"))

    modules: Dict[str, Tuple[str, str]] = {}
    mod_pattern = re.compile(
        r"\bmodule\s+(\w+)\s*\((.*?)\)\s*;(.*?)\bendmodule\b",
        flags=re.S,
    )
    for m in mod_pattern.finditer(raw):
        modules[m.group(1)] = (m.group(2), m.group(3))

    if not modules:
        raise ValueError(f"No Verilog modules found in {path}")

    if top_module is None:
        top_module = path.stem if path.stem in modules else list(modules.keys())[-1]
    if top_module not in modules:
        raise ValueError(f"Top module '{top_module}' not found. Available: {list(modules.keys())}")

    port_hdr, body = modules[top_module]

    # Parse ANSI port declarations
    port_re = re.compile(
        r"\b(input|output|inout)\s+(?:wire\s+|reg\s+|logic\s+)?"
        r"(\[\s*\d+\s*:\s*\d+\s*\])?\s*(\w+)"
    )
    pins: List[IOPin] = []
    bus_to_pins: Dict[str, List[IOPin]] = {}
    for m in port_re.finditer(port_hdr):
        direction, rng, bus_name = m.group(1), m.group(2), m.group(3)
        bits = _expand_range(rng)
        w = _infer_signal_weight(bus_name, direction)
        for b in bits:
            pname = f"{bus_name}[{b}]" if b is not None else bus_name
            pin = IOPin(
                name=pname,
                bus_name=bus_name,
                bit_index=b,
                direction=direction,
                weight=w,
                preferred_layer=_infer_layer(direction),
            )
            pins.append(pin)
            bus_to_pins.setdefault(bus_name, []).append(pin)

    # Parse sub-module instantiations inside top module
    known_submods = set(modules.keys()) - {top_module}
    blocks: List[str] = []
    inst_re = re.compile(r"\b(\w+)\s+(\w+)\s*\((.*?)\)\s*;", flags=re.S)
    port_conn_re = re.compile(r"\.\w+\s*\(([^)]*)\)")

    pin_to_block_edges: List[Tuple[str, str, float]] = []
    for m in inst_re.finditer(body):
        mod_type, inst_name, conns = m.group(1), m.group(2), m.group(3)
        if mod_type in known_submods or inst_name.startswith("u_"):
            blocks.append(inst_name)
            for cm in port_conn_re.finditer(conns):
                expr = cm.group(1)
                for ident in re.findall(r"\b[a-zA-Z_]\w*\b", expr):
                    if ident in bus_to_pins:
                        for p in bus_to_pins[ident]:
                            if inst_name not in p.connected_blocks:
                                p.connected_blocks.append(inst_name)
                                pin_to_block_edges.append((p.name, inst_name, p.weight))

    # If flat design (no sub-module instances), create logical functional groups
    if not blocks:
        blocks = ["u_control", "u_datapath_a", "u_datapath_b", "u_output_stage"]
        for p in pins:
            low = p.bus_name.lower()
            if any(k in low for k in ("clk", "rst", "en", "op", "mode", "sel")):
                blk = "u_control"
            elif any(k in low for k in ("op_a", "a_in", "addr")):
                blk = "u_datapath_a"
            elif any(k in low for k in ("op_b", "b_in", "wdata")):
                blk = "u_datapath_b"
            else:
                blk = "u_output_stage"
            p.connected_blocks.append(blk)
            p.group = blk
            pin_to_block_edges.append((p.name, blk, p.weight))
    else:
        # Primary group = first non-global block connected (so clk/rst are marked global)
        for p in pins:
            if p.bus_name.lower() in ("clk", "rst_n", "rst", "scan_en"):
                p.group = "u_ctrl"
            elif p.connected_blocks:
                p.group = p.connected_blocks[0]
            else:
                p.group = blocks[0]

    # Set physical side hints only for global clock/reset if desired (soft constraint)
    for p in pins:
        if p.bus_name.lower() == "clk":
            p.locked_side = "S"

    return ExtractedDesign(
        top_module=top_module,
        source_path=str(path),
        pins=pins,
        blocks=blocks,
        pin_to_block_edges=pin_to_block_edges,
    )


def parse_yosys_json(json_path: str | Path, top_module: Optional[str] = None) -> ExtractedDesign:
    """Parse Yosys `write_json` netlist for direct Yosys -> OpenROAD integration."""
    path = Path(json_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    modules = data.get("modules", {})
    if not modules:
        raise ValueError(f"No modules found in Yosys JSON {path}")

    if top_module is None:
        # Prefer module marked with top attribute
        top_module = next(
            (name for name, m in modules.items() if m.get("attributes", {}).get("top") in ("00000000000000000000000000000001", 1)),
            list(modules.keys())[-1],
        )
    mod = modules[top_module]
    ports = mod.get("ports", {})
    cells = mod.get("cells", {})

    net_to_cells: Dict[int, List[str]] = {}
    for cell_name, cell_info in cells.items():
        for net_list in cell_info.get("connections", {}).values():
            for nid in net_list:
                if isinstance(nid, int):
                    net_to_cells.setdefault(nid, []).append(cell_name)

    pins: List[IOPin] = []
    blocks_set: set[str] = set()
    edges: List[Tuple[str, str, float]] = []

    for bus_name, pinfo in ports.items():
        direction = pinfo["direction"]
        bits = pinfo["bits"]
        w = _infer_signal_weight(bus_name, direction)
        for idx, nid in enumerate(bits):
            pname = f"{bus_name}[{idx}]" if len(bits) > 1 else bus_name
            conn = sorted(set(net_to_cells.get(nid, [])))[:4]
            if not conn:
                conn = ["core_logic"]
            for b in conn:
                blocks_set.add(b)
                edges.append((pname, b, w))
            pins.append(
                IOPin(
                    name=pname,
                    bus_name=bus_name,
                    bit_index=idx if len(bits) > 1 else None,
                    direction=direction,
                    group=conn[0],
                    connected_blocks=conn,
                    weight=w,
                    preferred_layer=_infer_layer(direction),
                )
            )

    return ExtractedDesign(
        top_module=top_module,
        source_path=str(path),
        pins=pins,
        blocks=sorted(blocks_set),
        pin_to_block_edges=edges,
    )
