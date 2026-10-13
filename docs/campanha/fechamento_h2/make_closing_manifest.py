"""Writes `repro/h2_closing_manifest.json` (main session, H2 closing, 2026-10-13): what the closing checks ran on and
what they produced, by SHA-256. It records evidence; it is not a freeze record.

- the refs checked (candidate, audited commit, main, study-c, freeze-v1.0) and the candidate's own manifest
  (`repro/h2_manifest.json`, SHA-256 of its blob in the candidate);
- the closing scripts (`docs/campanha/fechamento_h2/**`, this file included), the start inventory, every output
  under `<closing>/out` and every run log and record under `<closing>/logs`, each with its SHA-256;
- per run: exit code, duration, git HEAD, argv;
- the session transcripts the timeline and launch checks read (the paths of run 03's argv), with their SHA-256 (added
  after the review, finding F-2.4).

Run from the closing worktree: `python3 -I docs/campanha/fechamento_h2/make_closing_manifest.py`.
"""

import hashlib
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CLOSING = Path("/home/vinicius/hab-data/h2/closing")
OUT = REPO / "repro" / "h2_closing_manifest.json"
REFS = {"candidate": "4d75e6aa2834c725d86494fe8d0f1fa9ccc28e85", "audited": "ebb94e0d85bdfdfd70d603eb35977c9d529aaa1d",
        "main": "main", "study-c": "study-c", "freeze-v1.0": "freeze-v1.0", "freeze-v1.0^{commit}": "freeze-v1.0^{commit}"}

# Runs whose script was edited afterwards; the scripts recorded here are the versions of the later runs.
SUPERSEDED = {
    "03-timeline": "first version of timeline_sessao.py (no producer of the type I results); superseded by 03b, "
                   "whose output is out/timeline_sessao_v2.json; out/timeline_sessao.json is the 03 output",
    "04-probe-c-outside-cwd-m": "refused by the core (`landlock: the truth root lies under an allowed path`): the "
                                "cwd contained the synthetic truth root; relaunched as 04-probe-c2 from an empty cwd",
    "08-check-blocks": "check_blocks.py without version (d); 08b rewrote out/check_blocks.json with the same (a)-(c)",
    "09-check-science": "TypeError before any output (risk read as a number, it is an interval); fixed, run as 09b",
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True).stdout.strip()


def files(root: Path) -> dict[str, str]:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError(f"symlink in {root}: {p}")
        if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".lock"):
            out[str(p.relative_to(root))] = sha(p)
    return out


def transcripts() -> dict[str, str]:
    argv = json.loads((CLOSING / "logs" / "03-timeline.json").read_text())["argv"]
    paths = argv[argv.index("--out") + 2:]
    return {p: sha(Path(p)) for p in paths}


def main() -> int:
    refs = {k: git("rev-parse", v) for k, v in REFS.items()}
    original = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"{refs['candidate']}:repro/h2_manifest.json"],
                              check=True, capture_output=True).stdout
    runs = {}
    for rec in sorted((CLOSING / "logs").glob("*.json")):
        r = json.loads(rec.read_text())
        runs[r["run_id"]] = {k: r[k] for k in ("exit_code", "seconds", "git_head", "argv", "start", "end")}
    locks = sorted(p.name for p in (CLOSING / "logs").glob("*.lock"))
    out = {
        "what": "evidence of the H2 closing checks (main session); not a freeze record",
        "state": "candidata exploratória não congelada",
        "label": "exploratório (dev/cal)",
        "date": "2026-10-13",
        "refs": refs,
        "candidate_manifest": {"path": "repro/h2_manifest.json", "sha256": hashlib.sha256(original).hexdigest()},
        "scripts": {f"docs/campanha/fechamento_h2/{k}": v for k, v in files(REPO / "docs/campanha/fechamento_h2").items()},
        "inventory_start": {"path": str(CLOSING / "inventory-start.json"), "sha256": sha(CLOSING / "inventory-start.json")},
        "outputs": {"root": str(CLOSING / "out"), "files": files(CLOSING / "out")},
        "logs": {"root": str(CLOSING / "logs"), "files": files(CLOSING / "logs"), "locks_left": locks},
        "runs": runs,
        "superseded_runs": SUPERSEDED,
        "transcripts": transcripts(),
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(OUT, len(out["scripts"]), len(out["outputs"]["files"]), len(out["logs"]["files"]), locks)
    return 0 if not locks else 1


if __name__ == "__main__":
    raise SystemExit(main())
