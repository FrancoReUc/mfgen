from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..circular_tools import make_v_circular_end_blind_slot_tool
from ..stock import StockDims
from ._end_blind_slot import EndBlindSlotFeature
from .base import register


@register
class VCircularEndBlindSlot(EndBlindSlotFeature):
    name = "v_circular_end_blind_slot"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_v_circular_end_blind_slot_tool(dims, rng)
