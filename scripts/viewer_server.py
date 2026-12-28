"""Local server for the MFGEN label viewer.

Serves the static viewer and a tiny JSON API so a single HTML page can browse
every dataset folder (10k / 20k / 30k / ...), search parts by id, and render any
part on demand (the part is triangulated live, nothing is pre-exported).

Run:
    python scripts/viewer_server.py
    python scripts/viewer_server.py --output ./output --port 8000
then open http://localhost:8000/
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from labels import ALL_LABEL_NAMES  # noqa: E402
from scripts.export_viewer import build_viewer_dict  # noqa: E402

VIEWER_DIR = ROOT / "viewer"
PART_RE = re.compile(r"^[A-Za-z0-9_\-]+$")

OUTPUT_DIR = ROOT / "output"

# Canonical class list the model was trained on (used by the manual labeler).
LABELSET_PATH = ROOT.parent / "GNN" / "checkpoints" / "label_encoder.json"


def _labelset() -> list[str]:
    try:
        data = json.loads(LABELSET_PATH.read_text(encoding="utf-8"))
        classes = data.get("classes") if isinstance(data, dict) else data
        if classes:
            return list(classes)
    except Exception:
        pass
    return [*ALL_LABEL_NAMES, "unlabeled"]


def _labeler_cfg(dataset: str) -> dict | None:
    """Per-dataset finalize config (``output/<dataset>/labeler.json``)."""
    cfg_path = OUTPUT_DIR / dataset / "labeler.json"
    if cfg_path.is_file():
        try:
            return json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return None
    return None


def _finalize(dataset: str, pid: str, labels_path: Path, evaluate: bool) -> dict:
    """Merge hand labels into the extracted features, optionally evaluate.

    Shells out to the GNN scripts using the same interpreter that runs this
    server (anaconda base has both pythonocc and torch), so a non-coder can drive
    the whole loop from the browser.
    """
    cfg = _labeler_cfg(dataset)
    if not cfg:
        return {"ok": False, "error": f"no labeler.json in output/{dataset}/ (finalize not configured)"}
    gnn = (OUTPUT_DIR.parent / cfg.get("gnn_root", "../GNN")).resolve()
    detailed = gnn / cfg["detailed_dir"] / f"{pid}_detailed.json"
    out = gnn / cfg["out_dir"] / f"{pid}_detailed.json"
    if not detailed.is_file():
        return {"ok": False, "error": f"no extracted features at {detailed} (run OCC extraction first)"}

    merge = subprocess.run(
        [sys.executable, str(gnn / "demo" / "apply_manual_labels.py"),
         "--labels", str(labels_path), "--detailed", str(detailed), "--out", str(out)],
        cwd=str(gnn), capture_output=True, text=True, timeout=180,
    )
    if merge.returncode != 0:
        return {"ok": False, "error": "merge failed", "detail": (merge.stderr or merge.stdout)[-800:]}

    result = {"ok": True, "merged_path": str(out), "merge_log": merge.stdout.strip()}
    if not evaluate:
        return result

    eval_out = gnn / "outputs" / f"labeler_eval_{dataset}.json"
    ev = subprocess.run(
        [sys.executable, str(gnn / "demo" / "evaluate_entwurfteile.py"),
         "--input-dir", str(gnn / cfg["out_dir"]), "--output", str(eval_out)],
        cwd=str(gnn), capture_output=True, text=True, timeout=600,
    )
    if ev.returncode != 0:
        result["eval_error"] = (ev.stderr or ev.stdout)[-800:]
        return result
    try:
        payload = json.loads(eval_out.read_text(encoding="utf-8"))
        part = next((p for p in payload.get("parts", []) if p.get("part_id") == pid
                     or p.get("file", "").startswith(pid)), None)
        result["eval"] = {
            "overall_accuracy": payload.get("accuracy"),
            "overall_macro_f1": payload.get("macro_f1"),
            "num_faces_total": payload.get("num_faces"),
            "part_accuracy": part.get("accuracy") if part else None,
            "part_faces": part.get("num_faces") if part else None,
            "part_mistakes": len(part.get("misclassified_faces", [])) if part else None,
            "part_top_confusions": (part or {}).get("top_confusions", [])[:6],
        }
    except Exception as exc:  # noqa: BLE001
        result["eval_error"] = str(exc)
    return result


def _datasets() -> list[dict]:
    """Every subfolder of OUTPUT_DIR that has a ``step/`` subdir with parts.

    A matching ``json/`` (with ``*_detailed.json``) is optional: folders with only
    STEP files are labeling inboxes (no ground truth yet) and still show up so the
    labeler can open them.
    """
    out = []
    if not OUTPUT_DIR.is_dir():
        return out
    for d in sorted(OUTPUT_DIR.iterdir()):
        jdir = d / "json"
        sdir = d / "step"
        if not sdir.is_dir():
            continue
        n_json = sum(1 for _ in jdir.glob("*_detailed.json")) if jdir.is_dir() else 0
        n_step = sum(1 for _ in sdir.glob("*.step"))
        n = n_json or n_step
        if n:
            out.append({"name": d.name, "count": n, "labeled": bool(n_json)})
    return out


@lru_cache(maxsize=64)
def _part_ids(dataset: str) -> tuple[str, ...]:
    jdir = OUTPUT_DIR / dataset / "json"
    if jdir.is_dir():
        ids = [p.name[: -len("_detailed.json")] for p in jdir.glob("*_detailed.json")]
        if ids:
            return tuple(sorted(ids))
    sdir = OUTPUT_DIR / dataset / "step"
    ids = [p.stem for p in sdir.glob("*.step")] if sdir.is_dir() else []
    return tuple(sorted(ids))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # quieter
        pass

    def _send(self, code, payload, ctype="application/json"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _local_request(self) -> bool:
        """Only this machine's viewer page may talk to the server.

        The Host check blocks DNS rebinding; the Origin check blocks other web
        sites from posting to it while it runs.
        """
        port = self.server.server_address[1]
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (
            origin is None or origin in {f"http://{h}" for h in hosts}
        )

    def do_GET(self):
        if not self._local_request():
            return self._send(403, {"error": "forbidden"})
        u = urlparse(self.path)
        q = parse_qs(u.query)

        if u.path in ("/", "/index.html"):
            return self._serve_file(VIEWER_DIR / "index.html", "text/html; charset=utf-8")

        if u.path in ("/labeler", "/labeler.html"):
            return self._serve_file(VIEWER_DIR / "labeler.html", "text/html; charset=utf-8")

        if u.path == "/api/datasets":
            return self._send(200, {"datasets": _datasets()})

        if u.path == "/api/labelset":
            return self._send(200, {"classes": _labelset()})

        if u.path == "/api/parts":
            ds = (q.get("dataset") or [""])[0]
            if ds not in {d["name"] for d in _datasets()}:
                return self._send(404, {"error": "unknown dataset"})
            query = (q.get("q") or [""])[0].strip().lower()
            try:
                limit = max(1, int((q.get("limit") or ["300"])[0]))
                offset = max(0, int((q.get("offset") or ["0"])[0]))
            except ValueError:
                return self._send(400, {"error": "bad params"})
            ids = _part_ids(ds)
            if query:
                ids = tuple(i for i in ids if query in i.lower())
            page = list(ids[offset:offset + limit])
            return self._send(200, {"total": len(ids), "offset": offset, "parts": page})

        if u.path == "/api/part":
            ds = (q.get("dataset") or [""])[0]
            pid = (q.get("id") or [""])[0]
            try:
                defl = float((q.get("deflection") or ["0.4"])[0])
            except ValueError:
                return self._send(400, {"error": "bad params"})
            if not PART_RE.match(ds) or not PART_RE.match(pid):
                return self._send(400, {"error": "bad params"})
            step = OUTPUT_DIR / ds / "step" / f"{pid}.step"
            jsn = OUTPUT_DIR / ds / "json" / f"{pid}_detailed.json"
            manual = OUTPUT_DIR / ds / "labels_manual" / f"{pid}_labels.json"
            if not step.is_file():
                return self._send(404, {"error": "part not found"})
            try:
                data = build_viewer_dict(step, jsn if jsn.is_file() else None, defl)
            except Exception as exc:  # noqa: BLE001
                return self._send(500, {"error": str(exc)})
            # Overlay any previously saved manual labels so a session resumes.
            if manual.is_file():
                try:
                    saved = json.loads(manual.read_text(encoding="utf-8"))
                    by_id = {int(f["id"]): f.get("label") for f in saved.get("faces", [])}
                    for f in data["faces"]:
                        if f["id"] in by_id and by_id[f["id"]]:
                            f["label"] = by_id[f["id"]]
                except Exception:  # noqa: BLE001
                    pass
            return self._send(200, data)

        # static assets under viewer/
        rel = u.path.lstrip("/")
        target = (VIEWER_DIR / rel).resolve()
        if target.is_relative_to(VIEWER_DIR.resolve()) and target.is_file():
            ctype = "application/json" if target.suffix == ".json" else "text/plain"
            return self._serve_file(target, ctype)
        return self._send(404, {"error": "not found"})

    def _save_labels(self, ds: str, pid: str, faces: list) -> Path:
        out_dir = OUTPUT_DIR / ds / "labels_manual"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"{pid}_labels.json"
        payload = {
            "part_id": pid,
            "dataset": ds,
            "num_faces": len(faces),
            "num_labeled": sum(1 for f in faces if f.get("label") and f["label"] != "unlabeled"),
            "faces": faces,
        }
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return out_path

    def do_POST(self):
        content_type = self.headers.get("Content-Type", "")
        if not self._local_request() or not content_type.startswith("application/json"):
            return self._send(403, {"error": "forbidden"})
        u = urlparse(self.path)
        if u.path not in ("/api/save_labels", "/api/finalize"):
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
        except Exception as exc:  # noqa: BLE001
            return self._send(400, {"error": f"bad body: {exc}"})

        ds = str(body.get("dataset", ""))
        pid = str(body.get("part_id", ""))
        faces = body.get("faces", [])
        if not PART_RE.match(ds) or not PART_RE.match(pid):
            return self._send(400, {"error": "bad dataset/part_id"})
        if not isinstance(faces, list):
            return self._send(400, {"error": "faces must be a list"})

        out_path = self._save_labels(ds, pid, faces)
        num_labeled = sum(1 for f in faces if f.get("label") and f["label"] != "unlabeled")

        if u.path == "/api/save_labels":
            return self._send(200, {"ok": True, "path": str(out_path), "num_labeled": num_labeled})

        # /api/finalize: save (done) + merge into features + optional evaluate
        try:
            res = _finalize(ds, pid, out_path, bool(body.get("evaluate", True)))
        except subprocess.TimeoutExpired:
            res = {"ok": False, "error": "finalize timed out"}
        except Exception as exc:  # noqa: BLE001
            res = {"ok": False, "error": str(exc)}
        res["num_labeled"] = num_labeled
        return self._send(200 if res.get("ok") else 500, res)

    def _serve_file(self, path: Path, ctype: str):
        if not path.is_file():
            return self._send(404, {"error": "missing"})
        self._send(200, path.read_bytes(), ctype)


def main():
    global OUTPUT_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default=str(OUTPUT_DIR), help="Folder holding dataset subdirs")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    OUTPUT_DIR = Path(args.output).resolve()

    ds = _datasets()
    summary = ", ".join("{}({})".format(d["name"], d["count"]) for d in ds) or "none found"
    print(f"Serving MFGEN viewer on http://localhost:{args.port}/")
    print(f"Output dir: {OUTPUT_DIR}")
    print(f"Datasets: {summary}")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
