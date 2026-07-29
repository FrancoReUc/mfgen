from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..slot_tools import make_rectangular_through_slot_tool
from ..stock import StockDims
from ._through_groove import ThroughGrooveFeature
from .base import register


@register
class RectangularThroughSlot(ThroughGrooveFeature):
    name = "rectangular_through_slot"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_rectangular_through_slot_tool(dims, rng)
