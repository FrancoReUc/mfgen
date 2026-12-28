"""Machining-feature label vocabulary for MFGEN.

Ground-truth labels are assigned at creation time (never rule-based).

FEATURE_NAMES — 16 classes aligned with GNN/checkpoints/label_encoder.json.
MFCAD_EXTENDED — remaining MFCAD++ classes (full 24-feature parity).
MFGEN_NAMES — original features beyond MFCAD++.
"""

from __future__ import annotations

STOCK = "stock"

# --- 16 classes (MFCAD / GNN training set) ---
FEATURE_NAMES = [
    "stock",                      # 0
    "chamfer",                    # 1
    "hexagonal_passage",          # 2
    "hexagonal_pocket",           # 3
    "rectangular_blind_slot",     # 4
    "rectangular_blind_step",     # 5
    "rectangular_passage",        # 6
    "rectangular_pocket",         # 7
    "rectangular_through_slot",   # 8
    "rectangular_through_step",   # 9
    "slanted_through_step",       # 10
    "triangular_blind_step",      # 11
    "triangular_passage",         # 12
    "triangular_pocket",          # 13
    "triangular_through_slot",    # 14
    "two_sided_through_step",     # 15
]

# --- MFCAD++ full set (9 classes beyond the GNN-16) ---
MFCAD_EXTENDED_NAMES = [
    "through_hole",
    "blind_hole",
    "circular_through_slot",
    "circular_end_pocket",
    "circular_blind_step",
    "v_circular_end_blind_slot",
    "h_circular_end_blind_slot",
    "Oring",
    "round",
]

# --- ISO 14649 / STEP-NC hole & pocket extensions (Phase H–I) ---
ISO14649_NAMES = [
    "counterbore_hole",
    "countersink_hole",
    "counterdrilled_hole",
    "taper_hole",
    "boss",
    "island",
    "pocket_with_island",
    "t_slot",
    "rib",
    "inner_fillet",
]

# --- MFGEN-only features (not in MFCAD++) ---
MFGEN_NAMES = [
    "pentagonal_passage",
    "pentagonal_pocket",
    "freeform_passage",
    "freeform_pocket",
    "pocket_with_chamfer",
    "slanted_through_hole",
    "passfeder_form_a",
    "passfeder_form_b",
    "passfeder_form_c",
]

# Legacy alias — old parts may still carry this label; not sampled in new datasets.
LEGACY_LABEL_ALIASES = frozenset({"passfeder"})

# --- Turning (ISO 14649 / AP238, cylindrical stock) ---
TURNING_NAMES = [
    "outer_round",
    "groove",
    "face_turn",
    "thread",
]

ALL_LABEL_NAMES = [STOCK] + [
    n for n in (
        FEATURE_NAMES[1:]
        + MFCAD_EXTENDED_NAMES
        + ISO14649_NAMES
        + TURNING_NAMES
        + MFGEN_NAMES
    )
]

# Backward compat aliases (old generatox name)
GENERATOX_NAMES = MFGEN_NAMES
FUTURE_FEATURE_NAMES = MFGEN_NAMES

NAME_TO_INDEX = {name: i for i, name in enumerate(FEATURE_NAMES)}
INDEX_TO_NAME = {i: name for i, name in enumerate(FEATURE_NAMES)}


def index_of(name: str) -> int:
    if name not in NAME_TO_INDEX:
        raise KeyError(f"Unknown GNN feature label: {name!r}")
    return NAME_TO_INDEX[name]


def name_of(index: int) -> str:
    if index not in INDEX_TO_NAME:
        raise KeyError(f"Unknown feature index: {index!r}")
    return INDEX_TO_NAME[index]


def is_known_label(name: str) -> bool:
    return name in ALL_LABEL_NAMES or name in LEGACY_LABEL_ALIASES
