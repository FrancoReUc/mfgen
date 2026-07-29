"""End-to-end: parameters -> labelled B-rep -> STEP + detailed JSON.

This ties together the three stages:
  1. generator    : build the solid, tracking ground-truth labels per face
  2. extract      : measure privileged geometry from the B-rep
  3. export       : write STEP (labels in face names) + *_detailed.json
"""

from __future__ import annotations

import random
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from generator.build_context import PartBuildContext, set_build_context
from generator.features import FEATURE_REGISTRY
from generator.labeled_shape import LabeledShape
from generator.placement_plan import PartPlacementPlan, plan_part_placements
from generator.stock import StockDims, make_stock
from extract.geometry import extract_faces
from export.json_writer import write_detailed_json
from export.step_writer import write_step_with_labels


def build_labeled_part(
    feature_names: List[str],
    dims: StockDims,
    rng: random.Random,
    *,
    build_ctx: PartBuildContext | None = None,
    placement_plan: PartPlacementPlan | None = None,
) -> Tuple[LabeledShape, List[Dict]]:
    ctx = build_ctx or PartBuildContext()
    plan = placement_plan
    if plan is None and dims.shape == "box":
        plan = plan_part_placements(feature_names, dims, rng)
    if plan is not None:
        ctx.placement_specs = dict(plan.specs)
        feature_names = plan.feature_order
    set_build_context(ctx)
    try:
        labeled = make_stock(dims)
        group_counts: Dict[str, int] = {}
        for fname in feature_names:
            if fname not in FEATURE_REGISTRY:
                raise KeyError(f"Feature not registered: {fname}")
            feat = FEATURE_REGISTRY[fname]()
            start = group_counts.get(fname, 0)
            labeled = feat.apply(labeled, dims, rng, start + 1)
            n = getattr(feat, "instances_created", 1)
            group_counts[fname] = start + n
        records = extract_faces(labeled.shape, labeled.labels)
        return labeled, records
    finally:
        set_build_context(None)


def generate_part(
    part_id: str,
    feature_names: List[str],
    dims: StockDims,
    seed: int,
    step_dir: Optional[str | Path] = None,
    json_dir: Optional[str | Path] = None,
) -> Tuple[LabeledShape, List[Dict]]:
    rng = random.Random(seed)
    labeled, records = build_labeled_part(feature_names, dims, rng)

    if step_dir is not None:
        step_dir = Path(step_dir)
        step_dir.mkdir(parents=True, exist_ok=True)
        stem = part_id[:-5] if part_id.endswith(".step") else part_id
        write_step_with_labels(str(step_dir / f"{stem}.step"), labeled.shape, labeled.labels)

    if json_dir is not None:
        write_detailed_json(json_dir, part_id, records)

    return labeled, records
