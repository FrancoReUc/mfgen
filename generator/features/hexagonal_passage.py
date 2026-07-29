"""Hexagonal through passage — extruded regular hexagon piercing the stock.

Six inner wall faces receive ``hexagonal_passage``. Uses a regular 6-gon wire
(MFGEN naming) rather than MFCAD++ ``6sides_passage`` implementation.
"""

from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from .passage_base import YThroughPassageFeature
from ..prism_tools import make_regular_polygon_through_tool
from ..stock import StockDims
from .base import register


@register
class HexagonalPassage(YThroughPassageFeature):
    name = "hexagonal_passage"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_regular_polygon_through_tool(dims, rng, n_sides=6, min_radius=1.0)
