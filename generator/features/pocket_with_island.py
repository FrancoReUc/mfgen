"""Rectangular pocket with one island on the floor.

Islands may be cylinders, boxes, regular polygons, stars, or organic blobs.
All island faces share label ``island``; pocket walls/floor stay
``pocket_with_island``.  Distinct from standalone ``boss`` on the stock top.

The base pocket is a planner-driven +Z feature: the upfront placement planner
measures its real footprint and reserves it, so it can never intersect another
feature. The island is added on the *placed* pocket floor afterwards.

See ``make_island_showcase.py`` for a single part with every island variant.
"""

from __future__ import annotations

import random

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCC.Core.gp import gp_Pnt
from OCC.Core.TopoDS import TopoDS_Shape

from ..island_tools import (
    CLEARANCE,
    MIN_SIZE,
    TOP_MARGIN,
    make_island_tool_oriented,
    plan_islands,
)
from ..labeled_shape import LabeledShape, cut, fuse
from ..stock import StockDims
from .base import MachiningFeature, register


@register
class PocketWithIsland(MachiningFeature):
    name = "pocket_with_island"
    operation = "cut"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        """Canonical base pocket box, centered on +Z (reproducible from rng)."""
        max_w = dims.dx - 2 * CLEARANCE
        max_l = dims.dy - 2 * CLEARANCE
        max_depth = dims.dz - CLEARANCE
        if min(max_w, max_l, max_depth) < MIN_SIZE * 2:
            raise ValueError("Stock too small for pocket_with_island")

        width = rng.uniform(MIN_SIZE * 2, max_w * 0.55)
        length = rng.uniform(MIN_SIZE * 2, max_l * 0.55)
        depth = rng.uniform(MIN_SIZE, max_depth * 0.65)

        cx = dims.dx / 2.0
        cy = dims.dy / 2.0
        z0 = dims.dz - depth
        return BRepPrimAPI_MakeBox(
            gp_Pnt(cx - width / 2.0, cy - length / 2.0, z0),
            width,
            length,
            depth + TOP_MARGIN,
        ).Shape()

    def apply(
        self,
        labeled: LabeledShape,
        dims: StockDims,
        rng: random.Random,
        group_index: int,
    ) -> LabeledShape:
        from ..build_context import get_build_context
        from ..placement import place_on_stock_uv, place_planned_tool
        from ..shape_heal import shape_bbox

        ctx = get_build_context()
        if ctx is not None:
            ctx.begin_feature(self.name)
        spec = ctx.get_placement_spec(self.name) if ctx is not None else None

        tool_rng = rng
        if spec is not None and spec.tool_seed is not None:
            tool_rng = random.Random(spec.tool_seed)

        pocket_tool = self.make_tool(dims, tool_rng)
        if spec is not None and dims.shape == "box":
            pocket_tool = place_planned_tool(
                pocket_tool,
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
        elif dims.shape == "box":
            pocket_tool = place_on_stock_uv(
                pocket_tool, dims, "+Z", 0.5, 0.5, opening_face="+Z"
            )

        group_id = f"{self.name}_{group_index}"
        island_label = ("island", group_id)
        labeled = cut(labeled, pocket_tool, ("pocket_with_island", group_id))

        bbox = shape_bbox(pocket_tool)
        mouth = spec.face if spec is not None else "+Z"
        from ..placement import pocket_frame_from_placed_bbox

        frame = pocket_frame_from_placed_bbox(bbox, mouth)
        for kind, u, v, footprint in plan_islands(
            tool_rng, frame.u0, frame.v0, frame.span_u, frame.span_v
        ):
            island_tool = make_island_tool_oriented(
                kind,
                u,
                v,
                frame.floor_x,
                frame.floor_y,
                frame.floor_z,
                footprint,
                frame.depth,
                frame.extrude_face,
                tool_rng,
            )
            labeled = fuse(labeled, island_tool, island_label)

        return labeled
