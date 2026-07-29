"""DIN 6885-UNI 6604 — Passfeder nominal sizes (b, h, L only).

Catalog geometry (chiavette unificate, DIN 6885-UNI 6604):
  * **b** — narrow width of the groove (mm).
  * **h** — extrusion / cut depth into the stock top face (mm).
  * **L** — total length along the long axis, tip-to-tip incl. rounded ends (mm).

Three catalog tables are merged here as ``DIN6885_SECTIONS`` (b×h rows + standard L
values per row).  Tolerances, shaft/hub keyway tables, and Forms C–J executions are
out of scope for MFGEN sizing.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KeySection:
    """One b×h cross-section and its catalog standard lengths L."""

    width_b: float
    height_h: float
    standard_lengths: tuple[float, ...]


@dataclass(frozen=True)
class PassfederDims:
    """One picked (b, h, L) triple that fits the stock."""

    width_b: float
    height_h: float
    length_l: float


def _L(*values: float) -> tuple[float, ...]:
    return tuple(sorted(set(values)))


# DIN 6885-UNI 6604 standard lengths per b×h (catalog tables 1–3 merged).
DIN6885_SECTIONS: tuple[KeySection, ...] = (
    KeySection(3, 3, _L(6, 8, 10, 12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50)),
    KeySection(4, 4, _L(8, 10, 12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50)),
    KeySection(5, 5, _L(8, 10, 12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50, 55, 60)),
    KeySection(6, 4, _L(10, 12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45)),
    KeySection(6, 5, _L(10, 12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45)),
    KeySection(6, 6, _L(10, 12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50, 55, 60, 70, 80, 85)),
    KeySection(8, 5, _L(12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50)),
    KeySection(8, 6, _L(12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50)),
    KeySection(
        8, 7,
        _L(12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50, 55, 60, 70, 80, 90, 100, 110, 140, 160),
    ),
    KeySection(8, 8, _L(15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50, 55, 56)),
    KeySection(
        10, 8,
        _L(15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50, 55, 56, 60, 65, 70, 80, 90, 100, 110, 120),
    ),
    KeySection(10, 10, _L(15, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50, 55, 56, 60, 63)),
    KeySection(
        12, 8,
        _L(15, 20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50, 55, 56, 60, 63, 65, 70, 80, 90, 100, 110, 130, 140, 150),
    ),
    KeySection(12, 12, _L(20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50, 55, 56, 60, 63, 65)),
    KeySection(
        14, 9,
        _L(20, 22, 25, 28, 30, 32, 35, 36, 40, 45, 50, 55, 56, 60, 63, 65, 70, 80, 90, 100, 110, 120, 130, 140, 150),
    ),
    KeySection(14, 14, _L(30, 35, 40, 45, 50, 55, 56, 60, 63, 65, 70, 80, 85, 90, 100, 110)),
    KeySection(
        16, 10,
        _L(30, 35, 40, 45, 50, 55, 56, 60, 63, 65, 70, 80, 85, 90, 100, 110, 120, 130, 140, 150),
    ),
    KeySection(
        18, 11,
        _L(30, 40, 45, 50, 55, 56, 60, 63, 65, 70, 75, 80, 90, 100, 110, 120, 130, 140, 150),
    ),
    KeySection(
        20, 12,
        _L(40, 45, 50, 55, 56, 60, 63, 70, 80, 90, 100, 110, 120, 125, 130, 140, 150),
    ),
    KeySection(
        22, 14,
        _L(50, 55, 60, 63, 70, 80, 90, 100, 110, 120, 125, 130, 140, 150, 160, 180),
    ),
    KeySection(
        24, 14,
        _L(60, 63, 70, 80, 90, 100, 110, 120, 125, 130, 140, 150, 160, 180, 200, 220),
    ),
    KeySection(
        25, 14,
        _L(60, 63, 70, 80, 90, 100, 110, 120, 125, 130, 140, 150, 160, 180, 200, 220),
    ),
    KeySection(
        28, 16,
        _L(55, 60, 70, 80, 90, 100, 110, 120, 125, 130, 140, 145, 150, 160, 180, 200),
    ),
    KeySection(
        32, 18,
        _L(65, 70, 80, 90, 100, 110, 120, 125, 130, 140, 150, 160, 170, 180, 200, 220),
    ),
    KeySection(
        36, 20,
        _L(80, 90, 100, 110, 120, 125, 130, 140, 150, 160, 170, 180, 200, 220, 250, 280),
    ),
    KeySection(
        40, 22,
        _L(70, 90, 100, 110, 120, 125, 130, 140, 150, 160, 180, 200, 220, 240, 250, 280),
    ),
    KeySection(
        45, 25,
        _L(100, 110, 120, 125, 130, 140, 150, 160, 180, 200, 220, 240, 245, 250, 260, 280),
    ),
)

DIN6885_KEY_LENGTHS: tuple[float, ...] = tuple(
    sorted({L for sec in DIN6885_SECTIONS for L in sec.standard_lengths})
)


def section_for_bh(width_b: float, height_h: float) -> KeySection | None:
    for sec in DIN6885_SECTIONS:
        if sec.width_b == width_b and sec.height_h == height_h:
            return sec
    return None
