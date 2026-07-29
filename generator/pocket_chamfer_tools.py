"""Pocket chamfer helpers (used by ``pocket_with_chamfer``, not a standalone label)."""

from __future__ import annotations

import random
from typing import List, Tuple

from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepFilletAPI import BRepFilletAPI_MakeChamfer
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCC.Core.gp import gp_Pnt
from OCC.Core.TopAbs import TopAbs_EDGE
from OCC.Core.TopExp import TopExp_Explorer, topexp
from OCC.Core.TopoDS import TopoDS_Shape, topods

from . import scaling as sc
from .stock import StockDims

CLEARANCE = 1.5
TOP_MARGIN = 1.0


def min_chamfer(dims: StockDims) -> float:
    return sc.min_chamfer(dims)


def max_chamfer(dims: StockDims) -> float:
    return sc.max_chamfer(dims)


# Backward-compat module constants (gallery cube ~10 mm).
MIN_CHAMFER = 0.4
MAX_CHAMFER = 1.5


def pick_pocket_region(dims: StockDims, rng: random.Random) -> Tuple[float, float, float, float, float]:
    """Return (x0, y0, width, height, depth) for a rectangular pocket footprint."""
    cl = sc.clearance(dims)
    mn = sc.min_feature(dims)
    max_w = dims.dx - 2 * cl
    max_h = dims.dy - 2 * cl
    max_d = dims.dz - cl
    width = rng.uniform(mn, max_w * 0.4)
    height = rng.uniform(mn, max_h * 0.4)
    depth = rng.uniform(mn, max_d * 0.6)
    x0 = rng.uniform(cl, dims.dx - cl - width)
    y0 = rng.uniform(cl, dims.dy - cl - height)
    return x0, y0, width, height, depth


def find_pocket_bottom_edges(
    shape,
    x0: float,
    y0: float,
    width: float,
    height: float,
    z_floor: float,
    tol: float = 0.35,
) -> List:
    """Horizontal edges on the pocket floor (z ≈ z_floor) where floor meets walls."""
    x1, y1 = x0 + width, y0 + height
    found: List = []

    exp = TopExp_Explorer(shape, TopAbs_EDGE)
    while exp.More():
        edge = topods.Edge(exp.Current())
        p1 = BRep_Tool.Pnt(topexp.FirstVertex(edge))
        p2 = BRep_Tool.Pnt(topexp.LastVertex(edge))

        if abs(p1.Z() - p2.Z()) > tol:
            exp.Next()
            continue
        if abs(p1.Z() - z_floor) > tol or abs(p2.Z() - z_floor) > tol:
            exp.Next()
            continue

        dx = abs(p1.X() - p2.X())
        dy = abs(p1.Y() - p2.Y())
        if dx + dy < tol:
            exp.Next()
            continue

        mx = (p1.X() + p2.X()) / 2
        my = (p1.Y() + p2.Y()) / 2
        on_x_side = (abs(mx - x0) < tol or abs(mx - x1) < tol) and y0 - tol <= my <= y1 + tol
        on_y_side = (abs(my - y0) < tol or abs(my - y1) < tol) and x0 - tol <= mx <= x1 + tol
        if on_x_side or on_y_side:
            found.append(edge)
        exp.Next()

    return found


def chamfer_pocket_box_floor(
    pocket: TopoDS_Shape,
    x0: float,
    y0: float,
    width: float,
    height: float,
    z_floor: float,
    size: float,
) -> TopoDS_Shape:
    """45° chamfer on the four floor perimeter edges of an isolated pocket prism."""
    edges = find_pocket_bottom_edges(pocket, x0, y0, width, height, z_floor)
    if len(edges) < 4:
        raise RuntimeError(
            f"pocket_with_chamfer: expected 4 floor edges, found {len(edges)}"
        )

    chamfer = BRepFilletAPI_MakeChamfer(pocket)
    added = 0
    for edge in edges[:4]:
        try:
            chamfer.Add(size, edge)
            added += 1
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"pocket_with_chamfer: chamfer.Add failed: {exc}") from exc
    if added < 4:
        raise RuntimeError(f"pocket_with_chamfer: only {added}/4 chamfer edges added")

    chamfer.Build()
    if not chamfer.IsDone():
        raise RuntimeError("pocket_with_chamfer: BRepFilletAPI_MakeChamfer failed")
    return chamfer.Shape()


def make_canonical_pocket_with_chamfer_tool(
    dims: StockDims,
    rng: random.Random,
) -> TopoDS_Shape:
    """+Z-canonical pocket prism with 45° chamfer on the four floor perimeter edges.

    Chamfer is applied to the isolated box *before* face placement so floor vs mouth
    edges are unambiguous (``z = z_floor`` vs ``z = z_top``). Placement then rotates
  the finished tool to any of the six stock faces.
    """
    _x0, _y0, width, height, depth = pick_pocket_region(dims, rng)
    cx = dims.dx / 2.0
    cy = dims.dy / 2.0
    x0 = cx - width / 2.0
    y0 = cy - height / 2.0
    z_floor = dims.dz - depth
    pocket = BRepPrimAPI_MakeBox(
        gp_Pnt(x0, y0, z_floor),
        width,
        height,
        depth + TOP_MARGIN,
    ).Shape()

    size = rng.uniform(min_chamfer(dims), min(max_chamfer(dims), depth * 0.25))
    return chamfer_pocket_box_floor(pocket, x0, y0, width, height, z_floor, size)


def find_pocket_vertical_edges(
    shape,
    x0: float,
    y0: float,
    width: float,
    height: float,
    z_floor: float,
    tol: float = 0.35,
) -> List:
    """Vertical edges whose mid-point lies inside the pocket footprint near the floor."""
    found: List = []
    x1, y1 = x0 + width, y0 + height

    exp = TopExp_Explorer(shape, TopAbs_EDGE)
    while exp.More():
        edge = topods.Edge(exp.Current())
        v1 = topexp.FirstVertex(edge)
        v2 = topexp.LastVertex(edge)
        p1 = BRep_Tool.Pnt(v1)
        p2 = BRep_Tool.Pnt(v2)

        dz = abs(p1.Z() - p2.Z())
        dx = abs(p1.X() - p2.X())
        dy = abs(p1.Y() - p2.Y())
        if dz < 0.4 or dx > 0.08 or dy > 0.08:
            exp.Next()
            continue

        mx = (p1.X() + p2.X()) / 2
        my = (p1.Y() + p2.Y()) / 2
        mz = (p1.Z() + p2.Z()) / 2
        if x0 + tol < mx < x1 - tol and y0 + tol < my < y1 - tol and mz > z_floor - tol:
                found.append(edge)
        exp.Next()

    return found
