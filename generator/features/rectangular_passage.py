"""Rectangular through passage — a box-shaped tunnel that pierces the stock.

Canonical tool: cross-section in XZ, extruded along +Y with full through-span.
:meth:`MachiningFeature.apply` places it on a random stock face (one of six).
"""

from __future__ import annotations

import random

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCC.Core.gp import gp_Pnt
from OCC.Core.TopoDS import TopoDS_Shape

from .passage_base import YThroughPassageFeature
from .. import scaling as sc
from ..build_context import pick_canonical_xz_center
from ..standards import pick_rect_width
from ..stock import StockDims
from .base import register


@register
class RectangularPassage(YThroughPassageFeature):
    name = "rectangular_passage"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        from ..build_context import get_build_context

        cl = sc.clearance(dims)
        em = sc.end_margin(dims)
        mn = sc.min_width(dims)
        ctx = get_build_context()

        if ctx is not None and ctx.sampled is not None and ctx.sampled.width is not None:
            s = ctx.sampled
            width = s.width
            height = s.height or s.width
            cx = ctx.planned_cx if ctx.planned_cx is not None else dims.dx / 2
            cz = ctx.planned_cz if ctx.planned_cz is not None else dims.dz / 2
        else:
            cap = sc.max_passage_extent(dims)
            max_w = min(dims.dx - 2 * cl, cap)
            max_h = min(dims.dz - 2 * cl, cap)
            if max_w < mn or max_h < mn:
                raise ValueError("Stock too small for rectangular_passage")
            width = pick_rect_width(rng, mn, max_w, dims.dim_mode)
            height = pick_rect_width(rng, mn, max_h, dims.dim_mode)
            cx, cz = pick_canonical_xz_center(dims, rng, width, height)

        x0 = cx - width / 2.0
        z0 = cz - height / 2.0

        return BRepPrimAPI_MakeBox(
            gp_Pnt(x0, -em, z0),
            width,
            sc.through_span(dims),
            height,
        ).Shape()
