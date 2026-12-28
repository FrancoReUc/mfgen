"""Generate a single demo part and print a face-by-face ground-truth summary.

Run:
    python make_one.py
    python make_one.py --features rectangular_passage
    python make_one.py --features rectangular_pocket rectangular_passage --seed 7
"""

from __future__ import annotations

import argparse
from pathlib import Path

from generator.features import FEATURE_REGISTRY
from generator.stock import StockDims
from pipeline import generate_part

REQUIRED_KEYS = {
    "id", "plane_nx", "plane_ny", "plane_nz", "plane_px", "plane_py", "plane_pz",
    "area", "aspect_ratio", "neighbors", "nx_cam_ftype", "n_neighbors",
    "min_angle", "max_angle", "perpendicular_neighbors", "label", "feature_group_id",
}


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate one MFGEN demo part.")
    ap.add_argument(
        "--features",
        nargs="+",
        default=["rectangular_passage"],
        help=f"Feature names to apply (available: {sorted(FEATURE_REGISTRY)})",
    )
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--cube", type=float, default=10.0)
    ap.add_argument(
        "--stock",
        choices=("box", "cylinder"),
        default="box",
        help="Stock shape: box (milling) or cylinder (turning)",
    )
    ap.add_argument(
        "--dim-mode",
        choices=("standards", "random", "mixed"),
        default="standards",
        help="Feature sizing: ISO/DIN tables (standards), continuous (random), or mixed",
    )
    ap.add_argument("--part-id", type=str, default="gx_000001.step")
    ap.add_argument("--out", type=str, default="./output")
    args = ap.parse_args()

    for name in args.features:
        if name not in FEATURE_REGISTRY:
            raise SystemExit(f"Unknown feature {name!r}. Choose from: {sorted(FEATURE_REGISTRY)}")

    out = Path(args.out)
    dims = StockDims(dx=args.cube, dy=args.cube, dz=args.cube, shape=args.stock, dim_mode=args.dim_mode)

    labeled, records = generate_part(
        part_id=args.part_id,
        feature_names=args.features,
        dims=dims,
        seed=args.seed,
        step_dir=out / "step",
        json_dir=out / "json",
    )

    print(f"Part: {args.part_id}")
    print(f"Features requested: {args.features}")
    print(f"Total faces: {len(records)}")
    print("-" * 78)
    print(f"{'id':>3} {'label':<22} {'group':<22} {'type':<11} {'area':>9} {'nbrs'}")
    print("-" * 78)
    for r in records:
        print(
            f"{r['id']:>3} {r['label']:<22} {r['feature_group_id']:<22} "
            f"{r['nx_cam_ftype']:<11} {r['area']:>9.2f} {r['neighbors']}"
        )

    label_counts: dict[str, int] = {}
    for r in records:
        missing = REQUIRED_KEYS - set(r.keys())
        assert not missing, f"face {r['id']} missing keys: {missing}"
        label_counts[r["label"]] = label_counts.get(r["label"], 0) + 1

    print("-" * 78)
    print("Ground-truth label counts:", label_counts)

    for feat in args.features:
        # "passfeder" picks one of its forms, so its faces are labelled passfeder_form_*.
        if not any(label == feat or label.startswith(feat + "_form_") for label in label_counts):
            raise SystemExit(f"FAIL: no face labelled {feat!r} — feature may not have cut correctly")

    print("Schema OK - all faces have the required fields.")


if __name__ == "__main__":
    main()
