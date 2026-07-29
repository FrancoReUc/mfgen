"""Stock-proportional sizing (replaces fixed mm floors on large/small parts)."""

from __future__ import annotations

from .stock import StockDims


def span(dims: StockDims) -> float:
    return min(dims.dx, dims.dy, dims.dz)


def long_span(dims: StockDims) -> float:
    return max(dims.dx, dims.dy, dims.dz)


def clearance(dims: StockDims) -> float:
    return max(1.0, span(dims) * 0.025)


def end_margin(dims: StockDims) -> float:
    return max(0.8, span(dims) * 0.012)


def top_margin(dims: StockDims) -> float:
    return max(0.8, span(dims) * 0.012)


def min_feature(dims: StockDims) -> float:
    return max(1.5, span(dims) * 0.035)


def min_step(dims: StockDims) -> float:
    return min_feature(dims)


def min_width(dims: StockDims) -> float:
    return min_feature(dims)


def min_radius(dims: StockDims) -> float:
    return max(0.8, span(dims) * 0.018)


def min_chamfer(dims: StockDims) -> float:
    return max(0.35, span(dims) * 0.012)


def max_chamfer(dims: StockDims) -> float:
    return max(min_chamfer(dims) + 0.2, span(dims) * 0.045)


def min_fillet(dims: StockDims) -> float:
    return max(0.35, span(dims) * 0.012)


def max_fillet(dims: StockDims) -> float:
    return max(min_fillet(dims) + 0.2, span(dims) * 0.04)


def min_boss_height(dims: StockDims) -> float:
    return max(0.6, span(dims) * 0.02)


def min_rib_thickness(dims: StockDims) -> float:
    return max(0.4, span(dims) * 0.012)


def max_rib_thickness(dims: StockDims) -> float:
    return max(min_rib_thickness(dims) + 0.2, span(dims) * 0.035)


def t_slot_gap(dims: StockDims) -> float:
    return max(0.5, span(dims) * 0.015)


def through_span(dims: StockDims) -> float:
    """Length for a canonical through extrusion (Y or Z) to cross any placed face."""
    return max(dims.dx, dims.dy, dims.dz) + 2 * end_margin(dims)


def opening_depth(dims: StockDims, face: str) -> float:
    """Stock span along the inward normal for an outward face (blind cuts)."""
    cl = clearance(dims)
    by_face = {
        "+Z": dims.dz,
        "-Z": dims.dz,
        "+X": dims.dx,
        "-X": dims.dx,
        "+Y": dims.dy,
        "-Y": dims.dy,
    }
    return by_face[face] - cl


def edge_tol(dims: StockDims) -> float:
    return max(0.15, span(dims) * 0.008)


def passage_min_radius(dims: StockDims) -> float:
    return max(0.9, span(dims) * 0.02)


def max_passage_extent(dims: StockDims) -> float:
    """Cap cross-section width/height of through passages (mm)."""
    s = span(dims)
    return max(min_width(dims) * 2.0, s * 0.20)


def max_open_groove_width(dims: StockDims) -> float:
    return max(min_width(dims), span(dims) * 0.14)


def max_open_groove_depth(dims: StockDims) -> float:
    return max(min_step(dims), span(dims) * 0.12)


def max_pocket_extent(dims: StockDims) -> float:
    return max(min_width(dims) * 2.0, span(dims) * 0.18)


def max_blind_depth(dims: StockDims) -> float:
    return max(min_step(dims), span(dims) * 0.35)


def max_hole_radius(dims: StockDims) -> float:
    return max(min_radius(dims), span(dims) * 0.08)
