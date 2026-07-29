from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..freeform_tools import make_freeform_pocket_tool
from ..stock import StockDims
from ._top_open_cut import TopOpenCutFeature
from .base import register


@register
class FreeformPocket(TopOpenCutFeature):
    name = "freeform_pocket"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_freeform_pocket_tool(dims, rng)
