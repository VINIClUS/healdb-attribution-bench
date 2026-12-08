"""`uv run python -m habench.eval {score,calibrate,precision}`.

`score` accepts the test partition, which the central gate (`habench.seal`) keeps closed until the user's unseal
record exists; `calibrate` runs on cal and `precision` on dev/cal only.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from habench.eval.driver import B_DEFAULT, REPO


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="habench.eval")
    ap.add_argument("--data-dir", type=Path, default=Path(os.environ.get("HAB_DATA_DIR", "/home/vinicius/hab-data")))
    ap.add_argument("--repo", type=Path, default=REPO, help="where repro/ tables are written (default: this repo)")
    ap.add_argument("--B", type=int, default=B_DEFAULT)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score", help="score a runner batch and write the analysis tables (SPEC 9, 10, 13)")
    s.add_argument("--partition", choices=("dev", "cal", "test"), required=True)
    s.add_argument("--batch", required=True)
    c = sub.add_parser("calibrate", help="sweep M's rigor knob on a cal batch (SPEC 13.5)")
    c.add_argument("--batch", required=True)
    p = sub.add_parser("precision", help="precision simulation for sizing H1a (SPEC 13.6)")
    p.add_argument("--partition", choices=("dev", "cal"), required=True)
    p.add_argument("--batch", required=True)
    p.add_argument("--replicas", type=int, default=1000)
    p.add_argument("--sim-B", type=int, default=500)
    a = ap.parse_args(argv)
    if a.cmd == "score":
        from habench.eval.driver import score

        res = score(a.partition, a.batch, data_dir=a.data_dir, repo=a.repo, B=a.B)
    elif a.cmd == "calibrate":
        from habench.eval.calibrate import calibrate

        res = calibrate(a.batch, data_dir=a.data_dir, repo=a.repo, B=a.B)
    else:
        from habench.eval.precision import run

        res = run(a.partition, a.batch, data_dir=a.data_dir, repo=a.repo, replicas=a.replicas, B=a.sim_B)
    print(json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
