"""Compare two runner batches contrast by contrast (P4 check: the frozen code reproduces cal-v1).

Records are compared after dropping timing and memory meters, view ids and error texts, and after translating patch
handles to D members with each side's truth (`truth/<partition>/views/<vid>.json`). Truth files of the compared
contrasts are compared as JSON; keys present on one side only are reported, not counted as differences. The `ident`
and `ident_k0` entries of each query are compared apart: batches run with a wall-clock identification budget
(`--ident-budget`) may differ there with machine load, and only work-budget batches carry `ident_k0` (K = ∅), so
those differences are counted but do not fail the check.

usage: uv run python scripts/freeze/check_equivalence.py --ref RUNS_DIR --ref-truth TRUTH_DIR \
           --new RUNS_DIR --new-truth TRUTH_DIR
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

VOLATILE_METER = ("cpu_seconds", "child_cpu_seconds", "peak_rss", "wall_seconds")
IDENT_KEYS = ("ident", "ident_k0")


def handles(truth_dir: Path, vid: str | None) -> dict[str, str]:
    path = truth_dir / "views" / f"{vid}.json"
    return dict(json.loads(path.read_text())["handles"]) if vid and path.exists() else {}


def normalize(rec: dict, truth_dir: Path) -> dict:
    h = handles(truth_dir, rec.get("vid"))

    def tr(S):
        return sorted(h.get(x, x) for x in S)

    out = {k: v for k, v in rec.items() if k not in ("vid", "meter", "error")}
    out["failed"] = rec.get("error") is not None
    if "meter" in rec:
        out["meter"] = {k: v for k, v in rec["meter"].items() if k not in VOLATILE_METER}
    if "log" in rec:
        out["log"] = [tr(S) for S in rec["log"]]
    if "explanations" in rec:
        out["explanations"] = {
            q: e | {"families": sorted(sorted(tr(S) for S in fam) for fam in e.get("families") or []),
                    "certificates": sorted([c[0], tr(c[1]), *c[2:]] for c in e.get("certificates") or [])}
            for q, e in rec["explanations"].items()}
    return out


def differing_keys(a: dict, b: dict) -> list[str]:
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def main() -> int:
    ap = argparse.ArgumentParser()
    for side in ("ref", "new"):
        ap.add_argument(f"--{side}", type=Path, required=True, help="runs/<partition>/<batch>")
        ap.add_argument(f"--{side}-truth", type=Path, required=True, help="truth/<partition>")
    args = ap.parse_args()
    counts: Counter = Counter()
    examples: list[str] = []
    one_sided: Counter = Counter()
    for cdir in sorted(p for p in args.new.iterdir() if p.is_dir()):
        rdir = args.ref / cdir.name
        if not rdir.is_dir():
            counts["contrast missing in ref"] += 1
            continue
        ta = json.loads((args.ref_truth / "contrasts" / f"{cdir.name}.json").read_text())
        tb = json.loads((args.new_truth / "contrasts" / f"{cdir.name}.json").read_text())
        for k in ta.keys() ^ tb.keys():
            one_sided[f"truth key only in {'ref' if k in ta else 'new'}: {k}"] += 1
        qa, qb = ({q["qid"]: q for q in t.get("queries", [])} for t in (ta, tb))
        for key in IDENT_KEYS:
            counts[f"query {key} differs"] += sum(qa[q].get(key) != qb[q].get(key) for q in qa.keys() & qb.keys())
        strip = lambda t: t | {"queries": [{k: v for k, v in q.items() if k not in IDENT_KEYS}
                                           for q in t.get("queries", [])]}
        ta, tb = strip(ta), strip(tb)
        diff = [k for k in ta.keys() & tb.keys() if ta[k] != tb[k]]
        counts["truth equal" if not diff else "truth differs"] += 1
        if diff and len(examples) < 10:
            examples.append(f"{cdir.name} truth: {sorted(diff)}")
        names = {p.name for p in cdir.glob("*.json")} | {p.name for p in rdir.glob("*.json")}
        for name in sorted(names):
            a, b = rdir / name, cdir / name
            if not (a.exists() and b.exists()):
                counts[f"record only in {'ref' if a.exists() else 'new'}"] += 1
                continue
            ra = normalize(json.loads(a.read_text()), args.ref_truth)
            rb = normalize(json.loads(b.read_text()), args.new_truth)
            if ra == rb:
                counts["record equal"] += 1
                continue
            counts["record differs"] += 1
            if len(examples) < 10:
                keys = differing_keys(ra, rb)
                if "explanations" in keys:
                    qs = [q for q in ra["explanations"].keys() | rb["explanations"].keys()
                          if ra["explanations"].get(q) != rb["explanations"].get(q)]
                    keys.append(f"{len(qs)} queries")
                examples.append(f"{cdir.name}/{name}: {keys}")
    for k, v in sorted(counts.items()):
        print(f"{k}: {v}")
    for k, v in sorted(one_sided.items()):
        print(f"{k} ({v} contrasts)")
    for e in examples:
        print("  diff", e)
    return 0 if counts["record differs"] == counts["truth differs"] == 0 and counts["record equal"] else 1


if __name__ == "__main__":
    sys.exit(main())
