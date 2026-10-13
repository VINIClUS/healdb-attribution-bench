"""Batch-level pieces of the H2 analysis (docs/campanha/spec_h2.md §§10-15) on synthetic records with known answers.
The whole chain (runner → views → isolated runs → this analysis) is exercised in tests/test_runner_campaign.py."""

import json

import numpy as np
import pytest

from habench.campaign.h2_matrix import CampaignCell
from habench.eval import h2_batch as hb
from habench.eval.h2 import GroupStats, Row
from habench.eval.stats import clopper_pearson_upper
from habench.methods.mv import INSUFFICIENT

V = "explicacao_verificada"


def test_mv_tail_splits_the_notes_mv_appends():
    notes = ("hidden:x", "refs=3", "reproduz_x1=2", "theta=2", f"m_estado={V}")
    assert hb._mv_tail(notes) == (["hidden:x"], {"refs": "3", "reproduz_x1": "2", "theta": "2", "m_estado": V})
    m, tail = hb._mv_tail((*notes, INSUFFICIENT))
    assert m == ["hidden:x"] and tail[INSUFFICIENT] == "1"
    assert hb._mv_tail(("a", "b")) == (["a", "b"], None)


@pytest.mark.parametrize("x0,x1,refs,theta,want", [
    ("absent", "present", ("present", "present", "absent"), 2, (True, 3, 2)),  # EX-H2-12
    ("absent", "present", ("present", "absent", "absent"), 2, (False, 3, 1)),  # EX-H2-13
    ("absent", "present", ("present",), 2, (False, 1, 1)),  # EX-H2-14: fewer references than θ
    ("absent", "present", ("present", "unavailable"), 2, (False, 1, 1)),  # EX-H2-15: never counts
    ("present", "present", ("absent",), 1, None),  # EX-H2-16: no divergence
    ("unavailable", "present", ("present",), 1, None),  # unavailable pair state
    ("absent", "present", (), 1, (False, 0, 0)),  # EX-H2-17 at the state level: no references
])
def test_offline_policy(x0, x1, refs, theta, want):
    assert hb.offline_policy(x0, x1, refs, theta) == want


def unit(group="g1", *, queries, refs=("ra", "rb", "rc"), pair=("ea", "eb"), blocks=None):
    blocks = blocks or {"ra": 0, "rb": 1, "rc": 2, "ea": 7, "eb": 8}
    return hb.PolicyUnit("full_pipeline", group, "commercial", pair, refs, blocks, tuple(queries))


def test_policy_unit_statistics_and_reference_draws():
    noise = hb.PolicyQuery(null=True, qc=False, attributed=True, covered=False, failed=False, x1="present",
                           refs=("present", "absent", "absent"))
    deliberate = hb.PolicyQuery(null=False, qc=True, attributed=True, covered=True, failed=False, x1="present",
                                refs=("present", "present", "absent"))
    u = unit(queries=[noise, deliberate])
    assert u.stats(1) == (1, 0, 1, 1, 0, 1, 0)  # θ = 1 fires on both: the FA is fixed, the coverage is lost
    assert u.stats(2) == (1, 1, 1, 1, 0, 1, 0)
    assert u.stats(3) == (1, 1, 1, 1, 1, 1, 0)
    t = u.draw_table(1)
    assert t.shape == (27, 2) and t[:, 0].sum() == 8  # (2/3)^3: no draw of the one reproducing reference
    assert u.stats(1, sel=()) == (1, 1, 1, 1, 1, 1, 0)  # no reference: the policy never fires
    failed = hb.PolicyQuery(True, False, False, False, True, None, ("absent", "absent", "absent"))
    assert unit(queries=[noise, deliberate, failed]).stats(1) == (0, 0, 0, 1, 0, 1, 1)  # out of (i), counted


def test_leave_one_block_out():
    q = hb.PolicyQuery(True, False, True, False, False, "present", ("present", "absent", "absent"))
    a = unit("g1", queries=[q])
    b = unit("g2", queries=[q], blocks={"ra": 7, "rb": 1, "rc": 2, "ea": 0, "eb": 8})
    out = hb.leave_one_block_out([a, b], 1)
    # block 0: g2's pair is in it (g2 drops) and g1 loses its only reference with x1's state (the policy stops firing)
    assert out["0"] == {"delta_i": 0.0, "delta_ii": 0.0, "units_dropped": 1, "references_dropped": 1}
    # block 1: both keep a reference with x1's state
    assert out["1"] == {"delta_i": pytest.approx(1.0), "delta_ii": 0.0, "units_dropped": 0, "references_dropped": 2}
    assert out["7"] == {"delta_i": 0.0, "delta_ii": 0.0, "units_dropped": 1, "references_dropped": 1}


# ---------------------------------------------------------------------- the checks of spec §15


def explanation(state, families=(), notes=()):
    return {"state": state, "families": [list(map(list, F)) for F in families], "certificates": [], "reason": "",
            "confidence": None, "notes": list(notes)}


@pytest.fixture()
def truth_dir(tmp_path):
    for vid, h in (("v2", "ev:aaaaaaaa"), ("v3", "ev:bbbbbbbb"), ("v4", "ev:cccccccc"), ("v5", "ev:dddddddd")):
        (tmp_path / "views").mkdir(exist_ok=True)
        (tmp_path / "views" / f"{vid}.json").write_text(json.dumps({"handles": [[h, "patch:rlz"]]}))
    (tmp_path / "campaign_views").mkdir()
    for vid, labels in (("v3", [["r1", "ra"], ["r2", "rb"], ["r3", "rc"]]), ("v4", [["r1", "rc"]]), ("v5", [])):
        (tmp_path / "campaign_views" / f"{vid}.json").write_text(json.dumps({"labels": labels}))
    return tmp_path


LAYER = {"reference_states": {"q1": {"ra": "present", "rb": "present", "rc": "absent"}}}
STATES = {"q1": ("absent", "present")}
M_OUT = explanation(V, [[["ev:aaaaaaaa"]]], ["hidden:ev:aaaaaaaa"])


def mv_tail(theta, m_state=V, refs=3, m=2):
    return [f"refs={refs}", f"reproduz_x1={m}", f"theta={theta}", f"m_estado={m_state}"]


def records(**over):
    recs = {
        CampaignCell("L2-R", "R-A", 16, "m"): {"vid": "v2", "explanations": {"q1": M_OUT}},
        CampaignCell("L2-R", "R-A", 16, "mv2"): {"vid": "v2", "explanations": {"q1": M_OUT}},
        CampaignCell("L3-R", "R-A", 16, "mv2"): {"vid": "v3", "explanations": {"q1": explanation(
            "compativel_com_variabilidade", notes=["hidden:ev:bbbbbbbb", *mv_tail(2)])}},
        CampaignCell("L3-R", "R-A", 16, "mv3"): {"vid": "v3", "explanations": {"q1": explanation(
            V, [[["ev:bbbbbbbb"]]], ["hidden:ev:bbbbbbbb", *mv_tail(3)])}},
        CampaignCell("L3-R", "R-A", 16, "mv2", 1): {"vid": "v4", "explanations": {"q1": explanation(
            V, [[["ev:cccccccc"]]], ["hidden:ev:cccccccc", *mv_tail(2, refs=1, m=0), INSUFFICIENT])}},
        # k = 0: no reference in the view, so MV is M without notes (EX-H2-17)
        CampaignCell("L3-R", "R-A", 16, "mv2", 0): {"vid": "v5", "explanations": {"q1": explanation(
            V, [[["ev:dddddddd"]]], ["hidden:ev:dddddddd"])}},
    }
    return recs | over


def test_consistent_records_pass_every_check(truth_dir):
    checks = hb.Checks()
    hb.check_contrast(checks, "c1", LAYER, STATES, records(), truth_dir)
    assert checks.ok, checks.to_json()
    assert checks.compared == {"mv_l2_equals_m_l2": 1, "offline_policy": 4, "m_part_of_mv_l3": 4}


@pytest.mark.parametrize("cell,rec,check", [
    (CampaignCell("L2-R", "R-A", 16, "mv2"), {"vid": "v2", "explanations": {"q1": explanation("ausencia_de_mudanca")}},
     "mv_l2_equals_m_l2"),
    (CampaignCell("L3-R", "R-A", 16, "mv3"), {"vid": "v3", "explanations": {"q1": explanation(
        "compativel_com_variabilidade", notes=["hidden:ev:bbbbbbbb", *mv_tail(3)])}}, "offline_policy"),
    (CampaignCell("L3-R", "R-A", 16, "mv2"), {"vid": "v3", "explanations": {"q1": explanation(
        "compativel_com_variabilidade", notes=["hidden:ev:bbbbbbbb", *mv_tail(2, "alternativas")])}},
     "m_part_of_mv_l3"),
    (CampaignCell("L3-R", "R-A", 16, "mv3"), {"vid": "v3", "explanations": {"q1": explanation(
        V, [[["ev:bbbbbbbb"], ["x"]]], ["hidden:ev:bbbbbbbb", *mv_tail(3)])}}, "m_part_of_mv_l3"),
    (CampaignCell("L3-R", "R-A", 16, "mv2", 0), {"vid": "v5", "explanations": {"q1": explanation(
        V, [[["ev:dddddddd"]]], ["hidden:ev:dddddddd", *mv_tail(2, refs=0, m=0), INSUFFICIENT])}}, "offline_policy"),
])
def test_each_check_catches_its_mismatch(truth_dir, cell, rec, check):
    checks = hb.Checks()
    hb.check_contrast(checks, "c1", LAYER, STATES, records(**{}) | {cell: rec}, truth_dir)
    assert set(checks.n_mismatches) == {check}


# ---------------------------------------------------------------------- ratio metrics


def row(group, stratum, state, outcome, *, family="F", cid="c1", null_qualified=None):
    cell = {"Q_c": "identificado", "Q_v": "variabilidade", "Q_u": "inalterado"}[stratum]
    return Row("m", "L2-R", "R-A", 16, None, cid, group, "commercial", "full_pipeline", family, "x", True,
               null_qualified, "q", cell, stratum, state, outcome, outcome)


def test_ratio_metrics_by_group():
    rows = [row("g1", "Q_c", V, "correto_sustentado"), row("g1", "Q_c", V, "errado"),
            row("g2", "Q_v", "compativel_com_variabilidade", "correto_sustentado", family="N", cid="n1",
                null_qualified=True),
            row("g2", "Q_u", "alternativas", "errado", family="N", cid="n1", null_qualified=True),
            row("g2", "Q_u", "ausencia_de_mudanca", "correto_sustentado", family="N", cid="n2", null_qualified=True)]
    t = hb.ratio_table(rows, ["g1", "g2"], B=200, seed=1)
    assert t["cobertura"]["estimate"] == 0.5 and t["cobertura"]["n_groups"] == 1
    assert t["risco_seletivo"]["estimate"] == 0.5 and t["risco_seletivo_campanha"]["estimate"] == pytest.approx(1 / 3)
    assert t["fa_por_consulta"]["estimate"] == pytest.approx(1 / 3)
    assert t["fa_por_contraste_n"]["estimate"] == 0.5 and t["fa_por_contraste_n"]["denominator"] == 2
    d = hb.paired_ratio_table(rows, [r for r in rows if r.state != "alternativas"], B=200, seed=1)
    assert d["fa_por_consulta"]["estimate"] == pytest.approx(-1 / 3)
    assert np.isfinite(d["cobertura"]["ci_low"])


# ---------------------------------------------------------------------- θ calibration (spec §13)


def arm_rows(method, view, *, covered, wrong_qc, abst_qc, qv_ok, qv_wrong, group="g1"):
    def r(stratum, state, outcome):
        cell = {"Q_c": "identificado", "Q_v": "variabilidade"}[stratum]
        return Row(method, view, "R-A", 16, None, "c1", group, "commercial", "full_pipeline", "F", "x", True, None,
                   "q", cell, stratum, state, outcome, outcome)
    return ([r("Q_c", V, "correto_sustentado")] * covered + [r("Q_c", V, "errado")] * wrong_qc
            + [r("Q_c", "informacao_insuficiente", "abstencao_desnecessaria")] * abst_qc
            + [r("Q_v", "compativel_com_variabilidade", "correto_sustentado")] * qv_ok
            + [r("Q_v", "ausencia_de_mudanca", "errado")] * qv_wrong)


def test_theta_rule_admissible_then_coverage_then_risk_then_larger_theta():
    from habench.eval.h2_calibrate import select
    rows = (arm_rows("mv1", "L3-R", covered=9, wrong_qc=1, abst_qc=0, qv_ok=10, qv_wrong=0)  # risk 1/20
            + arm_rows("mv2", "L3-R", covered=8, wrong_qc=0, abst_qc=2, qv_ok=16, qv_wrong=1)  # cov 0.8, risk 1/25
            + arm_rows("mv3", "L3-R", covered=8, wrong_qc=0, abst_qc=2, qv_ok=16, qv_wrong=1)  # tie with θ = 2
            + arm_rows("m", "L2-R", covered=10, wrong_qc=0, abst_qc=0, qv_ok=0, qv_wrong=17))
    got = select(rows, B=50, seed=1)
    assert got["admissible"] == [1, 2, 3] and got["value"] == 1  # 1/20 = 0.05 is admissible, highest coverage
    rows = [r for r in rows if r.method != "mv1"] + arm_rows("mv1", "L3-R", covered=9, wrong_qc=2, abst_qc=0,
                                                               qv_ok=10, qv_wrong=0)
    got = select(rows, B=50, seed=1)
    assert got["admissible"] == [2, 3] and got["value"] == 3 and not got["fallback"]  # tie: the larger θ
    assert got["sweep"]["off"]["risco_comprometido_campanha"]["estimate"] == pytest.approx(17 / 27)


def test_theta_rule_without_admissible_value_falls_back_to_the_strictest():
    """As DP-7 falls back to strict M: θ = 3 even when another θ has a lower risk."""
    from habench.eval.h2_calibrate import select
    rows = (arm_rows("mv1", "L3-R", covered=9, wrong_qc=1, abst_qc=0, qv_ok=0, qv_wrong=0)  # 1/10
            + arm_rows("mv2", "L3-R", covered=5, wrong_qc=1, abst_qc=0, qv_ok=0, qv_wrong=0)  # 1/6
            + arm_rows("mv3", "L3-R", covered=10, wrong_qc=2, abst_qc=0, qv_ok=0, qv_wrong=0))  # 1/6
    got = select(rows, B=50, seed=1)
    assert got["fallback"] and got["admissible"] == [] and got["value"] == 3 and "strictest" in got["note"]


def test_group_indicator_counts_groups_with_any_fa_and_bounds_l3_exactly():
    """The literal per-group indicator of the brief, with the exact group-level upper bound of S§13.4; a group
    without a null unit is not in its denominator, and zero groups with FA give 1 − α^(1/n)."""
    gs = [GroupStats("g1", 1, 0, 3, 5, 5, 5), GroupStats("g2", 2, 1, 3, 5, 5, 5), GroupStats("g3", 0, 0, 3, 5, 5, 5),
          GroupStats("g4", 0, 0, 0, 5, 5, 5)]
    gi = hb._test(gs, B=200, seed=1)["group_indicator"]
    assert (gi["groups"], gi["fa_l2_groups"], gi["fa_l3_groups"]) == (3, 2, 1)
    assert gi["delta"] == pytest.approx(1 / 3) and gi["cp_upper_fa_l3"] == pytest.approx(clopper_pearson_upper(1, 3))
    zero = hb._test([GroupStats(f"g{i}", 0, 0, 3, 5, 5, 5) for i in range(150)], B=200, seed=1)["group_indicator"]
    assert zero["fa_l3_groups"] == 0 and zero["cp_upper_fa_l3"] == pytest.approx(1 - 0.025 ** (1 / 150))
