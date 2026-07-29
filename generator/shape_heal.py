"""Heal solids after boolean ops to drop internal shells and fix tolerances."""

from __future__ import annotations

from OCC.Core.BRepBndLib import brepbndlib
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.ShapeFix import ShapeFix_Shape, ShapeFix_Solid
from OCC.Core.TopAbs import TopAbs_SOLID
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopoDS import TopoDS_Shape, topods


def shape_bbox(shape: TopoDS_Shape) -> tuple[float, float, float, float, float, float]:
    box = Bnd_Box()
    brepbndlib.Add(shape, box)
    return box.Get()


def heal_solid(shape: TopoDS_Shape) -> TopoDS_Shape:
    """Run ShapeFix on a solid to remove internal shells and tighten tolerances."""
    fixer = ShapeFix_Shape(shape)
    fixer.Perform()
    healed = fixer.Shape()

    exp = TopExp_Explorer(healed, TopAbs_SOLID)
    if exp.More():
        solid = topods.Solid(exp.Current())
        sfix = ShapeFix_Solid(solid)
        sfix.Perform()
        healed = sfix.Solid()

    fixer2 = ShapeFix_Shape(healed)
    fixer2.Perform()
    return fixer2.Shape()
