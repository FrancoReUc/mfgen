# MFGEN

**M**achining **F**eature **Gen**erator — synthetic B-rep CAD parts with
ground-truth per-face labels.


Unlike rule-based classifiers that guess labels after the fact, MFGEN assigns
every face label **at creation time**: when a pocket is cut, OpenCASCADE's
boolean result tells us which faces are stock and which belong to the new feature.

![Three parts gaining features one by one, each new face coloured by its label](docs/mfgen.gif)

## Authors

| | |
|---|---|
| **Developer** | Franco |
| **License** | [MIT](./LICENSE) |


## Output per part

* `*.step` — geometry with class index baked into each face name (MFCAD++ style)
* `*_detailed.json` — per-face records compatible with `GNN/demo/graph_dataset.py`

## Pipeline

```
parameters
   -> generator/      build solid, track ground-truth label per face
   -> extract/        area, normals, neighbour graph, dihedral angles
   -> export/          STEP + JSON
```

## Install

pythonocc-core must come from conda (not pip):

```bash
conda install -c conda-forge pythonocc-core=7.9.0 numpy
```

## Usage

One demo part:

```bash
python make_one.py
```

Batch generation:

```bash
python build_dataset.py --num 1000 --out ./output --workers 8 --max-features 3
```

Grid assembly (STEP or Blender):

```bash
python scripts/assemble_steps.py --in ./output/step --out ./output/step/gallery_assembly.step
python scripts/assemble_blender.py --in ./output/step --out ./output/step/gallery_grid.blend --render
```

## Interactive label viewer

Inspect ground-truth labels in the browser — pick a dataset folder, search
parts, hover any face to read its label, or render a grid of up to 1000 parts at
once. See [`viewer/README.md`](./viewer/README.md).

```bash
python scripts/viewer_server.py --port 8001   # then open http://localhost:8001/
```

## Layout

```
mfgen/
├── labels.py              # class vocabulary (MFCAD-16, extended, ISO, MFGEN-only)
├── generator/             # stock, labeled_shape, feature registry
├── extract/               # privileged geometry
├── export/                # STEP + JSON writers
├── validate/              # post-generation QA
├── scripts/               # assembly, Blender export, viewer server/exporter
├── viewer/                # browser-based interactive label viewer (three.js)
├── pipeline.py
├── build_dataset.py
└── make_one.py
```

## Adding a feature

1. `generator/features/<name>.py` — subclass `MachiningFeature`, implement `make_tool()`
2. Register in `generator/features/__init__.py`
3. Add label to `labels.py` if new
4. Add to `CUT_FEATURES` in `build_dataset.py`

## Related datasets

MFGEN is an **independent implementation**. Related public benchmarks:

| Dataset | Size | Focus |
|---------|------|-------|
| MFCAD++ | ~60k | Semantic segmentation, B-rep |
| MFInstSeg | ~62k | + instance segmentation |
| CADSynth | 100k | STEP + JSON + graph |

## Citation

When a project paper is available, cite that. Related work:

> Colligan A.R. et al., *Hierarchical CADNet: Learning from B-Reps for Machining Feature Recognition*, Computer-Aided Design, 2022.

See [ROADMAP.md](./ROADMAP.md) for implementation status.
