"""Preferred metric sizes when no single DIN/ISO table applies.

R10 (Renard) for depths/steps; common metric end-mill diameters for pockets/slots.
"""

# ISO 3 R10 series 1.0 … 16.0 mm (1.25× steps).
R10_MM: tuple[float, ...] = (
    1.0,
    1.1,
    1.2,
    1.4,
    1.6,
    1.8,
    2.0,
    2.2,
    2.5,
    2.8,
    3.0,
    3.5,
    4.0,
    4.5,
    5.0,
    5.5,
    6.0,
    7.0,
    8.0,
    9.0,
    10.0,
    11.0,
    12.0,
    14.0,
    16.0,
)

# Common solid-carbide / HSS end-mill diameters (mm).
END_MILL_DIAMETERS: tuple[float, ...] = (
    2.0,
    3.0,
    4.0,
    5.0,
    6.0,
    8.0,
    10.0,
    12.0,
    16.0,
    20.0,
)
