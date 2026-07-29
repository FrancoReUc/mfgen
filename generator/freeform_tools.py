"""Freeform and extended polygon features (MFGEN-only)."""

from __future__ import annotations

import math
import random

from OCC.Core.TopoDS import TopoDS_Shape

from .prism_tools import make_regular_polygon_through_tool
from .stock import StockDims
from .wire_profiles import extrude_wire_down, irregular_polygon_xy

CLEARANCE = 1.5
MIN_SIZE = 2.0


def make_pentagonal_passage_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    return make_regular_polygon_through_tool(dims, rng, n_sides=5, min_radius=1.0)


def make_pentagonal_pocket_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    from .build_context import get_build_context
    from .pocket_tools import _extrude_down_from_top, _regular_polygon_xy, _stock_center_xy, _wire_from_points, _z_top

    max_radius = min(dims.dx, dims.dy) / 2 - CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if max_radius < MIN_SIZE or max_depth < MIN_SIZE:
        raise ValueError("Stock too small for pentagonal_pocket")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.radius is not None:
        radius = ctx.sampled.radius
        depth = ctx.sampled.depth or ctx.sampled.footprint_v
        rotation = ctx.sampled.rotation if ctx.sampled.rotation is not None else 0.0
    else:
        radius = rng.uniform(MIN_SIZE, max_radius * 0.5)
        depth = rng.uniform(MIN_SIZE, max_depth * 0.75)
        rotation = rng.uniform(0, 2 * math.pi)

    if ctx is not None and ctx.planned_cx is not None and ctx.planned_cy is not None:
        cx, cy = ctx.planned_cx, ctx.planned_cy
    else:
        cx, cy = _stock_center_xy(dims)
    z_top = _z_top(dims)
    from OCC.Core.gp import gp_Pnt

    xy = _regular_polygon_xy(5, radius, cx, cy, rotation)
    points = [gp_Pnt(x, y, z_top) for x, y in xy]
    return _extrude_down_from_top(_wire_from_points(points), depth, z_top)


def make_freeform_passage_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Freeform tunnel: irregular polygon in the X–Z plane, extruded along +Y.

    The cross-section MUST live in X–Z (perpendicular to the Y tunnel). Building
    it in X–Y and extruding along Y (the old bug) produced a degenerate sheet,
    which is why freeform passages used to look "cut" on an open face.
    """
    from . import scaling as sc
    from .build_context import get_build_context, pick_canonical_xz_center
    from .prism_tools import (
        _extrude_wire,
        _extrusion_vector_y,
        _uv_to_points,
        _wire_from_points,
    )

    em = sc.end_margin(dims)
    cl = sc.clearance(dims)
    ctx = get_build_context()

    if ctx is not None and ctx.sampled is not None and ctx.sampled.radius is not None:
        avg_r = ctx.sampled.radius
        cu = ctx.planned_cx if ctx.planned_cx is not None else dims.dx / 2
        cv = ctx.planned_cz if ctx.planned_cz is not None else dims.dz / 2
    else:
        cap_r = sc.max_passage_extent(dims) / 2.0
        avg_r = min(min(dims.dx, dims.dz) / 2 - cl, cap_r)
        avg_r = rng.uniform(MIN_SIZE, avg_r)
        cu, cv = pick_canonical_xz_center(dims, rng, avg_r * 1.1, avg_r * 1.1)

    n = rng.randint(5, 8)
    angles = sorted(rng.uniform(0, 2 * math.pi) for _ in range(n))
    uv_pts = [
        (cu + avg_r * 0.55 * rng.uniform(0.65, 1.35) * math.cos(a),
         cv + avg_r * 0.55 * rng.uniform(0.65, 1.35) * math.sin(a))
        for a in angles
    ]
    # Keep the cross-section inside the X/Z walls; else let the planner retry.
    for u, v in uv_pts:
        if not (cl <= u <= dims.dx - cl and cl <= v <= dims.dz - cl):
            raise ValueError("freeform_passage cross-section exceeds stock bounds")

    points = [_uv_to_points("y", u, v, em) for u, v in uv_pts]
    wire = _wire_from_points(points)
    return _extrude_wire(wire, _extrusion_vector_y(dims))


def make_freeform_pocket_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    from .build_context import get_build_context
    from .pocket_tools import _stock_center_xy, _z_top

    avg_r = min(dims.dx, dims.dy) / 2 - CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if avg_r < MIN_SIZE or max_depth < MIN_SIZE:
        raise ValueError("Stock too small for freeform_pocket")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.radius is not None:
        radius = ctx.sampled.radius
        depth = ctx.sampled.depth or ctx.sampled.footprint_v
    else:
        radius = rng.uniform(MIN_SIZE, avg_r * 0.5)
        depth = rng.uniform(MIN_SIZE, max_depth * 0.75)

    if ctx is not None and ctx.planned_cx is not None and ctx.planned_cy is not None:
        cx, cy = ctx.planned_cx, ctx.planned_cy
    else:
        cx, cy = _stock_center_xy(dims)
    z_top = _z_top(dims)
    n = rng.randint(5, 8)
    wire = irregular_polygon_xy(n, cx, cy, radius, z_top, rng)
    return extrude_wire_down(wire, depth)
