"""Central gate of the sealed test partition (protocol §14; confirmatory protocol v1.0 §7.2, DP-12).

Every entry point that could touch the test partition asks this module (through the module attribute, so a single
monkeypatch opens the gate everywhere). dev and cal are always open. `test` opens only when all of these hold:

- the user's unseal record `<HAB_DATA_DIR>/truth/sealed/unseal.json` exists, with `preregistration`, `date`,
  `freeze_manifest_sha256` and `sealed_levels_sha256`;
- `freeze_manifest_sha256` is the sha256 of `repro/freeze_manifest.json`;
- `sealed_levels_sha256` is the sha256 of the sealed list, which is also the one recorded in the manifest;
- the code is the manifest's `code_commit`: no committed difference between it and HEAD under `FROZEN_PATHS`, and
  no uncommitted (or untracked, not ignored) change there. Docs-only commits after the freeze keep the gate open;
- every file of `FROZEN_INPUTS` (parameters the confirmatory run reads, outside the code paths) has the sha256 the
  manifest records for it under `files`, or is absent from both;
- the view-id key `<HAB_DATA_DIR>/truth/hmac.key` has the sha256 recorded as `hmac_key_sha256`, or is absent from
  both.

Without the record nothing else is read: the closed path stats one file. The campaign and the annotation kit do not
ask the gate; they stay sealed for test whatever the record says.

`uv run python -m habench.seal status` prints the state and every reason it is closed.

This module is imported by the method process (via `views.layout`): it must not import `habench.pipeline`,
`habench.oracle` or `habench.scenarios`.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from habench.types import SealedError

SEALED = ("test",)
REPO = Path(__file__).resolve().parents[2]
FROZEN_PATHS = ("src", "tests", "scripts", "third_party", "pyproject.toml", "uv.lock")
FROZEN_INPUTS = ("repro/calibration.json", "repro/analysis/precision_sim.json", "repro/scenario_catalog.yaml",
                 "repro/split_manifest.csv", "repro/corpus_groups.csv")
UNSEAL_FIELDS = ("preregistration", "date", "freeze_manifest_sha256", "sealed_levels_sha256")
FREEZE_MANIFEST = Path("repro") / "freeze_manifest.json"


def sealed_dir() -> Path:
    data_dir = Path(os.environ.get("HAB_DATA_DIR", "/home/vinicius/hab-data"))  # read at call time
    return data_dir / "truth" / "sealed"


def sealed_levels_path() -> Path:
    return sealed_dir() / "test_levels.json"


def unseal_path() -> Path:
    return sealed_dir() / "unseal.json"


def hmac_key_path() -> Path:
    return sealed_dir().parent / "hmac.key"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _stamp(path: Path) -> tuple[int, int] | None:
    try:
        st = path.stat()
    except FileNotFoundError:
        return None
    return st.st_mtime_ns, st.st_size


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def code_reasons(repo: Path, commit: str) -> list[str]:
    """Why the code under `FROZEN_PATHS` is not the frozen `commit` (empty when it is)."""
    if _git(repo, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
        return [f"code_commit {commit} is not a commit of {repo}"]
    out = []
    diff = _git(repo, "diff", "--name-only", commit, "HEAD", "--", *FROZEN_PATHS)
    if diff.returncode != 0:
        out.append(f"git diff {commit} HEAD failed: {diff.stderr.strip()}")
    elif diff.stdout.strip():
        files = diff.stdout.split()
        out.append(f"code differs from code_commit {commit[:12]} in {len(files)} file(s): {', '.join(files[:5])}")
    status = _git(repo, "status", "--porcelain", "--", *FROZEN_PATHS)
    if status.returncode != 0:
        out.append(f"git status failed: {status.stderr.strip()}")
    elif status.stdout.strip():
        files = [line[3:] for line in status.stdout.splitlines()]
        out.append(f"uncommitted changes in frozen paths: {', '.join(files[:5])}")
    return out


def gate_reasons(repo: Path = REPO) -> list[str]:
    """Every reason the test partition is closed; empty when the gate is open."""
    record = unseal_path()
    manifest_path = repo / FREEZE_MANIFEST
    levels = sealed_levels_path()
    inputs = tuple(_stamp(p) for p in (*(repo / p for p in FROZEN_INPUTS), hmac_key_path()))
    return list(_gate_reasons(repo, record, _stamp(record), manifest_path, _stamp(manifest_path), levels,
                              _stamp(levels), inputs))


@functools.lru_cache(maxsize=8)
def _gate_reasons(repo: Path, record: Path, record_stamp, manifest_path: Path, manifest_stamp, levels: Path,
                  levels_stamp, inputs_stamp) -> tuple[str, ...]:
    """Cached per process on the files' stats: every candidate contrast of a test batch asks the gate."""
    if record_stamp is None:
        return (f"no unseal record at {record}",)
    try:
        rec = json.loads(record.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        return (f"unseal record {record} is not readable JSON: {e}",)
    if not isinstance(rec, dict):
        return (f"unseal record {record} is not a JSON object",)
    out = []
    missing = [f for f in UNSEAL_FIELDS if not rec.get(f)]
    if missing:
        out.append(f"unseal record lacks {', '.join(missing)}")
    manifest = None
    if manifest_stamp is None:
        out.append(f"{FREEZE_MANIFEST} is missing")
    else:
        digest = _sha256(manifest_path)
        if rec.get("freeze_manifest_sha256") != digest:
            out.append(f"freeze_manifest_sha256 {rec.get('freeze_manifest_sha256')!r} is not the sha256 of "
                       f"{FREEZE_MANIFEST} ({digest})")
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            out.append(f"{FREEZE_MANIFEST} is not valid JSON: {e}")
    if levels_stamp is None:
        out.append(f"sealed list {levels} is missing")
    else:
        digest = _sha256(levels)
        if rec.get("sealed_levels_sha256") != digest:
            out.append(f"sealed_levels_sha256 {rec.get('sealed_levels_sha256')!r} is not the sha256 of the sealed "
                       f"list ({digest})")
        if manifest is not None and manifest.get("sealed_test_levels_sha256") != digest:
            out.append(f"the sealed list ({digest}) is not the one in {FREEZE_MANIFEST} "
                       f"({manifest.get('sealed_test_levels_sha256')!r})")
    if manifest is not None:
        commit = manifest.get("code_commit")
        if not commit:
            out.append(f"{FREEZE_MANIFEST} has no code_commit")
        else:
            out += code_reasons(repo, commit)
        files = manifest.get("files") or {}
        for p in FROZEN_INPUTS:
            have = _sha256(repo / p) if (repo / p).exists() else None
            if files.get(p) != have:
                out.append(f"{p} is not the file recorded in {FREEZE_MANIFEST} (sha256 {have!r}, "
                           f"recorded {files.get(p)!r})")
        key = hmac_key_path()
        have = _sha256(key) if key.exists() else None
        if manifest.get("hmac_key_sha256") != have:
            out.append(f"{key} is not the key recorded in {FREEZE_MANIFEST} (sha256 {have!r}, "
                       f"recorded {manifest.get('hmac_key_sha256')!r})")
    return tuple(out)


def cache_clear() -> None:
    _gate_reasons.cache_clear()


def is_open(partition: str) -> bool:
    return partition not in SEALED or not gate_reasons()


def require_open(partition: str) -> None:
    if not is_open(partition):  # through is_open, so patching either function opens the gate in tests
        reasons = gate_reasons() if partition in SEALED else []
        detail = f": {'; '.join(reasons)}" if reasons else ""
        raise SealedError(f"the {partition} partition is sealed{detail}")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv != ["status"]:
        print("usage: python -m habench.seal status", file=sys.stderr)
        return 2
    reasons = gate_reasons()
    print(f"unseal record: {unseal_path()}")
    print(f"code: {REPO}")
    print("dev, cal: open")
    print("test: " + ("OPEN" if not reasons else "closed"))
    for r in reasons:
        print(f"  - {r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
