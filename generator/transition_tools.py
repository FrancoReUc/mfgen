"""Interior edge selection for inner chamfer / inner fillet features."""

from __future__ import annotations

import random
from typing import List, Tuple

from OCC.Core.BRep import BRep_Tool
from OCC.Core.TopAbs import TopAbs_EDGE
from OCC.Core.TopExp import TopExp_Explorer, topexp
from OCC.Core.TopoDS import topods

from .pocket_chamfer_tools import find_pocket_vertical_edges, pick_pocket_region
from .stock import StockDims

CLEARANCE = 1.5


def _on_outer_shell(mx: float, my: float, mz: float, dims: StockDims, tol: float) -> bool:
    return (
        mx <= CLEARANCE + tol
        or mx >= dims.dx - CLEARANCE - tol
        or my <= CLEARANCE + tol
        or my >= dims.dy - CLEARANCE - tol
        or mz >= dims.dz - tol
        or mz <= tol
    )


def find_interior_vertical_edges(shape, dims: StockDims, tol: float = 0.35) -> List:
    """Vertical edges not on the stock outer boundary (inside pockets/slots)."""
    found: List = []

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
        if not _on_outer_shell(mx, my, mz, dims, tol) and mz > CLEARANCE + tol:
            found.append(edge)
        exp.Next()

    return found


def pick_interior_vertical_edges(
    shape,
    dims: StockDims,
    rng: random.Random,
    region: Tuple[float, float, float, float, float] | None = None,
) -> List:
    """Prefer edges inside a known pocket region; else scan the whole shape."""
    if region is not None:
        x0, y0, width, height, depth = region
        z_floor = dims.dz - depth
        edges = find_pocket_vertical_edges(shape, x0, y0, width, height, z_floor)
        if edges:
            rng.shuffle(edges)
            return edges[: min(4, len(edges))]

    edges = find_interior_vertical_edges(shape, dims)
    if not edges:
        return []
    rng.shuffle(edges)
    return edges[: min(4, len(edges))]


def pick_pocket_region_or_none(dims: StockDims, rng: random.Random):
    return pick_pocket_region(dims, rng)
