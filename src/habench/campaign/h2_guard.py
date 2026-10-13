"""Guards of the H2 phase (lead ι): the frozen code stays untouched and the Study B data trees are never written.

- `frozen_core(repo)`: SHA-256 of every file the H2 phase must leave untouched, read from git objects.
  - Part `core` holds the files of `seal.FROZEN_PATHS` and of the P4 freeze manifest as of the Study B code commit
    (`seal`'s `code_commit`, 720f606), restricted to the files the study-c branch did not change.
  - Part `collection` holds the files the study-c branch changed or added over 720f606 (the main session's collection
    code, plans and tests), as of the branch base (038fddb).
- `check_frozen_core(repo, manifest)` lists the files whose working-tree bytes differ from the manifest or are missing.
- `study_b_listing(data_dir)` digests (path, size, mtime_ns) under `truth/`, `runs/`, `analysis/` and `views/` of the
  Study B data directory and hashes `truth/hmac.key`. It never enters a sealed or test subtree (`truth/sealed`,
  `*/test`): their presence is recorded, their contents are not listed.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

from habench import seal

FROZEN_BASE = "720f60675eb21366b82c36716ff69ea523dbf357"  # Study B code commit (repro/freeze_manifest.json)
COLLECTION_BASE = "038fddbbda251950e931de7161fb76ea71150105"  # study-c at the start of the H2 phase
LISTED = ("truth", "runs", "analysis", "views")
NOT_ENTERED = (("truth", "sealed"), ("truth", "test"), ("runs", "test"), ("analysis", "test"), ("views", "test"))


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout


def _tracked(repo: Path, commit: str) -> set[str]:
    return set(_git(repo, "ls-tree", "-r", "--name-only", "-z", commit).decode("utf-8").split("\0")) - {""}


def _blob_sha256(repo: Path, commit: str, path: str) -> str:
    return hashlib.sha256(_git(repo, "cat-file", "blob", f"{commit}:{path}")).hexdigest()


def _frozen(path: str, freeze_files: set[str]) -> bool:
    return path in freeze_files or any(path == p or path.startswith(p + "/") for p in seal.FROZEN_PATHS)


def frozen_core(repo: Path) -> dict:
    """The manifest of files the H2 phase must not change (see the module docstring)."""
    freeze = json.loads(_git(repo, "cat-file", "blob", f"{FROZEN_BASE}:repro/freeze_manifest.json")
                        if "repro/freeze_manifest.json" in _tracked(repo, FROZEN_BASE)
                        else _git(repo, "cat-file", "blob", f"{COLLECTION_BASE}:repro/freeze_manifest.json"))
    freeze_files = set(freeze["files"])
    base, branch = _tracked(repo, FROZEN_BASE), _tracked(repo, COLLECTION_BASE)
    changed = set(_git(repo, "diff", "--name-only", "-z", FROZEN_BASE, COLLECTION_BASE).decode("utf-8").split("\0"))
    changed.discard("")
    core = {p: _blob_sha256(repo, FROZEN_BASE, p) for p in sorted(base)
            if _frozen(p, freeze_files) and p not in changed}
    collection = {p: _blob_sha256(repo, COLLECTION_BASE, p) for p in sorted(branch & changed)
                  if _frozen(p, freeze_files) or p.startswith("repro/campaign_plan") or p == "repro/freeze_manifest.json"}
    return {"core_commit": FROZEN_BASE, "collection_commit": COLLECTION_BASE, "core": core, "collection": collection}


def check_frozen_core(repo: Path, manifest: dict) -> list[str]:
    """Files of either part whose working-tree SHA-256 differs from the manifest, or that are missing."""
    bad = []
    for part in ("core", "collection"):
        for path, sha in sorted(manifest[part].items()):
            p = repo / path
            if not p.is_file():
                bad.append(f"{part}: missing {path}")
            elif hashlib.sha256(p.read_bytes()).hexdigest() != sha:
                bad.append(f"{part}: changed {path}")
    return bad


def study_b_listing(data_dir: Path) -> dict:
    """Digest per listed tree and per first-level subdirectory, file counts, and the HMAC key hash."""
    out: dict = {"data_dir": str(data_dir), "trees": {}, "not_entered": {}}
    for top in LISTED:
        root = data_dir / top
        lines: dict[str, list[str]] = {}
        if root.is_dir():
            for dirpath, dirnames, filenames in os.walk(root):
                rel_dir = Path(dirpath).relative_to(data_dir)
                dirnames[:] = sorted(d for d in dirnames if (rel_dir / d).parts[:2] not in NOT_ENTERED)
                for name in sorted(filenames):
                    rel = rel_dir / name
                    st = (data_dir / rel).lstat()
                    sub = "/".join(rel.parts[:2]) if len(rel.parts) > 2 else top
                    lines.setdefault(sub, []).append(f"{rel.as_posix()}\t{st.st_size}\t{st.st_mtime_ns}")
        out["trees"][top] = {
            sub: {"files": len(ls), "sha256": hashlib.sha256("\n".join(ls).encode("utf-8")).hexdigest()}
            for sub, ls in sorted(lines.items())
        }
    for parts in NOT_ENTERED:
        out["not_entered"]["/".join(parts)] = (data_dir.joinpath(*parts)).exists()
    key = data_dir / "truth" / "hmac.key"
    out["hmac_key_sha256"] = hashlib.sha256(key.read_bytes()).hexdigest() if key.is_file() else None
    return out


def listing_diff(before: dict, after: dict) -> list[str]:
    """Human-readable differences between two `study_b_listing` results ([] when identical)."""
    diffs = []
    for top in LISTED:
        a, b = before["trees"].get(top, {}), after["trees"].get(top, {})
        for sub in sorted(a.keys() | b.keys()):
            if a.get(sub) != b.get(sub):
                diffs.append(f"{sub}: {a.get(sub)} -> {b.get(sub)}")
    if before["not_entered"] != after["not_entered"]:
        diffs.append(f"not_entered: {before['not_entered']} -> {after['not_entered']}")
    if before["hmac_key_sha256"] != after["hmac_key_sha256"]:
        diffs.append("truth/hmac.key changed")
    return diffs
