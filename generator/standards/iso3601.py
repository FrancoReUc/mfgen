"""ISO 3601 — O-ring cross-sections and face-seal groove dimensions (mm).

Static face / flange seal (ISO 3601-2): groove width and depth for each
standard cross-section d2.  Radial groove width = outer radius − inner radius.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OringGrooveRow:
    cross_section: float  # d2 — O-ring cord diameter
    groove_width: float   # radial width (OD − ID of groove)
    groove_depth: float  # into sealing surface (~20 % squeeze)


# Static face seal — ISO 3601-1 cross sections + ISO 3601-2 housing (approx.).
ISO3601_FACE_GROOVES: tuple[OringGrooveRow, ...] = (
    OringGrooveRow(1.78, 2.50, 1.42),
    OringGrooveRow(2.00, 2.78, 1.50),
    OringGrooveRow(2.62, 3.60, 2.10),
    OringGrooveRow(3.53, 4.80, 2.82),
    OringGrooveRow(5.33, 7.15, 4.26),
    OringGrooveRow(6.99, 9.40, 5.59),
)
