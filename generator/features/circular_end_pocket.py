from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..circular_tools import make_circular_end_pocket_tool
from ..stock import StockDims
from .base import MachiningFeature, register


@register
class CircularEndPocket(MachiningFeature):
    name = "circular_end_pocket"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_circular_end_pocket_tool(dims, rng)
