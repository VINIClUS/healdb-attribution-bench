"""Write repro/freeze_manifest.json at the P4 freeze (protocol §14, §15.1).

Records the code commit and the sha256 of every normative and reproduction file, the digest of the cal truth tree
and of the cal-v1 batch manifests (the calibration basis), and the sha256 of the sealed test-level list and of the
HMAC key (never their contents). dev is left out: dev-s60 runs after the freeze, exploratory, and keeps writing
truth/dev. Refuses a dirty tree, and refuses to run before the sealed list exists unless --dry-run.

usage: uv run python scripts/freeze/write_freeze_manifest.py [--dry-run]
"""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from habench.data.store import DATA_DIR
from habench.scenarios.levels import sealed_levels_path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "repro" / "freeze_manifest.json"
FILES = (
    "docs/protocolo/Protocolo_Experimental_HealDB_Revisado_v0_2.md", "docs/protocolo_confirmatorio_v1_0.md",
    "docs/SPEC.md", "tests/data/spec_examples.json", "docs/decisoes.md", "docs/deviations.md",
    "pyproject.toml", "uv.lock",
)
GLOBS = ("repro/*.csv", "repro/*.yaml", "repro/*.json", "repro/analysis/**/*", "third_party/bugdoc/**/*")
PARTITIONS = ("cal",)
BATCHES = (("cal", "cal-v1"),)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_digest(root: Path) -> tuple[str, int]:
    """sha256 over sorted 'relative path NUL sha256' lines of every file under root."""
    files = sorted(p for p in root.rglob("*") if p.is_file())
    lines = "".join(f"{p.relative_to(root).as_posix()}\0{sha256(p)}\n" for p in files)
    return hashlib.sha256(lines.encode()).hexdigest(), len(files)


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True).stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="report what would be recorded; write nothing")
    args = ap.parse_args()
    if git("status", "--porcelain", "--untracked-files=no"):
        print("tracked files are modified; commit before freezing", file=sys.stderr)
        return 1
    sealed = sealed_levels_path()
    if not sealed.exists() and not args.dry_run:
        print(f"{sealed} does not exist; run scripts/freeze/seal_test_levels.py first", file=sys.stderr)
        return 1
    paths = {REPO / f for f in FILES}
    for g in GLOBS:
        paths |= {p for p in REPO.glob(g) if p.is_file() and "__pycache__" not in p.parts}
    paths.discard(OUT)
    missing = sorted(str(p.relative_to(REPO)) for p in paths if not p.exists())
    if missing:
        print(f"missing: {missing}", file=sys.stderr)
        if not args.dry_run:
            return 1
        paths -= {REPO / m for m in missing}
    truth = {}
    for part in PARTITIONS:
        digest, n = tree_digest(DATA_DIR / "truth" / part)
        truth[part] = {"tree_sha256": digest, "files": n}
    runs = {}
    for part, batch in BATCHES:
        manifests = sorted((DATA_DIR / "runs" / part / batch).glob("manifest*.json"))
        runs[f"{part}/{batch}"] = {m.name: sha256(m) for m in manifests}
    manifest = {
        "freeze": "freeze-v1.0", "protocol": "v0.2", "spec": "v0.2.1",
        "code_commit": git("rev-parse", "HEAD"),
        "files": {p.relative_to(REPO).as_posix(): sha256(p) for p in sorted(paths)},
        "truth": truth, "runs": runs,
        "hmac_key_sha256": sha256(DATA_DIR / "truth" / "hmac.key"),
        "sealed_test_levels_sha256": sha256(sealed) if sealed.exists() else None,
    }
    print(f"code {manifest['code_commit'][:12]}; {len(manifest['files'])} files; truth "
          + ", ".join(f"{k} {v['files']} files" for k, v in truth.items())
          + "; runs " + ", ".join(f"{k} {len(v)} shard manifests" for k, v in runs.items()))
    if args.dry_run:
        return 0
    OUT.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
