"""Central unseal gate (confirmatory protocol §7.2) and its wiring.

Every test points HAB_DATA_DIR at a temp directory and uses a temp git repo; the real sealed list is never touched.
"""

import functools
import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
from test_campaign_fixtures import manifest_path
from test_oracle_truth import ex07_truth

from habench import seal
from habench.campaign.schedule import open_groups, read_manifest, select_groups
from habench.data import splits
from habench.oracle.truth import ContrastTruth, write_truth
from habench.scenarios import levels as scenario_levels
from habench.seal import is_open, require_open
from habench.types import SealedError
from habench.views import layout

LEVELS_TEXT = json.dumps({"levels": [0.575, 0.475, 0.95]})


@pytest.fixture(autouse=True)
def _fresh_cache():
    seal.cache_clear()
    yield
    seal.cache_clear()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          capture_output=True, text=True, check=True)
    return done.stdout.strip()


@dataclass
class Setup:
    repo: Path
    data: Path
    code_commit: str

    @property
    def record(self) -> Path:
        return self.data / "truth" / "sealed" / "unseal.json"

    @property
    def levels(self) -> Path:
        return self.data / "truth" / "sealed" / "test_levels.json"

    @property
    def manifest(self) -> Path:
        return self.repo / "repro" / "freeze_manifest.json"

    def write_record(self, **over) -> None:
        rec = {"preregistration": "osf.io/example", "date": "2026-10-01",
               "freeze_manifest_sha256": sha(self.manifest.read_bytes()),
               "sealed_levels_sha256": sha(self.levels.read_bytes())}
        rec.update(over)
        self.record.write_text(json.dumps({k: v for k, v in rec.items() if v is not None}), encoding="utf-8")

    def write_manifest(self, manifest: dict) -> None:
        """Rewrites the manifest and re-records its digest (repro/ is outside the frozen paths)."""
        self.manifest.write_text(json.dumps(manifest), encoding="utf-8")
        self.write_record()

    def reasons(self) -> list[str]:
        seal.cache_clear()
        return seal.gate_reasons(self.repo)


@pytest.fixture
def setup(tmp_path, monkeypatch) -> Setup:
    data = tmp_path / "data"
    monkeypatch.setenv("HAB_DATA_DIR", str(data))
    (data / "truth" / "sealed").mkdir(parents=True)
    repo = tmp_path / "repo"
    for name in ("src/a.py", "tests/t.py", "docs/d.md", "pyproject.toml", "uv.lock"):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(f"{name} v1\n", encoding="utf-8")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "code")
    code_commit = git(repo, "rev-parse", "HEAD")
    s = Setup(repo, data, code_commit)
    s.levels.write_text(LEVELS_TEXT, encoding="utf-8")
    (repo / "repro").mkdir()
    s.manifest.write_text(json.dumps({"code_commit": code_commit, "sealed_test_levels_sha256": sha(LEVELS_TEXT.encode())}),
                          encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "freeze manifest")  # HEAD != code_commit, as in the real freeze
    s.write_record()
    return s


def commit_all(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


# ---- closed without a record -------------------------------------------------------------------------


def test_test_partition_is_closed_and_dev_cal_open(tmp_path, monkeypatch):
    data = tmp_path / "empty"
    data.mkdir()
    monkeypatch.setenv("HAB_DATA_DIR", str(data))
    assert is_open("dev") and is_open("cal") and not is_open("test")
    require_open("dev")
    with pytest.raises(SealedError, match="no unseal record at .*unseal.json"):
        require_open("test")
    assert list(data.iterdir()) == []


# ---- open ---------------------------------------------------------------------------------------------


def test_matching_setup_is_open(setup):
    assert setup.reasons() == []
    assert git(setup.repo, "rev-parse", "HEAD") != setup.code_commit


def test_docs_only_commit_after_manifest_keeps_it_open(setup):
    (setup.repo / "docs" / "d.md").write_text("changed docs\n", encoding="utf-8")
    (setup.repo / "docs" / "new.md").write_text("new\n", encoding="utf-8")
    commit_all(setup.repo, "docs")
    assert setup.reasons() == []


# ---- closing reasons ----------------------------------------------------------------------------------


def only(reasons: list[str], fragment: str) -> None:
    assert len(reasons) == 1 and fragment in reasons[0], reasons


def test_invalid_json_record(setup):
    setup.record.write_text("{not json", encoding="utf-8")
    only(setup.reasons(), "is not readable JSON")


def test_record_not_an_object(setup):
    setup.record.write_text("[1, 2]", encoding="utf-8")
    only(setup.reasons(), "is not a JSON object")


@pytest.mark.parametrize("field", seal.UNSEAL_FIELDS)
def test_record_missing_field(setup, field):
    setup.write_record(**{field: None})
    reasons = setup.reasons()
    assert any(f"unseal record lacks {field}" in r for r in reasons), reasons


def test_freeze_manifest_digest_mismatch(setup):
    setup.write_record(freeze_manifest_sha256="0" * 64)
    only(setup.reasons(), "freeze_manifest_sha256 '" + "0" * 64 + "' is not the sha256 of")


def test_sealed_levels_digest_mismatch(setup):
    setup.write_record(sealed_levels_sha256="1" * 64)
    only(setup.reasons(), "sealed_levels_sha256 '" + "1" * 64 + "' is not the sha256 of the sealed list")


def test_sealed_list_differs_from_manifest(setup):
    setup.levels.write_text(json.dumps({"levels": [0.575, 0.99]}), encoding="utf-8")
    setup.write_record()  # the record follows the file, the manifest does not
    only(setup.reasons(), "is not the one in repro/freeze_manifest.json")


def test_sealed_list_missing(setup):
    setup.levels.unlink()
    only(setup.reasons(), "sealed list ")
    assert "is missing" in setup.reasons()[0]


def test_manifest_missing(setup):
    setup.manifest.unlink()
    reasons = setup.reasons()
    assert reasons == ["repro/freeze_manifest.json is missing"]


def test_manifest_without_code_commit(setup):
    setup.write_manifest({"sealed_test_levels_sha256": sha(LEVELS_TEXT.encode())})
    only(setup.reasons(), "has no code_commit")


def test_manifest_not_json(setup):
    setup.manifest.write_text("{oops", encoding="utf-8")
    setup.write_record()
    only(setup.reasons(), "is not valid JSON")


def test_unknown_code_commit(setup):
    setup.write_manifest({"code_commit": "0" * 40, "sealed_test_levels_sha256": sha(LEVELS_TEXT.encode())})
    only(setup.reasons(), f"code_commit {'0' * 40} is not a commit of")


def test_committed_change_under_src_after_code_commit(setup):
    (setup.repo / "src" / "a.py").write_text("changed\n", encoding="utf-8")
    commit_all(setup.repo, "code change")
    only(setup.reasons(), "code differs from code_commit")
    assert "src/a.py" in setup.reasons()[0]


def test_uncommitted_change_to_tracked_test_file(setup):
    (setup.repo / "tests" / "t.py").write_text("dirty\n", encoding="utf-8")
    only(setup.reasons(), "uncommitted changes in frozen paths: tests/t.py")


def test_untracked_new_file_under_src(setup):
    (setup.repo / "src" / "new.py").write_text("x = 1\n", encoding="utf-8")
    only(setup.reasons(), "uncommitted changes in frozen paths: src/new.py")


def test_uv_lock_change(setup):
    (setup.repo / "uv.lock").write_text("other\n", encoding="utf-8")
    commit_all(setup.repo, "lock")
    only(setup.reasons(), "code differs from code_commit")
    assert "uv.lock" in setup.reasons()[0]


def test_several_reasons_are_all_reported(setup):
    setup.write_record(freeze_manifest_sha256="0" * 64, sealed_levels_sha256="1" * 64)
    (setup.repo / "src" / "new.py").write_text("x = 1\n", encoding="utf-8")
    assert len(setup.reasons()) == 3


# ---- status CLI ---------------------------------------------------------------------------------------


def test_status_closed_and_open(setup, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(seal, "REPO", setup.repo)
    # gate_reasons binds its default repo at import time: bind the temp repo explicitly
    monkeypatch.setattr(seal, "gate_reasons", functools.partial(seal.gate_reasons, setup.repo))
    setup.write_record(freeze_manifest_sha256="0" * 64)
    assert seal.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "test: closed" in out and "dev, cal: open" in out
    assert "freeze_manifest_sha256" in out and "OPEN" not in out
    setup.write_record()
    seal.cache_clear()
    assert seal.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "test: OPEN" in out and "  - " not in out


@pytest.mark.parametrize("argv", [[], ["other"], ["status", "x"]])
def test_status_bad_argv(argv, capsys):
    assert seal.main(argv) == 2
    assert "usage" in capsys.readouterr().err


# ---- wiring ---------------------------------------------------------------------------------------------


@pytest.fixture
def gate_open(monkeypatch):
    monkeypatch.setattr(seal, "gate_reasons", lambda repo=seal.REPO: [])


@pytest.fixture
def gate_closed(tmp_path, monkeypatch):
    data = tmp_path / "nodata"
    data.mkdir()
    monkeypatch.setenv("HAB_DATA_DIR", str(data))


def a_test_med() -> int:
    return splits._manifest()[0]["test"][0]


def test_wiring_gate_open(gate_open):
    assert is_open("test")
    require_open("test")
    assert layout.check_partition("test") == "test"
    scenario_levels.check_partition("test")
    med = a_test_med()
    splits.check_not_sealed([med])
    assert med in splits.meds_in("test")
    with pytest.raises(SealedError, match="sealed test partition in a dev generation"):
        splits.check_not_sealed([med], partition="dev")


def test_campaign_stays_sealed_with_gate_open(gate_open):
    rows, _ = read_manifest(manifest_path())
    with pytest.raises(SealedError):
        open_groups(rows, ["dev", "test"])
    test_ids = [r.group_id for r in rows if r.partition == "test"]
    assert test_ids
    with pytest.raises(SealedError):
        select_groups(rows, test_ids)


def test_wiring_gate_closed(gate_closed):
    with pytest.raises(SealedError, match="no unseal record"):
        layout.check_partition("test")
    with pytest.raises(SealedError, match="no unseal record"):
        scenario_levels.check_partition("test")
    with pytest.raises(SealedError, match="no unseal record"):
        splits.meds_in("test")
    with pytest.raises(SealedError, match="no unseal record"):
        splits.check_not_sealed([a_test_med()])
    assert layout.check_partition("dev") == "dev"
    scenario_levels.check_partition("dev")


def test_write_truth_test_partition(gate_closed, tmp_path, monkeypatch):
    t = ex07_truth()
    sealed = ContrastTruth(t.contrast, "test", t.scenario_family, t.queries, t.necessity)
    out = tmp_path / "x.json"
    with pytest.raises(SealedError, match="no unseal record"):
        write_truth(sealed, out)
    assert not out.exists()
    monkeypatch.setattr(seal, "gate_reasons", lambda repo=seal.REPO: [])
    write_truth(sealed, out)
    assert out.exists()


def test_frozen_input_changed_after_the_freeze_closes_it(setup):
    calib = setup.repo / "repro" / "calibration.json"
    calib.write_text('{"value": "m"}\n', encoding="utf-8")
    only(setup.reasons(), "repro/calibration.json is not the file recorded in")  # absent from the manifest
    manifest = json.loads(setup.manifest.read_text(encoding="utf-8"))
    setup.write_manifest(manifest | {"files": {"repro/calibration.json": sha(calib.read_bytes())}})
    commit_all(setup.repo, "calibration recorded at the freeze")
    assert setup.reasons() == []
    calib.write_text('{"value": "m_lenient"}\n', encoding="utf-8")  # a parameter edit is not docs-only
    only(setup.reasons(), "repro/calibration.json is not the file recorded in")


def test_hmac_key_other_than_the_frozen_one_closes_it(setup):
    key = setup.data / "truth" / "hmac.key"
    key.write_bytes(b"k" * 32)
    only(setup.reasons(), "is not the key recorded in")
    manifest = json.loads(setup.manifest.read_text(encoding="utf-8"))
    setup.write_manifest(manifest | {"hmac_key_sha256": sha(key.read_bytes())})
    commit_all(setup.repo, "key recorded at the freeze")
    assert setup.reasons() == []
    key.write_bytes(b"x" * 32)
    only(setup.reasons(), "is not the key recorded in")
