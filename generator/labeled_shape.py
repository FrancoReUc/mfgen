"""Ground-truth face labelling that survives boolean operations.

The whole point of MFGEN: we never *guess* what a face is. When we cut a
feature into the stock, OpenCASCADE's modification history tells us exactly
which faces of the result came from the original body and which are brand new.
Everything inherited from the body keeps its previous label; everything new is,
by construction, part of the feature we just created.

A `LabeledShape` carries the current B-rep plus one (label, feature_group_id)
tuple per face, kept aligned with `occ_utils.list_faces(shape)` order.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCC.Core.GProp import GProp_GProps
from OCC.Core.TopoDS import TopoDS_Face, TopoDS_Shape, topods

from .occ_utils import list_faces, list_to_faces, same_index
from .shape_heal import heal_solid

LabelTuple = Tuple[str, str]  # (label_name, feature_group_id)


@dataclass
class LabeledShape:
    shape: TopoDS_Shape
    labels: List[LabelTuple]

    def faces(self) -> List[TopoDS_Face]:
        return list_faces(self.shape)

    def __post_init__(self) -> None:
        n = len(list_faces(self.shape))
        if len(self.labels) != n:
            raise ValueError(
                f"label count ({len(self.labels)}) != face count ({n})"
            )


def _modified_images(op, face: TopoDS_Face) -> List[TopoDS_Face]:
    """Faces in the result that `face` became, or [] if deleted."""
    if op.IsDeleted(face):
        return []
    mod = op.Modified(face)
    if mod.Size() == 0:
        # Unchanged: the same face persists in the result.
        return [face]
    return list_to_faces(mod)


def _relabel_after_op(
    op,
    base: LabeledShape,
    result: TopoDS_Shape,
    new_label: LabelTuple,
) -> LabeledShape:
    """Build labels for `result`: inherit from base where possible, else new."""
    base_faces = base.faces()

    # (image_face, inherited_label) for every surviving base face.
    inherited: List[Tuple[TopoDS_Face, LabelTuple]] = []
    for bf, lab in zip(base_faces, base.labels):
        for img in _modified_images(op, bf):
            inherited.append((img, lab))

    inherited_faces = [f for f, _ in inherited]
    inherited_labels = [lab for _, lab in inherited]

    result_faces = list_faces(result)
    out_labels: List[LabelTuple] = []
    for rf in result_faces:
        idx = same_index(rf, inherited_faces)
        if idx >= 0:
            out_labels.append(inherited_labels[idx])
        else:
            # Not traceable to the body -> it was created by this operation.
            out_labels.append(new_label)

    return LabeledShape(shape=result, labels=out_labels)


def _face_signature(face: TopoDS_Face) -> Tuple[str, Tuple[float, float, float], float]:
    """Geometry-only fingerprint of a face: (surface type, centroid, area).

    Healing preserves geometry (it only fixes topology/tolerances), so this
    fingerprint is stable across `heal_solid` even though the face's TShape
    identity is not.
    """
    surf = BRepAdaptor_Surface(face, True)
    t = surf.GetType()
    if t == GeomAbs_Plane:
        tname = "planar"
    elif t == GeomAbs_Cylinder:
        tname = "cylindrical"
    else:
        tname = "other"
    props = GProp_GProps()
    brepgprop.SurfaceProperties(face, props)
    c = props.CentreOfMass()
    return tname, (c.X(), c.Y(), c.Z()), props.Mass()


def _transfer_labels(
    src: LabeledShape, dst_shape: TopoDS_Shape, new_label: LabelTuple
) -> LabeledShape:
    """Carry labels from `src` onto `dst_shape` by matching face geometry.

    Used to move labels across `heal_solid`: identity (`IsSame`) is destroyed by
    ShapeFix, but the geometry (surface type, centroid, area) is not, so we match
    each healed face to the nearest labelled source face.
    """
    src_sig = [_face_signature(f) for f in src.faces()]
    out_labels: List[LabelTuple] = []
    for df in list_faces(dst_shape):
        dtype, dc, darea = _face_signature(df)
        best_i, best_score = -1, None
        for i, (stype, sc, sarea) in enumerate(src_sig):
            if stype != dtype:
                continue
            dist2 = (dc[0] - sc[0]) ** 2 + (dc[1] - sc[1]) ** 2 + (dc[2] - sc[2]) ** 2
            score = dist2 + abs(darea - sarea) * 1e-3
            if best_score is None or score < best_score:
                best_score, best_i = score, i
        out_labels.append(src.labels[best_i] if best_i >= 0 else new_label)
    return LabeledShape(shape=dst_shape, labels=out_labels)


def cut(base: LabeledShape, tool: TopoDS_Shape, new_label: LabelTuple) -> LabeledShape:
    """Subtract `tool` from `base`; new faces get `new_label`."""
    op = BRepAlgoAPI_Cut(base.shape, tool)
    op.Build()
    if not op.IsDone():
        raise RuntimeError("BRepAlgoAPI_Cut failed")
    # Relabel on the RAW boolean result, where OCC's Modified/IsDeleted history
    # still matches by identity, THEN heal and carry labels across the heal.
    raw = _relabel_after_op(op, base, op.Shape(), new_label)
    healed = heal_solid(op.Shape())
    return _transfer_labels(raw, healed, new_label)


def fuse(base: LabeledShape, tool: TopoDS_Shape, new_label: LabelTuple) -> LabeledShape:
    """Add `tool` to `base` (e.g. a boss); new faces get `new_label`."""
    op = BRepAlgoAPI_Fuse(base.shape, tool)
    op.Build()
    if not op.IsDone():
        raise RuntimeError("BRepAlgoAPI_Fuse failed")
    raw = _relabel_after_op(op, base, op.Shape(), new_label)
    healed = heal_solid(op.Shape())
    return _transfer_labels(raw, healed, new_label)


def relabel_after_builder(op, base: LabeledShape, result: TopoDS_Shape, new_label: LabelTuple) -> LabeledShape:
    """Relabel after BRepBuilderAPI_MakeShape ops (chamfer, fillet, prism, …)."""
    return _relabel_after_op(op, base, result, new_label)
