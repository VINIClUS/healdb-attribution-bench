import json
from dataclasses import dataclass, replace

import pytest

from habench.oracle import toy
from habench.oracle.contrast import make_contrast
from habench.oracle.truth import CellSpec
from habench.pipeline.catalog import V1
from habench.pipeline.evidence import JsonEdit, Patch
from habench.runner.batch import PATCHED_HISTORIES, Batch, IdentConfig
from habench.runner.matrix import METHODS
from habench.views.layout import hid
from habench.types import SYSTEM_ICD10_WHO, AssocKey, SealedError
from habench.views.build import Texts

HIER = toy.hierarchy()
MED = 930_000_001


@dataclass(frozen=True)
class Sc:
    contrast: object
    family: str
    subfamily: str
    queries: tuple
    inclusion: dict
    notes: tuple = ()


def _setup():
    ev = toy.evidence({MED: toy.response([toy.entity(1, 0.58, [("C61", 0.9)])])})
    c = make_contrast("cbatch", "g", [MED], "who", V1, V1.with_(ent_thr=0.55), check_sealed=False)
    key = AssocKey(MED, SYSTEM_ICD10_WHO, HIER.version, "C61")
    sc = Sc(c, "F", "ent_thr", (("q1", key),), {"q1": 1.0})
    return ev, sc


def test_batch_runs_resumes_and_scores_nothing_itself(tmp_path):
    ev, sc = _setup()
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("m", "b3"))
    counts = b.run([sc])
    assert counts["contrasts"] == 1 and counts["errors"] == 0
    assert counts["cells_run"] + counts["cells_equivalent"] == len(b.cells_for(sc))
    outs = sorted((tmp_path / "runs" / "dev" / "t" / "cbatch").glob("*.json"))
    assert outs
    rec = json.loads(next(p for p in outs if p.name == "L2-M__R-A__b64__m.json").read_text())
    assert rec["explanations"]["q1"]["state"] == "explicacao_verificada"
    assert rec["explanations"]["q1"]["families"] == [[["ent_thr"]]]
    assert (tmp_path / "truth" / "dev" / "contrasts" / "cbatch.json").exists()
    assert not list((tmp_path / "views").rglob("*cbatch*"))  # the cid never names a view file
    before = {p: p.stat().st_mtime_ns for p in outs}
    b.run([sc])  # resume: nothing is recomputed
    assert {p: p.stat().st_mtime_ns for p in outs} == before


def test_stale_truth_is_refused(tmp_path):
    ev, sc = _setup()
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("b0",))
    b.run([sc])
    changed = make_contrast("cbatch", "g", [MED], "who", V1, V1.with_(ent_thr=0.65), check_sealed=False)
    with pytest.raises(RuntimeError, match="stale truth"):
        b.truth(replace(sc, contrast=changed), [])


def test_views_are_deleted_after_the_contrast_and_their_manifests_kept(tmp_path):
    ev, sc = _setup()
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("b0",))
    counts = b.run([sc])
    assert counts["views"]["built"] == counts["views"]["deleted"] > 0
    assert counts["views"]["high_water_bytes"] > 0
    assert not [p for p in (tmp_path / "views" / "dev").iterdir()]
    kept = sorted((tmp_path / "truth" / "dev" / "view_manifests").glob("*.json"))
    assert len(kept) == counts["views"]["built"]
    rec = json.loads(kept[0].read_text())
    assert rec["cid"] == "cbatch" and len(rec["manifest_sha256"]) == 64 and rec["manifest"]["artifacts"]
    assert b.run([sc])["views"]["built"] == 0  # resume: a finished contrast builds no view


def test_manifest_records_the_batch_and_each_attempt(tmp_path):
    ev, sc = _setup()
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("b0",), seed=7,
              info_fraction=0.5, ident=IdentConfig(1.0))
    b.run([sc], shard=(1, 3), groups=["g"])
    b.run([sc], shard=(1, 3), groups=["g"])
    m = json.loads((tmp_path / "runs" / "dev" / "t" / "manifest.shard-1-of-3.json").read_text())
    assert (m["partition"], m["seed"], m["groups"], m["shard"], m["info_fraction"]) == (
        "dev", 7, ["g"], {"index": 1, "count": 3}, 0.5)
    assert m["ident"]["time_budget"] == 1.0 and m["ident"]["L"] == 2
    assert [a["status"] for a in m["attempts"]] == ["done", "done"]
    a = m["attempts"][0]
    assert a["start"] <= a["end"] and "commit" in a["code"] and "na_structural_patch" in a
    other = Batch("dev", "t", ev, HIER, {}, data_dir=tmp_path, methods=("b0",), seed=8)
    with pytest.raises(RuntimeError, match="different settings"):
        other.run([sc], shard=(1, 3), groups=["g"])


def test_identification_only_for_the_sample_and_the_truth_follows_the_setting(tmp_path):
    ev, sc = _setup()
    texts = {MED: Texts("pt", "en", "en")}
    off = Batch("dev", "t", ev, HIER, texts, data_dir=tmp_path, methods=("m",), info_fraction=1.0)
    meta = off.truth(sc, off.cells_for(sc))
    assert meta["ident_setting"] is None and meta["ident"]["u_cells_out_of_truth"] == meta["ident"]["u_cells"] > 0
    on = Batch("dev", "t", ev, HIER, texts, data_dir=tmp_path, methods=("m",), info_fraction=1.0,
               ident=IdentConfig(1.0))
    meta = on.truth(sc, on.cells_for(sc))  # a different setting rebuilds the truth
    assert meta["ident_setting"]["time_budget"] == 1.0 and meta["ident"]["sampled"]
    assert meta["ident"]["u_cells_out_of_truth"] < meta["ident"]["u_cells"]
    assert sum(meta["ident"]["states"].values()) + meta["ident"]["u_cells_out_of_truth"] == meta["ident"]["u_cells"]
    assert sum(meta["ident"]["unsupported"].values()) == meta["ident"]["u_cells_out_of_truth"]
    assert on.truth(sc, on.cells_for(sc)) == meta  # same setting: reused
    outside = Batch("dev", "t", ev, HIER, texts, data_dir=tmp_path, methods=("m",), info_fraction=0.0,
                    ident=IdentConfig(1.0))
    assert outside.truth(sc, outside.cells_for(sc))["ident_setting"] is None  # not in the sample: no U


def test_time_budget_setting_is_the_record_of_older_batches():
    # cal-v1's manifests and truth metas hold exactly this record: resuming must not rebuild their truth
    assert IdentConfig(2.0).setting() == {"L": 2, "lift_attempts": 5, "max_bundles": 50000, "max_dev": 1,
                                         "reps_per_class": 1, "time_budget": 2.0}
    assert IdentConfig(None, work_budget=7).setting()["work_budget"] == 7
    for bad in ((None, None), (1.0, 7)):
        with pytest.raises(ValueError, match="exactly one"):
            IdentConfig(bad[0], work_budget=bad[1])


def test_manifest_and_truth_record_the_work_budget(tmp_path):
    ev, sc = _setup()
    ident = IdentConfig(None, work_budget=500)
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("m",),
              info_fraction=1.0, ident=ident)
    counts = b.run([sc])
    m = json.loads((tmp_path / "runs" / "dev" / "t" / "manifest.shard-0-of-1.json").read_text())
    assert m["ident"] == ident.setting() and (m["ident"]["time_budget"], m["ident"]["work_budget"]) == (None, 500)
    meta = json.loads((tmp_path / "truth" / "dev" / "scenarios" / "cbatch.json").read_text())
    assert meta["ident_setting"] == ident.setting()
    computed = [e for e in meta["ident"]["expansions"] if "memo_hit" not in e]
    assert computed and all(0 < e["work"] <= 500 for e in computed)
    assert counts["ident"]["expansions"]["work"] == sum(e["work"] for e in computed)
    timed = Batch("dev", "t", ev, HIER, {}, data_dir=tmp_path, methods=("m",), info_fraction=1.0,
                  ident=IdentConfig(500.0))
    with pytest.raises(RuntimeError, match="different settings"):
        timed.run([sc])


def test_k0_identification_is_written_and_read_back(tmp_path):
    from habench.oracle.truth import read_truth

    ev, sc = _setup()
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("m",),
              info_fraction=1.0, ident=IdentConfig(None, work_budget=500))
    meta = b.truth(sc, b.cells_for(sc))
    q = read_truth(tmp_path / "truth" / "dev" / "contrasts" / "cbatch.json").query("q1")
    over_u = {cell for cell, i in q.ident.items() if i.note != "U not needed (SPEC 8.4)"}
    assert over_u and set(q.ident_k0) == over_u
    assert meta["ident_setting"]["k0"] and "k0" in meta["ident"]["seconds"]
    assert meta["ident"]["expansions_k0"] and meta["ident"]["expansions_k0"] != meta["ident"]["expansions"]


def test_truths_without_k0_keep_their_bytes(tmp_path):
    ev, sc = _setup()
    texts = {MED: Texts("pt", "en", "en")}
    path = tmp_path / "truth" / "dev" / "contrasts" / "cbatch.json"
    off = Batch("dev", "t", ev, HIER, texts, data_dir=tmp_path, methods=("m",), info_fraction=0.0,
                ident=IdentConfig(None, work_budget=500))
    off.truth(sc, off.cells_for(sc))  # not in the sample: no U, no K = ∅
    none = Batch("dev", "t", ev, HIER, texts, data_dir=tmp_path / "a", methods=("m",), info_fraction=0.0)
    none.truth(sc, none.cells_for(sc))
    assert path.read_bytes() == (tmp_path / "a" / "truth" / "dev" / "contrasts" / "cbatch.json").read_bytes()
    assert "ident_k0" not in path.read_text()
    timed = Batch("dev", "t2", ev, HIER, texts, data_dir=tmp_path / "b", methods=("m",), info_fraction=1.0,
                  ident=IdentConfig(5.0))
    meta = timed.truth(sc, timed.cells_for(sc))  # the time budget reproduces the older truths: no K = ∅
    assert "ident_k0" not in (tmp_path / "b" / "truth" / "dev" / "contrasts" / "cbatch.json").read_text()
    assert "expansions_k0" not in meta["ident"] and timed.cache_k0 is None


def test_cli_budget_options():
    from habench.runner.__main__ import IDENT_WORK, ident_config, main

    assert ident_config(None, None) == IdentConfig(None, work_budget=IDENT_WORK)
    assert ident_config(1234, None) == IdentConfig(None, work_budget=1234)
    assert ident_config(None, 2.0) == IdentConfig(2.0)
    assert ident_config(0, None) is None and ident_config(None, 0.0) is None
    with pytest.raises(SystemExit) as e:
        main(["--partition", "dev", "--seed", "1", "--name", "x", "--ident-work", "5", "--ident-budget", "2"])
    assert e.value.code == 2  # mutually exclusive: the time budget is never mixed with the work budget


def test_patch_contrast_skips_cells_without_the_full_response(tmp_path):
    ev, sc = _setup()
    c = make_contrast("cpatch", "g", [MED], "who", V1, V1.with_(ent_thr=0.55),
                      patches=[Patch("p1", (JsonEdit(MED, ("Entities", 0, "Score"), 0.7),))], check_sealed=False)
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("m",),
              info_fraction=1.0)
    na: list = []
    run = b.cells_for(replace(sc, contrast=c), na)
    assert {"L1", "L2-R-A2", "L2-M-A2"} <= {x.view for x in na}
    assert all(not CellSpec.of(x.view, x.capability).full_response for x in na)
    assert all(CellSpec.of(x.view, x.capability).full_response for x in run)
    assert len(run) + len(na) == len(b.cells_for(sc))


def test_patched_contrast_identification_is_counted_as_unsupported(tmp_path):
    ev, sc = _setup()
    c = make_contrast("cpatch", "g", [MED], "who", V1, V1.with_(ent_thr=0.55),
                      patches=[Patch("p1", (JsonEdit(MED, ("Entities", 0, "Score"), 0.62),))], check_sealed=False)
    sc = replace(sc, contrast=c)
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("m",),
              info_fraction=1.0, ident=IdentConfig(1.0))
    mi = b.truth(sc, b.cells_for(sc))["ident"]
    assert mi["u_cells"] > 0 and mi["unsupported"] == {PATCHED_HISTORIES: mi["u_cells"]} and not mi["states"]


def test_methods_see_keyed_query_ids_and_outputs_keep_scenario_qids(tmp_path, monkeypatch):
    """Audit I5: the scenario qid is an unkeyed hash of the contrast; the method gets an HMAC id per view."""
    monkeypatch.setitem(METHODS, "echo", "habench.env.testing_methods:EchoQids")
    ev, sc = _setup()
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("echo",))
    b.keep_views = True
    b.run([sc])
    seen = {}
    for p in (tmp_path / "runs" / "dev" / "t" / "cbatch").glob("*.json"):
        rec = json.loads(p.read_text())
        if "explanations" not in rec:
            continue
        assert set(rec["explanations"]) == {"q1"}  # eval joins on the stored scenario qids
        shown = rec["explanations"]["q1"]["notes"][0].removeprefix("seen=")
        assert shown != "q1" and shown == "q" + hid(b.key, "query", rec["vid"], "q1")
        assert shown != "q" + hid(b"\0" * 32, "query", rec["vid"], "q1")  # not reproducible without the key
        stored = json.loads((tmp_path / "truth" / "dev" / "query_ids" / f"{rec['vid']}.json").read_text())
        assert stored == {shown: "q1"}
        seen[rec["vid"]] = shown
    assert len(seen) > 1 and len(set(seen.values())) == len(seen)  # unlinkable across views


def test_eval_scores_a_batch_run_with_keyed_query_ids(tmp_path):
    """Audit I5, the scoring side: eval joins on the stored scenario qids and still scores every cell."""
    from habench.eval import driver

    ev, sc = _setup()
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("m",))
    b.run([sc])
    truth_dir = tmp_path / "truth" / "dev"
    scoring = driver.score_batch(tmp_path / "runs" / "dev" / "t", driver.load_truths(truth_dir), truth_dir)
    rows = [r for r in scoring.rows if r["view"] == "L2-M" and r["capability"] == "R-A" and r["budget"] == 64]
    assert [(r["qid"], r["status"], r["state"]) for r in rows] == [("q1", "scored", "explicacao_verificada")]
    assert {r["qid"] for r in scoring.rows} == {"q1"} and scoring.records


def test_a_leaking_view_fails_the_contrast_and_is_counted(tmp_path):
    """Audit I1: every production view is scanned; a hit fails the contrast before any cell runs."""
    ev, sc = _setup()
    texts = {MED: Texts("bula cbatch", "en", "en")}  # the cid inside a text artifact
    b = Batch("dev", "t", ev, HIER, texts, data_dir=tmp_path, methods=("b0",), seed=20260930)
    counts = b.run([sc])
    assert counts["contrasts_failed_view_leak"] == 1 and counts["contrasts"] == 0
    assert counts["view_leaks"][0]["cid"] == "cbatch" and ["cbatch"] in [h[1:] for h in counts["view_leaks"][0]["hits"]]
    assert not (tmp_path / "runs" / "dev" / "t" / "cbatch").exists()
    assert not list((tmp_path / "views" / "dev").iterdir())
    clean = Batch("dev", "u", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("b0",),
                  seed=20260930)
    assert clean.run([sc])["contrasts_failed_view_leak"] == 0


def test_test_partition_is_sealed(tmp_path):
    ev, _ = _setup()
    with pytest.raises(SealedError):
        Batch("test", "t", ev, HIER, {}, data_dir=tmp_path)
    assert not (tmp_path / "truth").exists()
