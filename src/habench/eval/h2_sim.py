"""Precision simulation of the H2 test and the recommendation rule (docs/campanha/spec_h2.md §14). Dev/cal templates
and synthetic data only: nothing of the test partition is read.

Layers, from the data to the report:

1. Templates (§14.1): the dev ∪ cal pipeline groups of the primary region from the L2 arm's rows (M's outputs) and the
   c0 states of the six pilot references (`h2_refs`): per unit the null queries M attributes (observed divergence,
   π_q), the Q_c queries M covers (π_q), the unit's Q_c count and its exclusion for `falha`. `Params` holds ĉ, the
   pair-unformed and reference-unavailable rates, σ_v (method of moments) and the loss observed in dev/cal.
2. Exact expectations and shifts (§14.2): E[Δ_i](s), E[Δ_ii](s) with u_g = v_b = 0, solved by bisection.
3. Replicates (§14.1, steps 1-5): `draw_replicate` is the random stage, `summarize` the deterministic one (the
   policy, FA_u(L3), coverage and the draw tables of procedure (B)); `Replicate.groups()` gives the `GroupStats` of
   `h2.h2_test`. The deterministic stage is checked against `h2_batch.PolicyUnit` in the tests.
4. The H2 test on a replicate: `h2_test_fast` is `h2.h2_test` for both procedures with the same draws and arithmetic
   (equal results, checked in the tests; about 2.5x faster, and a null skips the component it is not a null of).
   `Settings.engine = "h2"` calls `h2.h2_test` itself.
5. Scenarios, nulls and reports (§14.3-14.5): power, CI coverage/width/shift, MC type I with Clopper-Pearson CIs, the
   resampling choice of §12 and the recommendation rule.

Choices the spec leaves open sit behind `Settings` (all off by default = the literal reading): `k_mixture` (the exact
expectations use the number of available references the generator draws instead of k = 3) and `null_marginal` (the
nulls are solved so that the generator's marginal firing probability is the λ of §14.3: π over the references the
generator leaves available, the logit over the block effect).

Seeds: one `SeedSequence([20260930, stable_int(name)])` per scenario; replicate i uses its spawn key (i,), so a
replicate does not depend on how the replicates are split over processes.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import multiprocessing
import time
import warnings
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np
from scipy.special import expit
from scipy.stats import binom

from habench.campaign.realizations import PIPELINE
from habench.eval import h2, h2_batch, h2_refs
from habench.eval.driver import EXPLORATORY
from habench.eval.h2 import ATTRIBUTIONS, Arm, GroupStats
from habench.eval.h2_batch import UNAVAILABLE, Scored
from habench.eval.stats import BootstrapResult, clopper_pearson_lower, clopper_pearson_upper, ni_pvalue, sup_pvalue
from habench.scenarios.ids import stable_int

BASE_SEED = 20260930
ALPHA = 0.025
LOSS_MARGIN = -h2.MARGIN  # 0.02
N_MAIN = 150
N_GRID = (100, 200, 300, 400, 600)
K_REFS = 3  # references per unit in the test design (3 + 2)
N_BLOCKS = 5
UNITS_PER_GROUP = 3  # profiles
PLANNING_DELTA_I = 0.05
PLANNING_LOSS = 0.005
FA_SENSITIVITY = (0.03, 0.02)
LOSS_SENSITIVITY = (0.010, 0.015)
SIGMA_U_SENSITIVITY = (0.5, 1.0)
SIGMA_V_PLUS = 0.5
K_GRID = (6, 12, 25, 50)
POWER_TARGET = 0.80
COVERAGE_TARGET = 0.94
SHIFT_FRACTION = 0.25
SHIFT_BOUND = 40.0  # logit shifts are searched in [-40, 40]
RESAMPLING = h2.RESAMPLING
PROFILES = ("commercial", "commercial_t0", "open_weights")
CHUNK = 16  # replicates per task
GH_NODES = 64  # Gauss-Hermite nodes for the marginal null (`marginal_logit`)


# ---------------------------------------------------------------------- templates (§14.1)


@dataclass(frozen=True)
class UnitTemplate:
    """One unit (group, profile) of a template group. Only what the generator needs: the null queries M attributes
    (the only ones that can make FA_u) and the Q_c queries M covers (the only ones the policy can make lose)."""

    profile: str
    has_null: bool  # a qualified N contrast with Q_u ∪ Q_v queries: the unit counts in (i)
    failed: bool  # a null query scored `falha` in M's L2 arm: the unit leaves (i), counted (D-H2.21)
    n_qc: int  # Q_c queries of the unit
    null_divergent: tuple[bool, ...]  # per attributed null query: observed divergence in the pair?
    null_pi: tuple[float, ...]  # π_q of those (0.5 where there is no divergence: unused)
    covered_pi: tuple[float, ...]  # π_q of the Q_c queries M covers (every Q_c query diverges)


@dataclass(frozen=True)
class GroupTemplate:
    partition: str
    group: str
    units: tuple[UnitTemplate, ...]  # sorted by profile, at most UNITS_PER_GROUP


@dataclass(frozen=True, slots=True)
class RegionQuery:
    """One query of the primary region as the L2 arm scored it, with the keys the states cache is indexed by."""

    unit: tuple[str, str, str]  # (condition, group, profile)
    cid: str
    qid: str
    null: bool
    qc: bool
    attributed: bool
    covered: bool
    failed: bool
    x1: str | None  # x1's state when the pair diverges with both states available; None otherwise


def l2_arm(sc: Scored, theta: int) -> Arm:
    """M's rows of a batch: m@L2-R on cal, mvθ@L2-R on dev (identical to M's, spec §8)."""
    if sc.spec.preset == "cal":
        return Arm("m", "L2-R")
    if sc.spec.theta != theta:
        raise ValueError(f"the dev batch {sc.spec.name} ran θ = {sc.spec.theta}, not {theta}")
    return Arm(f"mv{theta}", "L2-R")


def region_queries(sc: Scored, l2: Arm, *, condition: str = PIPELINE) -> Iterator[RegionQuery]:
    for r in sc.rows:
        if r.condition != condition or not l2.selects(r):
            continue
        null, qc = h2.null_query(r), r.stratum == "Q_c"
        if not (null or qc):
            continue
        f = sc.contrasts[r.cid]
        x0, x1 = f.states[r.qid]
        diverges = UNAVAILABLE not in (x0, x1) and x0 != x1
        yield RegionQuery(f.unit, r.cid, r.qid, null, qc, r.state in ATTRIBUTIONS, r.outcome == "correto_sustentado",
                          r.outcome == "falha", x1 if diverges else None)


def jeffreys(states6: Mapping[str, Mapping[str, Mapping[str, str]]], cid: str, qid: str, x1: str) -> float:
    """π_q = (c_q + 1/2) / (n_q + 1): c_q pilot references with x1's state among the n_q available ones (§14.1)."""
    try:
        st = states6[cid][qid]
    except KeyError:
        raise KeyError(f"no pilot reference states for {cid}/{qid}") from None
    n = sum(s != UNAVAILABLE for s in st.values())
    return (sum(s == x1 for s in st.values()) + 0.5) / (n + 1)


@dataclass
class _UnitAcc:
    has_null: bool = False
    failed: bool = False
    n_qc: int = 0
    null_divergent: list[bool] = field(default_factory=list)
    null_pi: list[float] = field(default_factory=list)
    covered_pi: list[float] = field(default_factory=list)


def templates(scs: Sequence[Scored], states6: Mapping[str, Mapping[str, Mapping[str, str]]], theta: int
              ) -> list[GroupTemplate]:
    """The template groups of dev ∪ cal in the primary region (spec §14.1), from the L2 arm's rows. A unit without a
    null query or a Q_c query is not part of the region and gets no template."""
    acc: dict[tuple[str, str, str], _UnitAcc] = {}
    for sc in scs:
        for q in region_queries(sc, l2_arm(sc, theta)):
            a = acc.setdefault((sc.spec.partition, q.unit[1], q.unit[2]), _UnitAcc())
            if q.null:
                a.has_null = True
                a.failed |= q.failed
                if q.attributed:
                    a.null_divergent.append(q.x1 is not None)
                    a.null_pi.append(jeffreys(states6, q.cid, q.qid, q.x1) if q.x1 is not None else 0.5)
            if q.qc:
                if q.x1 is None:
                    raise ValueError(f"{q.cid}/{q.qid}: a Q_c query without observed divergence")
                a.n_qc += 1
                if q.covered:
                    a.covered_pi.append(jeffreys(states6, q.cid, q.qid, q.x1))
    by_group: dict[tuple[str, str], list[tuple[str, _UnitAcc]]] = {}
    for (partition, group, profile), a in sorted(acc.items()):
        by_group.setdefault((partition, group), []).append((profile, a))
    out = []
    for (partition, group), us in sorted(by_group.items()):
        if len(us) > UNITS_PER_GROUP:
            raise ValueError(f"group {group}: {len(us)} pipeline units")
        out.append(GroupTemplate(partition, group, tuple(
            UnitTemplate(p, a.has_null, a.failed, a.n_qc, tuple(a.null_divergent), tuple(a.null_pi),
                         tuple(a.covered_pi)) for p, a in us)))
    return out


# ---------------------------------------------------------------------- estimated parameters (§14.1)


@dataclass(frozen=True)
class Params:
    """What the replicate generator and the scenarios take from dev/cal."""

    theta: int
    c_hat: float  # mean L2 coverage over Q_c
    pair_unformed_rate: float
    ref_unavailable_rate: float
    sigma_v: float
    observed_loss: float | None  # -Δ̂_ii of the executed dev/cal batches (>= 0); None: not estimated
    detail: Mapping = field(default_factory=dict)


def coverage_hat(tpls: Sequence[GroupTemplate]) -> float:
    n = sum(u.n_qc for g in tpls for u in g.units)
    if not n:
        raise ValueError("the templates have no Q_c query")
    return sum(len(u.covered_pi) for g in tpls for u in g.units) / n


def observed_rates(scs: Sequence[Scored]) -> dict:
    """Pair-unformed and reference-unavailable rates over the pipeline units of the batches (§14.1 step 2)."""
    units = [u for sc in scs for u in sc.units.values() if u["condition"] == PIPELINE]
    refs = [r for u in units for r in u["draw"]["references"]]
    unformed = sum(not u["formed"] for u in units)
    unavailable = sum(r[1] != "ok" for r in refs)
    return {"units": len(units), "pair_unformed": unformed,
            "pair_unformed_rate": unformed / len(units) if units else 0.0,
            "references_drawn": len(refs), "references_unavailable": unavailable,
            "reference_unavailable_rate": unavailable / len(refs) if refs else 0.0}


def estimate_sigma_v(scs: Sequence[Scored], states6: Mapping[str, Mapping[str, Mapping[str, str]]],
                     blocks: Mapping[str, int], theta: int) -> dict:
    """σ_v by the method of moments (§14.1): the standard deviation, among the pilot blocks, of the logit of the
    fraction of reference realizations that have x1's state (Q_c queries and null queries with observed divergence,
    every available pilot reference), less the expected binomial variance, floored at 0. A trial is one (reference,
    query); the fraction of a block is Jeffreys-smoothed; the binomial variance of its logit is 1/(N p (1 - p)) with p
    the overall fraction. The trials of one unit are not independent, which the formula ignores."""
    trials: dict[int, int] = {}
    hits: dict[int, int] = {}
    for sc in scs:
        for q in region_queries(sc, l2_arm(sc, theta)):
            if q.x1 is None or not (q.qc or q.null):
                continue
            for call, state in states6[q.cid][q.qid].items():
                if state == UNAVAILABLE:
                    continue
                b = blocks[call]
                trials[b] = trials.get(b, 0) + 1
                hits[b] = hits.get(b, 0) + (state == q.x1)
    bs = sorted(trials)
    if len(bs) < 2:
        return {"sigma_v": 0.0, "blocks": len(bs), "note": "fewer than two blocks"}
    n = np.array([trials[b] for b in bs], dtype=float)
    s = np.array([hits[b] for b in bs], dtype=float)
    p_block = (s + 0.5) / (n + 1.0)
    logit = np.log(p_block / (1.0 - p_block))
    p_bar = float(s.sum() / n.sum())
    var_obs = float(np.var(logit, ddof=1))
    var_binom = float(np.mean(1.0 / (n * p_bar * (1.0 - p_bar)))) if 0.0 < p_bar < 1.0 else 0.0
    return {"sigma_v": math.sqrt(max(0.0, var_obs - var_binom)), "blocks": len(bs), "variance_observed": var_obs,
            "variance_binomial": var_binom, "trials_per_block": [int(x) for x in n],
            "fraction_per_block": [float(x) for x in s / n], "overall_fraction": p_bar}


def observed_sums(scs: Sequence[Scored], theta: int) -> tuple[int, ...]:
    """(fa2, fa3, units, cs2, cs3, n_qc) of the executed batches in the primary region (L2 arm against mvθ@L3-R),
    pooled over dev and cal."""
    total = np.zeros(6, dtype=np.int64)
    for sc in scs:
        pairs = h2.pair_rows(sc.rows, l2_arm(sc, theta), Arm(f"mv{theta}", "L3-R"))
        for g in h2.group_stats(pairs):
            total += g.sums
    return tuple(int(x) for x in total)


def observed_loss(scs: Sequence[Scored], theta: int) -> float:
    """-Δ̂_ii of the executed batches: the coverage the policy took away per Q_c query (>= 0)."""
    _, _, _, cs2, cs3, n = observed_sums(scs, theta)
    return (cs2 - cs3) / n if n else 0.0


def observed_delta_i(scs: Sequence[Scored], theta: int) -> float:
    """Δ̂_i of the executed batches: the false attributions the policy corrected per unit."""
    fa2, fa3, units, *_ = observed_sums(scs, theta)
    return (fa2 - fa3) / units if units else 0.0


def estimate_params(scs: Sequence[Scored], states6: Mapping[str, Mapping[str, Mapping[str, str]]],
                    blocks: Mapping[str, int], tpls: Sequence[GroupTemplate], theta: int) -> Params:
    rates = observed_rates(scs)
    sv = estimate_sigma_v(scs, states6, blocks, theta)
    loss = observed_loss(scs, theta)
    units = [u for g in tpls for u in g.units]
    null_units = [u for u in units if u.has_null]
    detail = {
        "rates": rates, "sigma_v": sv, "observed_loss": loss, "observed_delta_i": observed_delta_i(scs, theta),
        "groups": len(tpls), "units": len(units),
        "units_with_null": len(null_units), "units_excluded_falha": sum(u.failed for u in null_units),
        "unit_failure_rate": sum(u.failed for u in null_units) / len(null_units) if null_units else 0.0,
        "q_c_queries": sum(u.n_qc for u in units), "q_c_covered": sum(len(u.covered_pi) for u in units),
        "null_queries_attributed": sum(len(u.null_pi) for u in units),
        "null_queries_attributed_divergent": sum(sum(u.null_divergent) for u in units),
        "pi_covered_q_c": quantiles([p for u in units for p in u.covered_pi]),
        "pi_null_divergent": quantiles([p for u in units for p, d in zip(u.null_pi, u.null_divergent) if d]),
    }
    return Params(theta, coverage_hat(tpls), rates["pair_unformed_rate"], rates["reference_unavailable_rate"],
                  sv["sigma_v"], loss, detail)


def quantiles(x: Sequence[float]) -> dict:
    if not len(x):
        return {"n": 0}
    return {"n": len(x), "mean": float(np.mean(x)),
            **{f"q{int(q)}": float(v) for q, v in zip((5, 25, 50, 75, 95), np.percentile(x, (5, 25, 50, 75, 95)))}}


# ---------------------------------------------------------------------- population arrays


@dataclass(frozen=True)
class Population:
    """The templates as flat arrays. Units are indexed 0..U-1; `gunit[g]` are the units of template group g."""

    n_templates: int
    gunit: np.ndarray  # (G, 3) unit index, -1 where the group has fewer units
    has_null: np.ndarray  # (U,) bool
    failed: np.ndarray  # (U,) bool
    n_qc: np.ndarray  # (U,) int
    n_cov: np.ndarray  # (U,) int
    null_off: np.ndarray  # (U + 1,) offsets of the attributed null queries
    null_div: np.ndarray  # (Nn,) bool
    null_logit: np.ndarray  # (Nn,) logit π_q
    cov_off: np.ndarray  # (U + 1,)
    cov_logit: np.ndarray  # (Nc,)

    @property
    def n_units(self) -> int:
        return len(self.has_null)


def _logit(p: np.ndarray) -> np.ndarray:
    return np.log(p / (1.0 - p))


def build_population(tpls: Sequence[GroupTemplate]) -> Population:
    if not tpls:
        raise ValueError("no templates")
    gunit = np.full((len(tpls), UNITS_PER_GROUP), -1, dtype=np.int64)
    units: list[UnitTemplate] = []
    for g, t in enumerate(tpls):
        if len(t.units) > UNITS_PER_GROUP:
            raise ValueError(f"group {t.group}: more than {UNITS_PER_GROUP} units")
        for w, u in enumerate(t.units):
            gunit[g, w] = len(units)
            units.append(u)
    null_off = np.concatenate([[0], np.cumsum([len(u.null_pi) for u in units])]).astype(np.int64)
    cov_off = np.concatenate([[0], np.cumsum([len(u.covered_pi) for u in units])]).astype(np.int64)
    null_pi = np.array([p for u in units for p in u.null_pi], dtype=float)
    cov_pi = np.array([p for u in units for p in u.covered_pi], dtype=float)
    if any(np.any((x <= 0) | (x >= 1)) for x in (null_pi, cov_pi)):
        raise ValueError("π_q must lie strictly inside (0, 1)")
    return Population(
        len(tpls), gunit, np.array([u.has_null for u in units]), np.array([u.failed for u in units]),
        np.array([u.n_qc for u in units], dtype=np.int64), np.array([len(u.covered_pi) for u in units], dtype=np.int64),
        null_off, np.array([d for u in units for d in u.null_divergent], dtype=bool), _logit(null_pi), cov_off,
        _logit(cov_pi))


# ---------------------------------------------------------------------- exact expectations and shifts (§14.2)


def k_pmf(unavailable_rate: float = 0.0, mixture: bool = False) -> np.ndarray:
    """P(k_eff = j), j = 0..3. Default: k = 3 (the design's references, spec §14.2); with `mixture` the number of
    available references the generator draws, Bin(3, 1 - rate)."""
    if not mixture:
        return np.array([0.0, 0.0, 0.0, 1.0])
    return binom.pmf(np.arange(K_REFS + 1), K_REFS, 1.0 - unavailable_rate)


def fire_probability(pi: np.ndarray | float, theta: int, pmf: np.ndarray) -> np.ndarray:
    """P(fire) = Σ_k pmf[k] P(Bin(k, π) >= θ), term by term (no cancellation at small π)."""
    pi = np.asarray(pi, dtype=float)
    out = np.zeros_like(pi)
    for k, w in enumerate(pmf):
        if w == 0.0 or k < theta:
            continue
        for x in range(theta, k + 1):
            out = out + w * math.comb(k, x) * pi ** x * (1.0 - pi) ** (k - x)
    return out


def expected_delta_i(pop: Population, lg_null: np.ndarray, theta: int, pmf: np.ndarray) -> float:
    """E[Δ_i] at logit π'_q = `lg_null` with u_g = v_b = 0: the mean over the null units (counted in (i)) of
    [FA_u(L2) = 1] · Π over their attributed queries of P(fire_q); a unit with an attributed query without observed
    divergence is never corrected (§14.2)."""
    isn = pop.has_null & ~pop.failed
    if not isn.any():
        return 0.0
    pf = np.where(pop.null_div, fire_probability(expit(lg_null), theta, pmf), 0.0)
    nz = np.diff(pop.null_off) > 0
    value = np.zeros(pop.n_units)
    if nz.any():
        value[nz] = np.multiply.reduceat(pf, pop.null_off[:-1][nz])
    return float(value[isn].sum() / isn.sum())


def expected_loss(pop: Population, lg_cov: np.ndarray, theta: int, pmf: np.ndarray) -> float:
    """-E[Δ_ii] at logit π'_q = `lg_cov` (the covered Q_c queries): Σ P(fire_q) / |Q_c|."""
    return float(fire_probability(expit(lg_cov), theta, pmf).sum() / pop.n_qc.sum())


def bisect_increasing(f, target: float, lo: float = -SHIFT_BOUND, hi: float = SHIFT_BOUND, *, tol: float = 1e-13,
                      max_iter: int = 200) -> float:
    """Bisection for the root of an increasing `f(x) = target` in [lo, hi]; the caller has checked that the target
    is attainable."""
    if f(lo) >= target:
        return lo
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        if f(mid) < target:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)


def solve_delta_i(pop: Population, target: float, theta: int, pmf: np.ndarray) -> dict:
    """The shift s_i with E[Δ_i](s_i) = target, or `feasible: False` when even π' = 1 on the attributed divergent
    queries cannot reach it (the scenario's power(i) is then 0)."""
    maximum = expected_delta_i(pop, np.full(len(pop.null_logit), np.inf), theta, pmf)
    if target > maximum + 1e-12:
        return {"target": target, "feasible": False, "maximum": maximum}
    s = bisect_increasing(lambda x: expected_delta_i(pop, pop.null_logit + x, theta, pmf), target)
    return {"target": target, "feasible": True, "shift": s, "maximum": maximum,
            "expected": expected_delta_i(pop, pop.null_logit + s, theta, pmf)}


def solve_loss(pop: Population, target: float, theta: int, pmf: np.ndarray) -> dict:
    """The shift s_ii with -E[Δ_ii](s_ii) = target (a loss, >= 0). Target 0 is the loss-0 scenario (π' = 0)."""
    if target == 0.0:
        return {"target": 0.0, "feasible": True, "mode": "zero", "expected": 0.0}
    maximum = expected_loss(pop, np.full(len(pop.cov_logit), np.inf), theta, pmf)
    if target > maximum + 1e-12:
        return {"target": target, "feasible": False, "maximum": maximum}
    s = bisect_increasing(lambda x: expected_loss(pop, pop.cov_logit + x, theta, pmf), target)
    return {"target": target, "feasible": True, "mode": "shift", "shift": s, "maximum": maximum,
            "expected": expected_loss(pop, pop.cov_logit + s, theta, pmf)}


def solve_common_pi(rate: float, theta: int, pmf: np.ndarray) -> dict:
    """The common π with P(fire) = rate (the null scenarios); at most Σ_{k >= θ} pmf[k] is attainable."""
    maximum = float(fire_probability(1.0, theta, pmf))
    if rate > maximum + 1e-12:
        return {"rate": rate, "feasible": False, "maximum": maximum, "pi": 1.0}
    s = bisect_increasing(lambda x: float(fire_probability(expit(x), theta, pmf)), rate)
    return {"rate": rate, "feasible": True, "maximum": maximum, "pi": float(expit(s))}


def marginal_logit(pi: float, sigma_v: float) -> float:
    """The common logit l with E[σ(l + v)] = π for v ~ N(0, σ_v²) (Gauss-Hermite): under the block effect the references
    of a unit sit in distinct blocks, so a reference reproduces x1 with marginal probability π exactly and a query
    fires with probability P(Bin(3, π) >= θ), as the null of §14.3 states. σ_v = 0 gives logit π."""
    if pi <= 0.0 or pi >= 1.0:
        return -math.inf if pi <= 0.0 else math.inf
    if sigma_v == 0.0:
        return math.log(pi / (1.0 - pi))
    nodes, weights = np.polynomial.hermite_e.hermegauss(GH_NODES)
    weights = weights / weights.sum()
    return bisect_increasing(lambda l: float(np.sum(weights * expit(l + sigma_v * nodes))), pi)


def k_min(c_hat: float, n: int = N_MAIN) -> int:
    """The smallest K with λ_K = 0.02 n / (K ĉ) <= 1 (§14.3)."""
    return math.ceil(LOSS_MARGIN * n / c_hat - 1e-12)


def lambda_k(c_hat: float, K: int, n: int = N_MAIN) -> float:
    return LOSS_MARGIN * n / (K * c_hat)


def zero_events_pvalue(n_groups: int) -> float:
    return (1.0 - LOSS_MARGIN) ** n_groups


def mono_pvalue(events: np.ndarray | int, n_groups: np.ndarray | int) -> np.ndarray:
    """p_ii^mono = P(Bin(n, 0.02) <= e) (§12): the exact bound applied to every number of events."""
    return binom.cdf(events, n_groups, LOSS_MARGIN)


# ---------------------------------------------------------------------- scenarios


@dataclass(frozen=True)
class Scenario:
    """One simulated setting. The effects are logit shifts of π_q (§14.2) or, in the null scenarios, a common π."""

    name: str
    n: int = N_MAIN
    i_shift: float | None = 0.0  # on the attributed divergent null queries; None: π' = 0 (the policy never fires)
    ii_mode: str = "shift"  # shift | zero | common | concentrated
    ii_shift: float = 0.0
    ii_pi: float = 0.0  # common π' of the covered Q_c queries (modes common, concentrated)
    ii_marginal: bool = False  # ii_pi is the marginal probability under the block effect, not the one at v_b = 0
    K: int = 0  # concentrated: each group is vulnerable with probability K / n
    sigma_u: float = 0.0
    sigma_v: float = 0.0


@dataclass(frozen=True)
class Prepared:
    """A scenario ready to simulate: logit arrays per template query and the generator's rates."""

    pop: Population
    scenario: Scenario
    theta: int
    p_unformed: float
    q_unavailable: float
    lg_null: np.ndarray
    lg_cov: np.ndarray
    vulnerable: float  # probability that a group slot is vulnerable (0: the mask is not used)


def prepare(pop: Population, params: Params, scenario: Scenario) -> Prepared:
    s = scenario
    lg_null = np.where(pop.null_div, -np.inf if s.i_shift is None else pop.null_logit + s.i_shift, 0.0)
    if s.ii_mode == "shift":
        lg_cov, vulnerable = pop.cov_logit + s.ii_shift, 0.0
    elif s.ii_mode == "zero":
        lg_cov, vulnerable = np.full(len(pop.cov_logit), -np.inf), 0.0
    elif s.ii_mode in ("common", "concentrated"):
        level = (marginal_logit(s.ii_pi, s.sigma_v) if s.ii_marginal else
                 float(np.log(s.ii_pi / (1.0 - s.ii_pi))) if s.ii_pi < 1.0 else np.inf)
        lg_cov = np.full(len(pop.cov_logit), level)
        vulnerable = s.K / s.n if s.ii_mode == "concentrated" else 0.0
    else:
        raise ValueError(f"unknown mode {s.ii_mode!r}")
    return Prepared(pop, s, params.theta, params.pair_unformed_rate, params.ref_unavailable_rate, lg_null, lg_cov,
                    vulnerable)


# ---------------------------------------------------------------------- the replicate generator (§14.1)


def _multisets() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """The 20 multisets of at most 3 draws over the 3 references, and for each availability mask (bit i: reference i
    is available) the rows of the draw table: the multiset of every ordered with-replacement draw of the available
    references, in `itertools.product` order (as `PolicyUnit.draw_table`), and the identity draw's multiset."""
    vecs = [m for m in itertools.product(range(K_REFS + 1), repeat=K_REFS) if sum(m) <= K_REFS]
    index = {m: i for i, m in enumerate(vecs)}
    depth = K_REFS ** K_REFS
    rows = np.full((1 << K_REFS, depth), -1, dtype=np.int64)
    size = np.ones(1 << K_REFS, dtype=np.int64)
    ident = np.zeros(1 << K_REFS, dtype=np.int64)
    for mask in range(1 << K_REFS):
        avail = [i for i in range(K_REFS) if mask >> i & 1]
        seqs = list(itertools.product(avail, repeat=len(avail)))
        for j, seq in enumerate(seqs):
            rows[mask, j] = index[tuple(seq.count(i) for i in range(K_REFS))]
        size[mask] = len(seqs)
        ident[mask] = index[tuple(int(i in avail) for i in range(K_REFS))]
    return np.array(vecs, dtype=np.int8), rows, size, ident


MULTISETS, TABLE_ROWS, TABLE_SIZE, IDENTITY_ROW = _multisets()
MASK_BITS = np.array([1, 2, 4], dtype=np.int64)
# The state of a query across the 3 references is one of 8 patterns (bit r: reference r reproduces x1); the
# references a multiset reproduces are those of its support, counted with multiplicity.
PATTERN_BITS = (np.arange(1 << K_REFS)[:, None] >> np.arange(K_REFS)) & 1  # (8, 3)
PATTERN_COUNT = PATTERN_BITS @ MULTISETS.T.astype(np.int64)  # (8, 20)
_NOT_FIRED: dict[int, tuple[np.ndarray, np.ndarray]] = {}


def not_fired_tables(theta: int) -> tuple[np.ndarray, np.ndarray]:
    """(8, 20) for a Q_c query and (16, 20) for a null query (bin = 8 · divergent + pattern): 1 where the query does
    not fire under the multiset. A query without observed divergence never fires."""
    if theta not in _NOT_FIRED:
        cov = (PATTERN_COUNT < theta).astype(np.int64)
        _NOT_FIRED[theta] = (cov, np.concatenate([np.ones_like(cov), cov]))
    return _NOT_FIRED[theta]


def _gather(off: np.ndarray, uid: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The template queries of the units `uid` (indices off[u]:off[u+1], concatenated), their owner position in `uid`
    and the offsets of each owner's queries in the concatenation."""
    starts, lens = off[uid], off[uid + 1] - off[uid]
    ptr = np.concatenate([[0], np.cumsum(lens)]).astype(np.int64)
    owner = np.repeat(np.arange(len(uid)), lens)
    return np.arange(ptr[-1]) - ptr[:-1][owner] + starts[owner], owner, ptr


@dataclass(frozen=True)
class Draw:
    """The random stage of a replicate: which units exist and which references are available, and the drawn state of
    every (query, reference) as a bool (does the reference reproduce x1?). Arrays over the m active (group slot,
    profile) units, in group-slot order."""

    n: int
    slot: np.ndarray  # (m,) group slot of each active unit
    uid: np.ndarray  # (m,) template unit
    avail: np.ndarray  # (m, 3) bool: the reference is available
    null_q: np.ndarray  # (Nn_q,) template null-query index, per owner in order
    null_ptr: np.ndarray  # (m + 1,)
    z_null: np.ndarray  # (Nn_q, 3) bool
    cov_q: np.ndarray  # (Nc_q,)
    cov_ptr: np.ndarray  # (m + 1,)
    z_cov: np.ndarray  # (Nc_q, 3) bool


def draw_replicate(prep: Prepared, rng: np.random.Generator) -> Draw:
    """Steps 1-4 of §14.1."""
    pop, sc = prep.pop, prep.scenario
    n = sc.n
    tg = rng.integers(0, pop.n_templates, size=n)  # 1. template groups with replacement, profiles together
    u_g = rng.standard_normal(n) * sc.sigma_u  # 4. group effect
    v_b = rng.standard_normal(N_BLOCKS) * sc.sigma_v  # 4. block effect, common to the replicate
    vulnerable = rng.random(n) < prep.vulnerable
    su = pop.gunit[tg]  # (n, 3)
    formed = rng.random((n, UNITS_PER_GROUP)) >= prep.p_unformed  # 2. the pair does not form: the unit leaves
    avail_all = rng.random((n, UNITS_PER_GROUP, K_REFS)) >= prep.q_unavailable  # 2. reference unavailable
    blocks = np.argsort(rng.random((n, UNITS_PER_GROUP, N_BLOCKS)), axis=2)[:, :, :K_REFS]  # 3. blocks 1-5
    slot, w = np.nonzero((su >= 0) & formed)
    uid = su[slot, w]
    avail = avail_all[slot, w]
    shift = u_g[slot][:, None] + v_b[blocks[slot, w]]  # (m, 3): u_g + v_b(r)

    def states(off: np.ndarray, lg: np.ndarray, masked: bool) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        q, owner, ptr = _gather(off, uid)
        logit = lg[q]
        if masked:
            logit = np.where(vulnerable[slot[owner]], logit, -np.inf)
        p = expit(logit[:, None] + shift[owner])
        return q, ptr, (rng.random((len(q), K_REFS)) < p) & avail[owner]

    null_q, null_ptr, z_null = states(pop.null_off, prep.lg_null, False)
    cov_q, cov_ptr, z_cov = states(pop.cov_off, prep.lg_cov, prep.vulnerable > 0)
    return Draw(n, slot, uid, avail, null_q, null_ptr, z_null, cov_q, cov_ptr, z_cov)


def _pattern_histogram(z: np.ndarray, divergent: np.ndarray | None, ptr: np.ndarray) -> np.ndarray:
    """Per owner (ptr[j]:ptr[j+1] are its queries), how many queries have each reference pattern: (m, 8), or (m, 16)
    with the divergence bit of a null query as the high bit."""
    m = len(ptr) - 1
    pattern = z[:, 0].astype(np.int64) + 2 * z[:, 1] + 4 * z[:, 2]
    bins = 1 << K_REFS
    if divergent is not None:
        pattern = pattern + bins * divergent
        bins *= 2
    owner = np.repeat(np.arange(m), np.diff(ptr))
    return np.bincount(owner * bins + pattern, minlength=m * bins).reshape(m, bins)


PACK = 32  # bits: a table row is packed as (FA << PACK) + correto_sustentado


@dataclass(frozen=True)
class Replicate:
    """The deterministic stage: per group slot the sums of `GroupStats.sums`, the units left out of (i) and the draw
    tables of procedure (B) (padded: `tables[g, w, :sizes[g, w]]` for the w-th active unit of group g, and the same
    rows packed in one integer in `packed`)."""

    n: int
    stats: np.ndarray  # (n, 6) fa2, fa3, units, cs2, cs3, n_qc
    excluded: np.ndarray  # (n,)
    counts: np.ndarray  # (n,) active units per group
    tables: np.ndarray  # (n, 3, 27, 2) the unit's (FA, correto_sustentado) under each ordered draw of its references
    sizes: np.ndarray  # (n, 3)

    @property
    def packed(self) -> np.ndarray:
        return (self.tables[..., 0] << PACK) + self.tables[..., 1]

    def groups(self) -> list[GroupStats]:
        return [GroupStats(f"s{g:04d}", *(int(x) for x in self.stats[g]), excluded=int(self.excluded[g]),
                           draws=tuple(self.tables[g, w, : self.sizes[g, w]] for w in range(self.counts[g])))
                for g in range(self.n)]


def summarize(pop: Population, draw: Draw, theta: int) -> Replicate:
    """The policy at θ (a query with observed divergence fires iff at least θ of the available references reproduce
    x1), FA_u(L3), coverage and the draw tables, from the drawn states. The tables enumerate the multisets of the
    with-replacement draws (multiplicity counts, 20 in all), and a query's state is one of 8 reference patterns, so
    the unit's numbers are a histogram of its patterns times a fixed (pattern, multiset) table."""
    m = len(draw.slot)
    ar = np.arange(m)
    uid = draw.uid
    mask = draw.avail.astype(np.int64) @ MASK_BITS
    cov_not_fired, null_not_fired = not_fired_tables(theta)
    isn = pop.has_null[uid] & ~pop.failed[uid]  # the unit counts in (i)
    fa2 = isn & (np.diff(draw.null_ptr) > 0)
    hist_null = _pattern_histogram(draw.z_null, pop.null_div[draw.null_q], draw.null_ptr)
    fa3 = isn[:, None] & ((hist_null @ null_not_fired) > 0)  # (m, 20): some attributed query does not fire
    cs3 = _pattern_histogram(draw.z_cov, None, draw.cov_ptr) @ cov_not_fired  # (m, 20): covered, not fired
    ident = IDENTITY_ROW[mask]
    slot, n = draw.slot, draw.n

    def per_group(v: np.ndarray) -> np.ndarray:
        return np.bincount(slot, weights=v, minlength=n).astype(np.int64)

    stats = np.stack([per_group(fa2), per_group(fa3[ar, ident]), per_group(isn), per_group(pop.n_cov[uid]),
                      per_group(cs3[ar, ident]), per_group(pop.n_qc[uid])], axis=1)
    excluded = per_group(pop.has_null[uid] & pop.failed[uid])
    rows = TABLE_ROWS[mask]
    unit_tables = np.stack([fa3, cs3], axis=-1).astype(np.int64)[ar[:, None], np.where(rows >= 0, rows, 0)]
    pos = ar - np.searchsorted(slot, np.arange(n))[slot]  # position of the unit among its group's active units
    tables = np.zeros((n, UNITS_PER_GROUP, TABLE_ROWS.shape[1], 2), dtype=np.int64)
    sizes = np.ones((n, UNITS_PER_GROUP), dtype=np.int64)
    tables[slot, pos] = unit_tables
    sizes[slot, pos] = TABLE_SIZE[mask]
    return Replicate(n, stats, excluded, np.bincount(slot, minlength=n), tables, sizes)


# ---------------------------------------------------------------------- one replicate, many replicates


FIELDS = ("p_i", "p_ii", "est_i", "est_ii", "lo_i", "hi_i", "lo_ii", "hi_ii", "med_i", "sd_i", "med_ii", "sd_ii",
          "zero_ii", "identity_i")
SHARED = ("loss_groups", "n_ii", "n_i", "p_mono", "d_fa", "units", "d_cs", "n_qc")
COLUMNS = (*(f"{p}_{f}" for p in RESAMPLING for f in FIELDS), *SHARED)
COL = {c: i for i, c in enumerate(COLUMNS)}


# ---------------------------------------------------------------------- the H2 test on a replicate, fast


def _subset(rep: Replicate, groups: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Stats (float), packed tables and table sizes of the groups `groups`, trimmed as `h2.resample` pads them: as
    many unit slots as the largest group has active units, as many rows as the largest table."""
    width = int(rep.counts[groups].max())
    sizes = rep.sizes[groups][:, :width]
    depth = int(sizes.max())
    return (rep.stats[groups].astype(np.float64), rep.packed[groups][:, :width, :depth],
            sizes.astype(np.float64))


def _resample_both(x: np.ndarray, packed: np.ndarray, size: np.ndarray, B: int, seed: int
                   ) -> tuple[np.ndarray, np.ndarray]:
    """`h2.resample` with procedures (A) and (B) for the same seed, bit for bit: the group draws are shared (the
    first thing either procedure draws), the sums come from bootstrap multiplicities times the statistics, and the
    reference draws gather from the packed tables with one flat index."""
    n, (width, depth) = len(x), packed.shape[1:]
    rng = np.random.Generator(np.random.PCG64(seed))
    idx = rng.integers(0, n, size=(B, n))
    counts = np.bincount((idx + n * np.arange(B)[:, None]).ravel(), minlength=B * n).reshape(B, n)
    a = np.rint(counts.astype(np.float64) @ x).astype(np.int64)
    flat = idx[..., None] * width + np.arange(width)  # (B, n, width): (group, unit slot) of every instance
    pick = (rng.random((B, n, width)) * size.reshape(-1)[flat]).astype(np.int64)
    total = packed.reshape(-1)[flat * depth + pick].sum(axis=(1, 2))
    b = a.copy()
    b[:, 1], b[:, 4] = total >> PACK, total & ((1 << PACK) - 1)
    return a, b


def h2_test_fast(rep: Replicate, B: int, seed: int, *, components: tuple[str, ...] = ("i", "ii"),
                 margin: float = h2.MARGIN) -> dict[str, h2.H2Result]:
    """`h2.h2_test(rep.groups(), B=B, seed=seed, resampling=p)` for both procedures p, with the same draws and the
    same arithmetic, so the results are equal; checked in the tests. A component not in `components` is skipped
    (an "empty" placeholder with p = 1): the null scenarios measure one component only."""
    s = rep.stats
    gi, gq = np.flatnonzero(s[:, 2] > 0), np.flatnonzero(s[:, 5] > 0)
    out = {p: [None, None] for p in RESAMPLING}
    skipped = h2.Component(0.0, (0.0, 0.0), 1.0, 0, "empty")
    if len(gi) and "i" in components:
        n = int(s[gi, 2].sum())
        est = (int(s[gi, 0].sum()) - int(s[gi, 1].sum())) / n
        for p, sums in zip(RESAMPLING, _resample_both(*_subset(rep, gi), B, seed)):
            bi = BootstrapResult(est, h2.deltas(sums)[0])
            identity = bi.identity_by_construction
            out[p][0] = h2.Component(est, bi.ci(), 1.0 if identity else sup_pvalue(bi.replicates), len(gi),
                                     "identity" if identity else "bootstrap", bi.replicates)
    else:
        for p in RESAMPLING:
            out[p][0] = skipped
    losses = int(np.sum(s[gq, 4] < s[gq, 3]))
    if not len(gq) or "ii" not in components:
        for p in RESAMPLING:
            out[p][1] = skipped
    elif losses == 0:
        n = int(s[gq, 5].sum())
        zero = h2.Component((int(s[gq, 4].sum()) - int(s[gq, 3].sum())) / n, (0.0, 0.0), (1.0 + margin) ** len(gq),
                            len(gq), "zero_events")
        for p in RESAMPLING:
            out[p][1] = zero
    else:
        n = int(s[gq, 5].sum())
        est = (int(s[gq, 4].sum()) - int(s[gq, 3].sum())) / n
        for p, sums in zip(RESAMPLING, _resample_both(*_subset(rep, gq), B, seed)):
            bii = BootstrapResult(est, h2.deltas(sums)[1])
            out[p][1] = h2.Component(est, bii.ci(), ni_pvalue(bii.replicates, margin), len(gq), "bootstrap",
                                     bii.replicates)
    return {p: h2.H2Result(ci, cii, losses) for p, (ci, cii) in out.items()}


def _bootstrap_summary(comp: h2.Component) -> tuple[float, float]:
    """median and sd of the bootstrap replicates of a component; NaN without them (the zero-event branch)."""
    reps = comp.replicates
    return (float(np.median(reps)) if reps.size else math.nan, float(np.std(reps, ddof=1)) if reps.size > 1
            else math.nan)


def _result_row(r: h2.H2Result) -> list[float]:
    (med_i, sd_i), (med_ii, sd_ii) = _bootstrap_summary(r.i), _bootstrap_summary(r.ii)
    return [r.i.pvalue, r.ii.pvalue, r.i.estimate, r.ii.estimate, *r.i.ci, *r.ii.ci, med_i, sd_i, med_ii, sd_ii,
            float(r.ii.branch == "zero_events"), float(r.i.branch == "identity")]


def run_tests(rep: Replicate, B: int, seed: int, *, components: tuple[str, ...] = ("i", "ii"),
              engine: str = "fast") -> np.ndarray:
    """The complete H2 test with (A) and (B) on one replicate, as a row of COLUMNS. Engine "h2" calls
    `h2.h2_test` on the replicate's `GroupStats`; "fast" is `h2_test_fast` (equal results, about 3x faster, and
    able to skip a component)."""
    if engine == "h2":
        groups = rep.groups()
        results = {p: h2.h2_test(groups, B=B, seed=seed, resampling=p) for p in RESAMPLING}
    elif engine == "fast":
        results = h2_test_fast(rep, B, seed, components=components)
    else:
        raise ValueError(f"unknown engine {engine!r}")
    a = results["A"]
    s = rep.stats.sum(axis=0)
    shared = [a.loss_groups, a.ii.n_groups, a.i.n_groups, float(mono_pvalue(a.loss_groups, a.ii.n_groups)),
              s[0] - s[1], s[2], s[4] - s[3], s[5]]
    return np.array([x for p in RESAMPLING for x in _result_row(results[p])] + shared, dtype=float)


def replicate_rng(name: str, index: int) -> np.random.Generator:
    """The generator of replicate `index` of a scenario: independent of how the replicates are split over processes."""
    seq = np.random.SeedSequence([BASE_SEED, stable_int(name)], spawn_key=(index,))
    return np.random.Generator(np.random.PCG64(seq))


def run_replicate(prep: Prepared, index: int, B: int, *, components: tuple[str, ...] = ("i", "ii"),
                  engine: str = "fast") -> np.ndarray:
    rng = replicate_rng(prep.scenario.name, index)
    rep = summarize(prep.pop, draw_replicate(prep, rng), prep.theta)
    return run_tests(rep, B, int(rng.integers(1, 2 ** 62)), components=components, engine=engine)


def run_replicates(prep: Prepared, start: int, stop: int, B: int, *, components: tuple[str, ...] = ("i", "ii"),
                   engine: str = "fast") -> np.ndarray:
    return np.array([run_replicate(prep, i, B, components=components, engine=engine)
                     for i in range(start, stop)]).reshape(-1, len(COLUMNS))


# ---------------------------------------------------------------------- reports (§14.4)


def tolerance(R: int) -> float:
    return ALPHA + 1.96 * math.sqrt(ALPHA * (1 - ALPHA) / R)


def _finite_mean(x: np.ndarray) -> float:
    x = x[np.isfinite(x)]
    return float(x.mean()) if x.size else math.nan


def ci_report(res: np.ndarray, proc: str, comp: str, mu: float) -> dict:
    """Coverage and width of the 95% CI of Δ_i / Δ_ii around the scenario's exact expectation, and the shift of §12:
    |mean(median(Δ*) - Δ̂)| <= 1/4 mean(sd(Δ*)). Replicates without bootstrap draws (the zero-event branch) have a
    degenerate CI, counted in coverage and width, and no shift."""
    col = lambda f: res[:, COL[f"{proc}_{f}_{comp}"]]  # noqa: E731
    lo, hi = col("lo"), col("hi")
    shift = _finite_mean(col("med") - col("est"))
    sd = _finite_mean(col("sd"))
    return {"coverage": float(np.mean((lo <= mu) & (mu <= hi))), "width": float(np.mean(hi - lo)),
            "shift": shift, "mean_sd": sd, "bootstrap_replicates": int(np.isfinite(col("sd")).sum()),
            "shift_ok": bool(math.isnan(shift) or abs(shift) <= SHIFT_FRACTION * sd + 1e-15)}


def power_report(res: np.ndarray, mu_i: float, mu_ii: float) -> dict:
    out: dict = {"R": len(res), "mu": {"i": mu_i, "ii": mu_ii}, "power": {}, "ci": {}}
    pi_mono = res[:, COL["p_mono"]]
    for p in RESAMPLING:
        pi, pii = res[:, COL[f"{p}_p_i"]], res[:, COL[f"{p}_p_ii"]]
        out["power"][p] = {"i": float(np.mean(pi <= ALPHA)), "ii": float(np.mean(pii <= ALPHA)),
                           "h2": float(np.mean(np.maximum(pi, pii) <= ALPHA)),
                           "ii_mono": float(np.mean(pi_mono <= ALPHA)),
                           "h2_mono": float(np.mean(np.maximum(pi, pi_mono) <= ALPHA))}
        out["ci"][p] = {"i": ci_report(res, p, "i", mu_i), "ii": ci_report(res, p, "ii", mu_ii)}
    zero = res[:, COL["A_zero_ii"]] == 1.0
    out["zero_event_branch"] = float(np.mean(zero))
    # the zero-event p-value of the simulation against 0.98^n over the groups with Q_c (§14.2, D-H2.19)
    out["zero_event_p"] = {"simulated": float(res[zero, COL["A_p_ii"]].mean()) if zero.any() else None,
                           "analytic": float(zero_events_pvalue(res[zero, COL["n_ii"]]).mean()) if zero.any() else None}
    out["realized"] = realized(res)
    out["mean_groups"] = {"with_units": float(res[:, COL["n_i"]].mean()), "with_q_c": float(res[:, COL["n_ii"]].mean())}
    return out


def _ratio_of_means(num: np.ndarray, den: np.ndarray) -> tuple[float, float]:
    """sum(num) / sum(den) and its Monte Carlo standard error (delta method over the replicates)."""
    r = float(num.sum() / max(den.sum(), 1.0))
    resid = num - r * den
    se = float(np.sqrt(resid.var(ddof=1) / len(num)) / max(den.mean(), 1e-300)) if len(num) > 1 else math.nan
    return r, se


def realized(res: np.ndarray) -> dict:
    """Ratios of means over the replicates: the expectation of Δ_i and Δ_ii under the generator itself (random
    effects and unavailable references included), with their Monte Carlo standard errors, to put next to the exact
    expectation of the scenario."""
    d_i, se_i = _ratio_of_means(res[:, COL["d_fa"]], res[:, COL["units"]])
    d_ii, se_ii = _ratio_of_means(res[:, COL["d_cs"]], res[:, COL["n_qc"]])
    return {"delta_i": d_i, "delta_i_se": se_i, "delta_ii": d_ii, "delta_ii_se": se_ii}


def type1_report(res: np.ndarray, mu_ii: float, component: str = "ii") -> dict:
    """Monte Carlo type I error of a null: the fraction of replicates with p <= 0.025 for the component under test
    ("ii" in the (ii) nulls, with p_ii^mono beside it; "i" in the null of (i), with a check that p_i is 1 in every
    replicate), with the exact Clopper-Pearson CI and the tolerance of §14.3. By intersection-union the type I error
    of H2 does not exceed that of the component, so the other component is not tested in a null."""
    R = len(res)
    tol = tolerance(R)

    def rate(p: np.ndarray) -> dict:
        k = int(np.sum(p <= ALPHA))
        return {"k": k, "rate": k / R, "cp_low": clopper_pearson_lower(k, R), "cp_high": clopper_pearson_upper(k, R),
                "within": bool(k / R <= tol)}

    out: dict = {"R": R, "tolerance": tol, "component": component, "mu_ii": mu_ii, "type1": {}}
    if component == "ii":
        out["type1"]["mono"] = rate(res[:, COL["p_mono"]])  # the same for (A) and (B): it needs only the event count
    for p in RESAMPLING:
        pv = res[:, COL[f"{p}_p_{component}"]]
        out["type1"][p] = rate(pv) | ({"p_i_all_one": bool(np.all(pv == 1.0))} if component == "i" else {})
    if component == "ii":
        out["zero_event_branch"] = float(np.mean(res[:, COL["A_zero_ii"]]))
    out["realized"] = realized(res)
    return out


# ---------------------------------------------------------------------- scenario plans


@dataclass(frozen=True)
class Plan:
    """A scenario to simulate, or a solved-but-infeasible one (`scenario` None)."""

    name: str
    kind: str  # power | grid | null
    R: int
    scenario: Scenario | None
    info: Mapping
    mu_i: float = 0.0
    mu_ii: float = 0.0
    components: tuple[str, ...] = ("i", "ii")  # the components of H2 to test: a null tests the one it is a null of


@dataclass(frozen=True)
class Settings:
    n: int = N_MAIN
    n_grid: tuple[int, ...] = N_GRID
    R_power: int = 1000
    R_null: int = 10000
    B: int = 2000
    processes: int = 1
    k_mixture: bool = False  # exact expectations with the number of available references the generator draws
    engine: str = "fast"  # "h2": the plain `h2.h2_test` (equal results, slower), for validation
    null_marginal: bool = False  # nulls: the marginal firing probability under availability and block effect is λ


QUICK = Settings(R_power=20, R_null=40, B=200)


def plan_scenarios(pop: Population, params: Params, st: Settings) -> list[Plan]:
    """Every scenario of §14.2-14.4 with its shifts solved on the exact expectations (u_g = v_b = 0)."""
    theta, c = params.theta, params.c_hat
    pmf = k_pmf(params.ref_unavailable_rate, st.k_mixture)
    plans: list[Plan] = []
    sv = params.sigma_v
    fi = {d: solve_delta_i(pop, d, theta, pmf) for d in (PLANNING_DELTA_I, *FA_SENSITIVITY)}
    losses = {"planning": PLANNING_LOSS, "0": 0.0, "0.010": LOSS_SENSITIVITY[0], "0.015": LOSS_SENSITIVITY[1]}
    if params.observed_loss is not None:
        losses["devcal"] = params.observed_loss
    fl = {k: solve_loss(pop, v, theta, pmf) for k, v in losses.items()}

    def effects(di: float, lk: str, **kw) -> tuple[dict, Scenario | None, float, float]:
        i, ll = fi[di], fl[lk]
        info = {"i": i, "loss": ll}
        if not i["feasible"] or not ll["feasible"]:
            return info, None, 0.0, 0.0
        mu_i = i["expected"]
        if ll["mode"] == "zero":
            return info, Scenario("", st.n, i["shift"], "zero", **kw), mu_i, 0.0
        return info, Scenario("", st.n, i["shift"], "shift", ll["shift"], **kw), mu_i, -ll["expected"]

    def power(name: str, di: float, lk: str, kind: str = "power", n: int | None = None, **kw) -> None:
        info, sc, mu_i, mu_ii = effects(di, lk, **kw)
        plans.append(Plan(name, kind, st.R_power, None if sc is None else replace(sc, name=name, n=n or st.n),
                          {**info, "n": n or st.n, **kw}, mu_i, mu_ii))

    power("planning", PLANNING_DELTA_I, "planning", sigma_v=sv)
    for d in FA_SENSITIVITY:
        power(f"fa_{d}", d, "planning", sigma_v=sv)
    for k in ("0", "0.010", "0.015", *(("devcal",) if "devcal" in fl else ())):
        power(f"loss_{k}", PLANNING_DELTA_I, k, sigma_v=sv)
    for su in SIGMA_U_SENSITIVITY:
        power(f"sigma_u_{su}", PLANNING_DELTA_I, "planning", sigma_u=su, sigma_v=sv)
    power("sigma_v_x2", PLANNING_DELTA_I, "planning", sigma_v=2 * sv)
    power(f"sigma_v_plus_{SIGMA_V_PLUS}", PLANNING_DELTA_I, "planning", sigma_v=sv + SIGMA_V_PLUS)
    for n in st.n_grid:
        power(f"grid_n{n}", PLANNING_DELTA_I, "planning", "grid", n, sigma_v=sv)
    # nulls: (i) stays at the planning scenario (its shift, or the observed model if that is infeasible)
    s_i = fi[PLANNING_DELTA_I].get("shift", 0.0)
    mu_i = fi[PLANNING_DELTA_I].get("expected", 0.0)

    # with null_marginal, π is solved over the references the generator leaves available (Bin(3, 1 - q)), so the
    # firing probability is λ itself (docs/campanha/simulacao_h2.md, decision 1)
    pmf_null = k_pmf(params.ref_unavailable_rate, True) if st.null_marginal else pmf

    def null(name: str, rate: float, mode: str, K: int = 0) -> None:
        sol = solve_common_pi(rate, theta, pmf_null)
        sc = Scenario(name, st.n, s_i, mode, ii_pi=sol["pi"], K=K, sigma_v=sv, ii_marginal=st.null_marginal)
        attained = rate if sol["feasible"] else sol["maximum"]  # an unattainable rate fires as often as it can
        plans.append(Plan(name, "null", st.R_null, sc, {"rate": rate, "K": K, "solution": sol, "n": st.n,
                                                         "mu_ii_exact": -attained * c * (K / st.n if K else 1.0)},
                          mu_i, -LOSS_MARGIN, ("ii",)))

    null("null_ii_diffuse", LOSS_MARGIN / c, "common")
    kmin = k_min(c, st.n)
    for K in sorted({kmin, *(k for k in K_GRID if kmin <= k <= st.n)}):
        null(f"null_ii_concentrated_K{K}", lambda_k(c, K, st.n), "concentrated", K)
    plans.append(Plan("null_i", "null", st.R_null,
                      Scenario("null_i", st.n, None, "shift", fl["planning"].get("shift", 0.0), sigma_v=sv),
                      {"n": st.n}, 0.0, -fl["planning"].get("expected", 0.0), ("i",)))
    return plans


# ---------------------------------------------------------------------- execution


_WORK: dict = {}  # filled before the workers are created, so forked workers inherit it


def _init_worker(work: dict) -> None:
    _WORK.update(work)


def _run_task(task: tuple[int, int, int]) -> tuple[int, int, np.ndarray]:
    k, start, stop = task
    return k, start, run_replicates(_WORK["prepared"][k], start, stop, _WORK["B"], components=_WORK["components"][k],
                                    engine=_WORK["engine"])


def execute(plans: Sequence[Plan], pop: Population, params: Params, *, B: int, processes: int = 1,
            engine: str = "fast") -> dict[str, np.ndarray]:
    """Simulate every feasible plan; name -> (R, len(COLUMNS)). Replicate i of a scenario depends only on (name, i)."""
    prepared = [prepare(pop, params, p.scenario) if p.scenario is not None else None for p in plans]
    tasks = [(k, s, min(s + CHUNK, p.R)) for k, p in enumerate(plans) if prepared[k] is not None
             for s in range(0, p.R, CHUNK)]
    work = {"prepared": prepared, "B": B, "components": [p.components for p in plans], "engine": engine}
    out = {p.name: np.full((p.R, len(COLUMNS)), np.nan) for k, p in enumerate(plans) if prepared[k] is not None}
    if processes > 1:
        with warnings.catch_warnings():
            # pyarrow (imported by eval.driver) keeps one idle thread, which makes CPython warn about fork(); the
            # workers only compute with numpy, so the warning is not about anything they use
            warnings.filterwarnings("ignore", message=".*multi-threaded.*fork", category=DeprecationWarning)
            pool = multiprocessing.get_context("fork").Pool(processes, _init_worker, (work,))
        with pool:
            for k, start, rows in pool.imap_unordered(_run_task, tasks):
                out[plans[k].name][start: start + len(rows)] = rows
    else:
        _init_worker(work)
        for t in tasks:
            k, start, rows = _run_task(t)
            out[plans[k].name][start: start + len(rows)] = rows
    return out


# ---------------------------------------------------------------------- resampling choice and recommendation


def choose_resampling(planning: dict | None, nulls: Mapping[str, dict]) -> dict:
    """The §12 criterion: (A) and (B) are acceptable when the 95% CI covers the planning scenario's exact Δ_i and Δ_ii
    in at least 94% of the replicates, the systematic shift is within 1/4 of the mean bootstrap sd, and the MC type I
    error is within tolerance in every null. (B) wins when acceptable (also when both are), else (A)."""
    out: dict = {"criterion": "spec_h2.md §12, evaluated on the planning scenario (n = 150) and every null",
                 "acceptable": {}, "conditions": {}}
    for p in RESAMPLING:
        c = {"coverage": False, "shift": False, "type1": bool(nulls) and all(n["type1"][p]["within"]
                                                                              for n in nulls.values())}
        if planning is not None:
            ci = planning["ci"][p]
            c["coverage"] = min(ci["i"]["coverage"], ci["ii"]["coverage"]) >= COVERAGE_TARGET
            c["shift"] = ci["i"]["shift_ok"] and ci["ii"]["shift_ok"]
        out["conditions"][p] = c
        out["acceptable"][p] = all(c.values())
    out["chosen"] = "B" if out["acceptable"]["B"] else "A"
    return out


def recommend(planning: dict | None, loss0: dict | None, nulls: Mapping[str, dict], chosen: str) -> dict:
    """§14.5. Confirmatory iff power(i) >= 0.80 and power(ii) >= 0.80 in the planning scenario (n = 150, the full U2
    rule, the chosen resampling) and the MC type I error is within tolerance in every null; else exploratory."""
    p_i = planning["power"][chosen]["i"] if planning else 0.0
    p_ii = planning["power"][chosen]["ii"] if planning else 0.0
    type1_ok = bool(nulls) and all(n["type1"][chosen]["within"] for n in nulls.values())
    power_ok = p_i >= POWER_TARGET and p_ii >= POWER_TARGET
    out = {"resampling": chosen, "power_i": p_i, "power_ii": p_ii, "power_ok": power_ok, "type1_ok": type1_ok,
           "classification": "confirmatória" if power_ok and type1_ok else "exploratória",
           "rule": "confirmatória iff power(i) >= 0.80, power(ii) >= 0.80 (planning, n = 150, U2, chosen resampling) "
                   "and type I <= 0.025 + 1.96 sqrt(0.025 · 0.975 / R) in every null"}
    if loss0 is not None:
        lp = loss0["power"][chosen]
        out["loss_0"] = {"power_i": lp["i"], "power_ii": lp["ii"],
                         "classification": "confirmatória" if lp["i"] >= POWER_TARGET and lp["ii"] >= POWER_TARGET
                         and type1_ok else "exploratória"}
    return out


def zero_event_analytics(n: int) -> dict:
    return {"p_ii_zero_events": zero_events_pvalue(n), "n": n,
            "n_min_to_reject": math.ceil(math.log(ALPHA) / math.log(1.0 - LOSS_MARGIN))}


def run_all(tpls: Sequence[GroupTemplate], params: Params, st: Settings = Settings()) -> dict:
    """The whole simulation of §14 on the templates: the plans, the replicates, the reports, the resampling choice
    and the recommendation."""
    if params.theta not in (1, 2, 3):
        raise ValueError(f"θ must be 1, 2 or 3, not {params.theta}")
    pop = build_population(tpls)
    plans = plan_scenarios(pop, params, st)
    pmf = k_pmf(params.ref_unavailable_rate, st.k_mixture)
    t0 = time.monotonic()
    res = execute(plans, pop, params, B=st.B, processes=st.processes, engine=st.engine)
    seconds = time.monotonic() - t0
    n_replicates = sum(len(r) for r in res.values())
    power: dict = {}
    nulls: dict = {}
    for p in plans:
        entry: dict = {"kind": p.kind, "effects": dict(p.info)}
        if p.scenario is None:  # an infeasible power scenario: the target effect is not attainable
            power[p.name] = entry | {"feasible": False,
                                     "power": {q: {"i": 0.0, "h2": 0.0, "ii": None} for q in RESAMPLING}}
            continue
        entry["scenario"] = asdict(p.scenario)
        if p.kind == "null":
            nulls[p.name] = entry | type1_report(res[p.name], p.mu_ii, p.components[0])
        else:
            power[p.name] = entry | {"feasible": True} | power_report(res[p.name], p.mu_i, p.mu_ii)
    choice = choose_resampling(power.get("planning") if power.get("planning", {}).get("feasible") else None, nulls)
    loss0 = power.get("loss_0") if power.get("loss_0", {}).get("feasible") else None
    return {
        "section": "docs/campanha/spec_h2.md §14", "label": EXPLORATORY, "base_seed": BASE_SEED,
        "settings": {"n": st.n, "n_grid": list(st.n_grid), "R_power": st.R_power, "R_null": st.R_null, "B": st.B,
                     "processes": st.processes, "k_mixture": st.k_mixture, "engine": st.engine,
                     "null_marginal": st.null_marginal, "tolerance_null": tolerance(st.R_null)},
        "params": {"theta": params.theta, "c_hat": params.c_hat, "pair_unformed_rate": params.pair_unformed_rate,
                   "ref_unavailable_rate": params.ref_unavailable_rate, "sigma_v": params.sigma_v,
                   "observed_loss": params.observed_loss, "k_min": k_min(params.c_hat, st.n), **params.detail,
                   # the templates' own prediction (no shift, u = v = 0) to compare with the executed batches
                   "model_at_s0": {"delta_i": expected_delta_i(pop, pop.null_logit, params.theta, pmf),
                                   "loss": expected_loss(pop, pop.cov_logit, params.theta, pmf)}},
        "analytic": zero_event_analytics(st.n),
        "power": power, "nulls": nulls, "resampling": choice,
        "recommendation": recommend(power.get("planning") if power.get("planning", {}).get("feasible") else None,
                                    loss0, nulls, choice["chosen"]),
        "timing": {"replicates": n_replicates, "seconds": seconds,
                   "ms_per_replicate": 1000.0 * seconds / n_replicates if n_replicates else None},
    }


# ---------------------------------------------------------------------- CLI


def jsonable(x):
    """The report with numpy scalars as Python ones and NaN/inf as null, so the file is valid JSON."""
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return float(x) if math.isfinite(x) else None
    return x


def main(argv: list[str] | None = None) -> int:
    from habench.runner.campaign import check_data_dir

    ap = argparse.ArgumentParser(prog="habench.eval.h2_sim", description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--cal-batch", required=True)
    ap.add_argument("--dev-batch", required=True)
    ap.add_argument("--states6", type=Path, required=True, help="cache written by habench.eval.h2_refs")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--R-power", type=int, default=Settings.R_power)
    ap.add_argument("--R-null", type=int, default=Settings.R_null)
    ap.add_argument("-B", type=int, default=Settings.B)
    ap.add_argument("--processes", type=int, default=1)
    ap.add_argument("--k-mixture", action="store_true",
                    help="exact expectations with the number of available references (default: k = 3)")
    ap.add_argument("--null-marginal", action="store_true",
                    help="nulls: solve π over the available references and the logit so that E[σ(l + v_b)] = π, so "
                         "the generator fires with the λ of §14.3 (default: k = 3 and σ(l) = π, the literal reading)")
    ap.add_argument("--engine", choices=("fast", "h2"), default=Settings.engine,
                    help="h2: the plain eval.h2.h2_test on every replicate (the same results, about 3x slower)")
    ap.add_argument("--quick", action="store_true", help="tiny R and B, for a smoke run")
    a = ap.parse_args(argv)
    data_dir = check_data_dir(a.data_dir)
    scs = [h2_batch.score_batch(h2_batch.batch_spec(data_dir, "cal", a.cal_batch)),
           h2_batch.score_batch(h2_batch.batch_spec(data_dir, "dev", a.dev_batch))]
    for sc in scs:
        if not sc.checks.ok:
            raise ValueError(f"{sc.spec.name}: the §15 checks failed: {sc.checks.to_json()}")
    theta = scs[1].spec.theta
    if theta is None:
        raise ValueError("the dev batch has no calibrated θ")
    states6, blocks = h2_refs.load_states(a.states6)
    tpls = templates(scs, states6, theta)
    params = estimate_params(scs, states6, blocks, tpls, theta)
    st = QUICK if a.quick else Settings(R_power=a.R_power, R_null=a.R_null, B=a.B)
    st = replace(st, processes=a.processes, k_mixture=a.k_mixture, engine=a.engine, null_marginal=a.null_marginal)
    doc = run_all(tpls, params, st)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(jsonable(doc), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(jsonable({"classification": doc["recommendation"]["classification"],
                               "resampling": doc["resampling"]["chosen"], **doc["timing"]})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
