"""Chamfer exterior box corners with full-height wedge cuts."""

from __future__ import annotations

import random

from ..chamfer_tools import make_corner_chamfer_wedge, pick_chamfer_corners
from ..labeled_shape import LabeledShape, cut
from .. import scaling as sc
from ..stock import StockDims
from .base import MachiningFeature, register


@register
class Chamfer(MachiningFeature):
    name = "chamfer"
    operation = "cut"
    uses_face_placement = False

    def make_tool(self, dims: StockDims, rng: random.Random):
        raise NotImplementedError("Chamfer uses apply() directly, not a cut tool")

    def apply(
        self,
        labeled: LabeledShape,
        dims: StockDims,
        rng: random.Random,
        group_index: int,
    ) -> LabeledShape:
        if dims.shape != "box":
            raise ValueError("chamfer requires box stock")

        corners = pick_chamfer_corners(dims, rng)
        max_size = min(
            sc.max_chamfer(dims),
            sc.clearance(dims) - 0.15,
            min(dims.dx, dims.dy) * 0.35,
        )
        if max_size < sc.min_chamfer(dims):
            raise ValueError("Stock too small for chamfer")

        size = rng.uniform(sc.min_chamfer(dims), max_size)

        for sub_i, corner in enumerate(corners):
            gid = f"chamfer_{group_index + sub_i}"
            tool = make_corner_chamfer_wedge(corner, size, dims)
            labeled = cut(labeled, tool, ("chamfer", gid))

        self.instances_created = len(corners)
        return labeled
