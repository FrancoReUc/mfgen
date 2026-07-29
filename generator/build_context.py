"""Per-part context for coordinated through-sweep placement (+Y extrusion family)."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Literal, Tuple

from OCC.Core.TopoDS import TopoDS_Shape

from . import scaling as sc
from .placement import FaceId, pick_face_and_spin
from .shape_heal import shape_bbox
from .stock import StockDims

# Passages (polygon through extrusions) — only these may cross in XZ.
PASSAGE_FEATURES = frozenset(
    {
        "rectangular_passage",
        "triangular_passage",
        "hexagonal_passage",
        "pentagonal_passage",
        "freeform_passage",
    }
)

# Open grooves on +Z (legacy name — slots now use UV top-face placement, not Y-through).
Y_THROUGH_SLOTS = frozenset(
    {
        "rectangular_through_slot",
        "triangular_through_slot",
        "t_slot",
    }
)

# Only passages share a coordinated Y-axis mouth; slots use UV on +Z/−Z.
Y_THROUGH_FEATURES = PASSAGE_FEATURES

PlacementMode = Literal["random", "parallel"]

# Intersections disabled — every through feature gets a separate non-overlapping footprint.


@dataclass
class ThroughCrossSection:
    """Footprint of a through tool in canonical XZ (before face rotation)."""

    u_min: float
    u_max: float
    v_min: float
    v_max: float
    is_passage: bool = False

    @property
    def u_center(self) -> float:
        return (self.u_min + self.u_max) / 2.0

    @property
    def v_center(self) -> float:
        return (self.v_min + self.v_max) / 2.0


def _sections_overlap(
    a: ThroughCrossSection,
    b: ThroughCrossSection,
    gap: float,
) -> bool:
    return not (
        a.u_max + gap < b.u_min
        or a.u_min - gap > b.u_max
        or a.v_max + gap < b.v_min
        or a.v_min - gap > b.v_max
    )


@dataclass
class PartBuildContext:
    """Tracks through-sweeps on one part for non-overlapping parallel placement."""

    max_through_sweeps: int = 3
    sections: list[ThroughCrossSection] = field(default_factory=list)
    locked_face: FaceId | None = None
    locked_spin: int | None = None
    planned_cx: float | None = None
    planned_cy: float | None = None
    planned_cz: float | None = None
    placement_specs: dict[str, "PlacementSpec"] = field(default_factory=dict)
    current_feature: str | None = None
    sampled: "SampledDims | None" = None

    def begin_feature(self, name: str) -> None:
        """Load upfront placement for the next feature (if planned)."""
        from .placement_plan import PlacementSpec

        self.current_feature = name
        spec: PlacementSpec | None = self.placement_specs.get(name)
        self.planned_cx = spec.canonical_cx if spec else None
        self.planned_cy = spec.canonical_cy if spec else None
        self.planned_cz = spec.canonical_cz if spec else None
        self.sampled = spec.sampled if spec else None

    def is_passage(self, feature_name: str | None = None) -> bool:
        name = feature_name if feature_name is not None else self.current_feature
        return name in PASSAGE_FEATURES if name else False

    def get_placement_spec(self, name: str) -> "PlacementSpec | None":
        return self.placement_specs.get(name)

    def is_y_through(self, feature_name: str) -> bool:
        return feature_name in Y_THROUGH_FEATURES

    def can_add_through(self) -> bool:
        return len(self.sections) < self.max_through_sweeps

    def placement_locked(self) -> bool:
        return self.locked_face is not None

    def lock_placement(self, face: FaceId, spin: int) -> None:
        self.locked_face = face
        self.locked_spin = spin

    def get_face_spin(self, rng: random.Random) -> Tuple[FaceId, int]:
        if self.placement_locked():
            assert self.locked_spin is not None
            return self.locked_face, self.locked_spin  # type: ignore[return-value]
        return pick_face_and_spin(rng)

    def plan_xz_center(
        self,
        dims: StockDims,
        rng: random.Random,
        footprint_u: float,
        footprint_v: float,
    ) -> Tuple[float, float, PlacementMode]:
        """Pick center (x, z) in canonical frame for the next through profile."""
        cl = sc.clearance(dims)
        gap = sc.min_width(dims)
        u_lo = cl + footprint_u / 2.0
        u_hi = dims.dx - cl - footprint_u / 2.0
        v_lo = cl + footprint_v / 2.0
        v_hi = dims.dz - cl - footprint_v / 2.0
        if u_lo >= u_hi or v_lo >= v_hi:
            raise ValueError("Stock too small for through footprint")

        if not self.sections:
            return (
                rng.uniform(u_lo, u_hi),
                rng.uniform(v_lo, v_hi),
                "random",
            )

        for ref in reversed(self.sections):
            left_end = ref.u_min - gap - footprint_u / 2.0
            right_start = ref.u_max + gap + footprint_u / 2.0
            left_ok = left_end >= u_lo
            right_ok = right_start <= u_hi
            if left_ok and (not right_ok or rng.random() < 0.5):
                cx = rng.uniform(u_lo, left_end)
            elif right_ok:
                cx = rng.uniform(right_start, u_hi)
            else:
                continue
            cz = rng.uniform(v_lo, v_hi)
            candidate = ThroughCrossSection(
                cx - footprint_u / 2,
                cx + footprint_u / 2,
                cz - footprint_v / 2,
                cz + footprint_v / 2,
                is_passage=self.is_passage(),
            )
            if not any(_sections_overlap(candidate, s, gap) for s in self.sections):
                return cx, cz, "parallel"

        raise ValueError("No non-overlapping XZ placement for through feature")

    def register_canonical_tool(self, tool: TopoDS_Shape) -> None:
        xmin, _ymin, zmin, xmax, _ymax, zmax = shape_bbox(tool)
        self.sections.append(
            ThroughCrossSection(
                xmin, xmax, zmin, zmax, is_passage=self.is_passage()
            )
        )


_build_context: PartBuildContext | None = None


def set_build_context(ctx: PartBuildContext | None) -> None:
    global _build_context
    _build_context = ctx


def get_build_context() -> PartBuildContext | None:
    return _build_context


def pick_canonical_x_center(
    dims: StockDims,
    rng: random.Random,
    footprint_u: float,
) -> float:
    """Center X for a top-open through slot; Z stays on the +Z face."""
    ctx = get_build_context()
    cl = sc.clearance(dims)
    u_lo = cl + footprint_u / 2.0
    u_hi = dims.dx - cl - footprint_u / 2.0
    if u_lo >= u_hi:
        raise ValueError("Stock too small for through slot width")
    if ctx is not None and ctx.planned_cx is not None:
        return ctx.planned_cx
    if ctx is None or not ctx.sections:
        return rng.uniform(u_lo, u_hi)
    cx, _cz, _mode = ctx.plan_xz_center(dims, rng, footprint_u, footprint_u * 0.5)
    return cx


def pick_canonical_xz_center(
    dims: StockDims,
    rng: random.Random,
    footprint_u: float,
    footprint_v: float,
) -> Tuple[float, float]:
    """Center (x, z) for a through // Y passage; uses :class:`PartBuildContext` when set."""
    ctx = get_build_context()
    if ctx is None:
        cl = sc.clearance(dims)
        cx = rng.uniform(cl + footprint_u / 2, dims.dx - cl - footprint_u / 2)
        cz = rng.uniform(cl + footprint_v / 2, dims.dz - cl - footprint_v / 2)
        return cx, cz
    if ctx.planned_cx is not None and ctx.planned_cz is not None:
        return ctx.planned_cx, ctx.planned_cz
    cx, cz, _mode = ctx.plan_xz_center(dims, rng, footprint_u, footprint_v)
    return cx, cz
