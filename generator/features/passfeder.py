"""DIN 6885 Passfedernut — hub keyway forms A, B, C."""

from __future__ import annotations

import random

from OCC.Core.TopoDS import TopoDS_Shape

from ..labeled_shape import LabeledShape, cut
from ..passfeder_tools import (
    make_passfeder_form_a_tool,
    make_passfeder_form_b_tool,
    make_passfeder_form_c_tool,
    make_passfeder_tool,
    passfeder_form_label,
    pick_passfeder_form,
)
from ..stock import StockDims
from ._top_open_cut import TopOpenCutFeature
from .base import register


class _PassfederBase(TopOpenCutFeature):
    pass


@register
class PassfederFormB(_PassfederBase):
    """Form B — closed rectangular keyseat (DIN square ends), long // X."""

    name = "passfeder_form_b"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_passfeder_form_b_tool(dims, rng)


@register
class PassfederFormA(_PassfederBase):
    """Form A — stadium profile: both ends are semicircles (r=b/2), not edge fillets."""

    name = "passfeder_form_a"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_passfeder_form_a_tool(dims, rng)


@register
class PassfederFormC(_PassfederBase):
    """Form A/B — one semicircular end (r=b/2) + one square end."""

    name = "passfeder_form_c"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_passfeder_form_c_tool(dims, rng)


@register
class Passfeder(_PassfederBase):
    """Random DIN 6885 keyseat form (A, B, or C).

    Faces are labelled ``passfeder_form_a`` / ``_b`` / ``_c`` — never the
    generic name — so GNN classes match the actual end geometry.
    """

    name = "passfeder"

    def make_tool(self, dims: StockDims, rng: random.Random) -> TopoDS_Shape:
        return make_passfeder_tool(dims, rng)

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

        tool_rng = rng
        if spec is not None and spec.tool_seed is not None:
            tool_rng = random.Random(spec.tool_seed)

        probe = random.Random()
        probe.setstate(tool_rng.getstate())
        form = pick_passfeder_form(probe)
        label_name = passfeder_form_label(form)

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
                )
            else:
                tool = place_on_stock(
                    tool, dims, rng, opening_face=self.canonical_opening_face
                )

        group_id = f"{label_name}_{group_index}"
        return cut(labeled, tool, (label_name, group_id))
