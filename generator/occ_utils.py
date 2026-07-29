"""Small OpenCASCADE helpers shared across MFGEN."""

from __future__ import annotations

from typing import List

from OCC.Core.TopoDS import TopoDS_Face, TopoDS_Shape, topods
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopTools import TopTools_ListIteratorOfListOfShape


def list_to_faces(shape_list) -> List[TopoDS_Face]:
    """Convert a TopTools_ListOfShape into a Python list of faces."""
    out: List[TopoDS_Face] = []
    it = TopTools_ListIteratorOfListOfShape(shape_list)
    while it.More():
        out.append(topods.Face(it.Value()))
        it.Next()
    return out


def list_faces(shape: TopoDS_Shape) -> List[TopoDS_Face]:
    """Return all faces of a shape in a stable exploration order."""
    faces: List[TopoDS_Face] = []
    exp = TopExp_Explorer(shape, TopAbs_FACE)
    while exp.More():
        faces.append(topods.Face(exp.Current()))
        exp.Next()
    return faces


def same_index(face: TopoDS_Face, face_list: List[TopoDS_Face]) -> int:
    """Index of `face` in `face_list` using IsSame (orientation-independent).

    Returns -1 if not found.
    """
    for i, other in enumerate(face_list):
        if face.IsSame(other):
            return i
    return -1


def is_in(face: TopoDS_Face, face_list: List[TopoDS_Face]) -> bool:
    return same_index(face, face_list) >= 0
