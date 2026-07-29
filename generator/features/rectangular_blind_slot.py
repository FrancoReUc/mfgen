"""Rectangular blind slot — open-top groove, mouth on +Y or +X, closed back inside."""

from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..slot_tools import make_rectangular_blind_slot_tool
from ..stock import StockDims
from ._rectangular_blind_slot import RectangularBlindSlotFeature
from .base import register


@register
class RectangularBlindSlot(RectangularBlindSlotFeature):
    name = "rectangular_blind_slot"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_rectangular_blind_slot_tool(dims, rng)
