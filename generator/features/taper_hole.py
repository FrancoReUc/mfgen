from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..hole_tools import make_taper_hole_tool
from ..stock import StockDims
from ._top_open_cut import TopOpenCutFeature
from .base import register


@register
class TaperHole(TopOpenCutFeature):
    name = "taper_hole"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_taper_hole_tool(dims, rng)
