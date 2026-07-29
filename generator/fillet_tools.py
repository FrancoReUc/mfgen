"""Fillet (round) edge selection — mirrors chamfer_tools."""

from __future__ import annotations

import random
from typing import List

from OCC.Core.BRep import BRep_Tool
from OCC.Core.TopAbs import TopAbs_EDGE
from OCC.Core.TopExp import TopExp_Explorer, topexp
from OCC.Core.TopoDS import topods

from . import scaling as sc
from .stock import StockDims


def _on_exterior_shell(x: float, y: float, dims: StockDims, tol: float) -> bool:
    cl = sc.clearance(dims)
    return (
        x <= cl + tol
        or x >= dims.dx - cl - tol
        or y <= cl + tol
        or y >= dims.dy - cl - tol
    )


def find_top_horizontal_edges(shape, dims: StockDims) -> List:
    """Top-perimeter horizontal edges suitable for exterior fillets.

    Excludes slot/pocket rim edges that lie on the top plane but are interior.
    """
    z_top = dims.dz
    tol = sc.edge_tol(dims)
    min_len = sc.min_feature(dims) * 0.5
    found: List = []

    exp = TopExp_Explorer(shape, TopAbs_EDGE)
    while exp.More():
        edge = topods.Edge(exp.Current())
        v1 = topexp.FirstVertex(edge)
        v2 = topexp.LastVertex(edge)
        p1 = BRep_Tool.Pnt(v1)
        p2 = BRep_Tool.Pnt(v2)

        if abs(p1.Z() - z_top) > tol or abs(p2.Z() - z_top) > tol:
            exp.Next()
            continue

        span_xy = max(abs(p1.X() - p2.X()), abs(p1.Y() - p2.Y()))
        if span_xy < min_len:
            exp.Next()
            continue

        mx = (p1.X() + p2.X()) / 2.0
        my = (p1.Y() + p2.Y()) / 2.0
        if not _on_exterior_shell(mx, my, dims, tol):
            exp.Next()
            continue

        found.append(edge)
        exp.Next()

    return found


def pick_fillet_edges(shape, dims: StockDims, rng: random.Random) -> List:
    edges = find_top_horizontal_edges(shape, dims)
    if not edges:
        return []
    rng.shuffle(edges)
    n = rng.randint(1, min(3, len(edges)))
    return edges[:n]
