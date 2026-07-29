"""DIN / ISO dimension tables for CAM-realistic feature sizing.

Phased rollout (see ROADMAP.md § Standards):
  Phase 1 — holes (ISO 273), passfeder (DIN 6885), depths (R10)     [done]
  Phase 2 — counterbore/countersink (DIN 974-1 / DIN 74 Form F), Oring (ISO 3601) [done]
  Phase 3 — threads (ISO 261), pockets/slots (end-mill + R10) [done]
  Phase 4 — turning grooves (DIN/ISO turning tables) [done]

``dim_mode`` on :class:`generator.stock.StockDims`:
  * ``standards`` — pick from tables (default, best for real CAD / CAM)
  * ``random``    — legacy continuous uniform (MFCAD++-like diversity)
  * ``mixed``     — ~75 % standards, ~25 % random (robustness)
"""

from .picker import (
    DIM_MODES,
    pick_counterbore,
    pick_counterdrilled_pair,
    pick_countersink,
    pick_drill_radius,
    pick_end_mill_width,
    pick_key_length,
    pick_key_section,
    pick_metric_thread,
    pick_od_groove,
    pick_oring_groove,
    pick_pilot_hole_depth,
    pick_r10,
    pick_rect_width,
    pick_turning_od_radius,
    use_standards,
)

__all__ = [
    "DIM_MODES",
    "pick_counterbore",
    "pick_counterdrilled_pair",
    "pick_countersink",
    "pick_drill_radius",
    "pick_end_mill_width",
    "pick_key_length",
    "pick_key_section",
    "pick_metric_thread",
    "pick_od_groove",
    "pick_oring_groove",
    "pick_pilot_hole_depth",
    "pick_r10",
    "pick_rect_width",
    "pick_turning_od_radius",
    "use_standards",
]
