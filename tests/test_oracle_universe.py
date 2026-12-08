import pytest

from habench.oracle import toy
from habench.oracle.contrast import make_contrast
from habench.oracle.hybrids import Hybrids
from habench.oracle.reference import UniverseCache, _mode, ident_fn, identify_query
from habench.oracle.truth import CellSpec, build_truth
from habench.oracle import universe
from habench.oracle.universe import BatchEval, alphabet, expand, hypotheses, symbolize
from habench.pipeline.catalog import V1, V2
from habench.types import SYSTEM_ICD10_WHO, AssocKey

MED = 900_000_001
HIER = toy.hierarchy()
F = lambda *s: frozenset(frozenset(x) for x in s)  # noqa: E731


def test_hypothesis_count_and_true_levels():
    hs = hypotheses(V1, V2, code_link=False, max_dev=3)
    assert len(hs) == len({(h.x0, h.x1, h.variants0, h.variants1) for h in hs})
    assert hs[0].deviations == () and hs[0].x0 == V1 and hs[0].x1 == V2
    linked = hypotheses(V1, V2, code_link=True, max_dev=3, true=(V1, V2, frozenset(), frozenset()))
    assert all(h.x0 == V1 and h.x1 == V2 for h in linked)  # with the code link only variants deviate
    assert len(linked) < len(hs)


def test_batch_eval_matches_hybrids_for_a_symbolized_bundle():
    hs = hypotheses(V1, V1.with_(ent_thr=0.55, icd_thr=0.55), code_link=False, max_dev=0)
    alpha = alphabet(hs, HIER, "who", "C61")
    doc = {"Entities": [toy.entity(1, 0.58, [("C61", 0.9)])], "ModelVersion": toy.MODEL_VERSION}
    b = symbolize(doc, HIER, "who", "C61", alpha)
    assert b is not None
    (D, tab), = BatchEval(HIER, "who", "C61").tables([b], hs[0])
    c = make_contrast("c", "g", [MED], "who", V1, V1.with_(ent_thr=0.55, icd_thr=0.55))
    h = Hybrids(c, toy.evidence({MED: toy.response(doc["Entities"])}), HIER)
    key = AssocKey(MED, SYSTEM_ICD10_WHO, HIER.version, "C61")
    from habench.oracle.hybrids import all_subsets

    assert [h.state(S, key).value for S in all_subsets(D)] == list(tab)


@pytest.fixture(scope="module")
def ex12():
    x1 = V1.with_(ent_thr=0.55, icd_thr=0.55)
    c = make_contrast("c12", "g", [MED], "who", V1, x1)
    ev = toy.evidence({MED: toy.response([toy.entity(1, 0.58, [("C61", 0.9)]), toy.entity(2, 0.9, [("R50.9", 0.9)])])})
    return c, ev


def test_l1_expansion_on_ex12(ex12):
    c, ev = ex12
    key = AssocKey(MED, SYSTEM_ICD10_WHO, HIER.version, "C61")
    cache = UniverseCache(L=2, max_dev=1, time_budget=60)
    cells = [CellSpec.of("L1", "R-C"), CellSpec.of("L2-R", "R-C"), CellSpec.of("L2-M", "R-C")]
    t = build_truth(Hybrids(c, ev, HIER), [("q", key)], partition="dev", scenario_family="F", cells=cells,
                    ident=ident_fn(c, ev, HIER, cache))
    q = t.query("q")
    l1 = q.ident[("L1", "R-C")]
    assert {F(["ent_thr"]), F(["icd_thr"]), F(["ent_thr", "icd_thr"])} <= l1.W_hi
    assert l1.W_lo >= {F(["ent_thr"]), F(["icd_thr"])}
    assert q.cell("L1", "R-C") == "ambiguo"
    # with the full response the evidence is observed: EX-12's L2-R x R-C is identified (U over hypotheses only)
    assert q.cell("L2-R", "R-C") == "identificado"
    assert q.cell("L2-M", "R-C") == "identificado"
    assert not l1.saturated  # classes still grow at L = 2; ambiguity needs no saturation
    assert cache.stats and cache.stats[0]["hypotheses"] > 1


def test_memo_by_symbolic_signature(ex12):
    c, _ = ex12
    mode = _mode(CellSpec.of("L1", "R-C"))
    shared = UniverseCache(L=2, max_dev=0)
    a, b = shared.get(c, HIER, "E11", mode), shared.get(c, HIER, "J45", mode)
    assert shared.stats[1]["memo_hit"] == "E11"
    fresh = UniverseCache(L=2, max_dev=0).get(c, HIER, "J45", mode)
    assert set(b.result.classes) == set(fresh.result.classes) == set(a.result.classes)
    assert b.alpha.codes == fresh.alpha.codes != a.alpha.codes
    ev = BatchEval(HIER, "who", "J45")
    for cls, (bundle, h) in list(b.result.classes.items())[:50]:
        assert {code for _, cons in bundle for _, code in cons} <= set(b.alpha.codes)
        assert ev.tables([bundle], h) == [cls[:2]]  # the renamed witness reproduces its class under J45


def test_unsupported_cells_stay_out(ex12):
    c, ev = ex12
    key = AssocKey(MED, SYSTEM_ICD10_WHO, HIER.version, "C61")
    cells = [CellSpec.of("L2-R-A2", "R-C"), CellSpec.of("L2-M-A2", "R-C")]
    t = build_truth(Hybrids(c, ev, HIER), [("q", key)], partition="dev", scenario_family="I",
                    cells=cells, ident=ident_fn(c, ev, HIER, UniverseCache(L=2, max_dev=0)))
    assert t.query("q").cell("L2-R-A2", "R-C") == "ambiguo"  # hidden non-top concepts of a
    with pytest.raises(KeyError):
        t.query("q").cell("L2-M-A2", "R-C")  # trace over expanded bundles is not covered
    with pytest.raises(NotImplementedError):
        identify_query(c, ev, HIER, t.query("q"), CellSpec.of("L2-M-A2", "R-C"), cache=UniverseCache())


# ---------------------------------------------------------------------- work budget


@pytest.fixture(scope="module")
def u12():
    hs = hypotheses(V1, V1.with_(ent_thr=0.55, icd_thr=0.55), code_link=False, max_dev=1)
    alpha = alphabet(hs, HIER, "who", "C61")
    return hs, alpha, _expand(hs, alpha, None)


def _expand(hs, alpha, work, L=2):
    return expand(hs, alpha, BatchEval(HIER, "who", "C61"), L=L, reps_per_class=1, time_budget=None,
                  work_budget=work, frontier_by="declared")


def _summary(r):
    levels = [{k: v for k, v in lv.items() if k != "seconds"} for lv in r.levels]
    return list(r.classes), r.saturated, r.cut, r.work, levels


def test_work_budget_ignores_the_clock(u12, monkeypatch):
    hs, alpha, full = u12
    w = full.levels[0]["work"] + (full.work - full.levels[0]["work"]) // 2
    ref = _expand(hs, alpha, w)
    clock = iter(range(0, 10**9, 1000))
    monkeypatch.setattr(universe.time, "perf_counter", lambda: float(next(clock)))  # 1000 s per reading
    assert _summary(_expand(hs, alpha, w)) == _summary(ref)
    assert ref.cut == "work budget at L=2"


def test_work_budget_zero_evaluates_nothing(u12):
    hs, alpha, _ = u12
    r = _expand(hs, alpha, 0)
    assert (r.classes, r.saturated, r.cut, r.work, r.levels) == ({}, False, "work budget at L=1", 0, [])


def test_work_budget_cut_inside_a_level(u12):
    hs, alpha, full = u12
    assert len(hs) > 1 and full.cut == "L = 2 reached with new classes"
    w1 = full.levels[0]["work"]
    w = w1 + (full.work - w1) // 2 + 1  # inside L=2, not on a hypothesis boundary
    r = _expand(hs, alpha, w)
    assert r.cut == "work budget at L=2" and not r.saturated and len(r.levels) == 1
    assert w - max(BatchEval.cost(h) for h in hs) < r.work <= w  # the longest prefix that fits
    assert set(_expand(hs, alpha, w1).classes) < set(r.classes) <= set(full.classes)


def test_work_budget_exactly_at_a_level_boundary(u12):
    hs, alpha, full = u12
    w1 = full.levels[0]["work"]
    r = _expand(hs, alpha, w1)
    assert (r.cut, r.work, len(r.levels), r.saturated) == ("work budget at L=2", w1, 1, False)
    one = _expand(hs, alpha, w1, L=1)  # the same budget is enough for L = 1
    assert one.cut == "L = 1 reached with new classes" and set(one.classes) == set(r.classes)
    assert _summary(_expand(hs, alpha, full.work)) == _summary(full)  # the whole expansion fits exactly


def test_work_budget_excludes_the_time_budget(u12):
    hs, alpha, _ = u12
    with pytest.raises(ValueError, match="work budget"):
        expand(hs, alpha, BatchEval(HIER, "who", "C61"), L=1, time_budget=1.0, work_budget=10)


def test_k0_restricts_the_hypotheses_and_keeps_h_star(ex12):
    c, ev = ex12
    key = AssocKey(MED, SYSTEM_ICD10_WHO, HIER.version, "C61")
    cells = [CellSpec.of("L2-R", "R-C"), CellSpec.of("L2-R-A2", "R-C")]
    out = {}
    for k0 in (False, True):
        cache = UniverseCache(L=2, max_dev=1, time_budget=None)  # no budget: U_K0 ⊆ U_K exactly
        t = build_truth(Hybrids(c, ev, HIER), [("q", key)], partition="dev", scenario_family="I", cells=cells,
                        ident=ident_fn(c, ev, HIER, cache, k0=k0))
        out[k0], family = t.query("q").ident, t.query("q").family
        hs = next(e.hyps for e in cache.store.values())
        assert any(h.variants0 or h.variants1 for h in hs) != k0  # K = ∅: no alt variant (c's h* has none)
    a2 = ("L2-R-A2", "R-C")
    assert out[True][a2].W_hi < out[False][a2].W_hi and out[True][a2].W_lo <= out[False][a2].W_lo
    assert all(family in i.W_lo for i in out[True].values())


def test_k0_keeps_h_star_with_its_alt_variants():
    from habench.oracle.reference import _same, true_hypothesis

    c = make_contrast("calt", "g", [MED], "who", V1, V1.with_(ent_thr=0.55), variants1=["ent_thr"])
    exp = UniverseCache(L=1, max_dev=1, time_budget=None).get(c, HIER, "C61", _mode(CellSpec.of("L1", "R-C"), k0=True))
    th = true_hypothesis(c)
    assert th.variants1 and any(_same(h, th) for h in exp.hyps)  # h* is in U_K0 although it has an alt variant
    assert all(not (h.variants0 or h.variants1) for h in exp.hyps if not _same(h, th))


def test_memo_under_a_work_budget_equals_a_fresh_expansion(ex12):
    c, _ = ex12
    mode = _mode(CellSpec.of("L1", "R-C"))
    full = UniverseCache(L=2, max_dev=0, time_budget=None).get(c, HIER, "E11", mode).result
    w = full.levels[0]["work"] + (full.work - full.levels[0]["work"]) // 3
    shared = UniverseCache(L=2, max_dev=0, time_budget=None, work_budget=w)
    shared.get(c, HIER, "E11", mode)
    hit = shared.get(c, HIER, "J45", mode).result
    assert shared.stats[1]["memo_hit"] == "E11" and shared.stats[0]["work"] <= w
    fresh = UniverseCache(L=2, max_dev=0, time_budget=None, work_budget=w).get(c, HIER, "J45", mode).result
    assert hit.cut == fresh.cut == "work budget at L=2"
    assert (set(hit.classes), hit.saturated, hit.work) == (set(fresh.classes), fresh.saturated, fresh.work)
    assert {cls: b for cls, (b, _) in hit.classes.items()} == {cls: b for cls, (b, _) in fresh.classes.items()}
