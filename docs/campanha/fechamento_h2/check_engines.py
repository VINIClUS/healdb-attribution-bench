"""Closing check 6.3, gap 3 (main session, 2026-10-13): the fast simulation engine against the reference.

The simulation used `h2_sim.h2_test_fast`; the reference is `eval.h2.h2_test` on `Replicate.groups()`. The suite
compares them on toy populations with B <= 150. This script compares them on the real dev/cal templates, with the
decisive settings (B = 2000, the replicate seeds of `run_replicate`), for every feasible scenario of both null forms
(marginal, the decisive run; literal), and on hand-built edge cases. It also compares the deterministic stage
(`summarize`) with the batch's `PolicyUnit` statistics and draw tables (`h2_batch.unit_group_stats`), through the
suite's own adapter `policy_units_of` (so that part is not independent of the suite).

Run from the closing worktree: `uv run --frozen --offline python -I docs/campanha/fechamento_h2/check_engines.py
--out <json> [--replicates N]`. Reads the H2 data dir only; writes only --out.
"""

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

from habench.eval import h2, h2_batch, h2_refs, h2_sim as sim
from habench.runner.campaign import check_data_dir

REPO = Path(__file__).resolve().parents[3]
H2 = Path("/home/vinicius/hab-data/h2")


def compare(a: h2.H2Result, b: h2.H2Result) -> list[str]:
    bad = []
    if (a.loss_groups, a.i.branch, a.ii.branch, a.i.n_groups, a.ii.n_groups) != (
            b.loss_groups, b.i.branch, b.ii.branch, b.i.n_groups, b.ii.n_groups):
        bad.append("branches/counts")
    for name, x, y in (("i", a.i, b.i), ("ii", a.ii, b.ii)):
        if x.estimate != y.estimate:
            bad.append(f"{name}.estimate")
        if tuple(x.ci) != tuple(y.ci):
            bad.append(f"{name}.ci")
        if not (x.pvalue == y.pvalue):
            bad.append(f"{name}.pvalue")
        if not np.array_equal(x.replicates, y.replicates):
            bad.append(f"{name}.replicates")
    return bad


def same_groups(got: list[h2.GroupStats], want: list[h2.GroupStats]) -> bool:
    if [g.group for g in got] != [g.group for g in want]:
        return False
    for a, b in zip(got, want):
        if a != b or a.excluded != b.excluded or len(a.draws) != len(b.draws):
            return False
        if not all(np.array_equal(x, y) for x, y in zip(a.draws, b.draws)):
            return False
    return True


def real_scenarios(n_rep: int, B: int, policy_units_of) -> dict:
    data_dir = check_data_dir(H2)
    scs = [h2_batch.score_batch(h2_batch.batch_spec(data_dir, "cal", "h2-cal-v1")),
           h2_batch.score_batch(h2_batch.batch_spec(data_dir, "dev", "h2-dev-v1"))]
    assert all(sc.checks.ok for sc in scs)
    theta = scs[1].spec.theta
    states6, blocks = h2_refs.load_states(H2 / "analysis" / "states6.json")
    tpls = sim.templates(scs, states6, theta)
    params = sim.estimate_params(scs, states6, blocks, tpls, theta)
    pop = sim.build_population(tpls)
    out: dict = {"theta": theta, "c_hat": params.c_hat, "sigma_v": params.sigma_v, "B": B,
                 "replicates_per_scenario": n_rep, "scenarios": {}}
    for form, marginal in (("marginal", True), ("literal", False)):
        st = replace(sim.Settings(), null_marginal=marginal)
        for plan in sim.plan_scenarios(pop, params, st):
            if plan.scenario is None or (form == "literal" and plan.kind != "null"):
                continue  # outside the nulls the two forms are the same scenarios
            prep = sim.prepare(pop, params, plan.scenario)
            rec = {"kind": plan.kind, "components": list(plan.components), "compared": 0, "mismatches": [],
                   "stage_mismatches": 0, "branches": set(), "row_component_mismatches": 0}
            for idx in range(n_rep):
                rng = sim.replicate_rng(plan.scenario.name, idx)
                draw = sim.draw_replicate(prep, rng)
                rep = sim.summarize(pop, draw, prep.theta)
                seed = int(rng.integers(1, 2 ** 62))  # the seed run_replicate gives the tests
                want_stage = h2_batch.unit_group_stats(policy_units_of(pop, draw), prep.theta, draws=True)
                if not same_groups([g for g, c in zip(rep.groups(), rep.counts) if c], want_stage):
                    rec["stage_mismatches"] += 1
                fast = sim.h2_test_fast(rep, B, seed)
                groups = rep.groups()
                for p in sim.RESAMPLING:
                    ref = h2.h2_test(groups, B=B, seed=seed, resampling=p)
                    bad = compare(fast[p], ref)
                    if bad:
                        rec["mismatches"].append({"replicate": idx, "procedure": p, "fields": bad})
                    rec["branches"] |= {f"i:{ref.i.branch}", f"ii:{ref.ii.branch}"}
                # the decisive run skips the untested component of a null: the tested columns must not change
                full = sim.run_tests(rep, B, seed)
                skipped = sim.run_tests(rep, B, seed, components=plan.components)
                for p in sim.RESAMPLING:
                    for c in plan.components:
                        cols = [sim.COL[f"{p}_{f}_{c}"] for f in ("p", "est", "lo", "hi", "med", "sd")]
                        if not np.array_equal(full[cols], skipped[cols], equal_nan=True):
                            rec["row_component_mismatches"] += 1
                rec["compared"] += 1
            rec["branches"] = sorted(rec["branches"])
            out["scenarios"][f"{form}:{plan.scenario.name}"] = rec
    return out


def edge_replicate(stats, excluded=None, counts=None, sizes=None, seed=0) -> sim.Replicate:
    """A hand-built deterministic stage: per group the sums, and per active unit a random table of `size` rows."""
    stats = np.asarray(stats, dtype=np.int64)
    n = len(stats)
    counts = np.asarray(counts if counts is not None else [1] * n, dtype=np.int64)
    rng = np.random.default_rng(seed)
    tables = np.zeros((n, sim.UNITS_PER_GROUP, sim.TABLE_ROWS.shape[1], 2), dtype=np.int64)
    sz = np.ones((n, sim.UNITS_PER_GROUP), dtype=np.int64)
    for g in range(n):
        for w in range(counts[g]):
            s = (sizes[g][w] if sizes is not None else 27)
            sz[g, w] = s
            fa_max, cs_max = max(int(stats[g, 2]), 0), max(int(stats[g, 5]), 0)
            tables[g, w, :s, 0] = rng.integers(0, min(fa_max, 1) + 1, size=s)
            tables[g, w, :s, 1] = rng.integers(0, cs_max + 1, size=s)
    return sim.Replicate(n, stats, np.asarray(excluded if excluded is not None else [0] * n, dtype=np.int64), counts,
                         tables, sz)


def edge_cases(B: int) -> dict:
    """fa2, fa3, units, cs2, cs3, n_qc per group."""
    cases = {
        "one_group_with_loss": edge_replicate([[1, 0, 1, 10, 8, 12]]),
        "one_group_no_loss": edge_replicate([[1, 1, 1, 10, 10, 12]]),
        "zero_events": edge_replicate([[1, 1, 2, 5, 5, 6], [0, 0, 1, 3, 3, 3], [1, 0, 1, 4, 4, 4]]),
        "identity_i_and_loss": edge_replicate([[1, 1, 2, 5, 4, 6], [0, 0, 1, 3, 3, 3], [1, 1, 1, 4, 2, 4]]),
        "all_units_excluded": edge_replicate([[0, 0, 0, 5, 4, 6], [0, 0, 0, 3, 3, 3]], excluded=[2, 1]),
        "no_qc_anywhere": edge_replicate([[1, 0, 2, 0, 0, 0], [1, 1, 1, 0, 0, 0]]),
        "k_eff_2_and_1_and_0": edge_replicate([[1, 0, 3, 9, 7, 9], [1, 1, 2, 4, 4, 5], [0, 0, 1, 2, 1, 2]],
                                              counts=[3, 2, 1], sizes=[[4, 1, 27], [27, 4], [1]]),
        "group_without_active_units": edge_replicate([[1, 0, 1, 4, 3, 4], [0, 0, 0, 0, 0, 0], [1, 1, 1, 2, 2, 2]],
                                                     counts=[1, 0, 1]),
        "ties_many_equal_groups": edge_replicate([[1, 0, 1, 2, 1, 2]] * 40),
        "everything_empty": edge_replicate([[0, 0, 0, 0, 0, 0]] * 3, counts=[0, 0, 0]),
    }
    out = {}
    for name, rep in cases.items():
        res = {"mismatches": [], "branches": set()}
        for seed in (1, 20260930, 2 ** 61 + 7):
            fast = sim.h2_test_fast(rep, B, seed)
            for p in sim.RESAMPLING:
                try:
                    ref = h2.h2_test(rep.groups(), B=B, seed=seed, resampling=p)
                except ValueError as e:  # the reference refuses an empty group list
                    res["mismatches"].append({"seed": seed, "procedure": p, "reference_raised": str(e)})
                    continue
                bad = compare(fast[p], ref)
                if bad:
                    res["mismatches"].append({"seed": seed, "procedure": p, "fields": bad})
                res["branches"] |= {f"i:{ref.i.branch}", f"ii:{ref.ii.branch}"}
        res["branches"] = sorted(res["branches"])
        out[name] = res
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--replicates", type=int, default=40)
    ap.add_argument("-B", type=int, default=2000)
    a = ap.parse_args()
    sys.path.insert(0, str(REPO / "tests"))
    from test_eval_h2_sim import policy_units_of  # the suite's adapter to the batch's PolicyUnit

    out = {"edge_cases": edge_cases(a.B), "real": real_scenarios(a.replicates, a.B, policy_units_of)}
    bad_edge = {k: v["mismatches"] for k, v in out["edge_cases"].items() if v["mismatches"]}
    bad_real = {k: (len(v["mismatches"]), v["stage_mismatches"], v["row_component_mismatches"])
                for k, v in out["real"]["scenarios"].items()
                if v["mismatches"] or v["stage_mismatches"] or v["row_component_mismatches"]}
    out["summary"] = {"edge_cases": len(out["edge_cases"]), "edge_mismatches": bad_edge,
                      "real_scenarios": len(out["real"]["scenarios"]),
                      "real_replicates": sum(v["compared"] for v in out["real"]["scenarios"].values()),
                      "real_mismatches": bad_real, "ok": not bad_edge and not bad_real}
    a.out.write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps(out["summary"], indent=1, default=str))
    return 0 if out["summary"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
