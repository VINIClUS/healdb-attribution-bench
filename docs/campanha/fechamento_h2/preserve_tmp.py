"""H2 exploratory freeze (main session, 2026-10-14): durable copy of the H2-phase evidence that exists only in /tmp.

/tmp is a tmpfs on this machine. The closing record, the two audit reports and the lead's documents cite scratch
directories there (`/tmp/audit-iota`, `/tmp/iota_replay`, `/tmp/audit-h2-close`, `/tmp/h2-closing`,
`/tmp/iota_scratch`, ...). This copies every /tmp entry of the H2 phase, its audits and its closing (names `iota*`,
`audit-iota`, `audit-h2-close`, `h2-closing`) to `<dest>/tmp/<name>` with `shutil.copy2` (bytes, mode, mtime), then:
- hashes every file at the source and at the copy (SHA-256); a symlink or a special file stops the copy;
- writes `<dest>/SHA256SUMS` (paths relative to `<dest>`) and `<dest>/preserve_tmp.json` (per entry: files and bytes;
  the mismatches, which must be none);
- makes `<dest>/tmp` read-only (files 0400, directories 0500). `<dest>` itself stays writable.
The sources are never modified or removed. Refuses if `<dest>/tmp` exists.

Run from the closing worktree: `python3 -I docs/campanha/fechamento_h2/preserve_tmp.py --dest <dir>`.
"""

import argparse
import datetime
import hashlib
import json
import os
import shutil
import stat
import sys
from pathlib import Path

TMP = Path("/tmp")
NAMES = ("audit-iota", "audit-h2-close", "h2-closing")


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sources() -> list[Path]:
    return sorted(p for p in TMP.iterdir() if p.name.startswith("iota") or p.name in NAMES)


def walk(root: Path) -> list[Path]:
    """Every regular file under root (root itself if it is a file); refuses symlinks and special files."""
    if root.is_symlink():
        raise ValueError(f"symlink: {root}")
    if root.is_file():
        return [root]
    out = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in sorted(dirnames + filenames):
            p = Path(dirpath) / name
            mode = p.lstat().st_mode
            if stat.S_ISLNK(mode):
                raise ValueError(f"symlink: {p}")
            if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                raise ValueError(f"special file: {p}")
            if stat.S_ISREG(mode):
                out.append(p)
    return sorted(out)


def copy_entry(src: Path, dst: Path) -> None:
    if src.is_file():
        shutil.copy2(src, dst)
        return
    dirs = []
    for dirpath, _dirnames, filenames in os.walk(src, followlinks=False):
        d = dst / Path(dirpath).relative_to(src)
        d.mkdir(parents=True, exist_ok=True)
        dirs.append((Path(dirpath), d))
        for name in filenames:
            shutil.copy2(Path(dirpath) / name, d / name)
    for s, d in reversed(dirs):
        shutil.copystat(s, d)


def make_read_only(root: Path) -> None:
    for dirpath, _dirnames, filenames in os.walk(root, topdown=False):
        for name in filenames:
            os.chmod(Path(dirpath) / name, 0o400)
        os.chmod(dirpath, 0o500)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", type=Path, required=True)
    a = ap.parse_args()
    dest = a.dest / "tmp"
    if dest.exists():
        print(f"refusing: {dest} exists", file=sys.stderr)
        return 3
    entries = sources()
    listed = {e: walk(e) for e in entries}
    dest.mkdir(parents=True)
    for e in entries:
        copy_entry(e, dest / e.name)
    sums, mismatches, per_entry = [], [], {}
    for e, paths in listed.items():
        size = 0
        for p in paths:
            rel = p.relative_to(TMP)
            c = dest / rel
            hs, hc = sha(p), (sha(c) if c.is_file() else None)
            if hs != hc:
                mismatches.append({"path": str(rel), "source": hs, "copy": hc})
            sums.append(f"{hs}  tmp/{rel}")
            size += p.stat().st_size
        per_entry[e.name] = {"files": len(paths), "bytes": size}
    copied = sorted(str(p.relative_to(dest)) for p in walk(dest))
    expected = sorted(str(p.relative_to(TMP)) for paths in listed.values() for p in paths)
    extra = sorted(set(copied) - set(expected))
    (a.dest / "SHA256SUMS").write_text("\n".join(sorted(sums, key=lambda s: s[66:])) + "\n")
    out = {"date": datetime.datetime.now().astimezone().isoformat(), "dest": str(dest),
           "entries": per_entry, "files": len(expected), "bytes": sum(v["bytes"] for v in per_entry.values()),
           "mismatches": mismatches, "extra_in_copy": extra}
    (a.dest / "preserve_tmp.json").write_text(json.dumps(out, indent=1) + "\n")
    make_read_only(dest)
    print(json.dumps({k: v for k, v in out.items() if k != "entries"}, indent=1))
    return 0 if not mismatches and not extra else 1


if __name__ == "__main__":
    raise SystemExit(main())
