"""Cylindrical and compound hole tool solids (ISO 14649 round_hole family)."""

from __future__ import annotations

import random

from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
from OCC.Core.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCC.Core.TopoDS import TopoDS_Shape

from . import scaling as sc
from .stock import StockDims
from .standards import (
    pick_counterbore,
    pick_counterdrilled_pair,
    pick_countersink,
    pick_drill_radius,
    pick_pilot_hole_depth,
    pick_r10,
)

CLEARANCE = 1.5
MIN_RADIUS = 0.8
TOP_MARGIN = 1.0
BOTTOM_MARGIN = 1.0

# Coaxial holes: author at stock XY center; UV placement sets the final pose.
_AXISYMMETRIC_HOLE_FEATURES = frozenset(
    {
        "through_hole",
        "blind_hole",
        "counterbore_hole",
        "countersink_hole",
        "counterdrilled_hole",
        "taper_hole",
        "slanted_through_hole",
    }
)

# +Z-mouth coaxial holes: placement must anchor on the hole axis, not the full
# through-cylinder bbox (otherwise side-face mouths sink into the stock).
COAXIAL_Z_HOLE_FEATURES = frozenset(
    {
        "through_hole",
        "blind_hole",
        "counterbore_hole",
        "countersink_hole",
        "counterdrilled_hole",
        "taper_hole",
    }
)


def _pick_center_xy(dims: StockDims, radius: float, rng: random.Random) -> tuple[float, float]:
    from .build_context import get_build_context

    ctx = get_build_context()
    if ctx is not None and ctx.planned_cx is not None and ctx.planned_cy is not None:
        return ctx.planned_cx, ctx.planned_cy
    if ctx is not None and ctx.current_feature in _AXISYMMETRIC_HOLE_FEATURES:
        return dims.dx / 2.0, dims.dy / 2.0
    cx = rng.uniform(CLEARANCE + radius, dims.dx - CLEARANCE - radius)
    cy = rng.uniform(CLEARANCE + radius, dims.dy - CLEARANCE - radius)
    return cx, cy


def _fuse_shapes(*parts: TopoDS_Shape) -> TopoDS_Shape:
    result = parts[0]
    for part in parts[1:]:
        op = BRepAlgoAPI_Fuse(result, part)
        op.Build()
        if not op.IsDone():
            raise RuntimeError("Failed to fuse compound hole solids")
        result = op.Shape()
    return result


def _cylinder_along_z(
    cx: float, cy: float, z_top: float, radius: float, depth: float, down: bool = True
) -> TopoDS_Shape:
    direction = gp_Dir(0, 0, -1 if down else 1)
    ax = gp_Ax2(gp_Pnt(cx, cy, z_top), direction)
    return BRepPrimAPI_MakeCylinder(ax, radius, depth).Shape()


def make_through_hole_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Cylinder through full Z: 1 cylindrical wall face."""
    cl = sc.clearance(dims)
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)
    bm = em
    max_r = min(dims.dx, dims.dy) / 2 - cl
    if max_r < sc.min_radius(dims):
        raise ValueError("Stock too small for through_hole")
    radius = pick_drill_radius(rng, max_r * 0.45, dims.dim_mode, sc.min_radius(dims))
    cx, cy = _pick_center_xy(dims, radius, rng)
    z_top = dims.dz + tm
    length = sc.through_span(dims) + bm
    return _cylinder_along_z(cx, cy, z_top, radius, length)


def make_blind_hole_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Cylinder from top face downward: 1 cylindrical wall + 1 flat bottom."""
    max_r = min(dims.dx, dims.dy) / 2 - CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if max_r < MIN_RADIUS or max_depth < MIN_RADIUS:
        raise ValueError("Stock too small for blind_hole")
    radius = pick_drill_radius(rng, max_r * 0.45, dims.dim_mode, MIN_RADIUS)
    depth = pick_r10(rng, MIN_RADIUS * 1.5, max_depth * 0.75, dims.dim_mode)
    cx, cy = _pick_center_xy(dims, radius, rng)
    return _cylinder_along_z(cx, cy, dims.dz + TOP_MARGIN, radius, depth + TOP_MARGIN)

def make_slanted_through_hole_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Cylinder at random tilt through the stock (MFGEN extension)."""
    max_r = min(dims.dx, dims.dy, dims.dz) / 3 - CLEARANCE
    if max_r < MIN_RADIUS:
        raise ValueError("Stock too small for slanted_through_hole")
    radius = pick_drill_radius(rng, max_r * 0.4, dims.dim_mode, MIN_RADIUS)
    cx, cy = _pick_center_xy(dims, radius, rng)
    cz = rng.uniform(CLEARANCE + radius, dims.dz - CLEARANCE - radius)
    tilt = rng.uniform(0.25, 0.65)
    sign = rng.choice((-1, 1))
    direction = gp_Dir(tilt * sign, tilt * 0.3 * rng.choice((-1, 1)), 1.0)
    length = max(dims.dx, dims.dy, dims.dz) * 1.5
    ax = gp_Ax2(gp_Pnt(cx, cy, cz), direction)
    return BRepPrimAPI_MakeCylinder(ax, radius, length).Shape()


def make_counterbore_hole_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Coaxial step: DIN 974-1 counterbore + pilot hole (ISO 4762)."""
    max_r = min(dims.dx, dims.dy) / 2 - CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if max_r < MIN_RADIUS * 2 or max_depth < MIN_RADIUS * 2:
        raise ValueError("Stock too small for counterbore_hole")

    row = pick_counterbore(rng, max_r * 0.5, max_depth, dims.dim_mode)
    r_inner = row.pilot_d / 2.0
    r_outer = row.cb_diameter / 2.0
    cb_depth = row.cb_depth
    max_pilot = dims.dz - cb_depth - CLEARANCE
    pilot_depth = pick_pilot_hole_depth(
        rng, row.thread, cb_depth, max_pilot, dims.dim_mode
    )
    cx, cy = _pick_center_xy(dims, r_outer, rng)
    z_top = dims.dz + TOP_MARGIN

    outer = _cylinder_along_z(cx, cy, z_top, r_outer, cb_depth + TOP_MARGIN)
    inner_z = dims.dz - cb_depth + TOP_MARGIN
    inner = _cylinder_along_z(cx, cy, inner_z, r_inner, pilot_depth + TOP_MARGIN)
    return _fuse_shapes(outer, inner)


def make_countersink_hole_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Conical mouth (DIN 74 Form F, 90°) + blind pilot cylinder."""
    max_r = min(dims.dx, dims.dy) / 2 - CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if max_r < MIN_RADIUS * 1.5 or max_depth < MIN_RADIUS * 1.5:
        raise ValueError("Stock too small for countersink_hole")

    row = pick_countersink(rng, max_r * 0.55, max_depth, dims.dim_mode)
    r_hole = row.pilot_d / 2.0
    r_mouth = row.cs_diameter / 2.0
    sink_depth = row.sink_depth
    max_pilot = dims.dz - sink_depth - CLEARANCE
    pilot_depth = pick_pilot_hole_depth(
        rng, row.thread, sink_depth, max_pilot, dims.dim_mode
    )
    cx, cy = _pick_center_xy(dims, r_mouth, rng)
    z_top = dims.dz + TOP_MARGIN

    ax = gp_Ax2(gp_Pnt(cx, cy, z_top), gp_Dir(0, 0, -1))
    cone = BRepPrimAPI_MakeCone(ax, r_mouth, r_hole, sink_depth + TOP_MARGIN).Shape()
    cyl_z = dims.dz - sink_depth + TOP_MARGIN
    cylinder = _cylinder_along_z(cx, cy, cyl_z, r_hole, pilot_depth + TOP_MARGIN)
    return _fuse_shapes(cone, cylinder)


def make_counterdrilled_hole_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Large counterbore step + smaller through clearance hole (DIN 974-1 / ISO 4762).

    Pilot diameter d_h is the ISO 20273 clearance through-hole; counter step d_1
    and depth t come from the same DIN 974 row as ``counterbore_hole`` — not two
    arbitrary adjacent ISO 273 drill sizes (which could be 1.0 / 1.2 mm).
    """
    max_r = min(dims.dx, dims.dy) / 2 - CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if max_r < MIN_RADIUS * 2 or max_depth < MIN_RADIUS:
        raise ValueError("Stock too small for counterdrilled_hole")

    row = pick_counterbore(rng, max_r, max_depth, dims.dim_mode)
    r_small = row.pilot_d / 2.0
    r_large = row.cb_diameter / 2.0
    step_depth = min(row.cb_depth, max_depth * 0.85)
    cx, cy = _pick_center_xy(dims, r_large, rng)
    z_top = dims.dz + TOP_MARGIN
    bm = sc.end_margin(dims)

    outer = _cylinder_along_z(cx, cy, z_top, r_large, step_depth + TOP_MARGIN)
    # Pilot through from the mouth plane — do not start below/behind the mouth
    # (a -bm start becomes an outward lip on ±X/±Y mouths after placement).
    inner_len = step_depth + sc.through_span(dims) + bm
    inner = _cylinder_along_z(cx, cy, z_top, r_small, inner_len)
    return _fuse_shapes(outer, inner)


def make_taper_hole_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Conical blind or through hole (ISO taper hole)."""
    max_r = min(dims.dx, dims.dy) / 2 - CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if max_r < MIN_RADIUS * 1.5 or max_depth < MIN_RADIUS:
        raise ValueError("Stock too small for taper_hole")

    r_top = rng.uniform(MIN_RADIUS, max_r * 0.45)
    taper_ratio = rng.uniform(0.35, 0.75)
    r_bottom = r_top * taper_ratio
    cx, cy = _pick_center_xy(dims, r_top, rng)
    through = rng.random() < 0.35

    if through:
        depth = dims.dz + TOP_MARGIN + BOTTOM_MARGIN
        z_top = dims.dz + TOP_MARGIN
        r_bottom = max(r_bottom, 0.15)
    else:
        depth = rng.uniform(MIN_RADIUS * 1.5, max_depth * 0.75)
        z_top = dims.dz + TOP_MARGIN

    r_bottom = max(r_bottom, 0.2)

    ax = gp_Ax2(gp_Pnt(cx, cy, z_top), gp_Dir(0, 0, -1))
    return BRepPrimAPI_MakeCone(ax, r_top, r_bottom, depth).Shape()

