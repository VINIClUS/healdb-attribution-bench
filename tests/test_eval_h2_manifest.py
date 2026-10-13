"""The H2 manifest (`repro/h2_manifest.json`): the phase files with their SHA-256, the commits from the collection
base, and the results read from the committed outputs. The rerun comparison is tested in test_runner_campaign.py."""

import hashlib
import json

from habench.campaign import h2_guard
from habench.eval import h2_manifest


def test_manifest_lists_every_phase_file_with_its_hash_and_not_itself(tmp_path):
    doc = h2_manifest.build(h2=tmp_path)  # no H2 data: data-dependent entries are None, never invented
    files = doc["files"]
    assert "repro/h2_manifest.json" not in files and "src/habench/eval/h2_sim.py" in files
    for name in ("src/habench/eval/h2.py", "src/habench/methods/mv.py", "docs/campanha/spec_h2.md"):
        assert files[name] == hashlib.sha256((h2_manifest.REPO / name).read_bytes()).hexdigest()
    assert doc["bases"] == {"frozen_core": h2_guard.FROZEN_BASE, "collection": h2_guard.COLLECTION_BASE}
    assert doc["commits"] and all(len(c["sha"]) == 40 for c in doc["commits"])
    assert doc["inputs"]["h2_hmac_key_sha256"] is None and doc["reproduction"] is None and doc["outputs"]["trees"] == {}
    assert "congelado" not in doc["label"].replace("não congelado", "")  # never labelled frozen


def test_results_come_from_the_committed_calibration_and_simulation():
    res = h2_manifest._results()
    cal = json.loads((h2_manifest.REPO / "repro" / "calibration_h2.json").read_text())
    assert res["theta"]["value"] == cal["value"]
    sim = json.loads((h2_manifest.REPO / "repro" / "analysis" / "h2_precision_sim.json").read_text())
    assert res["recommendation"]["classification"] == sim["recommendation"]["classification"]


def test_tree_digests_ignore_timings_and_shard_manifests_and_name_their_listing(tmp_path):
    runs = tmp_path / "runs" / "cal" / "h2-cal-v1"
    (runs / "c1").mkdir(parents=True)
    (runs / "c1" / "out.json").write_text(json.dumps({"state": "ok", "meter": {"cpu": 1.0}}))
    (runs / "c1" / "artifact.bin").write_bytes(b"\x00\x01")
    (runs / "manifest.shard-0.json").write_text("{}")
    first = h2_manifest.tree_listings(tmp_path)
    assert list(first) == ["runs/cal/h2-cal-v1"] and first["runs/cal/h2-cal-v1"].count("\n") == 2
    assert first["runs/cal/h2-cal-v1"].startswith("c1/artifact.bin\t" + hashlib.sha256(b"\x00\x01").hexdigest())
    (runs / "c1" / "out.json").write_text(json.dumps({"meter": {"cpu": 9.0}, "state": "ok"}))  # timing only
    (runs / "manifest.shard-0.json").write_text('{"seconds": 3}')
    assert h2_manifest.tree_listings(tmp_path) == first
    (runs / "c1" / "out.json").write_text(json.dumps({"state": "failed", "meter": {"cpu": 1.0}}))
    assert h2_manifest.tree_listings(tmp_path) != first
    tree = h2_manifest.build(h2=tmp_path, listings=first)["outputs"]["trees"]["runs/cal/h2-cal-v1"]
    assert tree["files"] == 2 and tree["sha256"] == hashlib.sha256(first["runs/cal/h2-cal-v1"].encode()).hexdigest()
    assert tree["listing"] == str(tmp_path / "digests" / "runs.cal.h2-cal-v1.tsv")
