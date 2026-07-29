from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..circular_tools import make_oring_tool
from ..stock import StockDims
from .base import MachiningFeature, register


@register
class ORing(MachiningFeature):
    name = "Oring"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_oring_tool(dims, rng)
