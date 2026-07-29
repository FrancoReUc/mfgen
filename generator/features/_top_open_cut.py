"""Shared base for +Z-mouth cuts placed on any stock face (no in-plane spin)."""

from __future__ import annotations

import random

from ..labeled_shape import LabeledShape, cut
from ..stock import StockDims
from .base import MachiningFeature


class TopOpenCutFeature(MachiningFeature):
    """Hole, pocket, or passfeder that opens on a planned stock face at (u, v)."""

    operation = "cut"
    canonical_opening_face = "+Z"
    uses_top_open_placement = True

    def apply(
        self,
        labeled: LabeledShape,
        dims: StockDims,
        rng: random.Random,
        group_index: int,
    ) -> LabeledShape:
        from ..build_context import get_build_context
        from ..hole_tools import COAXIAL_Z_HOLE_FEATURES
        from ..placement import place_on_stock, place_planned_tool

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
                tool = place_planned_tool(
                    tool,
                    dims,
                    uses_face_placement=True,
                    is_y_through=False,
                    opening_face=self.canonical_opening_face,
                    operation=self.operation,
                    face=spec.face,
                    spin=spec.spin,
                    u=spec.u,
                    v=spec.v,
                    coaxial_hole=self.name in COAXIAL_Z_HOLE_FEATURES,
                )
            else:
                tool = place_on_stock(
                    tool, dims, rng, opening_face=self.canonical_opening_face
                )

        group_id = f"{self.name}_{group_index}"
        return cut(labeled, tool, (self.name, group_id))
