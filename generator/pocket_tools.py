"""Blind pocket tool solids (polygon footprint cut from the top face)."""

from __future__ import annotations

import math
import random
from typing import List, Sequence, Tuple

from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeWire,
)
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCC.Core.gp import gp_Pnt, gp_Vec
from OCC.Core.TopoDS import TopoDS_Shape

from .stock import StockDims

CLEARANCE = 1.5
MIN_SIZE = 2.0
TOP_MARGIN = 1.0


def _wire_from_points(points: Sequence[gp_Pnt]):
    wire_maker = BRepBuilderAPI_MakeWire()
    n = len(points)
    for i in range(n):
        wire_maker.Add(
            BRepBuilderAPI_MakeEdge(points[i], points[(i + 1) % n]).Edge()
        )
    if not wire_maker.IsDone():
        raise RuntimeError("Failed to build pocket wire")
    return wire_maker.Wire()


def _regular_polygon_xy(
    n_sides: int,
    radius: float,
    cx: float,
    cy: float,
    rotation: float,
) -> List[Tuple[float, float]]:
    return [
        (
            cx + radius * math.cos(rotation + 2 * math.pi * i / n_sides),
            cy + radius * math.sin(rotation + 2 * math.pi * i / n_sides),
        )
        for i in range(n_sides)
    ]


def _extrude_down_from_top(wire, depth: float, z_top: float) -> TopoDS_Shape:
    face_maker = BRepBuilderAPI_MakeFace(wire)
    if not face_maker.IsDone():
        raise RuntimeError("Failed to build pocket face")
    prism = BRepPrimAPI_MakePrism(
        face_maker.Face(), gp_Vec(0, 0, -(depth + TOP_MARGIN))
    )
    if not prism.IsDone():
        raise RuntimeError("Pocket prism extrusion failed")
    return prism.Shape()


def make_triangular_pocket_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Isosceles triangle pocket from +Z: 3 walls + bottom = 4 faces."""
    from .build_context import get_build_context

    max_base = dims.dx - 2 * CLEARANCE
    max_height = dims.dy - 2 * CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if min(max_base, max_height, max_depth) < MIN_SIZE:
        raise ValueError("Stock too small for triangular_pocket")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.width is not None:
        base = ctx.sampled.width
        height = ctx.sampled.height or ctx.sampled.footprint_v
        depth = ctx.sampled.depth or ctx.sampled.footprint_v
    else:
        base = rng.uniform(MIN_SIZE, max_base * 0.55)
        height = rng.uniform(MIN_SIZE, max_height * 0.55)
        depth = rng.uniform(MIN_SIZE, max_depth * 0.75)

    z_top = _z_top(dims)
    cx, cy = _stock_center_xy(dims)
    x0 = cx - base / 2.0
    y0 = cy - height / 3.0

    points = [
        gp_Pnt(x0, y0, z_top),
        gp_Pnt(x0 + base, y0, z_top),
        gp_Pnt(x0 + base / 2, y0 + height, z_top),
    ]
    return _extrude_down_from_top(_wire_from_points(points), depth, z_top)


def _stock_center_xy(dims: StockDims) -> Tuple[float, float]:
    """Canonical mouth center before :func:`place_on_stock_uv` (showcase pattern)."""
    return dims.dx / 2.0, dims.dy / 2.0


def _z_top(dims: StockDims) -> float:
    return dims.dz + TOP_MARGIN


def make_hexagonal_pocket_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Regular hexagon pocket from +Z: 6 walls + bottom = 7 faces."""
    from .build_context import get_build_context

    max_radius = min(dims.dx, dims.dy) / 2 - CLEARANCE
    max_depth = dims.dz - CLEARANCE
    if max_radius < MIN_SIZE or max_depth < MIN_SIZE:
        raise ValueError("Stock too small for hexagonal_pocket")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.radius is not None:
        radius = ctx.sampled.radius
        depth = ctx.sampled.depth or ctx.sampled.footprint_v
        rotation = ctx.sampled.rotation if ctx.sampled.rotation is not None else 0.0
    else:
        radius = rng.uniform(MIN_SIZE, max_radius * 0.55)
        depth = rng.uniform(MIN_SIZE, max_depth * 0.75)
        rotation = rng.uniform(0, 2 * math.pi)

    cx, cy = _stock_center_xy(dims)
    z_top = _z_top(dims)
    xy = _regular_polygon_xy(6, radius, cx, cy, rotation)
    points = [gp_Pnt(x, y, z_top) for x, y in xy]
    return _extrude_down_from_top(_wire_from_points(points), depth, z_top)
