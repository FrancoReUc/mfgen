"""Write a STEP file with the ground-truth label baked into each face name.

This mirrors MFCAD++: the integer class index is stored as the name of every
ADVANCED_FACE, so the labels can be recovered later directly from the STEP
(see Siemens NX/MFCAD/occ/extract_label_from_MFCADPP.py).
"""

from __future__ import annotations

from typing import List, Tuple

from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.Interface import Interface_Static
from OCC.Core.STEPConstruct import stepconstruct
from OCC.Core.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCC.Core.TCollection import TCollection_HAsciiString
from OCC.Core.TopLoc import TopLoc_Location
from OCC.Core.TopoDS import TopoDS_Shape

from generator.occ_utils import list_faces
from labels import ALL_LABEL_NAMES

# Full vocabulary index for STEP face names (extends GNN-16 encoder).
STEP_NAME_TO_INDEX = {name: i for i, name in enumerate(ALL_LABEL_NAMES)}


def step_index_of(label_name: str) -> int:
    if label_name not in STEP_NAME_TO_INDEX:
        raise KeyError(f"Unknown feature label for STEP export: {label_name!r}")
    return STEP_NAME_TO_INDEX[label_name]


def write_step_with_labels(
    path: str,
    shape: TopoDS_Shape,
    labels: List[Tuple[str, str]],
) -> bool:
    writer = STEPControl_Writer()
    Interface_Static.SetCVal("write.step.schema", "AP203")
    writer.Transfer(shape, STEPControl_AsIs)

    finderp = writer.WS().TransferWriter().FinderProcess()
    loc = TopLoc_Location()
    faces = list_faces(shape)
    for face, (label_name, _group) in zip(faces, labels):
        item = stepconstruct.FindEntity(finderp, face, loc)
        if item is None:
            continue
        item.SetName(TCollection_HAsciiString(str(step_index_of(label_name))))

    return writer.Write(path) == IFSelect_RetDone
