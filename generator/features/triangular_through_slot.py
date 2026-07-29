"""Triangular through slot — V-groove open on top, through along Y."""

from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..slot_tools import make_triangular_through_slot_tool
from ..stock import StockDims
from ._through_groove import ThroughGrooveFeature
from .base import register


@register
class TriangularThroughSlot(ThroughGrooveFeature):
    name = "triangular_through_slot"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_triangular_through_slot_tool(dims, rng)
