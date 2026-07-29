"""Rectangular blind pocket cut into the top (+Z) face of the stock.

The pocket is kept strictly inside the top face (with clearance from every
side wall) so it stays a genuine pocket and does not degenerate into a slot or
step. The cut creates exactly four wall faces + one bottom face, all of which
are labelled ``rectangular_pocket`` by construction.
"""

from __future__ import annotations

import random

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCC.Core.gp import gp_Pnt
from OCC.Core.TopoDS import TopoDS_Shape

from ..standards import pick_r10, pick_rect_width
from ..stock import StockDims
from .base import MachiningFeature, register

CLEARANCE = 1.5     # min distance from pocket to each side wall
MIN_SIZE = 2.0      # min pocket footprint side
TOP_MARGIN = 1.0    # how far the tool pokes above the top face


@register
class RectangularPocket(MachiningFeature):
    name = "rectangular_pocket"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        from ..build_context import get_build_context

        max_w = dims.dx - 2 * CLEARANCE
        max_l = dims.dy - 2 * CLEARANCE
        if max_w < MIN_SIZE or max_l < MIN_SIZE:
            raise ValueError("Stock too small for a rectangular_pocket")

        ctx = get_build_context()
        if ctx is not None and ctx.sampled is not None and ctx.sampled.width is not None:
            width = ctx.sampled.width
            length = ctx.sampled.height or ctx.sampled.footprint_v
            depth = ctx.sampled.depth or ctx.sampled.footprint_v
        else:
            width = pick_rect_width(rng, MIN_SIZE, max_w, dims.dim_mode)
            length = pick_rect_width(rng, MIN_SIZE, max_l, dims.dim_mode)
            max_depth = dims.dz - CLEARANCE
            depth = pick_r10(rng, MIN_SIZE, max(MIN_SIZE + 0.1, max_depth), dims.dim_mode)

        cx = dims.dx / 2.0
        cy = dims.dy / 2.0
        x0 = cx - width / 2.0
        y0 = cy - length / 2.0
        z0 = dims.dz - depth
        return BRepPrimAPI_MakeBox(
            gp_Pnt(x0, y0, z0),
            width,
            length,
            depth + TOP_MARGIN,
        ).Shape()
