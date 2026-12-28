"""Export one STEP (+ JSON) per registered feature for visual review.

Each part = stock + single feature, fixed seed for reproducibility.

Run:
    python make_feature_gallery.py
    python make_feature_gallery.py --out ./output --seed 42
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from generator.features import FEATURE_REGISTRY
from generator.stock import StockDims
from labels import TURNING_NAMES
from pipeline import generate_part

CYLINDER_FEATURES = set(TURNING_NAMES)


def main() -> None:
    ap = argparse.ArgumentParser(description="One STEP file per machining feature.")
    ap.add_argument("--out", type=str, default="./output")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--cube", type=float, default=10.0)
    ap.add_argument(
        "--also-json",
        action="store_true",
        help="Also write *_detailed.json beside each STEP",
    )
    args = ap.parse_args()

    out = Path(args.out)
    step_dir = out / "step"
    json_dir = out / "json" if args.also_json else None
    step_dir.mkdir(parents=True, exist_ok=True)
    if json_dir is not None:
        json_dir.mkdir(parents=True, exist_ok=True)

    names = sorted(FEATURE_REGISTRY)
    manifest: list[dict] = []
    ok, fail = 0, 0

    print(f"Exporting {len(names)} features to {out}")
    print("-" * 72)

    for i, name in enumerate(names):
        stock_shape = "cylinder" if name in CYLINDER_FEATURES else "box"
        dims = StockDims(
            dx=args.cube,
            dy=args.cube,
            dz=args.cube,
            shape=stock_shape,
        )
        part_id = f"{name}.step"
        seed = args.seed + i

        entry = {
            "feature": name,
            "stock": stock_shape,
            "seed": seed,
            "step": str(step_dir / part_id),
            "status": "ok",
            "face_counts": {},
            "error": None,
        }

        try:
            _, records = generate_part(
                part_id=part_id,
                feature_names=[name],
                dims=dims,
                seed=seed,
                step_dir=step_dir,
                json_dir=json_dir,
            )
            counts: dict[str, int] = {}
            for r in records:
                lab = r["label"]
                counts[lab] = counts.get(lab, 0) + 1
            entry["face_counts"] = counts

            if not any(lab == name or lab.startswith(name + "_form_") for lab in counts):
                raise RuntimeError(f"no face labelled {name!r}")

            ok += 1
            print(f"OK  {name:<28} stock={stock_shape:<8} faces={counts}")
        except Exception as exc:  # noqa: BLE001
            entry["status"] = "fail"
            entry["error"] = str(exc)
            fail += 1
            print(f"FAIL {name:<28} {exc}")

        manifest.append(entry)

    manifest_path = out / "manifest.json"
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "seed_base": args.seed,
                "cube": args.cube,
                "ok": ok,
                "fail": fail,
                "features": manifest,
            },
            f,
            indent=2,
        )

    print("-" * 72)
    print(f"Done: {ok}/{len(names)} STEP files in {step_dir}")
    if fail:
        print(f"Failed: {fail} (see {manifest_path})")
    else:
        print(f"Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
