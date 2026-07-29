from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..circular_tools import make_circular_through_slot_tool
from ..stock import StockDims
from ._fixed_canonical import FixedCanonicalCutFeature
from .base import register


@register
class CircularThroughSlot(FixedCanonicalCutFeature):
    name = "circular_through_slot"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_circular_through_slot_tool(dims, rng)
