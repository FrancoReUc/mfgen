"""Stock body (box or cylinder for turning)."""

from __future__ import annotations

from dataclasses import dataclass

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCC.Core.gp import gp_Ax2, gp_Dir, gp_Pnt

from .labeled_shape import LabeledShape
from .occ_utils import list_faces


@dataclass
class StockDims:
    dx: float = 10.0
    dy: float = 10.0
    dz: float = 10.0
    shape: str = "box"  # "box" | "cylinder"
    dim_mode: str = "standards"  # "standards" | "random" | "mixed"

    @property
    def radius(self) -> float:
        return min(self.dx, self.dy) / 2.0

    @property
    def center_xy(self) -> tuple[float, float]:
        return self.dx / 2.0, self.dy / 2.0

    def require_cylinder(self, feature_name: str) -> None:
        if self.shape != "cylinder":
            raise ValueError(
                f"{feature_name} requires cylindrical stock "
                f"(use --stock cylinder or StockDims(..., shape='cylinder'))"
            )


def make_stock(dims: StockDims, origin: gp_Pnt | None = None) -> LabeledShape:
    """Create stock with every face labelled ``stock``."""
    if dims.shape == "cylinder":
        return make_cylindrical_stock(dims)
    pnt = origin if origin is not None else gp_Pnt(0.0, 0.0, 0.0)
    shape = BRepPrimAPI_MakeBox(pnt, dims.dx, dims.dy, dims.dz).Shape()
    n = len(list_faces(shape))
    labels = [("stock", "stock_1")] * n
    return LabeledShape(shape=shape, labels=labels)


def make_cylindrical_stock(dims: StockDims) -> LabeledShape:
    """Cylinder aligned with +Z, centered in the XY bounding box."""
    cx, cy = dims.center_xy
    ax = gp_Ax2(gp_Pnt(cx, cy, 0.0), gp_Dir(0, 0, 1))
    shape = BRepPrimAPI_MakeCylinder(ax, dims.radius, dims.dz).Shape()
    n = len(list_faces(shape))
    labels = [("stock", "stock_1")] * n
    return LabeledShape(shape=shape, labels=labels)
