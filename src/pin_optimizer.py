"""
Constraint-Aware Automated I/O Pin Assignment Optimizer.

Implements 4 strategies for comparative evaluation:
1. Random Baseline          — legal random pin assignment
2. Sequential Baseline      — naive declaration-order round-robin assignment
3. Greedy Connectivity      — groups related signals & picks nearest legal slot
4. Simulated Annealing (SA) — PROPOSED multi-objective constraint-aware optimizer
                              minimizing:
                              Cost = w_wl * HPWL
                                   + w_bus * BusSpread
                                   + w_cong * EdgeImbalance
                                   + w_pen * ConstraintPenalty
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .floorplan import Floorplan, PinSlot
from .verilog_parser import ExtractedDesign, IOPin


@dataclass
class OptimizationResult:
    assignment: Dict[str, PinSlot]
    cost_history: List[Tuple[int, float]]  # (iteration, best_cost)


def _manhattan(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])


def random_baseline(design: ExtractedDesign, floorplan: Floorplan, seed: int = 42) -> Dict[str, PinSlot]:
    rng = random.Random(seed)
    slots = list(floorplan.slots)
    rng.shuffle(slots)
    return {pin.name: slots[i] for i, pin in enumerate(design.pins)}


def sequential_baseline(design: ExtractedDesign, floorplan: Floorplan) -> Dict[str, PinSlot]:
    """Mimics conventional sequential declaration-order pin placement."""
    n_pins = len(design.pins)
    n_slots = len(floorplan.slots)
    step = max(1, n_slots // n_pins)
    used: set[int] = set()
    assignment: Dict[str, PinSlot] = {}

    for i, pin in enumerate(design.pins):
        idx = (i * step) % n_slots
        while idx in used:
            idx = (idx + 1) % n_slots
        used.add(idx)
        assignment[pin.name] = floorplan.slots[idx]
    return assignment


def greedy_connectivity_assignment(design: ExtractedDesign, floorplan: Floorplan) -> Dict[str, PinSlot]:
    """Group pins by connectivity/bus, then greedily assign nearest legal slot."""
    # Sort pins so high-weight & locked pins go first, keeping buses adjacent
    pins_sorted = sorted(
        design.pins,
        key=lambda p: (
            0 if p.locked_side else 1,
            -p.weight,
            p.group,
            p.bus_name,
            p.bit_index if p.bit_index is not None else -1,
        ),
    )

    used_ids: set[int] = set()
    assignment: Dict[str, PinSlot] = {}

    for pin in pins_sorted:
        target = floorplan.block_centroid(pin.connected_blocks)
        candidates = [s for s in floorplan.slots if s.slot_id not in used_ids]
        if pin.locked_side:
            preferred = [s for s in candidates if s.side == pin.locked_side]
            if preferred:
                candidates = preferred

        best_slot = min(
            candidates,
            key=lambda s: _manhattan((s.x, s.y), target),
        )
        used_ids.add(best_slot.slot_id)
        assignment[pin.name] = best_slot

    return assignment


def _compute_cost(
    design: ExtractedDesign,
    floorplan: Floorplan,
    assignment: Dict[str, PinSlot],
    bus_groups: Dict[str, List[str]],
    pin_centroids: Dict[str, Tuple[float, float]],
    pin_map: Dict[str, IOPin],
    w_wl: float = 1.0,
    w_maxwl: float = 3.5,
    w_bus: float = 0.85,
    w_cong: float = 20.0,
    w_lock: float = 5000.0,
) -> float:
    # 1. Weighted HPWL to connected blocks + max wire length (delay proxy)
    wl_cost = 0.0
    max_wl = 0.0
    edge_counts = {"N": 0, "S": 0, "E": 0, "W": 0}
    lock_penalty = 0.0

    for pname, pin in pin_map.items():
        slot = assignment[pname]
        edge_counts[slot.side] += 1

        if pin.locked_side and slot.side != pin.locked_side:
            lock_penalty += w_lock

        xs = [slot.x]
        ys = [slot.y]
        for bname in pin.connected_blocks:
            if bname in floorplan.blocks:
                blk = floorplan.blocks[bname]
                xs.append(blk.x)
                ys.append(blk.y)
        hpwl = (max(xs) - min(xs)) + (max(ys) - min(ys))
        wl_cost += hpwl * pin.weight
        d_c = _manhattan((slot.x, slot.y), pin_centroids[pname])
        if d_c > max_wl:
            max_wl = d_c

    # 2. Bus grouping cohesion (keep bits of the same bus close together & ordered)
    bus_cost = 0.0
    for bname, pnames in bus_groups.items():
        if len(pnames) < 2:
            continue
        xs = [assignment[pn].x for pn in pnames]
        ys = [assignment[pn].y for pn in pnames]
        spread = (max(xs) - min(xs)) + (max(ys) - min(ys))
        # Penalty for mixing a single bus across multiple edges
        sides_used = len({assignment[pn].side for pn in pnames})
        bus_cost += spread + (sides_used - 1) * 45.0

    # 3. Edge congestion balance (avoid crowding all pins onto one side)
    avg_edge = len(pin_map) / 4.0
    cong_var = sum((cnt - avg_edge) ** 2 for cnt in edge_counts.values()) / 4.0

    return w_wl * wl_cost + w_maxwl * max_wl + w_bus * bus_cost + w_cong * cong_var + lock_penalty


def simulated_annealing_optimize(
    design: ExtractedDesign,
    floorplan: Floorplan,
    iterations: int = 8000,
    seed: int = 42,
) -> OptimizationResult:
    """
    Proposed Constraint-Aware Automated I/O Pin Assignment Algorithm
    using Simulated Annealing initialized from greedy connectivity grouping.
    """
    rng = random.Random(seed)
    pin_map: Dict[str, IOPin] = {p.name: p for p in design.pins}
    pin_names = list(pin_map.keys())

    bus_groups: Dict[str, List[str]] = {}
    pin_centroids: Dict[str, Tuple[float, float]] = {}
    for p in design.pins:
        bus_groups.setdefault(p.bus_name, []).append(p.name)
        pin_centroids[p.name] = floorplan.block_centroid(p.connected_blocks)

    # Start from greedy connectivity grouping
    curr_assign = greedy_connectivity_assignment(design, floorplan)
    curr_cost = _compute_cost(design, floorplan, curr_assign, bus_groups, pin_centroids, pin_map)

    best_assign = dict(curr_assign)
    best_cost = curr_cost
    cost_history: List[Tuple[int, float]] = [(0, round(best_cost, 2))]

    all_slots = floorplan.slots
    occupied_ids = {s.slot_id for s in curr_assign.values()}
    free_slots = [s for s in all_slots if s.slot_id not in occupied_ids]

    t_start = 180.0
    t_end = 0.5
    alpha = (t_end / t_start) ** (1.0 / max(1, iterations))
    temp = t_start
    record_every = max(1, iterations // 60)

    for it in range(1, iterations + 1):
        move_type = rng.random()

        if move_type < 0.55 and free_slots:
            # Move 1: Relocate a single pin to a free slot
            pn = rng.choice(pin_names)
            old_slot = curr_assign[pn]
            f_idx = rng.randrange(len(free_slots))
            new_slot = free_slots[f_idx]

            curr_assign[pn] = new_slot
            new_cost = _compute_cost(design, floorplan, curr_assign, bus_groups, pin_centroids, pin_map)
            delta = new_cost - curr_cost

            if delta <= 0 or rng.random() < math.exp(-delta / max(temp, 1e-6)):
                curr_cost = new_cost
                free_slots[f_idx] = old_slot
                if curr_cost < best_cost:
                    best_cost = curr_cost
                    best_assign = dict(curr_assign)
            else:
                curr_assign[pn] = old_slot
        else:
            # Move 2: Swap two pins
            p1, p2 = rng.sample(pin_names, 2)
            s1, s2 = curr_assign[p1], curr_assign[p2]
            curr_assign[p1], curr_assign[p2] = s2, s1

            new_cost = _compute_cost(design, floorplan, curr_assign, bus_groups, pin_centroids, pin_map)
            delta = new_cost - curr_cost

            if delta <= 0 or rng.random() < math.exp(-delta / max(temp, 1e-6)):
                curr_cost = new_cost
                if curr_cost < best_cost:
                    best_cost = curr_cost
                    best_assign = dict(curr_assign)
            else:
                curr_assign[p1], curr_assign[p2] = s1, s2

        temp *= alpha
        if it % record_every == 0 or it == iterations:
            cost_history.append((it, round(best_cost, 2)))

    return OptimizationResult(assignment=best_assign, cost_history=cost_history)
