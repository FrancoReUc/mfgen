from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from .passage_base import YThroughPassageFeature
from ..freeform_tools import make_pentagonal_passage_tool
from ..stock import StockDims
from .base import register


@register
class PentagonalPassage(YThroughPassageFeature):
    name = "pentagonal_passage"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_pentagonal_passage_tool(dims, rng)
