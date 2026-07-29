"""Blender bpy script: import pre-meshed STL grid and build a showcase scene.

Invoked by assemble_blender.py:
    blender --background --python scripts/blender_build_grid_scene.py -- \\
        --meta path/to/scene.json [--render path/to/preview.png]
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path


def _argv_after_double_dash() -> list[str]:
    if "--" not in sys.argv:
        return []
    return sys.argv[sys.argv.index("--") + 1 :]


def _parse_args(argv: list[str]) -> dict:
    out: dict = {}
    i = 0
    while i < len(argv):
        key = argv[i]
        if key in ("--meta", "--render") and i + 1 < len(argv):
            out[key.lstrip("-")] = argv[i + 1]
            i += 2
        else:
            i += 1
    return out


def _clear_scene() -> None:
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = "MILLIMETERS"


def _make_material(name: str, color: tuple[float, float, float, float], metallic: float = 0.0):
    import bpy

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = 0.45
    return mat


def _add_floor(meta: dict) -> None:
    import bpy

    footprint = meta["footprint_mm"]
    pitch = meta["cell_pitch_mm"]
    pad = max(pitch["x"], pitch["y"]) * 0.5
    width = footprint["x"] + pad
    depth = footprint["y"] + pad

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(width / 2.0, depth / 2.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "Floor"
    floor.scale = (width / 2.0, depth / 2.0, 1.0)
    floor.data.materials.append(_make_material("FloorMat", (0.08, 0.08, 0.09, 1.0)))

    mat = floor.active_material
    if mat is not None and mat.use_nodes and mat.node_tree is not None:
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        bsdf = nodes.get("Principled BSDF")
        if bsdf is not None:
            tex = nodes.new("ShaderNodeTexChecker")
            tex.inputs["Scale"].default_value = max(1.0, 80.0 / max(pitch["x"], 1.0))
            tex.inputs["Color1"].default_value = (0.10, 0.10, 0.11, 1.0)
            tex.inputs["Color2"].default_value = (0.16, 0.16, 0.18, 1.0)
            links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])


def _add_grid_lines(meta: dict) -> None:
    import bpy

    cols = meta["grid_cols"]
    rows = meta["grid_rows"]
    pitch_x = meta["cell_pitch_mm"]["x"]
    pitch_y = meta["cell_pitch_mm"]["y"]
    z = 0.05

    curve = bpy.data.curves.new("GridLines", type="CURVE")
    curve.dimensions = "3D"
    polyline = curve.splines.new("POLY")

    points: list[tuple[float, float, float]] = []
    for c in range(cols + 1):
        x = c * pitch_x
        points.extend([(x, 0.0, z), (x, rows * pitch_y, z)])
    for r in range(rows + 1):
        y = r * pitch_y
        points.extend([(0.0, y, z), (cols * pitch_x, y, z)])

    polyline.points.add(len(points) - 1)
    for idx, (x, y, zz) in enumerate(points):
        polyline.points[idx].co = (x, y, zz, 1.0)

    obj = bpy.data.objects.new("GridLines", curve)
    obj.data.bevel_depth = 0.15
    bpy.context.collection.objects.link(obj)

    mat = _make_material("GridLineMat", (0.75, 0.75, 0.78, 1.0))
    obj.data.materials.append(mat)


def _import_parts(meta: dict, mesh_dir: Path) -> None:
    import bpy

    part_mat = _make_material("PartMat", (0.72, 0.74, 0.78, 1.0), metallic=0.05)

    for part in meta["parts"]:
        stl_path = mesh_dir / f"{Path(part['file']).stem}.stl"
        if not stl_path.is_file():
            print(f"Missing mesh: {stl_path}")
            continue
        bpy.ops.wm.stl_import(filepath=str(stl_path))
        obj = bpy.context.selected_objects[0]
        obj.name = Path(part["file"]).stem
        if obj.data.materials:
            obj.data.materials[0] = part_mat
        else:
            obj.data.materials.append(part_mat)


def _setup_camera(meta: dict) -> None:
    import bpy

    footprint = meta["footprint_mm"]
    cx = footprint["x"] / 2.0
    cy = footprint["y"] / 2.0
    span = max(footprint["x"], footprint["y"], footprint["z"], 1.0)

    bpy.ops.object.camera_add(
        location=(cx - span * 0.55, cy - span * 0.85, span * 0.65),
        rotation=(math.radians(62), 0.0, math.radians(-28)),
    )
    cam = bpy.context.active_object
    cam.data.lens = 35
    bpy.context.scene.camera = cam

    bpy.ops.object.light_add(type="SUN", location=(cx, cy, span * 1.5))
    sun = bpy.context.active_object
    sun.data.energy = 2.5
    sun.rotation_euler = (math.radians(48), math.radians(8), math.radians(18))

    bpy.ops.object.light_add(type="AREA", location=(cx - span * 0.4, cy + span * 0.5, span * 0.8))
    fill = bpy.context.active_object
    fill.data.energy = 350
    fill.data.size = span * 0.6


def _setup_world() -> None:
    import bpy

    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.55, 0.62, 0.72, 1.0)
        bg.inputs["Strength"].default_value = 0.35


def main() -> None:
    import bpy

    args = _parse_args(_argv_after_double_dash())
    meta_path = Path(args["meta"]).resolve()
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    mesh_dir = Path(meta["mesh_dir"])

    _clear_scene()
    _add_floor(meta)
    _add_grid_lines(meta)
    _import_parts(meta, mesh_dir)
    _setup_camera(meta)
    _setup_world()

    blend_path = Path(meta["blend_out"])
    blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"Saved blend: {blend_path}")

    render_path = args.get("render")
    if render_path:
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        scene.render.resolution_x = 1920
        scene.render.resolution_y = 1080
        scene.render.filepath = str(Path(render_path).resolve())
        bpy.ops.render.render(write_still=True)
        print(f"Saved render: {render_path}")


if __name__ == "__main__":
    main()
