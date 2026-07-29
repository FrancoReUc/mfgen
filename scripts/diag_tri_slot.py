"""Diagnose triangular_through_slot plan vs build bbox mismatches."""
from __future__ import annotations

import random
import sys

from build_dataset import _random_box_dims, _sample_features
from generator import scaling as sc
from generator.build_context import PartBuildContext, set_build_context
from generator.features import FEATURE_REGISTRY
from generator.placement import feature_through_axis, groove_through_axis, place_through_groove
from generator.placement_footprint import OccupancyBox, overlaps_3d
from generator.placement_plan import THROUGH_GROOVE_FEATURES, _PlacementTracker, plan_part_placements
from generator.shape_heal import shape_bbox


def occ(bb: tuple[float, ...]) -> OccupancyBox:
    return OccupancyBox(bb[0], bb[3], bb[1], bb[4], bb[2], bb[5])


def measure_feature(tracker: _PlacementTracker, name: str, spec, feat) -> OccupancyBox | None:
    if name in THROUGH_GROOVE_FEATURES:
        return tracker._measure_through_groove(feat, spec)
    if name in {
        "rectangular_passage",
        "triangular_passage",
        "hexagonal_passage",
        "pentagonal_passage",
        "freeform_passage",
        "Oring",
    }:
        return tracker._measure_passage(feat, spec)
    return tracker._measure_face_cut(feat, spec)


def build_groove_bbox(dims, spec, *, as_plan: bool) -> OccupancyBox:
    feat = FEATURE_REGISTRY["triangular_through_slot"]()
    ctx = PartBuildContext()
    ctx.current_feature = feat.name
    ctx.planned_cx = spec.canonical_cx
    ctx.sampled = spec.sampled
    set_build_context(ctx)
    tool = feat.make_tool(dims, random.Random(spec.tool_seed))
    kwargs = dict(
        mouth_face=spec.face,
        planned_cx=spec.canonical_cx,
        planned_cy=spec.canonical_cy,
        planned_cz=spec.canonical_cz,
    )
    if as_plan:
        kwargs["feature_name"] = "circular_through_slot"
    placed = place_through_groove(tool, dims, **kwargs)
    return occ(shape_bbox(placed))


def analyze(idx: int, seed: int) -> None:
    rng = random.Random(seed)
    features, _ = _sample_features(rng, 5, 6, allow_turning=False)
    dims = _random_box_dims(rng, 60.0, "random")
    plan = plan_part_placements(features, dims, random.Random(seed))
    pid = f"gx_{idx:06d}"
    print(f"\n=== {pid} seed={seed} dims {dims.dx}x{dims.dy}x{dims.dz} ===")
    print("features:", features)
    print("order:", plan.feature_order)

    tri_spec = plan.specs.get("triangular_through_slot")
    if tri_spec is None:
        print("  (no triangular_through_slot)")
        return

    mouth = tri_spec.face
    gap = sc.clearance(dims)
    plan_axis = feature_through_axis("circular_through_slot", mouth)
    build_axis = groove_through_axis(mouth)
    print(f"  tri mouth={mouth}  plan_axis={plan_axis}  build_axis={build_axis}")
    plan_box = build_groove_bbox(dims, tri_spec, as_plan=True)
    build_box = build_groove_bbox(dims, tri_spec, as_plan=False)
    print(
        f"  tri PLAN bbox: x[{plan_box.x_min:.1f},{plan_box.x_max:.1f}] "
        f"y[{plan_box.y_min:.1f},{plan_box.y_max:.1f}] "
        f"z[{plan_box.z_min:.1f},{plan_box.z_max:.1f}]"
    )
    print(
        f"  tri BUILD bbox: x[{build_box.x_min:.1f},{build_box.x_max:.1f}] "
        f"y[{build_box.y_min:.1f},{build_box.y_max:.1f}] "
        f"z[{build_box.z_min:.1f},{build_box.z_max:.1f}]"
    )
    same = (
        abs(plan_box.x_min - build_box.x_min) < 0.5
        and abs(plan_box.x_max - build_box.x_max) < 0.5
        and abs(plan_box.y_min - build_box.y_min) < 0.5
        and abs(plan_box.y_max - build_box.y_max) < 0.5
    )
    print(f"  plan/build bbox match: {same}")

    pctx = PartBuildContext()
    tracker = _PlacementTracker(dims, random.Random(seed), pctx)
    ordered = plan.feature_order
    tri_i = ordered.index("triangular_through_slot")

    for name in ordered[tri_i + 1 :]:
        spec = plan.specs.get(name)
        if spec is None:
            if name in ("chamfer", "round"):
                print(f"  {name}: finish op (no collision plan)")
            continue
        feat = FEATURE_REGISTRY[name]()
        pctx.current_feature = name
        pctx.planned_cx = spec.canonical_cx
        pctx.planned_cy = spec.canonical_cy
        pctx.planned_cz = spec.canonical_cz
        pctx.sampled = spec.sampled
        reg_box = measure_feature(tracker, name, spec, feat)
        if reg_box is None:
            print(f"  {name}: could not measure")
            continue
        hits_build = overlaps_3d(build_box, reg_box, gap)
        hits_plan = overlaps_3d(plan_box, reg_box, gap)
        if hits_build:
            status = "OK planner knew" if hits_plan else "BUG: hits REAL tri, planner missed"
            print(
                f"  {name} on {spec.face}: {status}  "
                f"reg y[{reg_box.y_min:.1f},{reg_box.y_max:.1f}] "
                f"x[{reg_box.x_min:.1f},{reg_box.x_max:.1f}]"
            )


def main() -> None:
    parts = [(2, 9003), (15, 9016), (27, 9028), (28, 9029)]
    if len(sys.argv) > 1:
        parts = [(int(a), int(b)) for a, b in (p.split(",") for p in sys.argv[1:])]
    for idx, seed in parts:
        analyze(idx, seed)


if __name__ == "__main__":
    main()
