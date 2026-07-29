"""Combo rules and topology checks before accepting a generated part."""

from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

# Through extrusions (max 3 per part; Y-family uses coordinated placement).
THROUGH_SWEEP_FEATURES = frozenset(
    {
        "rectangular_passage",
        "triangular_passage",
        "hexagonal_passage",
        "pentagonal_passage",
        "freeform_passage",
        "rectangular_through_slot",
        "triangular_through_slot",
        "t_slot",
        "circular_through_slot",
        "rectangular_through_step",
        "two_sided_through_step",
        "slanted_through_step",
    }
)

PASSFEDER_VARIANTS = frozenset(
    {"passfeder", "passfeder_form_a", "passfeder_form_b", "passfeder_form_c"}
)

# Known OCC / fillet failures — avoid sampling together.
BANNED_PAIR_GROUPS: tuple[frozenset[str], frozenset[str]] = (
    (frozenset({"round"}), frozenset({"circular_blind_step"})),
)


def validate_feature_combo(features: Sequence[str]) -> List[str]:
    """Return human-readable errors; empty list means the combo is allowed."""
    errors: List[str] = []
    names = list(features)

    sweeps = [f for f in names if f in THROUGH_SWEEP_FEATURES]
    if len(sweeps) > 3:
        errors.append(f"at most three through-sweep features, got {sweeps}")

    pf = [f for f in names if f in PASSFEDER_VARIANTS]
    if len(pf) > 1:
        errors.append(f"at most one passfeder variant, got {pf}")

    name_set = frozenset(names)
    for group_a, group_b in BANNED_PAIR_GROUPS:
        if name_set & group_a and name_set & group_b:
            errors.append(f"incompatible pair: {sorted(name_set & group_a)} + {sorted(name_set & group_b)}")

    return errors


def combo_allows(picked: Sequence[str], candidate: str) -> bool:
    return not validate_feature_combo(list(picked) + [candidate])


# Edge/transition finishes may legitimately add zero new faces (no valid edge),
# so they are not required to appear in the labelled output.
FINISH_FEATURES = frozenset({"chamfer", "round", "inner_fillet"})

END_BLIND_SLOT_LABELS = frozenset(
    {"v_circular_end_blind_slot", "h_circular_end_blind_slot"}
)


PASSAGE_LABELS = frozenset(
    {
        "rectangular_passage",
        "triangular_passage",
        "hexagonal_passage",
        "pentagonal_passage",
        "freeform_passage",
    }
)

PASSAGE_WALL_MARGIN = 1.0


PASSFEDER_EDGE_MARGIN = 1.0

MOUTH_FLUSH_TOL = 1.5


def _axis_aligned_normal(rec: Dict) -> Tuple[int, int] | None:
    """Return ``(axis_index, sign)`` for a face normal aligned with ±X/±Y/±Z."""
    comps = (
        float(rec.get("plane_nx", 0)),
        float(rec.get("plane_ny", 0)),
        float(rec.get("plane_nz", 0)),
    )
    for axis, val in enumerate(comps):
        if abs(val) > 0.85:
            return axis, 1 if val > 0 else -1
    return None


def _max_parallel_labelled_faces(faces: Sequence[Dict]) -> int:
    """Largest count of labelled faces sharing the same axis-aligned normal."""
    from collections import Counter

    keys = [k for r in faces if (k := _axis_aligned_normal(r)) is not None]
    return max(Counter(keys).values()) if keys else 0

# Labels allowed to have no face on the stock exterior (tunnels, steps, finishes).
MOUTH_FLUSH_EXEMPT = frozenset(
    {
        "stock",
        "rectangular_passage",
        "triangular_passage",
        "hexagonal_passage",
        "pentagonal_passage",
        "freeform_passage",
        "rectangular_through_slot",
        "triangular_through_slot",
        "rectangular_blind_slot",
        "v_circular_end_blind_slot",
        "h_circular_end_blind_slot",
        "t_slot",
        "circular_through_slot",
        "rectangular_through_step",
        "two_sided_through_step",
        "slanted_through_step",
        "rectangular_blind_step",
        "triangular_blind_step",
        "circular_blind_step",
        "through_hole",
        "counterdrilled_hole",
        "slanted_through_hole",
        "chamfer",
        "round",
        "inner_fillet",
    }
)


def _face_on_stock_exterior(
    rec: Dict,
    *,
    stock_dx: float,
    stock_dy: float,
    stock_dz: float,
    tol: float = MOUTH_FLUSH_TOL,
) -> bool:
    nx = float(rec.get("plane_nx", 0))
    ny = float(rec.get("plane_ny", 0))
    nz = float(rec.get("plane_nz", 0))
    px = float(rec.get("plane_px", 0))
    py = float(rec.get("plane_py", 0))
    pz = float(rec.get("plane_pz", 0))
    checks = (
        (nx > 0.85, abs(px - stock_dx) < tol),
        (nx < -0.85, abs(px) < tol),
        (ny > 0.85, abs(py - stock_dy) < tol),
        (ny < -0.85, abs(py) < tol),
        (nz > 0.85, abs(pz - stock_dz) < tol),
        (nz < -0.85, abs(pz) < tol),
    )
    return any(outward and on_boundary for outward, on_boundary in checks)


def validate_mouth_flush(
    records: Sequence[Dict],
    *,
    stock_dx: float,
    stock_dy: float,
    stock_dz: float,
) -> List[str]:
    """Reject features with no labelled face on a stock exterior (buried cuts)."""
    errors: List[str] = []
    labels = {r.get("label") for r in records if r.get("label") not in (None, "stock")}
    for label in sorted(labels):
        if label in MOUTH_FLUSH_EXEMPT:
            continue
        faces = [r for r in records if r.get("label") == label]
        if not any(
            _face_on_stock_exterior(
                r, stock_dx=stock_dx, stock_dy=stock_dy, stock_dz=stock_dz
            )
            for r in faces
        ):
            errors.append(f"{label}: no face flush with stock exterior (likely buried)")
    return errors


def validate_rectangular_blind_slot_geometry(
    records: Sequence[Dict],
    *,
    stock_dy: float,
    stock_dz: float,
) -> List[str]:
    """Reject rectangular blind slots that look like buried pockets.

    The +Z/+Y mouths are shared with ``stock`` and are never labelled
    ``rectangular_blind_slot`` — only interior walls and the floor are. Placement
    already guarantees both mouths flush; here we only check labelled topology.
    ``stock_dy`` / ``stock_dz`` are kept for call-site compatibility.
    """
    _ = stock_dy, stock_dz
    faces = [r for r in records if r.get("label") == "rectangular_blind_slot"]
    if not faces:
        return []
    errors: List[str] = []
    if len(faces) < 4:
        errors.append(
            f"rectangular_blind_slot: only {len(faces)} labelled faces "
            "(likely clipped or consumed by overlap)"
        )
    if _max_parallel_labelled_faces(faces) >= 2:
        errors.append(
            "rectangular_blind_slot: parallel faces with same normal — pocket-like"
        )
    return errors


def validate_passage_geometry(
    records: Sequence[Dict],
    *,
    stock_dx: float,
    stock_dy: float,
    stock_dz: float,
) -> List[str]:
    """Reject through passages whose cross-section breaks out a side wall."""
    errors: List[str] = []
    m = PASSAGE_WALL_MARGIN
    extents = (stock_dx, stock_dy, stock_dz)
    for label in PASSAGE_LABELS:
        faces = [r for r in records if r.get("label") == label]
        if not faces:
            continue
        xs = [float(r["plane_px"]) for r in faces]
        ys = [float(r["plane_py"]) for r in faces]
        zs = [float(r["plane_pz"]) for r in faces]
        axis_coords = (xs, ys, zs)
        axis_names = ("X", "Y", "Z")
        normal_hits = [0, 0, 0]
        for r in faces:
            n = (
                abs(float(r["plane_nx"])),
                abs(float(r["plane_ny"])),
                abs(float(r["plane_nz"])),
            )
            dominant = max(range(3), key=lambda i: n[i])
            if n[dominant] > 0.85:
                normal_hits[dominant] += 1
        # Open tunnel ends have no labelled faces; walls are ⊥ tunnel.
        tunnel_axis = min(range(3), key=lambda i: normal_hits[i])
        check_axes = [i for i in range(3) if i != tunnel_axis]
        for axis in check_axes:
            coords = axis_coords[axis]
            if min(coords) < m or max(coords) > extents[axis] - m:
                errors.append(
                    f"{label}: cross-section open on ±{axis_names[axis]} "
                    f"(not enclosed tunnel)"
                )
    return errors


def validate_passfeder_geometry(
    records: Sequence[Dict],
    *,
    stock_dx: float,
    stock_dy: float,
) -> List[str]:
    """Reject keyseats whose stadium ends are clipped by a stock side face."""
    errors: List[str] = []
    m = PASSFEDER_EDGE_MARGIN
    for label in PASSFEDER_VARIANTS:
        faces = [r for r in records if r.get("label") == label]
        if not faces:
            continue
        xs = [float(r["plane_px"]) for r in faces]
        ys = [float(r["plane_py"]) for r in faces]
        if min(xs) < m or max(xs) > stock_dx - m:
            errors.append(f"{label}: semicircle clipped by ±X stock face")
        if min(ys) < m or max(ys) > stock_dy - m:
            errors.append(f"{label}: profile clipped by ±Y stock face")
    return errors


END_BLIND_SLOT_EDGE_MARGIN = 1.5


def validate_end_blind_slot_geometry(
    records: Sequence[Dict],
    *,
    stock_dx: float | None = None,
) -> List[str]:
    """Reject D-slots that look like buried pockets or clip a stock wall."""
    errors: List[str] = []
    for label in END_BLIND_SLOT_LABELS:
        faces = [r for r in records if r.get("label") == label]
        if not faces:
            continue
        if len(faces) < 4:
            errors.append(
                f"{label}: only {len(faces)} labelled faces (likely clipped by stock edge)"
            )
        if _max_parallel_labelled_faces(faces) >= 2:
            errors.append(
                f"{label}: parallel faces with same normal — pocket-like"
            )
    return errors


def validate_pocket_with_chamfer_geometry(records: Sequence[Dict]) -> List[str]:
    """Pocket must include four bevel faces from the floor chamfer."""
    faces = [r for r in records if r.get("label") == "pocket_with_chamfer"]
    if not faces:
        return []
    errors: List[str] = []
    if len(faces) < 5:
        errors.append(
            f"pocket_with_chamfer: only {len(faces)} labelled faces (chamfer likely missing)"
        )
    bevels = [
        r
        for r in faces
        if float(r.get("min_angle", 90.0)) < 89.0
        or float(r.get("max_angle", 90.0)) > 91.0
    ]
    if len(bevels) < 4:
        errors.append(
            f"pocket_with_chamfer: only {len(bevels)} bevel faces (expected 4 floor chamfers)"
        )
    return errors


def validate_feature_presence(
    records: Sequence[Dict],
    features: Sequence[str],
) -> List[str]:
    """Every requested non-finish feature must contribute >=1 labelled face.

    A missing label is the tell-tale of an intersection: the feature's faces were
    geometrically consumed by an overlapping cut, which also corrupts the
    history-based ground truth (the classic "feature is invisible / mislabeled"
    bug). Rejecting here guarantees the dataset only contains parts where every
    feature is really present and correctly labelled.
    """
    present = {rec.get("label") for rec in records}
    errors: List[str] = []
    for name in dict.fromkeys(features):  # de-dup, preserve order
        if name in FINISH_FEATURES:
            continue
        if name == "passfeder":
            if not present & PASSFEDER_VARIANTS - {"passfeder"}:
                errors.append(
                    "feature 'passfeder' produced no passfeder_form_a/b/c face "
                    "(consumed by an overlap / not built)"
                )
            continue
        if name not in present:
            errors.append(
                f"feature '{name}' produced no labelled face "
                f"(consumed by an overlap / not built)"
            )
    return errors


def validate_face_records(
    records: Sequence[Dict],
    *,
    min_area: float = 3.0,
    reject_orphan_faces: bool = True,
) -> List[str]:
    """Topology QA on extracted face records (post boolean, pre export)."""
    errors: List[str] = []
    for rec in records:
        fid = rec.get("id", "?")
        label = rec.get("label", "?")
        area = float(rec.get("area", 0.0))
        nbrs = int(rec.get("n_neighbors", -1))

        if reject_orphan_faces and nbrs == 0:
            errors.append(f"orphan face id={fid} label={label} (0 neighbors)")
        if label != "stock" and area < min_area:
            errors.append(f"sliver id={fid} label={label} area={area:.2f} mm²")
    return errors
