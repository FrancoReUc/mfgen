"""Generate many parts with random feature combinations.

Each part:
  * picks a random number of features from the registry,
  * builds the solid (ground-truth labels per face),
  * writes <id>.step and <id>_detailed.json.

Run:
    python build_dataset.py --num 1000 --out ./output --workers 8
"""

from __future__ import annotations

import argparse
import random
from multiprocessing import Pool
from pathlib import Path
from typing import List, Tuple

from generator.features import FEATURE_REGISTRY
from generator.stock import StockDims
from pipeline import build_labeled_part, generate_part
from stats import emit_dataset_stats
from validate.part_quality import (
    combo_allows,
    validate_end_blind_slot_geometry,
    validate_passage_geometry,
    validate_passfeder_geometry,
    validate_face_records,
    validate_feature_combo,
    validate_feature_presence,
    validate_pocket_with_chamfer_geometry,
    validate_rectangular_blind_slot_geometry,
)

# All cut features; edge finish ops (chamfer, round) are appended last when sampled.
CUT_FEATURES = [
    # GNN-16
    "rectangular_pocket",
    "triangular_pocket",
    "hexagonal_pocket",
    "rectangular_passage",
    "triangular_passage",
    "hexagonal_passage",
    "rectangular_through_slot",
    "triangular_through_slot",
    "rectangular_blind_slot",
    "rectangular_through_step",
    "two_sided_through_step",
    "slanted_through_step",
    "rectangular_blind_step",
    "triangular_blind_step",
    # MFCAD++ extended
    "through_hole",
    "blind_hole",
    "circular_through_slot",
    "circular_end_pocket",
    "circular_blind_step",
    "v_circular_end_blind_slot",
    "h_circular_end_blind_slot",
    "Oring",
    # ISO 14649 Phase H–I
    "counterbore_hole",
    "countersink_hole",
    "counterdrilled_hole",
    "taper_hole",
    "boss",
    "pocket_with_island",
    "t_slot",
    "rib",
    # MFGEN-only features
    "pentagonal_passage",
    "pentagonal_pocket",
    "freeform_passage",
    "freeform_pocket",
    "pocket_with_chamfer",
    "slanted_through_hole",
    "passfeder_form_a",
    "passfeder_form_b",
    "passfeder_form_c",
]
TURNING_FEATURES = ["outer_round", "groove", "face_turn", "thread"]
INNER_FINISH = ["inner_fillet"]
EDGE_FINISH = ["chamfer", "round"]
ENABLED_FEATURES = CUT_FEATURES + TURNING_FEATURES + INNER_FINISH + EDGE_FINISH

MAX_PART_ATTEMPTS = 12
ATTEMPT_SEED_STEP = 9973


def _pick_compatible_cuts(rng: random.Random, n: int) -> List[str]:
    """Pick ``n`` distinct cut features uniformly, subject only to combo rules."""
    picked: List[str] = []
    attempts = 0
    while len(picked) < n and attempts < n * 80:
        attempts += 1
        candidate = rng.choice(CUT_FEATURES)
        if candidate in picked:
            continue
        if combo_allows(picked, candidate):
            picked.append(candidate)
    return picked


def _sample_features(
    rng: random.Random,
    min_f: int,
    max_f: int,
    *,
    allow_turning: bool = False,
) -> Tuple[List[str], str]:
    """Return (feature list, stock shape). Targets ``min_f``–``max_f`` machining features."""
    if allow_turning and rng.random() < 0.18:
        k = rng.randint(min_f, max_f)
        feats = [rng.choice(TURNING_FEATURES) for _ in range(k)]
        return feats, "cylinder"

    target = rng.randint(min_f, max_f)
    use_edge = rng.random() < 0.28
    n_finish = int(use_edge)
    n_cut = max(2, target - n_finish)

    picked = _pick_compatible_cuts(rng, n_cut)
    if len(picked) < min(3, n_cut):
        raise ValueError(f"could only pick {len(picked)}/{n_cut} compatible cut features")

    if use_edge:
        picked.append(rng.choice(EDGE_FINISH))

    outer = [f for f in picked if f not in EDGE_FINISH]
    return outer + [f for f in picked if f in EDGE_FINISH], "box"


def _random_box_dims(rng: random.Random, cube: float, dim_mode: str) -> StockDims:
    """Random orthotropic stock; ``cube`` sets the typical span (~30–100 mm)."""
    lo = max(25.0, cube * 2.5)
    hi = max(lo + 10.0, cube * 8.0)
    return StockDims(
        dx=round(rng.uniform(lo, hi), 1),
        dy=round(rng.uniform(lo, hi), 1),
        dz=round(rng.uniform(lo, hi), 1),
        shape="box",
        dim_mode=dim_mode,
    )


def _worker(
    arg: Tuple[int, int, str, int, int, float, str, str, bool, float, int],
) -> str:
    (
        idx,
        seed,
        out_dir,
        min_f,
        max_f,
        cube,
        dim_mode,
        stock_mode,
        allow_turning,
        min_face_area,
        max_attempts,
    ) = arg
    part_id = f"gx_{idx:06d}.step"
    step_dir = Path(out_dir) / "step"
    json_dir = Path(out_dir) / "json"
    last_error = "no attempts"

    for attempt in range(max_attempts):
        attempt_seed = seed + attempt * ATTEMPT_SEED_STEP
        rng = random.Random(attempt_seed)
        try:
            features, stock_shape = _sample_features(
                rng, min_f, max_f, allow_turning=allow_turning
            )
        except ValueError as exc:
            last_error = f"sample: {exc}"
            continue

        combo_errors = validate_feature_combo(features)
        if combo_errors:
            last_error = f"combo: {combo_errors[0]}"
            continue

        if stock_shape == "cylinder":
            dims = StockDims(dx=cube, dy=cube, dz=cube, shape="cylinder", dim_mode=dim_mode)
        elif stock_mode == "random_box":
            dims = _random_box_dims(rng, cube, dim_mode)
        else:
            dims = StockDims(dx=cube, dy=cube, dz=cube, shape="box", dim_mode=dim_mode)

        try:
            build_rng = random.Random(attempt_seed)
            _, records = build_labeled_part(features, dims, build_rng)
        except Exception as exc:  # noqa: BLE001
            last_error = f"build: {exc}"
            continue

        topo_errors = validate_face_records(records, min_area=min_face_area)
        if topo_errors:
            last_error = f"topology: {topo_errors[0]}"
            continue

        presence_errors = validate_feature_presence(records, features)
        if presence_errors:
            last_error = f"presence: {presence_errors[0]}"
            continue

        slot_errors = validate_end_blind_slot_geometry(records, stock_dx=dims.dx)
        if slot_errors:
            last_error = f"end_blind_slot: {slot_errors[0]}"
            continue

        pf_errors = validate_passfeder_geometry(records, stock_dx=dims.dx, stock_dy=dims.dy)
        if pf_errors:
            last_error = f"passfeder: {pf_errors[0]}"
            continue

        passage_errors = validate_passage_geometry(
            records, stock_dx=dims.dx, stock_dy=dims.dy, stock_dz=dims.dz
        )
        if passage_errors:
            last_error = f"passage: {passage_errors[0]}"
            continue

        rbs_errors = validate_rectangular_blind_slot_geometry(
            records, stock_dy=dims.dy, stock_dz=dims.dz
        )
        if rbs_errors:
            last_error = f"rect_blind_slot: {rbs_errors[0]}"
            continue

        pwc_errors = validate_pocket_with_chamfer_geometry(records)
        if pwc_errors:
            last_error = f"pocket_with_chamfer: {pwc_errors[0]}"
            continue

        n_feat = len({r["label"] for r in records if r["label"] != "stock"})
        if not records:
            last_error = "labels: empty face records"
            continue
        if n_feat < min_f:
            last_error = f"labels: only {n_feat} feature labels (need {min_f})"
            continue

        try:
            generate_part(
                part_id=part_id,
                feature_names=features,
                dims=dims,
                seed=attempt_seed,
                step_dir=step_dir,
                json_dir=json_dir,
            )
        except Exception as exc:  # noqa: BLE001
            last_error = f"export: {exc}"
            continue

        return f"OK {part_id} n_labels={n_feat} {features}"

    return f"FAIL {part_id} after {max_attempts} attempts: {last_error}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--num", type=int, default=100)
    ap.add_argument("--out", type=str, default="./output")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--min-features", type=int, default=5)
    ap.add_argument("--max-features", type=int, default=6)
    ap.add_argument("--cube", type=float, default=10.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument(
        "--start",
        type=int,
        default=0,
        help="First part index for gx_{idx:06d} filenames (append with --start 10 --num 10)",
    )
    ap.add_argument(
        "--stock-mode",
        choices=("cube", "random_box"),
        default="random_box",
        help="Box stock: fixed cube or random dx/dy/dz (cylinder always uses --cube)",
    )
    ap.add_argument(
        "--dim-mode",
        choices=("standards", "random", "mixed"),
        default="standards",
        help="Feature sizing: ISO/DIN tables (standards), continuous (random), or mixed",
    )
    ap.add_argument(
        "--allow-turning",
        action="store_true",
        help="Allow ~18%% cylindrical turning parts (groove/thread/…); default is box milling only",
    )
    ap.add_argument(
        "--min-face-area",
        type=float,
        default=3.0,
        help="Reject parts with non-stock faces smaller than this (mm²)",
    )
    ap.add_argument(
        "--max-attempts",
        type=int,
        default=MAX_PART_ATTEMPTS,
        help="Retries per part index when combo/topology/build fails",
    )
    ap.add_argument(
        "--no-stats",
        action="store_true",
        help="Skip label-distribution CSV/plot after generation",
    )
    ap.add_argument(
        "--stats-only",
        action="store_true",
        help="Only scan existing JSONs in --out and write stats/plots (no new parts)",
    )
    args = ap.parse_args()

    if args.min_features > args.max_features:
        raise SystemExit("--min-features must be <= --max-features")

    if args.stats_only:
        emit_dataset_stats(args.out)
        return

    print(f"Registered features: {sorted(FEATURE_REGISTRY)}")
    print(f"Enabled for combos : {ENABLED_FEATURES}")
    print(f"Feature count      : {args.min_features}–{args.max_features} per part")
    print(f"Topology QA        : min face area {args.min_face_area} mm², reject orphans")
    print(f"Stock policy       : {'turning+cylinder OK' if args.allow_turning else 'box milling only'}")

    jobs = [
        (
            i,
            args.seed + i,
            args.out,
            args.min_features,
            args.max_features,
            args.cube,
            args.dim_mode,
            args.stock_mode,
            args.allow_turning,
            args.min_face_area,
            args.max_attempts,
        )
        for i in range(args.start, args.start + args.num)
    ]

    ok = 0
    if args.workers <= 1:
        results = [_worker(j) for j in jobs]
    else:
        with Pool(args.workers) as pool:
            results = pool.map(_worker, jobs)

    for line in results:
        if line.startswith("OK"):
            ok += 1
        else:
            print(line)

    print(f"Done: {ok}/{args.num} parts generated into {args.out}")

    if not args.no_stats and ok > 0:
        emit_dataset_stats(args.out)


if __name__ == "__main__":
    main()
