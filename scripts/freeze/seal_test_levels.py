"""Generate and seal the test-only threshold levels at the P4 freeze (SPEC 4.1, R28, D7.5, A20).

Grid: step 0.005 on [0.50, 0.75]. Removed: every value cited anywhere in docs/, tests/data/ or repro/*.yaml
(a superset of the SPEC rule "docs/design, the SPEC and its examples") and the dev/cal levels. Four values per
threshold factor are drawn with a seed generated here. The list is written only under
<HAB_DATA_DIR>/truth/sealed/test_levels.json; this script prints its SHA-256 and counts, never the values.

usage: uv run python scripts/freeze/seal_test_levels.py [--dry-run]
"""

import argparse
import hashlib
import json
import os
import random
import re
import secrets
import sys
from pathlib import Path

from habench.scenarios.levels import DEV_CAL_THRESHOLDS, sealed_levels_path

REPO = Path(__file__).resolve().parents[2]
NUMBER = re.compile(r"(?<![\d.,])0[.,](\d{1,3})(?!\d)")
FACTORS = ("ent_thr", "icd_thr")
N_DRAWN = 4


def grid() -> list[float]:
    return [round(0.50 + 0.005 * i, 3) for i in range(51)]


def cited_values() -> set[float]:
    files = [*REPO.glob("docs/**/*.md"), *REPO.glob("tests/data/*.json"), *REPO.glob("repro/*.yaml")]
    out: set[float] = set()
    for f in files:
        for m in NUMBER.finditer(f.read_text(encoding="utf-8", errors="replace")):
            out.add(round(float("0." + m.group(1)), 3))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="report counts only; draw and write nothing")
    args = ap.parse_args()
    g = grid()
    burned = {v for v in cited_values() if v in g}
    dev_cal = {round(v, 3) for vs in DEV_CAL_THRESHOLDS.values() for v in vs}
    pool = [v for v in g if v not in burned and v not in dev_cal]
    print(f"grid {len(g)} values; burned (cited) {len(burned)}; dev/cal {len(dev_cal & set(g))}; pool {len(pool)}")
    if len(pool) < 2 * N_DRAWN:
        print("pool too small for a sealed draw", file=sys.stderr)
        return 1
    if args.dry_run:
        return 0
    path = sealed_levels_path()
    if path.exists():
        print(f"{path} already exists; refusing to overwrite a sealed list", file=sys.stderr)
        return 1
    seed = secrets.randbits(64)
    sealed = {"seed": seed, "grid_step": 0.005, "grid_range": [0.50, 0.75], "n_burned": len(burned),
              "excluded": sorted(burned | dev_cal), "pool": pool}
    for f in FACTORS:
        sealed[f] = sorted(random.Random(f"{seed}|{f}").sample(pool, N_DRAWN))
    blob = json.dumps(sealed, sort_keys=True, separators=(",", ":")).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(blob)
    print(f"sealed test levels written to {path}")
    print(f"sha256 {hashlib.sha256(blob).hexdigest()}  ({len(blob)} bytes; values not shown)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
