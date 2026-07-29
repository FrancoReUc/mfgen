"""Closed 2D wire profiles for extruded tool solids (stadium, arc corners, …)."""

from __future__ import annotations

import math
from typing import List, Tuple

from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeWire,
)
from OCC.Core.GC import GC_MakeArcOfCircle, GC_MakeSegment
from OCC.Core.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt, gp_Vec
from OCC.Core.TopoDS import TopoDS_Shape, TopoDS_Wire

from .stock import StockDims

CLEARANCE = 1.5
TOP_MARGIN = 1.0


def _pnt(x: float, y: float, z: float) -> gp_Pnt:
    return gp_Pnt(x, y, z)


def _wire_from_edges(edges) -> TopoDS_Wire:
    wire_maker = BRepBuilderAPI_MakeWire()
    for edge in edges:
        wire_maker.Add(edge)
    if not wire_maker.IsDone():
        raise RuntimeError("Failed to build profile wire")
    return wire_maker.Wire()


def _edge_segment(p1: gp_Pnt, p2: gp_Pnt):
    maker = GC_MakeSegment(p1, p2)
    if not maker.IsDone():
        raise RuntimeError("Segment failed")
    return BRepBuilderAPI_MakeEdge(maker.Value()).Edge()


def _edge_arc_three_points(p1: gp_Pnt, pm: gp_Pnt, p2: gp_Pnt):
    maker = GC_MakeArcOfCircle(p1, pm, p2)
    if not maker.IsDone():
        raise RuntimeError("Three-point arc failed")
    return BRepBuilderAPI_MakeEdge(maker.Value()).Edge()


def _edge_arc(center: gp_Pnt, normal: gp_Dir, radius: float, p_start: gp_Pnt, p_end: gp_Pnt):
    circ = gp_Circ(gp_Ax2(center, normal), radius)
    maker = GC_MakeArcOfCircle(circ, p_start, p_end, True)
    if not maker.IsDone():
        raise RuntimeError("Arc failed")
    return BRepBuilderAPI_MakeEdge(maker.Value()).Edge()


def stadium_wire_xy(
    cx: float,
    cy: float,
    length_x: float,
    width_y: float,
    z: float,
) -> TopoDS_Wire:
    """Racetrack in XY: straight sides along X, semicircular caps at ±X."""
    x0 = cx - length_x / 2.0
    y0 = cy - width_y / 2.0
    return passfeder_form_a_wire_long_x(x0, y0, length_x, width_y, z)


def passfeder_form_a_wire_long_x(
    x0: float,
    y0: float,
    length_l: float,
    width_b: float,
    z: float,
) -> TopoDS_Wire:
    """DIN Form A profile (long // X): both ends are full semicircles, r = b/2.

    ``length_l`` is the total tip-to-tip span (includes both caps).  This is a
    true stadium outline extruded in Z — not a rectangle with edge fillets.
    """
    if length_l < width_b - 1e-6:
        raise ValueError(f"passfeder Form A: L={length_l} must be >= b={width_b}")

    radius = width_b / 2.0
    cy = y0 + radius
    y_lo = y0
    y_hi = y0 + width_b
    x_cl = x0 + radius
    x_cr = x0 + length_l - radius
    normal = gp_Dir(0, 0, 1)
    c_left = _pnt(x_cl, cy, z)
    c_right = _pnt(x_cr, cy, z)

    p_bl = _pnt(x_cl, y_lo, z)
    p_br = _pnt(x_cr, y_lo, z)
    p_tl = _pnt(x_cl, y_hi, z)
    p_tr = _pnt(x_cr, y_hi, z)

    edges = [
        _edge_segment(p_bl, p_br),
        _edge_arc(c_right, normal, radius, p_br, p_tr),
        _edge_segment(p_tr, p_tl),
        _edge_arc(c_left, normal, radius, p_tl, p_bl),
    ]
    return _wire_from_edges(edges)


def passfeder_form_b_wire_long_x(
    x0: float,
    y0: float,
    length_l: float,
    width_b: float,
    z: float,
) -> TopoDS_Wire:
    """DIN Form B profile (long // X): rectangular, square ends."""
    x1 = x0 + length_l
    y1 = y0 + width_b
    p_bl = _pnt(x0, y0, z)
    p_br = _pnt(x1, y0, z)
    p_tr = _pnt(x1, y1, z)
    p_tl = _pnt(x0, y1, z)
    edges = [
        _edge_segment(p_bl, p_br),
        _edge_segment(p_br, p_tr),
        _edge_segment(p_tr, p_tl),
        _edge_segment(p_tl, p_bl),
    ]
    return _wire_from_edges(edges)


def d_shape_wire_xy(
    cx: float,
    cy: float,
    width_x: float,
    depth_y: float,
    z: float,
    arc_at_positive_y: bool = True,
) -> TopoDS_Wire:
    """Flat segment + semicircular cap (MFCAD circular_through_slot style)."""
    radius = min(width_x / 2, depth_y)
    half_w = width_x / 2
    if radius < half_w:
        x1 = cx - half_w + radius
        x2 = cx + half_w - radius
    else:
        x1 = cx - half_w
        x2 = cx + half_w
    normal = gp_Dir(0, 0, 1 if arc_at_positive_y else -1)

    p1 = _pnt(x1, cy, z)
    p2 = _pnt(x2, cy, z)
    if arc_at_positive_y:
        p_arc_start = p2
        p_arc_end = p1
        c = _pnt(cx, cy + radius, z)
    else:
        p_arc_start = p1
        p_arc_end = p2
        c = _pnt(cx, cy - radius, z)

    edges = [
        _edge_segment(p1, p2),
        _edge_arc(c, normal, radius, p_arc_start, p_arc_end),
    ]
    return _wire_from_edges(edges)


PASSFEDER_MIN_ASPECT = 2.5


def passfeder_form_c_wire_long_x(
    x0: float,
    y0: float,
    length_l: float,
    width_b: float,
    z: float,
) -> TopoDS_Wire:
    """Form A/B profile (long // X): full semicircle r = b/2 at -X, square end at +X."""
    if length_l < width_b / 2.0 - 1e-6:
        raise ValueError(f"passfeder Form A/B: L={length_l} too short for b={width_b}")

    radius = width_b / 2.0
    cy = y0 + radius
    y_lo = y0
    y_hi = y0 + width_b
    x_flat = x0 + length_l
    x_join = x0 + radius
    normal = gp_Dir(0, 0, 1)
    c_round = _pnt(x_join, cy, z)

    p_br = _pnt(x_flat, y_lo, z)
    p_tr = _pnt(x_flat, y_hi, z)
    p_tl = _pnt(x_join, y_hi, z)
    p_bl = _pnt(x_join, y_lo, z)

    edges = [
        _edge_segment(p_br, p_tr),
        _edge_segment(p_tr, p_tl),
        _edge_arc(c_round, normal, radius, p_tl, p_bl),
        _edge_segment(p_bl, p_br),
    ]
    return _wire_from_edges(edges)


def passfeder_form_c_wire_xy(
    x0: float,
    y0: float,
    length_y: float,
    width_x: float,
    z: float,
) -> TopoDS_Wire:
    """DIN Form C closed keyseat: semicircular cap at -Y, flat square cap at +Y."""
    radius = width_x / 2.0
    x1 = x0
    x2 = x0 + width_x
    cx = x0 + radius
    y_bottom = y0
    y_top = y0 + length_y
    normal = gp_Dir(0, 0, 1)

    p_tl = _pnt(x1, y_top, z)
    p_tr = _pnt(x2, y_top, z)
    p_bl = _pnt(x1, y_bottom + radius, z)
    p_br = _pnt(x2, y_bottom + radius, z)
    p_mid = _pnt(cx, y_bottom, z)

    edges = [
        _edge_segment(p_tl, p_tr),
        _edge_segment(p_tr, p_br),
        _edge_arc_three_points(p_br, p_mid, p_bl),
        _edge_segment(p_bl, p_tl),
    ]
    return _wire_from_edges(edges)


def stadium_wire_long_y(
    cx: float,
    cy: float,
    length_y: float,
    width_x: float,
    z: float,
) -> TopoDS_Wire:
    """Racetrack in XY: straight sides along Y, semicircular caps at ±Y."""
    radius = width_x / 2.0
    straight = max(length_y - width_x, 0.05)
    y_bottom = cy - straight / 2.0
    y_top = cy + straight / 2.0
    x_left = cx - radius
    x_right = cx + radius
    normal = gp_Dir(0, 0, 1)

    c_bottom = _pnt(cx, y_bottom, z)
    c_top = _pnt(cx, y_top, z)
    p_lb = _pnt(x_left, y_bottom, z)
    p_rb = _pnt(x_right, y_bottom, z)
    p_lt = _pnt(x_left, y_top, z)
    p_rt = _pnt(x_right, y_top, z)

    edges = [
        _edge_segment(p_lb, p_lt),
        _edge_arc(c_top, normal, radius, p_lt, p_rt),
        _edge_segment(p_rt, p_rb),
        _edge_arc(c_bottom, normal, radius, p_rb, p_lb),
    ]
    return _wire_from_edges(edges)


def passfeder_nut_half_y_open(
    x0: float,
    y_back: float,
    length_long: float,
    width_short: float,
    long_axis: str,
    y_open: float,
    z: float,
) -> TopoDS_Wire:
    """Half of a racetrack (Passfedernut) profile, mouth flush on +Y.

    MFCAD++ semantics (both are open blind slots on the +Y stock face):
    - ``long_axis='y'`` (v_circular_end_blind_slot): stadium elongated in Y,
      bisected through the long side → D-slot with one semicircular back.
    - ``long_axis='x'`` (h_circular_end_blind_slot): stadium elongated in X,
      bisected through the short (Y) side → flat back with two semicircular
      corners (left/right caps of the full racetrack).
    """
    if width_short < 0.1 or length_long < width_short * PASSFEDER_MIN_ASPECT:
        raise ValueError("passfeder_nut_half: length_long must exceed width_short")

    if long_axis == "y":
        return _passfeder_half_long_y(x0, y_back, length_long, width_short, y_open, z)
    if long_axis == "x":
        return _passfeder_half_long_x(x0, y_back, length_long, width_short, y_open, z)
    raise ValueError(f"passfeder_nut_half: unknown long_axis {long_axis!r}")


def _passfeder_half_long_y(
    x0: float,
    y_back: float,
    length_long: float,
    width_x: float,
    y_open: float,
    z: float,
) -> TopoDS_Wire:
    """v slot: -Y cap of a Y-long stadium, open at +Y."""
    radius = width_x / 2.0
    x1 = x0
    x2 = x0 + width_x
    cx = x0 + radius

    p_tl = _pnt(x1, y_open, z)
    p_tr = _pnt(x2, y_open, z)
    p_bl = _pnt(x1, y_back + radius, z)
    p_br = _pnt(x2, y_back + radius, z)
    p_mid = _pnt(cx, y_back, z)

    edges = [
        _edge_segment(p_tl, p_tr),
        _edge_segment(p_tr, p_br),
        _edge_arc_three_points(p_br, p_mid, p_bl),
        _edge_segment(p_bl, p_tl),
    ]
    return _wire_from_edges(edges)


def _passfeder_half_long_x(
    x0: float,
    y_back: float,
    length_x: float,
    width_y: float,
    y_open: float,
    z: float,
) -> TopoDS_Wire:
    """h slot: -Y half of an X-long stadium, open at +Y."""
    span_y = y_open - y_back
    if abs(span_y - width_y) > 0.05:
        raise ValueError("passfeder_nut_half (x): y_open - y_back must match width_y")
    radius = width_y / 2.0
    if length_x < width_y:
        raise ValueError("passfeder_nut_half (x): length_x shorter than width_y")

    x1 = x0
    x2 = x0 + length_x
    normal = gp_Dir(0, 0, 1)

    p_bl = _pnt(x1, y_back + radius, z)
    p_br = _pnt(x2, y_back + radius, z)
    p_back_l = _pnt(x1 + radius, y_back, z)
    p_back_r = _pnt(x2 - radius, y_back, z)
    c_left = _pnt(x1 + radius, y_back + radius, z)
    c_right = _pnt(x2 - radius, y_back + radius, z)
    p_tl = _pnt(x1, y_open, z)
    p_tr = _pnt(x2, y_open, z)

    edges = [
        _edge_arc(c_left, normal, radius, p_bl, p_back_l),
        _edge_segment(p_back_l, p_back_r),
        _edge_arc(c_right, normal, radius, p_back_r, p_br),
        _edge_segment(p_br, p_tr),
        _edge_segment(p_tr, p_tl),
        _edge_segment(p_tl, p_bl),
    ]
    return _wire_from_edges(edges)


def v_end_blind_slot_wire_xy(
    x0: float,
    y_back: float,
    width_x: float,
    y_open: float,
    z: float,
) -> TopoDS_Wire:
    """v blind slot — half Passfedernut, long axis // Y."""
    length_long = y_open - y_back
    return passfeder_nut_half_y_open(
        x0, y_back, length_long, width_x, "y", y_open, z
    )


def h_end_blind_slot_wire_xy(
    x0: float,
    y_back: float,
    length_x: float,
    y_open: float,
    z: float,
) -> TopoDS_Wire:
    """h blind slot — half Passfedernut, long axis // X."""
    width_y = y_open - y_back
    return passfeder_nut_half_y_open(
        x0, y_back, length_x, width_y, "x", y_open, z
    )


def annulus_wire_xy(cx: float, cy: float, outer_r: float, inner_r: float, z: float) -> TopoDS_Wire:
    """Outer circle wire (inner hole handled via face with hole)."""
    outer = gp_Circ(gp_Ax2(_pnt(cx, cy, z), gp_Dir(0, 0, 1)), outer_r)
    outer_edge = BRepBuilderAPI_MakeEdge(outer, 0.0, 2 * math.pi).Edge()
    return BRepBuilderAPI_MakeWire(outer_edge).Wire()


def annulus_face_xy(cx: float, cy: float, outer_r: float, inner_r: float, z: float):
    """Annular face for Oring groove cuts."""
    outer_w = annulus_wire_xy(cx, cy, outer_r, inner_r, z)
    inner_circ = gp_Circ(gp_Ax2(_pnt(cx, cy, z), gp_Dir(0, 0, -1)), inner_r)
    inner_edge = BRepBuilderAPI_MakeEdge(inner_circ, 0.0, 2 * math.pi).Edge()
    inner_w = BRepBuilderAPI_MakeWire(inner_edge).Wire()
    face_maker = BRepBuilderAPI_MakeFace(outer_w)
    face_maker.Add(inner_w)
    if not face_maker.IsDone():
        raise RuntimeError("Annulus face failed")
    return face_maker.Face()


def extrude_wire_down(
    wire: TopoDS_Wire,
    depth: float,
    *,
    extra_depth: float = TOP_MARGIN,
) -> TopoDS_Shape:
    from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakePrism

    face_maker = BRepBuilderAPI_MakeFace(wire)
    if not face_maker.IsDone():
        raise RuntimeError("Profile face failed")
    prism = BRepPrimAPI_MakePrism(
        face_maker.Face(), gp_Vec(0, 0, -(depth + extra_depth))
    )
    if not prism.IsDone():
        raise RuntimeError("Profile extrusion failed")
    return prism.Shape()


def extrude_wire_through_y(wire: TopoDS_Wire, dims: StockDims, end_margin: float = 1.0) -> TopoDS_Shape:
    from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakePrism

    face_maker = BRepBuilderAPI_MakeFace(wire)
    if not face_maker.IsDone():
        raise RuntimeError("Profile face failed")
    prism = BRepPrimAPI_MakePrism(
        face_maker.Face(), gp_Vec(0, dims.dy + 2 * end_margin, 0)
    )
    if not prism.IsDone():
        raise RuntimeError("Y extrusion failed")
    return prism.Shape()


def u_groove_wire_yz(
    cy: float,
    width: float,
    z_stock_top: float,
    depth: float,
    x_plane: float = 0.0,
    top_margin: float = TOP_MARGIN,
) -> TopoDS_Wire:
    """Semicircular groove profile in YZ (axis // +X), center on the stock top face.

    The semicircle sits on z = z_stock_top; the arc dips into -Z.
    ``depth`` is clamped to width/2 (a half-round groove cannot exceed its radius).
    """
    radius = width / 2.0
    if depth > radius + 1e-9:
        depth = radius
    y1 = cy - radius
    y2 = cy + radius
    z_tool_top = z_stock_top + top_margin
    p_tl = _pnt(x_plane, y1, z_tool_top)
    p_tr = _pnt(x_plane, y2, z_tool_top)
    p1 = _pnt(x_plane, y1, z_stock_top)
    p2 = _pnt(x_plane, y2, z_stock_top)
    p_mid = _pnt(x_plane, cy, z_stock_top - radius)

    edges = [
        _edge_segment(p_tl, p_tr),
        _edge_segment(p_tr, p2),
        _edge_arc_three_points(p2, p_mid, p1),
        _edge_segment(p1, p_tl),
    ]
    return _wire_from_edges(edges)


def extrude_wire_through_x(
    wire: TopoDS_Wire,
    length_x: float,
    end_margin: float = 1.0,
) -> TopoDS_Shape:
    from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakePrism

    face_maker = BRepBuilderAPI_MakeFace(wire)
    if not face_maker.IsDone():
        raise RuntimeError("Profile face failed")
    prism = BRepPrimAPI_MakePrism(
        face_maker.Face(), gp_Vec(length_x + 2 * end_margin, 0, 0)
    )
    if not prism.IsDone():
        raise RuntimeError("X extrusion failed")
    return prism.Shape()


def irregular_polygon_xy(
    n_sides: int,
    cx: float,
    cy: float,
    avg_radius: float,
    z: float,
    rng,
) -> TopoDS_Wire:
    """Non-regular simple polygon for freeform features."""
    angles: List[float] = sorted([rng.uniform(0, 2 * math.pi) for _ in range(n_sides)])
    points: List[Tuple[float, float]] = []
    for ang in angles:
        r = avg_radius * rng.uniform(0.65, 1.35)
        points.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))

    wire_maker = BRepBuilderAPI_MakeWire()
    pts = [_pnt(x, y, z) for x, y in points]
    n = len(pts)
    for i in range(n):
        wire_maker.Add(_edge_segment(pts[i], pts[(i + 1) % n]))
    if not wire_maker.IsDone():
        raise RuntimeError("Irregular polygon wire failed")
    return wire_maker.Wire()
