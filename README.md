# MFGEN: synthetic CAD dataset generator for machining feature recognition

MFGEN creates 3D parts (B-rep, STEP) with machining features and a ground-truth
label on **every face**. Use it to train and test graph neural networks (GNNs) or
other models for machining feature recognition and CAD segmentation.

![Parts gaining features one by one, each new face coloured by its label](docs/mfgen.gif)

- **47 machining features**: holes, pockets, slots, steps, passages, keyways,
  threads and more.
- **Labels are exact.** They are assigned when the feature is cut, not guessed
  afterwards.
- **Semantic and instance labels** per face, plus face geometry and adjacency.
- **Realistic sizes** from DIN and ISO tables, or random.

## Features

![All machining features with their names; labelled faces in orange](docs/features_overview.png)

## Quick start

```bash
conda create -n mfgen -c conda-forge python=3.11 pythonocc-core=7.9.0 numpy matplotlib
conda activate mfgen
git clone https://github.com/FrancoReUc/mfgen.git
cd mfgen
python build_dataset.py --num 1000 --workers 8 --out ./output/my_dataset
```

By default every part is a block with 5 to 6 features. Add `--allow-turning` for
cylindrical parts, or `--dim-mode random` for continuous sizes.

To make a single part and print its labels:

```bash
python make_one.py --features through_hole rectangular_pocket
```

## Output

| File | Content |
|------|---------|
| `step/*.step` | Geometry; the class index is stored as the name of each face |
| `json/*_detailed.json` | Per face: label, feature instance, type, area, normal, neighbours, dihedral angles |

The class list is in [`labels.py`](labels.py).

## Viewer

Look at the labels in the browser:

```bash
python scripts/viewer_server.py     # then open http://localhost:8000
```

Details: [`viewer/README.md`](viewer/README.md).

## Add a feature

1. Create `generator/features/<name>.py` with a `MachiningFeature` subclass.
2. Register it in `generator/features/__init__.py`.
3. Add its label to `labels.py` and to `CUT_FEATURES` in `build_dataset.py`.
4. Run the tests: `python -m unittest discover tests`

## Related work

MFGEN is an independent implementation inspired by the MFCAD++ dataset:
A. R. Colligan et al., *Hierarchical CADNet: Learning from B-Reps for Machining
Feature Recognition*, Computer-Aided Design, 2022.

## Author and license

Developed by Franco. [MIT license](LICENSE). To cite this software, use the
"Cite this repository" button.

**Keywords:** machining feature recognition, automatic feature recognition (AFR),
synthetic CAD dataset, B-rep, STEP, graph neural network, face segmentation,
instance segmentation, computer-aided manufacturing (CAM), CNC, OpenCASCADE.
