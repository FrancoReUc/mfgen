"""Write the per-part ``*_detailed.json`` consumed by the GNN pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List


def build_part_dict(part_id: str, face_records: List[Dict]) -> Dict:
    return {"part_id": part_id, "faces": face_records}


def write_detailed_json(out_dir: str | Path, part_id: str, face_records: List[Dict]) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    # Match the dataset naming: "<part_id>_detailed.json" with a ".step" part_id.
    stem = part_id[:-5] if part_id.endswith(".step") else part_id
    out_path = out_dir / f"{stem}_detailed.json"
    data = build_part_dict(part_id, face_records)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return out_path
