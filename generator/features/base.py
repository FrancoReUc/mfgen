"""Base class + registry for machining features."""

from __future__ import annotations

import random
from typing import Dict, Type

from OCC.Core.TopoDS import TopoDS_Shape

from ..labeled_shape import LabeledShape, cut, fuse
from ..stock import StockDims

FEATURE_REGISTRY: Dict[str, Type["MachiningFeature"]] = {}


def register(cls: Type["MachiningFeature"]) -> Type["MachiningFeature"]:
    FEATURE_REGISTRY[cls.name] = cls
    return cls


class MachiningFeature:
    """A subtractive (or additive) machining feature.

    Subclasses implement :meth:`make_tool` and set :attr:`name`. The base class
    handles applying the boolean op and assigning the ground-truth label to the
    faces the operation creates.
    """

    name: str = "feature"
    operation: str = "cut"  # "cut" or "fuse"
    uses_face_placement: bool = True
    canonical_opening_face: str = "+Z"  # outward normal of mouth in make_tool frame
    # Composites whose helpers assume a +Z top floor; planner only tries +Z.
    planner_top_face_only: bool = False
    # +Z-mouth grooves (through slots); planner only tries +Z/−Z.
    planner_z_mouth_only: bool = False
    # +Y-mouth blind slots (Passfedernut family); planner only tries +Y/−Y.
    planner_y_mouth_only: bool = False
    # Uses :func:`place_top_open_cut` (±Z mouth, planned cx/cy, spin=0).
    uses_top_open_placement: bool = False

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        raise NotImplementedError

    def apply(
        self,
        labeled: LabeledShape,
        dims: StockDims,
        rng: random.Random,
        group_index: int,
    ) -> LabeledShape:
        from ..build_context import get_build_context
        from ..placement import place_on_stock, place_planned_tool

        ctx = get_build_context()
        if ctx is not None:
            ctx.begin_feature(self.name)
        spec = ctx.get_placement_spec(self.name) if ctx is not None else None

        # Reproduce the EXACT tool the planner measured: same seed -> same solid.
        tool_rng = rng
        if spec is not None and spec.tool_seed is not None:
            tool_rng = random.Random(spec.tool_seed)
        tool = self.make_tool(dims, tool_rng)

        if self.uses_face_placement and dims.shape == "box":
            opening: str = self.canonical_opening_face  # type: ignore[assignment]
            is_y_through = ctx is not None and ctx.is_y_through(self.name)

            if spec is not None:
                tool = place_planned_tool(
                    tool,
                    dims,
                    uses_face_placement=True,
                    is_y_through=is_y_through,
                    opening_face=opening,  # type: ignore[arg-type]
                    operation=self.operation,  # type: ignore[arg-type]
                    face=spec.face,
                    spin=spec.spin,
                    u=spec.u,
                    v=spec.v,
                )
            else:
                # No plan (e.g. cylinder stock): fall back to a random pose.
                tool = place_on_stock(
                    tool, dims, rng,
                    opening_face=opening,  # type: ignore[arg-type]
                )

        group_id = f"{self.name}_{group_index}"
        new_label = (self.name, group_id)
        if self.operation == "cut":
            return cut(labeled, tool, new_label)
        if self.operation == "fuse":
            return fuse(labeled, tool, new_label)
        raise ValueError(f"Unknown operation: {self.operation}")
