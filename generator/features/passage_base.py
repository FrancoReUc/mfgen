"""Shared base for polygon through-passages (profile ⊥ tunnel, extrusion // tunnel)."""

from __future__ import annotations

import random

from ..labeled_shape import LabeledShape, cut
from ..stock import StockDims
from .base import MachiningFeature


class YThroughPassageFeature(MachiningFeature):
    """Passage mouth on a stock face; tunnel pierces along that face normal."""

    canonical_opening_face = "+Y"
    uses_face_placement = False

    def apply(
        self,
        labeled: LabeledShape,
        dims: StockDims,
        rng: random.Random,
        group_index: int,
    ) -> LabeledShape:
        from ..build_context import get_build_context
        from ..placement import place_passage

        ctx = get_build_context()
        if ctx is not None:
            ctx.begin_feature(self.name)
        spec = ctx.get_placement_spec(self.name) if ctx is not None else None

        tool_rng = rng
        if spec is not None and spec.tool_seed is not None:
            tool_rng = random.Random(spec.tool_seed)
        tool = self.make_tool(dims, tool_rng)

        if dims.shape == "box" and spec is not None:
            tool = place_passage(tool, dims, mouth_face=spec.face)

        group_id = f"{self.name}_{group_index}"
        return cut(labeled, tool, (self.name, group_id))
