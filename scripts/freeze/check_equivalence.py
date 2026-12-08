"""Compare two runner batches contrast by contrast (P4 check: the frozen code reproduces cal-v1).

Records are compared after dropping timing and memory meters, view ids and error texts, after translating patch
handles to D members with each side's truth (`truth/<partition>/views/<vid>.json`), with the evaluation log as a
multiset (its order follows the order the view presents D), and with `equivalent_to` followed to the executed record
on each side (older batches chain L3 × R-B -> L2 × R-B -> L2 × R-A; the runner now points straight to L2 × R-A).

Truth files of the compared contrasts are compared as JSON; keys present on one side only are reported, not counted
as differences. The `ident` and `ident_k0` entries of each query are compared apart: batches run with a wall-clock
identification budget (`--ident-budget`) may differ there with machine load, and only work-budget batches carry
`ident_k0` (K = ∅), so those differences are counted but do not fail the check.

A record that still differs is explained only if its view presents D in another order on the two sides: patch handles
carry the view id since γ4 (m6), so their sort order, and with it the order a method meets the factors, can change.
Order-dependent methods (BugDoc) may then take another path. The check fails on any truth difference, on any
unexplained record difference, on any difference in the explanations of M (`m`, `m_lenient`), whose records feed the
frozen calibration and precision inputs, on a contrast or record present on one side only, and when the new batch is
incomplete: fewer contrast directories than its shard manifests declare, or a shard whose last attempt did not end.

With `--require-k0` the new batch (work budget) is also scored with `habench.eval`, and the check fails if any record
identified over U lacks its K = ∅ twin (`k0_missing`): the real-data run of the frozen path of the H1b sensitivity.

usage: uv run python scripts/freeze/check_equivalence.py --ref RUNS_DIR --ref-truth TRUTH_DIR \
           --new RUNS_DIR --new-truth TRUTH_DIR [--require-k0]
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

VOLATILE_METER = ("cpu_seconds", "child_cpu_seconds", "peak_rss", "wall_seconds")
IDENT_KEYS = ("ident", "ident_k0")
M_IDS = ("m", "m_lenient")


def handles(truth_dir: Path, vid: str | None) -> dict[str, str]:
    path = truth_dir / "views" / f"{vid}.json"
    return dict(json.loads(path.read_text())["handles"]) if vid and path.exists() else {}


def member_order(h: dict[str, str]) -> list[str]:
    """The order in which the view presents the patch factors: by handle name."""
    return [h[k] for k in sorted(h)]


def executed(cdir: Path, rec: dict) -> dict:
    """Follow `equivalent_to` to the executed record of the same method and budget."""
    seen = set()
    while link := rec.get("equivalent_to"):
        name = f"{link[0]}__{link[1]}__b{rec['budget']}__{rec['method']}.json"
        if name in seen or not (cdir / name).exists():
            return rec
        seen.add(name)
        rec = json.loads((cdir / name).read_text())
    return rec


def normalize(rec: dict, h: dict[str, str]) -> dict:
    def tr(S):
        return sorted(h.get(x, x) for x in S)

    out = {k: v for k, v in rec.items() if k not in ("vid", "meter", "error", "equivalent_to", "view", "capability")}
    out["failed"] = rec.get("error") is not None
    if "meter" in rec:
        out["meter"] = {k: v for k, v in rec["meter"].items() if k not in VOLATILE_METER}
    if "log" in rec:
        out["log"] = sorted(tr(S) for S in rec["log"])
    if "explanations" in rec:
        out["explanations"] = {
            q: e | {"families": sorted(sorted(tr(S) for S in fam) for fam in e.get("families") or []),
                    "certificates": sorted([c[0], tr(c[1]), *c[2:]] for c in e.get("certificates") or [])}
            for q, e in rec["explanations"].items()}
    return out


def incomplete(runs: Path) -> list[str]:
    """Why the batch under `runs` is not complete according to its shard manifests (empty when it is)."""
    manifests = sorted(runs.glob("manifest*.json"))
    if not manifests:
        return [f"no shard manifest in {runs}"]
    out, declared = [], 0
    for m in manifests:
        doc = json.loads(m.read_text())
        declared += int(doc.get("contrasts", 0))
        last = (doc.get("attempts") or [{}])[-1]
        if last.get("status") != "done" or not last.get("end"):
            out.append(f"{m.name}: last attempt {last.get('status')!r}, end {last.get('end')!r}")
    found = sum(1 for p in runs.iterdir() if p.is_dir())
    if found != declared:
        out.append(f"{found} contrast directories, {declared} declared by the shard manifests")
    return out


def differing_keys(a: dict, b: dict) -> list[str]:
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def main() -> int:
    ap = argparse.ArgumentParser()
    for side in ("ref", "new"):
        ap.add_argument(f"--{side}", type=Path, required=True, help="runs/<partition>/<batch>")
        ap.add_argument(f"--{side}-truth", type=Path, required=True, help="truth/<partition>")
    ap.add_argument("--require-k0", action="store_true", help="score the new batch; fail on any k0_missing")
    args = ap.parse_args()
    counts: Counter = Counter()
    by_method: Counter = Counter()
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
            ea, eb = executed(rdir, json.loads(a.read_text())), executed(cdir, json.loads(b.read_text()))
            if (ea["view"], ea["capability"]) != (eb["view"], eb["capability"]):
                counts["record differs (executed cell)"] += 1
                examples.append(f"{cdir.name}/{name}: executed {ea['view']}|{ea['capability']} vs "
                                f"{eb['view']}|{eb['capability']}")
                continue
            ha, hb = handles(args.ref_truth, ea.get("vid")), handles(args.new_truth, eb.get("vid"))
            ra, rb = normalize(ea, ha), normalize(eb, hb)
            if ra == rb:
                counts["record equal"] += 1
                continue
            method = ea.get("method")
            keys = differing_keys(ra, rb)
            if method in M_IDS and "explanations" in keys:
                kind = "record differs (M explanations)"
            elif member_order(ha) != member_order(hb):
                kind = "record differs, explained (patch handle order changed, m6)"
            else:
                kind = "record differs (unexplained)"
            counts[kind] += 1
            by_method[(kind, method)] += 1
            if len(examples) < 20 and not kind.endswith("m6)"):
                if "explanations" in keys:
                    qs = [q for q in ra["explanations"].keys() | rb["explanations"].keys()
                          if ra["explanations"].get(q) != rb["explanations"].get(q)]
                    keys.append(f"{len(qs)} queries")
                examples.append(f"{cdir.name}/{name}: {keys}")
    for k, v in sorted(counts.items()):
        print(f"{k}: {v}")
    for (kind, method), v in sorted(by_method.items()):
        print(f"  {kind} [{method}]: {v}")
    for k, v in sorted(one_sided.items()):
        print(f"{k} ({v} contrasts)")
    for e in examples:
        print("  diff", e)
    gaps = incomplete(args.new)
    for g in gaps:
        print(f"incomplete new batch: {g}")
    if args.require_k0:
        from habench.eval import driver

        sc = driver.score_batch(args.new, driver.load_truths(args.new_truth), args.new_truth)
        moved = sum(a.cell != b.cell for a, b in zip(sc.records, sc.records_k0)) if not sc.k0_missing else None
        print(f"K = ∅ on the new batch: {len(sc.records)} records, {sc.k0_missing} without twin, "
              f"{moved} with another cell under K0")
        if sc.k0_missing or not sc.records:
            gaps.append("K = ∅ unavailable on the new batch")
    failed = sum(counts[k] for k in ("truth differs", "record differs (executed cell)",
                                     "record differs (M explanations)", "record differs (unexplained)",
                                     "contrast missing in ref", "record only in ref", "record only in new"))
    return 0 if not failed and not gaps and counts["record equal"] else 1


if __name__ == "__main__":
    sys.exit(main())
