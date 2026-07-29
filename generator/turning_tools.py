"""Turning feature tool solids (cylindrical stock, axis +Z)."""

from __future__ import annotations

import random

from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCC.Core.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCC.Core.TopoDS import TopoDS_Shape

from .standards import pick_metric_thread, pick_od_groove, pick_r10, pick_turning_od_radius
from .stock import StockDims

CLEARANCE = 0.05
TOP_MARGIN = 0.05
MIN_TURN_LENGTH = 1.5


def _annulus_tool(
    cx: float,
    cy: float,
    z0: float,
    height: float,
    r_outer: float,
    r_inner: float,
) -> TopoDS_Shape:
    """Annular solid (material to remove between two radii)."""
    ax_out = gp_Ax2(gp_Pnt(cx, cy, z0), gp_Dir(0, 0, 1))
    outer = BRepPrimAPI_MakeCylinder(ax_out, r_outer, height).Shape()
    ax_in = gp_Ax2(gp_Pnt(cx, cy, z0 - CLEARANCE), gp_Dir(0, 0, 1))
    inner = BRepPrimAPI_MakeCylinder(ax_in, r_inner, height + 2 * CLEARANCE).Shape()
    op = BRepAlgoAPI_Cut(outer, inner)
    op.Build()
    if not op.IsDone():
        raise RuntimeError("Annulus tool build failed")
    return op.Shape()


def _fuse_tools(parts: list[TopoDS_Shape]) -> TopoDS_Shape:
    result = parts[0]
    for part in parts[1:]:
        op = BRepAlgoAPI_Fuse(result, part)
        op.Build()
        if not op.IsDone():
            raise RuntimeError("Turning tool fuse failed")
        result = op.Shape()
    return result


def make_outer_round_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """OD turning: reduce diameter on a Z segment (ISO R20 / DIN turning)."""
    dims.require_cylinder("outer_round")
    r_stock = dims.radius
    r_new = pick_turning_od_radius(
        rng, r_stock * 0.55, r_stock * 0.82, dims.dim_mode
    )
    z0 = rng.uniform(dims.dz * 0.28, dims.dz * 0.42)
    z_hi = min(dims.dz * 0.72, z0 + dims.dz * 0.38)
    z1 = z0 + pick_r10(rng, MIN_TURN_LENGTH, z_hi - z0, dims.dim_mode)
    cx, cy = dims.center_xy
    return _annulus_tool(cx, cy, z0, z1 - z0 + TOP_MARGIN, r_stock + TOP_MARGIN, r_new)


def make_groove_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Narrow OD groove (axial notch on the cylinder, DIN 509)."""
    dims.require_cylinder("groove")
    r_stock = dims.radius
    row = pick_od_groove(
        rng,
        min(1.8, r_stock * 0.38),
        min(2.0, dims.dz * 0.14),
        dims.dim_mode,
    )
    depth = row.depth
    width = row.width
    # Prefer end regions so grooves survive after mid-body outer_round cuts.
    if rng.random() < 0.5:
        z0 = rng.uniform(CLEARANCE, dims.dz * 0.16)
    else:
        z0 = rng.uniform(dims.dz * 0.78, dims.dz * 0.92 - width)
    cx, cy = dims.center_xy
    return _annulus_tool(
        cx, cy, z0, width + TOP_MARGIN, r_stock + TOP_MARGIN, r_stock - depth
    )


def make_face_turn_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Face the +Z end: remove an end cap (facing operation)."""
    dims.require_cylinder("face_turn")
    depth = pick_r10(rng, 0.4, min(2.5, dims.dz * 0.22), dims.dim_mode)
    cx, cy = dims.center_xy
    ax = gp_Ax2(gp_Pnt(cx, cy, dims.dz - depth), gp_Dir(0, 0, 1))
    return BRepPrimAPI_MakeCylinder(ax, dims.radius + TOP_MARGIN, depth + TOP_MARGIN).Shape()


def make_thread_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """External thread approximated as pitched narrow OD grooves (ISO 261)."""
    dims.require_cylinder("thread")
    r_stock = dims.radius
    max_len = dims.dz * 0.75
    row = pick_metric_thread(rng, r_stock, max_len, dims.dim_mode)
    pitch = row.pitch
    depth = min(row.groove_depth, r_stock * 0.18)
    n_grooves = max(4, min(9, int(max_len / pitch) - 1))
    z_start = rng.uniform(dims.dz * 0.15, dims.dz * 0.45)
    groove_w = pitch * 0.42
    cx, cy = dims.center_xy
    parts = [
        _annulus_tool(
            cx,
            cy,
            z_start + i * pitch,
            groove_w,
            r_stock + TOP_MARGIN,
            r_stock - depth,
        )
        for i in range(n_grooves)
        if z_start + (i + 1) * pitch < dims.dz * 0.92
    ]
    if not parts:
        raise ValueError("Stock too small for thread")
    return _fuse_tools(parts)
