"""Round (fillet) on top horizontal edges using BRepFilletAPI_MakeFillet."""

from __future__ import annotations

import random

from OCC.Core.BRepFilletAPI import BRepFilletAPI_MakeFillet

from ..fillet_tools import pick_fillet_edges
from ..labeled_shape import LabeledShape, relabel_after_builder
from .. import scaling as sc
from ..stock import StockDims
from .base import MachiningFeature, register


@register
class Round(MachiningFeature):
    name = "round"
    operation = "cut"
    uses_face_placement = False

    def make_tool(self, dims: StockDims, rng: random.Random):
        raise NotImplementedError("round uses apply() directly")

    def apply(
        self,
        labeled: LabeledShape,
        dims: StockDims,
        rng: random.Random,
        group_index: int,
    ) -> LabeledShape:
        edges = pick_fillet_edges(labeled.shape, dims, rng)
        if not edges:
            raise ValueError("No suitable edges found for round")

        max_r = min(sc.max_fillet(dims), dims.dz * 0.15)
        if max_r < sc.min_fillet(dims):
            raise ValueError("Stock too small for round")

        radius = rng.uniform(sc.min_fillet(dims), max_r)
        fillet = BRepFilletAPI_MakeFillet(labeled.shape)
        added = 0
        for edge in edges:
            try:
                fillet.Add(radius, edge)
                added += 1
            except Exception:  # noqa: BLE001
                continue

        if added == 0:
            raise RuntimeError("BRepFilletAPI_MakeFillet: no edges accepted")

        fillet.Build()
        if not fillet.IsDone():
            raise RuntimeError("BRepFilletAPI_MakeFillet failed")

        result = fillet.Shape()
        group_id = f"round_{group_index}"
        return relabel_after_builder(fillet, labeled, result, ("round", group_id))
