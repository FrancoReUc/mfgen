"""Aggregate klass counts from *_detailed.json and plot like DecTree."""

from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

BAR_COLOR = (229 / 255, 28 / 255, 68 / 255)
DONUT_COLORS = [
    (255, 210, 90),
    (249, 179, 47),
    (215, 150, 35),
    (240, 90, 110),
    (229, 28, 68),
    (190, 20, 50),
    (120, 200, 160),
    (0, 166, 124),
    (0, 136, 104),
    (207, 224, 252),
    (165, 196, 250),
    (130, 190, 240),
    (100, 140, 190),
    (0, 113, 185),
    (0, 93, 165),
    (0, 80, 155),
]


@dataclass(frozen=True)
class LabelDistribution:
    """Per-klass counts derived from detailed JSON exports."""

    feature_counts: Dict[str, int]
    part_counts: Dict[str, int]
    n_parts: int
    n_features: int
    n_faces: int

    def sorted_features(self) -> List[Tuple[str, int]]:
        return sorted(self.feature_counts.items(), key=lambda kv: (-kv[1], kv[0]))


def _iter_json_files(json_dir: Path) -> Iterable[Path]:
    return sorted(json_dir.glob("*_detailed.json"))


def collect_label_distribution(json_dir: str | Path) -> LabelDistribution:
    """Count unique machining features (not faces) per label."""
    root = Path(json_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"JSON directory not found: {root}")

    feature_counts: Counter[str] = Counter()
    part_counts: Counter[str] = Counter()
    n_parts = 0
    n_faces = 0

    for path in _iter_json_files(root):
        data = json.loads(path.read_text(encoding="utf-8"))
        part_id = data.get("part_id", path.stem)
        faces: Sequence[dict] = data.get("faces", [])
        n_parts += 1
        n_faces += len(faces)

        seen_groups: set[tuple[str, str]] = set()
        labels_in_part: set[str] = set()
        for face in faces:
            label = face.get("label", "")
            if not label or label == "stock":
                continue
            group = face.get("feature_group_id") or f"{label}__{face.get('id', 0)}"
            key = (part_id, group)
            if key in seen_groups:
                continue
            seen_groups.add(key)
            feature_counts[label] += 1
            labels_in_part.add(label)

        for label in labels_in_part:
            part_counts[label] += 1

    return LabelDistribution(
        feature_counts=dict(feature_counts),
        part_counts=dict(part_counts),
        n_parts=n_parts,
        n_features=sum(feature_counts.values()),
        n_faces=n_faces,
    )


def write_label_distribution_csv(dist: LabelDistribution, csv_path: str | Path) -> None:
    path = Path(csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    labels = sorted(
        set(dist.feature_counts) | set(dist.part_counts),
        key=lambda name: (-dist.feature_counts.get(name, 0), name),
    )
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "label",
                "feature_count",
                "part_count",
                "feature_pct",
                "part_pct",
            ],
        )
        writer.writeheader()
        for label in labels:
            fc = dist.feature_counts.get(label, 0)
            pc = dist.part_counts.get(label, 0)
            writer.writerow(
                {
                    "label": label,
                    "feature_count": fc,
                    "part_count": pc,
                    "feature_pct": round(100.0 * fc / dist.n_features, 2)
                    if dist.n_features
                    else 0.0,
                    "part_pct": round(100.0 * pc / dist.n_parts, 2)
                    if dist.n_parts
                    else 0.0,
                }
            )


def plot_label_distribution(
    dist: LabelDistribution,
    output_path: str | Path,
    *,
    title: str = "Label distribution",
) -> Path:
    """Bar + donut chart (DecTree-style) saved to ``output_path``."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    if not dist.feature_counts:
        raise ValueError("No non-stock labels found in JSON files")

    labels = [name for name, _ in dist.sorted_features()]
    counts = np.array([dist.feature_counts[name] for name in labels], dtype=float)
    total = counts.sum()

    # Slightly wider/taller canvas + smaller type so many classes stay readable.
    fig, axes = plt.subplots(1, 2, figsize=(16, 9))

    ax_bar = axes[0]
    x = np.arange(len(labels))
    ax_bar.bar(x, counts, color=BAR_COLOR)
    ax_bar.set_title(f"{title} — count", fontsize=10, pad=8)
    ax_bar.set_xlabel("Feature type", fontsize=8)
    ax_bar.set_ylabel("Feature count", fontsize=8)
    ax_bar.tick_params(axis="y", labelsize=7)
    ax_bar.set_xticks(x)
    ax_bar.set_xticklabels(labels, rotation=45, ha="right", fontsize=5.5)

    ax_pie = axes[1]
    colors = [
        (r / 255, g / 255, b / 255)
        for r, g, b in DONUT_COLORS[: len(labels)]
    ]
    wedges, _ = ax_pie.pie(
        counts,
        labels=None,
        colors=colors,
        startangle=50,
        wedgeprops=dict(width=0.36, edgecolor="white"),
    )
    ax_pie.set_title(f"{title} — share", fontsize=10, pad=14)
    ax_pie.text(0, 0, "Feature types", ha="center", va="center", fontsize=7)

    r_anchor = 1.10
    for label, wedge in zip(labels, wedges):
        theta = (wedge.theta2 + wedge.theta1) / 2.0
        rad = np.radians(theta)
        x_l = r_anchor * np.cos(rad)
        y_l = r_anchor * np.sin(rad)
        rot = theta if not (90 < theta < 270) else theta + 180
        ha = "left" if np.cos(rad) > 0 else "right"
        txt = ax_pie.text(x_l, y_l, label, ha=ha, va="center", fontsize=5)
        txt.set_rotation(rot)
        txt.set_rotation_mode("anchor")

    for pct, wedge in zip(100.0 * counts / total, wedges):
        theta = (wedge.theta2 + wedge.theta1) / 2.0
        r_pct = 0.86
        xp = r_pct * np.cos(np.radians(theta))
        yp = r_pct * np.sin(np.radians(theta))
        ax_pie.text(xp, yp, f"{pct:.1f}%", ha="center", va="center", fontsize=4.5)

    fig.suptitle(
        f"{dist.n_parts:,} parts · {dist.n_features:,} features · {dist.n_faces:,} faces",
        fontsize=9,
        y=0.98,
    )
    fig.tight_layout()
    fig.subplots_adjust(top=0.90, bottom=0.25, left=0.1, right=0.9)
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def emit_dataset_stats(
    out_dir: str | Path,
    *,
    title: str | None = None,
) -> LabelDistribution:
    """Write CSV + PNG under ``out_dir/stats`` and ``out_dir/plots``."""
    root = Path(out_dir)
    json_dir = root / "json"
    dist = collect_label_distribution(json_dir)

    stats_dir = root / "stats"
    plots_dir = root / "plots"
    csv_path = stats_dir / "label_distribution.csv"
    png_path = plots_dir / "label_distribution.png"

    write_label_distribution_csv(dist, csv_path)
    plot_label_distribution(
        dist,
        png_path,
        title=title or f"MFGEN — {root.name}",
    )

    print(f"Label stats        : {csv_path}")
    print(f"Label distribution : {png_path}")
    print(
        f"  {dist.n_parts} parts, {dist.n_features} features, "
        f"{len(dist.feature_counts)} classes"
    )
    for label, count in dist.sorted_features()[:12]:
        parts = dist.part_counts.get(label, 0)
        print(f"  {label:28s}  features={count:5d}  parts={parts:5d}")
    if len(dist.feature_counts) > 12:
        print(f"  … +{len(dist.feature_counts) - 12} more (see CSV)")

    return dist
