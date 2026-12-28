"""Circular-profile slots, pockets, steps, and Oring grooves."""

from __future__ import annotations

import random

from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeWire,
)
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
from OCC.Core.GC import GC_MakeArcOfCircle, GC_MakeSegment
from OCC.Core.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt, gp_Vec
from OCC.Core.TopoDS import TopoDS_Shape

from . import scaling as sc
from .stock import StockDims
from .standards import pick_end_mill_width, pick_oring_groove, pick_r10
from .wire_profiles import (
    PASSFEDER_MIN_ASPECT,
    annulus_face_xy,
    extrude_wire_down,
    extrude_wire_through_x,
    passfeder_nut_half_y_open,
    stadium_wire_xy,
    u_groove_wire_yz,
)

CLEARANCE = 1.5
MIN_SIZE = 2.0
TOP_MARGIN = 1.0
END_MARGIN = 1.0


def make_circular_through_slot_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Open-top groove along +X with semicylindrical bottom (MFCAD++ class).

    Geometry: U-profile in YZ, semicylinder axis // +X, open on +Z.
    No DIN/ISO catalog — width from end-mill table, depth = width/2 (half-round).
    Demo STEPs (e.g. model2) illustrate orientation only, not absolute sizes.
    """
    from .build_context import get_build_context

    max_width = min(dims.dy - 2 * CLEARANCE, sc.max_open_groove_width(dims))
    max_depth = min(dims.dz - CLEARANCE, sc.max_open_groove_depth(dims))
    # The limits scale with the stock, so the minimum has to scale too: a fixed
    # MIN_SIZE is larger than the maximum width on stock below about 14 mm.
    min_width = min(MIN_SIZE, sc.min_width(dims))
    if max_width < min_width or max_depth < min_width / 2:
        raise ValueError("Stock too small for circular_through_slot")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.width is not None:
        width = ctx.sampled.width
        depth = ctx.sampled.depth or min(width / 2.0, max_depth)
        cy = ctx.planned_cy if ctx.planned_cy is not None else ctx.sampled.center_y
        if cy is None:
            cy = rng.uniform(CLEARANCE + width / 2, dims.dy - CLEARANCE - width / 2)
    else:
        width = pick_end_mill_width(rng, min_width, max_width, dims.dim_mode)
        depth = min(width / 2.0, max_depth)
        cy = rng.uniform(CLEARANCE + width / 2, dims.dy - CLEARANCE - width / 2)

    wire = u_groove_wire_yz(cy, width, dims.dz, depth, x_plane=-sc.end_margin(dims))
    return extrude_wire_through_x(wire, sc.long_span(dims), sc.end_margin(dims))


def make_circular_end_pocket_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Stadium blind pocket from +Z: 2 straight + 2 curved walls + bottom."""
    from .build_context import get_build_context
    from .pocket_tools import _stock_center_xy, _z_top

    max_len = dims.dx - 2 * CLEARANCE
    max_w = dims.dy - 2 * CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if min(max_len, max_w, max_depth) < MIN_SIZE:
        raise ValueError("Stock too small for circular_end_pocket")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.width is not None:
        width = ctx.sampled.width
        length = ctx.sampled.height or ctx.sampled.footprint_u
        depth = ctx.sampled.depth or ctx.sampled.footprint_v
    else:
        width = pick_end_mill_width(rng, MIN_SIZE, max_w * 0.5, dims.dim_mode)
        length = pick_end_mill_width(rng, width + MIN_SIZE, max_len * 0.55, dims.dim_mode)
        depth = pick_r10(rng, MIN_SIZE, max_depth * 0.75, dims.dim_mode)

    cx, cy = _stock_center_xy(dims)
    z_top = _z_top(dims)
    wire = stadium_wire_xy(cx, cy, length, width, z_top)
    return extrude_wire_down(wire, depth)


def _pick_passfeder_dims(
    rng: random.Random,
    max_length_long: float,
    max_width_short: float,
) -> tuple[float, float]:
    """Pick racetrack length (long axis) and width (short axis) with MFCAD aspect ratio."""
    width_cap = min(max_width_short, max_length_long / PASSFEDER_MIN_ASPECT)
    if width_cap < MIN_SIZE:
        raise ValueError("Stock too small for Passfedernut half-slot aspect ratio")
    width_short = rng.uniform(MIN_SIZE, width_cap)
    min_length = width_short * PASSFEDER_MIN_ASPECT
    length_long = rng.uniform(min_length, max_length_long)
    return length_long, width_short


def make_v_circular_end_blind_slot_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Half Passfedernut (long // Y) open on +Y: D-slot, one semicircular back."""
    from .build_context import get_build_context

    max_width = dims.dx - 2 * CLEARANCE
    max_depth = dims.dz - CLEARANCE
    max_span_y = dims.dy - CLEARANCE
    if min(max_width, max_depth, max_span_y) < MIN_SIZE:
        raise ValueError("Stock too small for v_circular_end_blind_slot")

    ctx = get_build_context()
    sampled = ctx.sampled if ctx is not None else None
    if sampled is not None and sampled.width is not None:
        width_short = min(float(sampled.width), max_width)
        length_long = min(float(sampled.height or sampled.footprint_v), max_span_y)
        depth = float(sampled.depth) if sampled.depth is not None else max_depth * 0.75
        depth = min(max(MIN_SIZE, depth), max_depth * 0.75)
    else:
        length_long, width_short = _pick_passfeder_dims(rng, max_span_y, max_width * 0.35)
        depth = rng.uniform(MIN_SIZE, max_depth * 0.75)
    x0 = dims.dx / 2.0 - width_short / 2.0
    z_top = dims.dz
    y_open = dims.dy
    y_back = max(CLEARANCE, y_open - length_long)

    wire = passfeder_nut_half_y_open(
        x0, y_back, length_long, width_short, "y", y_open, z_top
    )
    return extrude_wire_down(wire, depth)


def make_h_circular_end_blind_slot_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Half Passfedernut (long // X) open on +Y: two semicircular back corners."""
    from .build_context import get_build_context

    max_len = dims.dx - 2 * CLEARANCE
    max_span_y = dims.dy - CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if min(max_len, max_span_y, max_depth) < MIN_SIZE:
        raise ValueError("Stock too small for h_circular_end_blind_slot")

    ctx = get_build_context()
    sampled = ctx.sampled if ctx is not None else None
    if sampled is not None and sampled.width is not None:
        length_long = min(float(sampled.width), max_len)
        width_short = min(float(sampled.height or sampled.footprint_v), max_span_y)
        depth = float(sampled.depth) if sampled.depth is not None else max_depth * 0.75
        depth = min(max(MIN_SIZE, depth), max_depth * 0.75)
    else:
        length_long, width_short = _pick_passfeder_dims(rng, max_len, max_span_y * 0.35)
        depth = rng.uniform(MIN_SIZE, max_depth * 0.75)
    x0 = dims.dx / 2.0 - length_long / 2.0
    z_top = dims.dz
    y_open = dims.dy
    y_back = max(CLEARANCE, y_open - width_short)

    wire = passfeder_nut_half_y_open(
        x0, y_back, length_long, width_short, "x", y_open, z_top
    )
    return extrude_wire_down(wire, depth)


def make_oring_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Annular groove cut from top face (ISO 3601 static face seal)."""
    from .build_context import get_build_context

    max_r = min(dims.dx, dims.dy) / 2 - CLEARANCE
    max_depth = dims.dz * 0.35
    if max_r < MIN_SIZE or max_depth < 0.8:
        raise ValueError("Stock too small for Oring")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.radius is not None:
        outer_r = ctx.sampled.radius
        half_w = (ctx.sampled.width or ctx.sampled.footprint_u) / 2.0
        depth = ctx.sampled.depth or ctx.sampled.footprint_v
        cx = ctx.sampled.offset_x if ctx.sampled.offset_x is not None else dims.dx / 2
        cy = ctx.sampled.offset_y if ctx.sampled.offset_y is not None else dims.dy / 2
    else:
        groove = pick_oring_groove(rng, max_r * 0.45, max_depth, dims.dim_mode)
        half_w = groove.groove_width / 2.0
        center_r = rng.uniform(CLEARANCE + half_w, max_r * 0.45 - half_w)
        if center_r < CLEARANCE + half_w:
            center_r = CLEARANCE + half_w
        outer_r = center_r + half_w
        depth = groove.groove_depth
        cx = rng.uniform(CLEARANCE + outer_r, dims.dx - CLEARANCE - outer_r)
        cy = rng.uniform(CLEARANCE + outer_r, dims.dy - CLEARANCE - outer_r)

    inner_r = outer_r - half_w
    z_top = dims.dz + TOP_MARGIN
    face = annulus_face_xy(cx, cy, outer_r, inner_r, z_top)
    prism = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, -(depth + TOP_MARGIN)))
    if not prism.IsDone():
        raise RuntimeError("Oring groove extrusion failed")
    return prism.Shape()


def make_circular_blind_step_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Blind step at exterior +X/+Y corner with tangent quarter-cylinder wall.

    Geometry (MFCAD++ class): sector at (dx, dy), axis // +Z, arc tangent to
    x=dx and y=dy, tread at z = dz - step_h.
    No DIN/ISO catalog — radius and step height from R10 preferred sizes.
    Demo STEPs (e.g. model1) illustrate orientation only, not absolute sizes.
    """
    max_r = min(dims.dx, dims.dy) - CLEARANCE
    max_step = dims.dz - CLEARANCE
    if max_r < MIN_SIZE or max_step < MIN_SIZE:
        raise ValueError("Stock too small for circular_blind_step")

    from .build_context import get_build_context

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.radius is not None:
        radius = ctx.sampled.radius
        step_h = ctx.sampled.depth or ctx.sampled.footprint_v
    else:
        radius = pick_r10(rng, MIN_SIZE, max_r * 0.45, dims.dim_mode)
        step_h = pick_r10(rng, MIN_SIZE, max_step * 0.55, dims.dim_mode)
    z0 = dims.dz - step_h

    # Exterior convex corner at (+X, +Y) — matches Siemens NX / MFCAD Fig. 4 (n).
    x1 = dims.dx
    y1 = dims.dy

    p_corner = gp_Pnt(x1, y1, z0)
    p_x = gp_Pnt(x1 - radius, y1, z0)
    p_y = gp_Pnt(x1, y1 - radius, z0)
    arc_center = gp_Pnt(x1, y1, z0)
    normal = gp_Dir(0, 0, 1)

    wire_maker = BRepBuilderAPI_MakeWire()
    wire_maker.Add(BRepBuilderAPI_MakeEdge(GC_MakeSegment(p_corner, p_x).Value()).Edge())
    wire_maker.Add(
        BRepBuilderAPI_MakeEdge(
            GC_MakeArcOfCircle(
                gp_Circ(gp_Ax2(arc_center, normal), radius), p_x, p_y, True
            ).Value()
        ).Edge()
    )
    wire_maker.Add(BRepBuilderAPI_MakeEdge(GC_MakeSegment(p_y, p_corner).Value()).Edge())
    if not wire_maker.IsDone():
        raise RuntimeError("circular_blind_step sector wire failed")

    face = BRepBuilderAPI_MakeFace(wire_maker.Wire()).Face()
    prism = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, step_h + TOP_MARGIN))
    if not prism.IsDone():
        raise RuntimeError("circular_blind_step extrusion failed")
    return prism.Shape()
