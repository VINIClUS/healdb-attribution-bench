"""H2 estimands and inference (docs/campanha/spec_h2.md §§9-12) on synthetic rows with known answers."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from test_campaign_contrasts import HIER, MED, A, B, ents, l2, unit_and_draw

from habench.campaign import contrasts as cc
from habench.eval import h2
from habench.eval.h2 import Arm, GroupStats, Row
from habench.eval.score import OUTCOMES, Output, score_query
from habench.eval.stats import paired_cluster_bootstrap
from habench.oracle.contrast import make_contrast
from habench.oracle.hybrids import Hybrids
from habench.oracle.truth import CellSpec
from habench.pipeline.catalog import V1
from habench.types import OutputState

EXAMPLES = json.loads((Path(__file__).parent / "data" / "h2_examples.json").read_text(encoding="utf-8"))

L2, L3 = Arm("m", "L2-R"), Arm("mv2", "L3-R")


def row(arm: Arm, *, cid="c1", qid="q1", group="g1", profile="commercial", family="F", stratum="Q_c",
        state="explicacao_verificada", outcome="correto_sustentado", null_qualified=None) -> Row:
    cell = {"Q_c": "identificado", "Q_v": "variabilidade", "Q_u": "inalterado", "Q_misto": "misto"}[stratum]
    return Row(arm.method, arm.view, arm.capability, arm.budget, arm.k, cid, group, profile, "full_pipeline",
               family, "x", True, null_qualified, qid, cell, stratum, state, outcome, outcome)


def test_stratum_assignment():
    assert h2.stratum("identificado", "F", True) == "Q_c"
    assert h2.stratum("identificado", "X", False) == "Q_c_other"  # X(i)
    assert h2.stratum("identificado", "I", True) == "Q_c_other"
    assert h2.stratum("variabilidade", "N", True) == "Q_v"
    assert h2.stratum("misto", "F", True) == "Q_misto"
    assert h2.stratum("inalterado", "N", True) == "Q_u"


def test_unit_indicator_and_coverage_by_group():
    rows = [
        # unit (g1, commercial): an FA on a Q_v query in L2, fixed by L3
        row(L2, cid="n1", qid="a", family="N", stratum="Q_v", null_qualified=True, outcome="errado"),
        row(L3, cid="n1", qid="a", family="N", stratum="Q_v", null_qualified=True,
            state="compativel_com_variabilidade"),
        # unit (g1, open_weights): FA in both arms
        row(L2, cid="n2", qid="a", profile="open_weights", family="N", stratum="Q_v", null_qualified=True),
        row(L3, cid="n2", qid="a", profile="open_weights", family="N", stratum="Q_v", null_qualified=True),
        # a non-qualified N never counts
        row(L2, cid="n3", qid="a", profile="open_weights", family="N", stratum="Q_v", null_qualified=False),
        row(L3, cid="n3", qid="a", profile="open_weights", family="N", stratum="Q_v", null_qualified=False),
        # Q_c of g1: two covered in L2, one lost in L3
        row(L2, cid="f1", qid="a"), row(L3, cid="f1", qid="a"),
        row(L2, cid="f1", qid="b"), row(L3, cid="f1", qid="b", state="compativel_com_variabilidade",
                                        outcome="errado"),
    ]
    stats = h2.group_stats(h2.pair_rows(rows, L2, L3))
    assert stats == [GroupStats("g1", fa2=2, fa3=1, units=2, cs2=2, cs3=1, n_qc=2)]
    assert stats[0].loss
    assert h2.delta_i(stats) == pytest.approx(0.5)
    assert h2.delta_ii(stats) == pytest.approx(-0.5)


def test_a_failed_null_query_leaves_its_unit_out_of_i():
    """A `falha` in L3 is never read as "no false attribution": the unit leaves (i) and is counted."""
    rows = [row(L2, cid="n1", qid="a", family="N", stratum="Q_v", null_qualified=True),
            row(L3, cid="n1", qid="a", family="N", stratum="Q_v", null_qualified=True, state="falha_de_execucao",
                outcome="falha"),
            row(L2, cid="n2", qid="a", profile="open_weights", family="N", stratum="Q_v", null_qualified=True),
            row(L3, cid="n2", qid="a", profile="open_weights", family="N", stratum="Q_v", null_qualified=True)]
    (g,) = h2.group_stats(h2.pair_rows(rows, L2, L3))
    assert (g.units, g.fa2, g.fa3, g.excluded) == (1, 1, 1, 1)
    assert h2.delta_i([g]) == 0.0


def test_unpaired_queries_are_refused():
    with pytest.raises(ValueError):
        h2.pair_rows([row(L2)], L2, L3)


def groups(n: int, *, fa2=1, fa3=1, cs2=10, cs3=10, n_qc=10, units=3) -> list[GroupStats]:
    return [GroupStats(f"g{i:03d}", fa2, fa3, units, cs2, cs3, n_qc) for i in range(n)]


def test_zero_loss_events_use_the_exact_u2_bound():
    r = h2.h2_test(groups(150), B=200)
    assert r.ii.branch == "zero_events" and r.loss_groups == 0
    assert r.ii.pvalue == pytest.approx(0.98 ** 150) and r.ii.pvalue > 0.025
    assert r.i.branch == "identity" and r.i.pvalue == 1.0  # Δ_i ≡ 0: identity, never a rejection
    assert r.p_h2 == 1.0


def test_superiority_and_noninferiority_reject_with_clear_effects():
    gs = groups(100, fa2=1, fa3=0, units=1)  # every null unit fixed
    gs = [GroupStats(g.group, g.fa2, g.fa3, g.units, 10, 10 if i % 10 else 9, 10) for i, g in enumerate(gs)]
    r = h2.h2_test(gs, B=400)
    assert r.i.estimate == pytest.approx(1.0) and r.i.pvalue == pytest.approx(1 / 401)
    assert r.ii.branch == "bootstrap" and r.loss_groups == 10
    assert r.ii.estimate == pytest.approx(-0.01) and r.ii.pvalue < 0.025
    assert r.p_h2 == max(r.i.pvalue, r.ii.pvalue)


def test_large_loss_is_not_noninferior():
    gs = [GroupStats(f"g{i}", 0, 0, 0, 10, 5 if i % 2 else 10, 10) for i in range(60)]
    r = h2.h2_test(gs, B=400)
    assert r.ii.estimate == pytest.approx(-0.25) and r.ii.pvalue > 0.5
    assert r.i.branch == "empty" and r.i.pvalue == 1.0


def test_group_dependence_duplicated_groups_narrow_nothing_spuriously():
    """Resampling is by group: duplicating every query inside its group leaves the estimate and the CI unchanged."""
    base = [GroupStats(f"g{i}", i % 2, 0, 1, 10, 10 - (i % 3), 10) for i in range(40)]
    dup = [GroupStats(g.group, g.fa2 * 2, g.fa3 * 2, g.units * 2, g.cs2 * 2, g.cs3 * 2, g.n_qc * 2) for g in base]
    a, b = h2.h2_test(base, B=300), h2.h2_test(dup, B=300)
    assert a.i.estimate == pytest.approx(b.i.estimate) and a.ii.estimate == pytest.approx(b.ii.estimate)
    assert a.i.ci == pytest.approx(b.i.ci) and a.ii.ci == pytest.approx(b.ii.ci)


def test_procedure_a_draws_the_stats_module_bootstrap():
    gs = [GroupStats(f"g{i}", i % 2, 0, 1, 10, 9 - (i % 4 == 0), 10) for i in range(30)]
    got = h2.h2_test(gs, B=100, seed=7)
    assert np.array_equal(got.i.replicates, paired_cluster_bootstrap(gs, h2.delta_i, B=100, seed=7).replicates)
    assert np.array_equal(got.ii.replicates, paired_cluster_bootstrap(gs, h2.delta_ii, B=100, seed=7).replicates)


def test_procedure_b_with_constant_draws_is_procedure_a():
    gs = [GroupStats(f"g{i}", 1, i % 2, 1, 10, 9 + i % 2, 10,
                     draws=(np.array([[i % 2, 4]] * 27), np.array([[0, 5 + i % 2]] * 4))) for i in range(40)]
    a = h2.resample(gs, B=300, seed=3, procedure="A")
    b = h2.resample(gs, B=300, seed=3, procedure="B")
    assert np.array_equal(a, b)


def test_procedure_b_redraws_the_references_inside_each_unit():
    """A null unit where M attributes and one of three references reproduces x1: with θ = 1 the policy fires on the
    observed references, and misses with probability (2/3)^3 = 8/27 when they are redrawn with replacement."""
    table = np.array([[int(not any(sel_hits)), 0] for sel_hits in
                      ((a == 0, b == 0, c == 0) for a in range(3) for b in range(3) for c in range(3))])
    assert table[:, 0].sum() == 8
    gs = [GroupStats(f"g{i}", 1, 0, 1, 0, 0, 0, draws=(table,)) for i in range(200)]
    b = h2.resample(gs, B=400, seed=5, procedure="B")
    assert np.all(h2.resample(gs, B=400, seed=5, procedure="A")[:, 1] == 0)
    assert b[:, 1].mean() / 200 == pytest.approx(8 / 27, abs=0.01)
    with pytest.raises(ValueError):
        h2.resample(gs, B=10, seed=5, procedure="C")
    with pytest.raises(ValueError):
        h2.resample([GroupStats("g", 1, 0, 1, 0, 0, 0, draws=(np.zeros((0, 2)),))], B=10, seed=5, procedure="B")


# ---------------------------------------------------------------------- campaign scoring (EX-H2-01..11)


@pytest.fixture(scope="module")
def campaign():
    """Real campaign truths holding every cell the examples need: V1 -> V1 plus ρ puts E11 in `variabilidade` and C61
    in `inalterado`; ent_thr 0.60 -> 0.55 plus ρ puts E11 in `misto` and R50 in `identificado`."""
    build = cc.build_unit(*unit_and_draw(A, B, (A, B, l2(ents(0.62)))), HIER)
    base = next(cs for cs in build.scenarios if cs.scenario.subfamily == cc.N_CAMPAIGN)
    by_cell = {}
    for name, x1 in (("N", V1), ("F", V1.with_(ent_thr=0.55))):
        c = make_contrast(f"ex{name}", "gtoy", [MED], "who", V1, x1, patches=[build.rho])
        keys = cc.campaign_keys(Hybrids(c, build.evidence_a, HIER), build.rho)
        queries = tuple((f"q{name}{k.code[:3]}", k) for k in keys)
        sc = replace(base.scenario, contrast=c, family=name, queries=queries, inclusion={q: 1.0 for q, _ in queries})
        truth, layer = cc.campaign_truth(replace(base, scenario=sc), build, HIER)
        for qid, cells in layer["cells"].items():
            by_cell.setdefault(cells["L2-R|R-A"], (truth, layer, qid))
    assert {cc.VARIABILIDADE, cc.MISTO, "identificado", "inalterado"} <= by_cell.keys()
    return build.rho.factor, by_cell


@pytest.mark.parametrize("ex", EXAMPLES["scoring"], ids=lambda e: e["id"])
def test_scoring_examples(campaign, ex):
    rho, by_cell = campaign
    truth, layer, qid = by_cell[ex["cell"]]
    families = [[[rho if f == "RHO" else f for f in S] for S in F] for F in ex["families"]]
    out = Output.of(ex["state"], families)
    cell, outcome, sens = h2.score_campaign(truth, layer, qid, out, "L2-R", "R-A", budget=16)
    assert (cell, outcome) == (ex["cell"], ex["outcome"])
    if cell == cc.MISTO:  # the pre-declared sensitivity scores `misto` by the oracle cell
        assert sens == score_query(truth, qid, out, CellSpec.of("L2-R", "R-A"), budget=16).outcome != "excluido"
    else:
        assert sens == outcome


def test_variability_table_is_total():
    assert h2.VARIABILITY_TABLE.keys() == {s.value for s in OutputState}
    assert set(h2.VARIABILITY_TABLE.values()) <= set(OUTCOMES)
    assert {h2.VARIABILITY_TABLE[s] for s in h2.ATTRIBUTIONS} == {"errado"}


def test_policy_examples_point_at_existing_tests():
    root = Path(__file__).parent.parent
    for ex in EXAMPLES["policy"]:
        path, name = ex["test"].split("::")
        assert f"def {name}(" in (root / path).read_text(encoding="utf-8"), ex["id"]


def test_campaign_cell_must_match_the_oracle_cell(campaign):
    truth, layer, qid = campaign[1]["identificado"]
    tampered = {**layer, "cells": {**layer["cells"], qid: {**layer["cells"][qid], "L2-R|R-A": "ambiguo"}}}
    with pytest.raises(ValueError, match="differs from the oracle cell"):
        h2.score_campaign(truth, tampered, qid, Output.of("ausencia_de_mudanca"), "L2-R", "R-A", budget=16)
