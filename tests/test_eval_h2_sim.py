"""Precision simulation of the H2 test (docs/campanha/spec_h2.md §14) on synthetic templates with known answers.
The templates, scored rows and units are built by hand: no pilot data and no batch are read."""

import json
import math
import os
import random
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st
from scipy.stats import beta, binom

from habench.eval import h2, h2_batch
from habench.eval import h2_sim as sim
from habench.eval.h2 import Arm, Row

THETA = 2


# ---------------------------------------------------------------------- synthetic templates


def toy_templates(n_groups: int = 12, seed: int = 3, *, null_div: float = 0.85) -> list[sim.GroupTemplate]:
    rng = random.Random(seed)
    out = []
    for g in range(n_groups):
        units = []
        for p in sim.PROFILES[: 2 if g % 5 == 4 else 3]:
            n_attr = rng.randint(0, 3)
            has_null = n_attr > 0 or rng.random() < 0.7
            div = tuple(rng.random() < null_div for _ in range(n_attr)) if has_null else ()
            n_cov, n_unc = rng.randint(3, 9), rng.randint(0, 2)
            units.append(sim.UnitTemplate(
                p, has_null, has_null and rng.random() < 0.08, n_cov + n_unc, div,
                tuple(rng.uniform(0.15, 0.9) if d else 0.5 for d in div),
                tuple(rng.uniform(0.05, 0.6) for _ in range(n_cov))))
        out.append(sim.GroupTemplate("cal" if g % 3 else "dev", f"g{g:02d}", tuple(units)))
    return out


def toy_params(tpls, theta=THETA, **over) -> sim.Params:
    kw = dict(theta=theta, c_hat=sim.coverage_hat(tpls), pair_unformed_rate=0.0, ref_unavailable_rate=0.0,
              sigma_v=0.0, observed_loss=0.004)
    return sim.Params(**{**kw, **over})


@pytest.fixture(scope="module")
def tpls():
    return toy_templates()


@pytest.fixture(scope="module")
def pop(tpls):
    return sim.build_population(tpls)


def prepared(pop, params, **scenario) -> sim.Prepared:
    return sim.prepare(pop, params, sim.Scenario("test", **scenario))


# ---------------------------------------------------------------------- exact expectations and solvers


@pytest.mark.parametrize("theta", [1, 2, 3])
@pytest.mark.parametrize("pmf", [(0, 0, 0, 1), (0.001, 0.01, 0.1, 0.889)])
def test_fire_probability_is_the_binomial_tail_of_the_reference_count(theta, pmf):
    pi = np.array([0.0, 1e-9, 0.05, 0.3, 0.5, 0.97, 1.0])
    want = sum(w * binom.sf(theta - 1, k, pi) for k, w in enumerate(pmf))
    assert np.allclose(sim.fire_probability(pi, theta, np.array(pmf)), want, rtol=1e-12, atol=1e-15)


def test_k_pmf_default_is_the_design_and_the_flag_mixes_availability():
    assert list(sim.k_pmf(0.2)) == [0, 0, 0, 1]
    mix = sim.k_pmf(0.2, mixture=True)
    assert mix.sum() == pytest.approx(1) and mix[3] == pytest.approx(0.8 ** 3) and mix[0] == pytest.approx(0.2 ** 3)


def test_expected_delta_i_is_a_product_over_attributed_queries_and_never_corrects_non_divergent_ones():
    """Three null units: [two divergent attributed queries], [one divergent + one non-divergent], [no attribution];
    a fourth unit failed (`falha`): it leaves (i), with its numerator and its place in the mean."""
    u = lambda div, pi, failed=False: sim.UnitTemplate(  # noqa: E731
        "commercial", True, failed, 4, div, pi, (0.3, 0.4, 0.5, 0.2))
    pop = sim.build_population([sim.GroupTemplate("cal", "g", (
        u((True, True), (0.5, 0.2)), u((True, False), (0.7, 0.5)), u((), ()))),
        sim.GroupTemplate("cal", "h", (u((True,), (0.9,), failed=True),))])
    theta, pmf = 2, np.array([0, 0, 0, 1.0])
    pf = lambda p: p ** 3 + 3 * p ** 2 * (1 - p)  # noqa: E731  P(Bin(3, p) >= 2)
    want = (pf(0.5) * pf(0.2) + 0.0 + 0.0) / 3
    assert sim.expected_delta_i(pop, pop.null_logit, theta, pmf) == pytest.approx(want, rel=1e-12)
    # at π' = 1 the first unit is always corrected; the second never is
    assert sim.expected_delta_i(pop, np.full(len(pop.null_logit), np.inf), theta, pmf) == pytest.approx(1 / 3)
    assert sim.expected_loss(pop, pop.cov_logit, theta, pmf) == pytest.approx(
        4 * sum(pf(p) for p in (0.3, 0.4, 0.5, 0.2)) / 16)  # a failed unit still has its Q_c queries


def test_bisection_hits_the_targets(pop):
    pmf = sim.k_pmf()
    for target in (0.01, 0.03, 0.05):
        sol = sim.solve_delta_i(pop, target, THETA, pmf)
        assert sol["feasible"] and sol["expected"] == pytest.approx(target, abs=1e-10)
        assert sim.expected_delta_i(pop, pop.null_logit + sol["shift"], THETA, pmf) == pytest.approx(target, abs=1e-10)
    for target in (0.0005, 0.005, 0.01):
        sol = sim.solve_loss(pop, target, THETA, pmf)
        assert sol["feasible"] and sol["expected"] == pytest.approx(target, abs=1e-12)
    zero = sim.solve_loss(pop, 0.0, THETA, pmf)
    assert zero["mode"] == "zero" and zero["expected"] == 0.0
    rate = 0.0225
    common = sim.solve_common_pi(rate, THETA, pmf)
    assert common["feasible"]
    assert float(sim.fire_probability(common["pi"], THETA, pmf)) == pytest.approx(rate, abs=1e-12)


def test_an_unattainable_target_is_reported_as_infeasible(pop):
    pmf = sim.k_pmf()
    top = sim.expected_delta_i(pop, np.full(len(pop.null_logit), np.inf), THETA, pmf)
    assert 0 < top < 1  # units with a non-divergent attributed query can never be corrected
    ok, no = sim.solve_delta_i(pop, top - 1e-6, THETA, pmf), sim.solve_delta_i(pop, top + 1e-6, THETA, pmf)
    assert ok["feasible"] and not no["feasible"] and no["maximum"] == pytest.approx(top)
    assert not sim.solve_loss(pop, 0.9, THETA, pmf)["feasible"]
    # with the availability mixture even π' = 1 fires only with the available references: a rate can be unattainable
    mixed = sim.k_pmf(0.3, mixture=True)  # P(k >= 3) = 0.343, P(k >= 1) = 0.973
    assert not sim.solve_common_pi(0.5, 3, mixed)["feasible"] and sim.solve_common_pi(0.5, 1, mixed)["feasible"]


def test_k_min_and_the_concentration_rates():
    assert sim.k_min(0.89, 150) == 4  # spec §14.3: ĉ ≈ 0.89 and n = 150 give K_min = 4
    assert sim.k_min(0.75, 150) == 4 and sim.k_min(0.7499, 150) == 5  # exactly integer: no rounding up
    for c in (0.5, 0.6, 0.89, 0.97):
        k = sim.k_min(c, 150)
        assert sim.lambda_k(c, k, 150) <= 1 + 1e-12 < sim.lambda_k(c, k - 1, 150)
    assert sim.lambda_k(0.89, 4, 150) == pytest.approx(0.02 * 150 / (4 * 0.89))


def test_zero_event_and_monotone_pvalues():
    assert sim.zero_events_pvalue(150) == pytest.approx(0.98 ** 150) and 0.0482 < 0.98 ** 150 < 0.0484
    assert sim.zero_event_analytics(150)["n_min_to_reject"] == 183  # spec §12: n >= 183
    assert sim.zero_events_pvalue(183) <= 0.025 < sim.zero_events_pvalue(182)
    e = np.arange(0, 8)
    mono = sim.mono_pvalue(e, 150)
    assert mono[0] == pytest.approx(0.98 ** 150) and np.all(np.diff(mono) > 0)  # coincides with U2 at e = 0
    assert mono[3] == pytest.approx(sum(math.comb(150, j) * 0.02 ** j * 0.98 ** (150 - j) for j in range(4)))
    assert np.all(sim.mono_pvalue(np.arange(0, 150), 150) > 0.025)  # n = 150 never rejects
    assert sim.mono_pvalue(0, 200) < 0.025 < sim.mono_pvalue(1, 200)


# ---------------------------------------------------------------------- the generator


def replicate_stats(prep, R, *, start=0):
    """Sums of the replicates' group statistics (no bootstrap): Σd_fa, Σunits, Σd_cs, Σn_qc over R replicates."""
    tot = np.zeros(4)
    for i in range(start, start + R):
        rep = sim.summarize(prep.pop, sim.draw_replicate(prep, sim.replicate_rng(prep.scenario.name, i)), prep.theta)
        s = rep.stats.sum(axis=0)
        tot += [s[0] - s[1], s[2], s[4] - s[3], s[5]]
    return tot[0] / tot[1], tot[2] / tot[3]


def test_exact_expectations_equal_monte_carlo_means(pop):
    """Δ_i and Δ_ii under the generator (u = v = 0, every reference available) have the exact expectations."""
    params = sim.Params(THETA, 0.7, 0.0, 0.0, 0.0, 0.004)
    pmf = sim.k_pmf()
    si = sim.solve_delta_i(pop, 0.15, THETA, pmf)["shift"]
    sl = sim.solve_loss(pop, 0.05, THETA, pmf)["shift"]
    prep = prepared(pop, params, n=40, i_shift=si, ii_shift=sl)
    d_i, d_ii = replicate_stats(prep, 2500)
    assert d_i == pytest.approx(0.15, abs=0.006) and d_ii == pytest.approx(-0.05, abs=0.002)


def test_the_k_flag_sets_the_expectation_the_generator_realizes_with_unavailable_references(pop):
    params = sim.Params(THETA, 0.7, 0.0, 0.25, 0.0, 0.004)
    shift = 0.7
    lg = pop.cov_logit + shift
    prep = prepared(pop, params, n=40, i_shift=None, ii_shift=shift)
    _, d_ii = replicate_stats(prep, 2500)
    mixed = -sim.expected_loss(pop, lg, THETA, sim.k_pmf(0.25, mixture=True))
    design = -sim.expected_loss(pop, lg, THETA, sim.k_pmf())
    assert d_ii == pytest.approx(mixed, abs=0.003) and mixed > design + 0.01  # design k = 3 overstates the firing


def null_prepared(pop, tpls, name, *, n=60, c_hat=None):
    params = sim.Params(THETA, c_hat or sim.coverage_hat(tpls), 0.0, 0.0, 0.0, None)
    plans = {p.name: p for p in sim.plan_scenarios(pop, params, sim.Settings(n=n, R_power=1, R_null=1, n_grid=()))}
    return plans, sim.prepare(pop, params, plans[name].scenario), params


def test_the_diffuse_and_concentrated_nulls_have_expected_ii_loss_of_002(pop, tpls):
    n = 60
    plans, _, params = null_prepared(pop, tpls, "null_ii_diffuse", n=n)
    names = [k for k in plans if k.startswith("null_ii")]
    kmin = sim.k_min(params.c_hat, n)
    assert names[0] == "null_ii_diffuse" and f"null_ii_concentrated_K{kmin}" in names
    assert all(plans[k].info["mu_ii_exact"] == pytest.approx(-0.02) for k in names)
    for k in names:
        sc = plans[k].scenario
        prep = sim.prepare(pop, params, sc)
        _, d_ii = replicate_stats(prep, 1000)
        assert d_ii == pytest.approx(-0.02, abs=0.002), k


def test_marginal_logit_solves_the_expectation_of_the_logistic_under_the_block_effect():
    from scipy.integrate import quad
    from scipy.special import expit

    assert sim.marginal_logit(0.3, 0.0) == pytest.approx(math.log(0.3 / 0.7))  # no block effect: the plain logit
    assert sim.marginal_logit(0.5, 0.9) == pytest.approx(0.0, abs=1e-9)  # symmetric around ½
    assert sim.marginal_logit(0.0, 0.5) == -math.inf and sim.marginal_logit(1.0, 0.5) == math.inf
    for pi, sigma in ((0.28, 0.2), (0.28, 0.8), (0.05, 1.0), (0.9, 0.5)):
        level = sim.marginal_logit(pi, sigma)
        mean = quad(lambda v: expit(level + sigma * v) * math.exp(-v * v / 2) / math.sqrt(2 * math.pi), -12, 12)[0]
        assert mean == pytest.approx(pi, abs=1e-9)
        assert (level < math.log(pi / (1 - pi))) == (pi < 0.5)  # the marginal sits on the side of ½ the logit does not


def test_the_marginal_null_keeps_the_probability_of_a_reference_reproducing_x1_under_the_block_effect(pop):
    """A covered Q_c query with π = 0.28 and σ_v = 0.8: the plain logit gives a larger marginal (the block effect
    pulls the logistic towards ½), `ii_marginal` removes it."""
    params = sim.Params(THETA, 0.7, 0.0, 0.0, 0.8, None)
    freq = {}
    for marginal in (False, True):
        prep = prepared(pop, params, n=30, i_shift=None, ii_mode="common", ii_pi=0.28, sigma_v=0.8,
                        ii_marginal=marginal)
        z = n = 0
        for i in range(500):
            draw = sim.draw_replicate(prep, sim.replicate_rng("marginal", i))
            z, n = z + draw.z_cov.sum(), n + draw.z_cov.size
        freq[marginal] = z / n
    assert freq[True] == pytest.approx(0.28, abs=0.012) and freq[False] > 0.28 + 0.012


def test_the_marginal_null_realizes_the_loss_of_002_that_the_plain_logit_overshoots(pop, tpls):
    """With a large block effect (σ_v = 0.8) the diffuse null of the literal reading realizes about 3 pp of loss, the
    marginal one 2 pp, within the Monte Carlo error that `realized` reports."""
    out = {}
    for marginal in (False, True):
        params = sim.Params(THETA, sim.coverage_hat(tpls), 0.0, 0.0, 0.8, None)
        st = sim.Settings(n=60, n_grid=(), R_power=1, R_null=1, null_marginal=marginal)
        plan = next(p for p in sim.plan_scenarios(pop, params, st) if p.name == "null_ii_diffuse")
        prep = sim.prepare(pop, params, plan.scenario)
        res = np.zeros((300, len(sim.COLUMNS)))
        for i in range(len(res)):
            s = sim.summarize(pop, sim.draw_replicate(prep, sim.replicate_rng("diffuse", i)), THETA).stats.sum(axis=0)
            res[i, sim.COL["d_cs"]], res[i, sim.COL["n_qc"]] = s[4] - s[3], s[5]
        r = sim.realized(res)
        out[marginal] = (r["delta_ii"] + 0.02) / r["delta_ii_se"]
    assert abs(out[True]) < 3.5 and out[False] < -5


def test_the_marginal_nulls_also_account_for_unavailable_references(pop, tpls):
    """With a quarter of the references unavailable and no block effect, the literal nulls (k = 3) fire less than λ;
    the marginal ones, solved over Bin(3, 0.75) available references, realize the loss of 0.02."""
    out = {}
    for marginal in (False, True):
        params = sim.Params(THETA, sim.coverage_hat(tpls), 0.0, 0.25, 0.0, None)
        st = sim.Settings(n=60, n_grid=(), R_power=1, R_null=1, null_marginal=marginal)
        for plan in (p for p in sim.plan_scenarios(pop, params, st) if p.name.startswith("null_ii")):
            prep = sim.prepare(pop, params, plan.scenario)
            res = np.zeros((300, len(sim.COLUMNS)))
            for i in range(len(res)):
                rep = sim.summarize(pop, sim.draw_replicate(prep, sim.replicate_rng(plan.name, i)), THETA)
                s = rep.stats.sum(axis=0)
                res[i, sim.COL["d_cs"]], res[i, sim.COL["n_qc"]] = s[4] - s[3], s[5]
            r = sim.realized(res)
            out[marginal, plan.name] = (r["delta_ii"] + 0.02) / r["delta_ii_se"]
    assert all(abs(z) < 3.5 for (m, _), z in out.items() if m)
    assert out[False, "null_ii_diffuse"] > 5  # less loss than the boundary


def test_plan_scenarios_pass_the_marginal_flag_to_the_nulls_only(pop):
    params = sim.Params(THETA, 0.7, 0.0, 0.0, 0.5, 0.004)
    on = {p.name: p for p in sim.plan_scenarios(pop, params, sim.Settings(n=60, n_grid=(), null_marginal=True))}
    off = {p.name: p for p in sim.plan_scenarios(pop, params, sim.Settings(n=60, n_grid=()))}
    for name, plan in on.items():
        is_null = plan.kind == "null" and name != "null_i"
        assert plan.scenario.ii_marginal == is_null and not off[name].scenario.ii_marginal
    diffuse = on["null_ii_diffuse"].scenario
    assert diffuse.ii_pi == off["null_ii_diffuse"].scenario.ii_pi  # the same target π, solved at a different logit
    on_logit = sim.prepare(pop, params, diffuse).lg_cov[0]
    off_logit = sim.prepare(pop, params, off["null_ii_diffuse"].scenario).lg_cov[0]
    assert on_logit < off_logit and on_logit == pytest.approx(sim.marginal_logit(diffuse.ii_pi, 0.5))


def test_the_null_grid_is_kmin_6_12_25_50_above_kmin(pop, tpls):
    plans, _, params = null_prepared(pop, tpls, "null_ii_diffuse", n=150)
    ks = sorted(p.info["K"] for p in plans.values() if p.scenario.ii_mode == "concentrated")
    kmin = sim.k_min(params.c_hat, 150)
    assert ks == sorted({kmin, *(k for k in (6, 12, 25, 50) if k >= kmin)}) and ks[0] == kmin
    diffuse = plans["null_ii_diffuse"]
    assert diffuse.info["rate"] == pytest.approx(0.02 / params.c_hat) and diffuse.R == 1
    # a group is vulnerable with probability K / n; elsewhere nothing fires in Q_c
    conc = plans[f"null_ii_concentrated_K{ks[-1]}"]
    assert sim.prepare(pop, params, conc.scenario).vulnerable == pytest.approx(ks[-1] / 150)


def test_the_i_null_gives_p_i_equal_to_one_in_every_replicate(pop, tpls):
    plans, prep, params = null_prepared(pop, tpls, "null_i", n=50)
    assert plans["null_i"].scenario.i_shift is None
    rows = sim.run_replicates(prep, 0, 12, 40)
    for p in sim.RESAMPLING:
        assert np.all(rows[:, sim.COL[f"{p}_p_i"]] == 1.0) and np.all(rows[:, sim.COL[f"{p}_identity_i"]] == 1.0)
    assert np.all(rows[:, sim.COL["d_fa"]] == 0)  # FA(L3) = FA(L2) in every unit: the policy never fires on them


def test_loss_zero_scenario_never_fires_in_q_c_and_the_u2_bound_cannot_reject(pop):
    params = sim.Params(THETA, 0.7, 0.0, 0.0, 0.0, 0.004)
    prep = prepared(pop, params, n=sim.N_MAIN, i_shift=0.5, ii_mode="zero")
    rows = sim.run_replicates(prep, 0, 6, 30)
    assert np.all(rows[:, sim.COL["d_cs"]] == 0) and np.all(rows[:, sim.COL["loss_groups"]] == 0)
    for p in sim.RESAMPLING:
        assert np.all(rows[:, sim.COL[f"{p}_zero_ii"]] == 1.0)
        want = 0.98 ** rows[:, sim.COL["n_ii"]]
        assert np.allclose(rows[:, sim.COL[f"{p}_p_ii"]], want) and np.all(want > 0.025)
    assert 0.0482 < 0.98 ** sim.N_MAIN < 0.0484


def draw_with_everything(pop, seed=5):
    params = sim.Params(THETA, 0.7, 0.2, 0.25, 0.0, None)
    prep = prepared(pop, params, n=30, i_shift=1.2, ii_shift=1.0, sigma_u=0.5, sigma_v=0.5)
    return prep, sim.draw_replicate(prep, np.random.Generator(np.random.PCG64(seed)))


def policy_units_of(pop: sim.Population, draw: sim.Draw) -> list[h2_batch.PolicyUnit]:
    """The batch's own PolicyUnit objects for the units of one drawn replicate (the reference implementation)."""
    out = []
    for j in range(len(draw.slot)):
        u = draw.uid[j]
        avail = [r for r in range(sim.K_REFS) if draw.avail[j, r]]

        def refs(z):
            return tuple("X1" if z[r] else "other" for r in avail)

        qs = []
        for i in range(draw.null_ptr[j], draw.null_ptr[j + 1]):
            div = pop.null_div[draw.null_q[i]]
            qs.append(h2_batch.PolicyQuery(True, False, True, False, False, "X1" if div else None,
                                           refs(draw.z_null[i])))
        if pop.has_null[u] and not qs:  # a null unit whose queries M does not attribute
            qs.append(h2_batch.PolicyQuery(True, False, False, False, False, None, refs([False] * 3)))
        if pop.failed[u]:
            qs.append(h2_batch.PolicyQuery(True, False, False, False, True, None, refs([False] * 3)))
        for i in range(draw.cov_ptr[j], draw.cov_ptr[j + 1]):
            qs.append(h2_batch.PolicyQuery(False, True, False, True, False, "X1", refs(draw.z_cov[i])))
        qs += [h2_batch.PolicyQuery(False, True, False, False, False, "X1", refs([False] * 3))] * int(
            pop.n_qc[u] - pop.n_cov[u])
        out.append(h2_batch.PolicyUnit("full_pipeline", f"s{draw.slot[j]:04d}", f"p{j}", ("ea", "eb"),
                                       tuple(f"r{r}" for r in avail), {}, tuple(qs)))
    return out


@pytest.mark.parametrize("theta", [1, 2, 3])
def test_vectorized_statistics_and_draw_tables_equal_the_batch_policy_units(pop, theta):
    """The deterministic stage against `h2_batch.PolicyUnit.stats` / `draw_table` / `unit_group_stats`, row order
    included, on replicates with unavailable references, unformed pairs and random effects."""
    for seed in (5, 6, 7):
        prep, draw = draw_with_everything(pop, seed)
        rep = sim.summarize(pop, draw, theta)
        want = h2_batch.unit_group_stats(policy_units_of(pop, draw), theta, draws=True)
        got = [g for g, c in zip(rep.groups(), rep.counts) if c]
        assert [g.group for g in got] == [g.group for g in want] and len(got) > 5
        for a, b in zip(got, want):
            assert a == b and a.excluded == b.excluded  # sums (draws are compared below: compare=False)
            assert len(a.draws) == len(b.draws)
            assert all(np.array_equal(x, y) for x, y in zip(a.draws, b.draws))


def test_the_identity_draw_of_every_table_reproduces_the_observed_l3_statistics(pop):
    prep, draw = draw_with_everything(pop, 9)
    rep = sim.summarize(pop, draw, THETA)
    sizes_seen = set()
    for g in range(rep.n):
        if not rep.counts[g]:
            continue
        fa3 = cs3 = 0
        for w, j in enumerate(np.flatnonzero(draw.slot == g)):
            k = int(draw.avail[j].sum())
            sizes_seen.add(int(rep.sizes[g, w]))
            assert rep.sizes[g, w] == max(k ** k, 1)
            identity = sum(i * k ** (k - 1 - i) for i in range(k))  # the draw (0, 1, ..., k - 1)
            fa3 += rep.tables[g, w, identity, 0]
            cs3 += rep.tables[g, w, identity, 1]
        assert (fa3, cs3) == (rep.stats[g, 1], rep.stats[g, 4])
    assert {1, 4, 27} <= sizes_seen  # all table sizes occur (unavailable references)


def test_generator_marginals_availability_blocks_and_unformed_pairs(pop):
    params = sim.Params(THETA, 0.7, 0.3, 0.25, 0.0, None)
    prep = prepared(pop, params, n=400, sigma_v=0.0)
    draw = sim.draw_replicate(prep, np.random.Generator(np.random.PCG64(1)))
    assert abs(draw.avail.mean() - 0.75) < 0.03
    n_present_units = np.mean([(pop.gunit[g] >= 0).sum() for g in range(pop.n_templates)]) * 400
    assert abs(len(draw.slot) / n_present_units - 0.7) < 0.05
    assert np.all(np.diff(draw.slot) >= 0)  # group-slot order


def test_a_block_effect_is_shared_by_every_group_of_a_replicate(pop):
    """v_b is drawn once per replicate: with a large σ_v the overall reproduction rate moves from replicate to
    replicate far more than the sampling noise of σ_v = 0 (unit-level block permutations leave the mean at the
    average of the five effects, whose standard deviation is σ_v / √5)."""
    params = sim.Params(THETA, 0.7, 0.0, 0.0, 0.0, None)

    def replicate_level_sd(sigma_v):
        prep = prepared(pop, params, n=300, i_shift=0.0, ii_shift=0.0, sigma_v=sigma_v)
        rng = np.random.Generator(np.random.PCG64(2))
        return float(np.std([sim.draw_replicate(prep, rng).z_cov.mean() for _ in range(40)]))

    assert replicate_level_sd(1.5) > 3 * replicate_level_sd(0.0)


# ---------------------------------------------------------------------- one replicate end to end, seeds, chunks


def test_replicates_are_deterministic_and_independent_of_how_they_are_chunked(pop):
    params = sim.Params(THETA, 0.7, 0.05, 0.05, 0.3, None)
    prep = prepared(pop, params, n=30, i_shift=1.0, ii_shift=0.5, sigma_v=0.3)
    whole = sim.run_replicates(prep, 0, 6, 40)
    assert np.array_equal(whole, sim.run_replicates(prep, 0, 6, 40), equal_nan=True)
    parts = np.vstack([sim.run_replicates(prep, 0, 2, 40), sim.run_replicates(prep, 2, 6, 40)])
    assert np.array_equal(whole, parts, equal_nan=True)  # what process boundaries would change: nothing
    other = sim.Prepared(prep.pop, sim.Scenario("other", n=30, i_shift=1.0, ii_shift=0.5, sigma_v=0.3), prep.theta,
                         prep.p_unformed, prep.q_unavailable, prep.lg_null, prep.lg_cov, prep.vulnerable)
    assert not np.array_equal(whole, sim.run_replicates(other, 0, 6, 40), equal_nan=True)  # one stream per scenario


def test_execute_matches_the_serial_replicates(pop):
    params = sim.Params(THETA, 0.7, 0.05, 0.05, 0.3, None)
    st = sim.Settings(n=24, n_grid=(), R_power=3, R_null=3, B=30)
    plans = [p for p in sim.plan_scenarios(pop, params, st) if p.name in ("planning", "null_i")]
    res = sim.execute(plans, pop, params, B=30, processes=1)
    for p in plans:
        want = sim.run_replicates(sim.prepare(pop, params, p.scenario), 0, p.R, 30, components=p.components)
        assert np.array_equal(res[p.name], want, equal_nan=True)


@settings(max_examples=40, deadline=None)
@given(seed=st.integers(0, 2 ** 31), theta=st.sampled_from([1, 2, 3]), n=st.integers(1, 25),
       unformed=st.sampled_from([0.0, 0.2, 0.7]), unavailable=st.sampled_from([0.0, 0.3, 0.8]),
       i_shift=st.sampled_from([None, -2.0, 0.0, 2.0]), ii_shift=st.sampled_from([-3.0, 0.0, 3.0]),
       sigma=st.sampled_from([0.0, 0.7]))
def test_property_summary_and_fast_engine_agree_with_the_reference_implementations(
        pop, seed, theta, n, unformed, unavailable, i_shift, ii_shift, sigma):
    """Whatever the availability, the pairs that do not form, the effects and the random effects: the deterministic
    stage equals the batch's `PolicyUnit` statistics and draw tables, and the fast tests equal `h2.h2_test`."""
    params = sim.Params(theta, 0.7, unformed, unavailable, 0.0, None)
    prep = prepared(pop, params, n=n, i_shift=i_shift, ii_shift=ii_shift, sigma_u=sigma, sigma_v=sigma)
    draw = sim.draw_replicate(prep, np.random.Generator(np.random.PCG64(seed)))
    rep = sim.summarize(pop, draw, theta)
    want = h2_batch.unit_group_stats(policy_units_of(pop, draw), theta, draws=True)
    got = [g for g, c in zip(rep.groups(), rep.counts) if c]
    assert [g.group for g in got] == [g.group for g in want]
    for a, b in zip(got, want):
        assert a == b and a.excluded == b.excluded and len(a.draws) == len(b.draws)
        assert all(np.array_equal(x, y) for x, y in zip(a.draws, b.draws))
    fast = sim.h2_test_fast(rep, 30, seed % 997 + 1)
    for p in sim.RESAMPLING:
        same_result(fast[p], h2.h2_test(rep.groups(), B=30, seed=seed % 997 + 1, resampling=p))


@pytest.mark.skipif(not hasattr(os, "sched_setaffinity"), reason="needs CPU affinity to stay on one core")
def test_worker_processes_give_the_same_results_as_a_serial_run(pop):
    """Replicate i of a scenario depends on (name, i) only. Two forked workers pinned to one core (the affinity is
    inherited), so that the test never uses more than a CPU."""
    params = sim.Params(THETA, 0.7, 0.05, 0.05, 0.3, None)
    st = sim.Settings(n=24, n_grid=(), R_power=20, R_null=5, B=30)  # 20 replicates: two chunks of 16 and 4
    plans = [p for p in sim.plan_scenarios(pop, params, st) if p.name in ("planning", "null_i")]
    serial = sim.execute(plans, pop, params, B=30, processes=1)
    cpus = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(cpus)})
    try:
        parallel = sim.execute(plans, pop, params, B=30, processes=2)
    finally:
        os.sched_setaffinity(0, cpus)
    assert set(parallel) == set(serial) == {"planning", "null_i"}
    for name in serial:
        assert np.array_equal(parallel[name], serial[name], equal_nan=True) and not np.isnan(serial[name][:, 0]).any()


def test_the_complete_test_is_h2_test_on_the_replicate_groups(pop):
    prep, draw = draw_with_everything(pop, 11)
    rep = sim.summarize(pop, draw, THETA)
    row = sim.run_tests(rep, 60, 123)
    r = h2.h2_test(rep.groups(), B=60, seed=123, resampling="B")
    assert row[sim.COL["B_p_i"]] == r.i.pvalue and row[sim.COL["B_p_ii"]] == r.ii.pvalue
    assert row[sim.COL["loss_groups"]] == r.loss_groups and row[sim.COL["n_ii"]] == r.ii.n_groups
    assert row[sim.COL["p_mono"]] == pytest.approx(binom.cdf(r.loss_groups, r.ii.n_groups, 0.02))


# ---------------------------------------------------------------------- reports


def fake_results(R=200, *, p_i=0.001, p_ii=0.01, est=(0.05, -0.005), lo_hi=((0.03, 0.07), (-0.01, 0.0)), med_shift=0.0,
                 sd=(0.01, 0.003), zero=0.0) -> np.ndarray:
    res = np.zeros((R, len(sim.COLUMNS)))
    for p in sim.RESAMPLING:
        for k, v in {"p_i": p_i, "p_ii": p_ii, "est_i": est[0], "est_ii": est[1], "lo_i": lo_hi[0][0],
                     "hi_i": lo_hi[0][1], "lo_ii": lo_hi[1][0], "hi_ii": lo_hi[1][1], "med_i": est[0] + med_shift,
                     "sd_i": sd[0], "med_ii": est[1] + med_shift, "sd_ii": sd[1]}.items():
            res[:, sim.COL[f"{p}_{k}"]] = v
    res[:, sim.COL["A_zero_ii"]] = zero
    res[:, sim.COL["n_i"]] = res[:, sim.COL["n_ii"]] = 150
    res[:, sim.COL["loss_groups"]] = 30
    res[:, sim.COL["p_mono"]] = binom.cdf(30, 150, 0.02)
    res[:, sim.COL["units"]], res[:, sim.COL["n_qc"]] = 400, 4000
    res[:, sim.COL["d_fa"]], res[:, sim.COL["d_cs"]] = 20, -20
    return res


def test_power_report_ci_coverage_width_and_shift():
    r = sim.power_report(fake_results(), 0.05, -0.005)
    assert r["power"]["A"] == {"i": 1.0, "ii": 1.0, "h2": 1.0, "ii_mono": 0.0, "h2_mono": 0.0}
    for p in "AB":
        assert r["ci"][p]["i"]["coverage"] == 1.0 and r["ci"][p]["i"]["width"] == pytest.approx(0.04)
        assert r["ci"][p]["ii"]["width"] == pytest.approx(0.01) and r["ci"][p]["i"]["shift_ok"]
    assert r["realized"] == {"delta_i": pytest.approx(0.05), "delta_ii": pytest.approx(-0.005),
                             "delta_i_se": 0.0, "delta_ii_se": 0.0}  # identical replicates: no Monte Carlo error
    res = fake_results(R=4)
    res[:, sim.COL["d_cs"]] = [-1, -2, -3, -4]
    res[:, sim.COL["n_qc"]] = 10
    realized = sim.realized(res)  # -10 / 40, residuals ±0.5 and ±1.5 over 4 replicates
    assert realized["delta_ii"] == pytest.approx(-0.25)
    assert realized["delta_ii_se"] == pytest.approx(math.sqrt((2 * 2.25 + 2 * 0.25) / 3 / 4) / 10)
    assert sim.power_report(fake_results(), 0.2, -0.005)["ci"]["A"]["i"]["coverage"] == 0.0  # true value outside
    edge = sim.power_report(fake_results(lo_hi=((0.05, 0.07), (-0.01, -0.005))), 0.05, -0.005)  # on the limits
    assert edge["ci"]["B"]["i"]["coverage"] == 1.0 and edge["ci"]["B"]["ii"]["coverage"] == 1.0
    # H2 needs both components: the larger p-value decides
    only_ii = sim.power_report(fake_results(p_i=0.5, p_ii=0.01), 0.05, -0.005)["power"]["A"]
    only_i = sim.power_report(fake_results(p_i=0.001, p_ii=0.5), 0.05, -0.005)["power"]["B"]
    assert (only_ii["i"], only_ii["ii"], only_ii["h2"]) == (0.0, 1.0, 0.0)
    assert (only_i["i"], only_i["ii"], only_i["h2"]) == (1.0, 0.0, 0.0)
    shifted = sim.power_report(fake_results(med_shift=0.002), 0.05, -0.005)  # ¼ sd: 0.0025 for (i), 0.00075 for (ii)
    assert shifted["ci"]["A"]["i"]["shift_ok"] and not shifted["ci"]["A"]["ii"]["shift_ok"]
    assert shifted["ci"]["A"]["i"]["shift"] == pytest.approx(0.002)
    # the bound is ¼ of the mean bootstrap sd, for (ii) 0.00075: no looser
    assert sim.power_report(fake_results(med_shift=0.0007), 0.05, -0.005)["ci"]["B"]["ii"]["shift_ok"]
    assert not sim.power_report(fake_results(med_shift=0.0008), 0.05, -0.005)["ci"]["B"]["ii"]["shift_ok"]
    assert not sim.power_report(fake_results(med_shift=-0.0008), 0.05, -0.005)["ci"]["A"]["ii"]["shift_ok"]


def test_zero_event_replicates_have_a_degenerate_ci_and_no_shift():
    res = fake_results(R=10, zero=1.0, lo_hi=((0.03, 0.07), (0.0, 0.0)), est=(0.05, 0.0))
    res[:, [sim.COL[f"{p}_{k}"] for p in "AB" for k in ("med_ii", "sd_ii")]] = np.nan
    r = sim.power_report(res, 0.05, -0.005)
    assert r["zero_event_branch"] == 1.0 and r["ci"]["A"]["ii"]["coverage"] == 0.0  # the CI [0, 0] misses -0.005
    assert r["zero_event_p"]["analytic"] == pytest.approx(0.98 ** 150)
    assert r["zero_event_p"]["simulated"] == pytest.approx(0.01)
    assert sim.power_report(fake_results(), 0.05, -0.005)["zero_event_p"] == {"simulated": None, "analytic": None}
    assert r["ci"]["A"]["ii"]["bootstrap_replicates"] == 0 and r["ci"]["A"]["ii"]["shift_ok"]


def test_type1_report_uses_clopper_pearson_and_the_mc_tolerance():
    assert sim.tolerance(10000) == pytest.approx(0.0281, abs=1e-4)  # spec §14.3: 0.0281 with R = 10000
    res = fake_results(R=1000, p_ii=1.0, p_i=1.0)
    res[:20, sim.COL["A_p_ii"]] = 0.01  # 2.0% rejections in (A), none in (B)
    res[:40, sim.COL["B_p_ii"]] = 0.01  # 4.0% in (B)
    t = sim.type1_report(res, -0.02)
    assert t["R"] == 1000 and t["tolerance"] == pytest.approx(0.025 + 1.96 * math.sqrt(0.025 * 0.975 / 1000))
    assert t["type1"]["A"]["k"] == 20 and t["type1"]["A"]["within"] and not t["type1"]["B"]["within"]
    a = t["type1"]["A"]
    assert a["cp_low"] == pytest.approx(beta.ppf(0.025, 20, 981)) and a["cp_high"] == pytest.approx(
        beta.ppf(0.975, 21, 980))
    assert a["cp_low"] < 0.02 < a["cp_high"]
    assert t["component"] == "ii" and t["type1"]["mono"]["k"] == 0 and "type1_i" not in t and "type1_h2" not in t
    # the null of (i) reports p_i: (A) rejects in 5 replicates here, and p_i is not 1 everywhere
    res_i = fake_results(R=1000, p_ii=0.001, p_i=1.0)
    only_i = sim.type1_report(res_i, -0.005, "i")
    assert only_i["component"] == "i" and set(only_i["type1"]) == {"A", "B"} and "zero_event_branch" not in only_i
    assert only_i["type1"]["A"]["k"] == 0 and only_i["type1"]["A"]["p_i_all_one"] and only_i["type1"]["A"]["within"]
    res_i[:5, sim.COL["A_p_i"]] = 0.02
    broken = sim.type1_report(res_i, -0.005, "i")
    assert broken["type1"]["A"]["k"] == 5 and not broken["type1"]["A"]["p_i_all_one"]


def planning_report(cov=(0.95, 0.95), shift_ok=True, power=(0.9, 0.9), proc=("A", "B")):
    return {"power": {p: {"i": power[0], "ii": power[1]} for p in proc},
            "ci": {p: {"i": {"coverage": cov[0], "shift_ok": shift_ok},
                       "ii": {"coverage": cov[1], "shift_ok": shift_ok}}
                   for p in proc}}


def null_report(a=0.02, b=0.02):
    return {"type1": {"A": {"within": a <= 0.0281}, "B": {"within": b <= 0.0281}}}


def test_resampling_choice_follows_the_section_12_criterion():
    nulls = {"n1": null_report(), "n2": null_report()}
    assert sim.choose_resampling(planning_report(), nulls)["chosen"] == "B"  # both acceptable: (B)
    low = planning_report()
    low["ci"]["B"] = planning_report(cov=(0.93, 0.95))["ci"]["B"]
    c = sim.choose_resampling(low, nulls)
    assert c["chosen"] == "A" and not c["acceptable"]["B"] and not c["conditions"]["B"]["coverage"]
    assert c["acceptable"]["A"] and c["conditions"]["A"] == {"coverage": True, "shift": True, "type1": True}
    shifted = planning_report(shift_ok=False)
    assert sim.choose_resampling(shifted, nulls)["chosen"] == "A"  # both fail: (B) failing means (A)
    bad_null = {"n1": null_report(b=0.04), "n2": null_report()}
    out = sim.choose_resampling(planning_report(), bad_null)
    assert out["chosen"] == "A" and out["acceptable"] == {"A": True, "B": False}
    assert sim.choose_resampling(None, nulls)["chosen"] == "A"


def test_recommendation_rule():
    nulls = {"n1": null_report()}
    ok = sim.recommend(planning_report(power=(0.85, 0.82)), None, nulls, "B")
    assert ok["classification"] == "confirmatória" and ok["power_ok"] and ok["type1_ok"]
    assert sim.recommend(planning_report(power=(0.80, 0.80)), None, nulls, "B")["classification"] == "confirmatória"
    assert sim.recommend(planning_report(power=(0.85, 0.79)), None, nulls, "B")["classification"] == "exploratória"
    assert sim.recommend(planning_report(power=(0.79, 0.99)), None, nulls, "A")["classification"] == "exploratória"
    assert sim.recommend(planning_report(), None, {"n1": null_report(b=0.05)}, "B")["classification"] == "exploratória"
    assert sim.recommend(None, None, nulls, "A")["classification"] == "exploratória"  # infeasible planning scenario
    loss0 = {"power": {"A": {"i": 0.95, "ii": 0.0}, "B": {"i": 0.95, "ii": 0.0}}}
    both = sim.recommend(planning_report(), loss0, nulls, "B")
    assert both["classification"] == "confirmatória" and both["loss_0"]["classification"] == "exploratória"


# ---------------------------------------------------------------------- the whole thing, tiny


def test_end_to_end_quick_run_on_synthetic_templates(tpls):
    params = toy_params(tpls, pair_unformed_rate=0.03, ref_unavailable_rate=0.02, sigma_v=0.2)
    st = sim.Settings(n=24, n_grid=(12, 36), R_power=4, R_null=6, B=40)
    doc = sim.run_all(tpls, params, st)
    assert doc["section"].endswith("§14") and doc["params"]["theta"] == THETA
    pop = sim.build_population(tpls)
    pmf = sim.k_pmf(params.ref_unavailable_rate)  # the templates' own prediction at s = 0, next to the observed
    assert doc["params"]["model_at_s0"] == {"delta_i": sim.expected_delta_i(pop, pop.null_logit, THETA, pmf),
                                            "loss": sim.expected_loss(pop, pop.cov_logit, THETA, pmf)}
    names = set(doc["power"])
    assert {"planning", "fa_0.03", "fa_0.02", "loss_0", "loss_0.010", "loss_0.015", "loss_devcal", "sigma_u_0.5",
            "sigma_u_1.0", "sigma_v_x2", "sigma_v_plus_0.5", "grid_n12", "grid_n36"} == names
    kmin = sim.k_min(params.c_hat, 24)
    assert {"null_i", "null_ii_diffuse", f"null_ii_concentrated_K{kmin}"} <= set(doc["nulls"])
    for name, e in doc["power"].items():
        assert e["feasible"] is False or e["R"] == 4
        if e["feasible"]:
            assert set(e["power"]) == {"A", "B"} and 0.0 <= e["power"]["B"]["h2"] <= 1.0
            assert set(e["ci"]["A"]) == {"i", "ii"} and e["mu"]["ii"] <= 0.0
    for name, e in doc["nulls"].items():
        assert e["R"] == 6 and e["component"] == ("i" if name == "null_i" else "ii")
        assert set(e["type1"]) == ({"A", "B"} if name == "null_i" else {"A", "B", "mono"})
    assert doc["nulls"]["null_i"]["type1"]["A"]["p_i_all_one"]  # (i) with Δ = 0: p_i = 1 in every replicate
    assert doc["settings"]["engine"] == "fast"
    assert doc["resampling"]["chosen"] in ("A", "B")
    assert doc["recommendation"]["classification"] in ("confirmatória", "exploratória")
    assert doc["analytic"]["n_min_to_reject"] == 183 and doc["timing"]["replicates"] > 50
    text = json.dumps(sim.jsonable(doc), sort_keys=True)  # valid JSON, no NaN
    assert "NaN" not in text and json.loads(text)["label"] == doc["label"]
    # the same call again gives the same numbers (timing aside)
    again = sim.run_all(tpls, params, st)
    assert sim.jsonable({k: v for k, v in again.items() if k != "timing"}) == sim.jsonable(
        {k: v for k, v in doc.items() if k != "timing"})


def test_the_scenarios_have_the_planned_effects_and_settings(pop):
    """§14.2-14.4: the planning scenario is Δ_i = 0.05 with a 0.5 pp loss; the sensitivities change one thing each."""
    params = sim.Params(THETA, 0.7, 0.01, 0.02, 0.3, 0.004)
    st = sim.Settings(n=60, n_grid=(100, 200), R_power=7, R_null=9)
    plans = {p.name: p for p in sim.plan_scenarios(pop, params, st)}
    effects = {"planning": (0.05, 0.005), "fa_0.03": (0.03, 0.005), "fa_0.02": (0.02, 0.005), "loss_0": (0.05, 0.0),
               "loss_0.010": (0.05, 0.010), "loss_0.015": (0.05, 0.015), "loss_devcal": (0.05, 0.004),
               "sigma_u_0.5": (0.05, 0.005), "sigma_u_1.0": (0.05, 0.005), "sigma_v_x2": (0.05, 0.005),
               "sigma_v_plus_0.5": (0.05, 0.005), "grid_n100": (0.05, 0.005), "grid_n200": (0.05, 0.005)}
    for name, (d_i, loss) in effects.items():
        plan = plans[name]
        assert plan.R == 7 and plan.components == ("i", "ii") and plan.scenario is not None
        assert (plan.mu_i, plan.mu_ii) == (pytest.approx(d_i), pytest.approx(-loss, abs=1e-12)), name
    assert [plans[k].scenario.sigma_u for k in ("planning", "sigma_u_0.5", "sigma_u_1.0")] == [0.0, 0.5, 1.0]
    assert [plans[k].scenario.sigma_v for k in ("planning", "sigma_v_x2", "sigma_v_plus_0.5")] == [0.3, 0.6, 0.8]
    assert [plans[k].scenario.n for k in ("planning", "grid_n100", "grid_n200")] == [60, 100, 200]
    assert plans["loss_0"].scenario.ii_mode == "zero" and plans["planning"].scenario.ii_mode == "shift"
    assert plans["grid_n200"].kind == "grid" and plans["planning"].kind == "power"
    nulls = {k: p for k, p in plans.items() if p.kind == "null"}
    kmin = sim.k_min(0.7, 60)
    assert set(nulls) == {"null_i", "null_ii_diffuse", *(f"null_ii_concentrated_K{k}" for k in {kmin, 6, 12, 25, 50})}
    assert all(p.R == 9 for p in nulls.values()) and nulls["null_i"].components == ("i",)
    assert all(p.components == ("ii",) for k, p in nulls.items() if k != "null_i")
    assert nulls["null_i"].scenario.i_shift is None  # π' = 0: the policy never corrects a null query
    assert nulls["null_ii_diffuse"].scenario.ii_mode == "common"
    assert nulls[f"null_ii_concentrated_K{kmin}"].scenario.K == kmin
    assert all(p.mu_ii == pytest.approx(-0.02) for k, p in nulls.items() if k != "null_i")


def test_the_fast_and_the_plain_engine_give_the_same_report(tpls):
    """The nulls test only their own component in both engines' reports; every number of the report is equal."""
    params = toy_params(tpls, pair_unformed_rate=0.03, ref_unavailable_rate=0.02, sigma_v=0.2)
    st = sim.Settings(n=18, n_grid=(12,), R_power=3, R_null=4, B=30)
    fast, plain = sim.run_all(tpls, params, st), sim.run_all(tpls, params, replace(st, engine="h2"))

    def strip(doc):
        return sim.jsonable({k: ({**v, "engine": None} if k == "settings" else v) for k, v in doc.items()
                             if k != "timing"})

    assert fast["settings"]["engine"] == "fast" and plain["settings"]["engine"] == "h2"
    assert strip(fast) == strip(plain)


def test_an_infeasible_planning_scenario_gives_power_zero_and_an_exploratory_recommendation():
    """Attributed null queries without observed divergence cannot be corrected: Δ_i = 0.05 is out of reach."""
    units = tuple(sim.UnitTemplate(p, True, False, 5, (False, False), (0.5, 0.5), (0.3, 0.3, 0.3, 0.3))
                  for p in sim.PROFILES)
    tpls = [sim.GroupTemplate("cal", f"g{i}", units) for i in range(4)]
    params = toy_params(tpls)
    doc = sim.run_all(tpls, params, sim.Settings(n=12, n_grid=(), R_power=2, R_null=3, B=30))
    planning = doc["power"]["planning"]
    assert planning["feasible"] is False and planning["power"]["A"]["i"] == 0.0 and planning["power"]["B"]["h2"] == 0.0
    assert planning["power"]["A"]["ii"] is None  # (ii) is not simulated in an infeasible scenario
    assert doc["recommendation"]["classification"] == "exploratória" and doc["recommendation"]["power_i"] == 0.0
    assert planning["effects"]["i"]["maximum"] == 0.0


def test_quick_settings_and_json_cleaning():
    assert sim.QUICK.R_power < 100 and sim.QUICK.R_null < 100 and sim.QUICK.B < 500
    assert sim.jsonable({"a": np.float64("nan"), "b": (np.int64(3), np.bool_(True)), "c": float("inf")}) == {
        "a": None, "b": [3, True], "c": None}


# ---------------------------------------------------------------------- templates and parameters from scored rows


def row(cid, qid, *, method="m", view="L2-R", group="g1", profile="commercial", family="N", stratum="Q_v",
        state="explicacao_verificada", outcome="errado", null_qualified=True, condition="full_pipeline") -> Row:
    cell = {"Q_c": "identificado", "Q_v": "variabilidade", "Q_u": "inalterado"}[stratum]
    return Row(method, view, "R-A", 16, None, cid, group, profile, condition, family, "x", True, null_qualified, qid,
               cell, stratum, state, outcome, outcome)


def facts(cid, group, profile, states):
    layer = {"unit": {"condition": "full_pipeline", "group": group, "profile": profile}}
    return h2_batch.ContrastFacts(cid, layer, states)


def synthetic_scored(preset="cal", theta=None, partition=None) -> h2_batch.Scored:
    partition = partition or preset
    spec = h2_batch.BatchSpec(Path("/nonexistent"), partition, "syn", preset, theta, ("g1",), {})
    sc = h2_batch.Scored(spec)
    arm = ("m", "L2-R") if preset == "cal" else (f"mv{theta}", "L2-R")
    kw = dict(method=arm[0], view=arm[1])
    sc.rows = [
        # unit (g1, commercial): a null contrast with an attributed divergent query, an unchanged one, a Q_c pair
        row("n1", "a", **kw), row("n1", "b", stratum="Q_u", state="ausencia_de_mudanca", outcome="correto_sustentado",
                                 **kw),
        row("f1", "a", family="F", stratum="Q_c", state="explicacao_verificada", outcome="correto_sustentado",
            null_qualified=None, **kw),
        row("f1", "b", family="F", stratum="Q_c", state="orcamento_esgotado", outcome="abstencao_desnecessaria",
            null_qualified=None, **kw),
        # unit (g1, open_weights): a null contrast with a failed query, and a Q_c query
        row("n2", "a", profile="open_weights", state="falha_de_execucao", outcome="falha", **kw),
        row("f2", "a", profile="open_weights", family="F", stratum="Q_c", state="explicacao_verificada",
            outcome="correto_sustentado", null_qualified=None, **kw),
        # an ACM-isolated row is outside the region
        row("c1", "a", profile="acm_isolated", condition="acm_isolated", **kw),
    ]
    sc.contrasts = {
        "n1": facts("n1", "g1", "commercial", {"a": ("absent", "present"), "b": ("absent", "absent")}),
        "f1": facts("f1", "g1", "commercial", {"a": ("absent", "present"), "b": ("present", "absent")}),
        "n2": facts("n2", "g1", "open_weights", {"a": ("absent", "present")}),
        "f2": facts("f2", "g1", "open_weights", {"a": ("present", "absent")}),
        "c1": h2_batch.ContrastFacts("c1", {"unit": {"condition": "acm_isolated", "group": "g1", "profile": None}},
                                     {"a": ("absent", "present")}),
    }
    ref = lambda c, b: [c, "ok", b]  # noqa: E731
    sc.units = {
        ("full_pipeline", "g1", "commercial"): {"condition": "full_pipeline", "formed": True, "draw": {
            "references": [ref("c1", 0), ref("c2", 1), ref("c3", 2)], "pair": [ref("e1", 3), ref("e2", 4)]}},
        ("full_pipeline", "g1", "open_weights"): {"condition": "full_pipeline", "formed": False, "draw": {
            "references": [ref("o1", 0), ["o2", "failed", 1], ref("o3", 2)], "pair": [ref("e3", 3), ref("e4", 4)]}},
        ("acm_isolated", "g1", "acm_isolated"): {"condition": "acm_isolated", "formed": False, "draw": {
            "references": [ref("i1", 0)], "pair": []}},
    }
    return sc


STATES6 = {
    "n1": {"a": {"p1": "present", "p2": "present", "p3": "absent", "p4": "absent", "p5": "unavailable",
                 "p6": "present"}},
    "f1": {"a": {"p1": "present", "p2": "absent", "p3": "absent", "p4": "absent", "p5": "absent", "p6": "absent"},
           "b": {"p1": "absent", "p2": "absent", "p3": "absent", "p4": "absent", "p5": "absent", "p6": "absent"}},
    "n2": {"a": {"p1": "present", "p2": "absent"}},
    "f2": {"a": {"p1": "absent", "p2": "absent", "p3": "present"}},
}


def test_templates_from_scored_rows_and_jeffreys_pi():
    sc = synthetic_scored()
    (g,) = sim.templates([sc], STATES6, 2)
    assert (g.partition, g.group) == ("cal", "g1") and [u.profile for u in g.units] == ["commercial", "open_weights"]
    com, ow = g.units
    assert com.has_null and not com.failed and com.n_qc == 2
    assert com.null_divergent == (True,) and com.null_pi == (pytest.approx((3 + 0.5) / (5 + 1)),)  # 3 of 5 available
    assert com.covered_pi == (pytest.approx((1 + 0.5) / (6 + 1)),)  # one Q_c query covered (the other is not)
    assert ow.has_null and ow.failed and ow.n_qc == 1  # the failed null query takes the unit out of (i)
    assert ow.null_divergent == () and ow.covered_pi == (pytest.approx((2 + 0.5) / (3 + 1)),)  # x1 = absent: 2 of 3
    assert sim.coverage_hat([g]) == pytest.approx(2 / 3)
    pop = sim.build_population([g])
    assert pop.n_units == 2 and list(pop.gunit[0]) == [0, 1, -1] and list(pop.n_cov) == [1, 1]


def test_template_errors_missing_states_and_the_dev_arm():
    sc = synthetic_scored()
    with pytest.raises(KeyError, match="no pilot reference states"):
        sim.templates([sc], {k: v for k, v in STATES6.items() if k != "f2"}, 2)
    dev = synthetic_scored("dev", theta=2)
    assert sim.l2_arm(dev, 2) == Arm("mv2", "L2-R") and sim.l2_arm(sc, 2) == Arm("m", "L2-R")
    with pytest.raises(ValueError, match="ran θ = 2, not 3"):
        sim.l2_arm(dev, 3)
    (g,) = sim.templates([dev], STATES6, 2)
    assert g.partition == "dev" and len(g.units) == 2
    both = sim.templates([sc, synthetic_scored("dev", theta=2)], STATES6, 2)
    assert [(t.partition, t.group) for t in both] == [("cal", "g1"), ("dev", "g1")]  # the same id in two partitions


def test_observed_rates_and_loss_from_scored_rows():
    sc = synthetic_scored()
    rates = sim.observed_rates([sc])
    assert rates["units"] == 2 and rates["pair_unformed"] == 1 and rates["pair_unformed_rate"] == 0.5
    assert rates["references_drawn"] == 6 and rates["references_unavailable"] == 1
    assert rates["reference_unavailable_rate"] == pytest.approx(1 / 6)
    sc.units[("full_pipeline", "g1", "commercial_t0")] = {"condition": "full_pipeline", "formed": True, "draw": {
        "references": [["t1", "ok", 0], ["t2", "ok", 1], ["t3", "ok", 2]], "pair": [["t4", "ok", 3], ["t5", "ok", 4]]}}
    more = sim.observed_rates([sc])  # three pipeline units, one pair not formed, one of nine references unavailable
    assert (more["units"], more["pair_unformed"]) == (3, 1) and more["pair_unformed_rate"] == pytest.approx(1 / 3)
    assert more["reference_unavailable_rate"] == pytest.approx(1 / 9)
    del sc.units[("full_pipeline", "g1", "commercial_t0")]
    # observed loss: of the three Q_c queries, one is covered in L2 and lost in L3
    rows = list(sc.rows)
    for r in sc.rows:
        if r.condition == "full_pipeline":
            lost = (r.cid, r.qid) == ("f1", "a")
            rows.append(replace(r, method="mv2", view="L3-R", **(
                {"state": "compativel_com_variabilidade", "outcome": "errado"} if lost else {})))
    sc.rows = rows
    assert sim.observed_loss([sc], 2) == pytest.approx(1 / 3)


def test_observed_delta_i_counts_the_corrected_units_of_the_executed_batches():
    sc = synthetic_scored()
    rows = list(sc.rows)
    for r in sc.rows:
        if r.condition == "full_pipeline":  # the policy turns the one null query into variability
            fired = (r.cid, r.qid) == ("n1", "a")
            rows.append(replace(r, method="mv2", view="L3-R", **(
                {"state": "compativel_com_variabilidade", "outcome": "correto_sustentado"} if fired else {})))
    sc.rows = rows
    # (fa2, fa3, units, cs2, cs3, n_qc): the open-weights unit is out of (i) (a null query failed), its Q_c query stays
    assert sim.observed_sums([sc], 2) == (1, 0, 1, 2, 2, 3)
    assert sim.observed_delta_i([sc], 2) == 1.0 and sim.observed_loss([sc], 2) == 0.0
    both = sim.observed_sums([sc, sc], 2)  # pooled over batches
    assert both == (2, 0, 2, 4, 4, 6) and sim.observed_delta_i([sc, sc], 2) == 1.0


def test_sigma_v_is_the_excess_of_the_block_variance_over_the_binomial_variance():
    sc = synthetic_scored()
    blocks = {f"p{i}": i - 1 for i in range(1, 7)}
    out = sim.estimate_sigma_v([sc], STATES6, blocks, 2)
    n = np.array(out["trials_per_block"], dtype=float)
    # the divergent null and Q_c queries are n1/a, f1/a, f1/b, n2/a, f2/a (n1/b has no divergence)
    assert out["blocks"] == 6 and n.sum() == sum(
        s != "unavailable" for c, q in (("n1", "a"), ("f1", "a"), ("f1", "b"), ("n2", "a"), ("f2", "a"))
        for s in STATES6[c][q].values())
    s = np.array(out["fraction_per_block"]) * n
    p_block = (s + 0.5) / (n + 1)
    logit = np.log(p_block / (1 - p_block))
    p_bar = s.sum() / n.sum()
    want = max(0.0, np.var(logit, ddof=1) - np.mean(1 / (n * p_bar * (1 - p_bar))))
    assert out["sigma_v"] == pytest.approx(math.sqrt(want)) and out["variance_binomial"] > 0
    assert sim.estimate_sigma_v([sc], STATES6, {k: 0 for k in blocks}, 2)["sigma_v"] == 0.0  # one block: undefined


def test_sigma_v_is_floored_at_zero_when_blocks_do_not_differ():
    """Two Q_c queries with complementary reference patterns: every block has one hit in two trials."""
    sc = synthetic_scored()
    sc.rows = [r for r in sc.rows if r.cid == "f1"]
    sc.contrasts = {"f1": facts("f1", "g1", "commercial", {"a": ("absent", "present"), "b": ("absent", "present")})}
    odd = {f"p{i}": "present" if i % 2 else "absent" for i in range(1, 7)}
    even = {k: "absent" if v == "present" else "present" for k, v in odd.items()}
    out = sim.estimate_sigma_v([sc], {"f1": {"a": odd, "b": even}}, {f"p{i}": i - 1 for i in range(1, 7)}, 2)
    assert out["variance_observed"] == pytest.approx(0.0, abs=1e-12) and out["sigma_v"] == 0.0


# ---------------------------------------------------------------------- the fast engine is h2.h2_test


def same_result(a: h2.H2Result, b: h2.H2Result) -> None:
    assert (a.loss_groups, a.i.branch, a.ii.branch, a.i.n_groups, a.ii.n_groups) == (
        b.loss_groups, b.i.branch, b.ii.branch, b.i.n_groups, b.ii.n_groups)
    for x, y in ((a.i, b.i), (a.ii, b.ii)):
        assert (x.estimate, x.ci, x.pvalue) == (y.estimate, y.ci, y.pvalue)
        assert np.array_equal(x.replicates, y.replicates)


@pytest.mark.parametrize("variant", ["effects", "zero_loss", "i_null", "few_groups"])
def test_the_fast_engine_equals_h2_test_bit_for_bit(pop, variant):
    """Same draws, same arithmetic: p-values, CIs, estimates, branches and bootstrap replicates are equal, with
    unequal group subsets for (i) and (ii), unavailable references (tables of 1, 4 and 27 rows) and every branch."""
    params = sim.Params(THETA, 0.7, 0.15, 0.25, 0.0, None)
    kw = dict(n=sim.N_MAIN, i_shift=1.0, ii_shift=0.8, sigma_u=0.3, sigma_v=0.3)
    if variant == "zero_loss":
        kw |= dict(ii_mode="zero")
    elif variant == "i_null":
        kw |= dict(i_shift=None)
    elif variant == "few_groups":
        kw |= dict(n=3, ii_shift=-1.0)
    prep = prepared(pop, params, **kw)
    seen = set()
    for i in range(6):
        rng = sim.replicate_rng("fast-vs-h2", i)
        rep = sim.summarize(pop, sim.draw_replicate(prep, rng), THETA)
        fast = sim.h2_test_fast(rep, 150, 1000 + i)
        for proc in sim.RESAMPLING:
            want = h2.h2_test(rep.groups(), B=150, seed=1000 + i, resampling=proc)
            same_result(fast[proc], want)
            seen |= {want.i.branch, want.ii.branch}
        assert (rep.stats[:, 2] > 0).sum() != (rep.stats[:, 5] > 0).sum() or variant == "few_groups"
    assert {"zero_loss": {"zero_events"}, "i_null": {"identity", "bootstrap"}}.get(variant, {"bootstrap"}) <= seen


def test_the_engines_give_the_same_row_and_a_skipped_component_is_only_a_placeholder(pop):
    params = sim.Params(THETA, 0.7, 0.1, 0.1, 0.2, None)
    prep = prepared(pop, params, n=40, i_shift=1.0, ii_shift=0.8, sigma_v=0.2)
    rep = sim.summarize(pop, sim.draw_replicate(prep, sim.replicate_rng("rows", 0)), THETA)
    fast, slow = sim.run_tests(rep, 80, 7), sim.run_tests(rep, 80, 7, engine="h2")
    assert np.array_equal(fast, slow, equal_nan=True)
    only_ii = sim.run_tests(rep, 80, 7, components=("ii",))
    for p in sim.RESAMPLING:
        assert only_ii[sim.COL[f"{p}_p_ii"]] == fast[sim.COL[f"{p}_p_ii"]] and only_ii[sim.COL[f"{p}_p_i"]] == 1.0
    with pytest.raises(ValueError, match="unknown engine"):
        sim.run_tests(rep, 10, 1, engine="slow")
