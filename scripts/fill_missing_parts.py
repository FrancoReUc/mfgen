"""Fill missing gx_* parts in an existing dataset folder.

Uses subprocess per index so OCC segfaults do not kill the whole batch.
Bumps the part seed when placement fails or the worker crashes.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from build_dataset import _worker
from stats import emit_dataset_stats

SEED_BUMP = 999_983


def existing_indices(step_dir: Path, lo: int, hi: int) -> set[int]:
    have: set[int] = set()
    for path in step_dir.glob("gx_*.step"):
        try:
            idx = int(path.stem.split("_")[1])
        except (IndexError, ValueError):
            continue
        if lo <= idx <= hi:
            have.add(idx)
    return have


def try_build_one(
    idx: int,
    base_seed: int,
    out_dir: str,
    min_f: int,
    max_f: int,
    cube: float,
    dim_mode: str,
    stock_mode: str,
    allow_turning: bool,
    min_face_area: float,
    max_attempts: int,
    seed_bumps: int,
) -> tuple[bool, str]:
    """Try original seed then bumped seeds in an isolated subprocess."""
    for bump in range(seed_bumps):
        seed = base_seed + bump * SEED_BUMP
        result = _run_worker_subprocess(
            idx,
            seed,
            out_dir,
            min_f,
            max_f,
            cube,
            dim_mode,
            stock_mode,
            allow_turning,
            min_face_area,
            max_attempts,
        )
        if result.startswith("OK"):
            return True, result
    return False, result


def _worker_args(
    idx: int,
    seed: int,
    out_dir: str,
    min_f: int,
    max_f: int,
    cube: float,
    dim_mode: str,
    stock_mode: str,
    allow_turning: bool,
    min_face_area: float,
    max_attempts: int,
) -> tuple:
    return (
        idx,
        seed,
        out_dir,
        min_f,
        max_f,
        cube,
        dim_mode,
        stock_mode,
        allow_turning,
        min_face_area,
        max_attempts,
    )


def _run_worker_inprocess(*args) -> str:
    return _worker(_worker_args(*args))


def _run_worker_subprocess(
    idx: int,
    seed: int,
    out_dir: str,
    min_f: int,
    max_f: int,
    cube: float,
    dim_mode: str,
    stock_mode: str,
    allow_turning: bool,
    min_face_area: float,
    max_attempts: int,
) -> str:
    code = subprocess.call(
        [
            sys.executable,
            str(Path(__file__).resolve()),
            "--single",
            str(idx),
            str(seed),
            out_dir,
            str(min_f),
            str(max_f),
            str(cube),
            dim_mode,
            stock_mode,
            "1" if allow_turning else "0",
            str(min_face_area),
            str(max_attempts),
        ],
        cwd=str(Path(__file__).resolve().parent.parent),
    )
    if code == 0:
        return f"OK gx_{idx:06d}.step"
    return f"FAIL gx_{idx:06d}.step subprocess exit {code}"


def main() -> None:
    ap = argparse.ArgumentParser(description="Fill missing parts in a dataset folder")
    ap.add_argument("--out", required=False)
    ap.add_argument("--target", type=int, default=30_000)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--min-features", type=int, default=5)
    ap.add_argument("--max-features", type=int, default=6)
    ap.add_argument("--cube", type=float, default=10.0)
    ap.add_argument("--dim-mode", default="random")
    ap.add_argument("--stock-mode", default="random_box")
    ap.add_argument("--allow-turning", action="store_true")
    ap.add_argument("--min-face-area", type=float, default=3.0)
    ap.add_argument("--max-attempts", type=int, default=48)
    ap.add_argument("--seed-bumps", type=int, default=32, help="Extra seeds if build fails/crashes")
    ap.add_argument("--no-stats", action="store_true")
    ap.add_argument("--single", nargs=11, help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.single:
        idx = int(args.single[0])
        seed = int(args.single[1])
        out_dir = args.single[2]
        min_f = int(args.single[3])
        max_f = int(args.single[4])
        cube = float(args.single[5])
        dim_mode = args.single[6]
        stock_mode = args.single[7]
        allow_turning = args.single[8] == "1"
        min_face_area = float(args.single[9])
        max_attempts = int(args.single[10])
        result = _run_worker_inprocess(
            idx,
            seed,
            out_dir,
            min_f,
            max_f,
            cube,
            dim_mode,
            stock_mode,
            allow_turning,
            min_face_area,
            max_attempts,
        )
        print(result)
        raise SystemExit(0 if result.startswith("OK") else 1)

    if not args.out:
        raise SystemExit("--out is required unless using --single")

    out = Path(args.out)
    step_dir = out / "step"
    step_dir.mkdir(parents=True, exist_ok=True)
    hi = args.start + args.target - 1
    missing = sorted(
        set(range(args.start, args.start + args.target)) - existing_indices(step_dir, args.start, hi)
    )
    if not missing:
        print(f"No gaps in gx_{args.start:06d}..gx_{hi:06d}")
        if not args.no_stats:
            emit_dataset_stats(out)
        return

    print(f"Filling {len(missing)} missing parts in {out}")
    ok = 0
    fail = 0
    for n, idx in enumerate(missing, 1):
        base_seed = args.seed + idx
        success, line = try_build_one(
            idx,
            base_seed,
            str(out),
            args.min_features,
            args.max_features,
            args.cube,
            args.dim_mode,
            args.stock_mode,
            args.allow_turning,
            args.min_face_area,
            args.max_attempts,
            args.seed_bumps,
        )
        if success:
            ok += 1
            print(f"[{n}/{len(missing)}] {line}")
        else:
            fail += 1
            print(f"[{n}/{len(missing)}] {line}")

    have = len(existing_indices(step_dir, args.start, hi))
    print(f"Fill done: +{ok} ok, {fail} still missing, total {have}/{args.target}")

    if not args.no_stats and ok > 0:
        emit_dataset_stats(out)


if __name__ == "__main__":
    main()
