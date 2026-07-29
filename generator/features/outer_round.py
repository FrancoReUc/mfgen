from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..stock import StockDims
from ..turning_tools import make_outer_round_tool
from .base import MachiningFeature, register


@register
class OuterRound(MachiningFeature):
    name = "outer_round"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_outer_round_tool(dims, rng)
