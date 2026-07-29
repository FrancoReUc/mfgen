"""DIN 974-1 (2008) — counterbores for socket-head cap screws (mm).

Reihe 1 (no washers), clearance hole d_h per DIN EN ISO 20273 medium,
counterbore diameter d_1 and depth t for ISO 4762 (DIN 912) head height.

Note: d_h is a **through clearance hole** (Durchgangsloch) per DIN EN ISO 20273.
In ``standards`` mode the pilot extends through the stock.  Nominal screw length
L (DIN912_NOMINAL_LENGTHS) sets blind grip depth in ``random``/``mixed`` mode.

Source: DIN 974-1:2008-02, manufacturing handbook Senkungen §5.3.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CounterboreRow:
    """Coaxial counterbore + pilot through-hole."""

    thread: str
    pilot_d: float  # d_h H13
    cb_diameter: float  # d_1 H13, Reihe 1
    cb_depth: float  # t for ISO 4762
    series: int = 1
    screw_standard: str = "ISO4762"


# DIN 974-1 Reihe 1 + ISO 4762 counterbore depth.
DIN974_COUNTERBORES: tuple[CounterboreRow, ...] = (
    CounterboreRow("M2", 2.4, 4.5, 2.2),
    CounterboreRow("M2.5", 2.9, 5.5, 2.9),
    CounterboreRow("M3", 3.4, 6.5, 3.4),
    CounterboreRow("M4", 4.5, 8.0, 4.5),
    CounterboreRow("M5", 5.5, 10.0, 5.4),
    CounterboreRow("M6", 6.6, 11.0, 6.4),
    CounterboreRow("M8", 9.0, 15.0, 8.4),
    CounterboreRow("M10", 11.0, 18.0, 10.6),
    CounterboreRow("M12", 13.5, 20.0, 12.6),
    CounterboreRow("M14", 15.5, 23.0, 14.6),
    CounterboreRow("M16", 17.5, 26.0, 16.6),
    CounterboreRow("M20", 22.0, 33.0, 20.6),
)

# Nominal screw length L [mm] per thread (ISO 4762 / DIN 912 catalog subset).
DIN912_NOMINAL_LENGTHS: dict[str, tuple[float, ...]] = {
    "M2": (3, 4, 5, 6, 8, 10, 12),
    "M2.5": (3, 4, 5, 6, 8, 10, 12),
    "M3": (4, 5, 6, 8, 10, 12, 16, 20),
    "M4": (5, 6, 8, 10, 12, 16, 20, 25),
    "M5": (6, 8, 10, 12, 16, 20, 25, 30),
    "M6": (8, 10, 12, 16, 20, 25, 30, 35),
    "M8": (10, 12, 16, 20, 25, 30, 35, 40),
    "M10": (12, 16, 20, 25, 30, 35, 40, 45),
    "M12": (16, 20, 25, 30, 35, 40, 45, 50),
    "M14": (20, 25, 30, 35, 40, 45, 50, 55),
    "M16": (20, 25, 30, 35, 40, 45, 50, 60),
    "M20": (25, 30, 35, 40, 45, 50, 60, 70, 80),
}


def nominal_lengths_for(thread: str) -> tuple[float, ...]:
    return DIN912_NOMINAL_LENGTHS.get(thread, (12, 16, 20, 25, 30))


ISO4762_COUNTERBORES = DIN974_COUNTERBORES
