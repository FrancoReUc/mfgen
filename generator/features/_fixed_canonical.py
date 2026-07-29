"""Shared base for steps / circular slots built in +Z canonical frame."""

from __future__ import annotations

import random

from ..labeled_shape import LabeledShape, cut
from ..stock import StockDims
from .base import MachiningFeature


class FixedCanonicalCutFeature(MachiningFeature):
    """Tool authored on +Z; placement maps it to any stock face/orientation."""

    operation = "cut"
    uses_face_placement = False

    def apply(
        self,
        labeled: LabeledShape,
        dims: StockDims,
        rng: random.Random,
        group_index: int,
    ) -> LabeledShape:
        from ..build_context import get_build_context
        from ..placement import (
            CORNER_BLIND_STEP_FEATURES,
            OPEN_THROUGH_STEP_FEATURES,
            feature_through_axis,
            pick_step_breakout_face,
            place_corner_blind_step,
            place_fixed_canonical_cut,
            place_open_through_step,
            place_through_groove,
        )

        ctx = get_build_context()
        if ctx is not None:
            ctx.begin_feature(self.name)
        spec = ctx.get_placement_spec(self.name) if ctx is not None else None

        tool_rng = rng
        if spec is not None and spec.tool_seed is not None:
            tool_rng = random.Random(spec.tool_seed)
        tool = self.make_tool(dims, tool_rng)

        if dims.shape == "box" and spec is not None:
            if self.name in CORNER_BLIND_STEP_FEATURES:
                edge_a = spec.end_face or "+X"
                edge_b = spec.edge_face_b or "+Y"
                tool = place_corner_blind_step(
                    tool,
                    dims,
                    mouth_face=spec.face,
                    edge_a=edge_a,
                    edge_b=edge_b,
                )
            elif self.name in OPEN_THROUGH_STEP_FEATURES:
                through = feature_through_axis(self.name, spec.face)
                breakout = spec.end_face or pick_step_breakout_face(
                    spec.face, through, rng
                )
                tool = place_open_through_step(
                    tool,
                    dims,
                    mouth_face=spec.face,
                    through_axis=through,
                    breakout_face=breakout,
                )
            elif self.name == "circular_through_slot":
                tool = place_through_groove(
                    tool,
                    dims,
                    mouth_face=spec.face,
                    planned_cx=spec.canonical_cx,
                    planned_cy=spec.canonical_cy,
                    planned_cz=spec.canonical_cz,
                    feature_name=self.name,
                )
            else:
                tool = place_fixed_canonical_cut(
                    tool, dims, mouth_face=spec.face, feature_name=self.name
                )

        group_id = f"{self.name}_{group_index}"
        return cut(labeled, tool, (self.name, group_id))
