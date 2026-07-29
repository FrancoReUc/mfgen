"""DIN 6885 Passfedernut — end shapes A, B, A/B.

Sizing uses catalog (b, h, L) from ``standards/din6885.py``:
  * **b** — narrow width (Y in stock, long axis // X)
  * **h** — extrusion depth (cut from top face)
  * **L** — total groove length along X (tip-to-tip, incl. rounded ends)

Rounded ends (Form A and Form A/B) are true semicircles in the XY footprint
(r = b/2), extruded downward — not edge fillets on a rectangular box.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Literal

from OCC.Core.TopoDS import TopoDS_Shape

from .standards import pick_key_section, pick_r10, use_standards
from .stock import StockDims
from .wire_profiles import (
    extrude_wire_down,
    passfeder_form_a_wire_long_x,
    passfeder_form_b_wire_long_x,
    passfeder_form_c_wire_long_x,
)

CLEARANCE = 1.5
MIN_SIZE = 2.0

PassfederForm = Literal["a", "b", "c"]


@dataclass(frozen=True)
class PassfederFootprint:
    length_l: float  # catalog L
    width_b: float  # catalog b
    depth_h: float  # catalog h (extrusion depth)
    x0: float
    y0: float
    cx: float
    cy: float


def _pick_passfeder_footprint(dims: StockDims, rng: random.Random) -> PassfederFootprint:
    cl = CLEARANCE
    # Canonical orientation: long axis // +X, width b // +Y (DIN hub keyseat).
    max_length_l = dims.dx - 2 * cl
    max_width_b = dims.dy - 2 * cl
    max_h = dims.dz - cl
    if min(max_width_b, max_h, max_length_l) < MIN_SIZE:
        raise ValueError("Stock too small for passfeder")

    from .build_context import get_build_context

    ctx = get_build_context()
    sampled = ctx.sampled if ctx is not None else None
    if (
        sampled is not None
        and sampled.width is not None
        and sampled.height is not None
    ):
        length_l = min(float(sampled.width), max_length_l)
        width_b = min(float(sampled.height), max_width_b)
        depth_h = float(sampled.depth) if sampled.depth is not None else max_h
        depth_h = min(depth_h, max_h)
    else:
        pf = pick_key_section(rng, max_width_b, max_length_l, max_h, dims.dim_mode)
        width_b = pf.width_b
        length_l = min(pf.length_l, max_length_l)
        if use_standards(rng, dims.dim_mode):
            depth_h = pf.height_h
        else:
            depth_h = pick_r10(rng, pf.height_h, min(pf.height_h * 1.1, max_h), dims.dim_mode)
        depth_h = min(depth_h, max_h)

    if length_l < width_b - 1e-6:
        raise ValueError(f"passfeder: L={length_l} must be >= b={width_b} for Form A stadium")

    from .build_context import get_build_context

    ctx = get_build_context()
    if ctx is not None and ctx.planned_cx is not None and ctx.planned_cy is not None:
        cx, cy = ctx.planned_cx, ctx.planned_cy
    else:
        cx = rng.uniform(CLEARANCE + length_l / 2, dims.dx - CLEARANCE - length_l / 2)
        cy = rng.uniform(CLEARANCE + width_b / 2, dims.dy - CLEARANCE - width_b / 2)
    return PassfederFootprint(
        length_l=length_l,
        width_b=width_b,
        depth_h=depth_h,
        x0=cx - length_l / 2,
        y0=cy - width_b / 2,
        cx=cx,
        cy=cy,
    )


def _z_top(dims: StockDims) -> float:
    return dims.dz


def _extrude_profile(fp: PassfederFootprint, wire, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    return extrude_wire_down(wire, fp.depth_h, extra_depth=0.0)


def make_passfeder_form_b_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Form B — rectangular profile with square ends, extruded down."""
    fp = _pick_passfeder_footprint(dims, rng)
    wire = passfeder_form_b_wire_long_x(fp.x0, fp.y0, fp.length_l, fp.width_b, _z_top(dims))
    return _extrude_profile(fp, wire, dims, rng)


def make_passfeder_form_a_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Form A — stadium profile (semicircular ends r=b/2), extruded down."""
    fp = _pick_passfeder_footprint(dims, rng)
    wire = passfeder_form_a_wire_long_x(fp.x0, fp.y0, fp.length_l, fp.width_b, _z_top(dims))
    return _extrude_profile(fp, wire, dims, rng)


def make_passfeder_form_c_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Form A/B — one semicircular end (r=b/2) + one square end, extruded down."""
    fp = _pick_passfeder_footprint(dims, rng)
    wire = passfeder_form_c_wire_long_x(fp.x0, fp.y0, fp.length_l, fp.width_b, _z_top(dims))
    return _extrude_profile(fp, wire, dims, rng)


def pick_passfeder_form(rng: random.Random) -> PassfederForm:
    """Draw the DIN end form (first consume on a passfeder tool_rng stream)."""
    return rng.choice(("a", "b", "c"))


def passfeder_form_label(form: PassfederForm) -> str:
    return f"passfeder_form_{form}"


def make_passfeder_tool(dims: StockDims, rng: random.Random, form: PassfederForm | None = None) -> TopoDS_Shape:
    chosen = form or pick_passfeder_form(rng)
    if chosen == "b":
        return make_passfeder_form_b_tool(dims, rng)
    if chosen == "a":
        return make_passfeder_form_a_tool(dims, rng)
    return make_passfeder_form_c_tool(dims, rng)
