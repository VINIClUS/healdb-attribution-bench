"""Snapshot of the git state of every repository and worktree the report consults (read-only).

Uses `git --no-optional-locks` so that `status` does not refresh the index of the inspected worktrees.
Paths are recorded relative to ~. Untracked entries of ThesisBench and HealDB are personal or third-party
files outside this work: only the SHA-256 of each `git status` line is kept, enough to compare snapshots.
Usage: python3 -I -B estado.py <out.json>
"""
import datetime
import hashlib
import json
import subprocess
import sys
from pathlib import Path

CASA = str(Path.home())
REPOS = {
    "healdb-attribution-bench (main)": "~/code/healdb-attribution-bench",
    "worktree research-tr": "~/code/hab-wt/research-tr",
    "worktree h2-close": "~/code/hab-wt/h2-close",
    "worktree study-c": "~/code/hab-wt/study-c",
    "worktree auditf": "~/code/hab-wt/auditf",
    "worktree audit-iota": "~/code/hab-wt/audit-iota",
    "worktree audit-h2-close": "~/code/hab-wt/audit-h2-close",
    "worktree iota": "~/code/hab-wt/iota",
    "ThesisBench": "~/code/ThesisBench",
    "HealDB": "~/code/HealDB",
}
TAG_REPOS = ("healdb-attribution-bench (main)", "ThesisBench", "HealDB")
STATUS_POR_HASH = ("ThesisBench", "HealDB")


def git(path, *args):
    out = subprocess.run(["git", "--no-optional-locks", "-C", str(Path(path).expanduser()), *args],
                         capture_output=True, text=True, check=True)
    return out.stdout


def sem_casa(s: str) -> str:
    return s.replace(CASA + "/", "~/")


def redigir(nome: str, linhas: list[str]) -> list[str]:
    if nome in STATUS_POR_HASH:  # keep the two-letter status code, hash the whole line
        return [l[:2] + " sha256:" + hashlib.sha256(l.encode()).hexdigest() for l in linhas]
    return linhas


def snapshot():
    now = datetime.datetime.now(datetime.timezone.utc)
    repos = {}
    for name, path in REPOS.items():
        entry = {
            "path": path,
            "head": git(path, "rev-parse", "HEAD").strip(),
            "branch": git(path, "rev-parse", "--abbrev-ref", "HEAD").strip(),
            "status_porcelain": redigir(name, git(path, "status", "--porcelain=v1").splitlines()),
        }
        if name in TAG_REPOS:
            refs = git(path, "for-each-ref", "refs/tags",
                       "--format=%(refname:short) %(objectname) %(*objectname)").splitlines()
            entry["tags"] = refs
        repos[name] = entry
    worktrees = git(REPOS["healdb-attribution-bench (main)"], "worktree", "list", "--porcelain")
    return {
        "captured_utc": now.isoformat(timespec="seconds"),
        "captured_local": now.astimezone().isoformat(timespec="seconds"),
        "repos": repos,
        "bench_worktrees": [sem_casa(l) for l in worktrees.splitlines()],
    }


if __name__ == "__main__":
    with open(sys.argv[1], "w", encoding="utf-8") as fh:
        json.dump(snapshot(), fh, ensure_ascii=False, indent=1)
        fh.write("\n")
