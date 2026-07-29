"""Build through-cutting tool solids as extruded polygon cross-sections.

Shared by triangular_passage, hexagonal_passage, and future polygon features.
Uses BRepPrimAPI_MakePrism (not BRepFeat) — distinct from MFCAD++.
"""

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

from . import scaling as sc
from .build_context import get_build_context, pick_canonical_xz_center
from .stock import StockDims

CLEARANCE = 1.5
END_MARGIN = 1.0


def _wire_from_points(points: Sequence[gp_Pnt]):
    wire_maker = BRepBuilderAPI_MakeWire()
    n = len(points)
    for i in range(n):
        edge = BRepBuilderAPI_MakeEdge(points[i], points[(i + 1) % n]).Edge()
        wire_maker.Add(edge)
    if not wire_maker.IsDone():
        raise RuntimeError("Failed to build polygon wire")
    return wire_maker.Wire()


def _extrude_wire(wire, vector: gp_Vec) -> TopoDS_Shape:
    face = BRepBuilderAPI_MakeFace(wire).Face()
    prism = BRepPrimAPI_MakePrism(face, vector)
    if not prism.IsDone():
        raise RuntimeError("Prism extrusion failed")
    return prism.Shape()


def _regular_polygon_uv(
    n_sides: int,
    radius: float,
    cu: float,
    cv: float,
    rotation: float,
) -> List[Tuple[float, float]]:
    return [
        (
            cu + radius * math.cos(rotation + 2 * math.pi * i / n_sides),
            cv + radius * math.sin(rotation + 2 * math.pi * i / n_sides),
        )
        for i in range(n_sides)
    ]


def _max_inscribed_radius(dims: StockDims, axis: str) -> float:
    """Conservative max circumradius for a polygon in the cross-section."""
    if axis == "x":
        return min(dims.dy, dims.dz) / 2 - CLEARANCE
    if axis == "y":
        return min(dims.dx, dims.dz) / 2 - CLEARANCE
    return min(dims.dx, dims.dy) / 2 - CLEARANCE


def _center_uv(dims: StockDims, axis: str, radius: float, rng: random.Random) -> Tuple[float, float]:
    if axis == "x":
        u_range = (CLEARANCE + radius, dims.dy - CLEARANCE - radius)
        v_range = (CLEARANCE + radius, dims.dz - CLEARANCE - radius)
    elif axis == "y":
        u_range = (CLEARANCE + radius, dims.dx - CLEARANCE - radius)
        v_range = (CLEARANCE + radius, dims.dz - CLEARANCE - radius)
    else:
        u_range = (CLEARANCE + radius, dims.dx - CLEARANCE - radius)
        v_range = (CLEARANCE + radius, dims.dy - CLEARANCE - radius)
    if u_range[0] >= u_range[1] or v_range[0] >= v_range[1]:
        raise ValueError(f"Stock too small for polygon tool along {axis}")
    return rng.uniform(*u_range), rng.uniform(*v_range)


def _uv_to_points(axis: str, u: float, v: float, margin: float) -> gp_Pnt:
    if axis == "x":
        return gp_Pnt(-margin, u, v)
    if axis == "y":
        return gp_Pnt(u, -margin, v)
    return gp_Pnt(u, v, -margin)


def _extrusion_vector_y(dims: StockDims) -> gp_Vec:
    return gp_Vec(0, sc.through_span(dims), 0)


def make_regular_polygon_through_tool(
    dims: StockDims,
    rng: random.Random,
    n_sides: int,
    min_radius: float | None = None,
) -> TopoDS_Shape:
    """Through prism with a regular n-gon cross-section (hexagon, etc.).

    Canonical: polygon in XZ at y=-margin, extruded along +Y.
    """
    floor_r = min_radius if min_radius is not None else sc.passage_min_radius(dims)
    em = sc.end_margin(dims)
    axis = "y"
    cap_r = sc.max_passage_extent(dims) / 2.0
    max_r = min(_max_inscribed_radius(dims, axis), cap_r)
    if max_r < floor_r:
        raise ValueError(f"Stock too small for {n_sides}-gon passage")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.radius is not None:
        radius = ctx.sampled.radius
        cu = ctx.planned_cx if ctx.planned_cx is not None else dims.dx / 2
        cv = ctx.planned_cz if ctx.planned_cz is not None else dims.dz / 2
    else:
        radius = rng.uniform(floor_r, max_r)
        span = radius * 2.0
        cu, cv = pick_canonical_xz_center(dims, rng, span, span)

    rotation = rng.uniform(0, 2 * math.pi)
    uv_pts = _regular_polygon_uv(n_sides, radius, cu, cv, rotation)
    cl = sc.clearance(dims)
    for u, v in uv_pts:
        if not (cl <= u <= dims.dx - cl and cl <= v <= dims.dz - cl):
            raise ValueError(f"{n_sides}-gon passage cross-section exceeds stock bounds")
    points = [_uv_to_points(axis, u, v, em) for u, v in uv_pts]
    wire = _wire_from_points(points)
    return _extrude_wire(wire, _extrusion_vector_y(dims))


def _isosceles_triangle_uv(
    rng: random.Random,
    dims: StockDims,
    axis: str,
) -> List[Tuple[float, float]]:
    """Random isosceles triangle (base horizontal in U, apex toward +V)."""
    if axis == "x":
        span_u, span_v = dims.dy, dims.dz
    elif axis == "y":
        span_u, span_v = dims.dx, dims.dz
    else:
        span_u, span_v = dims.dx, dims.dy

    max_base = span_u - 2 * CLEARANCE
    max_height = span_v - 2 * CLEARANCE
    min_side = 2.0
    if max_base < min_side or max_height < min_side:
        raise ValueError(f"Stock too small for triangular passage along {axis}")

    base = rng.uniform(min_side, max_base * 0.65)
    height = rng.uniform(min_side, max_height * 0.65)
    cu, cv = pick_canonical_xz_center(dims, rng, base, height)
    u0 = cu - base / 2.0
    v0 = cv - height / 3.0
    u0 = max(CLEARANCE, min(u0, span_u - CLEARANCE - base))
    v0 = max(CLEARANCE, min(v0, span_v - CLEARANCE - height))

    apex_u = u0 + base / 2
    apex_v = v0 + height
    return [(u0, v0), (u0 + base, v0), (apex_u, apex_v)]


def make_triangular_through_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Through prism with a triangular cross-section (3 inner walls).

    Canonical: triangle in XZ at y=-margin, extruded along +Y.
    """
    em = sc.end_margin(dims)
    axis = "y"
    uv_pts = _isosceles_triangle_uv(rng, dims, axis)
    points = [_uv_to_points(axis, u, v, em) for u, v in uv_pts]
    wire = _wire_from_points(points)
    return _extrude_wire(wire, _extrusion_vector_y(dims))
