"""Binds each closing output to the script version recorded in `repro/h2_closing_manifest.json` (main session,
2026-10-13). The run records do not hash the script they ran; this reruns each check with its recorded argv, from the
committed scripts, writing to a scratch directory, and compares the new output with the stored one by SHA-256.

- `check_preservation`: compared without `new_refs`, which records `h2-close`'s own tip (it moves with every commit).
- `check_engines` (run 02, ten minutes of CPU) is not rerun: its binding stays the run record and the script at
  commit 1.

Run from the closing worktree with a clean tree: `python3 -I docs/campanha/fechamento_h2/rebind.py --scratch <dir>`.
"""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LOGS = Path("/home/vinicius/hab-data/h2/closing/logs")
RUNS = ("01-check-manifest", "03c-timeline-window", "07-check-keys", "08b-check-blocks", "09c-check-science",
        "10-check-preservation", "14b-launches")
VOLATILE = {"10-check-preservation": ("new_refs",)}


def digest(path: Path, drop: tuple[str, ...]) -> str:
    if not drop:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    d = json.loads(path.read_text())
    return hashlib.sha256(json.dumps({k: v for k, v in d.items() if k not in drop}, sort_keys=True).encode()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", type=Path, required=True)
    a = ap.parse_args()
    if subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "docs/campanha/fechamento_h2"],
                      capture_output=True, text=True, check=True).stdout.strip():
        raise SystemExit("the closing scripts have uncommitted changes")
    a.scratch.mkdir(parents=True, exist_ok=False)
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    out = {"head": head, "runs": {}}
    for run in RUNS:
        argv = json.loads((LOGS / f"{run}.json").read_text())["argv"]
        i = argv.index("--out")
        stored = Path(argv[i + 1])
        fresh = a.scratch / stored.name
        p = subprocess.run([*argv[:i + 1], str(fresh), *argv[i + 2:]], cwd=REPO, capture_output=True, text=True)
        drop = VOLATILE.get(run, ())
        same = p.returncode == 0 and fresh.exists() and digest(fresh, drop) == digest(stored, drop)
        out["runs"][run] = {"exit_code": p.returncode, "stored": str(stored), "equal": same,
                            "compared_without": list(drop)}
    out["ok"] = all(r["equal"] for r in out["runs"].values())
    (a.scratch / "rebind.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
