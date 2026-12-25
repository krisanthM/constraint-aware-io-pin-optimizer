"""
Physical-Design Metrics & Constraint Verification Engine.

Evaluates any I/O pin assignment on:
1. Total & Weighted Half-Perimeter Wire Length (HPWL) [um]
2. Total Manhattan Wire Length to connected macro blocks [um]
3. Estimated Interconnect Delay (Elmore RC proxy model) [ps]
4. Bus Grouping Spread (mean max intra-bus distance) [um]
5. Flyline Crossing Estimate (proxy for routing congestion)
6. Boundary Balance (std dev of pin count per edge)
7. Constraint Violations (overlap, spacing, corner keep-out, out-of-bounds, locked side)
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .floorplan import Floorplan, PinSlot
from .verilog_parser import ExtractedDesign, IOPin

# Approximate interconnect RC parameters (45nm-class global/intermediate metal)
R_SHEET_OHM_PER_UM = 0.08
C_UNIT_FF_PER_UM = 0.18
R_DRIVER_OHM = 250.0
C_LOAD_FF = 12.0


@dataclass
class EvaluationMetrics:
    strategy: str
    total_hpwl_um: float
    weighted_hpwl_um: float
    avg_wire_length_um: float
    max_wire_length_um: float
    est_worst_delay_ps: float
    est_avg_delay_ps: float
    bus_spread_avg_um: float
    flyline_crossings: int
    edge_counts: Dict[str, int]
    edge_balance_std: float
    violations: int
    violation_details: List[str]


def _manhattan(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])


def _elmore_delay_ps(wire_len_um: float) -> float:
    """First-order lumped/distributed Elmore RC interconnect delay in ps."""
    r_w = R_SHEET_OHM_PER_UM * wire_len_um
    c_w = C_UNIT_FF_PER_UM * wire_len_um  # fF
    # ohm * fF = 1e-15 s = 1e-3 ps  -> divide by 1000 to get ps
    delay_ps = (R_DRIVER_OHM * (c_w + C_LOAD_FF) + 0.5 * r_w * c_w + r_w * C_LOAD_FF) / 1000.0
    return delay_ps


def _segments_intersect(
    a: Tuple[float, float], b: Tuple[float, float],
    c: Tuple[float, float], d: Tuple[float, float],
) -> bool:
    def ccw(p1, p2, p3):
        return (p3[1] - p1[1]) * (p2[0] - p1[0]) > (p2[1] - p1[1]) * (p3[0] - p1[0])

    if a == c or a == d or b == c or b == d:
        return False
    return ccw(a, c, d) != ccw(b, c, d) and ccw(a, b, c) != ccw(a, b, d)


def evaluate_assignment(
    strategy: str,
    design: ExtractedDesign,
    floorplan: Floorplan,
    assignment: Dict[str, PinSlot],
) -> EvaluationMetrics:
    pin_map: Dict[str, IOPin] = {p.name: p for p in design.pins}

    total_hpwl = 0.0
    weighted_hpwl = 0.0
    wire_lengths: List[float] = []
    delays_ps: List[float] = []
    segments: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    bus_positions: Dict[str, List[Tuple[float, float]]] = {}
    edge_counts: Dict[str, int] = {"N": 0, "S": 0, "E": 0, "W": 0}

    used_slots: Dict[int, str] = {}
    violation_details: List[str] = []

    for pin in design.pins:
        slot = assignment[pin.name]
        edge_counts[slot.side] = edge_counts.get(slot.side, 0) + 1
        bus_positions.setdefault(pin.bus_name, []).append((slot.x, slot.y))

        # Constraint checks
        if slot.slot_id in used_slots:
            violation_details.append(f"Slot overlap: {pin.name} & {used_slots[slot.slot_id]} at slot {slot.slot_id}")
        else:
            used_slots[slot.slot_id] = pin.name

        if not (0.0 <= slot.x <= floorplan.die_w and 0.0 <= slot.y <= floorplan.die_h):
            violation_details.append(f"Out of bounds: {pin.name} at ({slot.x}, {slot.y})")

        if slot.side in ("N", "S"):
            if slot.x < floorplan.corner_keepout - 1e-3 or slot.x > floorplan.die_w - floorplan.corner_keepout + 1e-3:
                violation_details.append(f"Corner keep-out violation: {pin.name}")
        else:
            if slot.y < floorplan.corner_keepout - 1e-3 or slot.y > floorplan.die_h - floorplan.corner_keepout + 1e-3:
                violation_details.append(f"Corner keep-out violation: {pin.name}")

        if pin.locked_side and slot.side != pin.locked_side:
            violation_details.append(f"Locked-side violation: {pin.name} expected {pin.locked_side}, got {slot.side}")

        # HPWL across pin + all connected blocks
        xs = [slot.x]
        ys = [slot.y]
        centroid = floorplan.block_centroid(pin.connected_blocks)
        for bname in pin.connected_blocks:
            if bname in floorplan.blocks:
                blk = floorplan.blocks[bname]
                xs.append(blk.x)
                ys.append(blk.y)
        hpwl = (max(xs) - min(xs)) + (max(ys) - min(ys))
        total_hpwl += hpwl
        weighted_hpwl += hpwl * pin.weight

        wl_to_centroid = _manhattan((slot.x, slot.y), centroid)
        wire_lengths.append(wl_to_centroid)
        delays_ps.append(_elmore_delay_ps(wl_to_centroid))
        segments.append(((slot.x, slot.y), centroid))

    # Minimum pin spacing check on same edge
    by_side: Dict[str, List[Tuple[float, str]]] = {"N": [], "S": [], "E": [], "W": []}
    for pname, slot in assignment.items():
        coord = slot.x if slot.side in ("N", "S") else slot.y
        by_side[slot.side].append((coord, pname))
    for side, items in by_side.items():
        items.sort()
        for i in range(1, len(items)):
            dist = items[i][0] - items[i - 1][0]
            if dist < floorplan.min_pin_spacing - 0.5:
                violation_details.append(
                    f"Spacing violation on {side}: {items[i-1][1]} & {items[i][1]} ({dist:.2f} um < {floorplan.min_pin_spacing} um)"
                )

    # Bus spread (only multi-bit buses)
    spreads: List[float] = []
    for bname, pts in bus_positions.items():
        if len(pts) > 1:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            spreads.append((max(xs) - min(xs)) + (max(ys) - min(ys)))
    bus_spread_avg = statistics.mean(spreads) if spreads else 0.0

    # Flyline crossings (routing congestion proxy)
    crossings = 0
    for i in range(len(segments)):
        a, b = segments[i]
        for j in range(i + 1, len(segments)):
            c, d = segments[j]
            if _segments_intersect(a, b, c, d):
                crossings += 1

    edge_balance_std = statistics.pstdev(list(edge_counts.values())) if edge_counts else 0.0

    return EvaluationMetrics(
        strategy=strategy,
        total_hpwl_um=round(total_hpwl, 2),
        weighted_hpwl_um=round(weighted_hpwl, 2),
        avg_wire_length_um=round(statistics.mean(wire_lengths), 2),
        max_wire_length_um=round(max(wire_lengths), 2),
        est_worst_delay_ps=round(max(delays_ps), 2),
        est_avg_delay_ps=round(statistics.mean(delays_ps), 2),
        bus_spread_avg_um=round(bus_spread_avg, 2),
        flyline_crossings=crossings,
        edge_counts=edge_counts,
        edge_balance_std=round(edge_balance_std, 2),
        violations=len(violation_details),
        violation_details=violation_details,
    )
