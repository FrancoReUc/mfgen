"""Place canonical tool solids on any stock face / edge (6 faces × 4 spins)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Literal, Tuple

from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCC.Core.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
from OCC.Core.TopoDS import TopoDS_Shape

from . import scaling as sc
from .stock import StockDims

FaceId = Literal["+X", "-X", "+Y", "-Y", "+Z", "-Z"]

# All six outward faces — every box feature is placed on one of these at random.
FACES: Tuple[FaceId, ...] = ("+X", "-X", "+Y", "-Y", "+Z", "-Z")

# Passage tunnels may pierce along any axis.
TUNNEL_MOUTH_FACES: Tuple[FaceId, ...] = FACES

# Through grooves: mouth on any face; span axis is the in-plane through direction.
GROOVE_MOUTH_FACES: Tuple[FaceId, ...] = FACES

# Corner blind steps: tread on mouth, two exterior edges at a stock vertex.
CORNER_BLIND_STEP_FEATURES: frozenset[str] = frozenset(
    {
        "rectangular_blind_step",
        "triangular_blind_step",
        "circular_blind_step",
    }
)

# Through steps with mouth + exterior breakout (canonical +Z mouth, +X breakout, // Y).
OPEN_THROUGH_STEP_FEATURES: frozenset[str] = frozenset(
    {"slanted_through_step", "two_sided_through_step"}
)

# Through steps that only open on the mouth face (canonical // Y on +Z).
ROTATABLE_THROUGH_STEP_FEATURES: frozenset[str] = frozenset(
    {"rectangular_through_step"}
)

FIXED_CANONICAL_MOUTH_FACES: Tuple[FaceId, ...] = FACES

# Corner blind slots: base mouth on any face, end breakout on a perpendicular face.
CORNER_BLIND_BASE_FACES: Tuple[FaceId, ...] = ("+Z", "-Z", "+X", "-X", "+Y", "-Y")

_FACE_NORMALS: dict[FaceId, Tuple[float, float, float]] = {
    "+X": (1.0, 0.0, 0.0),
    "-X": (-1.0, 0.0, 0.0),
    "+Y": (0.0, 1.0, 0.0),
    "-Y": (0.0, -1.0, 0.0),
    "+Z": (0.0, 0.0, 1.0),
    "-Z": (0.0, 0.0, -1.0),
}

_ADJACENT_END_FACES: dict[FaceId, Tuple[FaceId, ...]] = {
    "+Z": ("+X", "-X", "+Y", "-Y"),
    "-Z": ("+X", "-X", "+Y", "-Y"),
    "+X": ("+Y", "-Y", "+Z", "-Z"),
    "-X": ("+Y", "-Y", "+Z", "-Z"),
    "+Y": ("+X", "-X", "+Z", "-Z"),
    "-Y": ("+X", "-X", "+Z", "-Z"),
}


def face_normal(face: FaceId) -> Tuple[float, float, float]:
    return _FACE_NORMALS[face]


def adjacent_end_faces(base: FaceId) -> Tuple[FaceId, ...]:
    """Perpendicular breakout faces for a corner blind slot with mouth on ``base``."""
    return _ADJACENT_END_FACES[base]


def groove_through_axis(mouth_face: FaceId) -> str:
    """Axis along which a through groove spans the full stock extent."""
    if mouth_face in ("+Y", "-Y"):
        return "X"
    return "Y"


def feature_through_axis(feature_name: str, mouth_face: FaceId) -> str:
    """Through-span axis for a +Z-canonical step or slot on ``mouth_face``."""
    if feature_name == "circular_through_slot":
        if mouth_face in ("+Z", "-Z"):
            return "X"
        if mouth_face in ("+X", "-X"):
            return "Y"
        return "X"
    return groove_through_axis(mouth_face)


def groove_lateral_axis(mouth_face: FaceId, through_axis: str) -> str:
    """In-plane axis (on the mouth face) for groove center positioning."""
    mouth_ax = mouth_face[1]
    if through_axis == mouth_ax:
        raise ValueError(f"through {through_axis} parallel to mouth {mouth_face}")
    for axis in ("X", "Y", "Z"):
        if axis != mouth_ax and axis != through_axis:
            return axis
    raise ValueError(f"no lateral axis for {mouth_face} / {through_axis}")


def fixed_canonical_through_axis(mouth_face: FaceId, feature_name: str = "") -> str:
    """Through-span axis for +Z-authored steps and circular through slots."""
    return feature_through_axis(feature_name, mouth_face)


def pick_adjacent_corner_pair(
    rng: random.Random,
) -> Tuple[FaceId, FaceId]:
    """Random (mouth, end) for a two-face-open corner blind slot."""
    mouth = rng.choice(CORNER_BLIND_BASE_FACES)
    end = rng.choice(adjacent_end_faces(mouth))
    return mouth, end


def pick_corner_triple(rng: random.Random) -> Tuple[FaceId, FaceId, FaceId]:
    """Random (mouth, edge_a, edge_b) for a three-face stock vertex corner."""
    mouth = rng.choice(CORNER_BLIND_BASE_FACES)
    adj = adjacent_end_faces(mouth)
    pairs: list[Tuple[FaceId, FaceId]] = []
    for i, edge_a in enumerate(adj):
        for edge_b in adj[i + 1 :]:
            if edge_a[1] != edge_b[1]:
                pairs.append((edge_a, edge_b))
    edge_a, edge_b = rng.choice(pairs)
    return mouth, edge_a, edge_b


def pick_step_breakout_face(
    mouth: FaceId, through_axis: str, rng: random.Random
) -> FaceId:
    """Exterior breakout face completing the canonical (+Z, //Y, +X) frame."""
    _ = rng
    z_n = face_normal(mouth)
    y_n = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}[
        through_axis
    ]
    x_n = (
        y_n[1] * z_n[2] - y_n[2] * z_n[1],
        y_n[2] * z_n[0] - y_n[0] * z_n[2],
        y_n[0] * z_n[1] - y_n[1] * z_n[0],
    )
    best: FaceId | None = None
    best_dot = -2.0
    for face in ("+X", "-X", "+Y", "-Y", "+Z", "-Z"):
        fn = face_normal(face)
        dot = x_n[0] * fn[0] + x_n[1] * fn[1] + x_n[2] * fn[2]
        if dot > best_dot:
            best_dot = dot
            best = face  # type: ignore[assignment]
    if best is None or best_dot < 0.5:
        raise ValueError(f"no breakout face for {mouth} / {through_axis}")
    return best

# Canonical tools built with mouth flush on +Z (pockets, holes, top slots).
_FACE_ROTATIONS_TOP: dict[FaceId, Tuple[Tuple[str, float], ...]] = {
    "+Z": (),
    "-Z": (("Y", math.pi),),
    "+X": (("Y", math.pi / 2),),
    "-X": (("Y", -math.pi / 2),),
    "+Y": (("X", -math.pi / 2),),
    "-Y": (("X", math.pi / 2),),
}

# Canonical tools built with mouth flush on +Y (v/h circular-end blind slots).
_FACE_ROTATIONS_Y_MOUTH: dict[FaceId, Tuple[Tuple[str, float], ...]] = {
    "+Y": (),
    "-Y": (("X", math.pi),),
    "+Z": (("X", -math.pi / 2),),
    "-Z": (("X", math.pi / 2),),
    "+X": (("Z", -math.pi / 2),),
    "-X": (("Z", math.pi / 2),),
}

# Back-compat alias
_FACE_ROTATIONS = _FACE_ROTATIONS_TOP


def pick_face_and_spin(rng: random.Random) -> Tuple[FaceId, int]:
    """Random outward face (one of :data:`FACES`) and in-plane quarter-turn (0–3)."""
    return rng.choice(FACES), rng.randint(0, 3)


def opening_depth(dims: StockDims, face: FaceId) -> float:
    """Re-export — inward cut depth limit for a given outward face."""
    return sc.opening_depth(dims, face)


def _stock_center(dims: StockDims) -> gp_Pnt:
    return gp_Pnt(dims.dx / 2, dims.dy / 2, dims.dz / 2)


def _axis_dir(tag: str) -> gp_Dir:
    return {
        "X": gp_Dir(1, 0, 0),
        "Y": gp_Dir(0, 1, 0),
        "Z": gp_Dir(0, 0, 1),
    }[tag]


def _rotation_trsf(center: gp_Pnt, axis: str, angle: float) -> gp_Trsf:
    trsf = gp_Trsf()
    trsf.SetRotation(gp_Ax1(center, _axis_dir(axis)), angle)
    return trsf


def compose_placement_trsf(
    dims: StockDims,
    face: FaceId,
    spin: int,
    *,
    opening_face: FaceId = "+Z",
) -> gp_Trsf:
    """Map canonical tool frame onto ``face`` with ``spin`` × 90° in-plane.

    ``opening_face`` is the outward normal of the canonical mouth (+Z top or +Y side).
    """
    center = _stock_center(dims)
    rotations = (
        _FACE_ROTATIONS_TOP if opening_face == "+Z" else _FACE_ROTATIONS_Y_MOUTH
    )
    spin_axis = opening_face[1]  # "+Y" -> "Y", "+Z" -> "Z"
    trsf = gp_Trsf()
    if spin:
        trsf.PreMultiply(_rotation_trsf(center, spin_axis, spin * math.pi / 2))
    for axis, angle in rotations[face]:
        trsf.PreMultiply(_rotation_trsf(center, axis, angle))
    return trsf


def _apply_trsf(shape: TopoDS_Shape, trsf: gp_Trsf) -> TopoDS_Shape:
    op = BRepBuilderAPI_Transform(shape, trsf, True)
    if not op.IsDone():
        raise RuntimeError("BRepBuilderAPI_Transform failed")
    return op.Shape()


def _rotate_shape_about_center(
    shape: TopoDS_Shape, rot: gp_Trsf, center: gp_Pnt
) -> TopoDS_Shape:
    """Apply ``rot`` about ``center`` (not the global origin)."""
    to_origin = gp_Trsf()
    to_origin.SetTranslation(center, gp_Pnt(0.0, 0.0, 0.0))
    from_origin = gp_Trsf()
    from_origin.SetTranslation(gp_Pnt(0.0, 0.0, 0.0), center)
    return _apply_trsf(_apply_trsf(_apply_trsf(shape, to_origin), rot), from_origin)


def translate_shape(shape: TopoDS_Shape, dx: float, dy: float, dz: float) -> TopoDS_Shape:
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Pnt(0, 0, 0), gp_Pnt(dx, dy, dz))
    return _apply_trsf(shape, trsf)


def face_uv_to_world(dims: StockDims, face: FaceId, u: float, v: float) -> gp_Pnt:
    """Map normalized face coordinates (0–1) to a point on the stock surface."""
    if face == "+Z":
        return gp_Pnt(u * dims.dx, v * dims.dy, dims.dz)
    if face == "-Z":
        return gp_Pnt(u * dims.dx, v * dims.dy, 0.0)
    if face == "+Y":
        return gp_Pnt(u * dims.dx, dims.dy, v * dims.dz)
    if face == "-Y":
        return gp_Pnt(u * dims.dx, 0.0, v * dims.dz)
    if face == "+X":
        return gp_Pnt(dims.dx, u * dims.dy, v * dims.dz)
    return gp_Pnt(0.0, u * dims.dy, v * dims.dz)


def face_grid_uv(col: int, row: int, *, cols: int = 2, rows: int = 2) -> Tuple[float, float]:
    """Center of grid cell ``(col, row)`` in normalized face coordinates."""
    return (col + 0.5) / cols, (row + 0.5) / rows


def flush_mouth_on_face(
    shape: TopoDS_Shape,
    dims: StockDims,
    face: FaceId,
    *,
    operation: Literal["cut", "fuse"] = "cut",
) -> TopoDS_Shape:
    """Translate only along ``face`` normal so the mouth sits flush on that face."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(shape)
    tx = ty = tz = 0.0
    if face == "+Z":
        tz = (dims.dz - zmin) if operation == "fuse" else (dims.dz - zmax)
    elif face == "-Z":
        tz = (-zmax) if operation == "fuse" else (-zmin)
    elif face == "+Y":
        ty = (dims.dy - ymin) if operation == "fuse" else (dims.dy - ymax)
    elif face == "-Y":
        ty = (-ymax) if operation == "fuse" else (-ymin)
    elif face == "+X":
        tx = (dims.dx - xmin) if operation == "fuse" else (dims.dx - xmax)
    else:  # "-X"
        tx = (-xmax) if operation == "fuse" else (-xmin)
    return translate_shape(shape, tx, ty, tz)


def recenter_on_opening_face(
    shape: TopoDS_Shape,
    dims: StockDims,
    *,
    opening_face: FaceId = "+Z",
    operation: Literal["cut", "fuse"] = "cut",
) -> TopoDS_Shape:
    """Move a canonical tool so its mouth center sits on the stock center."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(shape)
    cx = (xmin + xmax) / 2.0
    cy = (ymin + ymax) / 2.0
    tx = dims.dx / 2.0 - cx
    ty = dims.dy / 2.0 - cy
    if opening_face == "+Z":
        tz = (dims.dz - zmin) if operation == "fuse" else (dims.dz - zmax)
    elif opening_face == "-Z":
        tz = (-zmax) if operation == "fuse" else (-zmin)
    elif opening_face == "+Y":
        tx = dims.dx / 2.0 - cx
        tz = dims.dz / 2.0 - ((zmin + zmax) / 2.0)
        ty = (dims.dy - ymin) if operation == "fuse" else (dims.dy - ymax)
    elif opening_face == "-Y":
        tx = dims.dx / 2.0 - cx
        tz = dims.dz / 2.0 - ((zmin + zmax) / 2.0)
        ty = (-ymax) if operation == "fuse" else (-ymin)
    elif opening_face == "+X":
        ty = dims.dy / 2.0 - cy
        tz = dims.dz / 2.0 - ((zmin + zmax) / 2.0)
        tx = (dims.dx - xmin) if operation == "fuse" else (dims.dx - xmax)
    else:  # "-X"
        ty = dims.dy / 2.0 - cy
        tz = dims.dz / 2.0 - ((zmin + zmax) / 2.0)
        tx = (-xmax) if operation == "fuse" else (-xmin)
    return translate_shape(shape, tx, ty, tz)


def mirror_shape_about_z_midplane(shape: TopoDS_Shape, dims: StockDims) -> TopoDS_Shape:
    """Reflect a +Z-canonical tool to open on ``-Z`` (same in-plane grid position)."""
    from OCC.Core.gp import gp_Ax2

    trsf = gp_Trsf()
    trsf.SetMirror(
        gp_Ax2(gp_Pnt(dims.dx / 2.0, dims.dy / 2.0, dims.dz / 2.0), gp_Dir(0, 0, 1))
    )
    return _apply_trsf(shape, trsf)


def mirror_shape_about_y_midplane(shape: TopoDS_Shape, dims: StockDims) -> TopoDS_Shape:
    """Reflect a +Y-breakout tool to break out on ``-Y`` (same in-plane position)."""
    from OCC.Core.gp import gp_Ax2

    trsf = gp_Trsf()
    trsf.SetMirror(
        gp_Ax2(gp_Pnt(dims.dx / 2.0, dims.dy / 2.0, dims.dz / 2.0), gp_Dir(0, 1, 0))
    )
    return _apply_trsf(shape, trsf)


def place_end_blind_slot(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    planned_cx: float | None,
    mouth_face: FaceId = "+Z",
    end_face: FaceId = "+Y",
) -> TopoDS_Shape:
    """Place a top-open / end-breakout D-slot keeping BOTH openings flush."""
    return place_corner_blind_slot(
        tool,
        dims,
        mouth_face=mouth_face,
        end_face=end_face,
        planned_cx=planned_cx,
    )


def place_top_open_cut(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    planned_cx: float | None,
    planned_cy: float | None,
    mirror_z: bool,
) -> TopoDS_Shape:
    """Place a +Z-mouth cut (hole, pocket, passfeder) flush on the top/bottom face.

    Keeps the mouth on ±Z and positions the footprint at ``(planned_cx, planned_cy)``
    without rotating in-plane — spin was burying features or opening them on the
    wrong face when combined with :func:`recenter_on_opening_face`.
    """
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(tool)
    cx = (xmin + xmax) / 2.0
    cy = (ymin + ymax) / 2.0
    tx = (planned_cx - cx) if planned_cx is not None else 0.0
    ty = (planned_cy - cy) if planned_cy is not None else 0.0
    tz = dims.dz - zmax  # +Z mouth flush
    placed = translate_shape(tool, tx, ty, tz)
    if mirror_z:
        placed = mirror_shape_about_z_midplane(placed, dims)
    return placed


def place_z_through_groove(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    planned_cx: float | None,
    mirror_z: bool,
    mouth_face: FaceId | None = None,
) -> TopoDS_Shape:
    """Place an open-top groove spanning the full through axis (legacy wrapper)."""
    face: FaceId = mouth_face if mouth_face is not None else ("-Z" if mirror_z else "+Z")
    return place_through_groove(tool, dims, mouth_face=face, planned_cx=planned_cx)


def place_on_stock(
    shape: TopoDS_Shape,
    dims: StockDims,
    rng: random.Random | None,
    *,
    face: FaceId | None = None,
    spin: int | None = None,
    opening_face: FaceId = "+Z",
) -> TopoDS_Shape:
    """Rotate ``shape`` to a random (or fixed) face and in-plane orientation."""
    if face is None or spin is None:
        if rng is None:
            raise ValueError("rng required when face/spin are not fixed")
        face, spin = pick_face_and_spin(rng)
    trsf = compose_placement_trsf(dims, face, spin, opening_face=opening_face)
    return _apply_trsf(shape, trsf)


def place_planned_tool(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    uses_face_placement: bool,
    is_y_through: bool,
    opening_face: FaceId,
    operation: Literal["cut", "fuse"],
    face: FaceId,
    spin: int,
    u: float,
    v: float,
    coaxial_hole: bool = False,
) -> TopoDS_Shape:
    """Transform a canonical tool to its planned pose on the stock.

    This is the SINGLE source of truth for placement. The planner calls it to
    measure the real footprint of a feature, and ``MachiningFeature.apply`` calls
    it (with the same spec) to build the actual cut. Because both paths run the
    exact same transform on a tool built from the same seed, plan == build and
    intersections can never sneak in from a plan/build mismatch.
    """
    if not uses_face_placement or dims.shape != "box":
        return tool
    if is_y_through:
        return place_on_stock(
            tool, dims, None, face=face, spin=spin, opening_face=opening_face
        )
    return place_on_stock_uv(
        tool,
        dims,
        face,
        u,
        v,
        spin=spin,
        opening_face=opening_face,
        operation=operation,
        coaxial_hole=coaxial_hole,
    )


def placed_cut_bbox(
    dims: StockDims,
    face: FaceId,
    u: float,
    v: float,
    *,
    spin: int = 0,
    footprint_u: float,
    footprint_v: float,
    depth: float,
    opening_face: FaceId = "+Z",
) -> tuple[float, float, float, float, float, float]:
    """Axis-aligned bbox after :func:`place_on_stock_uv` (matches build)."""
    from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCC.Core.gp import gp_Pnt

    from .shape_heal import shape_bbox

    tm = sc.top_margin(dims)
    cx = dims.dx / 2.0
    cy = dims.dy / 2.0
    tool = BRepPrimAPI_MakeBox(
        gp_Pnt(cx - footprint_u / 2, cy - footprint_v / 2, dims.dz - depth),
        footprint_u,
        footprint_v,
        depth + tm,
    ).Shape()
    placed = place_on_stock_uv(
        tool,
        dims,
        face,
        u,
        v,
        spin=spin,
        opening_face=opening_face,
        operation="cut",
    )
    return shape_bbox(placed)


def face_grid_uv_index(
    index: int,
    cols: int,
    rows: int,
    *,
    margin: float = 0.05,
) -> Tuple[float, float]:
    """Map linear ``index`` to normalized ``(u, v)`` on a ``cols × rows`` face grid."""
    col = index % cols
    row = index // cols
    u = margin + (col + 0.5) * (1.0 - 2.0 * margin) / cols
    v = margin + (row + 0.5) * (1.0 - 2.0 * margin) / rows
    return u, v


def face_row_uvs(
    count: int,
    *,
    margin: float = 0.08,
    v: float = 0.5,
) -> Tuple[Tuple[float, float], ...]:
    """Evenly spaced slots in a horizontal row (island-gallery style)."""
    if count < 1:
        return ()
    span = 1.0 - 2.0 * margin
    step = span / count
    return tuple((margin + (i + 0.5) * step, v) for i in range(count))


def _canonical_coaxial_hole_anchor(
    shape: TopoDS_Shape,
    *,
    opening_face: FaceId = "+Z",
) -> Tuple[float, float, float]:
    """Axis point on the canonical mouth plane for a coaxial +Z hole tool."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(shape)
    cx = (xmin + xmax) / 2.0
    cy = (ymin + ymax) / 2.0
    if opening_face == "+Z":
        mouth_z = zmax
    elif opening_face == "-Z":
        mouth_z = zmin
    elif opening_face == "+Y":
        mouth_z = ymax
    elif opening_face == "-Y":
        mouth_z = ymin
    elif opening_face == "+X":
        mouth_z = xmax
    else:
        mouth_z = xmin
    return cx, cy, mouth_z


def _place_coaxial_hole_uv(
    shape: TopoDS_Shape,
    dims: StockDims,
    face: FaceId,
    u: float,
    v: float,
    *,
    spin: int = 0,
    opening_face: FaceId = "+Z",
    operation: Literal["cut", "fuse"] = "cut",
) -> TopoDS_Shape:
    """Place a coaxial hole by anchoring the mouth-axis, not the full tool bbox."""
    ax, ay, mouth_z = _canonical_coaxial_hole_anchor(shape, opening_face=opening_face)
    trsf = compose_placement_trsf(dims, face, spin, opening_face=opening_face)
    rotated = _apply_trsf(shape, trsf)
    mouth_pt = gp_Pnt(ax, ay, mouth_z).Transformed(trsf)

    center = face_uv_to_world(dims, face, 0.5, 0.5)
    aligned = translate_shape(
        rotated,
        center.X() - mouth_pt.X(),
        center.Y() - mouth_pt.Y(),
        center.Z() - mouth_pt.Z(),
    )
    flushed = flush_mouth_on_face(aligned, dims, face, operation=operation)
    target = face_uv_to_world(dims, face, u, v)
    origin = face_uv_to_world(dims, face, 0.5, 0.5)
    return translate_shape(
        flushed,
        target.X() - origin.X(),
        target.Y() - origin.Y(),
        target.Z() - origin.Z(),
    )


def place_on_stock_uv(
    shape: TopoDS_Shape,
    dims: StockDims,
    face: FaceId,
    u: float,
    v: float,
    *,
    spin: int = 0,
    opening_face: FaceId = "+Z",
    operation: Literal["cut", "fuse"] = "cut",
    coaxial_hole: bool = False,
) -> TopoDS_Shape:
    """Place a canonical tool at ``(u, v)`` on ``face`` with its mouth flush outside.

  Rotate first, then flush the mouth on ``face``, then slide in-plane to ``(u, v)``.
  Recentering before rotation buries lateral placements (~dz/2 inside the stock).
    """
    if coaxial_hole:
        return _place_coaxial_hole_uv(
            shape,
            dims,
            face,
            u,
            v,
            spin=spin,
            opening_face=opening_face,
            operation=operation,
        )
    rotated = place_on_stock(
        shape, dims, None, face=face, spin=spin, opening_face=opening_face
    )
    flush = recenter_on_opening_face(
        rotated, dims, opening_face=face, operation=operation
    )
    target = face_uv_to_world(dims, face, u, v)
    origin = face_uv_to_world(dims, face, 0.5, 0.5)
    return translate_shape(
        flush,
        target.X() - origin.X(),
        target.Y() - origin.Y(),
        target.Z() - origin.Z(),
    )


def compose_placement_trsf_about_origin(
    face: FaceId,
    spin: int,
    *,
    opening_face: FaceId = "+Z",
) -> gp_Trsf:
    """Like :func:`compose_placement_trsf` but rotation about the stock origin."""
    rotations = (
        _FACE_ROTATIONS_TOP if opening_face == "+Z" else _FACE_ROTATIONS_Y_MOUTH
    )
    spin_axis = opening_face[1]
    trsf = gp_Trsf()
    if spin:
        trsf.PreMultiply(_rotation_trsf(gp_Pnt(0, 0, 0), spin_axis, spin * math.pi / 2))
    for axis, angle in rotations[face]:
        trsf.PreMultiply(_rotation_trsf(gp_Pnt(0, 0, 0), axis, angle))
    return trsf


def canonical_groove_axes(feature_name: str) -> Tuple[str, str]:
    """Return (through, lateral) canonical axis letters for a groove tool."""
    if feature_name == "circular_through_slot":
        return "X", "Y"
    return "Y", "X"


def rotation_trsf_canonical_oriented_groove(
    mouth: FaceId,
    through_axis: str,
    lateral_axis: str,
    *,
    canon_through: str,
    canon_lateral: str,
) -> gp_Trsf:
    """Rigid map of canonical groove frame (+Z mouth) onto ``mouth`` / through / lateral."""
    axis_vec = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}
    z_new = face_normal(mouth)
    y_new = axis_vec[through_axis]
    x_new = axis_vec[lateral_axis]
    for a, b in ((x_new, y_new), (y_new, z_new), (z_new, x_new)):
        dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
        if abs(dot) > 0.15:
            raise ValueError(
                f"groove frame not orthogonal: {mouth}/{through_axis}/{lateral_axis}"
            )
    images: dict[str, Tuple[float, float, float]] = {}
    images[canon_through] = y_new
    images[canon_lateral] = x_new
    images["Z"] = z_new
    ix, iy, iz = images["X"], images["Y"], images["Z"]
    trsf = gp_Trsf()
    trsf.SetValues(
        ix[0], iy[0], iz[0], 0.0,
        ix[1], iy[1], iz[1], 0.0,
        ix[2], iy[2], iz[2], 0.0,
    )
    return trsf


def rotation_trsf_canonical_groove(mouth: FaceId, through_axis: str) -> gp_Trsf:
    """Map canonical +Z mouth / +Y through / +X width to ``(mouth, through_axis)``."""
    lateral = groove_lateral_axis(mouth, through_axis)
    return rotation_trsf_canonical_oriented_groove(
        mouth,
        through_axis,
        lateral,
        canon_through="Y",
        canon_lateral="X",
    )


def tunnel_through_axis(mouth_face: FaceId) -> str:
    """Tunnel pierces along the outward normal of ``mouth_face``."""
    return mouth_face[1]


def passage_canonical_stock_axes(mouth_face: FaceId) -> Tuple[int, int]:
    """Stock axis indices (0=X, 1=Y, 2=Z) aligned with canonical passage cx / cz."""
    axis = mouth_face[1]
    if axis == "Y":
        return 0, 2
    if axis == "Z":
        return 0, 1
    return 1, 2


def rotation_trsf_canonical_tunnel(mouth: FaceId) -> gp_Trsf:
    """Map canonical +Y-mouth / +Y-tunnel passage to ``mouth`` (about origin)."""
    y_new = face_normal(mouth)
    axis = mouth[1]
    if axis == "X":
        x_pref, z_pref = (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    elif axis == "Y":
        x_pref, z_pref = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
    else:
        x_pref, z_pref = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
    x_new = (
        y_new[1] * z_pref[2] - y_new[2] * z_pref[1],
        y_new[2] * z_pref[0] - y_new[0] * z_pref[2],
        y_new[0] * z_pref[1] - y_new[1] * z_pref[0],
    )
    x_len = math.sqrt(x_new[0] ** 2 + x_new[1] ** 2 + x_new[2] ** 2)
    if x_len < 1e-9:
        x_new = x_pref
    else:
        x_new = (x_new[0] / x_len, x_new[1] / x_len, x_new[2] / x_len)
    z_new = (
        x_new[1] * y_new[2] - x_new[2] * y_new[1],
        x_new[2] * y_new[0] - x_new[0] * y_new[2],
        x_new[0] * y_new[1] - x_new[1] * y_new[0],
    )
    trsf = gp_Trsf()
    trsf.SetValues(
        x_new[0], y_new[0], z_new[0], 0.0,
        x_new[1], y_new[1], z_new[1], 0.0,
        x_new[2], y_new[2], z_new[2], 0.0,
    )
    return trsf


def place_passage(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    mouth_face: FaceId,
) -> TopoDS_Shape:
    """Place a +Y-canonical through passage; tunnel spans the full stock on ``mouth_face``."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(tool)
    canonical = translate_shape(tool, 0.0, dims.dy - ymax, 0.0)
    through_axis = tunnel_through_axis(mouth_face)
    if mouth_face == "+Y":
        aligned = _align_through_span(canonical, dims, through_axis)
        return _nudge_groove_inside_stock(aligned, dims, mouth_face, through_axis)
    rotated = _apply_trsf(canonical, rotation_trsf_canonical_tunnel(mouth_face))
    flushed = _flush_open_faces(rotated, dims, {mouth_face})
    aligned = _align_through_span(flushed, dims, through_axis)
    return _nudge_groove_inside_stock(aligned, dims, mouth_face, through_axis)


def rotation_trsf_canonical_corner(mouth: FaceId, end: FaceId) -> gp_Trsf:
    """Rigid rotation (about origin) mapping canonical +Z mouth / +Y end to ``(mouth, end)``."""
    z_new = face_normal(mouth)
    y_new = face_normal(end)
    dot = z_new[0] * y_new[0] + z_new[1] * y_new[1] + z_new[2] * y_new[2]
    if abs(dot) > 0.15:
        raise ValueError(f"corner blind faces not perpendicular: {mouth} / {end}")

    x_new = (
        y_new[1] * z_new[2] - y_new[2] * z_new[1],
        y_new[2] * z_new[0] - y_new[0] * z_new[2],
        y_new[0] * z_new[1] - y_new[1] * z_new[0],
    )
    x_len = math.sqrt(x_new[0] ** 2 + x_new[1] ** 2 + x_new[2] ** 2)
    if x_len < 1e-9:
        raise ValueError(f"degenerate corner rotation for {mouth}/{end}")
    x_new = (x_new[0] / x_len, x_new[1] / x_len, x_new[2] / x_len)

    trsf = gp_Trsf()
    trsf.SetValues(
        x_new[0], y_new[0], z_new[0], 0.0,
        x_new[1], y_new[1], z_new[1], 0.0,
        x_new[2], y_new[2], z_new[2], 0.0,
    )
    return trsf


def rotation_trsf_canonical_vertex(
    mouth: FaceId, edge_a: FaceId, edge_b: FaceId
) -> gp_Trsf:
    """Map canonical +Z mouth / +X / +Y stock vertex to ``(mouth, edge_a, edge_b)``."""
    z_new = face_normal(mouth)
    x_new = face_normal(edge_a)
    y_new = face_normal(edge_b)
    for a, b in ((x_new, y_new), (y_new, z_new), (z_new, x_new)):
        dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
        if abs(dot) > 0.15:
            raise ValueError(
                f"corner step faces not orthogonal: {mouth}/{edge_a}/{edge_b}"
            )
    trsf = gp_Trsf()
    trsf.SetValues(
        x_new[0], y_new[0], z_new[0], 0.0,
        x_new[1], y_new[1], z_new[1], 0.0,
        x_new[2], y_new[2], z_new[2], 0.0,
    )
    return trsf


def rotation_trsf_canonical_step_open(
    mouth: FaceId, through_axis: str, breakout: FaceId
) -> gp_Trsf:
    """Map canonical +Z mouth / +Y through / +X breakout to the target orientation."""
    axis_vec = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}
    z_new = face_normal(mouth)
    y_new = axis_vec[through_axis]
    x_new = face_normal(breakout)
    for a, b in ((x_new, y_new), (y_new, z_new), (z_new, x_new)):
        dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
        if abs(dot) > 0.15:
            raise ValueError(
                f"open step faces not orthogonal: {mouth}/{through_axis}/{breakout}"
            )
    trsf = gp_Trsf()
    trsf.SetValues(
        x_new[0], y_new[0], z_new[0], 0.0,
        x_new[1], y_new[1], z_new[1], 0.0,
        x_new[2], y_new[2], z_new[2], 0.0,
    )
    return trsf


def _nudge_groove_inside_stock(
    shape: TopoDS_Shape,
    dims: StockDims,
    mouth_face: FaceId,
    through_axis: str,
) -> TopoDS_Shape:
    """After rotation, shift so the groove sits inside the stock (except open mouth)."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(shape)
    cl = sc.clearance(dims)
    tx = ty = tz = 0.0
    through_idx = {"X": 0, "Y": 1, "Z": 2}[through_axis]
    mouth_idx = {"X": 0, "Y": 1, "Z": 2}[mouth_face[1]]
    mouth_sign = mouth_face[0]
    bounds = [(xmin, xmax), (ymin, ymax), (zmin, zmax)]
    extents = (dims.dx, dims.dy, dims.dz)

    for axis in range(3):
        lo, hi = bounds[axis]
        if axis == through_idx:
            if lo < -0.5:
                shift = -lo
            elif hi > extents[axis] + 0.5:
                shift = extents[axis] - hi
            else:
                shift = 0.0
        elif axis == mouth_idx:
            if mouth_sign == "+":
                shift = 0.0
            else:
                if lo < -0.5:
                    shift = -lo
                elif hi > extents[axis] + 0.5:
                    shift = extents[axis] - hi
                else:
                    shift = 0.0
        else:
            if lo < cl:
                shift = cl - lo
            elif hi > extents[axis] - cl:
                shift = (extents[axis] - cl) - hi
            else:
                shift = 0.0
        if axis == 0:
            tx += shift
        elif axis == 1:
            ty += shift
        else:
            tz += shift
    return translate_shape(shape, tx, ty, tz)


def _nudge_open_step_inside_stock(
    shape: TopoDS_Shape,
    dims: StockDims,
    mouth_face: FaceId,
    breakout_face: FaceId,
    through_axis: str,
) -> TopoDS_Shape:
    """Keep lateral walls inside; never bury open mouth / breakout / through ends."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(shape)
    cl = sc.clearance(dims)
    tol = max(0.5, cl)
    through_idx = {"X": 0, "Y": 1, "Z": 2}[through_axis]
    axis_index = {"X": 0, "Y": 1, "Z": 2}
    open_axes: dict[int, str] = {}
    for face in (mouth_face, breakout_face):
        open_axes[axis_index[face[1]]] = face[0]
    bounds = [(xmin, xmax), (ymin, ymax), (zmin, zmax)]
    extents = (dims.dx, dims.dy, dims.dz)
    tx = ty = tz = 0.0
    for axis in range(3):
        lo, hi = bounds[axis]
        if axis == through_idx:
            if lo < -tol:
                shift = -lo
            elif hi > extents[axis] + tol:
                shift = extents[axis] - hi
            else:
                shift = 0.0
        else:
            sign = open_axes.get(axis)
            if sign == "+":
                if abs(hi - extents[axis]) > tol:
                    shift = extents[axis] - hi
                elif lo < cl - tol:
                    shift = cl - lo
                else:
                    shift = 0.0
            elif sign == "-":
                if abs(lo) > tol:
                    shift = -lo
                elif hi > extents[axis] - cl + tol:
                    shift = (extents[axis] - cl) - hi
                else:
                    shift = 0.0
            else:
                if lo < cl - tol:
                    shift = cl - lo
                elif hi > extents[axis] - cl + tol:
                    shift = (extents[axis] - cl) - hi
                else:
                    shift = 0.0
        if axis == 0:
            tx += shift
        elif axis == 1:
            ty += shift
        else:
            tz += shift
    return translate_shape(shape, tx, ty, tz)


def _flush_open_faces(
    shape: TopoDS_Shape,
    dims: StockDims,
    open_faces: set[FaceId],
) -> TopoDS_Shape:
    """Translate so each listed face is flush with the matching stock exterior."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(shape)
    tx = ty = tz = 0.0
    if "+X" in open_faces:
        tx = dims.dx - xmax
    elif "-X" in open_faces:
        tx = -xmin
    if "+Y" in open_faces:
        ty = dims.dy - ymax
    elif "-Y" in open_faces:
        ty = -ymin
    if "+Z" in open_faces:
        tz = dims.dz - zmax
    elif "-Z" in open_faces:
        tz = -zmin
    return translate_shape(shape, tx, ty, tz)


def _align_through_span(
    shape: TopoDS_Shape,
    dims: StockDims,
    through_axis: str,
) -> TopoDS_Shape:
    """Shift so the groove spans ``0 .. extent`` along ``through_axis``."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(shape)
    if through_axis == "X":
        return translate_shape(shape, -xmin, 0.0, 0.0)
    if through_axis == "Y":
        return translate_shape(shape, 0.0, -ymin, 0.0)
    return translate_shape(shape, 0.0, 0.0, -zmin)


def place_canonical_on_face(
    tool: TopoDS_Shape,
    dims: StockDims,
    face: FaceId,
    *,
    opening_face: FaceId = "+Z",
) -> TopoDS_Shape:
    """Rotate a +Z-canonical tool so its mouth lies on ``face`` (about origin)."""
    if face == opening_face:
        return tool
    trsf = compose_placement_trsf_about_origin(face, 0, opening_face=opening_face)
    return _apply_trsf(tool, trsf)


def place_fixed_canonical_cut(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    mouth_face: FaceId,
    feature_name: str = "",
) -> TopoDS_Shape:
    """Place a +Z-authored through step (canonical through // Y on +Z mouth)."""
    from .shape_heal import shape_bbox

    through_axis = feature_through_axis(feature_name, mouth_face)
    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(tool)
    canonical = translate_shape(tool, 0.0, -ymin, dims.dz - zmax)
    if mouth_face == "+Z":
        return _align_through_span(canonical, dims, through_axis)
    rotated = _apply_trsf(
        canonical, rotation_trsf_canonical_groove(mouth_face, through_axis)
    )
    flushed = _flush_open_faces(rotated, dims, {mouth_face})
    aligned = _align_through_span(flushed, dims, through_axis)
    return _nudge_groove_inside_stock(aligned, dims, mouth_face, through_axis)


def place_corner_blind_step(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    mouth_face: FaceId,
    edge_a: FaceId,
    edge_b: FaceId,
) -> TopoDS_Shape:
    """Place a corner blind step (canonical vertex +Z / +X / +Y)."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(tool)
    canonical = translate_shape(
        tool, dims.dx - xmax, dims.dy - ymax, dims.dz - zmax
    )
    if mouth_face == "+Z" and edge_a == "+X" and edge_b == "+Y":
        return canonical
    rotated = _apply_trsf(
        canonical, rotation_trsf_canonical_vertex(mouth_face, edge_a, edge_b)
    )
    return _flush_open_faces(rotated, dims, {mouth_face, edge_a, edge_b})


def place_open_through_step(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    mouth_face: FaceId,
    through_axis: str,
    breakout_face: FaceId,
) -> TopoDS_Shape:
    """Place slanted / two-sided through step: mouth + breakout + full through span."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(tool)
    canonical = translate_shape(tool, 0.0, -ymin, dims.dz - zmax)
    if mouth_face == "+Z" and through_axis == "Y" and breakout_face == "+X":
        flushed = _flush_open_faces(canonical, dims, {"+Z", "+X"})
        aligned = _align_through_span(flushed, dims, through_axis)
        return _nudge_open_step_inside_stock(
            aligned, dims, "+Z", "+X", through_axis
        )
    center = _stock_center(dims)
    rotated = _rotate_shape_about_center(
        canonical,
        rotation_trsf_canonical_step_open(mouth_face, through_axis, breakout_face),
        center,
    )
    flushed = _flush_open_faces(rotated, dims, {mouth_face, breakout_face})
    aligned = _align_through_span(flushed, dims, through_axis)
    return _nudge_open_step_inside_stock(
        aligned, dims, mouth_face, breakout_face, through_axis
    )


def _canonical_groove_prep(
    tool: TopoDS_Shape,
    dims: StockDims,
    through_axis: str,
    lateral_axis: str,
    planned_lateral: float | None,
) -> TopoDS_Shape:
    """Flush +Z mouth and position a +Z-canonical groove before rotation."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(tool)
    tx = ty = 0.0
    tz = dims.dz - zmax
    if through_axis == "Y":
        ty = -ymin
        if lateral_axis == "X":
            cx = (xmin + xmax) / 2.0
            tx = (planned_lateral - cx) if planned_lateral is not None else 0.0
    elif through_axis == "X":
        tx = -xmin
        if lateral_axis == "Y":
            cy = (ymin + ymax) / 2.0
            ty += (planned_lateral - cy) if planned_lateral is not None else 0.0
        elif lateral_axis == "Z":
            cz = (zmin + zmax) / 2.0
            tz += (planned_lateral - cz) if planned_lateral is not None else 0.0
    elif through_axis == "Z":
        tz += -zmin
        if lateral_axis == "X":
            cx = (xmin + xmax) / 2.0
            tx = (planned_lateral - cx) if planned_lateral is not None else 0.0
        elif lateral_axis == "Y":
            cy = (ymin + ymax) / 2.0
            ty = (planned_lateral - cy) if planned_lateral is not None else 0.0
    return translate_shape(tool, tx, ty, tz)


def place_through_groove(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    mouth_face: FaceId,
    planned_cx: float | None = None,
    planned_cy: float | None = None,
    planned_cz: float | None = None,
    feature_name: str = "",
) -> TopoDS_Shape:
    """Place an open groove with mouth on ``mouth_face`` spanning the full through axis."""
    through_axis = (
        feature_through_axis(feature_name, mouth_face)
        if feature_name
        else groove_through_axis(mouth_face)
    )
    lateral_axis = groove_lateral_axis(mouth_face, through_axis)
    lateral_pos = {
        "X": planned_cx,
        "Y": planned_cy,
        "Z": planned_cz,
    }[lateral_axis]
    canonical = _canonical_groove_prep(
        tool, dims, through_axis, lateral_axis, lateral_pos
    )
    if mouth_face == "+Z":
        aligned = _align_through_span(canonical, dims, through_axis)
        return aligned
    canon_through, canon_lateral = canonical_groove_axes(feature_name)
    rotated = _apply_trsf(
        canonical,
        rotation_trsf_canonical_oriented_groove(
            mouth_face,
            through_axis,
            lateral_axis,
            canon_through=canon_through,
            canon_lateral=canon_lateral,
        ),
    )
    flushed = _flush_open_faces(rotated, dims, {mouth_face})
    aligned = _align_through_span(flushed, dims, through_axis)
    return _nudge_groove_inside_stock(aligned, dims, mouth_face, through_axis)


def place_corner_blind_slot(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    mouth_face: FaceId,
    end_face: FaceId,
    planned_cx: float | None,
) -> TopoDS_Shape:
    """Place a two-face-open blind slot (canonical +Z mouth, +Y end breakout)."""
    from .shape_heal import shape_bbox

    xmin, ymin, zmin, xmax, ymax, zmax = shape_bbox(tool)
    cx = (xmin + xmax) / 2.0
    tx = (planned_cx - cx) if planned_cx is not None else 0.0
    canonical = translate_shape(tool, tx, dims.dy - ymax, dims.dz - zmax)
    if mouth_face == "+Z" and end_face == "+Y":
        return canonical
    rotated = _apply_trsf(canonical, rotation_trsf_canonical_corner(mouth_face, end_face))
    return _flush_open_faces(rotated, dims, {mouth_face, end_face})


def place_rectangular_blind_slot(
    tool: TopoDS_Shape,
    dims: StockDims,
    *,
    planned_cx: float | None,
    mouth_face: FaceId = "+Z",
    end_face: FaceId = "+Y",
) -> TopoDS_Shape:
    """Place open blind slot keeping BOTH mouths flush (not a closed pocket)."""
    return place_corner_blind_slot(
        tool,
        dims,
        mouth_face=mouth_face,
        end_face=end_face,
        planned_cx=planned_cx,
    )


@dataclass(frozen=True)
class PocketFrame:
    """Pocket floor rectangle in tangent coords + 3D floor anchor for islands."""

    u0: float
    v0: float
    span_u: float
    span_v: float
    floor_x: float
    floor_y: float
    floor_z: float
    extrude_face: FaceId
    depth: float


def pocket_frame_from_placed_bbox(
    bbox: tuple[float, float, float, float, float, float],
    mouth_face: FaceId,
) -> PocketFrame:
    """Floor footprint and extrude axis from a placed pocket tool bbox."""
    xmin, ymin, zmin, xmax, ymax, zmax = bbox
    cx = (xmin + xmax) / 2.0
    cy = (ymin + ymax) / 2.0
    cz = (zmin + zmax) / 2.0
    depth = pocket_depth_from_bbox(bbox, mouth_face)
    if mouth_face == "+Z":
        return PocketFrame(xmin, ymin, xmax - xmin, ymax - ymin, cx, cy, zmin, "+Z", depth)
    if mouth_face == "-Z":
        return PocketFrame(xmin, ymin, xmax - xmin, ymax - ymin, cx, cy, zmax, "-Z", depth)
    if mouth_face == "+X":
        return PocketFrame(ymin, zmin, ymax - ymin, zmax - zmin, xmin, cy, cz, "+X", depth)
    if mouth_face == "-X":
        return PocketFrame(ymin, zmin, ymax - ymin, zmax - zmin, xmax, cy, cz, "-X", depth)
    if mouth_face == "+Y":
        return PocketFrame(xmin, zmin, xmax - xmin, zmax - zmin, cx, ymin, cz, "+Y", depth)
    return PocketFrame(xmin, zmin, xmax - xmin, zmax - zmin, cx, ymax, cz, "-Y", depth)


def pocket_depth_from_bbox(
    bbox: tuple[float, float, float, float, float, float], mouth_face: FaceId
) -> float:
    """Cut depth = tool extent along the mouth axis."""
    xmin, ymin, zmin, xmax, ymax, zmax = bbox
    if mouth_face in ("+Z", "-Z"):
        return zmax - zmin
    if mouth_face in ("+X", "-X"):
        return xmax - xmin
    return ymax - ymin


def place_on_stock_grid(
    shape: TopoDS_Shape,
    dims: StockDims,
    face: FaceId,
    col: int,
    row: int,
    *,
    spin: int = 0,
    opening_face: FaceId = "+Z",
    operation: Literal["cut", "fuse"] = "cut",
    cols: int = 2,
    rows: int = 2,
) -> TopoDS_Shape:
    """Place a recentered canonical tool on a face grid cell."""
    if face == "-Z" and opening_face == "+Z":
        placed = place_on_stock_grid(
            shape,
            dims,
            "+Z",
            col,
            row,
            spin=spin,
            opening_face=opening_face,
            operation=operation,
            cols=cols,
            rows=rows,
        )
        return mirror_shape_about_z_midplane(placed, dims)

    u, v = face_grid_uv(col, row, cols=cols, rows=rows)
    return place_on_stock_uv(
        shape,
        dims,
        face,
        u,
        v,
        spin=spin,
        opening_face=opening_face,
        operation=operation,
    )
