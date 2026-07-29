"""Triangular through passage — extruded isosceles triangle piercing the stock.

Creates three inner wall faces labelled ``triangular_passage`` (ground truth).
Cross-section and drill axis are random; geometry uses MFGEN prism_tools,
not MFCAD++ sketch/bound logic.
"""

from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from .passage_base import YThroughPassageFeature
from ..prism_tools import make_triangular_through_tool
from ..stock import StockDims
from .base import register


@register
class TriangularPassage(YThroughPassageFeature):
    name = "triangular_passage"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_triangular_through_tool(dims, rng)
