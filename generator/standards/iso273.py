"""ISO 273 / DIN 338 — metric twist-drill nominal diameters (mm).

CAM tool libraries and shop floors use these discrete sizes, not arbitrary radii.
Source: ISO 273 (preferred drill diameters), common HSS/coated catalogues.
"""

# Nominal drill diameter [mm] — full standard series (subset used when stock is small).
METRIC_DRILL_DIAMETERS: tuple[float, ...] = (
    1.0,
    1.2,
    1.4,
    1.6,
    1.8,
    2.0,
    2.2,
    2.5,
    2.8,
    3.0,
    3.2,
    3.5,
    3.8,
    4.0,
    4.2,
    4.5,
    4.8,
    5.0,
    5.5,
    6.0,
    6.5,
    7.0,
    7.5,
    8.0,
    8.5,
    9.0,
    9.5,
    10.0,
    11.0,
    12.0,
    13.0,
    14.0,
    15.0,
    16.0,
    17.0,
    18.0,
    19.0,
    20.0,
)
