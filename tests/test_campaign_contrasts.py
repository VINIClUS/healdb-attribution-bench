"""Campaign contrasts and truth (docs/campanha/spec_h2.md §§3-6) on toy responses with known noise."""

import json

import pytest

from habench.campaign import contrasts as cc
from habench.campaign.compare import level2_canonical
from habench.campaign.realizations import EVALUATION, OK, PIPELINE, REFERENCE, Draw, Realization, Unit
from habench.oracle import toy
from habench.oracle.contrast import MAX_FACTORS, make_contrast
from habench.oracle.hybrids import Hybrids
from habench.pipeline.catalog import V1
from habench.pipeline.evidence import Evidence, apply_edits
from habench.types import SealedError

MED = 900_000_101
HIER = toy.hierarchy()


def l2(entities, model=toy.MODEL_VERSION) -> str:
    return level2_canonical({"Entities": entities, "ModelVersion": model})


def ents(es_e11: float, extra: tuple = ()) -> list[dict]:
    """C61 always present; E11.9 with entity score es_e11 (V1 ent_thr 0.60); R50.9 at 0.57 in both (only a lower
    ent_thr makes it present). One concept per entity, so the occurrence rule never mixes them."""
    return [
        toy.entity(1, 0.90, [("C61", 0.90)]),
        toy.entity(2, es_e11, [("E11.9", 0.80)]),
        toy.entity(3, 0.57, [("R50.9", 0.85)]),
        *extra,
    ]


def rz(call_id: str, role: str, rep: int, level2: str | None, profile: str = "commercial") -> Realization:
    ok = level2 is not None
    return Realization(call_id=call_id, condition=PIPELINE, group="gtoy", med=MED, profile=profile, repetition=rep,
                       block=rep, role=role, status=OK if ok else "failed", uuid=f"u{call_id}" if ok else None,
                       level2=level2, translation_en="text" if ok else None, submitted_text="text" if ok else None,
                       model_version=toy.MODEL_VERSION if ok else None, ids=(f"u{call_id}", call_id))


def unit_and_draw(a: str, b: str, refs: tuple, profile: str = "commercial", partition: str = "dev"):
    rs = tuple(rz(f"r{i}{profile}", REFERENCE, i, x, profile) for i, x in enumerate(refs))
    ea, eb = rz(f"ea{profile}", EVALUATION, 7, a, profile), rz(f"eb{profile}", EVALUATION, 8, b, profile)
    unit = Unit(partition, "gtoy", MED, PIPELINE, profile, tuple(sorted((*rs, ea, eb), key=lambda r: r.repetition)))
    return unit, Draw(references=rs, pair=(ea, eb))


A, B = l2(ents(0.59)), l2(ents(0.65))  # E_a: E11.9 absent under V1; E_b: present (noise)


# ---------------------------------------------------------------------- ρ


def test_rho_reproduces_e_b_at_level_2():
    p = cc.realization_patch(MED, A, B, ("t",))
    assert p is not None and [e.path for e in p.edits] == [("Entities",)]
    assert level2_canonical(apply_edits(json.loads(A), p.edits)) == B
    ev = Evidence.from_responses([(MED, A)]).patched([p])
    assert level2_canonical(ev.extraction_doc(MED)) == B


def test_rho_absent_when_equal_at_level_2_even_if_bytes_differ():
    raw_a = {"ModelVersion": toy.MODEL_VERSION, "Entities": ents(0.59), "ResponseMetadata": {"RequestId": "x"}}
    raw_b = {"Entities": ents(0.59), "ModelVersion": toy.MODEL_VERSION, "ResponseMetadata": {"RequestId": "y"}}
    assert json.dumps(raw_a) != json.dumps(raw_b)
    assert cc.realization_patch(MED, level2_canonical(raw_a), level2_canonical(raw_b), ("t",)) is None


def test_rho_refuses_key_set_and_model_version_differences():
    with pytest.raises(cc.PairNotFormed, match=cc.MIXED_MODEL_VERSION):
        cc.realization_patch(MED, A, l2(ents(0.65), model="9.9"), ("t",))
    with pytest.raises(cc.PairNotFormed, match="top-level keys"):
        cc.realization_patch(MED, A, level2_canonical({"Entities": ents(0.65)}), ("t",))


def test_mixed_model_versions_leave_the_unit_unformed():
    """P§9.3: another service version is a new stratum. A reference with another version is enough."""
    b = cc.build_unit(*unit_and_draw(A, B, (A, l2(ents(0.62), model="9.9"))), HIER)
    assert not b.formed and b.reason == cc.MIXED_MODEL_VERSION and not b.scenarios


# ---------------------------------------------------------------------- cells and the null rule


def contrast(x1, rho):
    return make_contrast("c", "gtoy", [MED], "who", V1, x1, patches=[rho] if rho else [])


def table_cells(c, rho_factor):
    h = Hybrids(c, Evidence.from_responses([(MED, A)]), HIER)
    t = {}
    for key in cc.campaign_keys(h, c.patches[0] if c.patches else None):
        tt = h.truth_table(key)
        from habench.oracle.families import analyze
        r = analyze(h.D, tt)
        q = type("Q", (), {"changed": r.changed, "family": r.family, "cell": lambda self, v, cap: "identificado"})()
        t[key.code[:3]] = cc.campaign_cell(q, rho_factor, "L2-R", "R-A")
    return t


def test_campaign_cells_variabilidade_misto_and_deliberate():
    rho = cc.realization_patch(MED, A, B, ("t",))
    n = table_cells(contrast(V1, rho), rho.factor)  # N(c): V1 -> V1 plus ρ
    assert n["E11"] == cc.VARIABILIDADE and n["C61"] == "inalterado" and n["R50"] == "inalterado"
    f = table_cells(contrast(V1.with_(ent_thr=0.55), rho), rho.factor)
    assert f["E11"] == cc.MISTO  # F* = {{ρ}, {ent_thr}}: noise or the threshold alone
    assert f["R50"] == "identificado"  # F* = {{ent_thr}}
    assert f["C61"] == "inalterado"


def test_null_qualification_drops_a_dummy_that_matters_on_e_b():
    a, b = l2(ents(0.90)), l2(ents(0.90, extra=(toy.entity(4, 0.57, [("J45.0", 0.9)]),)))
    rho = cc.realization_patch(MED, a, b, ("t",))
    h_null = Hybrids(contrast(V1, rho), Evidence.from_responses([(MED, a)]), HIER)
    changed = [k for k in cc.campaign_keys(h_null, rho)
               if h_null.run(frozenset()).state(k) != h_null.run(frozenset(h_null.D)).state(k)]
    assert cc.null_qualified(h_null, changed, rho.factor)
    # ent_thr 0.60 -> 0.55 has an empty band on E_a but not on E_b: J45 needs both ρ and the threshold
    h = Hybrids(contrast(V1.with_(ent_thr=0.55), rho), Evidence.from_responses([(MED, a)]), HIER)
    changed = [k for k in cc.campaign_keys(h, rho) if h.run(frozenset()).state(k) != h.run(frozenset(h.D)).state(k)]
    assert changed and not cc.null_qualified(h, changed, rho.factor)


def test_campaign_keys_include_codes_only_in_e_b():
    b = l2(ents(0.59, extra=(toy.entity(4, 0.30, [("J45.0", 0.9)]),)))  # J45 absent everywhere, only in E_b
    rho = cc.realization_patch(MED, A, b, ("t",))
    h = Hybrids(contrast(V1, rho), Evidence.from_responses([(MED, A)]), HIER)
    from habench.scenarios.queries import candidate_keys
    assert "J45" not in {k.code[:3] for k in candidate_keys(h)}
    assert "J45" in {k.code[:3] for k in cc.campaign_keys(h, rho)}


# ---------------------------------------------------------------------- whole units


@pytest.fixture(scope="module")
def build():
    unit, draw = unit_and_draw(A, B, (A, B, l2(ents(0.62))))
    return cc.build_unit(unit, draw, HIER)


def test_unit_contrasts_are_valid_bounded_and_carry_rho(build):
    assert build.formed and build.rho is not None and build.scenarios
    for cs in build.scenarios:
        c = cs.contrast
        c.validate()
        assert len(c.D) <= MAX_FACTORS
        assert cs.rho == build.rho.factor and cs.rho in c.D
        assert all(not p.id.startswith("rlz") for p in c.patches) and [p.id for p in c.patches] == [build.rho.id]
        assert set(cs.deliberate) == set(c.D) - {cs.rho}
    fams = {cs.scenario.family for cs in build.scenarios}
    assert {"N", "F"} <= fams
    assert all(cs.null_qualified for cs in build.scenarios if cs.scenario.family == "N")
    assert all(cs.null_qualified is None for cs in build.scenarios if cs.scenario.family != "N")


def test_cids_are_unique_and_salted_by_the_unit(build):
    cids = [cs.contrast.cid for cs in build.scenarios]
    assert len(cids) == len(set(cids))
    unit2, draw2 = unit_and_draw(A, B, (A, B, l2(ents(0.62))), profile="open_weights")
    other = cc.build_unit(unit2, draw2, HIER)
    assert not set(cids) & {cs.contrast.cid for cs in other.scenarios}
    again = cc.build_unit(*unit_and_draw(A, B, (A, B, l2(ents(0.62)))), HIER)
    assert [cs.contrast.cid for cs in again.scenarios] == cids  # deterministic


def test_equal_pair_has_no_rho_and_deliberate_contrasts_only():
    b = cc.build_unit(*unit_and_draw(A, A, (A, B)), HIER)
    assert b.formed and b.rho is None and b.scenarios
    assert all(not any(f.startswith("patch:") for f in cs.contrast.D) for cs in b.scenarios)


def test_unformed_pair_builds_nothing():
    unit, draw = unit_and_draw(A, None, (A, B))
    b = cc.build_unit(unit, draw, HIER)
    assert not b.formed and not b.scenarios and b.reason


def test_truth_layer(build):
    by_sub = {(cs.scenario.family, cs.scenario.subfamily): cs for cs in build.scenarios}
    cs = by_sub[("N", cc.N_CAMPAIGN)]
    truth, layer = cc.campaign_truth(cs, build, HIER)
    assert truth.origin == "semisynthetic"  # the oracle flag stays (CLAUDE.md rule)
    assert layer["campaign_origin"] == "campanha" and layer["realization_swap"] is True
    assert layer["realization_factor"] == build.rho.factor and layer["k_eff"] == 3
    cells = {c for q in layer["cells"].values() for c in q.values()}
    assert cc.VARIABILIDADE in cells and cells <= {cc.VARIABILIDADE, "inalterado"}
    # reference states: x0's configuration on each reference
    e11 = next(q.qid for q in truth.queries if q.key.code[:3] == "E11")
    assert sorted(layer["reference_states"][e11].values()) == ["absent", "present", "present"]


def test_sealed_partition_is_refused():
    unit, draw = unit_and_draw(A, B, (A,), partition="test")
    with pytest.raises(SealedError):
        cc.build_unit(unit, draw, HIER)
