"""Export a labelled part to a JSON the browser viewer can render.

Triangulates every face of a STEP part and attaches its ground-truth label
(matched from the part's ``*_detailed.json`` by face centroid). The result is a
compact JSON of per-face meshes that ``viewer/index.html`` loads to let you
orbit the part and hover faces to read their label.

Examples:
    python scripts/export_viewer.py --part gx_000003 --dataset output/dataset_10k_fixed
    python scripts/export_viewer.py --step path/to.step --json path/to_detailed.json --out part.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
from OCC.Core.GProp import GProp_GProps
from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.TopAbs import TopAbs_REVERSED
from OCC.Core.TopLoc import TopLoc_Location

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from generator.occ_utils import list_faces  # noqa: E402


def read_step(path: Path):
    reader = STEPControl_Reader()
    status = reader.ReadFile(str(path))
    if status != 1:  # IFSelect_RetDone
        raise RuntimeError(f"could not read STEP: {path}")
    reader.TransferRoots()
    return reader.OneShape()


def _face_centroid_area(face) -> Tuple[Tuple[float, float, float], float]:
    props = GProp_GProps()
    brepgprop.SurfaceProperties(face, props)
    c = props.CentreOfMass()
    return (c.X(), c.Y(), c.Z()), props.Mass()


def _triangulate_face(face) -> Optional[Tuple[List[float], List[int]]]:
    loc = TopLoc_Location()
    tri = BRep_Tool.Triangulation(face, loc)
    if tri is None:
        return None
    trsf = loc.Transformation()
    reversed_face = face.Orientation() == TopAbs_REVERSED

    positions: List[float] = []
    for i in range(1, tri.NbNodes() + 1):
        p = tri.Node(i).Transformed(trsf)
        positions.extend([p.X(), p.Y(), p.Z()])

    indices: List[int] = []
    for i in range(1, tri.NbTriangles() + 1):
        n1, n2, n3 = tri.Triangle(i).Get()
        # OCC node ids are 1-based; three.js wants 0-based.
        if reversed_face:
            indices.extend([n1 - 1, n3 - 1, n2 - 1])
        else:
            indices.extend([n1 - 1, n2 - 1, n3 - 1])
    return positions, indices


def _label_lookup(detailed_json: Path) -> List[Tuple[Tuple[float, float, float], str]]:
    data = json.loads(detailed_json.read_text())
    faces = data["faces"] if isinstance(data, dict) and "faces" in data else data
    out = []
    for f in faces:
        c = (f.get("plane_px", 0.0), f.get("plane_py", 0.0), f.get("plane_pz", 0.0))
        out.append((c, f.get("label", "unknown")))
    return out


def _nearest_label(centroid, table) -> str:
    best, best_d = "unknown", None
    for c, lab in table:
        d = (centroid[0] - c[0]) ** 2 + (centroid[1] - c[1]) ** 2 + (centroid[2] - c[2]) ** 2
        if best_d is None or d < best_d:
            best_d, best = d, lab
    return best


def build_viewer_dict(step_path: Path, json_path: Optional[Path] = None,
                      linear_deflection: float = 0.4) -> Dict:
    """Triangulate a part and attach labels; return the viewer dict (no file I/O).

    ``json_path`` is optional: when it is missing (e.g. a brand-new part you want
    to label by hand) every face is returned as ``"unlabeled"``. Face ``id`` is the
    ``list_faces`` enumeration index, which matches the OCC ``*_detailed.json``
    ordering, so hand labels map 1:1 onto the extracted features.
    """
    shape = read_step(step_path)
    BRepMesh_IncrementalMesh(shape, linear_deflection, False, 0.5, True).Perform()
    has_labels = json_path is not None and Path(json_path).is_file()
    table = _label_lookup(json_path) if has_labels else []

    faces_out: List[Dict] = []
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    for i, face in enumerate(list_faces(shape)):
        mesh = _triangulate_face(face)
        if mesh is None:
            continue
        positions, indices = mesh
        centroid, _area = _face_centroid_area(face)
        label = _nearest_label(centroid, table) if table else "unlabeled"
        for k in range(0, len(positions), 3):
            for a in range(3):
                lo[a] = min(lo[a], positions[k + a])
                hi[a] = max(hi[a], positions[k + a])
        faces_out.append({
            "id": i,
            "label": label,
            "centroid": [round(v, 4) for v in centroid],
            "positions": [round(v, 4) for v in positions],
            "indices": indices,
        })

    center = [(lo[a] + hi[a]) / 2.0 for a in range(3)]
    size = max(hi[a] - lo[a] for a in range(3)) if faces_out else 1.0
    return {
        "part_id": step_path.stem,
        "center": center,
        "size": size,
        "faces": faces_out,
    }


def export_viewer_json(step_path: Path, json_path: Path, out_path: Path,
                       linear_deflection: float = 0.4) -> Dict:
    result = build_viewer_dict(step_path, json_path, linear_deflection)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result))
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", help="Part stem, e.g. gx_000003 (with --dataset)")
    ap.add_argument("--dataset", help="Dataset dir containing step/ and json/")
    ap.add_argument("--step", help="Explicit STEP path")
    ap.add_argument("--json", help="Explicit *_detailed.json path")
    ap.add_argument("--out", help="Output viewer JSON path")
    ap.add_argument("--deflection", type=float, default=0.4)
    args = ap.parse_args()

    if args.part and args.dataset:
        ds = Path(args.dataset)
        step_path = ds / "step" / f"{args.part}.step"
        json_path = ds / "json" / f"{args.part}_detailed.json"
        out_path = Path(args.out) if args.out else Path(__file__).resolve().parents[1] / "viewer" / "parts" / f"{args.part}.json"
    elif args.step and args.json:
        step_path = Path(args.step)
        json_path = Path(args.json)
        out_path = Path(args.out) if args.out else step_path.with_suffix(".viewer.json")
    else:
        raise SystemExit("use either --part + --dataset, or --step + --json")

    res = export_viewer_json(step_path, json_path, out_path, args.deflection)
    labels = sorted({f["label"] for f in res["faces"]})
    print(f"wrote {out_path}  ({len(res['faces'])} faces, labels: {labels})")


if __name__ == "__main__":
    main()
