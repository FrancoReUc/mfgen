# MFGEN Label Viewer

An interactive, browser-based viewer for inspecting the **ground-truth face
labels** of generated CAD parts. Orbit a part with the mouse and hover any face
to read its machining-feature label (`stock`, `rectangular_pocket`, `boss`,
`counterdrilled_hole`, `chamfer`, …). Built with plain HTML/CSS/JS and
[three.js](https://threejs.org/) — no build step, no framework.

```mermaid
flowchart LR
    A["output/&lt;dataset&gt;/step/*.step<br/>+ json/*_detailed.json"] --> B["viewer_server.py<br/>list · search · triangulate on demand"]
    B --> C["export_viewer.py<br/>mesh each face + attach label"]
    C --> D["per-face mesh JSON"]
    D --> E["index.html (three.js)<br/>orbit · hover face → label"]
```

## Why

STEP files can't be rendered directly in a browser, and the per-face labels live
in the `*_detailed.json` next to each part. The viewer bridges both: it
triangulates every face with OpenCASCADE, attaches each face's ground-truth
label, and renders one pickable mesh per face so hovering reveals the label.

## Architecture

| Piece | File | Role |
|-------|------|------|
| Exporter | `scripts/export_viewer.py` | Triangulate a STEP part face-by-face and attach labels from its `*_detailed.json`. Returns a compact per-face mesh JSON. |
| Server | `scripts/viewer_server.py` | Tiny HTTP API to list dataset folders, search parts, and triangulate a chosen part **on demand** (nothing is pre-exported). |
| Frontend | `viewer/index.html` | three.js scene: dataset picker, live search, prev/next, per-label colouring, hover tooltip, legend toggles. |

### How labels are attached

Labels are **never guessed**. The generator writes ground-truth `(label,
feature_group_id)` per face into the STEP (as the face name) and into
`*_detailed.json`. The exporter triangulates each OCC face, computes its
centroid, and matches it to the nearest face record in the JSON to copy the
label. This is robust to any face reordering introduced by STEP round-tripping.

## Quick start (browse a whole dataset)

```bash
# from the repo root
python scripts/viewer_server.py --port 8001
# then open http://localhost:8001/
```

- **Dataset folder** — pick any subfolder of `output/` that has `step/` + `json/`.
  A ready-to-browse **`examples`** set ships with the repo (the full feature
  gallery — one labelled part per machining feature — plus a few multi-feature
  parts). The big datasets (`dataset_10k_fixed`, `dataset_30k`, …) are
  git-ignored; regenerate them with `build_dataset.py`.
- **Search** — type part of an id (e.g. `gx_0012`) to filter the list live.
- **Click a part** — it is triangulated on the fly and rendered.
- **◀ prev / next ▶** — step through parts.
- **Hover a face** — tooltip shows its label and face index.
- **Legend** — click a label to hide/show all its faces; toggle "Color by label".
- **Grid mode** — the bottom "Show" dropdown renders a gallery of **1, 4, 9, …
  up to 1000** parts at once (perfect squares). Hover any tile for its part id
  (+ per-face label on grids up to 100); double-click a tile to open it in single
  view. Bigger grids use coarser meshes and merge each part into one mesh (baked
  per-label colours) so hundreds/thousands stay smooth.
- **Theme** — the ☀/🌙 button toggles light / dark (remembered across reloads).

Controls: drag to orbit · scroll to zoom · right-drag to pan.

You can also deep-link a part:
`http://localhost:8001/?dataset=dataset_10k_fixed&part=gx_000005`

## Standalone (offline, no server)

Export a single part to a self-contained JSON and drag it onto the page:

```bash
python scripts/export_viewer.py --part gx_000005 --dataset output/dataset_10k_fixed
# writes viewer/parts/gx_000005.json  -> open viewer/index.html and drop the file in
```

Or point the exporter at explicit files:

```bash
python scripts/export_viewer.py --step path/to.step --json path/to_detailed.json --out part.json
```

## Face Labeler — hand ground truth for new parts (`labeler.html`)

The generated dataset comes with perfect labels, but a **brand-new part you model
yourself** (e.g. `EWT1`, `EWT2`) has none. Auto-labelling it with a rule-based
extractor is only a guess — to *measure* the model you need real ground truth.
The labeler lets a non-coder produce that ground truth entirely from the browser.

Open it at `http://localhost:8001/labeler` (or deep-link a part:
`http://localhost:8001/labeler?dataset=ewt_labeling&part=EWT1`).

### No-code workflow

1. **Pick a part** on the right (any dataset folder; a folder with only `step/`
   and no `json/` is treated as an unlabelled *labeling inbox*).
2. **Left-click a face** to select it · **Shift/Ctrl+click** to add/remove faces ·
   click empty space to clear.
3. **Choose a class** on the right (the 42 model classes, searchable — type and
   press Enter to assign). The selection recolours and the progress bar advances.
4. **💾 Save** writes `output/<dataset>/labels_manual/<part>_labels.json` (one
   `{id, label, centroid}` per face). Reopening the part resumes your session.
5. **✔ Finalize & evaluate** does the whole loop with one click: save → merge the
   labels into the extracted features → run the model → show the accuracy right in
   the panel. No terminal needed.

Face `id` is the OCC `list_faces` index, so labels map **1:1** onto the
OCC-extracted `*_detailed.json` — no fuzzy matching.

### Finalize config (`output/<dataset>/labeler.json`)

`Finalize` needs to know where the extracted features live. Drop a small config
in the dataset folder (git-ignored with the rest of `output/`):

```json
{
  "gnn_root": "../GNN",
  "detailed_dir": "data/ewt",
  "out_dir": "data/ewt_labeled"
}
```

It merges `<part>_labels.json` into `<gnn_root>/<detailed_dir>/<part>_detailed.json`
by face id and writes the ground-truth copy to `<gnn_root>/<out_dir>/`, then
evaluates the model on that folder. The merge/eval reuse the GNN scripts
`demo/apply_manual_labels.py` and `demo/evaluate_entwurfteile.py` via the same
Python interpreter that runs the server.

## Notes

- Per-part meshes under `viewer/parts/` are regenerated on demand and are
  git-ignored.
- Mesh resolution is controlled by `--deflection` (smaller = finer, slower).
- API endpoints: `/api/datasets`, `/api/parts?dataset=&q=&limit=`,
  `/api/part?dataset=&id=&deflection=`, `/api/labelset`,
  `POST /api/save_labels`, `POST /api/finalize`.
