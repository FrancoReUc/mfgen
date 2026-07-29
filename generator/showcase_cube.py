"""Orientation audit cube — same 22 features on every face (6× grid).

Each outward face (+X, −X, +Y, −Y, +Z, −Z) carries the **identical** feature
catalogue in the **same** 6×4 grid.  Use this part in NX to verify that every
feature type orients correctly on every face.

Stock edge length is auto-calculated (~1500 mm default); override with
``make_showcase_cube.py --size 5000`` if you want more clearance.
"""

from __future__ import annotations

import math
import random
from typing import Tuple

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCC.Core.gp import gp_Pnt
from OCC.Core.TopoDS import TopoDS_Shape

from .features import FEATURE_REGISTRY
from .features.base import MachiningFeature
from .island_tools import make_island_tool
from .labeled_shape import LabeledShape, cut, fuse
from .passfeder_tools import make_passfeder_tool
from .pocket_chamfer_tools import (
    chamfer_pocket_box_floor,
    max_chamfer,
    min_chamfer,
)
from .placement import FACES, FaceId, face_grid_uv_index, place_on_stock_uv
from .stock import StockDims, make_stock

TOP_MARGIN = 1.0

# Same catalogue on every face — order is fixed for reproducible NX review.
SHOWCASE_FEATURES: Tuple[str, ...] = (
    "rectangular_pocket",
    "triangular_pocket",
    "hexagonal_pocket",
    "pentagonal_pocket",
    "circular_end_pocket",
    "freeform_pocket",
    "pocket_with_island",
    "passfeder_form_a",
    "passfeder_form_b",
    "passfeder_form_c",
    "passfeder",
    "counterbore_hole",
    "countersink_hole",
    "taper_hole",
    "blind_hole",
    "rectangular_through_slot",
    "triangular_through_slot",
    "circular_through_slot",
    "Oring",
    "rib",
    "boss",
    "pocket_with_chamfer",  # applied last on each face
)

# Boolean-safe application order (grid slot still comes from ``SHOWCASE_FEATURES`` index).
APPLY_ORDER: Tuple[str, ...] = (
    "rectangular_pocket",
    "triangular_pocket",
    "hexagonal_pocket",
    "pentagonal_pocket",
    "circular_end_pocket",
    "pocket_with_island",
    "passfeder_form_a",
    "passfeder_form_b",
    "passfeder_form_c",
    "passfeder",
    "counterbore_hole",
    "countersink_hole",
    "taper_hole",
    "blind_hole",
    "rectangular_through_slot",
    "triangular_through_slot",
    "circular_through_slot",
    "Oring",
    "rib",
    "boss",
    "freeform_pocket",
    "pocket_with_chamfer",
)


def feature_slot(name: str) -> int:
    return SHOWCASE_FEATURES.index(name)

GRID_COLS = 6
GRID_MARGIN = 0.05
CELL_MM = 220.0  # target mm per grid cell (centre-to-centre)


def grid_rows(feature_count: int | None = None, cols: int = GRID_COLS) -> int:
    n = feature_count if feature_count is not None else len(SHOWCASE_FEATURES)
    return math.ceil(n / cols)


def recommended_cube_mm(
    *,
    cell_mm: float = CELL_MM,
    cols: int = GRID_COLS,
    margin: float = GRID_MARGIN,
    feature_count: int | None = None,
) -> float:
    """Minimum cube edge so ``feature_count`` items fit in a ``cols``-wide grid."""
    n = feature_count if feature_count is not None else len(SHOWCASE_FEATURES)
    rows = grid_rows(n, cols)
    inner = max(cols * cell_mm, rows * cell_mm)
    return math.ceil(inner / (1.0 - 2.0 * margin))


def cell_size_mm(dims: StockDims, cols: int = GRID_COLS, margin: float = GRID_MARGIN) -> float:
    span = min(dims.dx, dims.dy, dims.dz)
    return span * (1.0 - 2.0 * margin) / cols


class _ShowcaseRng:
    """Caps random tool sizing so features stay inside their grid cell."""

    def __init__(self, seed: int, cell_mm: float, dims: StockDims) -> None:
        self._rng = random.Random(seed)
        span = min(dims.dx, dims.dy, dims.dz)
        max_frac = (cell_mm * 0.35) / max(span * 0.45, 1.0)
        self._scale = min(0.42, max(0.08, max_frac))

    def uniform(self, a: float, b: float) -> float:
        return a + (b - a) * self._scale * self._rng.random()

    def randint(self, a: int, b: int) -> int:
        return self._rng.randint(a, b)

    def random(self) -> float:
        return self._rng.random()

    def choice(self, seq):
        return self._rng.choice(seq)


def _seed_for(name: str, face: FaceId, base: int) -> int:
    face_tag = sum(ord(c) for c in face) * 3
    return base + sum(ord(c) for c in name) * 17 + face_tag


def _opening_face(feat: MachiningFeature) -> FaceId:
    return getattr(feat, "canonical_opening_face", "+Z")  # type: ignore[return-value]


def _group_id(name: str, face: FaceId, index: int) -> str:
    tag = face.replace("+", "p").replace("-", "m")
    return f"{name}_{tag}_{index}"


def _pocket_footprint(cell_mm: float) -> tuple[float, float, float]:
    """Conservative pocket size — large boxes break booleans on dense parts."""
    return cell_mm * 0.28, cell_mm * 0.30, cell_mm * 0.10


def _make_tool(name: str, dims: StockDims, rng: _ShowcaseRng) -> TopoDS_Shape:
    if name == "passfeder":
        return make_passfeder_tool(dims, rng, form="a")
    feat = FEATURE_REGISTRY[name]()
    return feat.make_tool(dims, rng)


def _apply_pocket_with_chamfer_at(
    labeled: LabeledShape,
    dims: StockDims,
    face: FaceId,
    u: float,
    v: float,
    group_id: str,
    rng: _ShowcaseRng,
    cell_mm: float,
) -> LabeledShape:
    width, length, depth = _pocket_footprint(cell_mm)
    x0 = dims.dx / 2.0 - width / 2.0
    y0 = dims.dy / 2.0 - length / 2.0
    z_floor = dims.dz - depth
    tool = BRepPrimAPI_MakeBox(
        gp_Pnt(x0, y0, z_floor),
        width,
        length,
        depth + TOP_MARGIN,
    ).Shape()
    size = rng.uniform(min_chamfer(dims), min(max_chamfer(dims), depth * 0.25))
    tool = chamfer_pocket_box_floor(tool, x0, y0, width, length, z_floor, size)
    tool = place_on_stock_uv(tool, dims, face, u, v, opening_face="+Z", operation="cut")
    return cut(labeled, tool, ("pocket_with_chamfer", group_id))


def _apply_pocket_with_island_at(
    labeled: LabeledShape,
    dims: StockDims,
    face: FaceId,
    u: float,
    v: float,
    group_id: str,
    rng: _ShowcaseRng,
    cell_mm: float,
) -> LabeledShape:
    width, length, depth = _pocket_footprint(cell_mm)
    x0 = dims.dx / 2.0 - width / 2.0
    y0 = dims.dy / 2.0 - length / 2.0
    z_floor = dims.dz - depth
    cx = x0 + width / 2.0
    cy = y0 + length / 2.0
    footprint = min(width, length) * 0.22
    island_label = ("island", group_id)

    pocket_tool = BRepPrimAPI_MakeBox(
        gp_Pnt(x0, y0, z_floor),
        width,
        length,
        depth + TOP_MARGIN,
    ).Shape()
    pocket_tool = place_on_stock_uv(
        pocket_tool, dims, face, u, v, opening_face="+Z", operation="cut"
    )
    labeled = cut(labeled, pocket_tool, ("pocket_with_island", group_id))

    island_tool = make_island_tool("cylinder", cx, cy, footprint, z_floor, depth, rng)
    island_tool = place_on_stock_uv(
        island_tool, dims, face, u, v, opening_face="+Z", operation="cut"
    )
    return fuse(labeled, island_tool, island_label)


def _apply_standard_feature(
    labeled: LabeledShape,
    name: str,
    dims: StockDims,
    face: FaceId,
    u: float,
    v: float,
    group_id: str,
    base_seed: int,
    cell_mm: float,
) -> LabeledShape:
    rng = _ShowcaseRng(_seed_for(name, face, base_seed), cell_mm, dims)
    feat = FEATURE_REGISTRY[name]()
    tool = _make_tool(name, dims, rng)
    opening = _opening_face(feat)
    tool = place_on_stock_uv(
        tool,
        dims,
        face,
        u,
        v,
        opening_face=opening,
        spin=0,
        operation=feat.operation,  # type: ignore[arg-type]
    )
    label = (name, group_id)
    if feat.operation == "fuse":
        return fuse(labeled, tool, label)
    return cut(labeled, tool, label)


def _apply_one_feature(
    labeled: LabeledShape,
    dims: StockDims,
    face: FaceId,
    name: str,
    *,
    seed: int,
    cell_mm: float,
    rows: int,
    apply_index: int,
) -> LabeledShape:
    slot = feature_slot(name)
    u, v = face_grid_uv_index(slot, GRID_COLS, rows, margin=GRID_MARGIN)
    group_id = _group_id(name, face, apply_index + 1)
    rng = _ShowcaseRng(_seed_for(name, face, seed), cell_mm, dims)

    if name == "pocket_with_chamfer":
        return _apply_pocket_with_chamfer_at(
            labeled, dims, face, u, v, group_id, rng, cell_mm
        )
    if name == "pocket_with_island":
        return _apply_pocket_with_island_at(
            labeled, dims, face, u, v, group_id, rng, cell_mm
        )
    return _apply_standard_feature(
        labeled, name, dims, face, u, v, group_id, seed, cell_mm
    )


def _apply_face_features(
    labeled: LabeledShape,
    dims: StockDims,
    face: FaceId,
    *,
    seed: int,
    cell_mm: float,
    rows: int,
) -> LabeledShape:
    """Place the full feature catalogue on one outward face."""
    for apply_index, name in enumerate(APPLY_ORDER):
        labeled = _apply_one_feature(
            labeled,
            dims,
            face,
            name,
            seed=seed,
            cell_mm=cell_mm,
            rows=rows,
            apply_index=apply_index,
        )
    return labeled


def build_showcase_cube_labeled(
    dims: StockDims | None = None,
    *,
    seed: int = 42,
) -> LabeledShape:
    """Build orientation-audit cube; auto-sizes when ``dims`` is omitted."""
    edge = recommended_cube_mm()
    dims = dims or StockDims(
        dx=edge,
        dy=edge,
        dz=edge,
        shape="box",
        dim_mode="standards",
    )
    cell_mm = cell_size_mm(dims)
    rows = grid_rows()
    labeled = make_stock(dims)

    # Round-robin: one feature type on all six faces before the next type.
    # Avoids stacking 22 booleans on one face (which breaks later faces).
    for apply_index, name in enumerate(APPLY_ORDER):
        for face in FACES:
            labeled = _apply_one_feature(
                labeled,
                dims,
                face,
                name,
                seed=seed,
                cell_mm=cell_mm,
                rows=rows,
                apply_index=apply_index,
            )

    return labeled
