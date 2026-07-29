"""Islands left standing on a pocket floor (CAM pocket-with-islands family).

Every island face gets label ``island`` regardless of profile or count.  The
surrounding pocket walls/floor stay ``pocket_with_island``.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import List, Literal, Sequence, Tuple

from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCC.Core.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
from OCC.Core.TopoDS import TopoDS_Shape

from .wire_profiles import irregular_polygon_xy

IslandKind = Literal["cylinder", "box", "polygon", "star", "organic"]

# All island profile variants (used by the showcase part and random generation).
ISLAND_KINDS: Tuple[IslandKind, ...] = ("cylinder", "box", "polygon", "star", "organic")

CLEARANCE = 1.5
MIN_SIZE = 2.0
TOP_MARGIN = 1.0
ISLAND_MARGIN = 1.2  # min gap island↔wall and island↔island
FLOOR_OVERLAP = 0.01


@dataclass(frozen=True)
class IslandSpec:
    kind: IslandKind
    cx: float
    cy: float
    footprint_r: float  # bounding radius for placement checks


def _pnt(x: float, y: float, z: float) -> gp_Pnt:
    return gp_Pnt(x, y, z)


def _wire_from_xy(points: Sequence[Tuple[float, float]], z: float):
    wire_maker = BRepBuilderAPI_MakeWire()
    n = len(points)
    pts = [_pnt(x, y, z) for x, y in points]
    for i in range(n):
        wire_maker.Add(BRepBuilderAPI_MakeEdge(pts[i], pts[(i + 1) % n]).Edge())
    if not wire_maker.IsDone():
        raise RuntimeError("Island profile wire failed")
    return wire_maker.Wire()


def _regular_polygon_xy(
    n_sides: int,
    radius: float,
    cx: float,
    cy: float,
    rotation: float,
) -> List[Tuple[float, float]]:
    return [
        (
            cx + radius * math.cos(rotation + 2 * math.pi * i / n_sides),
            cy + radius * math.sin(rotation + 2 * math.pi * i / n_sides),
        )
        for i in range(n_sides)
    ]


def star_xy(
    cx: float,
    cy: float,
    outer_r: float,
    inner_r: float,
    n_points: int,
    rotation: float,
) -> List[Tuple[float, float]]:
    """Alternating outer/inner vertices (classic star polygon)."""
    pts: List[Tuple[float, float]] = []
    step = math.pi / n_points
    for i in range(2 * n_points):
        r = outer_r if i % 2 == 0 else inner_r
        ang = rotation + i * step
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


def _extrude_wire_up(wire, z_floor: float, height: float) -> TopoDS_Shape:
    face_maker = BRepBuilderAPI_MakeFace(wire)
    if not face_maker.IsDone():
        raise RuntimeError("Island profile face failed")
    prism = BRepPrimAPI_MakePrism(
        face_maker.Face(), gp_Vec(0, 0, height + FLOOR_OVERLAP)
    )
    if not prism.IsDone():
        raise RuntimeError("Island extrusion failed")
    return prism.Shape()


def _pick_kind(rng: random.Random) -> IslandKind:
    return rng.choices(
        ["cylinder", "box", "polygon", "star", "organic"],
        weights=[22, 18, 22, 18, 20],
        k=1,
    )[0]


def _max_footprint_for_kind(kind: IslandKind, pocket_span: float) -> float:
    if kind == "box":
        return pocket_span * 0.28
    if kind == "organic":
        return pocket_span * 0.24
    return pocket_span * 0.22


def _make_island_shape(
    kind: IslandKind,
    cx: float,
    cy: float,
    z_floor: float,
    island_h: float,
    footprint: float,
    rng: random.Random,
    *,
    polygon_sides: int | None = None,
    star_points: int | None = None,
    box_wh: Tuple[float, float] | None = None,
) -> Tuple[TopoDS_Shape, float]:
    """Return (solid, bounding radius used for placement)."""
    z_base = z_floor - FLOOR_OVERLAP

    if kind == "cylinder":
        r = footprint
        ax = gp_Ax2(_pnt(cx, cy, z_base), gp_Dir(0, 0, 1))
        return BRepPrimAPI_MakeCylinder(ax, r, island_h + FLOOR_OVERLAP).Shape(), r

    if kind == "box":
        if box_wh is not None:
            w, l = box_wh
        else:
            w = footprint * rng.uniform(0.75, 1.25)
            l = footprint * rng.uniform(0.75, 1.25)
        bbox_r = math.hypot(w, l) / 2.0
        return (
            BRepPrimAPI_MakeBox(
                gp_Pnt(cx - w / 2, cy - l / 2, z_base),
                w,
                l,
                island_h + FLOOR_OVERLAP,
            ).Shape(),
            bbox_r,
        )

    if kind == "polygon":
        n = polygon_sides if polygon_sides is not None else rng.choice([3, 5, 6, 8])
        r = footprint
        rot = 0.0 if polygon_sides is not None else rng.uniform(0, 2 * math.pi)
        wire = _wire_from_xy(_regular_polygon_xy(n, r, cx, cy, rot), z_floor)
        return _extrude_wire_up(wire, z_floor, island_h), r

    if kind == "star":
        n = star_points if star_points is not None else rng.choice([5, 6, 7])
        outer_r = footprint
        inner_r = outer_r * (0.45 if star_points is not None else rng.uniform(0.38, 0.55))
        rot = 0.0 if star_points is not None else rng.uniform(0, 2 * math.pi)
        wire = _wire_from_xy(star_xy(cx, cy, outer_r, inner_r, n, rot), z_floor)
        return _extrude_wire_up(wire, z_floor, island_h), outer_r

    # organic — irregular blob (think "floating island" silhouettes)
    n = rng.randint(5, 9)
    wire = irregular_polygon_xy(n, cx, cy, footprint, z_floor, rng)
    return _extrude_wire_up(wire, z_floor, island_h), footprint * 1.15


def _fits_in_pocket(
    cx: float,
    cy: float,
    footprint_r: float,
    x0: float,
    y0: float,
    width: float,
    length: float,
    placed: Sequence[IslandSpec],
) -> bool:
    if cx - footprint_r < x0 + ISLAND_MARGIN:
        return False
    if cx + footprint_r > x0 + width - ISLAND_MARGIN:
        return False
    if cy - footprint_r < y0 + ISLAND_MARGIN:
        return False
    if cy + footprint_r > y0 + length - ISLAND_MARGIN:
        return False
    min_sep = ISLAND_MARGIN
    for other in placed:
        dist = math.hypot(cx - other.cx, cy - other.cy)
        if dist < footprint_r + other.footprint_r + min_sep:
            return False
    return True


def plan_islands(
    rng: random.Random,
    x0: float,
    y0: float,
    width: float,
    length: float,
) -> List[Tuple[IslandKind, float, float, float]]:
    """Pick one random island inside the pocket footprint."""
    span = min(width, length)
    # Multi-island (1–3 per pocket) — disabled for now; re-enable with:
    # n_islands = rng.choices([1, 2, 3], weights=[50, 35, 15], k=1)[0]
    # for _ in range(n_islands): ...
    kind = _pick_kind(rng)
    max_fp = _max_footprint_for_kind(kind, span)
    min_fp = max(MIN_SIZE * 0.35, span * 0.06)
    if max_fp < min_fp:
        r = min(span * 0.18, max(MIN_SIZE * 0.4, span * 0.08))
        return [("cylinder", x0 + width / 2, y0 + length / 2, r)]

    for _attempt in range(60):
        footprint = rng.uniform(min_fp, max_fp)
        cx = rng.uniform(x0 + ISLAND_MARGIN + footprint, x0 + width - ISLAND_MARGIN - footprint)
        cy = rng.uniform(y0 + ISLAND_MARGIN + footprint, y0 + length - ISLAND_MARGIN - footprint)
        if _fits_in_pocket(cx, cy, footprint, x0, y0, width, length, []):
            return [(kind, cx, cy, footprint)]

    r = min(span * 0.18, max(MIN_SIZE * 0.4, span * 0.08))
    return [("cylinder", x0 + width / 2, y0 + length / 2, r)]


def make_island_tool(
    kind: IslandKind,
    cx: float,
    cy: float,
    footprint: float,
    z_floor: float,
    depth: float,
    rng: random.Random,
    **shape_kw,
) -> TopoDS_Shape:
    island_h = depth + TOP_MARGIN
    shape, _ = _make_island_shape(
        kind, cx, cy, z_floor, island_h, footprint, rng, **shape_kw
    )
    return shape


def make_island_tool_oriented(
    kind: IslandKind,
    u: float,
    v: float,
    floor_x: float,
    floor_y: float,
    floor_z: float,
    footprint: float,
    depth: float,
    extrude_face: str,
    rng: random.Random,
    **shape_kw,
) -> TopoDS_Shape:
    """Island on a pocket floor; ``u,v`` are tangent coords on the floor plane."""
    island_h = depth + TOP_MARGIN
    if kind != "cylinder":
        kind = "cylinder"  # oriented prisms: stable cylinder along cut axis
    if extrude_face == "+Z":
        return make_island_tool(kind, u, v, footprint, floor_z, depth, rng, **shape_kw)
    if extrude_face == "-Z":
        ax = gp_Ax2(_pnt(u, v, floor_z + FLOOR_OVERLAP), gp_Dir(0, 0, -1))
        return BRepPrimAPI_MakeCylinder(ax, footprint, island_h + FLOOR_OVERLAP).Shape()
    if extrude_face == "+X":
        ax = gp_Ax2(_pnt(floor_x - FLOOR_OVERLAP, u, v), gp_Dir(1, 0, 0))
        return BRepPrimAPI_MakeCylinder(ax, footprint, island_h + FLOOR_OVERLAP).Shape()
    if extrude_face == "-X":
        ax = gp_Ax2(_pnt(floor_x + FLOOR_OVERLAP, u, v), gp_Dir(-1, 0, 0))
        return BRepPrimAPI_MakeCylinder(ax, footprint, island_h + FLOOR_OVERLAP).Shape()
    if extrude_face == "+Y":
        ax = gp_Ax2(_pnt(u, floor_y - FLOOR_OVERLAP, v), gp_Dir(0, 1, 0))
        return BRepPrimAPI_MakeCylinder(ax, footprint, island_h + FLOOR_OVERLAP).Shape()
    ax = gp_Ax2(_pnt(u, floor_y + FLOOR_OVERLAP, v), gp_Dir(0, -1, 0))
    return BRepPrimAPI_MakeCylinder(ax, footprint, island_h + FLOOR_OVERLAP).Shape()


def apply_pocket_with_island_at(
    labeled: "LabeledShape",
    *,
    x0: float,
    y0: float,
    width: float,
    length: float,
    depth: float,
    z_top: float,
    kind: IslandKind,
    footprint: float,
    group_id: str,
    rng: random.Random,
    **shape_kw,
) -> "LabeledShape":
    """Cut one rectangular pocket and fuse one island at its centre."""
    from .labeled_shape import cut, fuse

    z0 = z_top - depth
    cx = x0 + width / 2
    cy = y0 + length / 2
    island_label = ("island", group_id)

    pocket_tool = BRepPrimAPI_MakeBox(
        gp_Pnt(x0, y0, z0),
        width,
        length,
        depth + TOP_MARGIN,
    ).Shape()
    labeled = cut(labeled, pocket_tool, ("pocket_with_island", group_id))

    island_tool = make_island_tool(
        kind, cx, cy, footprint, z0, depth, rng, **shape_kw
    )
    return fuse(labeled, island_tool, island_label)


def build_island_showcase_labeled(dims: "StockDims | None" = None):
    """One stock with five pockets — each island profile variant once."""
    from .labeled_shape import LabeledShape
    from .stock import StockDims, make_stock

    dims = dims or StockDims(dx=105.0, dy=40.0, dz=14.0, shape="box")
    labeled = make_stock(dims)

    pocket_w, pocket_l, depth = 18.0, 24.0, 7.0
    gap = 2.0
    footprint = 4.0
    y0 = (dims.dy - pocket_l) / 2.0

    showcase_kw = {
        "cylinder": {},
        "box": {"box_wh": (7.0, 7.0)},
        "polygon": {"polygon_sides": 6},
        "star": {"star_points": 5},
        "organic": {},
    }

    for i, kind in enumerate(ISLAND_KINDS):
        x0 = CLEARANCE + i * (pocket_w + gap)
        slot_rng = random.Random(200 + i)
        group_id = f"pocket_with_island_{kind}"
        labeled = apply_pocket_with_island_at(
            labeled,
            x0=x0,
            y0=y0,
            width=pocket_w,
            length=pocket_l,
            depth=depth,
            z_top=dims.dz,
            kind=kind,
            footprint=footprint,
            group_id=group_id,
            rng=slot_rng,
            **showcase_kw[kind],
        )

    return labeled
