"""Shared base for rectangular blind slots (+Z top + +Y end open)."""

from __future__ import annotations

import random

from ..labeled_shape import LabeledShape, cut
from ..stock import StockDims
from .base import MachiningFeature


class RectangularBlindSlotFeature(MachiningFeature):
    """Open-top slot with +Y breakout — not a closed pocket."""

    operation = "cut"
    canonical_opening_face = "+Z"
    uses_face_placement = False

    def apply(
        self,
        labeled: LabeledShape,
        dims: StockDims,
        rng: random.Random,
        group_index: int,
    ) -> LabeledShape:
        from ..build_context import get_build_context
        from ..placement import place_rectangular_blind_slot

        ctx = get_build_context()
        if ctx is not None:
            ctx.begin_feature(self.name)
        spec = ctx.get_placement_spec(self.name) if ctx is not None else None

        tool_rng = rng
        if spec is not None and spec.tool_seed is not None:
            tool_rng = random.Random(spec.tool_seed)
        tool = self.make_tool(dims, tool_rng)

        if dims.shape == "box":
            end = spec.end_face if spec is not None else "+Y"
            mouth = spec.face if spec is not None else "+Z"
            tool = place_rectangular_blind_slot(
                tool,
                dims,
                planned_cx=spec.canonical_cx if spec is not None else None,
                mouth_face=mouth,
                end_face=end,
            )

        group_id = f"{self.name}_{group_index}"
        return cut(labeled, tool, (self.name, group_id))
