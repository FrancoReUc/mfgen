"""Feature library. Each feature knows how to build its tool body and which
label its newly-created faces must receive."""

from .base import MachiningFeature, FEATURE_REGISTRY
from .blind_hole import BlindHole
from .boss import Boss
from .chamfer import Chamfer
from .circular_blind_step import CircularBlindStep
from .circular_end_pocket import CircularEndPocket
from .circular_through_slot import CircularThroughSlot
from .counterbore_hole import CounterboreHole
from .counterdrilled_hole import CounterdrilledHole
from .countersink_hole import CountersinkHole
from .face_turn import FaceTurn
from .freeform_passage import FreeformPassage
from .freeform_pocket import FreeformPocket
from .groove import Groove
from .h_circular_end_blind_slot import HCircularEndBlindSlot
from .hexagonal_passage import HexagonalPassage
from .hexagonal_pocket import HexagonalPocket
from .inner_fillet import InnerFillet
from .oring import ORing
from .outer_round import OuterRound
from .passfeder import Passfeder, PassfederFormA, PassfederFormB, PassfederFormC
from .pentagonal_passage import PentagonalPassage
from .pentagonal_pocket import PentagonalPocket
from .pocket_with_chamfer import PocketWithChamfer
from .pocket_with_island import PocketWithIsland
from .rectangular_blind_slot import RectangularBlindSlot
from .rectangular_blind_step import RectangularBlindStep
from .rectangular_passage import RectangularPassage
from .rectangular_pocket import RectangularPocket
from .rectangular_through_slot import RectangularThroughSlot
from .rectangular_through_step import RectangularThroughStep
from .rib import Rib
from .round import Round
from .slanted_through_hole import SlantedThroughHole
from .slanted_through_step import SlantedThroughStep
from .taper_hole import TaperHole
from .t_slot import TSlot
from .thread import Thread
from .through_hole import ThroughHole
from .triangular_blind_step import TriangularBlindStep
from .triangular_passage import TriangularPassage
from .triangular_pocket import TriangularPocket
from .triangular_through_slot import TriangularThroughSlot
from .two_sided_through_step import TwoSidedThroughStep
from .v_circular_end_blind_slot import VCircularEndBlindSlot

__all__ = [
    "MachiningFeature",
    "FEATURE_REGISTRY",
    "BlindHole",
    "Boss",
    "Chamfer",
    "CircularBlindStep",
    "CircularEndPocket",
    "CircularThroughSlot",
    "CounterboreHole",
    "CounterdrilledHole",
    "CountersinkHole",
    "FreeformPassage",
    "FreeformPocket",
    "Groove",
    "FaceTurn",
    "HCircularEndBlindSlot",
    "HexagonalPassage",
    "HexagonalPocket",
    "InnerFillet",
    "ORing",
    "OuterRound",
    "Passfeder",
    "PassfederFormA",
    "PassfederFormB",
    "PassfederFormC",
    "PentagonalPassage",
    "PentagonalPocket",
    "PocketWithChamfer",
    "PocketWithIsland",
    "RectangularBlindSlot",
    "RectangularBlindStep",
    "RectangularPassage",
    "RectangularPocket",
    "RectangularThroughSlot",
    "RectangularThroughStep",
    "Rib",
    "Round",
    "SlantedThroughHole",
    "SlantedThroughStep",
    "TaperHole",
    "TSlot",
    "Thread",
    "ThroughHole",
    "TriangularBlindStep",
    "TriangularPassage",
    "TriangularPocket",
    "TriangularThroughSlot",
    "TwoSidedThroughStep",
    "VCircularEndBlindSlot",
]
