"""Shared base for circular-end blind slots (two-face-open corner grooves)."""

from __future__ import annotations

import random

from ..labeled_shape import LabeledShape, cut
from ..stock import StockDims
from .base import MachiningFeature


class EndBlindSlotFeature(MachiningFeature):
    """Open on two perpendicular stock faces (mouth + end breakout)."""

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
        from ..placement import place_end_blind_slot, place_on_stock

        ctx = get_build_context()
        if ctx is not None:
            ctx.begin_feature(self.name)
        spec = ctx.get_placement_spec(self.name) if ctx is not None else None

        tool_rng = rng
        if spec is not None and spec.tool_seed is not None:
            tool_rng = random.Random(spec.tool_seed)
        tool = self.make_tool(dims, tool_rng)

        if dims.shape == "box":
            if spec is not None:
                tool = place_end_blind_slot(
                    tool,
                    dims,
                    planned_cx=spec.canonical_cx,
                    mouth_face=spec.face,
                    end_face=spec.end_face or "+Y",
                )
            else:
                tool = place_on_stock(
                    tool, dims, rng, opening_face=self.canonical_opening_face
                )

        group_id = f"{self.name}_{group_index}"
        return cut(labeled, tool, (self.name, group_id))
