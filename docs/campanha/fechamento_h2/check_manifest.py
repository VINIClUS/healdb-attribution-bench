"""Closing check 6.1 (main session, 2026-10-13): integrity of `repro/h2_manifest.json` of the H2 candidate.

Standard library only; it imports nothing from habench. Run it as
`python3 -I check_manifest.py --repo <worktree> --commit <sha> --out <json>`.

What it checks, all read-only:
- the manifest parses without duplicate keys at any depth, and its paths are unique;
- every `files` path exists in the commit and its SHA-256 equals the git blob and the worktree file;
- the phase's added or changed files since the collection base are exactly `files` plus the manifest itself;
- the `commits` list equals `git log <collection>..<head>`;
- each tree listing under `<H2>/digests/` has the SHA-256 and line count the manifest records;
- each listing is recomputed from the tree with the manifest's rule (shard manifests excluded; JSON hashed without
  the top-level `meter` and `truth_seconds`, re-serialized with sorted keys). Symlinks are refused and not
  followed, and every path must stay inside its tree;
- `inputs`, `outputs`, `guards` and `reproduction` match the files they name.
"""

import argparse
import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path

H2 = Path("/home/vinicius/hab-data/h2")
ALLOWED_ROOTS = (H2, Path("/home/vinicius/hab-data/campaign/pilot-01"),
                 Path("/home/vinicius/hab-data/campaign/schedules/pilot_usw2geo.json"))


def git(repo: Path, *args: str, text: bool = True):
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout
    return out.decode() if text else out


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def strict_load(raw: bytes) -> tuple[dict, list]:
    dups = []

    def hook(pairs):
        keys = [k for k, _ in pairs]
        dups.extend(k for k in set(keys) if keys.count(k) > 1)
        return dict(pairs)

    return json.loads(raw, object_pairs_hook=hook), dups


def regular_file(path: Path) -> bytes:
    """Bytes of a regular file reached without following a symlink (lstat on every component under the root)."""
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode):
        raise ValueError(f"not a regular file (symlink or special): {path}")
    return path.read_bytes()


def inside_allowed(path: Path) -> bool:
    p = Path(os.path.abspath(path))
    return any(p == r or r in p.parents for r in ALLOWED_ROOTS)


def stable_sha(raw: bytes) -> str:
    obj = json.loads(raw)
    if isinstance(obj, dict):
        for k in ("meter", "truth_seconds"):
            obj.pop(k, None)
    return sha(json.dumps(obj, sort_keys=True).encode())


def listing(root: Path) -> tuple[str, dict]:
    """The manifest's tree listing, recomputed without following links."""
    lines, notes = [], {"symlinks": [], "special": [], "escaped": []}
    entries = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        d = Path(dirpath)
        for name in dirnames:
            if os.path.islink(d / name):
                notes["symlinks"].append(str((d / name).relative_to(root)))
        for name in filenames:
            p = d / name
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                notes["symlinks"].append(str(p.relative_to(root)))
                continue
            if not stat.S_ISREG(st.st_mode):
                notes["special"].append(str(p.relative_to(root)))
                continue
            if root.resolve() not in p.resolve().parents:
                notes["escaped"].append(str(p))
                continue
            entries.append(p)
    for p in sorted(entries):  # the manifest sorts Path objects; same order for plain relative paths
        if "manifest.shard" in p.name:
            continue
        raw = p.read_bytes()
        lines.append(f"{p.relative_to(root).as_posix()}\t{stable_sha(raw) if p.suffix == '.json' else sha(raw)}\n")
    return "".join(lines), notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--skip-trees", action="store_true")
    a = ap.parse_args()
    repo, commit = a.repo, a.commit
    raw = git(repo, "cat-file", "blob", f"{commit}:repro/h2_manifest.json", text=False)
    m, dups = strict_load(raw)
    out: dict = {"commit": git(repo, "rev-parse", commit).strip(), "manifest_sha256": sha(raw),
                 "duplicate_keys": sorted(set(dups)), "problems": []}
    prob = out["problems"]
    if dups:
        prob.append(f"duplicate keys: {sorted(set(dups))}")
    if raw != (repo / "repro/h2_manifest.json").read_bytes():
        prob.append("worktree manifest differs from the commit's")

    # files
    files = m["files"]
    tree = set(git(repo, "ls-tree", "-r", "--name-only", commit).splitlines())
    bad = {}
    for p, h in files.items():
        if p not in tree:
            bad[p] = "absent from commit"
            continue
        blob = git(repo, "cat-file", "blob", f"{commit}:{p}", text=False)
        if sha(blob) != h:
            bad[p] = "blob sha differs"
        elif sha((repo / p).read_bytes()) != h:
            bad[p] = "worktree sha differs"
    out["files"] = {"count": len(files), "unique_paths": len(set(files)) == len(files), "mismatches": bad}
    if bad:
        prob.append(f"file mismatches: {bad}")

    base = m["bases"]["collection"]
    changed = sorted(git(repo, "diff", "--name-only", base, commit).splitlines())
    status = git(repo, "diff", "--name-status", base, commit).splitlines()
    out["phase_diff"] = {"changed": len(changed), "status_letters": sorted({s.split("\t")[0] for s in status}),
                         "not_in_manifest": [p for p in changed if p not in files],
                         "in_manifest_not_changed": [p for p in files if p not in changed]}
    if out["phase_diff"]["not_in_manifest"] != ["repro/h2_manifest.json"] or out["phase_diff"]["in_manifest_not_changed"]:
        prob.append(f"phase diff vs manifest: {out['phase_diff']}")

    # commits and head
    head = m["head"]
    log = [ln.split(" ", 1) for ln in git(repo, "log", "--format=%H %s", f"{base}..{head}").splitlines()]
    listed = [[c["sha"], c["subject"]] for c in m["commits"]]
    parent = git(repo, "rev-parse", f"{commit}^").strip()
    out["commits"] = {"count": len(listed), "equal_to_git_log": listed == log, "head": head,
                      "head_is_parent_of_commit": head == parent}
    if listed != log or head != parent:
        prob.append("commits list or head mismatch")

    # inputs and outputs (path + sha256 entries)
    def check_entry(name: str, entry):
        if entry is None:
            return f"{name}: null"
        p = Path(entry["path"])
        alt = None
        if str(p).startswith("/home/vinicius/code/hab-wt/iota/"):
            alt = repo / p.relative_to("/home/vinicius/code/hab-wt/iota")
        elif not inside_allowed(p):
            return f"{name}: outside the allowed roots, not read ({p})"
        res = []
        for q in ([p] + ([alt] if alt else [])):
            try:
                res.append(sha(regular_file(q)) == entry["sha256"])
            except (OSError, ValueError) as e:
                return f"{name}: {e}"
        return None if all(res) else f"{name}: sha differs ({p})"

    entries = {f"inputs.{k}": v for k, v in m["inputs"].items() if isinstance(v, dict)}
    for k, v in m["outputs"].items():
        if k == "trees":
            continue
        if isinstance(v, dict) and "path" in v:
            entries[f"outputs.{k}"] = v
        elif isinstance(v, dict):
            for k2, v2 in v.items():
                if k2 == "shard_manifests":
                    for name, h in v2.items():
                        part = "cal" if k.startswith("h2-cal") else "dev"
                        entries[f"outputs.{k}.shard.{name}"] = {"path": str(H2 / "runs" / part / k / name),
                                                                "sha256": h}
                else:
                    entries[f"outputs.{k}.{k2}"] = v2
    io_bad = {k: r for k, v in entries.items() if (r := check_entry(k, v))}
    key = H2 / "truth" / "hmac.key"
    key_ok = sha(regular_file(key)) == m["inputs"]["h2_hmac_key_sha256"]
    out["inputs_outputs"] = {"checked": len(entries), "problems": io_bad, "h2_hmac_key_sha256_ok": key_ok}
    if io_bad or not key_ok:
        prob.append(f"inputs/outputs: {io_bad} key_ok={key_ok}")

    # guards and reproduction
    gdir = H2 / "guard"
    on_disk = {p.stem: sha(regular_file(p)) for p in sorted(gdir.glob("listing-*.json"))}
    want = {k: v["sha256"] for k, v in m["guards"].items()}
    base_sha = want.get("listing-00-baseline")
    out["guards"] = {"count": len(want), "equal_to_disk": on_disk == want,
                     "all_equal_to_baseline": all(v == base_sha for v in want.values()), "on_disk": sorted(on_disk)}
    if on_disk != want:
        prob.append("guard listings differ from the manifest")
    rep = json.loads(regular_file(H2 / "reproduction.json"))
    out["reproduction_equal"] = rep == m["reproduction"]
    if rep != m["reproduction"]:
        prob.append("reproduction.json differs from the manifest")

    # trees
    trees = {}
    for sub, t in m["outputs"]["trees"].items():
        lp = Path(t["listing"])
        info = {"listing": str(lp)}
        text = regular_file(lp)
        info["listing_sha_ok"] = sha(text) == t["sha256"]
        info["listing_lines_ok"] = text.count(b"\n") == t["files"]
        info["files"] = t["files"]
        if not a.skip_trees:
            recomputed, notes = listing(H2 / sub)
            info["recomputed_equal"] = recomputed.encode() == text
            info["notes"] = notes
            if not info["recomputed_equal"]:
                rl, ll = set(recomputed.splitlines()), set(text.decode().splitlines())
                info["only_recomputed"] = sorted(rl - ll)[:20]
                info["only_listing"] = sorted(ll - rl)[:20]
        trees[sub] = info
        if not (info["listing_sha_ok"] and info["listing_lines_ok"] and info.get("recomputed_equal", True)) \
                or any(info.get("notes", {}).values()):
            prob.append(f"tree {sub}: {info}")
    out["trees"] = trees
    out["ok"] = not prob
    a.out.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({"ok": out["ok"], "problems": prob}, indent=1, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
