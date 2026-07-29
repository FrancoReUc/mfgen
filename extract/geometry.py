"""Privileged geometry extraction from the B-rep.

This is the "what does the face look like" half of the pipeline. It computes,
straight from the OpenCASCADE B-rep, the exact same per-face fields used by the
GNN dataset (``labelsRB_detailed``): normals, a point on the face, area, the
neighbour graph, dihedral angle statistics and an aspect ratio.

It does NOT decide labels - those come from the generator's ground truth.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.BRepLProp import BRepLProp_SLProps
from OCC.Core.BRepTools import breptools
from OCC.Core.GProp import GProp_GProps
from OCC.Core.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCC.Core.TopExp import topexp
from OCC.Core.TopoDS import TopoDS_Face, TopoDS_Shape, topods
from OCC.Core.TopTools import TopTools_IndexedDataMapOfShapeListOfShape

from generator.occ_utils import list_faces, list_to_faces, same_index

PERPENDICULAR_TOL_DEG = 5.0


def _surface_type(face: TopoDS_Face) -> Tuple[str, BRepAdaptor_Surface]:
    surf = BRepAdaptor_Surface(face, True)
    t = surf.GetType()
    if t == GeomAbs_Plane:
        return "planar", surf
    if t == GeomAbs_Cylinder:
        return "cylindrical", surf
    return "other", surf


def _normal_and_point(face: TopoDS_Face, surf: BRepAdaptor_Surface):
    umin, umax, vmin, vmax = breptools.UVBounds(face)
    u = 0.5 * (umin + umax)
    v = 0.5 * (vmin + vmax)
    props = BRepLProp_SLProps(surf, u, v, 1, 1e-6)

    pnt = props.Value()
    point = (pnt.X(), pnt.Y(), pnt.Z())

    if props.IsNormalDefined():
        n = props.Normal()
        if face.Orientation() == TopAbs_REVERSED:
            n.Reverse()
        normal = (n.X(), n.Y(), n.Z())
    else:
        normal = (0.0, 0.0, 0.0)
    return normal, point


def _area(face: TopoDS_Face) -> float:
    props = GProp_GProps()
    brepgprop.SurfaceProperties(face, props)
    return props.Mass()


def _aspect_ratio(ftype: str, face: TopoDS_Face) -> float:
    if ftype != "planar":
        return 1.0
    umin, umax, vmin, vmax = breptools.UVBounds(face)
    w = abs(umax - umin)
    h = abs(vmax - vmin)
    lo, hi = min(w, h), max(w, h)
    if lo <= 1e-9:
        return 1.0
    return hi / lo


def _angle_deg(n1, n2) -> float:
    dot = n1[0] * n2[0] + n1[1] * n2[1] + n1[2] * n2[2]
    dot = max(-1.0, min(1.0, dot))
    return math.degrees(math.acos(dot))


def _neighbour_sets(shape: TopoDS_Shape, faces: List[TopoDS_Face]) -> List[set]:
    edge_face_map = TopTools_IndexedDataMapOfShapeListOfShape()
    topexp.MapShapesAndAncestors(shape, TopAbs_EDGE, TopAbs_FACE, edge_face_map)

    neighbours: List[set] = [set() for _ in faces]
    for i in range(1, edge_face_map.Size() + 1):
        flist = edge_face_map.FindFromIndex(i)
        idxs = [same_index(f, faces) for f in list_to_faces(flist)]
        for a in idxs:
            for b in idxs:
                if a >= 0 and b >= 0 and a != b:
                    neighbours[a].add(b)
    return neighbours


def extract_faces(
    shape: TopoDS_Shape,
    labels: List[Tuple[str, str]],
) -> List[Dict]:
    """Return one record per face, matching the labelsRB_detailed schema."""
    faces = list_faces(shape)
    if len(labels) != len(faces):
        raise ValueError("labels/faces length mismatch")

    neighbours = _neighbour_sets(shape, faces)

    normals: List[Tuple[float, float, float]] = []
    points: List[Tuple[float, float, float]] = []
    ftypes: List[str] = []
    for face in faces:
        ftype, surf = _surface_type(face)
        normal, point = _normal_and_point(face, surf)
        normals.append(normal)
        points.append(point)
        ftypes.append(ftype)

    records: List[Dict] = []
    for i, face in enumerate(faces):
        nbrs = sorted(neighbours[i])
        angles = [_angle_deg(normals[i], normals[j]) for j in nbrs]
        min_angle = min(angles) if angles else 0.0
        max_angle = max(angles) if angles else 0.0
        perp = sum(1 for a in angles if abs(a - 90.0) <= PERPENDICULAR_TOL_DEG)

        ftype, _ = _surface_type(face)
        label, group_id = labels[i]
        nx, ny, nz = normals[i]
        px, py, pz = points[i]

        records.append(
            {
                "id": i,
                "plane_nx": round(nx, 3),
                "plane_ny": round(ny, 3),
                "plane_nz": round(nz, 3),
                "plane_px": round(px, 3),
                "plane_py": round(py, 3),
                "plane_pz": round(pz, 3),
                "area": round(_area(face), 3),
                "aspect_ratio": round(_aspect_ratio(ftypes[i], face), 3),
                "neighbors": nbrs,
                "nx_cam_ftype": ftypes[i],
                "n_neighbors": len(nbrs),
                "min_angle": round(min_angle, 3),
                "max_angle": round(max_angle, 3),
                "perpendicular_neighbors": perp,
                "label": label,
                "feature_group_id": group_id,
            }
        )
    return records
