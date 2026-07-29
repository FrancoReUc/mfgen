"""Extract a GNN-ready ``*_detailed.json`` from an external STEP file.

Unlike the generator, an external part has no ground-truth labels. We still need
the per-face geometry (normals, points, area, aspect ratio, neighbour graph and
angle stats) plus a ``stock`` flag on the raw-block outer faces, because the GNN
convexity / neighbour-orientation features are computed relative to the stock
envelope (see ``GNN/demo/neighbor_features.py``).

Stock detection here is a geometric heuristic that mirrors the generator's
axis-aligned block: a planar face whose outward normal is axis-aligned and whose
point sits on the part's axis-aligned bounding box wall is raw stock. Every other
face is left as ``"unknown"`` (its label value never feeds the model - only the
``== "stock"`` test does).

Usage:
    python scripts/extract_external_step.py --step ../EWT1.stp --out ../GNN/data/ewt/EWT1_detailed.json
    python scripts/extract_external_step.py --step ../EWT1.stp --step ../EWT2.stp --out-dir ../GNN/data/ewt
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Tuple

from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib
from OCC.Core.STEPControl import STEPControl_Reader

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extract.geometry import extract_faces  # noqa: E402
from generator.occ_utils import list_faces  # noqa: E402

AXIS_ALIGN_TOL = 0.99   # |n_k| above this => face perpendicular to axis k
WALL_REL_TOL = 5e-3     # point-to-wall distance as fraction of the bbox diagonal


def read_step(path: Path):
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != 1:  # IFSelect_RetDone
        raise RuntimeError(f"could not read STEP: {path}")
    reader.TransferRoots()
    return reader.OneShape()


def part_bbox(shape) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    box = Bnd_Box()
    brepbndlib.Add(shape, box)
    xmin, ymin, zmin, xmax, ymax, zmax = box.Get()
    return (xmin, ymin, zmin), (xmax, ymax, zmax)


def mark_stock_faces(records: List[dict], lo, hi) -> int:
    """Set label='stock' on axis-aligned outer faces; 'unknown' otherwise."""
    diag = max(1e-9, ((hi[0] - lo[0]) ** 2 + (hi[1] - lo[1]) ** 2 + (hi[2] - lo[2]) ** 2) ** 0.5)
    tol = WALL_REL_TOL * diag
    n_stock = 0
    for rec in records:
        rec["label"] = "unknown"
        if rec.get("nx_cam_ftype") != "planar":
            continue
        n = (rec["plane_nx"], rec["plane_ny"], rec["plane_nz"])
        p = (rec["plane_px"], rec["plane_py"], rec["plane_pz"])
        axis = next((k for k in range(3) if abs(n[k]) >= AXIS_ALIGN_TOL), None)
        if axis is None:
            continue
        on_max = n[axis] > 0 and abs(p[axis] - hi[axis]) <= tol
        on_min = n[axis] < 0 and abs(p[axis] - lo[axis]) <= tol
        if on_max or on_min:
            rec["label"] = "stock"
            n_stock += 1
    return n_stock


def extract_part(step_path: Path) -> dict:
    shape = read_step(step_path)
    faces = list_faces(shape)
    placeholder = [("unknown", -1)] * len(faces)
    records = extract_faces(shape, placeholder)
    lo, hi = part_bbox(shape)
    n_stock = mark_stock_faces(records, lo, hi)
    print(f"{step_path.name}: {len(records)} faces, {n_stock} stock faces detected")
    return {"part_id": step_path.stem, "faces": records}


def main() -> None:
    ap = argparse.ArgumentParser(description="Extract GNN-ready JSON from external STEP parts.")
    ap.add_argument("--step", action="append", required=True, help="STEP file (repeatable).")
    ap.add_argument("--out", help="Output JSON path (single --step only).")
    ap.add_argument("--out-dir", help="Output directory; writes <stem>_detailed.json per part.")
    args = ap.parse_args()

    steps = [Path(s).resolve() for s in args.step]
    if args.out and len(steps) == 1:
        targets = [Path(args.out).resolve()]
    elif args.out_dir:
        out_dir = Path(args.out_dir).resolve()
        targets = [out_dir / f"{s.stem}_detailed.json" for s in steps]
    else:
        raise SystemExit("use --out with a single --step, or --out-dir for one/more --step")

    for step_path, target in zip(steps, targets):
        data = extract_part(step_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"  wrote {target}")


if __name__ == "__main__":
    main()
