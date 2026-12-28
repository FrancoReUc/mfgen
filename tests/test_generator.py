"""Run with: python -m unittest discover tests"""

import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib

from generator.features import FEATURE_REGISTRY
from generator.stock import StockDims
from labels import ALL_LABEL_NAMES, TURNING_NAMES
from pipeline import build_labeled_part, generate_part

COAXIAL_HOLES = [
    "through_hole",
    "blind_hole",
    "counterbore_hole",
    "countersink_hole",
    "counterdrilled_hole",
    "taper_hole",
]


def build(name, seed):
    shape = "cylinder" if name in TURNING_NAMES else "box"
    labeled, records = build_labeled_part([name], StockDims(shape=shape), random.Random(seed))
    return labeled, records


def bounds(face):
    box = Bnd_Box()
    brepbndlib.AddOptimal(face, box, False, False)
    values = box.Get()
    return values[:3], values[3:]


def feature_bounds(labeled, name):
    boxes = [bounds(f) for f, (label, _) in zip(labeled.faces(), labeled.labels) if label == name]
    low = [min(b[0][i] for b in boxes) for i in range(3)]
    high = [max(b[1][i] for b in boxes) for i in range(3)]
    return low, high


class FeatureTests(unittest.TestCase):
    def test_every_feature_builds_and_exports(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in sorted(FEATURE_REGISTRY):
                with self.subTest(feature=name):
                    shape = "cylinder" if name in TURNING_NAMES else "box"
                    _, records = generate_part(
                        f"{name}.step", [name], StockDims(shape=shape), 3, step_dir=folder
                    )
                    labels = {r["label"] for r in records} - {"stock"}
                    self.assertTrue(labels)
                    self.assertLessEqual(labels, set(ALL_LABEL_NAMES))

    def test_holes_stay_clear_of_the_edges(self):
        for name in COAXIAL_HOLES:
            for seed in range(20):
                with self.subTest(feature=name, seed=seed):
                    low, high = feature_bounds(build(name, seed)[0], name)
                    gaps = sorted(min(low[i], 10 - high[i]) for i in range(3))
                    # One axis is the drilling direction and may touch the faces.
                    self.assertGreater(gaps[1], 0.69)

    def test_slanted_hole_goes_through(self):
        for seed in range(20):
            with self.subTest(seed=seed):
                low, high = feature_bounds(build("slanted_through_hole", seed)[0], "slanted_through_hole")
                crossed = [i for i in range(3) if low[i] < 0.01 and high[i] > 9.99]
                self.assertEqual(len(crossed), 1)


if __name__ == "__main__":
    unittest.main()
