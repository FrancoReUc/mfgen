from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..pocket_tools import make_triangular_pocket_tool
from ..stock import StockDims
from .base import MachiningFeature, register


@register
class TriangularPocket(MachiningFeature):
    name = "triangular_pocket"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_triangular_pocket_tool(dims, rng)
