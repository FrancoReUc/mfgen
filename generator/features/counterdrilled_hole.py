from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..hole_tools import make_counterdrilled_hole_tool
from ..stock import StockDims
from ._top_open_cut import TopOpenCutFeature
from .base import register


@register
class CounterdrilledHole(TopOpenCutFeature):
    name = "counterdrilled_hole"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_counterdrilled_hole_tool(dims, rng)
