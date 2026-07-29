"""Tool solids for open slots (grooves) cut from the stock top face.

Slots differ from passages: they are open on the top (+Z) face. Through-slots
also break out through one in-plane direction; blind-slots have a closed end.
"""

from __future__ import annotations

import random

from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeWire,
)
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
from OCC.Core.gp import gp_Pnt, gp_Vec
from OCC.Core.TopoDS import TopoDS_Shape

from . import scaling as sc
from .build_context import get_build_context
from .standards import pick_r10, pick_rect_width
from .stock import StockDims

CLEARANCE = 1.5
MIN_WIDTH = 1.5
MIN_DEPTH = 2.0
TOP_MARGIN = 1.0
END_MARGIN = 1.0


def make_rectangular_through_slot_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Open-top slot through the full Y extent: bottom + two side walls (3 faces)."""
    cl = sc.clearance(dims)
    mn_w = sc.min_width(dims)
    mn_d = sc.min_step(dims)
    tm = sc.top_margin(dims)

    max_width = min(dims.dx - 2 * cl, sc.max_open_groove_width(dims))
    max_depth = min(dims.dz - cl, sc.max_open_groove_depth(dims))
    if max_width < mn_w or max_depth < mn_d:
        raise ValueError("Stock too small for rectangular_through_slot")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.width is not None:
        width = ctx.sampled.width
        depth = ctx.sampled.depth or mn_d
    else:
        width = pick_rect_width(rng, mn_w, max_width, dims.dim_mode)
        depth = pick_r10(rng, mn_d, max_depth, dims.dim_mode)
    cx = dims.dx / 2.0
    x0 = cx - width / 2.0
    z0 = dims.dz - depth

    tool = BRepPrimAPI_MakeBox(
        gp_Pnt(x0, 0.0, z0),
        width,
        dims.dy,
        depth + tm,
    ).Shape()
    return tool


def make_triangular_through_slot_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """V-shaped open-top slot through Y: two inclined walls only (2 faces)."""
    cl = sc.clearance(dims)
    mn_w = sc.min_width(dims)
    mn_d = sc.min_step(dims)
    tm = sc.top_margin(dims)

    max_width = dims.dx - 2 * cl
    max_depth = dims.dz - cl
    if max_width < mn_w or max_depth < mn_d:
        raise ValueError("Stock too small for triangular_through_slot")

    width = rng.uniform(mn_w, max_width * 0.5)
    depth = rng.uniform(mn_d, max_depth * 0.85)
    cx = dims.dx / 2.0
    x0 = cx - width / 2.0
    z_top = dims.dz + tm
    z_apex = dims.dz - depth

    p1 = gp_Pnt(x0, 0.0, z_top)
    p2 = gp_Pnt(x0 + width, 0.0, z_top)
    p3 = gp_Pnt(x0 + width / 2, 0.0, z_apex)

    wire_maker = BRepBuilderAPI_MakeWire()
    for a, b in ((p1, p2), (p2, p3), (p3, p1)):
        wire_maker.Add(BRepBuilderAPI_MakeEdge(a, b).Edge())
    face = BRepBuilderAPI_MakeFace(wire_maker.Wire()).Face()
    prism = BRepPrimAPI_MakePrism(face, gp_Vec(0, dims.dy, 0))
    if not prism.IsDone():
        raise RuntimeError("triangular_through_slot prism failed")
    return prism.Shape()


def make_rectangular_blind_slot_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Open-top blind slot on +Z: closed back toward +Y inside the stock."""
    cl = sc.clearance(dims)
    mn_w = sc.min_width(dims)
    mn_d = sc.min_step(dims)
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)

    max_depth = dims.dz - cl
    max_width = dims.dx - 2 * cl
    if max_depth < mn_d or max_width < mn_w:
        raise ValueError("Stock too small for rectangular_blind_slot")

    depth = pick_r10(rng, mn_d, max_depth * 0.75, dims.dim_mode)
    width = pick_rect_width(rng, mn_w, max_width * 0.45, dims.dim_mode)
    z0 = dims.dz - depth
    x0 = rng.uniform(cl, dims.dx - cl - width)
    y_back = rng.uniform(cl, dims.dy * 0.45)
    return BRepPrimAPI_MakeBox(
        gp_Pnt(x0, y_back, z0),
        width,
        dims.dy + em - y_back,
        depth + tm,
    ).Shape()


def make_t_slot_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """T-shaped slot through the stock: narrow mouth + wider undercut (ISO tee).

    Canonical: open on +Z, profile in X–Z, extruded along Y. Face placement
    in :class:`MachiningFeature` maps to any of the six stock faces.
    """
    cl = sc.clearance(dims)
    mn_w = sc.min_width(dims)
    mn_d = sc.min_step(dims)
    tm = sc.top_margin(dims)
    gap = sc.t_slot_gap(dims)

    max_depth = dims.dz - cl
    max_w = min(dims.dx, dims.dy, dims.dz) - 2 * cl
    if max_w < mn_w * 2 or max_depth < mn_d * 1.5:
        raise ValueError("Stock too small for t_slot")

    w_top = rng.uniform(mn_w, max_w * 0.22)
    w_bot = rng.uniform(w_top + gap, min(max_w * 0.42, w_top * 2.5))
    depth = rng.uniform(mn_d, max_depth * 0.8)
    z0 = dims.dz - depth
    shoulder_z = rng.uniform(z0 + mn_d * 0.5, dims.dz - mn_d * 0.4)

    cx = dims.dx / 2.0

    from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Fuse

    low = BRepPrimAPI_MakeBox(
        gp_Pnt(cx - w_bot / 2, 0.0, z0),
        w_bot,
        dims.dy,
        shoulder_z - z0,
    ).Shape()
    up = BRepPrimAPI_MakeBox(
        gp_Pnt(cx - w_top / 2, 0.0, shoulder_z),
        w_top,
        dims.dy,
        dims.dz + tm - shoulder_z,
    ).Shape()
    fused = BRepAlgoAPI_Fuse(low, up)
    fused.Build()
    if not fused.IsDone():
        raise RuntimeError("t_slot fuse failed")
    return fused.Shape()
