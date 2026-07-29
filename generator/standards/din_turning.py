"""DIN / ISO turning dimensions for lathe features (mm).

OD grooves follow DIN 509-style retaining-ring groove proportions.
Finished diameters use the ISO R20 metric turning series.
"""

from __future__ import annotations

from dataclasses import dataclass

# Finished turning OD diameters — ISO R20 subset (common lathe sizes).
TURNING_OD_DIAMETERS: tuple[float, ...] = (
    4.0,
    5.0,
    6.0,
    8.0,
    10.0,
    12.0,
    14.0,
    16.0,
    18.0,
    20.0,
    22.0,
    25.0,
    28.0,
    32.0,
    36.0,
    40.0,
    45.0,
    50.0,
)


@dataclass(frozen=True)
class OdGrooveRow:
    """External OD groove (axial width + radial depth)."""

    width: float
    depth: float


# DIN 509-inspired OD groove sizes (width × depth, mm).
DIN509_OD_GROOVES: tuple[OdGrooveRow, ...] = (
    OdGrooveRow(0.6, 0.35),
    OdGrooveRow(0.8, 0.45),
    OdGrooveRow(1.0, 0.50),
    OdGrooveRow(1.2, 0.60),
    OdGrooveRow(1.5, 0.80),
    OdGrooveRow(2.0, 1.00),
    OdGrooveRow(2.5, 1.20),
    OdGrooveRow(3.0, 1.50),
)
