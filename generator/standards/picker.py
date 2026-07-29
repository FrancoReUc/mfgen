"""Pick feature dimensions: ISO/DIN tables or legacy continuous random."""

from __future__ import annotations

import random
from typing import Sequence, TypeVar

from .din_turning import DIN509_OD_GROOVES, OdGrooveRow, TURNING_OD_DIAMETERS
from .din6885 import (
    DIN6885_KEY_LENGTHS,
    DIN6885_SECTIONS,
    KeySection,
    PassfederDims,
    section_for_bh,
)
from .iso261 import ISO261_COARSE, MetricThreadRow
from .iso273 import METRIC_DRILL_DIAMETERS
from .iso3601 import ISO3601_FACE_GROOVES, OringGrooveRow
from .din974 import nominal_lengths_for
from .iso4762 import ISO10642_COUNTERSINKS, ISO4762_COUNTERBORES, CounterboreRow, CountersinkRow
from .preferred import END_MILL_DIAMETERS, R10_MM

T = TypeVar("T")

DIM_MODES = ("standards", "random", "mixed")
_MIXED_STANDARDS_FRAC = 0.75


def use_standards(rng: random.Random, dim_mode: str) -> bool:
    if dim_mode not in DIM_MODES:
        raise ValueError(f"dim_mode must be one of {DIM_MODES}, got {dim_mode!r}")
    if dim_mode == "standards":
        return True
    if dim_mode == "random":
        return False
    return rng.random() < _MIXED_STANDARDS_FRAC


def _filter_le(values: Sequence[T], limit: float, key=lambda x: x) -> list[T]:
    return [v for v in values if key(v) <= limit + 1e-9]


def pick_from(values: Sequence[T], rng: random.Random, dim_mode: str) -> T:
    if not values:
        raise ValueError("empty candidate list")
    return rng.choice(list(values))


def pick_drill_radius(
    rng: random.Random,
    max_radius: float,
    dim_mode: str,
    min_radius: float = 0.8,
) -> float:
    """Hole radius from ISO 273 drill diameters, or uniform fallback."""
    if use_standards(rng, dim_mode):
        candidates = [
            d / 2.0
            for d in METRIC_DRILL_DIAMETERS
            if min_radius <= d / 2.0 <= max_radius
        ]
        if candidates:
            return pick_from(candidates, rng, "standards")
    return rng.uniform(min_radius, max_radius)


def pick_r10(
    rng: random.Random,
    lo: float,
    hi: float,
    dim_mode: str,
) -> float:
    """Depth, step height, etc. from R10 preferred numbers in [lo, hi]."""
    if use_standards(rng, dim_mode):
        candidates = [v for v in R10_MM if lo <= v <= hi]
        if candidates:
            return pick_from(candidates, rng, "standards")
    return rng.uniform(lo, hi)


def pick_end_mill_width(
    rng: random.Random,
    lo: float,
    hi: float,
    dim_mode: str,
) -> float:
    if use_standards(rng, dim_mode):
        candidates = [d for d in END_MILL_DIAMETERS if lo <= d <= hi]
        if candidates:
            return pick_from(candidates, rng, "standards")
    return rng.uniform(lo, hi)


def pick_key_section(
    rng: random.Random,
    max_width_b: float,
    max_length_l: float,
    max_depth_h: float,
    dim_mode: str,
) -> PassfederDims:
    """Pick catalog (b, h, L): b=width, h=extrusion depth, L=total length."""
    candidates: list[KeySection] = []
    for sec in DIN6885_SECTIONS:
        if sec.width_b > max_width_b or sec.height_h > max_depth_h:
            continue
        if not any(L <= max_length_l for L in sec.standard_lengths):
            continue
        candidates.append(sec)
    if use_standards(rng, dim_mode) and candidates:
        sec = pick_from(candidates, rng, "standards")
    elif candidates:
        sec = rng.choice(candidates)
    else:
        sec = DIN6885_SECTIONS[0]

    valid_L = [L for L in sec.standard_lengths if L <= max_length_l]
    if use_standards(rng, dim_mode) and valid_L:
        length = pick_from(valid_L, rng, "standards")
    elif valid_L:
        length = rng.choice(valid_L)
    else:
        length = min(sec.standard_lengths)

    return PassfederDims(sec.width_b, sec.height_h, length)


def pick_key_length(
    rng: random.Random,
    lo: float,
    hi: float,
    dim_mode: str,
) -> float:
    if use_standards(rng, dim_mode):
        candidates = [L for L in DIN6885_KEY_LENGTHS if lo <= L <= hi]
        if candidates:
            return pick_from(candidates, rng, "standards")
    return rng.uniform(lo, hi)


def pick_counterbore(
    rng: random.Random,
    max_outer_radius: float,
    max_total_depth: float,
    dim_mode: str,
) -> CounterboreRow:
    """DIN 974-1 Reihe 1 / ISO 4762 counterbore row fitting the stock."""
    rows = [
        r
        for r in ISO4762_COUNTERBORES
        if r.cb_diameter / 2.0 <= max_outer_radius
        and r.cb_depth <= max_total_depth * 0.85
    ]
    if use_standards(rng, dim_mode) and rows:
        return pick_from(rows, rng, "standards")
    if rows:
        return rng.choice(rows)
    return ISO4762_COUNTERBORES[0]


def pick_countersink(
    rng: random.Random,
    max_mouth_radius: float,
    max_total_depth: float,
    dim_mode: str,
) -> CountersinkRow:
    """DIN 74 Form F / ISO 10642 countersink row fitting the stock."""
    rows = [
        r
        for r in ISO10642_COUNTERSINKS
        if r.cs_diameter / 2.0 <= max_mouth_radius
        and r.sink_depth + r.pilot_d / 2.0 <= max_total_depth * 0.9
    ]
    if use_standards(rng, dim_mode) and rows:
        return pick_from(rows, rng, "standards")
    if rows:
        return rng.choice(rows)
    return ISO10642_COUNTERSINKS[0]


def pick_pilot_hole_depth(
    rng: random.Random,
    thread: str,
    head_depth: float,
    max_pilot_depth: float,
    dim_mode: str,
) -> float:
    """Depth of d_h pilot below counterbore/countersink floor (mm).

    * ``standards`` — through hole (DIN Durchgangsloch): full depth to stock bottom.
    * ``random``/``mixed`` — grip length L − head_depth from DIN 912 nominal lengths.
    """
    max_pilot_depth = max(max_pilot_depth, 0.05)
    if use_standards(rng, dim_mode):
        return max_pilot_depth

    candidates = [
        L - head_depth
        for L in nominal_lengths_for(thread)
        if head_depth < L <= head_depth + max_pilot_depth
    ]
    if candidates:
        return pick_from(candidates, rng, dim_mode)
    return pick_r10(rng, max(head_depth, 2.0), max_pilot_depth, dim_mode)


def pick_counterdrilled_pair(
    rng: random.Random,
    max_large_radius: float,
    dim_mode: str,
    *,
    max_step_depth: float = 999.0,
) -> tuple[float, float]:
    """Paired (r_pilot, r_counter) from DIN 974-1 / ISO 4762.

    The small through-hole is d_h (DIN EN ISO 20273 clearance); the large step is
    d_1 from the same catalog row — **not** two consecutive ISO 273 drill sizes.
    """
    row = pick_counterbore(rng, max_large_radius, max_step_depth, dim_mode)
    return row.pilot_d / 2.0, row.cb_diameter / 2.0


def pick_oring_groove(
    rng: random.Random,
    max_outer_radius: float,
    max_depth: float,
    dim_mode: str,
) -> OringGrooveRow:
    """ISO 3601 static face-seal groove that fits in the stock."""
    rows = [
        g
        for g in ISO3601_FACE_GROOVES
        if g.groove_width / 2.0 <= max_outer_radius
        and g.groove_depth <= max_depth
    ]
    if use_standards(rng, dim_mode) and rows:
        return pick_from(rows, rng, "standards")
    if rows:
        return rng.choice(rows)
    return ISO3601_FACE_GROOVES[0]


def pick_metric_thread(
    rng: random.Random,
    max_radius: float,
    max_axial_length: float,
    dim_mode: str,
) -> MetricThreadRow:
    """ISO 261 coarse metric thread row that fits the cylindrical stock."""
    rows = [
        t
        for t in ISO261_COARSE
        if t.major_d / 2.0 <= max_radius * 0.98
        and t.pitch * 4 <= max_axial_length
    ]
    if use_standards(rng, dim_mode) and rows:
        return pick_from(rows, rng, "standards")
    if rows:
        return rng.choice(rows)
    return ISO261_COARSE[0]


def pick_rect_width(
    rng: random.Random,
    lo: float,
    hi: float,
    dim_mode: str,
) -> float:
    """Rectangular feature width/length from end-mill diameters or uniform."""
    return pick_end_mill_width(rng, lo, hi, dim_mode)


def pick_turning_od_radius(
    rng: random.Random,
    min_radius: float,
    max_radius: float,
    dim_mode: str,
) -> float:
    """Reduced OD radius from ISO R20 turning diameters in [min, max]."""
    if use_standards(rng, dim_mode):
        candidates = [
            d / 2.0
            for d in TURNING_OD_DIAMETERS
            if min_radius <= d / 2.0 <= max_radius
        ]
        if candidates:
            return pick_from(candidates, rng, "standards")
    return rng.uniform(min_radius, max_radius)


def pick_od_groove(
    rng: random.Random,
    max_depth: float,
    max_width: float,
    dim_mode: str,
) -> OdGrooveRow:
    """DIN 509-style OD groove row that fits the cylindrical stock."""
    rows = [
        g
        for g in DIN509_OD_GROOVES
        if g.depth <= max_depth and g.width <= max_width
    ]
    if use_standards(rng, dim_mode) and rows:
        return pick_from(rows, rng, "standards")
    if rows:
        return rng.choice(rows)
    return DIN509_OD_GROOVES[0]
