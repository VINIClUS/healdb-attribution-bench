"""Preliminary budget of the Study C test campaign (150 texts × 5 executions × 3 profiles) from pilot-01's costs.

Planning aid, not a bound. Reads the cumulative ledger (only run pilot-01 for the rates), the pilot schedule (call id →
text, condition, profile), the dev/cal rows of the split manifest and pilot-01's prov.jsonl (block timing); writes only
--out.
  - cost per text-repetition: every pilot-01 attempt of the text, failed ones at their worst-case reconciliation,
    divided by its 10 repetitions; one text-repetition = 1 ACM isolated + 3 translations + 3 full pipelines;
  - expected: 750 text-repetitions × the mean; P95/P99: bootstrap of 150 pilot texts with replacement, B = 2000,
    numpy PCG64(20260930);
  - sensitivity: the same, stratified by English length bin with the test partition's bin counts (access event of
    2026-10-13, recorded in docs/campanha/execucoes.md; the test rows are not read here). The `empty` bin has 2 pilot
    texts;
  - ConnectionClosedError is retried in the test plan: each of the pilot's failed translations would cost one more
    translation and run its pipeline child (scaled to 750 text-repetitions, added to every figure);
  - stop risk: P(cost + 0.05 > A) for candidate additional amounts A (0.05 USD = the largest reservation of one call,
    a full pipeline at the 10,000-character ACM limit); cap = the ledger's total spending now + A;
  - duration: block starts at least 3,600 s apart; the last block takes the pilot's seconds per call × its calls.

usage: uv run --frozen python docs/campanha/orcamento_estudo_c.py --ledger <hab-data>/campaign/ledger.jsonl \
           --schedule <hab-data>/campaign/schedules/pilot_usw2geo.json \
           --prov <hab-data>/campaign/pilot-01/prov.jsonl [--manifest repro/split_manifest.csv] [--out FILE]
"""

import argparse
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

from habench.campaign.schedule import open_groups, read_manifest

RUN_ID = "pilot-01"
PILOT_REPS = 10
TEXTS, REPS, BLOCKS, BLOCK_SPACING_S = 150, 5, 5, 3600
B, SEED = 2000, 20260930
WORST_CALL_USD = 0.05
CANDIDATES_USD = (10.0, 12.5, 15.0, 17.5, 20.0, 25.0, 30.0)  # US$30 additional is the planning ceiling
TEST_LENGTH_BINS = {"L0": 159, "L1": 227, "L2": 132, "L3": 59, "empty": 23}  # test partition, access event 2026-10-13


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def length_bin(stratum: str) -> str:
    return stratum.split("-")[0]


def largest_remainder(counts: dict[str, int], total: int) -> dict[str, int]:
    pop = sum(counts.values())
    exact = {k: total * n / pop for k, n in counts.items()}
    out = {k: math.floor(x) for k, x in exact.items()}
    for k in sorted(counts, key=lambda k: (-(exact[k] - out[k]), k))[:total - sum(out.values())]:
        out[k] += 1
    return out


def quantiles(totals: np.ndarray) -> dict[str, float]:
    return {"p50": round(float(np.quantile(totals, 0.50)), 4), "p95": round(float(np.quantile(totals, 0.95)), 4),
            "p99": round(float(np.quantile(totals, 0.99)), 4), "max": round(float(totals.max()), 4)}


def ts(value: str) -> float:
    return datetime.fromisoformat(value).timestamp()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", type=Path, required=True)
    ap.add_argument("--schedule", type=Path, required=True)
    ap.add_argument("--prov", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, default=Path("repro/split_manifest.csv"))
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    entries = [json.loads(line) for line in open(args.ledger, encoding="utf-8")]
    reserved = {e["attempt_id"]: e for e in entries if e["type"] == "reserve"}
    reconciled = {e["attempt_id"]: float(e["usd"]) for e in entries if e["type"] == "reconcile"}
    ledger_spent = math.fsum(reconciled.get(a, float(e["usd"])) for a, e in reserved.items())
    call_cost: dict[str, float] = defaultdict(float)
    for a, e in reserved.items():
        if e["run_id"] == RUN_ID:
            call_cost[e["meta"]["call_id"]] += reconciled.get(a, float(e["usd"]))

    schedule = json.loads(args.schedule.read_text(encoding="utf-8"))
    rows, _ = read_manifest(args.manifest)
    stratum = {r.group_id: r.stratum for r in open_groups(rows, ["dev", "cal"])}
    text_cost: dict[str, float] = defaultdict(float)
    component: dict[tuple[str, str | None], list[float]] = defaultdict(list)
    for c in schedule["calls"]:
        cost = call_cost.get(c["call_id"], 0.0)  # a call never attempted (not executed) cost nothing
        text_cost[c["group_id"]] += cost
        component[(c["condition"], c["profile"])].append(cost)
    groups = sorted(text_cost)
    per_rep = np.array([text_cost[g] / PILOT_REPS for g in groups])
    bins = [length_bin(stratum[g]) for g in groups]

    # ConnectionClosedError retried: one more translation and the pipeline child for each failed translation
    prov = [json.loads(line) for line in open(args.prov, encoding="utf-8")]
    terminal = {r["attrs"]["call_id"]: r for r in prov
                if r.get("record") == "activity" and r.get("attrs", {}).get("terminal") in ("ok", "failed")}
    mean_ok = {key: statistics.fmean(v) for key, v in component.items()}
    failed_tr = [r for r in terminal.values()
                 if r["attrs"]["terminal"] == "failed" and r["attrs"]["condition"] == "translation_isolated"]
    retry_delta_pilot = math.fsum(mean_ok[("translation_isolated", r["attrs"]["profile"])]
                                  + mean_ok[("full_pipeline", r["attrs"]["profile"])] for r in failed_tr)
    retry_delta = retry_delta_pilot * (TEXTS * REPS) / (len(groups) * PILOT_REPS)

    rng = np.random.Generator(np.random.PCG64(SEED))
    totals = REPS * per_rep[rng.integers(0, len(groups), size=(B, TEXTS))].sum(axis=1) + retry_delta
    alloc = largest_remainder(TEST_LENGTH_BINS, TEXTS)
    by_bin = {b: per_rep[[i for i, x in enumerate(bins) if x == b]] for b in sorted(set(bins))}
    rng = np.random.Generator(np.random.PCG64(SEED))
    strat = sum(REPS * by_bin[b][rng.integers(0, len(by_bin[b]), size=(B, n))].sum(axis=1)
                for b, n in sorted(alloc.items())) + retry_delta

    starts = {r["attrs"]["block"]: ts(r["started"]) for r in prov if r.get("kind") == "campaign.block_start"}
    ends: dict[int, float] = {}
    calls_in_block = Counter(c["block"] for c in schedule["calls"])
    for r in prov:
        if r.get("record") == "activity" and r.get("ended") and r.get("attrs", {}).get("block") is not None:
            b = r["attrs"]["block"]
            ends[b] = max(ends.get(b, 0.0), ts(r["ended"]))
    s_per_call = statistics.median((ends[b] - starts[b]) / calls_in_block[b] for b in sorted(starts))
    last_block_s = s_per_call * TEXTS * REPS * 7 / BLOCKS

    doc = {
        "inputs": {"ledger_sha256": sha256(args.ledger), "schedule_sha256": sha256(args.schedule),
                   "prov_sha256": sha256(args.prov), "manifest_sha256": sha256(args.manifest)},
        "pilot": {"texts": len(groups), "repetitions": PILOT_REPS,
                  "run_spent_usd": round(math.fsum(call_cost.values()), 6),
                  "texts_by_length_bin": dict(sorted(Counter(bins).items())),
                  "usd_per_text_repetition": {"mean": round(float(per_rep.mean()), 6),
                                              "min": round(float(per_rep.min()), 6),
                                              "max": round(float(per_rep.max()), 6)},
                  "usd_per_call_mean": {f"{cond}|{prof or '-'}": round(v, 6) for (cond, prof), v in
                                        sorted(mean_ok.items(), key=lambda kv: (kv[0][0], str(kv[0][1])))},
                  "failed_translations": len(failed_tr)},
        "test_design": {"texts": TEXTS, "repetitions": REPS, "text_repetitions": TEXTS * REPS,
                        "calls": TEXTS * REPS * 7, "blocks": BLOCKS},
        "retry_delta_usd": round(retry_delta, 6),
        "expected_usd": round(float(TEXTS * REPS * per_rep.mean() + retry_delta), 4),
        "bootstrap_usd": quantiles(totals),
        "sensitivity_test_length_bins": {
            "allocation": alloc,
            "expected_usd": round(float(sum(REPS * n * by_bin[b].mean() for b, n in alloc.items()) + retry_delta), 4),
            "bootstrap_usd": quantiles(strat)},
        "ledger_spent_usd_now": round(ledger_spent, 6),
        "candidates": [{"additional_usd": a, "cap_usd": round(ledger_spent + a, 6),
                        "p_stop_by_cap": float(np.mean(totals + WORST_CALL_USD > a)),
                        "p_stop_by_cap_sensitivity": float(np.mean(strat + WORST_CALL_USD > a))}
                       for a in CANDIDATES_USD],
        "duration": {"pilot_seconds_per_call_median": round(s_per_call, 3),
                     "last_block_s": round(last_block_s), "total_h": round(((BLOCKS - 1) * BLOCK_SPACING_S
                                                                            + last_block_s) / 3600, 2)},
    }
    text = json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=True)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
