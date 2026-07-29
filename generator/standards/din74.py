"""DIN 74 — countersinks for countersunk head screws (mm).

Form F: hexagon socket countersunk head screws (DIN EN ISO 10642), 90° ± 1°.
Clearance hole d_1 H13 (medium per DIN EN ISO 20273), mouth diameter d_2,
countersink depth t_1.

Note: d_1 is a **through-hole** (Durchgangsloch) in DIN 74 — it is not a shallow
blind stub.  Nominal screw length L (ISO 4762 / DIN 912 tables) governs how far
the shank extends when a blind hole is modelled in ``random`` mode.

Source: DIN 74:2003-04 Form F, handbook Senkungen §5.3.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CountersinkRow:
    """Countersink + pilot hole."""

    thread: str
    pilot_d: float  # d_1 H13
    cs_diameter: float  # d_2 H13
    sink_depth: float  # t_1
    angle_deg: float = 90.0
    form: str = "F"


# DIN 74 Form F — ISO 10642 countersunk socket screws.
DIN74_FORM_F_COUNTERSINKS: tuple[CountersinkRow, ...] = (
    CountersinkRow("M3", 3.4, 6.9, 1.8),
    CountersinkRow("M4", 4.5, 9.2, 2.3),
    CountersinkRow("M5", 5.5, 11.5, 3.0),
    CountersinkRow("M6", 6.6, 13.7, 3.6),
    CountersinkRow("M8", 9.0, 18.3, 4.6),
    CountersinkRow("M10", 11.0, 22.7, 5.9),
    CountersinkRow("M12", 13.5, 27.2, 6.9),
    CountersinkRow("M14", 15.5, 31.2, 7.8),
    CountersinkRow("M16", 17.5, 34.0, 8.2),
    CountersinkRow("M20", 22.0, 40.7, 9.4),
)

# Backward-compatible alias.
ISO10642_COUNTERSINKS = DIN74_FORM_F_COUNTERSINKS
