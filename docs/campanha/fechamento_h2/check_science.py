"""Closing check 6.4 (main session, 2026-10-13): what the stored H2 results say, re-derived where a rule is stated.

Reads the committed analyses and simulations; nothing stored is corrected and no scenario is chosen.
- dev primary region, (A) and (B): estimands, branches, CI, p-values, p_H2 = max(p_i, p_ii) (S§13.1).
- θ: the rule of spec §13 re-applied to the stored cal sweep (admissible iff `risco_comprometido_campanha` <= 0.05;
  then coverage, risk, larger θ; none admissible: θ = 3). The literal S§10.2 risk is reported next to it.
- both simulations: per null and procedure, the type I count k out of R_null, the tolerance
  0.025 + 1.96 sqrt(0.025 · 0.975 / R_null), and the Clopper–Pearson limits (one-sided 0.025 each side) recomputed
  here with the standard library (regularized incomplete beta by continued fraction, bisection), against the stored
  ones; then the §14.5 rule re-applied to the stored power and type I numbers.
- the P§9.2 branch in the dev primary region (MV3@L3-R, R-A, b16, pipeline): (1) from the L3 run records, the
  divergent queries whose output carries `referencias_insuficientes` (n_val < θ* = 3); (2) with `--region`, the
  region's own PolicyUnits (`h2_batch.policy_units`, the analysis code: not independent), the null and Q_c queries
  whose pair diverges with fewer than θ* available references; (3) every L3 run record of both batches (all MV θ,
  views, budgets and the k-reference sensitivities), by arm, to set the region's count beside the audit's total.

Run from the closing worktree: `python3 -I docs/campanha/fechamento_h2/check_science.py --out <json>` (standard
library only), or `uv run --frozen --offline python -I ... --region` for (2). Reads the H2 data dir; writes only --out.
"""

import argparse
import json
import math
from collections import Counter
from pathlib import Path

H2 = Path("/home/vinicius/hab-data/h2")
REPO = Path(__file__).resolve().parents[3]
RISK_MAX = 0.05
RISK_KEY = "risco_comprometido_campanha"
ALPHA = 0.025


def dev_primary() -> dict:
    d = json.loads((REPO / "repro/analysis/h2_devcal/h2-dev-v1.json").read_text())
    out = {"region": d["primary"]["region"]}
    for proc in ("A", "B"):
        p = d["primary"][proc]
        which = "test_B10000" if "test_B10000" in p else "test"
        t = p[which]
        out[proc] = {"which": which, **{k: t[k] for k in ("i", "ii", "loss_groups", "n_qc", "units",
                                                          "units_excluded_falha", "fa_l2", "fa_l3", "cob_l2",
                                                          "cob_l3", "group_indicator")},
                     "p_h2_stored": t["p_h2"], "p_h2_max": max(t["i"]["pvalue"], t["ii"]["pvalue"]),
                     "p_h2_matches": t["p_h2"] == max(t["i"]["pvalue"], t["ii"]["pvalue"]),
                     "ci_ii_upper_is_zero": t["ii"]["ci"][1] == 0.0, "stability": p["stability"]}
    return out


def theta_rule() -> dict:
    c = json.loads((REPO / "repro/calibration_h2.json").read_text())
    rows = {int(k): v for k, v in c["sweep"].items() if k.isdigit()}
    risk = {t: r[RISK_KEY]["estimate"] for t, r in rows.items()}
    adm = [t for t in sorted(rows) if risk[t] <= RISK_MAX]
    if adm:  # rules 2-4: coverage, then lower risk, then larger θ
        value = max(adm, key=lambda t: (rows[t]["cobertura"]["estimate"], -risk[t], t))
    else:  # rule 5
        value = 3
    return {"stored": {k: c[k] for k in ("candidates", "admissible", "fallback", "value", "target", "note")},
            "risk_campaign": risk, "risk_literal_s10_2": {t: r["risco_comprometido"]["estimate"] for t, r in rows.items()},
            "coverage": {t: r["cobertura"]["estimate"] for t, r in rows.items()},
            "off_context": {k: c["sweep"]["off"][k]["estimate"] for k in (RISK_KEY, "risco_comprometido", "cobertura")},
            "rederived": {"admissible": adm, "value": value, "fallback": not adm},
            "matches": (adm, value, not adm) == (c["admissible"], c["value"], c["fallback"])}


def _betacf(a: float, b: float, x: float) -> float:
    tiny, f = 1e-300, 1.0
    c, d = 1.0, 1.0 - (a + b) * x / (a + 1.0)
    d = 1.0 / (d if abs(d) > tiny else tiny)
    f = d
    for m in range(1, 10000):
        for num in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
                    -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1.0 + num * d
            d = 1.0 / (d if abs(d) > tiny else tiny)
            c = 1.0 + num / c
            c = c if abs(c) > tiny else tiny
            f *= c * d
        if abs(c * d - 1.0) < 1e-15:
            return f
    raise ArithmeticError("betacf did not converge")


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lb) * _betacf(b, a, 1.0 - x) / b


def beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if betainc(a, b, mid) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def cp(k: int, n: int) -> tuple[float, float]:
    low = 0.0 if k == 0 else beta_ppf(ALPHA, k, n - k + 1)
    high = 1.0 if k == n else beta_ppf(1.0 - ALPHA, k + 1, n - k)
    return low, high


def simulation(path: Path) -> dict:
    d = json.loads(path.read_text())
    R = d["settings"]["R_null"]
    tol = 0.025 + 1.96 * math.sqrt(0.025 * 0.975 / R)
    nulls, max_cp_diff = {}, 0.0
    for name, n in d["nulls"].items():
        nulls[name] = {"R": n["R"], "realized": n["realized"]}
        for p in ("A", "B"):
            t = n["type1"][p]
            low, high = cp(t["k"], n["R"])
            max_cp_diff = max(max_cp_diff, abs(low - t["cp_low"]), abs(high - t["cp_high"]))
            nulls[name][p] = {"k": t["k"], "rate": t["rate"], "cp_low": low, "cp_high": high,
                              "within_stored": t["within"], "within_rederived": t["k"] / n["R"] <= tol}
    type1_ok = {p: all(v[p]["within_rederived"] for v in nulls.values()) for p in ("A", "B")}
    rs, plan, rec = d["resampling"], d["power"]["planning"], d["recommendation"]
    pw = plan["power"][rs["chosen"]]
    power_ok = pw["i"] >= 0.80 and pw["ii"] >= 0.80
    cls = "confirmatória" if power_ok and type1_ok[rs["chosen"]] else "exploratória"
    return {"settings": d["settings"], "base_seed": d["base_seed"], "tolerance": tol,
            "tolerance_matches": math.isclose(tol, d["settings"]["tolerance_null"], rel_tol=0, abs_tol=1e-15),
            "resampling": rs, "planning_power": plan["power"], "planning_ci": plan["ci"],
            "planning_realized": plan["realized"], "nulls": nulls, "cp_max_abs_diff_vs_stored": max_cp_diff,
            "type1_ok_rederived": type1_ok, "type1_range": {p: [min(v[p]["rate"] for v in nulls.values()),
                                                                 max(v[p]["rate"] for v in nulls.values())]
                                                             for p in ("A", "B")},
            "power_ok_rederived": power_ok, "recommendation_stored": rec, "classification_rederived": cls,
            "classification_matches": cls == rec["classification"] and power_ok == rec["power_ok"]
            and type1_ok[rs["chosen"]] == rec["type1_ok"]}


def pq92_records(theta: int) -> dict:
    """(1) Divergent queries of the dev L3 arm (pipeline) whose MV3 output carries `referencias_insuficientes`."""
    c: Counter = Counter()
    by_cell: Counter = Counter()
    by_family: Counter = Counter()
    by_state: Counter = Counter()
    units: set = set()
    for p in sorted((H2 / "truth/dev/campaign").glob("*.json")):
        layer = json.loads(p.read_text())
        if layer["unit"]["condition"] != "full_pipeline":
            continue
        rec = json.loads((H2 / "runs/dev/h2-dev-v1" / layer["cid"] / f"L3-R__R-A__b16__mv{theta}.json").read_text())
        c["records"] += 1
        if rec["error"] is not None:
            c["records_with_error"] += 1  # a failed execution is never read as absence: left out and counted
            continue
        for qid, e in rec["explanations"].items():
            notes = e["notes"]
            if not any(n.startswith("refs=") for n in notes):
                continue  # no divergence in the pair: the policy never looks at the query
            c["divergent"] += 1
            if "referencias_insuficientes" in notes:
                c["n_val_below_theta"] += 1
                by_cell[layer["cells"][qid]["L3-R|R-A"]] += 1
                by_family[layer["family"]] += 1
                by_state[e["state"]] += 1
                units.add((layer["unit"]["group"], layer["unit"]["profile"]))
    return {"counts": dict(c), "by_cell": dict(by_cell), "by_family": dict(by_family),
            "by_output_state": dict(by_state), "units": len(units)}


def pq92_all_records() -> dict:
    """(3) `referencias_insuficientes` in every L3 run record of h2-cal-v1 and h2-dev-v1, by arm file name."""
    by_arm: Counter = Counter()
    records: Counter = Counter()
    errors = 0
    for part, batch in (("cal", "h2-cal-v1"), ("dev", "h2-dev-v1")):
        for p in sorted((H2 / "runs" / part / batch).glob("*/L3-*.json")):
            arm = f"{part}:{p.stem}"
            records[arm] += 1
            rec = json.loads(p.read_text())
            if rec["error"] is not None:
                errors += 1
                continue
            by_arm[arm] += sum("referencias_insuficientes" in e["notes"] for e in rec["explanations"].values())
    return {"records": dict(sorted(records.items())), "records_with_error": errors,
            "insufficient_by_arm": {k: by_arm[k] for k in sorted(records)}, "total": sum(by_arm.values())}


def pq92_region(theta: int) -> dict:
    """(2) The region's PolicyUnits: null and Q_c queries whose pair diverges with fewer than θ available references."""
    from habench.eval import h2_batch
    from habench.runner.campaign import check_data_dir

    sc = h2_batch.score_batch(h2_batch.batch_spec(check_data_dir(H2), "dev", "h2-dev-v1"))
    units = h2_batch.policy_units(sc, h2_batch.Arm(f"mv{theta}", "L2-R"))
    c: Counter = Counter()
    n_refs: Counter = Counter()
    hit_units: set = set()
    for u in units:
        n_refs[len(u.references)] += 1
        for q in u.queries:
            c["queries"] += 1
            c["null"] += q.null
            c["qc"] += q.qc
            if q.x1 is None:
                continue
            c["divergent"] += 1
            n_val = sum(s != h2_batch.UNAVAILABLE for s in q.refs)
            if n_val < theta:
                c["divergent_n_val_below_theta"] += 1
                c["of_which_null"] += q.null
                c["of_which_qc"] += q.qc
                c["of_which_attributed_by_m"] += q.attributed
                hit_units.add((u.group, u.profile))
    return {"units": len(units), "units_by_valid_references": dict(sorted(n_refs.items())), "counts": dict(c),
            "units_with_branch": len(hit_units)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--region", action="store_true", help="also count the branch on the region's PolicyUnits")
    a = ap.parse_args()
    th = theta_rule()
    theta = th["stored"]["value"]
    out = {"dev_primary": dev_primary(), "theta": th,
           "sim_marginal": simulation(REPO / "repro/analysis/h2_precision_sim.json"),
           "sim_literal": simulation(REPO / "repro/analysis/h2_precision_sim_literal.json"),
           "pq92_records": pq92_records(theta), "pq92_all_records": pq92_all_records()}
    if a.region:
        out["pq92_region"] = pq92_region(theta)
    a.out.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    s = {"p_h2": {p: (out["dev_primary"][p]["p_h2_stored"], out["dev_primary"][p]["p_h2_matches"]) for p in "AB"},
         "theta": (th["rederived"], th["matches"]),
         **{k: {"classification": (out[k]["recommendation_stored"]["classification"], out[k]["classification_matches"]),
                "tolerance_matches": out[k]["tolerance_matches"], "cp_diff": out[k]["cp_max_abs_diff_vs_stored"],
                "type1_range": out[k]["type1_range"]} for k in ("sim_marginal", "sim_literal")},
         "pq92_records": out["pq92_records"], "pq92_region": out.get("pq92_region"),
         "pq92_all_records": {k: out["pq92_all_records"][k] for k in ("insufficient_by_arm", "total")}}
    print(json.dumps(s, indent=1, ensure_ascii=False))
    ok = (all(out["dev_primary"][p]["p_h2_matches"] for p in "AB") and th["matches"]
          and all(out[k]["classification_matches"] and out[k]["tolerance_matches"]
                  and out[k]["cp_max_abs_diff_vs_stored"] < 1e-9 for k in ("sim_marginal", "sim_literal")))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
