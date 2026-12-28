"""Upfront placement planning with REAL-geometry collision (plan == build).

The previous design predicted each feature's footprint with per-feature formulas
and hoped ``make_tool`` reproduced the same size/position. ~15 features (all
holes, t-slots, blind slots, passfeder, composites) ignored those predictions and
re-randomised at build time, so the reserved box never matched the real cut. That
mismatch is the root cause of every recurring symptom: features intersect, the
boolean creates shared faces, and the history-based labeller assigns those faces
to the wrong feature ("mal labeleado").

This planner removes the guesswork. For every feature it:
  1. draws a deterministic ``tool_seed``,
  2. builds the *actual* tool with that seed (``make_tool``),
  3. places it with the *actual* transform (:func:`place_planned_tool`),
  4. measures the *real* axis-aligned bounding box, and
  5. rejects the placement if that real box (plus a wall gap) hits any committed
     box — retrying a different pose/seed until it fits.

``MachiningFeature.apply`` later rebuilds the very same tool from the stored
``tool_seed`` and pose, so what the planner measured is exactly what gets cut.
This is feature-agnostic: any feature, present or future, is handled correctly
without bespoke footprint formulas.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Literal, Sequence, Tuple

from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Common
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox

from . import scaling as sc
from .build_context import (
    PASSAGE_FEATURES,
    Y_THROUGH_FEATURES,
)
from .hole_tools import COAXIAL_Z_HOLE_FEATURES
from .features import FEATURE_REGISTRY
from .placement import (
    CORNER_BLIND_STEP_FEATURES,
    FACES,
    FIXED_CANONICAL_MOUTH_FACES,
    GROOVE_MOUTH_FACES,
    OPEN_THROUGH_STEP_FEATURES,
    FaceId,
    TUNNEL_MOUTH_FACES,
    adjacent_end_faces,
    feature_through_axis,
    groove_through_axis,
    groove_lateral_axis,
    passage_canonical_stock_axes,
    pick_adjacent_corner_pair,
    pick_corner_triple,
    pick_face_and_spin,
    pick_step_breakout_face,
    place_canonical_on_face,
    place_corner_blind_slot,
    place_corner_blind_step,
    place_end_blind_slot,
    place_fixed_canonical_cut,
    place_open_through_step,
    place_passage,
    place_planned_tool,
    place_rectangular_blind_slot,
    place_through_groove,
    ROTATABLE_THROUGH_STEP_FEATURES,
)
from .placement_footprint import (
    PASSFEDER_FEATURES,
    OccupancyBox,
    SampledDims,
    overlaps_3d,
    sample_feature_dims,
)
from .shape_heal import shape_bbox
from .stock import StockDims

PlacementMode = Literal["random", "parallel"]

STEP_FEATURES = frozenset(
    {
        "rectangular_through_step",
        "two_sided_through_step",
        "slanted_through_step",
        "rectangular_blind_step",
        "triangular_blind_step",
        "circular_blind_step",
    }
)
SLOT_FEATURES = frozenset(
    {
        "rectangular_through_slot",
        "triangular_through_slot",
        "circular_through_slot",
        "rectangular_blind_slot",
        "v_circular_end_blind_slot",
        "h_circular_end_blind_slot",
        "t_slot",
    }
)
THROUGH_FEATURES = frozenset(
    {
        "through_hole",
        "slanted_through_hole",
        "triangular_passage",
        "rectangular_passage",
        "hexagonal_passage",
        "pentagonal_passage",
        "freeform_passage",
        "Oring",
    }
)
BLIND_FEATURES = frozenset(
    {
        "blind_hole",
        "triangular_pocket",
        "rectangular_pocket",
        "hexagonal_pocket",
        "pentagonal_pocket",
        "freeform_pocket",
        "circular_end_pocket",
        "counterbore_hole",
        "countersink_hole",
        "counterdrilled_hole",
        "taper_hole",
    }
)
ADDITIVE_FEATURES = frozenset({"boss", "rib"})
FINISH_FEATURES = frozenset({"chamfer", "round", "inner_fillet"})

# Open on two faces at once (main ±Z face + ±Y end). Placed via mirrors so BOTH
# mouths stay flush — the generic recenter centers one axis and closes the top.
END_BLIND_SLOT_FEATURES = frozenset(
    {"v_circular_end_blind_slot", "h_circular_end_blind_slot"}
)

RECTANGULAR_BLIND_SLOT_FEATURES = frozenset({"rectangular_blind_slot"})

# Open on +Z, extruded full Y (0..dy); spin=0 only.
THROUGH_GROOVE_FEATURES = frozenset(
    {
        "rectangular_through_slot",
        "triangular_through_slot",
        "t_slot",
    }
)

# Holes whose axis pierces the stock along the placement face normal.
THROUGH_AXIS_HOLES = frozenset({"through_hole", "counterdrilled_hole"})

# Built in fixed +Z canonical frame (rotatable through steps only).
FIXED_CANONICAL_FEATURES = ROTATABLE_THROUGH_STEP_FEATURES

# X-through semicylindrical slot (uses oriented groove placement).
CIRCULAR_THROUGH_SLOT_FEATURES = frozenset({"circular_through_slot"})

FACE_MARGIN = 0.12
ATTEMPTS_PER_FEATURE = 240
CONTAIN_TOL = 0.5
# Round holes keep this fraction of the stock size between their rim and the
# edges of the mouth face, so they do not break into the neighbouring wall.
HOLE_EDGE_MARGIN = 0.07
ROUND_HOLE_FEATURES = COAXIAL_Z_HOLE_FEATURES | {"slanted_through_hole", "Oring"}

# Passage tunnels pierce along the mouth face normal (any of the six faces).
THROUGH_AXIS_FACES: Tuple[FaceId, ...] = TUNNEL_MOUTH_FACES

_AXIS_INDEX = {"X": 0, "Y": 1, "Z": 2}


@dataclass(frozen=True)
class PlacementSpec:
    face: FaceId
    spin: int
    u: float = 0.5
    v: float = 0.5
    canonical_cx: float | None = None
    canonical_cy: float | None = None
    canonical_cz: float | None = None
    end_face: FaceId | None = None
    edge_face_b: FaceId | None = None
    sampled: SampledDims | None = None
    tool_seed: int | None = None


@dataclass
class PartPlacementPlan:
    """Ordered feature list + one placement spec per placed box feature."""

    feature_order: List[str]
    specs: Dict[str, PlacementSpec] = field(default_factory=dict)


def reorder_features(features: Sequence[str]) -> List[str]:
    """MFCAD++ apply order: steps → slots → through → blind → additive → finish."""
    buckets: Dict[str, List[str]] = {
        "step": [],
        "slot": [],
        "through": [],
        "blind": [],
        "additive": [],
        "finish": [],
        "other": [],
    }
    for name in features:
        if name in STEP_FEATURES:
            buckets["step"].append(name)
        elif name in SLOT_FEATURES:
            buckets["slot"].append(name)
        elif name in THROUGH_FEATURES:
            buckets["through"].append(name)
        elif name in BLIND_FEATURES:
            buckets["blind"].append(name)
        elif name in ADDITIVE_FEATURES:
            buckets["additive"].append(name)
        elif name in FINISH_FEATURES:
            buckets["finish"].append(name)
        else:
            buckets["other"].append(name)
    return (
        buckets["step"]
        + buckets["slot"]
        + buckets["through"]
        + buckets["blind"]
        + buckets["additive"]
        + buckets["other"]
        + buckets["finish"]
    )


def _needs_plan(name: str) -> bool:
    if name == "slanted_through_hole":
        return True  # builds its own pose, but must still avoid other features
    feat = FEATURE_REGISTRY.get(name)
    if feat is None:
        return False
    return feat().uses_face_placement


def _bbox_to_occ(bb: Tuple[float, float, float, float, float, float]) -> OccupancyBox:
    """``shape_bbox`` returns (xmin, ymin, zmin, xmax, ymax, zmax)."""
    return OccupancyBox(bb[0], bb[3], bb[1], bb[4], bb[2], bb[5])


class _PlacementTracker:
    """Greedy placer that commits the REAL bounding box of each placed tool.

    It owns a :class:`PartBuildContext` (installed as the global build context
    while planning) so that ``make_tool`` reads the same ``planned_cx`` /
    ``sampled`` values the build will later read. Collision is checked against
    the actual measured AABB of the placed solid — no per-feature formulas.
    """

    def __init__(self, dims: StockDims, rng: random.Random, ctx) -> None:
        self.dims = dims
        self.rng = rng
        self.ctx = ctx
        self.passage_y_face: Tuple[FaceId, int] | None = None
        self.slot_y_face: Tuple[FaceId, int] | None = None
        self.boxes: List[OccupancyBox] = []

    # -- collision / containment -------------------------------------------
    def _gap(self) -> float:
        return sc.clearance(self.dims)

    def _fits(self, box: OccupancyBox) -> bool:
        gap = self._gap()
        return not any(overlaps_3d(box, other, gap) for other in self.boxes)

    def _clear_of_edges(self, name: str, box: OccupancyBox, face: FaceId) -> bool:
        """Round holes must not come close to the edges of their mouth face."""
        if name not in ROUND_HOLE_FEATURES:
            return True
        extent = (self.dims.dx, self.dims.dy, self.dims.dz)
        bounds = (
            (box.x_min, box.x_max),
            (box.y_min, box.y_max),
            (box.z_min, box.z_max),
        )
        margin = HOLE_EDGE_MARGIN * min(extent)
        return all(
            lo >= margin and hi <= extent[axis] - margin
            for axis, (lo, hi) in enumerate(bounds)
            if axis != _AXIS_INDEX[face[1]]
        )

    def _contained(self, box: OccupancyBox, free_axis: int) -> bool:
        """Reject tools that poke out a stock wall they shouldn't.

        ``free_axis`` is the one axis the tool may legitimately exit along:
          * a UV pocket/hole: its mouth axis (a through-hole exits the far face);
          * a passage: the tunnel axis (Y) — but its X/Z cross-section must stay
            fully inside the block, otherwise it becomes an open side notch
            instead of an enclosed tunnel ("passage cortado en cara abierta").
        Every other axis must remain within the stock (± tolerance).
        """
        dims = self.dims
        tol = CONTAIN_TOL
        bounds = (
            (box.x_min, box.x_max),
            (box.y_min, box.y_max),
            (box.z_min, box.z_max),
        )
        extent = (dims.dx, dims.dy, dims.dz)
        for axis in range(3):
            if axis == free_axis:
                continue
            lo_v, hi_v = bounds[axis]
            if lo_v < -tol or hi_v > extent[axis] + tol:
                return False
        return True

    def _contained_corner_blind(
        self, box: OccupancyBox, mouth: FaceId, end: FaceId
    ) -> bool:
        """Two mouths flush on ``mouth`` / ``end``; closed sides need wall clearance."""
        dims = self.dims
        cl = self._gap()
        tol = CONTAIN_TOL
        open_axes: dict[int, str] = {}
        for face in (mouth, end):
            axis = _AXIS_INDEX[face[1]]
            open_axes[axis] = face[0]
        bounds = (
            (box.x_min, box.x_max),
            (box.y_min, box.y_max),
            (box.z_min, box.z_max),
        )
        extent = (dims.dx, dims.dy, dims.dz)
        for axis in range(3):
            lo_v, hi_v = bounds[axis]
            sign = open_axes.get(axis)
            if sign == "+":
                if abs(hi_v - extent[axis]) > tol:
                    return False
                if lo_v < cl - tol:
                    return False
            elif sign == "-":
                if abs(lo_v) > tol:
                    return False
                if hi_v > extent[axis] - cl + tol:
                    return False
            else:
                if lo_v < cl - tol or hi_v > extent[axis] - cl + tol:
                    return False
        return True

    def _contained_corner_triple(
        self, box: OccupancyBox, mouth: FaceId, edge_a: FaceId, edge_b: FaceId
    ) -> bool:
        """Three exterior mouths flush; remaining sides stay inside with clearance."""
        dims = self.dims
        cl = self._gap()
        tol = CONTAIN_TOL
        open_axes: dict[int, str] = {}
        for face in (mouth, edge_a, edge_b):
            axis = _AXIS_INDEX[face[1]]
            open_axes[axis] = face[0]
        bounds = (
            (box.x_min, box.x_max),
            (box.y_min, box.y_max),
            (box.z_min, box.z_max),
        )
        extent = (dims.dx, dims.dy, dims.dz)
        for axis in range(3):
            lo_v, hi_v = bounds[axis]
            sign = open_axes.get(axis)
            if sign == "+":
                if abs(hi_v - extent[axis]) > tol:
                    return False
                if lo_v < cl - tol:
                    return False
            elif sign == "-":
                if abs(lo_v) > tol:
                    return False
                if hi_v > extent[axis] - cl + tol:
                    return False
            else:
                if lo_v < cl - tol or hi_v > extent[axis] - cl + tol:
                    return False
        return True

    def _contained_end_blind_slot(self, box: OccupancyBox) -> bool:
        """Legacy alias — prefer :meth:`_contained_corner_blind`."""
        return self._contained_corner_blind(box, "+Z", "+Y")

    def _contained_fuse(self, box: OccupancyBox, face: FaceId) -> bool:
        """Fused boss/rib may protrude outward along ``face``; stay inside on tangents."""
        dims = self.dims
        cl = self._gap()
        tol = CONTAIN_TOL
        if face == "+Z":
            if box.z_min < dims.dz - tol:
                return False
            return (
                box.x_min >= cl - tol
                and box.x_max <= dims.dx - cl + tol
                and box.y_min >= cl - tol
                and box.y_max <= dims.dy - cl + tol
            )
        if face == "-Z":
            if box.z_max > tol:
                return False
            return (
                box.x_min >= cl - tol
                and box.x_max <= dims.dx - cl + tol
                and box.y_min >= cl - tol
                and box.y_max <= dims.dy - cl + tol
            )
        if face == "+Y":
            if box.y_min < dims.dy - tol:
                return False
            return (
                box.x_min >= cl - tol
                and box.x_max <= dims.dx - cl + tol
                and box.z_min >= cl - tol
                and box.z_max <= dims.dz - cl + tol
            )
        if face == "-Y":
            if box.y_max > tol:
                return False
            return (
                box.x_min >= cl - tol
                and box.x_max <= dims.dx - cl + tol
                and box.z_min >= cl - tol
                and box.z_max <= dims.dz - cl + tol
            )
        if face == "+X":
            if box.x_min < dims.dx - tol:
                return False
            return (
                box.y_min >= cl - tol
                and box.y_max <= dims.dy - cl + tol
                and box.z_min >= cl - tol
                and box.z_max <= dims.dz - cl + tol
            )
        if box.x_max > tol:
            return False
        return (
            box.y_min >= cl - tol
            and box.y_max <= dims.dy - cl + tol
            and box.z_min >= cl - tol
            and box.z_max <= dims.dz - cl + tol
        )

    def _tool_mouth_flush(self, box: OccupancyBox, face: FaceId) -> bool:
        """Tool AABB must have its mouth plane flush on the chosen stock face."""
        dims = self.dims
        tol = CONTAIN_TOL
        if face == "+Z":
            return abs(box.z_max - dims.dz) <= tol
        if face == "-Z":
            return abs(box.z_min) <= tol
        if face == "+X":
            return abs(box.x_max - dims.dx) <= tol
        if face == "-X":
            return abs(box.x_min) <= tol
        if face == "+Y":
            return abs(box.y_max - dims.dy) <= tol
        return abs(box.y_min) <= tol

    def _register_box(self, box: OccupancyBox) -> None:
        self.boxes.append(box)

    # -- candidate poses ----------------------------------------------------
    def _pick_tunnel_face(self, *, for_passage: bool) -> Tuple[FaceId, int]:
        if for_passage:
            if self.passage_y_face is None:
                face = self.rng.choice(THROUGH_AXIS_FACES)
                self.passage_y_face = (face, 0)
            return self.passage_y_face
        if self.slot_y_face is None:
            self.slot_y_face = pick_face_and_spin(self.rng)
        return self.slot_y_face

    def _uniform(self, lo: float, hi: float) -> float:
        if lo >= hi:
            return (lo + hi) / 2.0
        return self.rng.uniform(lo, hi)

    def _rand_passage_center(
        self, mouth: FaceId, sampled: SampledDims
    ) -> Tuple[float, float]:
        """Pick canonical cx/cz so the profile stays inside stock after rotation."""
        ax_a, ax_b = passage_canonical_stock_axes(mouth)
        extents = (self.dims.dx, self.dims.dy, self.dims.dz)
        cl = sc.clearance(self.dims)
        fu = sampled.footprint_u
        fv = sampled.footprint_v
        ca = self._uniform(cl + fu / 2.0, extents[ax_a] - cl - fu / 2.0)
        cb = self._uniform(cl + fv / 2.0, extents[ax_b] - cl - fv / 2.0)
        return ca, cb

    def _rand_xz(self, sampled: SampledDims) -> Tuple[float, float]:
        dims = self.dims
        cl = sc.clearance(dims)
        fu = sampled.footprint_u
        fv = sampled.footprint_v
        cx = self._uniform(cl + fu / 2.0, dims.dx - cl - fu / 2.0)
        cz = self._uniform(cl + fv / 2.0, dims.dz - cl - fv / 2.0)
        return cx, cz

    def _rand_x(self, sampled: SampledDims) -> float:
        dims = self.dims
        cl = sc.clearance(dims)
        fu = sampled.footprint_u
        return self._uniform(cl + fu / 2.0, dims.dx - cl - fu / 2.0)

    def _rand_lateral_groove_center(
        self, mouth: FaceId, through_axis: str, sampled: SampledDims
    ) -> Tuple[float | None, float | None, float | None]:
        """Return (canonical_cx, canonical_cy, canonical_cz) for groove centering."""
        lat = groove_lateral_axis(mouth, through_axis)
        extents = {"X": self.dims.dx, "Y": self.dims.dy, "Z": self.dims.dz}
        cl = sc.clearance(self.dims)
        half = sampled.footprint_u / 2.0
        pos = self._uniform(cl + half, extents[lat] - cl - half)
        cx = cy = cz = None
        if lat == "X":
            cx = pos
        elif lat == "Y":
            cy = pos
        else:
            cz = pos
        return cx, cy, cz

    def _contained_open_through_step(
        self,
        box: OccupancyBox,
        mouth: FaceId,
        breakout: FaceId,
        through_axis: str,
    ) -> bool:
        """Mouth + breakout flush exterior; through axis may span the full stock."""
        dims = self.dims
        cl = self._gap()
        tol = max(CONTAIN_TOL, cl)
        through_idx = _AXIS_INDEX[through_axis]
        open_axes: dict[int, str] = {}
        for face in (mouth, breakout):
            open_axes[_AXIS_INDEX[face[1]]] = face[0]
        bounds = (
            (box.x_min, box.x_max),
            (box.y_min, box.y_max),
            (box.z_min, box.z_max),
        )
        extent = (dims.dx, dims.dy, dims.dz)
        for axis in range(3):
            if axis == through_idx:
                continue
            lo_v, hi_v = bounds[axis]
            sign = open_axes.get(axis)
            if sign == "+":
                if abs(hi_v - extent[axis]) > tol:
                    return False
                if lo_v < cl - tol:
                    return False
            elif sign == "-":
                if abs(lo_v) > tol:
                    return False
                if hi_v > extent[axis] - cl + tol:
                    return False
            else:
                if lo_v < cl - tol or hi_v > extent[axis] - cl + tol:
                    return False
        return True

    def _pick_face_uv(self, feat) -> Tuple[FaceId, int, float, float]:
        """Pick a random outward face + UV for +Z-canonical mouth features."""
        if getattr(feat, "planner_y_mouth_only", False):
            face = self.rng.choice(THROUGH_AXIS_FACES)
            spin = self.rng.randint(0, 3)
        else:
            face = self.rng.choice(FACES)
            # +Z-mouth cuts: no in-plane spin (spin buried features / wrong mouths).
            spin = (
                0
                if getattr(feat, "uses_top_open_placement", False)
                or feat.canonical_opening_face == "+Z"
                else self.rng.randint(0, 3)
            )
        u = self.rng.uniform(FACE_MARGIN, 1.0 - FACE_MARGIN)
        v = self.rng.uniform(FACE_MARGIN, 1.0 - FACE_MARGIN)
        return face, spin, u, v

    def _rand_uv(self) -> Tuple[FaceId, int, float, float]:
        face = self.rng.choice(FACES)
        spin = self.rng.randint(0, 3)
        u = self.rng.uniform(FACE_MARGIN, 1.0 - FACE_MARGIN)
        v = self.rng.uniform(FACE_MARGIN, 1.0 - FACE_MARGIN)
        return face, spin, u, v

    def _measure_end_blind_slot(
        self, feat, spec: PlacementSpec
    ) -> OccupancyBox | None:
        """Real placed AABB for a two-face-open end blind slot."""
        self.ctx.current_feature = feat.name
        self.ctx.planned_cx = spec.canonical_cx
        self.ctx.sampled = spec.sampled
        end = spec.end_face or "+Y"
        try:
            tool = feat.make_tool(self.dims, random.Random(spec.tool_seed))
            placed = place_end_blind_slot(
                tool,
                self.dims,
                planned_cx=spec.canonical_cx,
                mouth_face=spec.face,
                end_face=end,
            )
            return _bbox_to_occ(shape_bbox(placed))
        except Exception:  # noqa: BLE001 — a bad pose is just a failed candidate
            return None

    def _measure_through_groove(
        self, feat, spec: PlacementSpec
    ) -> OccupancyBox | None:
        """Real placed AABB for an open groove spanning the full through axis."""
        self.ctx.current_feature = feat.name
        self.ctx.planned_cx = spec.canonical_cx
        self.ctx.sampled = spec.sampled
        try:
            tool = feat.make_tool(self.dims, random.Random(spec.tool_seed))
            placed = place_through_groove(
                tool,
                self.dims,
                mouth_face=spec.face,
                planned_cx=spec.canonical_cx,
                planned_cy=spec.canonical_cy,
                planned_cz=spec.canonical_cz,
                feature_name="circular_through_slot",
            )
            return _bbox_to_occ(shape_bbox(placed))
        except Exception:  # noqa: BLE001
            return None

    def _measure_rectangular_blind_slot(
        self, feat, spec: PlacementSpec
    ) -> OccupancyBox | None:
        self.ctx.current_feature = feat.name
        self.ctx.planned_cx = spec.canonical_cx
        self.ctx.sampled = spec.sampled
        end = spec.end_face or "+Y"
        try:
            tool = feat.make_tool(self.dims, random.Random(spec.tool_seed))
            placed = place_rectangular_blind_slot(
                tool,
                self.dims,
                planned_cx=spec.canonical_cx,
                mouth_face=spec.face,
                end_face=end,
            )
            return _bbox_to_occ(shape_bbox(placed))
        except Exception:  # noqa: BLE001
            return None

    def _measure_corner_blind_step(
        self, feat, spec: PlacementSpec
    ) -> OccupancyBox | None:
        self.ctx.current_feature = feat.name
        self.ctx.sampled = spec.sampled
        edge_a = spec.end_face or "+X"
        edge_b = spec.edge_face_b or "+Y"
        try:
            tool = feat.make_tool(self.dims, random.Random(spec.tool_seed))
            placed = place_corner_blind_step(
                tool,
                self.dims,
                mouth_face=spec.face,
                edge_a=edge_a,
                edge_b=edge_b,
            )
            return _bbox_to_occ(shape_bbox(placed))
        except Exception:  # noqa: BLE001
            return None

    def _measure_open_through_step(
        self, feat, spec: PlacementSpec, name: str
    ) -> OccupancyBox | None:
        self.ctx.current_feature = feat.name
        self.ctx.sampled = spec.sampled
        through = feature_through_axis(name, spec.face)
        breakout = spec.end_face or pick_step_breakout_face(
            spec.face, through, self.rng
        )
        try:
            tool = feat.make_tool(self.dims, random.Random(spec.tool_seed))
            placed = place_open_through_step(
                tool,
                self.dims,
                mouth_face=spec.face,
                through_axis=through,
                breakout_face=breakout,
            )
            return _bbox_to_occ(shape_bbox(placed))
        except Exception:  # noqa: BLE001
            return None

    def _measure_circular_through_slot(
        self, feat, spec: PlacementSpec
    ) -> OccupancyBox | None:
        self.ctx.current_feature = feat.name
        self.ctx.planned_cy = spec.canonical_cy
        self.ctx.sampled = spec.sampled
        try:
            tool = feat.make_tool(self.dims, random.Random(spec.tool_seed))
            placed = place_through_groove(
                tool,
                self.dims,
                mouth_face=spec.face,
                planned_cx=spec.canonical_cx,
                planned_cy=spec.canonical_cy,
                planned_cz=spec.canonical_cz,
                feature_name="circular_through_slot",
            )
            return _bbox_to_occ(shape_bbox(placed))
        except Exception:  # noqa: BLE001
            return None

    def _measure_fixed_canonical(
        self, feat, spec: PlacementSpec, name: str
    ) -> OccupancyBox | None:
        self.ctx.current_feature = feat.name
        self.ctx.planned_cy = spec.canonical_cy
        self.ctx.sampled = spec.sampled
        try:
            tool = feat.make_tool(self.dims, random.Random(spec.tool_seed))
            placed = place_fixed_canonical_cut(
                tool, self.dims, mouth_face=spec.face, feature_name=name
            )
            return _bbox_to_occ(shape_bbox(placed))
        except Exception:  # noqa: BLE001
            return None

    def _measure_passage(self, feat, spec: PlacementSpec) -> OccupancyBox | None:
        self.ctx.current_feature = feat.name
        self.ctx.planned_cx = spec.canonical_cx
        self.ctx.planned_cz = spec.canonical_cz
        self.ctx.sampled = spec.sampled
        try:
            tool = feat.make_tool(self.dims, random.Random(spec.tool_seed))
            placed = place_passage(tool, self.dims, mouth_face=spec.face)
            return _bbox_to_occ(shape_bbox(placed))
        except Exception:  # noqa: BLE001
            return None

    # -- real-geometry measurement -----------------------------------------
    def _measure(
        self,
        feat,
        spec: PlacementSpec,
        *,
        uses_face: bool,
        is_yt: bool,
        opening: FaceId,
    ) -> OccupancyBox | None:
        """Build the actual tool for ``spec`` and return its real placed AABB."""
        self.ctx.current_feature = feat.name
        self.ctx.planned_cx = spec.canonical_cx
        self.ctx.planned_cy = spec.canonical_cy
        self.ctx.planned_cz = spec.canonical_cz
        self.ctx.sampled = spec.sampled
        try:
            tool = feat.make_tool(self.dims, random.Random(spec.tool_seed))
            placed = place_planned_tool(
                tool,
                self.dims,
                uses_face_placement=uses_face,
                is_y_through=is_yt,
                opening_face=opening,
                operation=feat.operation,
                face=spec.face,
                spin=spec.spin,
                u=spec.u,
                v=spec.v,
                coaxial_hole=feat.name in COAXIAL_Z_HOLE_FEATURES,
            )
            return _bbox_to_occ(shape_bbox(placed))
        except Exception:  # noqa: BLE001 — a bad pose is just a failed candidate
            return None

    def plan(self, name: str) -> PlacementSpec:
        feat = FEATURE_REGISTRY[name]()
        opening: FaceId = feat.canonical_opening_face  # type: ignore[assignment]
        uses_face = feat.uses_face_placement
        is_yt = name in Y_THROUGH_FEATURES
        is_passage = name in PASSAGE_FEATURES
        is_fixed = name in FIXED_CANONICAL_FEATURES
        is_corner_step = name in CORNER_BLIND_STEP_FEATURES
        is_open_step = name in OPEN_THROUGH_STEP_FEATURES
        is_circ_slot = name in CIRCULAR_THROUGH_SLOT_FEATURES
        is_end_blind = name in END_BLIND_SLOT_FEATURES
        is_rect_blind = name in RECTANGULAR_BLIND_SLOT_FEATURES
        is_through_groove = name in THROUGH_GROOVE_FEATURES

        for attempt in range(ATTEMPTS_PER_FEATURE):
            tool_seed = self.rng.randrange(1, 2_000_000_000)
            sampled = sample_feature_dims(name, self.dims, self.rng)

            if name == "slanted_through_hole":
                self.ctx.current_feature = name
                try:
                    tool = feat.make_tool(self.dims, random.Random(tool_seed))
                    stock = BRepPrimAPI_MakeBox(self.dims.dx, self.dims.dy, self.dims.dz).Shape()
                    box = _bbox_to_occ(shape_bbox(BRepAlgoAPI_Common(tool, stock).Shape()))
                except ValueError:
                    continue
                if not self._fits(box):
                    continue
                self._register_box(box)
                return PlacementSpec(face="+Z", spin=0, tool_seed=tool_seed)

            if is_end_blind:
                mouth, end = pick_adjacent_corner_pair(self.rng)
                spec = PlacementSpec(
                    face=mouth,
                    spin=0,
                    end_face=end,
                    canonical_cx=self._rand_x(sampled),
                    sampled=sampled,
                    tool_seed=tool_seed,
                )
                box = self._measure_end_blind_slot(feat, spec)
                if box is None or not self._fits(box):
                    continue
                if not self._contained_corner_blind(box, mouth, end):
                    continue
                self._register_box(box)
                return spec

            if is_rect_blind:
                mouth, end = pick_adjacent_corner_pair(self.rng)
                spec = PlacementSpec(
                    face=mouth,
                    spin=0,
                    end_face=end,
                    canonical_cx=self._rand_x(sampled),
                    sampled=sampled,
                    tool_seed=tool_seed,
                )
                box = self._measure_rectangular_blind_slot(feat, spec)
                if box is None or not self._fits(box):
                    continue
                if not self._contained_corner_blind(box, mouth, end):
                    continue
                self._register_box(box)
                return spec

            if is_through_groove:
                mouth = self.rng.choice(GROOVE_MOUTH_FACES)
                through = groove_through_axis(mouth)
                cx, cy, cz = self._rand_lateral_groove_center(mouth, through, sampled)
                spec = PlacementSpec(
                    face=mouth,
                    spin=0,
                    canonical_cx=cx,
                    canonical_cy=cy,
                    canonical_cz=cz,
                    sampled=sampled,
                    tool_seed=tool_seed,
                )
                box = self._measure_through_groove(feat, spec)
                if box is None or not self._fits(box):
                    continue
                through_axis = groove_through_axis(mouth)
                free_axis = _AXIS_INDEX[through_axis]
                if not self._contained(box, free_axis):
                    continue
                self._register_box(box)
                return spec

            if is_corner_step:
                mouth, edge_a, edge_b = pick_corner_triple(self.rng)
                spec = PlacementSpec(
                    face=mouth,
                    spin=0,
                    end_face=edge_a,
                    edge_face_b=edge_b,
                    sampled=sampled,
                    tool_seed=tool_seed,
                )
                box = self._measure_corner_blind_step(feat, spec)
                if box is None or not self._fits(box):
                    continue
                if not self._contained_corner_triple(box, mouth, edge_a, edge_b):
                    continue
                self._register_box(box)
                return spec

            if is_open_step:
                mouth = self.rng.choice(FIXED_CANONICAL_MOUTH_FACES)
                through = feature_through_axis(name, mouth)
                breakout = pick_step_breakout_face(mouth, through, self.rng)
                spec = PlacementSpec(
                    face=mouth,
                    spin=0,
                    end_face=breakout,
                    sampled=sampled,
                    tool_seed=tool_seed,
                )
                box = self._measure_open_through_step(feat, spec, name)
                if box is None or not self._fits(box):
                    continue
                if not self._contained_open_through_step(box, mouth, breakout, through):
                    continue
                self._register_box(box)
                return spec

            if is_circ_slot:
                mouth = self.rng.choice(GROOVE_MOUTH_FACES)
                through = feature_through_axis(name, mouth)
                cx, cy, cz = self._rand_lateral_groove_center(mouth, through, sampled)
                spec = PlacementSpec(
                    face=mouth,
                    spin=0,
                    canonical_cx=cx,
                    canonical_cy=cy or sampled.center_y,
                    canonical_cz=cz,
                    sampled=sampled,
                    tool_seed=tool_seed,
                )
                box = self._measure_circular_through_slot(feat, spec)
                if box is None or not self._fits(box):
                    continue
                free_axis = _AXIS_INDEX[through]
                if not self._contained(box, free_axis):
                    continue
                self._register_box(box)
                return spec

            if is_fixed:
                mouth = self.rng.choice(FIXED_CANONICAL_MOUTH_FACES)
                spec = PlacementSpec(
                    face=mouth,
                    spin=0,
                    canonical_cy=sampled.center_y,
                    sampled=sampled,
                    tool_seed=tool_seed,
                )
                box = self._measure_fixed_canonical(feat, spec, name)
                if box is None or not self._fits(box):
                    continue
                self._register_box(box)
                return spec

            if is_passage:
                face, spin = self._pick_tunnel_face(for_passage=True)
                cx, cz = self._rand_passage_center(face, sampled)
                spec = PlacementSpec(
                    face=face,
                    spin=spin,
                    canonical_cx=cx,
                    canonical_cz=cz,
                    sampled=sampled,
                    tool_seed=tool_seed,
                )
                box = self._measure_passage(feat, spec)
                if box is None or not self._fits(box):
                    continue
                if not self._clear_of_edges(name, box, spec.face):
                    continue
                free_axis = _AXIS_INDEX[spec.face[1]]
                if not self._contained(box, free_axis):
                    continue
                self._register_box(box)
                return spec

            else:  # UV feature (pocket / hole / slot / …)
                face, spin, u, v = self._pick_face_uv(feat)
                if name in ROUND_HOLE_FEATURES and attempt >= ATTEMPTS_PER_FEATURE // 2:
                    # A wide mouth only fits near the middle of the face.
                    u, v = 0.5 + 0.3 * (u - 0.5), 0.5 + 0.3 * (v - 0.5)
                spec = PlacementSpec(
                    face=face,
                    spin=spin,
                    u=u,
                    v=v,
                    sampled=sampled,
                    tool_seed=tool_seed,
                )

            box = self._measure(
                feat, spec, uses_face=uses_face, is_yt=is_yt, opening=opening
            )
            if box is None:
                continue
            if not self._fits(box) or not self._clear_of_edges(name, box, spec.face):
                continue
            # Containment guard. Steps (fixed canonical) legitimately break out of
            # two faces, so they are exempt. Passages may only exit along the Y
            # tunnel; through holes exit along the placement face normal.
            if feat.operation == "fuse":
                if not self._contained_fuse(box, spec.face):
                    continue
            elif not is_fixed:
                if is_passage:
                    free_axis = _AXIS_INDEX[spec.face[1]]
                elif name in THROUGH_AXIS_HOLES:
                    free_axis = _AXIS_INDEX[spec.face[1]]
                else:
                    free_axis = -1
                if not self._contained(box, free_axis):
                    continue
            if (
                uses_face
                and not is_fixed
                and not is_passage
                and feat.operation == "cut"
            ):
                if not self._tool_mouth_flush(box, spec.face):
                    continue

            self._register_box(box)
            return spec

        raise ValueError(f"No non-overlapping placement for {name}")


def plan_part_placements(
    features: Sequence[str],
    dims: StockDims,
    rng: random.Random,
) -> PartPlacementPlan:
    """Build a full placement plan; raises if any box feature cannot be placed.

    During planning the tracker installs its own build context as the global
    one so ``make_tool`` reads the right planned values; the previous context is
    restored on exit.
    """
    if dims.shape != "box":
        return PartPlacementPlan(feature_order=list(features))

    from .build_context import PartBuildContext, get_build_context, set_build_context

    ordered = reorder_features(features)
    plan_ctx = PartBuildContext()
    prev_ctx = get_build_context()
    set_build_context(plan_ctx)
    try:
        tracker = _PlacementTracker(dims, rng, plan_ctx)
        specs: Dict[str, PlacementSpec] = {}
        for name in ordered:
            if (
                name in FIXED_CANONICAL_FEATURES
                or name in CORNER_BLIND_STEP_FEATURES
                or name in OPEN_THROUGH_STEP_FEATURES
                or name in CIRCULAR_THROUGH_SLOT_FEATURES
                or name in PASSAGE_FEATURES
                or name in RECTANGULAR_BLIND_SLOT_FEATURES
                or name in END_BLIND_SLOT_FEATURES
                or name in THROUGH_GROOVE_FEATURES
                or _needs_plan(name)
            ):
                specs[name] = tracker.plan(name)
    finally:
        set_build_context(prev_ctx)
    return PartPlacementPlan(feature_order=ordered, specs=specs)
