from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..stock import StockDims
from ..turning_tools import make_face_turn_tool
from .base import MachiningFeature, register


@register
class FaceTurn(MachiningFeature):
    name = "face_turn"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_face_turn_tool(dims, rng)
