from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..protrusion_tools import make_boss_tool
from ..stock import StockDims
from .base import MachiningFeature, register


@register
class Boss(MachiningFeature):
    name = "boss"
    operation = "fuse"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_boss_tool(dims, rng)
