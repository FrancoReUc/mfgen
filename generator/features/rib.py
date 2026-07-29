from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..protrusion_tools import make_rib_tool
from ..stock import StockDims
from .base import MachiningFeature, register


@register
class Rib(MachiningFeature):
    name = "rib"
    operation = "fuse"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_rib_tool(dims, rng)
