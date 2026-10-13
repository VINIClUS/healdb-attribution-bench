"""Closing check after the independent review (main session, 2026-10-13): nothing the closing recorded at the
reviewed commit changed on disk while the reviewer ran (it could run Python, and permission rules do not stop a
script from writing).

Compares, entry by entry, the SHA-256 of `repro/h2_closing_manifest.json` at the reviewed commit with the one at HEAD
(scripts, inventory, outputs, logs): an entry present in both must have the same hash, except the files the closing
itself changed after the review (`EXPECTED`). Entries only in HEAD are the later runs.

Run from the closing worktree: `python3 -I docs/campanha/fechamento_h2/check_post_review.py --reviewed <sha> --out
<json>`.
"""

import argparse
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
MANIFEST = "repro/h2_closing_manifest.json"
EXPECTED = {"scripts": {"docs/campanha/fechamento_h2/make_closing_manifest.py",
                        "docs/campanha/fechamento_h2/patches/01-study-c-release-manifest-files.patch",
                        "docs/campanha/fechamento_h2/patches/02-study-c-preregistro-c-secao6.patch",
                        "docs/campanha/fechamento_h2/patches/03-main-execucoes-fechamento-h2.patch"}}


def entries(m: dict) -> dict[str, dict[str, str]]:
    return {"scripts": m["scripts"], "inventory": {m["inventory_start"]["path"]: m["inventory_start"]["sha256"]},
            "outputs": m["outputs"]["files"], "logs": m["logs"]["files"]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reviewed", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    old = entries(json.loads(subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"{a.reviewed}:{MANIFEST}"],
                                            capture_output=True, text=True, check=True).stdout))
    new = entries(json.loads((REPO / MANIFEST).read_text()))
    out: dict = {"reviewed": a.reviewed, "parts": {}}
    for part in old:
        common = old[part].keys() & new[part].keys()
        changed = sorted(k for k in common if old[part][k] != new[part][k])
        out["parts"][part] = {"common": len(common), "changed": changed,
                              "unexpected": [k for k in changed if k not in EXPECTED.get(part, set())],
                              "missing_now": sorted(old[part].keys() - new[part].keys()),
                              "added": sorted(new[part].keys() - old[part].keys())}
    out["ok"] = not any(p["unexpected"] or p["missing_now"] for p in out["parts"].values())
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: {kk: (vv if kk != "added" else len(vv)) for kk, vv in v.items()}
                      for k, v in out["parts"].items()}, indent=1), "ok:", out["ok"])
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
