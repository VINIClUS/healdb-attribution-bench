"""c0 states on every pilot reference of the campaign contrasts, and the θ sensitivity to a new draw of references
(docs/campanha/spec_h2.md §13, last bullets; the same states feed the precision simulation of §14).

- `pilot_reference_states`: per contrast of a scored batch, the state under x0's configuration (h_∅) of each eligible
  query on every available reference-role realization of the contrast's pilot unit (6 in the pilot, not only the 3
  drawn). The states of the drawn references are checked against the campaign layer of the truth side and the
  function raises on any difference, so the offline computation is the one the batch executed.
- `save_states` / `load_states`: the JSON cache. Besides the states it keeps the pilot block of every reference
  realization, which the simulation needs for the block effect (spec §14.1) and the draw layer does not carry.
- `redraw_sweep`: the θ sweep of the cal batch redone offline with the references re-drawn among the six of the
  pilot (pair and M's outputs fixed), and the distribution of θ* over the re-draws (spec §13). Truth-side code that
  only reads files; it never runs a method.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import time
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path

import numpy as np

from habench import seal
from habench.campaign import contrasts as cc
from habench.campaign import h2_matrix
from habench.campaign.realizations import ACM_ISOLATED, PIPELINE, REFERENCE, Unit
from habench.eval import h2, h2_batch, h2_calibrate
from habench.eval.driver import B_DEFAULT
from habench.eval.h2 import Row
from habench.eval.score import Output, score_cell
from habench.eval.stats import DEFAULT_SEED
from habench.oracle.truth import read_truth
from habench.pipeline.evidence import Evidence
from habench.pipeline.mapping import Hierarchy
from habench.scenarios.ids import rng_for
from habench.types import OutputState

States = dict[str, dict[str, dict[str, str]]]  # cid -> qid -> call_id -> Presence value
CACHE_VERSION = 1
NEW_DRAW_SIZE = 3  # references per unit in the test design (3 + 2)
UNAVAILABLE = h2_batch.UNAVAILABLE
COMPATIVEL = OutputState.COMPATIVEL_COM_VARIABILIDADE
MISMATCH_SAMPLES = 5


def unit_key(u: Unit) -> tuple[str, str, str]:
    """(condition, group, profile or "acm_isolated"): the key of `ContrastFacts.unit`."""
    return u.condition, u.group, u.profile or ACM_ISOLATED


# ---------------------------------------------------------------------- c0 states of every pilot reference


def pilot_reference_states(sc: h2_batch.Scored, units: Sequence[Unit], hier: Hierarchy, *,
                           conditions: Collection[str] | None = None) -> States:
    """cid -> qid -> {call_id: Presence value} of x0's configuration (h_∅) on every available reference-role
    realization of the contrast's unit, for the contrast's eligible queries. `conditions` restricts the contrasts
    (default: every contrast of the batch). Raises if the states of the drawn references differ from the campaign
    layer's `reference_states`, or if a contrast has no pilot unit."""
    by_unit = {unit_key(u): u for u in units}
    truth_dir = sc.spec.truth_dir
    evidence: dict[str, Evidence] = {}  # one Evidence per realization, so run caches are shared
    out: States = {}
    for cid, facts in sorted(sc.contrasts.items()):
        if conditions is not None and facts.unit[0] not in conditions:
            continue
        unit = by_unit.get(facts.unit)
        if unit is None:
            raise KeyError(f"contrast {cid}: no pilot unit {facts.unit}")
        seal.require_open(unit.partition)  # the test partition raises SealedError
        if unit.partition != sc.spec.partition:
            raise ValueError(f"contrast {cid} is in the {sc.spec.partition} batch, its pilot unit in {unit.partition}")
        refs = [r for r in unit.realizations if r.role == REFERENCE and r.available]
        truth = read_truth(truth_dir / "contrasts" / f"{cid}.json")
        runs = {}
        for r in refs:
            if r.call_id not in evidence:
                evidence[r.call_id] = cc.evidence_of(r)
            runs[r.call_id] = cc.reference_run(truth.contrast, evidence[r.call_id], hier)
        layer = facts.layer
        if missing := [c for c in layer["valid_references"] if c not in runs]:
            raise ValueError(f"contrast {cid}: drawn references {missing} are not available reference realizations "
                             f"of {facts.unit}")
        states = {q.qid: {call: run.state(q.key).value for call, run in sorted(runs.items())} for q in truth.queries}
        bad = [(cid, qid, call, states[qid][call], want) for qid, wanted in layer["reference_states"].items()
               for call, want in wanted.items() if states[qid][call] != want]
        if bad:
            raise ValueError(f"offline reference states differ from the campaign layer in {len(bad)} cases, "
                             f"first {bad[:MISMATCH_SAMPLES]} (cid, qid, call, offline, layer)")
        eligible = sorted(q.qid for q in truth.queries if q.eligible)
        if set(eligible) != set(layer["cells"]):
            raise ValueError(f"contrast {cid}: the eligible queries of the truth and the campaign cells differ")
        out[cid] = {qid: states[qid] for qid in eligible}
    return out


def reference_blocks(units: Sequence[Unit]) -> dict[str, int]:
    """call_id -> pilot block of every available reference-role realization (the pilot block = the repetition)."""
    return {r.call_id: int(r.block) for u in units for r in u.realizations if r.role == REFERENCE and r.available}


def save_states(path: Path, states: States, blocks: Mapping[str, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {"version": CACHE_VERSION, "states": states, "blocks": dict(blocks)}
    path.write_text(json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")


def load_states(path: Path) -> tuple[States, dict[str, int]]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("version") != CACHE_VERSION:
        raise ValueError(f"{path}: cache version {doc.get('version')!r}, expected {CACHE_VERSION}")
    return doc["states"], {c: int(b) for c, b in doc["blocks"].items()}


# ---------------------------------------------------------------------- θ sweep with re-drawn references


def fired_outcome(cell: str) -> tuple[str, str]:
    """(outcome, sensitivity outcome) of `compativel_com_variabilidade` in a campaign cell: `h2.score_campaign`.
    `misto` is excluded, its sensitivity being the oracle cell's, a changed one (`errado`; spec §6)."""
    if cell == cc.VARIABILIDADE:
        o = h2.VARIABILITY_TABLE[COMPATIVEL.value]
        return o, o
    out = Output.of(COMPATIVEL.value)

    def oracle(c: str) -> str:
        return score_cell(c, out, backing_=None, F_star=None, W_lo=None, W_hi=None, F_adm=None, necessity=0,
                          budget=16)

    if cell == cc.MISTO:
        return "excluido", oracle("identificado")
    o = oracle(cell)
    return o, o


@dataclasses.dataclass
class _Plan:
    """What the offline policy needs of the region's L2 rows: per row the unit, per unit its available pilot
    references and, for the rows with observed divergence, which of them reproduce x1."""

    base: list[Row]  # the m@L2-R rows of the calibration region
    units: int  # distinct units among them
    refs: dict[tuple, tuple[str, ...]]  # unit -> available pilot references (sorted call ids), policy units only
    own: dict[tuple, tuple[int, ...]]  # unit -> indices (into refs) of the references drawn by the batch
    rows: dict[tuple, list[int]]  # unit -> indices into base of its rows with observed divergence
    eq: dict[tuple, np.ndarray]  # unit -> (len(rows), len(refs)) bool: the reference's state is x1's
    relabeled: dict[int, list[Row]] = dataclasses.field(default_factory=dict, repr=False)

    def l3(self, theta: int, picks: Mapping[tuple, Sequence[int]]) -> list[Row]:
        """The mvθ@L3-R rows when each unit uses the pilot references `picks` (indices into `refs[unit]`): a query
        with observed divergence fires iff at least θ of them have x1's state; it is then scored
        `compativel_com_variabilidade` in its campaign cell, otherwise it keeps M's row."""
        if theta not in self.relabeled:
            self.relabeled[theta] = [dataclasses.replace(r, method=f"mv{theta}", view="L3-R") for r in self.base]
        out = list(self.relabeled[theta])
        for u, idx in self.rows.items():
            fired = self.eq[u][:, list(picks[u])].sum(axis=1) >= theta
            for i, fire in zip(idx, fired):
                if fire:
                    outcome, sens = fired_outcome(out[i].cell)
                    out[i] = dataclasses.replace(out[i], state=COMPATIVEL.value, outcome=outcome, outcome_sens=sens,
                                                 reason="")
        return out


def _plan(sc: h2_batch.Scored, states6: States) -> _Plan:
    base = [r for r in sc.rows if h2_calibrate.in_region(r, "m", "L2-R")]
    if not base:
        raise ValueError("no m@L2-R rows in the calibration region")
    refs: dict[tuple, tuple[str, ...]] = {}
    rows: dict[tuple, list[int]] = {}
    eq_rows: dict[tuple, list[list[bool]]] = {}
    drawn: dict[tuple, tuple[str, ...]] = {}
    for i, r in enumerate(base):
        f = sc.contrasts[r.cid]
        x0, x1 = f.states[r.qid]
        d = tuple(sorted(f.layer["valid_references"]))
        if drawn.setdefault(f.unit, d) != d:
            raise ValueError(f"unit {f.unit}: contrasts with different references")
        if UNAVAILABLE in (x0, x1) or x0 == x1:
            continue  # no observed divergence: the policy never fires
        try:
            st = states6[r.cid][r.qid]
        except KeyError:
            raise KeyError(f"no pilot reference states for {r.cid}/{r.qid}") from None
        calls = tuple(sorted(st))
        if refs.setdefault(f.unit, calls) != calls:
            raise ValueError(f"unit {f.unit}: queries with different pilot references")
        rows.setdefault(f.unit, []).append(i)
        eq_rows.setdefault(f.unit, []).append([st[c] == x1 for c in calls])
    own = {}
    for u in rows:
        pos = {c: j for j, c in enumerate(refs[u])}
        if missing := [c for c in drawn[u] if c not in pos]:
            raise ValueError(f"unit {u}: drawn references {missing} are not in the pilot states")
        own[u] = tuple(sorted(pos[c] for c in drawn[u]))
    return _Plan(base, len(drawn), refs, own, rows, {u: np.array(v, dtype=bool) for u, v in eq_rows.items()})


def new_picks(plan: _Plan, seed: int, draw: int) -> dict[tuple, list[int]]:
    """Draw number `draw`: per unit a seeded subset of `NEW_DRAW_SIZE` of its available pilot references (indices into
    `plan.refs[unit]`), all of them when there are no more than that. The emulation of spec §2 draws among all six,
    failed ones included (then k_eff < 3); the pool here is the available references, as the brief says."""
    return {u: (sorted(rng_for(seed, "h2-redraw", draw, u[1], u[2]).sample(range(len(calls)), NEW_DRAW_SIZE))
                if len(calls) > NEW_DRAW_SIZE else list(range(len(calls))))
            for u, calls in plan.refs.items()}


def own_draw_rows(sc: h2_batch.Scored, states6: States, theta_values: Sequence[int] = h2_matrix.THETAS) -> list[Row]:
    """The calibration-region rows (m@L2-R and mvθ@L3-R for each θ) recomputed offline with the batch's own drawn
    references: they equal the executed rows of the cal batch."""
    plan = _plan(sc, states6)
    return [*plan.base, *(r for t in theta_values for r in plan.l3(t, plan.own))]


def redraw_sweep(sc: h2_batch.Scored, states6: States, *, theta_values: Sequence[int] = h2_matrix.THETAS,
                 n_draws: int, seed: int, B: int = B_DEFAULT, B_draws: int = 20,
                 bootstrap_seed: int = DEFAULT_SEED) -> dict:
    """Spec §13, re-draw sensitivity (reported, not decisive). In each draw every unit gets a seeded subset of
    `NEW_DRAW_SIZE` of its available pilot references (all of them if fewer); the pair and M's outputs stay fixed.
    The θ sweep is recomputed offline and `h2_calibrate.select` gives θ*. The batch's own draw is recomputed too and
    compared with the executed rows (`own`; a mismatch is reported, not raised: a missing or failed execution makes
    the executed rows differ from the policy for legitimate reasons). `B` and `bootstrap_seed` belong to that full
    comparison; the re-draws use `B_draws`, since θ* does not depend on the bootstrap."""
    thetas = tuple(sorted(theta_values))
    plan = _plan(sc, states6)
    own_rows = [*plan.base, *(r for t in thetas for r in plan.l3(t, plan.own))]
    own_sel = h2_calibrate.select(own_rows, B=B, seed=bootstrap_seed)
    executed: dict[int, dict] = {}
    for t in thetas:
        rows = {(r.cid, r.qid): (r.state, r.outcome, r.stratum) for r in sc.rows
                if h2_calibrate.in_region(r, f"mv{t}", "L3-R")}
        if rows:
            executed[t] = rows
    compared = mismatches = 0
    for t, rows in executed.items():
        recomputed = {(r.cid, r.qid): (r.state, r.outcome, r.stratum) for r in plan.l3(t, plan.own)}
        compared += len(rows)
        mismatches += sum(recomputed.get(k) != v for k, v in rows.items()) + len(recomputed.keys() - rows.keys())
    own = {"theta": own_sel["value"], "compared": compared, "row_mismatches": mismatches,
           "thetas_executed": sorted(executed)}
    if len(executed) == len(thetas):
        sel_exec = h2_calibrate.select(sc.rows, B=B, seed=bootstrap_seed)
        own["executed_theta"] = sel_exec["value"]
        own["reproduces_executed"] = (json.dumps(own_sel, sort_keys=True) == json.dumps(sel_exec, sort_keys=True)
                                      and mismatches == 0)
    else:
        own["reproduces_executed"] = None  # a dev batch has no sweep to reproduce
    chosen: Counter = Counter()
    fallback = 0
    per_theta = {t: {"coverage": [], "risk": [], "admissible": 0} for t in thetas}
    for d in range(n_draws):
        picks = new_picks(plan, seed, d)
        rows = [*plan.base, *(r for t in thetas for r in plan.l3(t, picks))]
        sel = h2_calibrate.select(rows, B=B_draws, seed=bootstrap_seed)
        chosen[sel["value"]] += 1
        fallback += sel["fallback"]
        for t in thetas:
            row = sel["sweep"][str(t)]
            per_theta[t]["coverage"].append(row["cobertura"]["estimate"])
            per_theta[t]["risk"].append(row["risco_comprometido_campanha"]["estimate"])
            per_theta[t]["admissible"] += t in sel["admissible"]
    not_redrawn = sum(len(c) <= NEW_DRAW_SIZE for c in plan.refs.values())
    return {
        "section": "docs/campanha/spec_h2.md §13 (re-draw sensitivity)", "n_draws": n_draws, "seed": seed,
        "theta_values": list(thetas), "references_per_unit": NEW_DRAW_SIZE,
        "units": plan.units, "units_with_policy_queries": len(plan.rows), "units_not_redrawn": not_redrawn,
        "distribution": {str(t): chosen.get(t, 0) for t in thetas},
        "fraction": {str(t): chosen.get(t, 0) / n_draws if n_draws else None for t in thetas},
        "fallback_draws": fallback,
        "per_theta": {str(t): {"admissible_fraction": v["admissible"] / n_draws if n_draws else None,
                               "coverage_mean": float(np.mean(v["coverage"])) if n_draws else None,
                               "risk_mean": float(np.mean(v["risk"])) if n_draws else None,
                               "risk_max": float(np.max(v["risk"])) if n_draws else None}
                      for t, v in per_theta.items()},
        "own": own,
    }


# ---------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    from habench.runner.campaign import PILOT_DIR, PILOT_SCHEDULE, check_data_dir

    ap = argparse.ArgumentParser(prog="habench.eval.h2_refs",
                                 description="c0 states on the pilot references of the pipeline contrasts of the "
                                             "cal and dev batches (cache for h2_sim and the re-draw sweep)")
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--cal-batch", required=True)
    ap.add_argument("--dev-batch", required=True)
    ap.add_argument("--pilot-dir", type=Path, default=PILOT_DIR)
    ap.add_argument("--schedule", type=Path, default=PILOT_SCHEDULE)
    ap.add_argument("--out", type=Path, required=True, help="states cache (JSON)")
    ap.add_argument("--redraws", type=int, default=0, help="also run the θ re-draw sweep on the cal batch")
    ap.add_argument("--redraw-seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--redraw-out", type=Path)
    a = ap.parse_args(argv)
    from habench.campaign.realizations import load_pilot
    from habench.pipeline.mapping import load_hierarchy

    data_dir = check_data_dir(a.data_dir)
    t0 = time.monotonic()
    units = load_pilot(a.pilot_dir, a.schedule)
    hier = load_hierarchy("v1")
    states: States = {}
    scored = {}
    for partition, name in (("cal", a.cal_batch), ("dev", a.dev_batch)):
        sc = h2_batch.score_batch(h2_batch.batch_spec(data_dir, partition, name))
        scored[partition] = sc
        states |= pilot_reference_states(sc, [u for u in units if u.partition == partition], hier,
                                         conditions=(PIPELINE,))
    save_states(a.out, states, reference_blocks(units))
    print(json.dumps({"contrasts": len(states), "seconds": round(time.monotonic() - t0, 1)}))
    if a.redraws:
        res = redraw_sweep(scored["cal"], states, n_draws=a.redraws, seed=a.redraw_seed)
        text = json.dumps(res, indent=1, sort_keys=True) + "\n"
        if a.redraw_out:
            a.redraw_out.parent.mkdir(parents=True, exist_ok=True)
            a.redraw_out.write_text(text, encoding="utf-8")
        else:
            print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
