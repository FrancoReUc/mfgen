from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..hole_tools import make_slanted_through_hole_tool
from ..stock import StockDims
from .base import MachiningFeature, register


@register
class SlantedThroughHole(MachiningFeature):
    name = "slanted_through_hole"
    operation = "cut"
    uses_face_placement = False

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_slanted_through_hole_tool(dims, rng)
