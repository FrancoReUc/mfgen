"""Backward-compatible re-exports — see din974.py and din74.py."""

from .din74 import (
    CountersinkRow,
    DIN74_FORM_F_COUNTERSINKS,
    ISO10642_COUNTERSINKS,
)
from .din974 import (
    CounterboreRow,
    DIN974_COUNTERBORES,
    ISO4762_COUNTERBORES,
)

__all__ = [
    "CounterboreRow",
    "CountersinkRow",
    "DIN74_FORM_F_COUNTERSINKS",
    "DIN974_COUNTERBORES",
    "ISO10642_COUNTERSINKS",
    "ISO4762_COUNTERBORES",
]
