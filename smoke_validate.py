"""Fast validation harness — catch generator bugs without writing 100+ STEP files.

Run after code changes (seconds, not hours):

    python smoke_validate.py
    python smoke_validate.py --workers 8
    python smoke_validate.py --write-gallery   # also refresh output/step/*.step

Tiers:
  1. solo   — each feature alone on stock (like gallery, no disk I/O)
  2. faces  — box features × 6 seeds (placement variety)
  3. through — passage pairs (parallel, no intersection)
"""

from __future__ import annotations

import argparse
import random
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from typing import List, Sequence

from generator.build_context import PartBuildContext, Y_THROUGH_FEATURES
from generator.features import FEATURE_REGISTRY
from generator.stock import StockDims
from labels import TURNING_NAMES
from pipeline import build_labeled_part
from validate.part_quality import validate_face_records, validate_feature_combo

CYLINDER_FEATURES = frozenset(TURNING_NAMES)
SKIP_SOLO = frozenset()  # features that always need composite stock — none currently

THROUGH_PAIR = ["freeform_passage", "rectangular_passage"]
THROUGH_TRIPLET = ["rectangular_passage", "hexagonal_passage", "blind_hole"]


@dataclass
class Case:
    tier: str
    name: str
    features: List[str]
    seed: int
    stock: str = "box"
    intersect_prob: float | None = None  # deprecated, kept for Case compat


def _cases() -> List[Case]:
    out: List[Case] = []
    for i, name in enumerate(sorted(FEATURE_REGISTRY)):
        if name in SKIP_SOLO:
            continue
        stock = "cylinder" if name in CYLINDER_FEATURES else "box"
        out.append(Case("solo", name, [name], 1000 + i, stock))

    for i, name in enumerate(sorted(FEATURE_REGISTRY)):
        cls = FEATURE_REGISTRY[name]
        if not getattr(cls, "uses_face_placement", True) or name in CYLINDER_FEATURES:
            continue
        for seed in range(6):
            out.append(Case("faces", f"{name}@s{seed}", [name], 2000 + i * 10 + seed))

    for seed in (3001, 3002):
        out.append(
            Case(
                "through",
                f"pair_parallel@{seed}",
                THROUGH_PAIR.copy(),
                seed,
            )
        )
    out.append(Case("through", "triplet_parallel", THROUGH_TRIPLET, 3004))

    # Fixed multi-feature smoke (5 features, no random sampler).
    out.append(
        Case(
            "combo",
            "dense_5",
            [
                "hexagonal_pocket",
                "through_hole",
                "rectangular_blind_step",
                "counterbore_hole",
                "rib",
            ],
            4001,
        )
    )
    return out


def _run_case(case: Case, cube: float, dim_mode: str, min_area: float) -> tuple[Case, str | None]:
    combo_err = validate_feature_combo(case.features)
    if combo_err:
        return case, f"combo: {combo_err[0]}"

    rng = random.Random(case.seed)
    dims = StockDims(
        dx=cube * 4 if case.stock == "box" else cube,
        dy=cube * 4 if case.stock == "box" else cube,
        dz=cube * 3 if case.stock == "box" else cube,
        shape=case.stock,
        dim_mode=dim_mode,
    )
    ctx = PartBuildContext()

    try:
        _, records = build_labeled_part(case.features, dims, rng, build_ctx=ctx)
    except Exception as exc:  # noqa: BLE001
        return case, f"build: {exc}"

    for feat in case.features:
        if feat not in CYLINDER_FEATURES and sum(1 for r in records if r["label"] == feat) == 0:
            return case, f"no faces labelled {feat!r}"

    topo = validate_face_records(records, min_area=min_area)
    if topo:
        return case, topo[0]
    return case, None


def main() -> None:
    ap = argparse.ArgumentParser(description="Fast MFGEN smoke validation (no STEP by default).")
    ap.add_argument("--cube", type=float, default=10.0)
    ap.add_argument("--dim-mode", choices=("standards", "random", "mixed"), default="mixed")
    ap.add_argument("--min-face-area", type=float, default=3.0)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--tier", choices=("solo", "faces", "through", "combo", "all"), default="all")
    args = ap.parse_args()

    cases = [c for c in _cases() if args.tier == "all" or c.tier == args.tier]
    print(f"Smoke validate: {len(cases)} cases, workers={args.workers}")
    print("-" * 72)

    failures: list[tuple[str, str, str]] = []
    ok = 0

    if args.workers <= 1:
        results = [_run_case(c, args.cube, args.dim_mode, args.min_face_area) for c in cases]
    else:
        results = []
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futs = [
                pool.submit(_run_case, c, args.cube, args.dim_mode, args.min_face_area)
                for c in cases
            ]
            for fut in as_completed(futs):
                results.append(fut.result())

    for case, err in sorted(results, key=lambda x: (x[0].tier, x[0].name)):
        if err:
            failures.append((case.tier, case.name, err))
            print(f"FAIL [{case.tier}] {case.name}: {err}")
        else:
            ok += 1

    print("-" * 72)
    print(f"Done: {ok}/{len(cases)} passed, {len(failures)} failed")
    if failures:
        by_tier: dict[str, int] = {}
        for tier, _, _ in failures:
            by_tier[tier] = by_tier.get(tier, 0) + 1
        print("Failures by tier:", by_tier)
        sys.exit(1)


if __name__ == "__main__":
    main()
