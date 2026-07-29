"""Slanted through step — horizontal tread + slanted vertical wall in plan (XY).

Unlike ``rectangular_through_step`` (horizontal shelf + vertical wall // YZ),
the riser is inclined in the XY plane; the tread stays horizontal.
"""

from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..step_tools import make_slanted_through_step_tool
from ..stock import StockDims
from ._fixed_canonical import FixedCanonicalCutFeature
from .base import register


@register
class SlantedThroughStep(FixedCanonicalCutFeature):
    name = "slanted_through_step"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_slanted_through_step_tool(dims, rng)
