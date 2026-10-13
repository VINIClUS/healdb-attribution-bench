"""Closing check 6.5 (main session, 2026-10-13): preservation, through git only.

- the frozen core (`repro/h2_frozen_core.json` "core", base `core_commit`) and the collection code ("collection",
  base `collection_commit`) are byte-identical between their base and the candidate, path by path (`git rev-parse
  <rev>:<path>`), independently of `h2_guard.check_frozen_core` (which `tests/test_h2_frozen_core.py` runs);
- every ref of the start inventory still points where it did (`main`, `study-c`, `lead-iota`, `audit-iota`, the
  annotated tag `freeze-v1.0`, and the full `all_refs` list), new refs listed apart;
- `git diff --name-status <collection_commit> <candidate>` touches no path of either list.

Run from the closing worktree: `python3 -I docs/campanha/fechamento_h2/check_preservation.py --inventory <json>
--candidate <sha> --out <json>`. Read-only.
"""

import argparse
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True).stdout


def blob(rev: str, path: str) -> str | None:
    r = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--verify", "--quiet", f"{rev}:{path}"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventory", type=Path, required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    m = json.loads(git("cat-file", "blob", f"{a.candidate}:repro/h2_frozen_core.json"))
    paths = {}
    for part, base in (("core", m["core_commit"]), ("collection", m["collection_commit"])):
        diffs = [p for p in m[part] if blob(base, p) != blob(a.candidate, p)]
        missing = [p for p in m[part] if blob(base, p) is None]
        paths[part] = {"base": base, "paths": len(m[part]), "differ": diffs, "missing_at_base": missing}
    changed = {line.split("\t", 1)[1] for line in git("diff", "--name-status", m["collection_commit"],
                                                       a.candidate).splitlines()}
    touched = sorted(changed & (set(m["core"]) | set(m["collection"])))
    inv = json.loads(a.inventory.read_text())
    refs_now = {name: git("rev-parse", name).strip() for name in inv["refs"]}
    moved = {k: (v, refs_now[k]) for k, v in inv["refs"].items() if refs_now[k] != v}
    all_now = dict(line.split(" ", 1) for line in git("for-each-ref", "--format=%(refname) %(objectname)").splitlines())
    all_start = dict(line.split(" ", 1) for line in inv["all_refs"].splitlines() if line)
    all_moved = {k: (v, all_now.get(k)) for k, v in all_start.items() if all_now.get(k) != v}
    new = {k: v for k, v in all_now.items() if k not in all_start}
    out = {"candidate": a.candidate, "frozen": paths, "changed_since_collection_base": len(changed),
           "frozen_paths_touched": touched, "refs_now": refs_now, "refs_moved": moved, "all_refs_moved": all_moved,
           "new_refs": new}
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    ok = (not any(v["differ"] or v["missing_at_base"] for v in paths.values()) and not touched and not moved
          and not all_moved)
    print(json.dumps({"core_differ": len(paths["core"]["differ"]), "collection_differ": len(paths["collection"]["differ"]),
                      "frozen_paths_touched": touched, "refs_moved": moved, "all_refs_moved": all_moved,
                      "new_refs": sorted(new), "ok": ok}, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
