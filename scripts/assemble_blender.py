"""Grid-assemble STEP parts into a Blender scene (.blend + optional PNG).

Meshes each placed part with OpenCASCADE, then builds a clean grid scene in Blender
(floor + grid lines + isometric camera), similar to a robotics showcase layout.

Example:
    python scripts/assemble_blender.py --in ./output/step --out ./output/step/gallery_grid.blend
    python scripts/assemble_blender.py --in ./output/dataset_30k/step --max-parts 100 --cols 10 --render
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
from OCC.Core.StlAPI import StlAPI_Writer

from assemble_steps import _is_generated_assembly, plan_grid_placements


def _mesh_linear_deflection(width: float, depth: float, height: float) -> float:
    span = max(width, depth, height, 1.0)
    return max(0.15, min(1.5, span / 80.0))


def write_shape_stl(shape, path: Path, *, linear_deflection: float) -> None:
    mesher = BRepMesh_IncrementalMesh(shape, linear_deflection, False, 0.5, True)
    mesher.Perform()
    writer = StlAPI_Writer()
    writer.SetASCIIMode(False)
    if not writer.Write(shape, str(path)):
        raise RuntimeError(f"STL write failed: {path}")


def find_blender(explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return p
        raise SystemExit(f"Blender not found at: {explicit}")

    env = os.environ.get("BLENDER_EXE") or os.environ.get("BLENDER_PATH")
    if env and Path(env).is_file():
        return Path(env)

    found = shutil.which("blender")
    if found:
        return Path(found)

    candidates = [
        Path(r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"),
        Path(r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"),
        Path(r"C:\Program Files\Blender Foundation\Blender 4.4\blender.exe"),
        Path(r"C:\Program Files\Blender Foundation\Blender 4.3\blender.exe"),
        Path(r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"),
        Path(r"C:\Program Files\Blender Foundation\Blender 4.1\blender.exe"),
        Path(r"C:\Program Files\Blender Foundation\Blender 3.6\blender.exe"),
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description="Build a Blender grid scene from STEP parts.")
    ap.add_argument("--in", dest="input_dir", required=True, help="Folder with *.step parts")
    ap.add_argument("--out", required=True, help="Output .blend path")
    ap.add_argument("--blender", default=None, help="Path to blender.exe (or set BLENDER_EXE)")
    ap.add_argument("--cell-size", type=float, default=None, help="Minimum cell size in mm")
    ap.add_argument("--gap", type=float, default=5.0, help="Gap between cells in mm")
    ap.add_argument("--cols", type=int, default=None, help="Grid columns")
    ap.add_argument("--no-center", action="store_true", help="Align parts to cell corner")
    ap.add_argument("--max-parts", type=int, default=None, help="Limit number of parts")
    ap.add_argument("--pattern", default="*.step", help="Glob pattern")
    ap.add_argument("--render", action="store_true", help="Also write a PNG preview next to .blend")
    ap.add_argument("--keep-meshes", action="store_true", help="Keep intermediate STL folder")
    args = ap.parse_args()

    input_dir = Path(args.input_dir).resolve()
    if not input_dir.is_dir():
        raise SystemExit(f"Not a directory: {input_dir}")

    files = sorted(p for p in input_dir.glob(args.pattern) if not _is_generated_assembly(p))
    if args.max_parts is not None:
        files = files[: args.max_parts]
    if not files:
        raise SystemExit(f"No files matching {args.pattern!r} in {input_dir}")

    out_blend = Path(args.out).resolve()
    out_blend.parent.mkdir(parents=True, exist_ok=True)
    mesh_dir = out_blend.with_suffix(".meshes")
    if mesh_dir.exists():
        shutil.rmtree(mesh_dir)
    mesh_dir.mkdir(parents=True)

    print(f"Meshing {len(files)} parts from {input_dir}")
    placed_parts, manifest, ncol, nrow, cell_w, cell_d = plan_grid_placements(
        files,
        cell_size=args.cell_size,
        gap=args.gap,
        cols=args.cols,
        center_in_cell=not args.no_center,
    )

    for (name, shape), part in zip(placed_parts, manifest, strict=True):
        w, d, h = part["part_size_mm"]
        stl_path = mesh_dir / f"{Path(name).stem}.stl"
        write_shape_stl(shape, stl_path, linear_deflection=_mesh_linear_deflection(w, d, h))
        part["stl"] = stl_path.name

    footprint = manifest[-1]["bbox_max_xyz"] if manifest else [0.0, 0.0, 0.0]
    scene_meta = {
        "input_dir": str(input_dir),
        "blend_out": str(out_blend),
        "mesh_dir": str(mesh_dir),
        "num_parts": len(files),
        "grid_cols": ncol,
        "grid_rows": nrow,
        "cell_pitch_mm": {"x": cell_w, "y": cell_d},
        "gap_mm": args.gap,
        "center_in_cell": not args.no_center,
        "footprint_mm": {"x": footprint[0], "y": footprint[1], "z": footprint[2]},
        "parts": manifest,
    }
    meta_path = out_blend.with_suffix(".scene.json")
    meta_path.write_text(json.dumps(scene_meta, indent=2), encoding="utf-8")

    blender = find_blender(args.blender)
    bpy_script = Path(__file__).with_name("blender_build_grid_scene.py")
    render_path = out_blend.with_suffix(".png") if args.render else None

    if blender is None:
        print("Blender not found.")
        print("  Install Blender or pass --blender C:\\path\\to\\blender.exe")
        print(f"  Meshes + scene manifest ready at:\n    {mesh_dir}\n    {meta_path}")
        print("  Then run:")
        print(
            f'    blender --background --python "{bpy_script}" -- '
            f'--meta "{meta_path}"'
            + (f' --render "{render_path}"' if render_path else "")
        )
        return

    cmd = [
        str(blender),
        "--background",
        "--python",
        str(bpy_script),
        "--",
        "--meta",
        str(meta_path),
    ]
    if render_path is not None:
        cmd.extend(["--render", str(render_path)])

    print(f"Running Blender: {blender}")
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        raise SystemExit(f"Blender failed with exit code {result.returncode}")

    if not args.keep_meshes:
        shutil.rmtree(mesh_dir, ignore_errors=True)

    print(f"Saved {out_blend}")
    if render_path and render_path.is_file():
        print(f"Saved {render_path}")
    print(f"Manifest: {meta_path}")


if __name__ == "__main__":
    main()
