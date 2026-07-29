"""Keyways and additive bosses (ISO 14649 pocket/boss family)."""

from __future__ import annotations

import random

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCC.Core.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCC.Core.TopoDS import TopoDS_Shape

from . import scaling as sc
from .stock import StockDims

CLEARANCE = 1.5
MIN_SIZE = 2.0


def make_boss_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Cylindrical boss fused onto +Z (ISO boss, additive feature)."""
    from .build_context import get_build_context

    cl = sc.clearance(dims)
    mn = sc.min_feature(dims)
    min_h = sc.min_boss_height(dims)

    max_r = min(dims.dx, dims.dy) / 2 - cl
    max_h = dims.dz * 0.35
    if max_r < mn or max_h < min_h:
        raise ValueError("Stock too small for boss")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.radius is not None:
        radius = ctx.sampled.radius
        height = ctx.sampled.depth or ctx.sampled.footprint_v
        cx = ctx.sampled.offset_x if ctx.sampled.offset_x is not None else dims.dx / 2
        cy = ctx.sampled.offset_y if ctx.sampled.offset_y is not None else dims.dy / 2
    else:
        radius = rng.uniform(mn * 0.5, max_r * 0.4)
        height = rng.uniform(min_h, max_h)
        cx = rng.uniform(cl + radius, dims.dx - cl - radius)
        cy = rng.uniform(cl + radius, dims.dy - cl - radius)

    ax = gp_Ax2(gp_Pnt(cx, cy, dims.dz), gp_Dir(0, 0, 1))
    return BRepPrimAPI_MakeCylinder(ax, radius, height).Shape()


def make_rib_tool(dims: StockDims, rng: random.Random) -> TopoDS_Shape:
    """Thin planar rib fused on +Z (ISO rib / wall boss)."""
    from .build_context import get_build_context

    cl = sc.clearance(dims)
    mn = sc.min_feature(dims)
    min_h = sc.min_boss_height(dims)
    t_min = sc.min_rib_thickness(dims)
    t_max = sc.max_rib_thickness(dims)

    max_len = dims.dx - 2 * cl
    max_w = dims.dy - 2 * cl
    max_h = dims.dz * 0.3
    if max_len < mn * 2 or max_w < t_min or max_h < min_h:
        raise ValueError("Stock too small for rib")

    ctx = get_build_context()
    if ctx is not None and ctx.sampled is not None and ctx.sampled.width is not None:
        length = ctx.sampled.width
        thickness = ctx.sampled.height or t_min
        height = ctx.sampled.depth or ctx.sampled.footprint_v
        x0 = ctx.sampled.offset_x if ctx.sampled.offset_x is not None else cl
        y0 = ctx.sampled.offset_y if ctx.sampled.offset_y is not None else cl
    else:
        length = rng.uniform(mn * 2, max_len * 0.55)
        thickness = rng.uniform(t_min, min(t_max, max_w * 0.18))
        height = rng.uniform(min_h, max_h)
        x0 = rng.uniform(cl, dims.dx - cl - length)
        y0 = rng.uniform(cl, dims.dy - cl - thickness)

    return BRepPrimAPI_MakeBox(
        gp_Pnt(x0, y0, dims.dz),
        length,
        thickness,
        height,
    ).Shape()
