"""The H2 phase leaves the frozen core and the main session's collection code byte-identical (lead ι brief)."""

import json
import shutil
from pathlib import Path

import pytest

from habench.campaign import h2_guard

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "repro" / "h2_frozen_core.json"


def test_working_tree_matches_the_frozen_core_manifest():
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert m["core_commit"] == h2_guard.FROZEN_BASE
    assert m["collection_commit"] == h2_guard.COLLECTION_BASE
    assert len(m["core"]) > 200 and m["collection"]
    assert h2_guard.check_frozen_core(REPO, m) == []


def test_core_covers_the_study_b_method_and_scoring_code():
    core = json.loads(MANIFEST.read_text(encoding="utf-8"))["core"]
    for path in ("src/habench/methods/m.py", "src/habench/env/broker.py", "src/habench/oracle/truth.py",
                 "src/habench/eval/score.py", "src/habench/eval/stats.py", "src/habench/views/profiles.py",
                 "src/habench/types.py", "src/habench/seal.py", "docs/SPEC.md", "tests/data/spec_examples.json",
                 "repro/calibration.json"):
        assert path in core, path


@pytest.mark.skipif(shutil.which("git") is None or not (REPO / ".git").exists(), reason="needs the git checkout")
def test_manifest_is_rebuilt_from_the_base_commits():
    assert h2_guard.frozen_core(REPO) == json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_check_reports_a_changed_file(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    m = {"core": {"a.txt": "0" * 64, "gone.txt": "0" * 64}, "collection": {}}
    assert h2_guard.check_frozen_core(tmp_path, m) == ["core: changed a.txt", "core: missing gone.txt"]


def test_listing_never_enters_sealed_or_test_subtrees(tmp_path):
    (tmp_path / "truth" / "sealed").mkdir(parents=True)
    (tmp_path / "truth" / "sealed" / "secret.json").write_text("{}")
    (tmp_path / "truth" / "cal" / "contrasts").mkdir(parents=True)
    (tmp_path / "truth" / "cal" / "contrasts" / "c1.json").write_text("{}")
    (tmp_path / "truth" / "hmac.key").write_bytes(b"k" * 32)
    (tmp_path / "views" / "test").mkdir(parents=True)
    (tmp_path / "views" / "test" / "v.bin").write_text("x")
    a = h2_guard.study_b_listing(tmp_path)
    flat = json.dumps(a)
    assert "secret" not in flat and "v.bin" not in flat
    assert a["not_entered"]["truth/sealed"] and a["not_entered"]["views/test"]
    assert a["trees"]["truth"]["truth/cal"]["files"] == 1
    assert h2_guard.listing_diff(a, h2_guard.study_b_listing(tmp_path)) == []
    (tmp_path / "truth" / "cal" / "contrasts" / "c2.json").write_text("{}")
    assert h2_guard.listing_diff(a, h2_guard.study_b_listing(tmp_path)) != []
