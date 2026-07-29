from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..circular_tools import make_circular_blind_step_tool
from ..stock import StockDims
from ._fixed_canonical import FixedCanonicalCutFeature
from .base import register


@register
class CircularBlindStep(FixedCanonicalCutFeature):
    name = "circular_blind_step"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_circular_blind_step_tool(dims, rng)
