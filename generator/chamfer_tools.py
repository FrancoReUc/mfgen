"""Chamfer on exterior box corners (boolean wedge cut, full-height)."""

from __future__ import annotations

import random
from typing import List, Tuple

from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeWire,
)
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCC.Core.gp import gp_Pnt, gp_Vec
from OCC.Core.TopoDS import TopoDS_Shape

from . import scaling as sc
from .stock import StockDims

Corner = Tuple[float, float]  # (x, y) of a stock corner in plan


def _pnt(x: float, y: float, z: float) -> gp_Pnt:
    return gp_Pnt(x, y, z)


def _all_corners(dims: StockDims) -> List[Corner]:
    return [
        (0.0, 0.0),
        (0.0, dims.dy),
        (dims.dx, 0.0),
        (dims.dx, dims.dy),
    ]


def pick_chamfer_corners(dims: StockDims, rng: random.Random) -> List[Corner]:
    corners = _all_corners(dims)
    rng.shuffle(corners)
    n = rng.randint(1, min(4, len(corners)))
    return corners[:n]


def make_corner_chamfer_wedge(
    corner: Corner,
    size: float,
    dims: StockDims,
) -> TopoDS_Shape:
    """Right-triangle prism along Z removing material at one exterior corner."""
    cx, cy = corner
    tm = sc.top_margin(dims)
    z0 = -tm
    height = dims.dz + 2 * tm

    dx, dy = dims.dx, dims.dy
    tol = 1e-3

    if abs(cx) <= tol and abs(cy) <= tol:
        pts = [_pnt(0, 0, z0), _pnt(size, 0, z0), _pnt(0, size, z0)]
    elif abs(cx) <= tol and abs(cy - dy) <= tol:
        pts = [_pnt(0, dy, z0), _pnt(size, dy, z0), _pnt(0, dy - size, z0)]
    elif abs(cx - dx) <= tol and abs(cy) <= tol:
        pts = [_pnt(dx, 0, z0), _pnt(dx - size, 0, z0), _pnt(dx, size, z0)]
    elif abs(cx - dx) <= tol and abs(cy - dy) <= tol:
        pts = [_pnt(dx, dy, z0), _pnt(dx - size, dy, z0), _pnt(dx, dy - size, z0)]
    else:
        raise ValueError(f"Not a stock corner: {corner}")

    wire = BRepBuilderAPI_MakeWire()
    for i in range(3):
        wire.Add(BRepBuilderAPI_MakeEdge(pts[i], pts[(i + 1) % 3]).Edge())
    if not wire.IsDone():
        raise RuntimeError("chamfer wedge wire failed")

    face = BRepBuilderAPI_MakeFace(wire.Wire()).Face()
    prism = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, height))
    if not prism.IsDone():
        raise RuntimeError("chamfer wedge extrusion failed")
    return prism.Shape()
