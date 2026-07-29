"""Export orientation-audit cube — all showcase features on every face.

Run:
    python make_showcase_cube.py --also-json
    python make_showcase_cube.py --size 0          # auto (recommended)
    python make_showcase_cube.py --size 3000       # override edge length (mm)
"""

from __future__ import annotations

import argparse
import math
from collections import Counter
from pathlib import Path

from extract.geometry import extract_faces
from export.json_writer import write_detailed_json
from export.step_writer import write_step_with_labels
from generator.placement import FACES
from generator.showcase_cube import (
    GRID_COLS,
    SHOWCASE_FEATURES,
    build_showcase_cube_labeled,
    grid_rows,
    recommended_cube_mm,
)
from generator.stock import StockDims

PART_ID = "showcase_orientation_cube.step"


def main() -> None:
    ap = argparse.ArgumentParser(
        description="All showcase features on every face — orientation audit part."
    )
    ap.add_argument("--out", type=str, default="./output")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument(
        "--size",
        type=float,
        default=0.0,
        help="Cube edge (mm). 0 = auto from feature count (default).",
    )
    ap.add_argument("--also-json", action="store_true")
    args = ap.parse_args()

    out = Path(args.out)
    step_dir = out / "step"
    json_dir = out / "json" if args.also_json else None
    step_dir.mkdir(parents=True, exist_ok=True)
    if json_dir is not None:
        json_dir.mkdir(parents=True, exist_ok=True)

    auto_mm = recommended_cube_mm()
    s = auto_mm if args.size <= 0 else args.size
    dims = StockDims(dx=s, dy=s, dz=s, shape="box", dim_mode="standards")

    print(f"Auto-recommended edge: {auto_mm} mm  ({len(SHOWCASE_FEATURES)} feats × {len(FACES)} faces)")
    print(f"Grid: {GRID_COLS} cols × {grid_rows()} rows per face")
    print(f"Building cube {s} × {s} × {s} mm …")

    labeled = build_showcase_cube_labeled(dims, seed=args.seed)
    records = extract_faces(labeled.shape, labeled.labels)

    stem = PART_ID[:-5]
    write_step_with_labels(str(step_dir / PART_ID), labeled.shape, labeled.labels)
    if json_dir is not None:
        write_detailed_json(json_dir, PART_ID, records)

    counts = Counter(r["label"] for r in records)
    groups = Counter(
        r["feature_group_id"] for r in records if r["label"] not in ("stock",)
    )
    per_face = len(SHOWCASE_FEATURES) * len(FACES)
    expected_groups = per_face + sum(
        1 for _ in FACES for _ in SHOWCASE_FEATURES if True
    )  # island sub-label shares group

    print(f"Part: {PART_ID}")
    print(f"Stock: {s:.0f} × {s:.0f} × {s:.0f} mm")
    print(f"Feature types: {len(SHOWCASE_FEATURES)}  |  Faces: {len(FACES)}  |  Target instances: {per_face}")
    print("Build: round-robin — each feature on all 6 faces before the next")
    print(f"STEP: {step_dir / PART_ID}")
    if json_dir is not None:
        print(f"JSON: {json_dir / f'{stem}_detailed.json'}")
    print("-" * 72)
    print("Feature catalogue (same grid slot on every face):")
    rows = grid_rows()
    for i, name in enumerate(SHOWCASE_FEATURES):
        col, row = i % GRID_COLS, i // GRID_COLS
        print(f"  slot {i:>2}  [{col},{row}]  {name}")
    print("-" * 72)
    print(f"Total B-rep faces: {len(records)}")
    print(f"Feature groups: {len(groups)}  (expect {len(SHOWCASE_FEATURES) * len(FACES)})")
    print(f"Label counts: {dict(counts)}")

    if len(groups) < len(SHOWCASE_FEATURES) * len(FACES):
        print("WARN: fewer groups than expected — some cuts may have failed.")


if __name__ == "__main__":
    main()
