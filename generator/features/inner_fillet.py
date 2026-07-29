"""Fillet on interior vertical edges (pocket walls)."""

from __future__ import annotations

import random

from OCC.Core.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCC.Core.gp import gp_Pnt

from ..labeled_shape import LabeledShape, cut, relabel_after_builder
from ..stock import StockDims
from ..transition_tools import pick_interior_vertical_edges, pick_pocket_region_or_none
from .base import MachiningFeature, register

TOP_MARGIN = 1.0
MIN_RADIUS = 0.35
MAX_RADIUS = 1.2


@register
class InnerFillet(MachiningFeature):
    name = "inner_fillet"
    operation = "cut"
    uses_face_placement = False

    def make_tool(self, dims: StockDims, rng: random.Random):
        raise NotImplementedError("inner_fillet uses apply()")

    def apply(
        self,
        labeled: LabeledShape,
        dims: StockDims,
        rng: random.Random,
        group_index: int,
    ) -> LabeledShape:
        group_id = f"{self.name}_{group_index}"
        region = None
        edges = pick_interior_vertical_edges(labeled.shape, dims, rng, region)

        if not edges:
            x0, y0, width, height, depth = pick_pocket_region_or_none(dims, rng)
            z0 = dims.dz - depth
            region = (x0, y0, width, height, depth)
            tool = BRepPrimAPI_MakeBox(
                gp_Pnt(x0, y0, z0),
                width,
                height,
                depth + TOP_MARGIN,
            ).Shape()
            labeled = cut(labeled, tool, ("inner_fillet", group_id))
            edges = pick_interior_vertical_edges(labeled.shape, dims, rng, region)

        if not edges:
            return labeled

        radius = rng.uniform(MIN_RADIUS, min(MAX_RADIUS, dims.dz * 0.1))
        for edge in edges[:4]:
            fillet = BRepFilletAPI_MakeFillet(labeled.shape)
            try:
                fillet.Add(radius, edge)
            except Exception:  # noqa: BLE001
                continue
            fillet.Build()
            if fillet.IsDone():
                labeled = relabel_after_builder(
                    fillet, labeled, fillet.Shape(), ("inner_fillet", group_id)
                )
                break
        return labeled
