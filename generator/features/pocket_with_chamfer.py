"""Composite: rectangular pocket + chamfer on bottom-floor edges.

The chamfer is applied to the canonical +Z pocket prism in :func:`make_tool`
(before placement) so floor edges are unambiguous. ``place_planned_tool`` then
maps the finished tool to any stock face.
"""

from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..labeled_shape import LabeledShape, cut
from ..pocket_chamfer_tools import make_canonical_pocket_with_chamfer_tool
from ..stock import StockDims
from .base import MachiningFeature, register


@register
class PocketWithChamfer(MachiningFeature):
    """Blind pocket with 45° chamfer on the four bottom-face perimeter edges."""

    name = "pocket_with_chamfer"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_canonical_pocket_with_chamfer_tool(dims, rng)

    def apply(
        self,
        labeled: LabeledShape,
        dims: StockDims,
        rng: random.Random,
        group_index: int,
    ) -> LabeledShape:
        from ..build_context import get_build_context
        from ..placement import place_on_stock_uv, place_planned_tool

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
                    opening_face="+Z",
                    operation="cut",
                    face=spec.face,
                    spin=spec.spin,
                    u=spec.u,
                    v=spec.v,
                )
            else:
                tool = place_on_stock_uv(
                    tool, dims, "+Z", 0.5, 0.5, opening_face="+Z"
                )

        group_id = f"{self.name}_{group_index}"
        return cut(labeled, tool, ("pocket_with_chamfer", group_id))
