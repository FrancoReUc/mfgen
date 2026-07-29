"""Export one showcase part with every island profile variant.

Five blind pockets in a row on a single stock bar:
  cylinder | box | hex polygon | star | organic

Run:
    python make_island_showcase.py
    python make_island_showcase.py --out ./output
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from extract.geometry import extract_faces
from export.json_writer import write_detailed_json
from export.step_writer import write_step_with_labels
from generator.island_tools import ISLAND_KINDS, build_island_showcase_labeled
from generator.stock import StockDims

PART_ID = "island_variants.step"


def main() -> None:
    ap = argparse.ArgumentParser(description="Island profile showcase (all variants on one part).")
    ap.add_argument("--out", type=str, default="./output")
    args = ap.parse_args()

    out = Path(args.out)
    step_dir = out / "step"
    json_dir = out / "json"
    step_dir.mkdir(parents=True, exist_ok=True)
    json_dir.mkdir(parents=True, exist_ok=True)

    dims = StockDims(dx=105.0, dy=40.0, dz=14.0, shape="box")
    labeled = build_island_showcase_labeled(dims)
    records = extract_faces(labeled.shape, labeled.labels)

    stem = PART_ID[:-5]
    write_step_with_labels(str(step_dir / PART_ID), labeled.shape, labeled.labels)
    write_detailed_json(json_dir, PART_ID, records)

    counts = Counter(r["label"] for r in records)
    groups = Counter(r["feature_group_id"] for r in records if r["label"] != "stock")

    print(f"Part: {PART_ID}")
    print(f"Stock: {dims.dx} x {dims.dy} x {dims.dz} mm")
    print(f"Variants ({len(ISLAND_KINDS)}): {', '.join(ISLAND_KINDS)}")
    print(f"STEP: {step_dir / PART_ID}")
    print(f"JSON: {json_dir / f'{stem}_detailed.json'}")
    print(f"Total faces: {len(records)}")
    print(f"Label counts: {dict(counts)}")
    print(f"Feature groups: {dict(groups)}")


if __name__ == "__main__":
    main()
