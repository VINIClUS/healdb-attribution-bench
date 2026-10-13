"""Campaign views (docs/campanha/spec_h2.md §7) on toy units: contents, identity with Study B, opaque labels, leaks.

Every unit is toy data built in memory and every data directory is a `tmp_path`; the canary strings stand for the call
ids, uuids, request ids and parent ids of a real pilot run.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re

import pytest

from habench.campaign import contrasts as cc
from habench.campaign.calls import pipeline_acm_text
from habench.campaign.compare import level2_canonical
from habench.campaign.realizations import ACM_ISOLATED, EVALUATION, OK, PIPELINE, REFERENCE, Draw, Realization, Unit
from habench.env.broker import BrokerEnv
from habench.env.rpc import run_isolated
from habench.methods.base import PresenceMap, Query
from habench.methods.m import M
from habench.methods.mv import L2Projection
from habench.oracle import toy
from habench.oracle.hybrids import Hybrids
from habench.pipeline.evidence import Evidence
from habench.scenarios.ids import rng_for
from habench.types import OutputState, SealedError
from habench.views import campaign as vc
from habench.views.build import HASHED, RUN_INDEPENDENT, Texts, build_view
from habench.views.isolation import scan_leaks
from habench.views.layout import CONSTANT_MTIME, BrokerSide, broker_side_path, hid, patch_handle, read_manifest
from habench.views.profiles import kinds

MED = 900_000_101
HIER = toy.hierarchy()
KEY = b"h" * 32
SOURCE_PT = "Indicado para o tratamento de doenças."
ACM_TEXT = "What this medication is indicated for:\nTreatment of the disease.\n\n"
SHORT_ID = "q7z"  # shorter than 4 characters: never a leak term
TAGS = ("RA", "RB", "RC", "RD", "RE", "RF", "EA", "EB", "EC", "ED")  # the pilot's 6 references and 4 evaluations


def l2(entities, model=toy.MODEL_VERSION) -> str:
    return level2_canonical({"Entities": entities, "ModelVersion": model})


def ents(es_e11: float) -> list[dict]:
    """C61 always present; E11.9 present iff its entity score reaches V1's 0.60; R50.9 at 0.57 in both."""
    return [
        toy.entity(1, 0.90, [("C61", 0.90)]),
        toy.entity(2, es_e11, [("E11.9", 0.80)]),
        toy.entity(3, 0.57, [("R50.9", 0.85)]),
    ]


A, B, C = l2(ents(0.59)), l2(ents(0.65)), l2(ents(0.62))  # E11.9: absent, present, present under x0's configuration


def realization(tag, role, rep, level2, *, condition=PIPELINE, profile="commercial", words="") -> Realization:
    ok = level2 is not None
    ids = tuple(sorted({f"CANARYCALL{tag}", f"CANARYUUID{tag}", f"CANARYREQ{tag}", f"CANARYPARENT{tag}", SHORT_ID}))
    if condition == PIPELINE:
        translation = f"Treatment of the disease {tag} {words}".strip()
        submitted = pipeline_acm_text(translation)
    else:
        translation, submitted = None, ACM_TEXT
    return Realization(
        call_id=f"CANARYCALL{tag}", condition=condition, group="gtoy", med=MED,
        profile=profile if condition == PIPELINE else None, repetition=rep, block=rep, role=role,
        status=OK if ok else "failed", uuid=f"CANARYUUID{tag}" if ok else None, level2=level2,
        translation_en=translation if ok else None, submitted_text=submitted if ok else None,
        model_version=toy.MODEL_VERSION if ok else None, ids=ids)


def make_unit(a=A, b=B, refs=(A, B, C), *, condition=PIPELINE, profile="commercial", partition="dev", words=""):
    """The pilot's 10 realizations; the draw keeps references RA..RC (levels `refs`) and the pair (EA, EB)."""
    kw = {"condition": condition, "profile": profile, "words": words}
    drawn = [realization(f"R{n}", REFERENCE, i, level2, **kw) for i, (n, level2) in enumerate(zip("ABC", refs))]
    spare = [realization(f"R{n}", REFERENCE, 3 + i, A, **kw) for i, n in enumerate("DEF")]
    e_a, e_b = realization("EA", EVALUATION, 6, a, **kw), realization("EB", EVALUATION, 7, b, **kw)
    spare_e = [realization(f"E{n}", EVALUATION, 8 + i, A, **kw) for i, n in enumerate("CD")]
    unit = Unit(partition, "gtoy", MED, condition, profile if condition == PIPELINE else None,
                (*drawn, *spare, e_a, e_b, *spare_e))
    return unit, Draw(references=tuple(drawn), pair=(e_a, e_b))


def pick(build, family="N", subfamily=cc.N_CAMPAIGN):
    return next(cs for cs in build.scenarios if (cs.scenario.family, cs.scenario.subfamily) == (family, subfamily))


@pytest.fixture(scope="module")
def build():
    return cc.build_unit(*make_unit(), HIER)


@pytest.fixture(scope="module")
def cs(build):
    return pick(build)


def make_view(cs, build, name, data_dir, *, k=None, key=KEY, source_pt=SOURCE_PT, partition="dev"):
    return vc.build_campaign_view(cs, build, name, hier=HIER, source_pt=source_pt, partition=partition, key=key,
                                  data_dir=data_dir, k=k)


def files(view_dir) -> dict[tuple[str, str], bytes]:
    return {(e.kind, e.run): (view_dir / e.file).read_bytes() for e in read_manifest(view_dir).entries}


def queries_of(cs) -> list[Query]:
    return [Query(qid, key) for qid, key in cs.scenario.queries]


# ---------------------------------------------------------------------- kinds and L3 = L2 + references


@pytest.mark.parametrize("name", ["L2-R", "L2-M"])
def test_l2_views_hold_the_profile_kinds_for_x0_and_x1_only(build, cs, tmp_path, name):
    d, side, cside = make_view(cs, build, name, tmp_path)
    fl = files(d)
    assert {run for _, run in fl} == {"x0", "x1", ""}
    assert {kind for kind, _ in fl} == kinds(name)
    for kind in kinds(name):
        assert {run for k, run in fl if k == kind} == ({""} if kind in RUN_INDEPENDENT else {"x0", "x1"})
    assert cside.labels == () and cside.k is None and side.view == name


@pytest.mark.parametrize("l2_name,l3_name", [("L2-R", "L3-R"), ("L2-M", "L3-M")])
def test_l3_is_l2_plus_the_reference_artifacts(build, cs, tmp_path, l2_name, l3_name):
    d2, d3 = (make_view(cs, build, n, tmp_path)[0] for n in (l2_name, l3_name))
    f2, f3 = files(d2), files(d3)
    ref_kinds = vc.REFERENCE_KINDS | ({"trace"} if l3_name == "L3-M" else set())
    assert set(f3) - set(f2) == {(kind, f"r{i}") for kind in ref_kinds for i in (1, 2, 3)}
    assert set(f2) < set(f3)
    assert all(f3[x] == f2[x] for x in f2)  # x0, x1 and run-independent artifacts: byte for byte
    h2 = {(e.kind, e.run): e.sha256 for e in read_manifest(d2).entries}
    h3 = {(e.kind, e.run): e.sha256 for e in read_manifest(d3).entries}
    assert all(h3[x] == h2[x] for x in h2)
    assert {kind for kind, run in f3 if run in ("x0", "x1", "")} == kinds(l3_name)


def test_k_keeps_a_seeded_subset_of_the_valid_references(build, cs, tmp_path):
    valid = {r.call_id for r in build.draw.valid_references}
    base = files(make_view(cs, build, "L2-R", tmp_path)[0])
    vids = set()
    for k, n in ((None, 3), (3, 3), (2, 2), (1, 1), (0, 0)):
        d, side, cside = make_view(cs, build, "L3-R", tmp_path, k=k)
        fl = files(d)
        assert {run for _, run in fl if run.startswith("r")} == {f"r{i}" for i in range(1, n + 1)}
        assert len(cside.labels) == n and {call_id for _, call_id in cside.labels} <= valid and cside.k == k
        assert all(fl[x] == base[x] for x in base)
        assert side.vid == (hid(KEY, "view", cs.contrast.cid, "L3-R") if k is None
                            else hid(KEY, "view", cs.contrast.cid, "L3-R", f"k{k}"))
        vids.add(side.vid)
    assert len(vids) == 5


def test_reference_subset_is_the_seeded_sample_of_the_sorted_valid_references(build, cs):
    valid = sorted(r.call_id for r in build.draw.valid_references)
    assert vc.reference_subset(cs, build, None) == build.draw.valid_references
    for k in (0, 1, 2, 3):
        got = [r.call_id for r in vc.reference_subset(cs, build, k)]
        assert got == rng_for(cc.SEED, "h2-refloss-subset", *cs.tag.parts(), k).sample(valid, k)
        assert got == [r.call_id for r in vc.reference_subset(cs, build, k)]  # deterministic
    with pytest.raises(ValueError):
        vc.reference_subset(cs, build, 4)
    with pytest.raises(ValueError):
        vc.reference_subset(cs, build, -1)
    sibling = next(x for x in build.scenarios if x.contrast.cid != cs.contrast.cid)
    assert vc.reference_subset(sibling, build, 2) == vc.reference_subset(cs, build, 2)  # one subset per unit


def test_an_unavailable_reference_gets_no_label_and_leaves_no_trace(tmp_path):
    b = cc.build_unit(*make_unit(refs=(A, None, C)), HIER)
    sc = pick(b)
    assert [r.call_id for r in b.draw.valid_references] == ["CANARYCALLRA", "CANARYCALLRC"]
    d, _, cside = make_view(sc, b, "L3-M", tmp_path)
    assert {call_id for _, call_id in cside.labels} == {"CANARYCALLRA", "CANARYCALLRC"}
    assert {run for _, run in files(d) if run.startswith("r")} == {"r1", "r2"}
    assert scan_leaks(tmp_path, ["CANARYCALLRB", "CANARYUUIDRB", "CANARYREQRB", "CANARYPARENTRB"]) == []
    with pytest.raises(ValueError):
        make_view(sc, b, "L3-R", tmp_path, k=3)  # k_eff is 2


# ---------------------------------------------------------------------- fidelity


def test_responses_texts_and_hashes_come_from_the_realizations(build, cs, tmp_path):
    d, _, cside = make_view(cs, build, "L3-M", tmp_path)
    fl = files(d)
    e_a, e_b = build.draw.pair
    med = str(MED)
    assert e_a.level2 != e_b.level2 and e_a.translation_en != e_b.translation_en
    by_call = {r.call_id: r for r in build.draw.valid_references}
    runs = [("x0", e_a), ("x1", e_b), *((label, by_call[call_id]) for label, call_id in cside.labels)]
    for run, r in runs:
        assert json.loads(fl[("acm_response", run)]) == {med: r.level2}
        assert json.loads(fl[("translation_en", run)]) == {med: r.translation_en}
        assert json.loads(fl[("submitted_text", run)]) == {med: r.submitted_text}
        hashes = json.loads(fl[("hashes", run)])
        assert set(hashes) == set(HASHED)
        assert all(hashlib.sha256(fl[(name, run)]).hexdigest() == digest for name, digest in hashes.items())
    assert json.loads(fl[("source_pt", "")]) == {med: SOURCE_PT}


def test_finals_are_x0_and_x1_on_e_a_and_h_empty_on_each_reference(build, cs, tmp_path):
    d, _, cside = make_view(cs, build, "L3-R", tmp_path)
    fl = files(d)
    c = cs.contrast
    h = Hybrids(c, build.evidence_a, HIER)
    for run, S in (("x0", frozenset()), ("x1", frozenset(c.D))):
        got = PresenceMap.from_json(json.loads(fl[("final", run)]))
        assert got.present == h.run(S).present and not got.unavailable
    assert fl[("final", "x0")] != fl[("final", "x1")]
    by_call = {r.call_id: r for r in build.draw.valid_references}
    states = []
    for label, call_id in cside.labels:
        want = Hybrids(c, Evidence.from_responses([(MED, by_call[call_id].level2)]), HIER).run(frozenset())
        got = PresenceMap.from_json(json.loads(fl[("final", label)]))
        assert got.present == want.present and got.unavailable == frozenset()
        states.append(any(k.code.startswith("E11") for k in got.present))
    assert sorted(states) == [False, True, True]  # the references A, B and C of the toy


def test_a_reference_equal_to_e_a_or_to_e_b_shows_the_x0_or_the_x1_run(build, cs, tmp_path):
    """N(c) has D = {ρ}: h_∅ on E_b is x1, so a reference equal at level 2 to E_a (E_b) repeats x0 (x1)."""
    assert cs.contrast.D == (cs.rho,)
    d, _, cside = make_view(cs, build, "L3-M", tmp_path)
    fl = files(d)
    label_of = {call_id: label for label, call_id in cside.labels}
    for call_id, run in (("CANARYCALLRA", "x0"), ("CANARYCALLRB", "x1")):
        label = label_of[call_id]
        for kind in ("final", "trace", "acm_response"):
            assert fl[(kind, label)] == fl[(kind, run)]
        assert json.loads(fl[("hashes", label)])["acm_response"] == json.loads(fl[("hashes", run)])["acm_response"]
    other = label_of["CANARYCALLRC"]  # 0.62: E11.9 present like x1, but another response
    assert fl[("final", other)] == fl[("final", "x1")] and fl[("acm_response", other)] != fl[("acm_response", "x1")]


def test_reference_finals_do_not_depend_on_whether_the_view_has_traces(build, cs, tmp_path):
    finals = {}
    for name in ("L3-R", "L3-M"):
        d, _, cside = make_view(cs, build, name, tmp_path)
        fl = files(d)
        finals[name] = {call_id: fl[("final", label)] for label, call_id in cside.labels}
    assert len(finals["L3-R"]) == 3 and finals["L3-R"] == finals["L3-M"]


def test_an_equal_pair_gives_identical_responses_and_no_handle(tmp_path):
    b = cc.build_unit(*make_unit(a=A, b=A), HIER)
    assert b.rho is None and b.scenarios
    sc = b.scenarios[0]
    d, side, _ = make_view(sc, b, "L2-R", tmp_path)
    fl = files(d)
    assert fl[("acm_response", "x0")] == fl[("acm_response", "x1")]
    h0, h1 = (json.loads(fl[("hashes", run)]) for run in ("x0", "x1"))
    assert h0["acm_response"] == h1["acm_response"]
    assert h0["translation_en"] != h1["translation_en"]  # the texts stay per realization
    assert side.handles == ()


def test_an_acm_isolated_unit_shows_the_submitted_text_as_the_translation(tmp_path):
    b = cc.build_unit(*make_unit(condition=ACM_ISOLATED), HIER)
    d, _, cside = make_view(pick(b), b, "L3-R", tmp_path)
    fl = files(d)
    assert len(cside.labels) == 3
    for run in ("x0", "x1", *(label for label, _ in cside.labels)):
        assert fl[("translation_en", run)] == fl[("submitted_text", run)]
        assert json.loads(fl[("submitted_text", run)]) == {str(MED): ACM_TEXT}


def test_a_view_that_cannot_reproduce_e_b_at_level_2_is_refused(build, cs, tmp_path):
    with pytest.raises(ValueError, match="not E_b"):
        make_view(cs, dataclasses.replace(build, rho=None), "L2-R", tmp_path)
    unit, draw = make_unit()
    other = cc.build_unit(unit, Draw(draw.references, draw.pair[::-1]), HIER)  # E_a and E_b swapped: another unit tag
    assert other.tag != build.tag
    with pytest.raises(ValueError, match="not built from this unit"):
        make_view(cs, other, "L2-R", tmp_path)
    assert list(tmp_path.iterdir()) == []


SHARED = ("final", "trace", "config_declared", "code_link", "env_versions", "ops_actions", "source_pt")


def test_the_realization_independent_kinds_are_byte_identical_to_study_b(build, cs, tmp_path):
    c = cs.contrast
    d, _, _ = make_view(cs, build, "L2-M", tmp_path / "h2")
    sb_dir, _ = build_view(c, "L2-M", evidence=build.evidence_a, hier=HIER, texts={MED: Texts(SOURCE_PT, "x", "y")},
                           partition="dev", key=KEY, data_dir=tmp_path / "study_b")
    fl, fb = files(d), files(sb_dir)
    shared = {x for x in fb if x[0] in SHARED}
    assert {kind for kind, _ in shared} == set(SHARED)
    assert all(fl[x] == fb[x] for x in shared)
    for x in set(fb) - shared:  # the four kinds that depend on the realization have the same shape, other bytes
        assert x in fl


def test_frozen_m_reads_the_campaign_view_as_the_study_b_view(build, cs, tmp_path):
    c = cs.contrast
    d, side, _ = make_view(cs, build, "L2-R", tmp_path / "h2")
    sb_dir, sb_side = build_view(c, "L2-R", evidence=build.evidence_a, hier=HIER,
                                 texts={MED: Texts(SOURCE_PT, "x", "y")}, partition="dev", key=KEY,
                                 data_dir=tmp_path / "study_b")
    assert side.vid == sb_side.vid and side.handles == sb_side.handles  # same key, cid and view: comparable outputs
    got = M().explain(BrokerEnv(side, c, build.evidence_a, HIER, d, "R-A", 16), queries_of(cs))
    want = M().explain(BrokerEnv(sb_side, c, build.evidence_a, HIER, sb_dir, "R-A", 16), queries_of(cs))
    assert got == want
    assert any(e.state == OutputState.EXPLICACAO_VERIFICADA for e in got.values())


def test_m_on_the_l2_projection_of_an_l3_view_equals_m_on_the_l2_view(build, cs, tmp_path):
    """The invariant behind MV = M without references: frozen M cannot tell an L3 view, seen through the projection
    that hides the references, from the L2 view (handles are keyed by view, so they are compared as D members)."""

    def explain(name, project):
        d, side, _ = make_view(cs, build, name, tmp_path)
        env = BrokerEnv(side, cs.contrast, build.evidence_a, HIER, d, "R-A", 16)
        h2m = dict(side.handles)

        def members(S):
            return tuple(sorted(h2m.get(h, h) for h in S))

        out = M().explain(L2Projection(env) if project else env, queries_of(cs))
        return {qid: (e.state, frozenset(frozenset(members(S) for S in fam) for fam in e.families),
                      frozenset((c.kind, members(c.subject), c.value) for c in e.certificates), e.reason)
                for qid, e in out.items()}

    want, got = explain("L2-R", False), explain("L3-R", True)
    assert got == want
    assert any(state == OutputState.EXPLICACAO_VERIFICADA for state, *_ in got.values())


# ---------------------------------------------------------------------- layout, ids, determinism


def test_ids_layout_mtimes_and_side_records(build, cs, tmp_path):
    c = cs.contrast
    d, side, cside = make_view(cs, build, "L3-M", tmp_path)
    assert int(d.stat().st_mtime) == CONSTANT_MTIME
    m = read_manifest(d)
    assert m.vid == side.vid == d.name == hid(KEY, "view", c.cid, "L3-M")
    for e in m.entries:
        assert e.ref == "a" + hid(KEY, "ref", side.vid, e.kind, e.run, n=12)
        assert re.fullmatch(r"a[0-9a-f]{12}\.bin", e.file)
        assert hashlib.sha256((d / e.file).read_bytes()).hexdigest() == e.sha256
        assert int((d / e.file).stat().st_mtime) == CONSTANT_MTIME
    assert int((d / "manifest.json").stat().st_mtime) == CONSTANT_MTIME
    assert sorted(p.name for p in d.iterdir()) == sorted([e.file for e in m.entries] + ["manifest.json"])
    order = [(e.kind, e.run) for e in m.entries]
    assert order != sorted(order)
    assert side == BrokerSide(side.vid, "dev", c.cid, "L3-M", ((patch_handle(KEY, side.vid, cs.rho), cs.rho),))
    side_path = broker_side_path("dev", side.vid, tmp_path)
    cside_path = vc.campaign_side_path("dev", side.vid, tmp_path)
    assert cside_path == tmp_path / "truth" / "dev" / "campaign_views" / f"{side.vid}.json"
    assert BrokerSide.from_json(side_path.read_text()) == side
    assert vc.CampaignViewSide.from_json(cside_path.read_text()) == cside
    assert not cside_path.is_relative_to(tmp_path / "views")


def test_handles_and_ids_do_not_link_the_views_of_a_contrast(build, cs, tmp_path):
    r2, r3, r3k = (make_view(cs, build, n, tmp_path, k=k) for n, k in (("L2-R", None), ("L3-R", None), ("L3-R", 2)))
    handles = {s.handles[0][0] for _, s, _ in (r2, r3, r3k)}
    assert len(handles) == 3 and {s.handles[0][1] for _, s, _ in (r2, r3, r3k)} == {cs.rho}  # audit m6
    refs = [{e.ref for e in read_manifest(d).entries} for d, _, _ in (r2, r3, r3k)]
    assert not (refs[0] & refs[1]) and not (refs[1] & refs[2])
    other = make_view(cs, build, "L3-R", tmp_path, key=b"z" * 32)
    assert other[1].vid != r3[1].vid and not {e.ref for e in read_manifest(other[0]).entries} & refs[1]


def test_rebuild_is_byte_identical_and_removes_stale_files(build, cs, tmp_path):
    d, side, cside = make_view(cs, build, "L3-M", tmp_path)
    snap = {p.name: p.read_bytes() for p in d.iterdir()}
    (d / "stray.bin").write_bytes(b"x")
    d2, side2, cside2 = make_view(cs, build, "L3-M", tmp_path)
    assert d2 == d and (side2, cside2) == (side, cside)
    assert {p.name: p.read_bytes() for p in d.iterdir()} == snap
    again = cc.build_unit(*make_unit(), HIER)  # a unit rebuilt from scratch, in another data directory
    d3, side3, cside3 = make_view(pick(again), again, "L3-M", tmp_path / "other")
    assert {p.name: p.read_bytes() for p in d3.iterdir()} == snap and (side3, cside3) == (side, cside)


def test_an_empty_source_text_builds(build, cs, tmp_path):
    d, _, _ = make_view(cs, build, "L2-R", tmp_path, source_pt="")
    assert json.loads(files(d)[("source_pt", "")]) == {str(MED): ""}


def test_test_partition_is_sealed_and_bad_arguments_touch_nothing(build, cs, tmp_path, monkeypatch):
    monkeypatch.setenv("HAB_DATA_DIR", str(tmp_path / "gate"))  # the gate stats its record here, not in the real one
    with pytest.raises(SealedError):
        make_view(cs, build, "L3-R", tmp_path, partition="test")
    with pytest.raises(SealedError):  # the gate answers before any argument is checked
        make_view(cs, build, "not-a-view", tmp_path, partition="test", k=7)
    for name, k in (("L1", None), ("N1", None), ("L2-R-A1", None), ("L3-R-A3", None), ("L2-R", 1), ("L2-M", 0),
                    ("L3-R", 4), ("L3-R", -1)):
        with pytest.raises(ValueError):
            make_view(cs, build, name, tmp_path, k=k)
    assert list(tmp_path.iterdir()) == []


# ---------------------------------------------------------------------- opaque labels and leaks


def test_labels_follow_the_hmac_order_of_the_call_ids(build, cs, tmp_path):
    _, side, cside = make_view(cs, build, "L3-R", tmp_path)
    ids = [r.call_id for r in build.draw.valid_references]
    expected = sorted(ids, key=lambda i: hid(KEY, "ref-label", side.vid, i))  # not the draw order, not the repetition
    assert cside.labels == tuple((f"r{n}", i) for n, i in enumerate(expected, 1))
    assert vc.CampaignViewSide.from_json(cside.to_json()) == cside


def test_no_realization_id_outside_the_label_maps_and_none_of_an_evaluation(build, cs, tmp_path):
    vids = {name: make_view(cs, build, name, tmp_path)[1].vid for name in vc.CAMPAIGN_VIEWS}
    terms = [f"{prefix}{tag}" for tag in TAGS for prefix in ("CANARYCALL", "CANARYUUID", "CANARYREQ", "CANARYPARENT")]
    hits = scan_leaks(tmp_path, terms)
    maps = {f"truth/dev/campaign_views/{vids[n]}.json" for n in ("L3-R", "L3-M")}
    assert {label for label, _ in hits} == maps  # not the views, not the broker sides, not the L2 label maps
    assert {term for _, term in hits} == {"CANARYCALLRA", "CANARYCALLRB", "CANARYCALLRC"}  # the kept references


@pytest.mark.parametrize("name", vc.CAMPAIGN_VIEWS)
def test_views_carry_no_role_block_repetition_profile_or_patch_id(build, cs, tmp_path, name):
    c = cs.contrast
    d, _, _ = make_view(cs, build, name, tmp_path)
    terms = ["reference", "evaluation", "block", "repetition", "profile", "commercial", "open_weights", "gtoy",
             c.cid, c.group, cs.rho, build.rho.id, "patch:", "semisynthetic", "realization", "realizacao",
             "variabilidade", "campaign_origin", "pilot-01", str(cc.SEED), "CANARY"]
    assert scan_leaks(d, terms) == []


@pytest.mark.parametrize("name", vc.CAMPAIGN_VIEWS)
def test_campaign_leak_scan_is_clean_and_covers_every_realization(build, cs, tmp_path, name):
    d, _, _ = make_view(cs, build, name, tmp_path)
    terms = vc.campaign_leak_terms(cs, build, name, source_pt=SOURCE_PT)
    assert scan_leaks(d, terms) == []
    c = cs.contrast
    assert {c.cid, c.group, cs.rho, "patch:", "semisynthetic", "scenario_family", "subfamily", str(cc.SEED), name,
            *vc.ALWAYS_TERMS, *vc.CONTEXT_TERMS} <= set(terms)
    assert {i for r in build.unit.realizations for i in r.ids if len(i) >= 4} <= set(terms)
    assert SHORT_ID not in terms and all(len(t) >= 4 for t in terms)
    (d / "planted.bin").write_bytes(b"... CanaryCallEA ...")
    assert scan_leaks(d, terms) == [("planted.bin", "CANARYCALLEA")]


def test_context_terms_are_scanned_only_when_the_public_texts_lack_them(build, cs):
    plain = vc.campaign_leak_terms(cs, build, "L3-R", source_pt=SOURCE_PT)
    assert set(vc.CONTEXT_TERMS) <= set(plain)
    said = vc.campaign_leak_terms(cs, build, "L3-R", source_pt="Evaluation of the REFERENCE dose; Commercial_T0 users")
    assert not {"reference", "evaluation", "commercial"} & set(said)  # case-insensitive substring
    # structural names are scanned even when a text happens to contain them
    assert {"commercial_t0", "open_weights", "acm_isolated", "full_pipeline", "translation_isolated"} <= set(said)
    # a word in the text of any realization of the unit counts, used or not
    spare = tuple(dataclasses.replace(r, translation_en=f"{r.translation_en} commercial full_pipeline")
                  if r.call_id == "CANARYCALLED" else r for r in build.unit.realizations)
    other = dataclasses.replace(build, unit=dataclasses.replace(build.unit, realizations=spare))
    terms = vc.campaign_leak_terms(cs, other, "L3-R", source_pt=SOURCE_PT)
    assert "commercial" not in terms and {"full_pipeline", "acm_isolated", "translation_isolated"} <= set(terms)


def test_a_role_word_the_texts_use_is_not_a_leak_but_every_other_word_still_is(tmp_path):
    b = cc.build_unit(*make_unit(words="evaluation"), HIER)
    sc = pick(b)
    d, _, _ = make_view(sc, b, "L3-M", tmp_path)
    assert scan_leaks(d, ["evaluation"])  # the public translations say it
    terms = vc.campaign_leak_terms(sc, b, "L3-M", source_pt=SOURCE_PT)
    assert "evaluation" not in terms and "reference" in terms
    assert scan_leaks(d, terms) == []


# ---------------------------------------------------------------------- red team


def test_a_method_cannot_open_the_label_map(build, cs, tmp_path, monkeypatch):
    d, side, _ = make_view(cs, build, "L3-R", tmp_path)
    canary = vc.campaign_side_path("dev", side.vid, tmp_path)
    content = canary.read_text()
    assert "CANARYCALLR" in content
    monkeypatch.setenv("HAB_TEST_CANARY", str(canary))
    env = BrokerEnv(side, cs.contrast, build.evidence_a, HIER, d, "R-A", 16)
    out = run_isolated("habench.env.testing_methods:OpenCanary", env, queries_of(cs), view_dir=d,
                       truth_root=tmp_path / "truth")
    assert out.error and "PermissionError" in out.error
    assert out.explanations and all(e.state == OutputState.FALHA_DE_EXECUCAO for e in out.explanations.values())
    seen = out.error + "".join(repr(e) for e in out.explanations.values())
    assert content not in seen and "CANARYCALL" not in seen


def test_mv_reads_the_reference_finals_of_the_l3_view_through_the_isolated_runner(build, cs, tmp_path):
    e11 = next(qid for qid, key in cs.scenario.queries if key.code[:3] == "E11")  # absent in x0, present in x1
    outs = {}
    for name in ("L2-R", "L3-R"):
        d, side, _ = make_view(cs, build, name, tmp_path)
        env = BrokerEnv(side, cs.contrast, build.evidence_a, HIER, d, "R-A", 16)
        outs[name] = run_isolated("habench.methods.mv:MV1", env, queries_of(cs), view_dir=d,
                                  truth_root=tmp_path / "truth")
        assert outs[name].error is None
    e = outs["L3-R"].explanations[e11]
    assert e.state == OutputState.COMPATIVEL_COM_VARIABILIDADE  # two of the three references reproduce x1's state
    assert {"refs=3", "reproduz_x1=2", "theta=1"} <= set(e.notes)
    assert not any(n.startswith("refs=") for x in outs["L2-R"].explanations.values() for n in x.notes)
    assert outs["L2-R"].explanations[e11].state != OutputState.COMPATIVEL_COM_VARIABILIDADE
    assert outs["L3-R"].meter.bytes_read > outs["L2-R"].meter.bytes_read  # it read the three reference finals
