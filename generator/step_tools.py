"""Tool solids for step machining features (height discontinuities).

Canonical through-steps are built on +Z (top), opening toward +X, through // Y,
then :mod:`placement` maps them to any stock face.
"""

from __future__ import annotations

import random

from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeSolid,
    BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_Sewing,
)
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
from OCC.Core.gp import gp_Pnt, gp_Vec
from OCC.Core.TopAbs import TopAbs_SHELL
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopoDS import TopoDS_Shape, topods

from . import scaling as sc
from .standards import pick_r10, pick_rect_width
from .stock import StockDims

# Legacy aliases (prefer sc.* with dims for new code).
CLEARANCE = 1.5
MIN_STEP = 2.0
TOP_MARGIN = 1.0
END_MARGIN = 1.0


def _pnt(x: float, y: float, z: float) -> gp_Pnt:
    return gp_Pnt(x, y, z)


def _quad_face(a: gp_Pnt, b: gp_Pnt, c: gp_Pnt, d: gp_Pnt):
    wire = BRepBuilderAPI_MakeWire()
    for p, q in ((a, b), (b, c), (c, d), (d, a)):
        wire.Add(BRepBuilderAPI_MakeEdge(p, q).Edge())
    return BRepBuilderAPI_MakeFace(wire.Wire()).Face()


def _solid_from_faces(faces) -> TopoDS_Shape:
    sewer = BRepBuilderAPI_Sewing(1e-5)
    for face in faces:
        sewer.Add(face)
    sewer.Perform()
    shell = sewer.SewedShape()
    maker = BRepBuilderAPI_MakeSolid()
    exp = TopExp_Explorer(shell, TopAbs_SHELL)
    while exp.More():
        maker.Add(topods.Shell(exp.Current()))
        exp.Next()
    return maker.Solid()


def _extrude_yz_profile(points_yz, x_start: float, length_x: float) -> TopoDS_Shape:
    """Extrude a closed YZ polygon along +X."""
    pts = [gp_Pnt(x_start, y, z) for y, z in points_yz]
    wire_maker = BRepBuilderAPI_MakeWire()
    n = len(pts)
    for i in range(n):
        wire_maker.Add(BRepBuilderAPI_MakeEdge(pts[i], pts[(i + 1) % n]).Edge())
    face = BRepBuilderAPI_MakeFace(wire_maker.Wire()).Face()
    prism = BRepPrimAPI_MakePrism(face, gp_Vec(length_x, 0, 0))
    if not prism.IsDone():
        raise RuntimeError("step prism extrusion failed")
    return prism.Shape()


def make_rectangular_through_step_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Through step: horizontal tread + vertical riser (2 faces)."""
    cl = sc.clearance(dims)
    mn = sc.min_step(dims)
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)
    y_span = sc.through_span(dims)

    max_step = dims.dz - cl
    max_x0 = dims.dx - cl - mn
    if max_step < mn or max_x0 < cl:
        raise ValueError("Stock too small for rectangular_through_step")

    from .build_context import get_build_context

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.depth is not None:
        step_h = ctx.sampled.depth
        x0 = ctx.sampled.offset_x if ctx.sampled.offset_x is not None else dims.dx * 0.35
    else:
        step_h = pick_r10(rng, mn, max_step * 0.55, dims.dim_mode)
        x0 = rng.uniform(dims.dx * 0.35, max_x0)
    z0 = dims.dz - step_h

    tool = BRepPrimAPI_MakeBox(
        gp_Pnt(x0, -em, z0),
        dims.dx + em - x0,
        y_span,
        step_h + tm,
    ).Shape()
    return tool


def make_slanted_through_step_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Through step: horizontal tread + slanted vertical wall in plan (2 faces)."""
    cl = sc.clearance(dims)
    mn = sc.min_step(dims)
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)
    min_span = min(dims.dx, dims.dy)

    max_step = dims.dz - cl
    if max_step < mn or min_span < mn * 2:
        raise ValueError("Stock too small for slanted_through_step")

    step_h = pick_r10(rng, mn, max_step * 0.55, dims.dim_mode)
    z_floor = dims.dz - step_h
    z_top = dims.dz + tm
    x_outer = dims.dx + em

    slant_inset = rng.uniform(min_span * 0.06, min_span * 0.22)
    x_at_y0 = rng.uniform(dims.dx * 0.55 + slant_inset, dims.dx * 0.88)
    x_at_y1 = max(cl, x_at_y0 - slant_inset)

    a = _pnt(x_at_y1, dims.dy, z_floor)
    b = _pnt(x_at_y0, 0.0, z_floor)
    c = _pnt(x_outer, 0.0, z_floor)
    d = _pnt(x_outer, dims.dy, z_floor)
    e = _pnt(x_outer, dims.dy, z_top)
    f = _pnt(x_outer, 0.0, z_top)
    g = _pnt(x_at_y0, 0.0, z_top)
    h = _pnt(x_at_y1, dims.dy, z_top)

    tool = _solid_from_faces(
        [
            _quad_face(a, d, c, b),
            _quad_face(a, h, g, b),
            _quad_face(c, f, e, d),
            _quad_face(g, f, e, h),
            _quad_face(b, g, f, c),
            _quad_face(a, e, d, h),
        ]
    )
    return tool


def make_two_sided_through_step_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Through step along Y: horizontal tread + two slanted walls meeting at a ridge (3 faces).

    Pentagon in plan (reference topology): open at +X, ridge toward -X, extruded down.
    Not a YZ trapezoid extruded in X.
    """
    cl = sc.clearance(dims)
    mn = sc.min_step(dims)
    tm = sc.top_margin(dims)
    em = sc.end_margin(dims)
    min_span = min(dims.dx, dims.dy)

    max_depth = dims.dz - cl
    if max_depth < mn or min_span < mn * 2:
        raise ValueError("Stock too small for two_sided_through_step")

    depth = pick_r10(rng, mn, max_depth * 0.55, dims.dim_mode)
    z_top = dims.dz + tm

    y_center = dims.dy / 2.0
    x_ridge = rng.uniform(dims.dx * 0.40, dims.dx * 0.52)
    inset = rng.uniform(min_span * 0.12, min_span * 0.22)
    x_at = x_ridge + rng.uniform(inset * 0.85, inset * 1.15)
    x_outer = dims.dx + em

    pts = [
        _pnt(x_outer, 0.0, z_top),
        _pnt(x_outer, dims.dy, z_top),
        _pnt(x_at, dims.dy, z_top),
        _pnt(x_ridge, y_center, z_top),
        _pnt(x_at, 0.0, z_top),
    ]

    wire = BRepBuilderAPI_MakeWire()
    for i in range(5):
        wire.Add(BRepBuilderAPI_MakeEdge(pts[i], pts[(i + 1) % 5]).Edge())
    if not wire.IsDone():
        raise RuntimeError("two_sided_through_step wire failed")

    face = BRepBuilderAPI_MakeFace(wire.Wire()).Face()
    prism = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, -(depth + tm)))
    if not prism.IsDone():
        raise RuntimeError("two_sided_through_step extrusion failed")

    return prism.Shape()


def make_rectangular_blind_step_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Corner shelf open on +X/+Y/+Z: tread + back + side, 3 faces."""
    from .build_context import get_build_context

    cl = sc.clearance(dims)
    mn = sc.min_step(dims)
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)

    max_step = dims.dz - cl
    max_len = dims.dy - 2 * cl
    max_x0 = dims.dx - cl - mn
    if max_step < mn or max_len < mn or max_x0 < cl:
        raise ValueError("Stock too small for rectangular_blind_step")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.depth is not None:
        step_h = ctx.sampled.depth
        length = ctx.sampled.height or ctx.sampled.footprint_v
        x0 = ctx.sampled.offset_x if ctx.sampled.offset_x is not None else cl
        y0 = ctx.sampled.offset_y if ctx.sampled.offset_y is not None else cl
    else:
        step_h = pick_r10(rng, mn, max_step * 0.55, dims.dim_mode)
        length = pick_r10(rng, mn, max_len * 0.45, dims.dim_mode)
        x0 = rng.uniform(cl, max_x0)
        y0 = rng.uniform(cl, dims.dy - cl - length)
    z0 = dims.dz - step_h

    tool = BRepPrimAPI_MakeBox(
        gp_Pnt(x0, y0, z0),
        dims.dx + em - x0,
        dims.dy + em - y0,
        step_h + tm,
    ).Shape()
    return tool


def make_triangular_blind_step_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Blind corner step: right triangle on the top face, extruded into the stock (2 faces).

    Topology only (reference STPs): triangle in an exterior corner, two legs flush
    with the stock sides, hypotenuse = slanted wall, bottom = tread.  Values scale
    with ``dims``; tool extends slightly past the corner so boolean cut leaves no
    sliver wall.
    """
    from .build_context import get_build_context

    cl = sc.clearance(dims)
    mn = sc.min_step(dims)
    tm = sc.top_margin(dims)
    em = sc.end_margin(dims)

    max_depth = dims.dz - cl
    min_span = min(dims.dx, dims.dy)
    if max_depth < mn or min_span < mn * 2:
        raise ValueError("Stock too small for triangular_blind_step")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.depth is not None:
        depth = ctx.sampled.depth
        inset_x = ctx.sampled.width or ctx.sampled.footprint_u
        inset_y = ctx.sampled.height or ctx.sampled.footprint_v
    else:
        depth = pick_r10(rng, mn, max_depth * 0.55, dims.dim_mode)
        inset_x = rng.uniform(min_span * 0.28, min_span * 0.48)
        inset_y = rng.uniform(min_span * 0.28, min_span * 0.48)

    z_top = dims.dz + tm

    # Right triangle at +X/+Y top corner; +em pushes the tool through the outer skin.
    p_corner = _pnt(dims.dx + em, dims.dy + em, z_top)
    p_along_x = _pnt(dims.dx + em, dims.dy - inset_y, z_top)
    p_along_y = _pnt(dims.dx - inset_x, dims.dy + em, z_top)

    wire = BRepBuilderAPI_MakeWire()
    for a, b in ((p_corner, p_along_x), (p_along_x, p_along_y), (p_along_y, p_corner)):
        wire.Add(BRepBuilderAPI_MakeEdge(a, b).Edge())
    if not wire.IsDone():
        raise RuntimeError("triangular_blind_step wire failed")

    face = BRepBuilderAPI_MakeFace(wire.Wire()).Face()
    prism = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, -(depth + tm)))
    if not prism.IsDone():
        raise RuntimeError("triangular_blind_step extrusion failed")

    return prism.Shape()
