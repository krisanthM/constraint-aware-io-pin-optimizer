"""
Floorplan & Physical Constraint Model.

Models:
- Die area and core area (in micrometers, um)
- Macro / sub-block placements inside the core
- Legal boundary I/O pin slots on North (N), South (S), East (E), West (W) edges
- Corner keep-out margin (um)
- Minimum pin-to-pin spacing / track pitch (um)
- Layer assignment per edge (horizontal: metal2/4, vertical: metal3/5 style)
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .verilog_parser import MacroBlock


@dataclass(frozen=True)
class PinSlot:
    slot_id: int
    side: str      # "N", "S", "E", "W"
    x: float       # um
    y: float       # um
    layer: str     # e.g., "metal2" or "metal3"


@dataclass
class Floorplan:
    die_w: float
    die_h: float
    core_margin: float
    corner_keepout: float
    min_pin_spacing: float
    blocks: Dict[str, MacroBlock]
    slots: List[PinSlot]

    @property
    def core_bounds(self) -> Tuple[float, float, float, float]:
        return (
            self.core_margin,
            self.core_margin,
            self.die_w - self.core_margin,
            self.die_h - self.core_margin,
        )

    def slots_by_side(self, side: str) -> List[PinSlot]:
        return [s for s in self.slots if s.side == side]

    def block_centroid(self, block_names: List[str]) -> Tuple[float, float]:
        valid = [self.blocks[b] for b in block_names if b in self.blocks]
        if not valid:
            return (self.die_w / 2.0, self.die_h / 2.0)
        cx = sum(b.x for b in valid) / len(valid)
        cy = sum(b.y for b in valid) / len(valid)
        return (cx, cy)


def _generate_boundary_slots(
    die_w: float,
    die_h: float,
    corner_keepout: float,
    min_pin_spacing: float,
) -> List[PinSlot]:
    """Generate evenly spaced legal I/O pin slots on all 4 chip edges."""
    slots: List[PinSlot] = []
    sid = 0

    def lin_positions(start: float, end: float, pitch: float) -> List[float]:
        span = end - start
        count = max(1, int(span // pitch) + 1)
        if count == 1:
            return [(start + end) / 2.0]
        actual_pitch = span / (count - 1)
        return [round(start + i * actual_pitch, 3) for i in range(count)]

    # South (y = 0)
    for x in lin_positions(corner_keepout, die_w - corner_keepout, min_pin_spacing):
        slots.append(PinSlot(sid, "S", x, 0.0, "metal2"))
        sid += 1
    # East (x = die_w)
    for y in lin_positions(corner_keepout, die_h - corner_keepout, min_pin_spacing):
        slots.append(PinSlot(sid, "E", die_w, y, "metal3"))
        sid += 1
    # North (y = die_h)
    north_xs = list(reversed(lin_positions(corner_keepout, die_w - corner_keepout, min_pin_spacing)))
    for x in north_xs:
        slots.append(PinSlot(sid, "N", x, die_h, "metal2"))
        sid += 1
    # West (x = 0)
    west_ys = list(reversed(lin_positions(corner_keepout, die_h - corner_keepout, min_pin_spacing)))
    for y in west_ys:
        slots.append(PinSlot(sid, "W", 0.0, y, "metal3"))
        sid += 1

    return slots


def build_floorplan(design_name: str, block_names: List[str], num_pins: int) -> Floorplan:
    """Create a realistic floorplan scaled to the number of I/O pins."""
    # Scale die size so ~55-70% of slots are utilized (realistic routing headroom)
    target_slots = max(int(math.ceil(num_pins * 1.45)), 36)
    min_pin_spacing = 8.0   # um (e.g., 45nm/130nm macro pad/pin pitch scaled)
    corner_keepout = 16.0   # um
    core_margin = 14.0      # um

    side_len = max(120.0, math.ceil((target_slots / 4.0) * min_pin_spacing + 2 * corner_keepout))
    die_w = side_len
    die_h = side_len

    # Place internal blocks inside core in a clean, non-overlapping grid
    core_x0, core_y0 = core_margin + 8.0, core_margin + 8.0
    core_w = die_w - 2 * (core_margin + 8.0)
    core_h = die_h - 2 * (core_margin + 8.0)

    # Preset floorplan templates for our benchmark designs
    preset_soc = {
        "u_ctrl":  (0.20, 0.22, 0.26, 0.22),
        "u_alu":   (0.24, 0.72, 0.34, 0.32),
        "u_mem":   (0.74, 0.74, 0.34, 0.30),
        "u_uart":  (0.80, 0.40, 0.24, 0.22),
        "u_spi":   (0.74, 0.16, 0.26, 0.20),
        "u_timer": (0.48, 0.22, 0.22, 0.20),
    }
    preset_alu = {
        "u_control":      (0.50, 0.20, 0.40, 0.22),
        "u_datapath_a":   (0.24, 0.56, 0.34, 0.30),
        "u_datapath_b":   (0.76, 0.56, 0.34, 0.30),
        "u_output_stage": (0.50, 0.84, 0.50, 0.18),
    }
    preset_riscv = {
        "u_csr":     (0.20, 0.18, 0.26, 0.20),
        "u_fetch":   (0.22, 0.78, 0.32, 0.26),
        "u_decode":  (0.54, 0.80, 0.24, 0.22),
        "u_regfile": (0.80, 0.76, 0.26, 0.26),
        "u_alu":     (0.26, 0.48, 0.32, 0.24),
        "u_lsu":     (0.74, 0.28, 0.34, 0.28),
    }
    preset_aes = {
        "u_ctrl":   (0.20, 0.20, 0.26, 0.22),
        "u_keyexp": (0.24, 0.76, 0.34, 0.30),
        "u_sbox":   (0.74, 0.76, 0.34, 0.30),
        "u_mixcol": (0.50, 0.44, 0.28, 0.20),
        "u_outbuf": (0.76, 0.20, 0.32, 0.22),
    }

    blocks: Dict[str, MacroBlock] = {}
    if all(b in preset_soc for b in block_names):
        for b in block_names:
            rx, ry, rw, rh = preset_soc[b]
            blocks[b] = MacroBlock(
                name=b,
                x=round(core_x0 + rx * core_w, 2),
                y=round(core_y0 + ry * core_h, 2),
                w=round(rw * core_w, 2),
                h=round(rh * core_h, 2),
                kind="subblock",
            )
    elif all(b in preset_riscv for b in block_names):
        for b in block_names:
            rx, ry, rw, rh = preset_riscv[b]
            blocks[b] = MacroBlock(
                name=b,
                x=round(core_x0 + rx * core_w, 2),
                y=round(core_y0 + ry * core_h, 2),
                w=round(rw * core_w, 2),
                h=round(rh * core_h, 2),
                kind="subblock",
            )
    elif all(b in preset_aes for b in block_names):
        for b in block_names:
            rx, ry, rw, rh = preset_aes[b]
            blocks[b] = MacroBlock(
                name=b,
                x=round(core_x0 + rx * core_w, 2),
                y=round(core_y0 + ry * core_h, 2),
                w=round(rw * core_w, 2),
                h=round(rh * core_h, 2),
                kind="subblock",
            )
    elif all(b in preset_alu for b in block_names):
        for b in block_names:
            rx, ry, rw, rh = preset_alu[b]
            blocks[b] = MacroBlock(
                name=b,
                x=round(core_x0 + rx * core_w, 2),
                y=round(core_y0 + ry * core_h, 2),
                w=round(rw * core_w, 2),
                h=round(rh * core_h, 2),
                kind="functional_unit",
            )
    else:
        cols = max(1, math.ceil(math.sqrt(len(block_names))))
        rows = max(1, math.ceil(len(block_names) / cols))
        cell_w = core_w / cols
        cell_h = core_h / rows
        for idx, b in enumerate(block_names):
            r = idx // cols
            c = idx % cols
            blocks[b] = MacroBlock(
                name=b,
                x=round(core_x0 + (c + 0.5) * cell_w, 2),
                y=round(core_y0 + (r + 0.5) * cell_h, 2),
                w=round(cell_w * 0.72, 2),
                h=round(cell_h * 0.72, 2),
                kind="auto_block",
            )

    slots = _generate_boundary_slots(die_w, die_h, corner_keepout, min_pin_spacing)
    return Floorplan(
        die_w=die_w,
        die_h=die_h,
        core_margin=core_margin,
        corner_keepout=corner_keepout,
        min_pin_spacing=min_pin_spacing,
        blocks=blocks,
        slots=slots,
    )
