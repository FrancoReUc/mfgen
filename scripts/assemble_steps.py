"""Pack many part STEP files into one visual assembly (grid layout).

Each input part stays a separate solid, translated side-by-side — not boolean-merged.
Useful for reviewing the feature gallery or a sample of generated parts in one viewer.

Example:
    python scripts/assemble_steps.py --in ./output/step --out ./output/step/gallery_assembly.step
    python scripts/assemble_steps.py --in ./output/dataset_30k/step --max-parts 100 --cols 10
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from OCC.Core.BRep import BRep_Builder
from OCC.Core.BRepBndLib import brepbndlib
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.gp import gp_Trsf, gp_Vec
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.Interface import Interface_Static
from OCC.Core.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCC.Core.TopoDS import TopoDS_Compound, TopoDS_Shape


def read_step(path: Path) -> TopoDS_Shape:
    reader = STEPControl_Reader()
    status = reader.ReadFile(str(path))
    if status != IFSelect_RetDone:
        raise RuntimeError(f"STEP read failed ({status}): {path}")
    reader.TransferRoots()
    return reader.OneShape()


def bbox_bounds(shape: TopoDS_Shape) -> tuple[float, float, float, float, float, float]:
    box = Bnd_Box()
    brepbndlib.Add(shape, box)
    return box.Get()


def normalize_to_origin(shape: TopoDS_Shape) -> TopoDS_Shape:
    """Move shape so its axis-aligned bbox minimum sits at (0,0,0)."""
    xmin, ymin, zmin, _, _, _ = bbox_bounds(shape)
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(-xmin, -ymin, -zmin))
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def translate_shape(shape: TopoDS_Shape, dx: float, dy: float, dz: float) -> TopoDS_Shape:
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(dx, dy, dz))
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def write_step(path: Path, shape: TopoDS_Shape) -> None:
    writer = STEPControl_Writer()
    Interface_Static.SetCVal("write.step.schema", "AP203")
    writer.Transfer(shape, STEPControl_AsIs)
    if not writer.Write(str(path)):
        raise RuntimeError(f"STEP write failed: {path}")


def _is_generated_assembly(path: Path) -> bool:
    name = path.name.lower()
    return name.startswith("assembly") or name.endswith("_assembly.step")


def plan_grid_placements(
    step_files: list[Path],
    *,
    cell_size: float | None,
    gap: float,
    cols: int | None,
    center_in_cell: bool,
) -> tuple[list[tuple[str, TopoDS_Shape]], list[dict], int, int, float, float]:
    """Load STEP parts, place on a uniform grid, return individual placed solids."""
    if not step_files:
        raise ValueError("No STEP files to assemble.")

    ncol = cols if cols is not None else max(1, int(math.ceil(math.sqrt(len(step_files)))))

    entries: list[dict] = []
    max_w = max_d = max_h = 0.0

    for path in step_files:
        shape = normalize_to_origin(read_step(path))
        xmin, ymin, zmin, xmax, ymax, zmax = bbox_bounds(shape)
        width = xmax - xmin
        depth = ymax - ymin
        height = zmax - zmin
        max_w = max(max_w, width)
        max_d = max(max_d, depth)
        max_h = max(max_h, height)
        entries.append(
            {
                "path": path,
                "shape": shape,
                "width": width,
                "depth": depth,
                "height": height,
            }
        )

    cell_w = max(max_w, cell_size or 0.0) + gap
    cell_d = max(max_d, cell_size or 0.0) + gap

    placed_parts: list[tuple[str, TopoDS_Shape]] = []
    manifest: list[dict] = []

    for index, entry in enumerate(entries):
        row = index // ncol
        col = index % ncol
        cell_x = col * cell_w
        cell_y = row * cell_d

        if center_in_cell:
            origin_x = cell_x + (cell_w - gap - entry["width"]) / 2.0
            origin_y = cell_y + (cell_d - gap - entry["depth"]) / 2.0
        else:
            origin_x = cell_x + gap / 2.0
            origin_y = cell_y + gap / 2.0

        placed = translate_shape(entry["shape"], origin_x, origin_y, 0.0)
        placed_parts.append((entry["path"].name, placed))

        manifest.append(
            {
                "index": index,
                "file": entry["path"].name,
                "row": row,
                "col": col,
                "cell_pitch_mm": [cell_w, cell_d],
                "part_size_mm": [entry["width"], entry["depth"], entry["height"]],
                "origin_xyz": [origin_x, origin_y, 0.0],
                "bbox_max_xyz": [origin_x + entry["width"], origin_y + entry["depth"], entry["height"]],
            }
        )

    nrow = int(math.ceil(len(step_files) / ncol))
    return placed_parts, manifest, ncol, nrow, cell_w, cell_d


def assemble_grid(
    step_files: list[Path],
    *,
    cell_size: float | None,
    gap: float,
    cols: int | None,
    center_in_cell: bool,
) -> tuple[TopoDS_Compound, list[dict]]:
    placed_parts, manifest, _, _, _, _ = plan_grid_placements(
        step_files,
        cell_size=cell_size,
        gap=gap,
        cols=cols,
        center_in_cell=center_in_cell,
    )

    compound = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(compound)
    for _, placed in placed_parts:
        builder.Add(compound, placed)

    return compound, manifest


def main() -> None:
    ap = argparse.ArgumentParser(description="Grid-assemble STEP parts into one file.")
    ap.add_argument("--in", dest="input_dir", required=True, help="Folder with *.step parts")
    ap.add_argument(
        "--out",
        default=None,
        help="Output STEP path (default: <input_dir>/assembly_grid.step)",
    )
    ap.add_argument(
        "--cell-size",
        type=float,
        default=None,
        help="Minimum cell interior size in mm (default: auto from largest part bbox)",
    )
    ap.add_argument("--gap", type=float, default=5.0, help="Gap between cells (mm)")
    ap.add_argument("--cols", type=int, default=None, help="Grid columns (default: ~sqrt(n))")
    ap.add_argument(
        "--no-center",
        action="store_true",
        help="Align parts to cell corner instead of centering in each cell",
    )
    ap.add_argument("--max-parts", type=int, default=None, help="Limit number of parts (sorted by name)")
    ap.add_argument("--pattern", default="*.step", help="Glob pattern inside input dir")
    args = ap.parse_args()

    input_dir = Path(args.input_dir).resolve()
    if not input_dir.is_dir():
        raise SystemExit(f"Not a directory: {input_dir}")

    files = sorted(p for p in input_dir.glob(args.pattern) if not _is_generated_assembly(p))
    if args.max_parts is not None:
        files = files[: args.max_parts]
    if not files:
        raise SystemExit(f"No files matching {args.pattern!r} in {input_dir}")

    out_path = Path(args.out).resolve() if args.out else input_dir / "assembly_grid.step"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Assembling {len(files)} parts from {input_dir}")
    print(
        f"  cell={'auto' if args.cell_size is None else args.cell_size}mm"
        f"  gap={args.gap}mm  cols={args.cols or 'auto'}"
        f"  center={'no' if args.no_center else 'yes'}"
    )

    compound, manifest = assemble_grid(
        files,
        cell_size=args.cell_size,
        gap=args.gap,
        cols=args.cols,
        center_in_cell=not args.no_center,
    )

    write_step(out_path, compound)

    ncol = args.cols if args.cols is not None else max(1, int(math.ceil(math.sqrt(len(files)))))
    nrow = int(math.ceil(len(files) / ncol))
    pitch = manifest[0]["cell_pitch_mm"] if manifest else [0.0, 0.0]
    footprint = (
        [manifest[-1]["bbox_max_xyz"][i] for i in range(3)] if manifest else [0.0, 0.0, 0.0]
    )

    meta = {
        "input_dir": str(input_dir),
        "output_step": str(out_path),
        "num_parts": len(files),
        "grid_cols": ncol,
        "grid_rows": nrow,
        "cell_pitch_mm": {"x": pitch[0], "y": pitch[1]},
        "cell_size_min_mm": args.cell_size,
        "gap_mm": args.gap,
        "center_in_cell": not args.no_center,
        "footprint_mm": {"x": footprint[0], "y": footprint[1], "z": footprint[2]},
        "parts": manifest,
    }
    meta_path = out_path.with_suffix(".assembly.json")
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print(f"Saved {out_path}")
    print(f"  grid {ncol} x {nrow}  footprint ~{footprint[0]:.0f} x {footprint[1]:.0f} x {footprint[2]:.0f} mm")
    print(f"  manifest: {meta_path}")


if __name__ == "__main__":
    main()
