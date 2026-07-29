"""Pre-sample feature dimensions for size-aware placement (plan == build)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from . import scaling as sc
from .build_context import PASSAGE_FEATURES, Y_THROUGH_SLOTS
from .placement import FaceId
from .standards import (
    pick_drill_radius,
    pick_end_mill_width,
    pick_key_section,
    pick_r10,
    pick_rect_width,
    use_standards,
)
from .circular_tools import MIN_SIZE, _pick_passfeder_dims
from .stock import StockDims

CLEARANCE = 1.5

PASSFEDER_FEATURES = frozenset(
    {"passfeder", "passfeder_form_a", "passfeder_form_b", "passfeder_form_c"}
)


@dataclass(frozen=True)
class OccupancyBox:
    """Axis-aligned tool volume in canonical stock coordinates."""

    x_min: float
    x_max: float
    y_min: float
    y_max: float
    z_min: float
    z_max: float


def overlaps_3d(a: OccupancyBox, b: OccupancyBox, gap: float) -> bool:
    return not (
        a.x_max + gap < b.x_min
        or a.x_min - gap > b.x_max
        or a.y_max + gap < b.y_min
        or a.y_min - gap > b.y_max
        or a.z_max + gap < b.z_min
        or a.z_min - gap > b.z_max
    )


@dataclass(frozen=True)
class SampledDims:
    """Dimensions sampled once at plan time and reused in :meth:`make_tool`."""

    footprint_u: float
    footprint_v: float
    uv_span_u: float
    uv_span_v: float
    width: float | None = None
    height: float | None = None
    radius: float | None = None
    depth: float | None = None
    center_y: float | None = None
    offset_x: float | None = None
    offset_y: float | None = None
    rotation: float | None = None


def _cap_hi(hi: float, cap: float) -> float:
    return min(hi, cap)


def sample_feature_dims(name: str, dims: StockDims, rng: random.Random) -> SampledDims:
    """Draw realistic tool sizes (ISO/DIN capped) and face footprint fractions."""
    cl = sc.clearance(dims)
    mn = sc.min_width(dims)
    span = sc.span(dims)

    if name == "rectangular_passage":
        cap = sc.max_passage_extent(dims)
        lat_x = max(dims.dx, dims.dy) - 2 * cl
        lat_z = max(dims.dz, dims.dy) - 2 * cl
        max_w = _cap_hi(lat_x, cap)
        max_h = _cap_hi(lat_z, cap)
        w = pick_rect_width(rng, mn, max_w, dims.dim_mode)
        h = pick_rect_width(rng, mn, max_h, dims.dim_mode)
        return SampledDims(
            footprint_u=w,
            footprint_v=h,
            uv_span_u=min(0.95, (w + cl) / dims.dx),
            uv_span_v=min(0.95, (h + cl) / dims.dz),
            width=w,
            height=h,
        )

    if name in (
        "triangular_passage",
        "hexagonal_passage",
        "pentagonal_passage",
    ):
        cap_r = sc.max_passage_extent(dims) / 2.0
        floor_r = sc.passage_min_radius(dims)
        max_r = min(min(max(dims.dx, dims.dy), max(dims.dz, dims.dy)) / 2 - cl, cap_r)
        radius = rng.uniform(floor_r, max_r)
        d = radius * 2.2
        return SampledDims(
            footprint_u=d,
            footprint_v=d,
            uv_span_u=min(0.95, d / dims.dx),
            uv_span_v=min(0.95, d / dims.dz),
            radius=radius,
        )

    if name == "freeform_passage":
        cap_r = sc.max_passage_extent(dims) / 2.0
        avg_r = min(min(max(dims.dx, dims.dy), max(dims.dz, dims.dy)) / 2 - cl, cap_r)
        radius = rng.uniform(mn, avg_r)
        d = radius * 2.2
        return SampledDims(
            footprint_u=d,
            footprint_v=d,
            uv_span_u=min(0.95, d / dims.dx),
            uv_span_v=min(0.95, d / dims.dz),
            radius=radius,
        )

    if name in Y_THROUGH_SLOTS:
        cap_w = sc.max_open_groove_width(dims)
        max_w = _cap_hi(dims.dx - 2 * cl, cap_w)
        max_d = _cap_hi(dims.dz - cl, sc.max_open_groove_depth(dims))
        w = pick_rect_width(rng, mn, max_w, dims.dim_mode)
        depth = pick_r10(rng, sc.min_step(dims), max_d, dims.dim_mode)
        return SampledDims(
            footprint_u=w,
            footprint_v=depth,
            uv_span_u=min(0.95, (w + cl) / dims.dx),
            uv_span_v=min(0.95, (depth + cl) / dims.dz),
            width=w,
            depth=depth,
        )

    if name == "circular_through_slot":
        cap_w = sc.max_open_groove_width(dims)
        max_w = _cap_hi(dims.dy - 2 * cl, cap_w)
        max_d = _cap_hi(dims.dz - cl, sc.max_open_groove_depth(dims))
        w = pick_end_mill_width(rng, mn, max_w, dims.dim_mode)
        depth = min(w / 2.0, max_d)
        cy = rng.uniform(cl + w / 2, dims.dy - cl - w / 2)
        return SampledDims(
            footprint_u=w,
            footprint_v=depth,
            uv_span_u=min(0.95, (w + cl) / dims.dy),
            uv_span_v=min(0.95, (depth + cl) / dims.dz),
            width=w,
            depth=depth,
            center_y=cy,
        )

    if name == "triangular_blind_step":
        min_span = min(dims.dx, dims.dy)
        depth = pick_r10(rng, sc.min_step(dims), _cap_hi(dims.dz - cl, sc.max_blind_depth(dims)), dims.dim_mode)
        inset_x = rng.uniform(min_span * 0.28, min_span * 0.48)
        inset_y = rng.uniform(min_span * 0.28, min_span * 0.48)
        return SampledDims(
            footprint_u=inset_x,
            footprint_v=inset_y,
            uv_span_u=0.0,
            uv_span_v=0.0,
            width=inset_x,
            height=inset_y,
            depth=depth,
        )

    if name == "rectangular_blind_step":
        max_step = dims.dz - cl
        max_len = dims.dy - 2 * cl
        max_x0 = dims.dx - cl - mn
        step_h = pick_r10(rng, sc.min_step(dims), max_step * 0.55, dims.dim_mode)
        length = pick_r10(rng, sc.min_step(dims), max_len * 0.45, dims.dim_mode)
        x0 = rng.uniform(cl, max_x0)
        y0 = rng.uniform(cl, dims.dy - cl - length)
        return SampledDims(
            footprint_u=dims.dx - x0,
            footprint_v=length,
            uv_span_u=0.0,
            uv_span_v=0.0,
            width=dims.dx - x0,
            height=length,
            depth=step_h,
            offset_x=x0,
            offset_y=y0,
        )

    if name == "circular_blind_step":
        max_r = min(dims.dx, dims.dy) - cl
        max_step = dims.dz - cl
        radius = pick_r10(rng, sc.min_step(dims), max_r * 0.45, dims.dim_mode)
        step_h = pick_r10(rng, sc.min_step(dims), max_step * 0.55, dims.dim_mode)
        d = radius * 2.2
        return SampledDims(
            footprint_u=d,
            footprint_v=step_h,
            uv_span_u=0.0,
            uv_span_v=0.0,
            radius=radius,
            depth=step_h,
        )

    if name == "rectangular_through_step":
        max_step = dims.dz - cl
        max_x0 = dims.dx - cl - mn
        step_h = pick_r10(rng, sc.min_step(dims), max_step * 0.55, dims.dim_mode)
        x0 = rng.uniform(dims.dx * 0.35, max_x0)
        return SampledDims(
            footprint_u=dims.dx - x0,
            footprint_v=step_h,
            uv_span_u=0.0,
            uv_span_v=0.0,
            depth=step_h,
            offset_x=x0,
        )

    if name in ("slanted_through_step", "two_sided_through_step"):
        max_step = dims.dz - cl
        step_h = pick_r10(rng, sc.min_step(dims), max_step * 0.55, dims.dim_mode)
        return SampledDims(
            footprint_u=dims.dx * 0.55,
            footprint_v=step_h,
            uv_span_u=0.0,
            uv_span_v=0.0,
            depth=step_h,
        )

    if name == "rib":
        t_min = sc.min_rib_thickness(dims)
        t_max = sc.max_rib_thickness(dims)
        max_len = dims.dx - 2 * cl
        max_w = dims.dy - 2 * cl
        max_h = dims.dz * 0.3
        length = rng.uniform(sc.min_feature(dims) * 2, max_len * 0.55)
        thickness = rng.uniform(t_min, min(t_max, max_w * 0.18))
        height = rng.uniform(sc.min_boss_height(dims), max_h)
        x0 = rng.uniform(cl, dims.dx - cl - length)
        y0 = rng.uniform(cl, dims.dy - cl - thickness)
        return SampledDims(
            footprint_u=length,
            footprint_v=thickness,
            uv_span_u=0.0,
            uv_span_v=0.0,
            width=length,
            height=thickness,
            depth=height,
            offset_x=x0,
            offset_y=y0,
        )

    if name == "boss":
        max_r = min(dims.dx, dims.dy) / 2 - cl
        max_h = dims.dz * 0.35
        radius = rng.uniform(sc.min_feature(dims) * 0.5, max_r * 0.4)
        height = rng.uniform(sc.min_boss_height(dims), max_h)
        cx = rng.uniform(cl + radius, dims.dx - cl - radius)
        cy = rng.uniform(cl + radius, dims.dy - cl - radius)
        d = radius * 2.2
        return SampledDims(
            footprint_u=d,
            footprint_v=height,
            uv_span_u=0.0,
            uv_span_v=0.0,
            radius=radius,
            depth=height,
            offset_x=cx,
            offset_y=cy,
        )

    if name == "Oring":
        max_r = min(dims.dx, dims.dy) / 2 - cl
        max_depth = dims.dz * 0.35
        from .standards import pick_oring_groove

        groove = pick_oring_groove(rng, max_r * 0.45, max_depth, dims.dim_mode)
        half_w = groove.groove_width / 2.0
        center_r = rng.uniform(cl + half_w, max_r * 0.45 - half_w)
        outer_r = center_r + half_w
        cx = rng.uniform(cl + outer_r, dims.dx - cl - outer_r)
        cy = rng.uniform(cl + outer_r, dims.dy - cl - outer_r)
        d = outer_r * 2.2
        return SampledDims(
            footprint_u=d,
            footprint_v=groove.groove_depth,
            uv_span_u=0.0,
            uv_span_v=0.0,
            width=groove.groove_width,
            radius=outer_r,
            depth=groove.groove_depth,
            offset_x=cx,
            offset_y=cy,
        )

    if name in ("through_hole", "blind_hole", "slanted_through_hole"):
        max_r = min(dims.dx, dims.dy) / 2 - cl
        max_r = _cap_hi(max_r, sc.max_hole_radius(dims))
        radius = pick_drill_radius(rng, max_r, dims.dim_mode, sc.min_radius(dims))
        if name == "blind_hole":
            depth = pick_r10(
                rng, mn, _cap_hi(dims.dz - cl, sc.max_blind_depth(dims)), dims.dim_mode
            )
        else:
            depth = dims.dz
        d = radius * 2.2
        return SampledDims(
            footprint_u=d,
            footprint_v=depth if name == "blind_hole" else d,
            uv_span_u=min(0.95, d / dims.dx),
            uv_span_v=min(0.95, d / dims.dy),
            radius=radius,
            depth=depth,
        )

    if name == "rectangular_pocket":
        cap = sc.max_pocket_extent(dims)
        max_w = _cap_hi(dims.dx - 2 * cl, cap)
        max_l = _cap_hi(dims.dy - 2 * cl, cap)
        w = pick_rect_width(rng, mn, max_w, dims.dim_mode)
        length = pick_rect_width(rng, mn, max_l, dims.dim_mode)
        depth = pick_r10(
            rng, mn, _cap_hi(dims.dz - cl, sc.max_blind_depth(dims)), dims.dim_mode
        )
        return SampledDims(
            footprint_u=w,
            footprint_v=depth,
            uv_span_u=min(0.95, (w + cl) / dims.dx),
            uv_span_v=min(0.95, (length + cl) / dims.dy),
            width=w,
            height=length,
            depth=depth,
        )

    if name == "triangular_pocket":
        cap = sc.max_pocket_extent(dims)
        max_base = _cap_hi(dims.dx - 2 * cl, cap)
        max_height = _cap_hi(dims.dy - 2 * cl, cap)
        base = pick_rect_width(rng, mn, max_base, dims.dim_mode)
        height = pick_rect_width(rng, mn, max_height, dims.dim_mode)
        depth = pick_r10(
            rng, mn, _cap_hi(dims.dz - cl, sc.max_blind_depth(dims)), dims.dim_mode
        )
        return SampledDims(
            footprint_u=base,
            footprint_v=height,
            uv_span_u=min(0.95, (base + cl) / dims.dx),
            uv_span_v=min(0.95, (height + cl) / dims.dy),
            width=base,
            height=height,
            depth=depth,
        )

    if name in ("hexagonal_pocket", "pentagonal_pocket"):
        cap_r = sc.max_pocket_extent(dims) / 2.0
        max_r = min(min(dims.dx, dims.dy) / 2 - cl, cap_r)
        radius = rng.uniform(mn, max_r)
        depth = pick_r10(
            rng, mn, _cap_hi(dims.dz - cl, sc.max_blind_depth(dims)), dims.dim_mode
        )
        d = radius * 2.2
        rotation = rng.uniform(0, 2 * math.pi)
        return SampledDims(
            footprint_u=d,
            footprint_v=d,
            uv_span_u=min(0.95, d / dims.dx),
            uv_span_v=min(0.95, d / dims.dy),
            radius=radius,
            depth=depth,
            rotation=rotation,
        )

    if name == "freeform_pocket":
        cap_r = sc.max_pocket_extent(dims) / 2.0
        radius = rng.uniform(mn, cap_r)
        depth = pick_r10(
            rng, mn, _cap_hi(dims.dz - cl, sc.max_blind_depth(dims)), dims.dim_mode
        )
        d = radius * 2.2
        return SampledDims(
            footprint_u=d,
            footprint_v=d,
            uv_span_u=min(0.95, d / dims.dx),
            uv_span_v=min(0.95, d / dims.dy),
            radius=radius,
            depth=depth,
        )

    if name in PASSFEDER_FEATURES:
        max_length_l = dims.dx - 2 * cl
        max_width_b = dims.dy - 2 * cl
        max_h = dims.dz - cl
        pf = pick_key_section(rng, max_width_b, max_length_l, max_h, dims.dim_mode)
        length_l = min(pf.length_l, max_length_l)
        width_b = pf.width_b
        if use_standards(rng, dims.dim_mode):
            depth_h = pf.height_h
        else:
            depth_h = pick_r10(rng, pf.height_h, min(pf.height_h * 1.1, max_h), dims.dim_mode)
        depth_h = min(depth_h, max_h)
        return SampledDims(
            footprint_u=length_l,
            footprint_v=width_b,
            uv_span_u=min(0.95, (length_l + cl) / dims.dx),
            uv_span_v=min(0.95, (width_b + cl) / dims.dy),
            width=length_l,
            height=width_b,
            depth=depth_h,
        )

    if name == "v_circular_end_blind_slot":
        max_width = dims.dx - 2 * cl
        max_depth = dims.dz - cl
        max_span_y = dims.dy - cl
        length_long, width_short = _pick_passfeder_dims(rng, max_span_y, max_width * 0.35)
        depth = rng.uniform(MIN_SIZE, max_depth * 0.75)
        return SampledDims(
            footprint_u=width_short,
            footprint_v=length_long,
            uv_span_u=0.0,
            uv_span_v=0.0,
            width=width_short,
            height=length_long,
            depth=depth,
        )

    if name == "h_circular_end_blind_slot":
        max_len = dims.dx - 2 * cl
        max_span_y = dims.dy - cl
        max_depth = dims.dz - cl
        length_long, width_short = _pick_passfeder_dims(rng, max_len, max_span_y * 0.35)
        depth = rng.uniform(MIN_SIZE, max_depth * 0.75)
        return SampledDims(
            footprint_u=length_long,
            footprint_v=width_short,
            uv_span_u=0.0,
            uv_span_v=0.0,
            width=length_long,
            height=width_short,
            depth=depth,
        )

    if name == "circular_end_pocket":
        cap = sc.max_pocket_extent(dims)
        max_len = _cap_hi(dims.dx - 2 * cl, cap)
        max_w = _cap_hi(dims.dy - 2 * cl, cap)
        width = pick_end_mill_width(rng, mn, max_w, dims.dim_mode)
        length = pick_end_mill_width(rng, mn + width * 0.5, max_len, dims.dim_mode)
        depth = pick_r10(
            rng, mn, _cap_hi(dims.dz - cl, sc.max_blind_depth(dims)), dims.dim_mode
        )
        return SampledDims(
            footprint_u=length,
            footprint_v=width,
            uv_span_u=min(0.95, (length + cl) / dims.dx),
            uv_span_v=min(0.95, (width + cl) / dims.dy),
            width=width,
            height=length,
            depth=depth,
        )

    # Generic fallback — small box on face
    side = min(mn * 3, span * 0.12)
    return SampledDims(
        footprint_u=side,
        footprint_v=side,
        uv_span_u=min(0.95, (side + cl) / dims.dx),
        uv_span_v=min(0.95, (side + cl) / dims.dy),
        width=side,
        height=side,
        depth=side,
    )


def occupancy_y_through_slot(
    dims: StockDims, cx: float, sampled: SampledDims
) -> OccupancyBox:
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)
    w = sampled.width or sampled.footprint_u
    d = sampled.depth or sampled.footprint_v
    return OccupancyBox(
        cx - w / 2,
        cx + w / 2,
        -em,
        dims.dy + em,
        dims.dz - d,
        dims.dz + tm,
    )


def occupancy_y_through_passage(
    dims: StockDims, cx: float, cz: float, sampled: SampledDims
) -> OccupancyBox:
    em = sc.end_margin(dims)
    return OccupancyBox(
        cx - sampled.footprint_u / 2,
        cx + sampled.footprint_u / 2,
        -em,
        dims.dy + em,
        cz - sampled.footprint_v / 2,
        cz + sampled.footprint_v / 2,
    )


def occupancy_circular_through_slot(dims: StockDims, sampled: SampledDims) -> OccupancyBox:
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)
    w = sampled.width or sampled.footprint_u
    d = sampled.depth or sampled.footprint_v
    cy = sampled.center_y if sampled.center_y is not None else dims.dy / 2
    return OccupancyBox(
        -em,
        dims.dx + em,
        cy - w / 2,
        cy + w / 2,
        dims.dz - d,
        dims.dz + tm,
    )


def occupancy_triangular_blind_step(dims: StockDims, sampled: SampledDims) -> OccupancyBox:
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)
    inset_x = sampled.width or sampled.footprint_u
    inset_y = sampled.height or sampled.footprint_v
    depth = sampled.depth or sampled.footprint_v
    return OccupancyBox(
        dims.dx - inset_x,
        dims.dx + em,
        dims.dy - inset_y,
        dims.dy + em,
        dims.dz - depth,
        dims.dz + tm,
    )


def occupancy_rectangular_blind_step(dims: StockDims, sampled: SampledDims) -> OccupancyBox:
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)
    x0 = sampled.offset_x if sampled.offset_x is not None else sc.clearance(dims)
    y0 = sampled.offset_y if sampled.offset_y is not None else sc.clearance(dims)
    depth = sampled.depth or sampled.footprint_v
    return OccupancyBox(
        x0,
        dims.dx + em,
        y0,
        dims.dy + em,
        dims.dz - depth,
        dims.dz + tm,
    )


def occupancy_circular_blind_step(dims: StockDims, sampled: SampledDims) -> OccupancyBox:
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)
    radius = sampled.radius or sampled.footprint_u / 2
    depth = sampled.depth or sampled.footprint_v
    return OccupancyBox(
        dims.dx - radius,
        dims.dx + em,
        dims.dy - radius,
        dims.dy + em,
        dims.dz - depth,
        dims.dz + tm,
    )


def occupancy_rectangular_through_step(dims: StockDims, sampled: SampledDims) -> OccupancyBox:
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)
    x0 = sampled.offset_x if sampled.offset_x is not None else dims.dx * 0.35
    depth = sampled.depth or sampled.footprint_v
    return OccupancyBox(
        x0,
        dims.dx + em,
        -em,
        dims.dy + em,
        dims.dz - depth,
        dims.dz + tm,
    )


def occupancy_top_open_on_face(
    dims: StockDims,
    face: FaceId,
    u: float,
    v: float,
    sampled: SampledDims,
) -> OccupancyBox:
    """Conservative AABB for a +Z-canonical top-open cut placed on ``face`` at (u,v)."""
    tm = sc.top_margin(dims)
    hu = sampled.footprint_u
    hv = sampled.footprint_v
    depth = sampled.depth or sampled.footprint_v

    if face == "+Z":
        cx, cy = u * dims.dx, v * dims.dy
        return OccupancyBox(
            cx - hu / 2, cx + hu / 2,
            cy - hv / 2, cy + hv / 2,
            dims.dz - depth, dims.dz + tm,
        )
    if face == "-Z":
        cx, cy = u * dims.dx, v * dims.dy
        return OccupancyBox(
            cx - hu / 2, cx + hu / 2,
            cy - hv / 2, cy + hv / 2,
            -tm, depth,
        )
    if face == "+Y":
        cx, cz = u * dims.dx, v * dims.dz
        return OccupancyBox(
            cx - hu / 2, cx + hu / 2,
            dims.dy - depth, dims.dy + tm,
            cz - hv / 2, cz + hv / 2,
        )
    if face == "-Y":
        cx, cz = u * dims.dx, v * dims.dz
        return OccupancyBox(
            cx - hu / 2, cx + hu / 2,
            -tm, depth,
            cz - hv / 2, cz + hv / 2,
        )
    if face == "+X":
        cy, cz = u * dims.dy, v * dims.dz
        return OccupancyBox(
            dims.dx - depth, dims.dx + tm,
            cy - hu / 2, cy + hu / 2,
            cz - hv / 2, cz + hv / 2,
        )
    cy, cz = u * dims.dy, v * dims.dz
    return OccupancyBox(
        -tm, depth,
        cy - hu / 2, cy + hu / 2,
        cz - hv / 2, cz + hv / 2,
    )


def occupancy_rib(dims: StockDims, sampled: SampledDims) -> OccupancyBox:
    x0 = sampled.offset_x or sc.clearance(dims)
    y0 = sampled.offset_y or sc.clearance(dims)
    length = sampled.width or sampled.footprint_u
    thickness = sampled.height or sc.min_rib_thickness(dims)
    height = sampled.depth or sampled.footprint_v
    return OccupancyBox(
        x0, x0 + length,
        y0, y0 + thickness,
        dims.dz, dims.dz + height,
    )


def occupancy_boss(dims: StockDims, sampled: SampledDims) -> OccupancyBox:
    radius = sampled.radius or sampled.footprint_u / 2
    height = sampled.depth or sampled.footprint_v
    cx = sampled.offset_x if sampled.offset_x is not None else dims.dx / 2
    cy = sampled.offset_y if sampled.offset_y is not None else dims.dy / 2
    return OccupancyBox(
        cx - radius, cx + radius,
        cy - radius, cy + radius,
        dims.dz, dims.dz + height,
    )


def occupancy_oring(dims: StockDims, sampled: SampledDims) -> OccupancyBox:
    tm = sc.top_margin(dims)
    outer_r = sampled.radius or sampled.footprint_u / 2
    depth = sampled.depth or sampled.footprint_v
    cx = sampled.offset_x if sampled.offset_x is not None else dims.dx / 2
    cy = sampled.offset_y if sampled.offset_y is not None else dims.dy / 2
    return OccupancyBox(
        cx - outer_r, cx + outer_r,
        cy - outer_r, cy + outer_r,
        dims.dz - depth, dims.dz + tm,
    )


def occupancy_for_fixed_feature(
    name: str, dims: StockDims, sampled: SampledDims
) -> OccupancyBox:
    """Conservative canonical AABB for fixed-orientation (+Z top) features."""
    em = sc.end_margin(dims)
    tm = sc.top_margin(dims)
    if name == "circular_through_slot":
        return occupancy_circular_through_slot(dims, sampled)
    if name == "rib":
        return occupancy_rib(dims, sampled)
    if name == "boss":
        return occupancy_boss(dims, sampled)
    if name == "Oring":
        return occupancy_oring(dims, sampled)
    if name == "triangular_blind_step":
        return occupancy_triangular_blind_step(dims, sampled)
    if name == "rectangular_blind_step":
        return occupancy_rectangular_blind_step(dims, sampled)
    if name == "circular_blind_step":
        return occupancy_circular_blind_step(dims, sampled)
    if name == "rectangular_through_step":
        return occupancy_rectangular_through_step(dims, sampled)
    # Slanted / two-sided through steps — generous top-surface envelope.
    depth = sampled.depth or sampled.footprint_v
    return OccupancyBox(
        sc.clearance(dims),
        dims.dx + em,
        -em,
        dims.dy + em,
        dims.dz - depth,
        dims.dz + tm,
    )


def canonical_xz_rect_top_open(
    dims: StockDims,
    u: float,
    v: float,
    sampled: SampledDims,
    *,
    face_u_axis: str = "x",
    face_v_axis: str = "y",
) -> tuple[float, float, float, float]:
    """XZ bbox (u_min, u_max, v_min, v_max) for a +Z-canonical top-open feature at (u,v)."""
    cx = u * dims.dx if face_u_axis == "x" else v * dims.dy
    cz_top = dims.dz
    hu = sampled.footprint_u
    depth = sampled.depth or sampled.footprint_v
    hv = depth + sc.top_margin(dims)
    return cx - hu / 2, cx + hu / 2, cz_top - hv, cz_top
