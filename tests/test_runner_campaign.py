"""Campaign batches end to end on toy units (docs/campanha/spec_h2.md §§15-16): runner → truth → L2/L3 views →
isolated M and MV runs → the batch analysis and its checks."""

import json
import shutil

import pytest
from test_campaign_contrasts import HIER, MED, A, B, ents, l2

from habench.campaign.h2_matrix import cal_cells
from habench.campaign.realizations import ACM_ISOLATED, EVALUATION, OK, PIPELINE, REFERENCE, Realization, Unit
from habench.eval import h2, h2_batch, h2_manifest
from habench.eval.h2 import Arm
from habench.oracle import toy
from habench.runner import campaign as rc
from habench.types import SealedError
from habench.views import layout

GROUP = "gtoy"


def realization(call_id, role, rep, level2, *, condition=PIPELINE, profile="commercial"):
    iso = condition == ACM_ISOLATED
    return Realization(call_id=call_id, condition=condition, group=GROUP, med=MED, profile=None if iso else profile,
                       repetition=rep, block=rep, role=role, status=OK, uuid=f"uuid-{call_id}", level2=level2,
                       translation_en=None if iso else f"english text {rep}", submitted_text=f"submitted text {rep}",
                       model_version=toy.MODEL_VERSION, ids=(f"uuid-{call_id}", call_id))


def toy_units(partition="cal"):
    """Two pipeline units whose pair differs at level 2 (ρ) and an ACM-isolated unit without variation."""
    out = []
    for profile in ("commercial", "open_weights"):
        rs = [realization(f"{profile[:4]}r{i}", REFERENCE, i, x, profile=profile)
              for i, x in enumerate((A, B, l2(ents(0.62))))]
        es = [realization(f"{profile[:4]}e{i}", EVALUATION, 3 + i, x, profile=profile) for i, x in enumerate((A, B))]
        out.append(Unit(partition, GROUP, MED, PIPELINE, profile, tuple(rs + es)))
    iso = [realization(f"isor{i}", REFERENCE if i < 3 else EVALUATION, i, A, condition=ACM_ISOLATED)
           for i in range(5)]
    out.append(Unit(partition, GROUP, MED, ACM_ISOLATED, None, tuple(iso)))
    return out


def run_batch(data_dir, name="toy"):
    batch = rc.CampaignBatch("cal", name, data_dir, HIER, "cal", texts=lambda med: "texto de origem em português")
    return batch, batch.run(toy_units(), shard=(0, 1), groups=[GROUP])


@pytest.fixture(scope="module")
def ran(tmp_path_factory):
    data = tmp_path_factory.mktemp("h2data")
    batch, counts = run_batch(data)
    return data, batch, counts


def test_data_dir_refusals(tmp_path):
    for bad in (layout.DATA_DIR, layout.DATA_DIR / "truth", layout.DATA_DIR / "campaign", rc.REPO,
                rc.REPO / "repro"):
        with pytest.raises(ValueError, match="refusing data dir"):
            rc.check_data_dir(bad)
    assert rc.check_data_dir(rc.H2_ROOT) == rc.H2_ROOT.resolve()
    assert rc.check_data_dir(tmp_path) == tmp_path.resolve()


def test_test_partition_is_sealed(tmp_path):
    with pytest.raises(SealedError):
        rc.CampaignBatch("test", "x", tmp_path, HIER, "cal")


def test_batch_runs_every_cell_without_leaks_or_errors(ran):
    data, batch, counts = ran
    assert counts["units"] == 3 and counts["units_formed"] == 3
    assert counts["view_leaks"] == 0 and counts.get("errors", 0) == 0 and counts["contrasts"] > 0
    units = {p.stem: json.loads(p.read_text()) for p in (data / "truth" / "cal" / "units").glob("*.json")}
    assert units[f"{PIPELINE}__{GROUP}__commercial"]["rho"] is not None
    assert units[f"{ACM_ISOLATED}__{GROUP}__{ACM_ISOLATED}"]["rho"] is None
    cids = [c for u in units.values() for c in u["cids"]]
    assert len(cids) == len(set(cids)) == counts["contrasts"]  # unit-salted ids never collide
    for cid in cids:
        assert sorted(p.name for p in (data / "runs" / "cal" / "toy" / cid).glob("*.json")) == sorted(
            f"{c.name}.json" for c in cal_cells())
    assert not any((data / "views").rglob("manifest.json"))  # views deleted after their contrast


def test_resume_recomputes_nothing_and_a_stale_layer_is_refused(ran, tmp_path):
    data, batch, _ = ran
    outs = sorted((data / "runs" / "cal" / "toy").rglob("*__*.json"))
    before = {p: p.stat().st_mtime_ns for p in outs}
    run_batch(data)
    assert {p: p.stat().st_mtime_ns for p in outs} == before
    copy = tmp_path / "copy"
    shutil.copytree(data, copy)
    layer_path = next((copy / "truth" / "cal" / "campaign").glob("*.json"))
    layer = json.loads(layer_path.read_text())
    layer["level2_sha256"]["a"] = "0" * 64
    layer_path.write_text(json.dumps(layer))
    shutil.rmtree(copy / "runs")
    with pytest.raises(RuntimeError, match="stale campaign layer"):
        run_batch(copy)


def _stable(path):
    obj = json.loads(path.read_text())
    if isinstance(obj, dict):
        for k in ("meter", "truth_seconds"):
            obj.pop(k, None)
    return obj


def test_rerun_from_scratch_is_identical(ran, tmp_path):
    """Same key, fresh directory: truth, view sides, view manifests and outputs are equal (timings aside)."""
    data, _, _ = ran
    again = tmp_path / "again"
    (again / "truth").mkdir(parents=True)
    shutil.copy(data / "truth" / "hmac.key", again / "truth" / "hmac.key")
    run_batch(again)
    for sub in ("truth/cal", "runs/cal/toy"):
        a = {p.relative_to(data / sub): p for p in (data / sub).rglob("*.json") if "manifest.shard" not in p.name}
        b = {p.relative_to(again / sub): p for p in (again / sub).rglob("*.json") if "manifest.shard" not in p.name}
        assert a.keys() == b.keys() and a
        assert all(_stable(a[k]) == _stable(b[k]) for k in a), sub
    rep = h2_manifest.compare_rerun(data, again, "cal", "toy")  # the manifest's reproduction record
    for part in ("truth", "runs"):
        assert rep[part]["identical"] == rep[part]["present_in_original"] == rep[part]["files_rerun"] > 0


def test_batch_analysis_checks_pass_on_real_runs(ran):
    data, _, _ = ran
    sc = h2_batch.score_batch(h2_batch.batch_spec(data, "cal", "toy"))
    assert sc.checks.ok, sc.checks.to_json()
    n = sc.counts["contrasts"]
    assert sc.checks.compared["mv_l2_equals_m_l2"] == n  # mv1@L2-R against m@L2-R
    assert sc.checks.compared["offline_policy"] >= 3 * n and sc.checks.compared["m_part_of_mv_l3"] >= 3 * n
    assert sc.counts["executions"] == n * len(cal_cells()) and sc.counts["executions_missing"] == 0
    res = h2_batch.analyze(sc, B=200)
    assert all(v["equal_to_executed"] for v in res["policy_recomputation"].values())
    assert res["label"] == "exploratório (dev/cal)" and res["consistency_ok"]
    states = {r.state for r in sc.rows if r.view == "L3-R"}
    assert "compativel_com_variabilidade" in states  # the policy fires on the toy noise
    assert not any(r.state == "compativel_com_variabilidade" for r in sc.rows if r.view == "L2-R")


def test_missing_execution_is_scored_as_failure_and_never_as_no_attribution(ran, tmp_path):
    data, _, _ = ran
    copy = tmp_path / "copy"
    shutil.copytree(data, copy)
    layers = [json.loads(p.read_text()) for p in (copy / "truth" / "cal" / "campaign").glob("*.json")]
    null = next(x for x in layers if x["family"] == "N" and x["null_qualified"] and x["unit"]["profile"])
    (copy / "runs" / "cal" / "toy" / null["cid"] / "L3-R__R-A__b16__mv2.json").unlink()
    sc = h2_batch.score_batch(h2_batch.batch_spec(copy, "cal", "toy"))
    assert sc.counts["executions_missing"] == 1 and sc.checks.ok  # missing, counted, never compared
    lost = [r for r in sc.rows if r.cid == null["cid"] and r.method == "mv2"]
    assert lost and all(r.outcome == "falha" and r.reason == "missing_output" for r in lost)
    (g,) = h2.group_stats(h2.pair_rows(sc.rows, Arm("m", "L2-R"), Arm("mv2", "L3-R")))
    assert g.excluded == 1  # the unit of that N contrast leaves (i), counted
    res = h2_batch.analyze(sc, B=100)
    assert res["comparisons"]["mv2|L2-R×L3-R|b16"]["h2"]["units_excluded_falha"] == 1
