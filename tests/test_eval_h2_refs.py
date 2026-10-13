"""c0 states on the pilot references and the θ re-draw sweep (docs/campanha/spec_h2.md §13) on the toy campaign batch:
runner → truth → views → isolated runs (tests/test_runner_campaign.py) → offline states and policy."""

import dataclasses
import json
import math
import random

import numpy as np
import pytest
from test_campaign_contrasts import HIER
from test_runner_campaign import GROUP, toy_units

from habench.campaign.h2_matrix import THETAS
from habench.campaign.realizations import ACM_ISOLATED, FAILED, PIPELINE, REFERENCE
from habench.eval import h2_batch, h2_calibrate, h2_refs, h2_sim
from habench.runner import campaign as rc
from habench.types import SealedError


@pytest.fixture(scope="module")
def toy(tmp_path_factory):
    """One pipeline unit (3 references, the pair differing at level 2) and the ACM-isolated control, run as a cal
    batch; the pilot units are all three toy units."""
    data = tmp_path_factory.mktemp("h2refs")
    units = toy_units()
    batch = rc.CampaignBatch("cal", "toy", data, HIER, "cal", texts=lambda med: "texto de origem em português")
    batch.run([units[0], units[2]], shard=(0, 1), groups=[GROUP])
    sc = h2_batch.score_batch(h2_batch.batch_spec(data, "cal", "toy"))
    assert sc.checks.ok
    return sc, units


@pytest.fixture(scope="module")
def states(toy):
    sc, units = toy
    return h2_refs.pilot_reference_states(sc, units, HIER)


def references_of(units, key):
    (u,) = [u for u in units if h2_refs.unit_key(u) == key]
    return {r.call_id for r in u.realizations if r.role == REFERENCE and r.available}


def test_every_pilot_reference_has_a_state_and_the_drawn_ones_match_the_layer(toy, states):
    sc, units = toy
    assert set(states) == set(sc.contrasts) and len(states) > 10
    conditions = set()
    mixed = 0
    for cid, per_query in states.items():
        facts = sc.contrasts[cid]
        conditions.add(facts.unit[0])
        assert set(per_query) == set(facts.layer["cells"])  # the eligible queries
        refs = references_of(units, facts.unit)
        assert len(refs) == 3
        for qid, st in per_query.items():
            assert set(st) == refs
            assert all(st[c] == facts.layer["reference_states"][qid][c] for c in facts.layer["valid_references"])
            mixed += len(set(st.values())) > 1
    assert conditions == {PIPELINE, ACM_ISOLATED} and mixed > 0  # the toy references disagree on some query


def test_conditions_restrict_the_contrasts(toy, states):
    sc, units = toy
    only = h2_refs.pilot_reference_states(sc, units, HIER, conditions=(PIPELINE,))
    assert set(only) == {c for c, f in sc.contrasts.items() if f.unit[0] == PIPELINE} < set(states)
    assert all(only[c] == states[c] for c in only)


def test_a_state_that_differs_from_the_campaign_layer_is_refused(toy):
    sc, units = toy
    cid = next(c for c, f in sorted(sc.contrasts.items()) if f.unit[0] == PIPELINE and f.layer["reference_states"])
    layer = sc.contrasts[cid].layer
    qid = next(iter(layer["reference_states"]))
    call = layer["valid_references"][0]
    flipped = "absent" if layer["reference_states"][qid][call] == "present" else "present"
    tampered = {**layer, "reference_states": {**layer["reference_states"],
                                                qid: {**layer["reference_states"][qid], call: flipped}}}
    bad = dataclasses.replace(sc, contrasts={**sc.contrasts, cid: dataclasses.replace(sc.contrasts[cid],
                                                                                      layer=tampered)})
    with pytest.raises(ValueError, match="differ from the campaign layer"):
        h2_refs.pilot_reference_states(bad, units, HIER, conditions=(PIPELINE,))


def test_eligible_queries_that_differ_from_the_campaign_cells_are_refused(toy):
    sc, units = toy
    cid = next(c for c, f in sorted(sc.contrasts.items()) if f.unit[0] == PIPELINE and len(f.layer["cells"]) > 1)
    layer = sc.contrasts[cid].layer
    fewer = {**layer, "cells": dict(list(layer["cells"].items())[1:])}
    bad = dataclasses.replace(sc, contrasts={**sc.contrasts, cid: dataclasses.replace(sc.contrasts[cid], layer=fewer)})
    with pytest.raises(ValueError, match="eligible queries of the truth and the campaign cells differ"):
        h2_refs.pilot_reference_states(bad, units, HIER, conditions=(PIPELINE,))


def test_missing_pilot_unit_and_sealed_partition_are_refused(toy):
    sc, units = toy
    with pytest.raises(KeyError, match="no pilot unit"):
        h2_refs.pilot_reference_states(sc, [u for u in units if u.condition != PIPELINE], HIER)
    test_units = [dataclasses.replace(u, partition="test") for u in units]
    with pytest.raises(SealedError):
        h2_refs.pilot_reference_states(sc, test_units, HIER)
    other = [dataclasses.replace(u, partition="dev") for u in units]
    with pytest.raises(ValueError, match="pilot unit in dev"):
        h2_refs.pilot_reference_states(sc, other, HIER)


def with_failed_reference(sc, units):
    """The units with one more reference realization on the pipeline unit of the batch: a failed one."""
    (pipeline,) = [u for u in units if u.condition == PIPELINE
                   and h2_refs.unit_key(u) in {f.unit for f in sc.contrasts.values()}]
    ref = next(r for r in pipeline.realizations if r.role == REFERENCE)
    failed = dataclasses.replace(ref, call_id="commr-failed", status=FAILED, uuid=None, level2=None)
    return [dataclasses.replace(u, realizations=(*u.realizations, failed)) if u is pipeline else u for u in units]


def test_unavailable_references_are_left_out_of_the_states_and_the_blocks(toy, states):
    sc, units = toy
    extended = with_failed_reference(sc, units)
    assert h2_refs.pilot_reference_states(sc, extended, HIER) == states
    blocks = h2_refs.reference_blocks(extended)
    assert "commr-failed" not in blocks and blocks == h2_refs.reference_blocks(units)


def test_cache_round_trip_keeps_the_states_and_the_pilot_blocks(toy, states, tmp_path):
    _, units = toy
    blocks = h2_refs.reference_blocks(units)
    assert blocks and set(blocks.values()) == {0, 1, 2}  # the toy references are repetitions 0, 1, 2: blocks 0, 1, 2
    assert all(b == int(call[-1]) for call, b in blocks.items())  # call ids "commr0", "openr1", ...
    path = tmp_path / "sub" / "states6.json"
    h2_refs.save_states(path, states, blocks)
    assert h2_refs.load_states(path) == (states, blocks)
    path.write_text('{"version": 99, "states": {}, "blocks": {}}')
    with pytest.raises(ValueError, match="cache version"):
        h2_refs.load_states(path)


def test_fired_outcome_follows_the_campaign_scoring_table():
    assert h2_refs.fired_outcome("variabilidade") == ("correto_sustentado", "correto_sustentado")
    assert h2_refs.fired_outcome("misto") == ("excluido", "errado")
    assert h2_refs.fired_outcome("identificado") == ("errado", "errado")
    assert h2_refs.fired_outcome("ambiguo") == ("errado", "errado")
    assert h2_refs.fired_outcome("incompleta") == ("errado", "errado")
    assert h2_refs.fired_outcome("indeterminado") == ("excluido", "excluido")
    assert h2_refs.fired_outcome("inalterado") == ("nao_comprometido", "nao_comprometido")


# ---------------------------------------------------------------------- the θ sweep with re-drawn references


def test_redraw_with_the_batch_own_references_reproduces_the_executed_sweep(toy, states):
    sc, _ = toy
    own_rows = h2_refs.own_draw_rows(sc, states)
    assert h2_calibrate.select(own_rows, B=200, seed=7) == h2_calibrate.select(sc.rows, B=200, seed=7)
    # every executed mvθ@L3-R row of the region is reproduced, state, outcome and stratum
    for t in THETAS:
        executed = {(r.cid, r.qid): (r.state, r.outcome, r.stratum) for r in sc.rows
                    if h2_calibrate.in_region(r, f"mv{t}", "L3-R")}
        offline = {(r.cid, r.qid): (r.state, r.outcome, r.stratum) for r in own_rows
                   if r.method == f"mv{t}"}
        assert executed and offline == executed
    res = h2_refs.redraw_sweep(sc, states, n_draws=4, seed=3, B=200)
    own = res["own"]
    assert own["reproduces_executed"] is True and own["row_mismatches"] == 0 and own["compared"] > 0
    assert own["theta"] == own["executed_theta"] and own["thetas_executed"] == list(THETAS)
    # three references per toy unit: every re-draw is the batch's own draw
    assert res["distribution"][str(own["theta"])] == 4 and sum(res["distribution"].values()) == 4
    assert res["units_not_redrawn"] == res["units_with_policy_queries"] > 0
    assert sc.counts["executions_missing"] == 0


def test_a_missing_execution_is_reported_as_a_mismatch_not_raised(toy, states):
    sc, _ = toy
    # in the toy only θ = 1 fires (the pair is (B, A): one reference of three reproduces x1)
    dropped = {(r.cid, r.qid) for r in sc.rows if h2_calibrate.in_region(r, "mv1", "L3-R")
               and r.state == "compativel_com_variabilidade"}
    assert dropped
    rows = [dataclasses.replace(r, state="falha_de_execucao", outcome="falha")
            if (h2_calibrate.in_region(r, "mv1", "L3-R") and (r.cid, r.qid) in dropped) else r for r in sc.rows]
    res = h2_refs.redraw_sweep(dataclasses.replace(sc, rows=rows), states, n_draws=1, seed=1, B=100)
    assert res["own"]["row_mismatches"] == len(dropped) and res["own"]["reproduces_executed"] is False
    # an executed row that is not there at all differs from the offline row too
    absent = [r for r in sc.rows if not (h2_calibrate.in_region(r, "mv1", "L3-R") and (r.cid, r.qid) in dropped)]
    res = h2_refs.redraw_sweep(dataclasses.replace(sc, rows=absent), states, n_draws=1, seed=1, B=100)
    assert res["own"]["row_mismatches"] == len(dropped) and res["own"]["compared"] == res_compared(sc) - len(dropped)


def res_compared(sc):
    return sum(1 for r in sc.rows for t in THETAS if h2_calibrate.in_region(r, f"mv{t}", "L3-R"))


def with_extra_references(states, sc):
    """Three more pilot references per unit: one reproducing x1 on every query, one reproducing x0, one reproducing
    x1 again (so a unit has six references and the draws differ)."""
    out = {}
    for cid, per_query in states.items():
        out[cid] = {}
        for qid, st in per_query.items():
            x0, x1 = sc.contrasts[cid].states[qid]
            out[cid][qid] = {**st, "xtra-0": x1, "xtra-1": x0, "xtra-2": x1}
    return out


def test_offline_policy_with_picked_references_matches_the_batch_policy(toy, states):
    sc, _ = toy
    six = with_extra_references(states, sc)
    plan = h2_refs._plan(sc, six)
    assert all(len(c) == 6 for c in plan.refs.values())
    rng = random.Random(11)
    fired_total = 0
    for _ in range(20):
        picks = {u: sorted(rng.sample(range(len(c)), 3)) for u, c in plan.refs.items()}
        for t in THETAS:
            l3 = plan.l3(t, picks)
            for row_m, row_3 in zip(plan.base, l3):
                f = sc.contrasts[row_m.cid]
                x0, x1 = f.states[row_m.qid]
                refs = [six[row_m.cid][row_m.qid][plan.refs[f.unit][j]] for j in picks.get(f.unit, [])]
                want = h2_batch.offline_policy(x0, x1, refs, t)
                fired = want is not None and want[0]
                fired_total += fired
                assert (row_3.state == "compativel_com_variabilidade") == fired or (
                    want is None and row_3.state == row_m.state)
                assert (row_3.method, row_3.view) == (f"mv{t}", "L3-R")
                if not fired:
                    assert (row_3.state, row_3.outcome) == (row_m.state, row_m.outcome)
    assert fired_total > 0


def test_a_new_draw_is_three_distinct_references_per_unit_and_depends_on_the_seed_and_the_draw(toy, states):
    sc, _ = toy
    plan = h2_refs._plan(sc, with_extra_references(states, sc))
    seen = set()
    for d in range(12):
        picks = h2_refs.new_picks(plan, 5, d)
        assert set(picks) == set(plan.refs) and picks == h2_refs.new_picks(plan, 5, d)
        for u, idx in picks.items():
            assert len(idx) == 3 == len(set(idx)) and idx == sorted(idx) and set(idx) <= set(range(6))
            seen.add((u, tuple(idx)))
    assert len({idx for _, idx in seen}) > 3  # the subsets vary over the draws
    assert any(h2_refs.new_picks(plan, 5, 0) != h2_refs.new_picks(plan, 6, 0) for _ in range(1))
    plain = h2_refs._plan(sc, states)  # three references per unit: nothing to draw
    assert all(idx == [0, 1, 2] for idx in h2_refs.new_picks(plain, 5, 0).values())


def test_the_distribution_counts_the_theta_that_select_chooses_in_each_draw(toy, states):
    sc, _ = toy
    six = with_extra_references(states, sc)
    plan = h2_refs._plan(sc, six)
    want = {t: 0 for t in THETAS}
    for d in range(8):
        picks = h2_refs.new_picks(plan, 17, d)
        rows = [*plan.base, *(r for t in THETAS for r in plan.l3(t, picks))]
        want[h2_calibrate.select(rows, B=20, seed=h2_refs.DEFAULT_SEED)["value"]] += 1
    res = h2_refs.redraw_sweep(sc, six, n_draws=8, seed=17, B=100)
    assert res["distribution"] == {str(t): n for t, n in want.items()} and sum(want.values()) == 8
    assert res["fraction"] == {str(t): n / 8 for t, n in want.items()}


def test_redraw_distribution_is_seeded_and_counts_every_draw(toy, states):
    sc, _ = toy
    six = with_extra_references(states, sc)
    a = h2_refs.redraw_sweep(sc, six, n_draws=6, seed=21, B=100)
    b = h2_refs.redraw_sweep(sc, six, n_draws=6, seed=21, B=100)
    assert a == b
    assert sum(a["distribution"].values()) == 6 and a["units_not_redrawn"] == 0 and a["references_per_unit"] == 3
    assert abs(sum(a["fraction"].values()) - 1.0) < 1e-12
    assert set(a["per_theta"]) == {"1", "2", "3"}
    assert a["own"]["reproduces_executed"] is True  # the batch's own references are among the six
    # a smaller set of candidate thetas is accepted; the batch has no executed sweep to reproduce for a missing arm
    only = h2_refs.redraw_sweep(sc, six, theta_values=(3,), n_draws=2, seed=1, B=100)
    assert only["distribution"] == {"3": 2} and only["own"]["theta"] == 3


# ---------------------------------------------------------------------- the precision simulation on a scored batch


def test_templates_and_parameters_come_from_the_scored_rows_and_the_six_reference_states(toy, states):
    """The toy unit: three attributed null queries on which one reference of three reproduces x1 (π = 1.5/4), and four
    Q_c queries, two covered by M, on which no reference does (π = 0.5/4); three pilot blocks."""
    sc, units = toy
    tpls = h2_sim.templates([sc], states, 1)
    assert [h2_sim.templates([sc], states, t) for t in THETAS] == [tpls] * 3  # a cal batch's L2 arm is m: no θ
    (g,) = tpls
    (u,) = g.units
    assert (g.partition, g.group, u.profile) == ("cal", GROUP, "commercial")
    assert (u.has_null, u.failed, u.n_qc) == (True, False, 4)
    assert u.null_divergent == (True,) * 3 and u.null_pi == (0.375,) * 3 and u.covered_pi == (0.125,) * 2
    blocks = h2_refs.reference_blocks(units)
    params = h2_sim.estimate_params([sc], states, blocks, tpls, 1)
    assert (params.c_hat, params.pair_unformed_rate, params.ref_unavailable_rate) == (0.5, 0.0, 0.0)
    assert params.observed_loss == 0.0  # the toy policy never takes a covered Q_c query away
    assert params.detail["observed_delta_i"] == 1.0  # and at θ = 1 it corrects the unit's false attribution
    # σ_v by hand: 21 trials in three blocks (7 each; 3, 0 and 0 with x1's state), Jeffreys-smoothed block logits
    logit = np.log(np.array([3.5, 0.5, 0.5]) / np.array([4.5, 7.5, 7.5]))
    binomial = 1.0 / (7 * (3 / 21) * (18 / 21))
    assert params.sigma_v == pytest.approx(math.sqrt(np.var(logit, ddof=1) - binomial))
    assert params.detail["sigma_v"]["trials_per_block"] == [7, 7, 7]


def test_the_simulation_runs_end_to_end_on_the_toy_templates(toy, states):
    sc, units = toy
    tpls = h2_sim.templates([sc], states, 1)
    params = h2_sim.estimate_params([sc], states, h2_refs.reference_blocks(units), tpls, 1)
    st = h2_sim.Settings(n=12, n_grid=(6,), R_power=3, R_null=4, B=40)
    doc = h2_sim.run_all(tpls, params, st)
    planning = doc["power"]["planning"]
    # E[Δ_i] and the loss are solved on the one toy unit: P(fire) = 1 - (1 - π)^3 at θ = 1
    assert planning["feasible"] and planning["effects"]["i"]["expected"] == pytest.approx(0.05)
    assert planning["effects"]["loss"]["expected"] == pytest.approx(0.005)
    assert planning["mu"] == {"i": pytest.approx(0.05), "ii": pytest.approx(-0.005)}
    assert set(doc["nulls"]) >= {"null_i", "null_ii_diffuse", "null_ii_concentrated_K1"}
    assert doc["nulls"]["null_i"]["type1"]["A"]["p_i_all_one"] and doc["resampling"]["chosen"] in ("A", "B")
    assert doc["recommendation"]["classification"] == "exploratória"  # seeded: power(ii) 0 over the 3 replicates
    assert json.loads(json.dumps(h2_sim.jsonable(doc)))["params"]["theta"] == 1
