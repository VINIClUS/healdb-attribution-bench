"""Calibration of the identification work budget on cal (lead ζ; never reads or writes test).

    uv run python -u scripts/ident_work_calibration.py freeze --out SAMPLE
    uv run python -u scripts/ident_work_calibration.py run --sample SAMPLE --time 2 --part 0/2 --out OUT
    uv run python -u scripts/ident_work_calibration.py run --sample SAMPLE --work N [--reverse] --out OUT
    uv run python -u scripts/ident_work_calibration.py report --sample SAMPLE OUT...

`freeze` lists the family-I sample of the cal-v1 truth written so far (`ident.sampled`), with the batch's seed and
groups. `run` regenerates those contrasts exactly as the cal-v1 CLI did (checked against the stored contrast
hashes), then recomputes the identification of every expanded cell (`full_response` false) of the stored truth
with the cal-v1 setting and the given budget, and writes one JSON line per cell and per expansion. Under `--time`
each cal-v1 shard keeps its own memo and order (`--part i/n` takes the shards ≡ i mod n), as in the batch; under
`--work` one memo serves every contrast, in scenario order or reversed. Nothing is written under the data dir:
the cal-v1 truth is only read.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

from habench.oracle.reference import UniverseCache, identify_query
from habench.oracle.truth import CellSpec, read_truth
from habench.runner.batch import IdentConfig, load_inputs

DATA = Path(os.environ.get("HAB_DATA_DIR", "/home/vinicius/hab-data"))  # the cal-v1 batch, read only
TRUTH = DATA / "truth" / "cal"
BATCH = DATA / "runs" / "cal" / "cal-v1"
SHARDS = 8


def freeze(out: Path) -> None:
    m = json.loads((BATCH / "manifest.shard-0-of-8.json").read_text())
    cids = []
    for p in sorted((TRUTH / "scenarios").glob("*.json")):
        meta = json.loads(p.read_text())
        if meta["ident"]["sampled"] and meta["ident_setting"] == m["ident"]:
            cids.append(meta["cid"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"seed": m["seed"], "groups": m["groups"], "ident": m["ident"], "cids": cids,
                               "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S")}, indent=1) + "\n")
    print(f"{len(cids)} sampled cids", file=sys.stderr)


def scenarios(sample: dict):
    """The cal-v1 scenarios, in the CLI's order; (index, scenario) of the sampled cids."""
    from habench.scenarios.generate import generate, manifest_groups

    evidence, hier, _ = load_inputs("cal")
    groups = sorted(manifest_groups("cal"), key=lambda g: g[0])
    groups = random.Random(f"groups:{sample['seed']}").sample(groups, min(len(sample["groups"]), len(groups)))
    if sorted(g[0] for g in groups) != sample["groups"]:
        raise SystemExit("the regenerated group sample differs from cal-v1's manifest")
    all_sc = generate("cal", seed=sample["seed"], groups=groups, evidence=evidence, hier=hier)
    want = set(sample["cids"])
    picked = [(i, sc) for i, sc in enumerate(all_sc) if sc.contrast.cid in want]
    if len(picked) != len(want):
        raise SystemExit(f"{len(want) - len(picked)} sampled cids not regenerated")
    for _, sc in picked:
        stored = json.loads((TRUTH / "contrasts" / f"{sc.contrast.cid}.json").read_text())["contrast_hash"]
        if stored != sc.contrast.content_hash():
            raise SystemExit(f"contrast {sc.contrast.cid} differs from the cal-v1 truth")
    return evidence, hier, picked


def run(a) -> None:
    sample = json.loads(Path(a.sample).read_text())
    base = {k: v for k, v in sample["ident"].items() if k != "time_budget"}
    ident = IdentConfig(a.time, **base) if a.time else IdentConfig(None, **base, work_budget=a.work)
    evidence, hier, picked = scenarios(sample)
    if a.time:
        i, n = (int(x) for x in a.part.split("/"))
        plan = [(s, [sc for j, sc in picked if j % SHARDS == s]) for s in range(SHARDS) if s % n == i]
    else:
        plan = [(-1, [sc for _, sc in picked][:: -1 if a.reverse else 1])]
    done: set[str] = set()
    if a.resume:  # contrasts named in the progress log are complete; the memo restarts empty
        done = {line.split()[1] for line in open(a.resume, encoding="utf-8") if line.strip()}
        keep = [line for line in open(a.out, encoding="utf-8") if json.loads(line)["cid"] in done]
        Path(a.out).write_text("".join(keep), encoding="utf-8")
    out = open(a.out, "a" if a.resume else "w", encoding="utf-8")
    t0 = time.monotonic()
    for shard, scs in plan:
        cache = ident.cache()
        for sc in scs:
            c = sc.contrast
            if c.cid in done:
                continue
            truth = read_truth(TRUTH / "contrasts" / f"{c.cid}.json")
            ev = evidence.subset(c.meds)
            runs: dict = {}
            n_stats = len(cache.stats)
            for q in truth.queries:
                for (view, cap), old in sorted(q.ident.items()):
                    cs = CellSpec.of(view, cap)
                    if cs.full_response:
                        continue
                    new = identify_query(c, ev, hier, q, cs, cache=cache, runs=runs)
                    out.write(json.dumps({"kind": "cell", "cid": c.cid, "family": sc.family, "qid": q.qid,
                                          "view": view, "capability": cap,
                                          "old": [old.state, old.saturated], "new": [new.state, new.saturated],
                                          "note": new.note}) + "\n")
            for e in cache.stats[n_stats:]:
                out.write(json.dumps({"kind": "expansion", "cid": c.cid, "shard": shard} | e) + "\n")
            out.flush()
            print(f"{time.monotonic() - t0:.0f}s {c.cid} {len(cache.stats)}", file=sys.stderr, flush=True)
    out.close()


def k0cost(a) -> None:
    """Extra cost of K = ∅: on a seeded subsample, every entry of the stored truth built over U is identified
    under K and then under K = ∅ (shared core runs, separate memos, as in `Batch.truth`), with the work budget."""
    sample = json.loads(Path(a.sample).read_text())
    sample["cids"] = sorted(random.Random(a.seed).sample(sorted(sample["cids"]), a.n))
    base = {k: v for k, v in sample["ident"].items() if k != "time_budget"}
    ident = IdentConfig(None, **base, work_budget=a.work)
    evidence, hier, picked = scenarios(sample)
    i, n = (int(x) for x in a.part.split("/"))
    caches = {False: ident.cache(), True: ident.cache()}
    out = open(a.out, "w", encoding="utf-8")
    t0 = time.monotonic()
    for sc in [sc for j, (_, sc) in enumerate(picked) if j % n == i]:
        c = sc.contrast
        truth = read_truth(TRUTH / "contrasts" / f"{c.cid}.json")
        ev, runs = evidence.subset(c.meds), {}
        sec = {False: 0.0, True: 0.0}
        n_stats = {k: len(v.stats) for k, v in caches.items()}
        for q in truth.queries:
            for (view, cap), old in sorted(q.ident.items()):
                if old.note == "U not needed (SPEC 8.4)":
                    continue
                cs = CellSpec.of(view, cap)
                got = {}
                for k0 in (False, True):
                    t = time.perf_counter()
                    got[k0] = identify_query(c, ev, hier, q, cs, cache=caches[k0], runs=runs, k0=k0)
                    sec[k0] += time.perf_counter() - t
                out.write(json.dumps({"kind": "cell", "cid": c.cid, "qid": q.qid, "view": view, "capability": cap,
                                      "full_response": cs.full_response, "k": [got[False].state, len(got[False].W_hi)],
                                      "k0": [got[True].state, len(got[True].W_hi)]}) + "\n")
        exp = {k: [e for e in v.stats[n_stats[k]:] if "memo_hit" not in e] for k, v in caches.items()}
        out.write(json.dumps({"kind": "contrast", "cid": c.cid, "seconds_k": round(sec[False], 2),
                              "seconds_k0": round(sec[True], 2), "expansions_k": len(exp[False]),
                              "expansions_k0": len(exp[True]), "work_k": sum(e["work"] for e in exp[False]),
                              "work_k0": sum(e["work"] for e in exp[True])}) + "\n")
        out.flush()
        print(f"{time.monotonic() - t0:.0f}s {c.cid} K {sec[False]:.1f}s K0 {sec[True]:.1f}s", file=sys.stderr,
              flush=True)
    out.close()


def _q(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else float("nan")


def report(a) -> None:
    for path in a.outs:
        rows = [json.loads(line) for line in open(path, encoding="utf-8")]
        exp = [r for r in rows if r["kind"] == "expansion" and "memo_hit" not in r]
        cells = [r for r in rows if r["kind"] == "cell"]
        cut = Counter(r["cut"].split(" (")[0] for r in exp)
        timed = [r for r in exp if r["cut"].startswith("time")]
        tp = [r["work"] / r["cpu_seconds_expand"] for r in exp if r["cpu_seconds_expand"] > 0.05]
        sec = [r["seconds"] for r in exp]
        diff = Counter((r["old"][0], r["new"][0]) for r in cells if r["old"][0] != r["new"][0])
        print(json.dumps({
            "file": path, "expansions": len(exp), "memo_hits": sum(r["kind"] == "expansion" for r in rows) - len(exp),
            "outcomes": dict(cut), "saturated": sum(r["saturated"] for r in exp),
            "work_at_time_cut": {"n": len(timed), "median": statistics.median([r["work"] for r in timed]) if timed else None,
                                 "p10": _q([r["work"] for r in timed], .1), "p90": _q([r["work"] for r in timed], .9)},
            "work_all": {"median": statistics.median([r["work"] for r in exp]) if exp else None},
            "throughput_bundle_runs_per_cpu_s": {"median": statistics.median(tp) if tp else None,
                                                 "p10": _q(tp, .1), "p90": _q(tp, .9)},
            "seconds_per_expansion": {"median": statistics.median(sec) if sec else None, "p90": _q(sec, .9),
                                      "max": max(sec, default=None), "sum": round(sum(sec), 1)},
            "cells": len(cells), "states_old": dict(Counter(r["old"][0] for r in cells)),
            "states_new": dict(Counter(r["new"][0] for r in cells)),
            "cells_differing": sum(diff.values()), "transitions": {f"{o}->{n}": k for (o, n), k in diff.items()},
        }, indent=1))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--out", required=True, type=Path)
    r = sub.add_parser("run")
    r.add_argument("--sample", required=True)
    b = r.add_mutually_exclusive_group(required=True)
    b.add_argument("--time", type=float)
    b.add_argument("--work", type=int)
    r.add_argument("--part", default="0/1")
    r.add_argument("--reverse", action="store_true")
    r.add_argument("--resume", help="progress log of an interrupted run with the same --out")
    r.add_argument("--out", required=True)
    k = sub.add_parser("k0cost")
    k.add_argument("--sample", required=True)
    k.add_argument("--work", type=int, required=True)
    k.add_argument("--n", type=int, default=30)
    k.add_argument("--seed", type=int, default=20260930)
    k.add_argument("--part", default="0/1")
    k.add_argument("--out", required=True)
    p = sub.add_parser("report")
    p.add_argument("--sample")
    p.add_argument("outs", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "freeze":
        freeze(a.out)
    elif a.cmd == "run":
        run(a)
    elif a.cmd == "k0cost":
        k0cost(a)
    else:
        report(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
