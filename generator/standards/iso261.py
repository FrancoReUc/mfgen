"""ISO 261 coarse-pitch metric screw threads (external turning)."""

from __future__ import annotations

from dataclasses import dataclass

# Nominal major diameter and pitch (mm). Depth for OD grooves ≈ 0.54 × pitch.
@dataclass(frozen=True)
class MetricThreadRow:
    designation: str
    pitch: float
    major_d: float

    @property
    def groove_depth(self) -> float:
        return self.pitch * 0.54


ISO261_COARSE: tuple[MetricThreadRow, ...] = (
    MetricThreadRow("M2", 0.4, 2.0),
    MetricThreadRow("M2.5", 0.45, 2.5),
    MetricThreadRow("M3", 0.5, 3.0),
    MetricThreadRow("M4", 0.7, 4.0),
    MetricThreadRow("M5", 0.8, 5.0),
    MetricThreadRow("M6", 1.0, 6.0),
    MetricThreadRow("M8", 1.25, 8.0),
    MetricThreadRow("M10", 1.5, 10.0),
    MetricThreadRow("M12", 1.75, 12.0),
)
