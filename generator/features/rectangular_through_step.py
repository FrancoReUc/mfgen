from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..step_tools import make_rectangular_through_step_tool
from ..stock import StockDims
from ._fixed_canonical import FixedCanonicalCutFeature
from .base import register


@register
class RectangularThroughStep(FixedCanonicalCutFeature):
    name = "rectangular_through_step"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_rectangular_through_step_tool(dims, rng)
