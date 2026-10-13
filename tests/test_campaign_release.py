"""Study C release record (campaign.release) and the test-kind paths of the campaign CLI.

Every test uses a temp git repo and a temp HAB_DATA_DIR; the real sealed list, release directory and ledger are never
touched. The Study B sealed list of the temp data dir is unreadable (mode 000): verifying a release must not open it.
"""

import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from test_campaign_cli import FakeBackends
from test_campaign_fixtures import MANIFEST_CSV
import yaml

from habench import seal
from habench.campaign import cli, release
from habench.campaign.calls import Schedule
from habench.campaign.money import Ledger
from habench.campaign.release import (DATA_FILES, MANIFEST_FILES, PLAN_FILE, ReleaseRefused, VerifiedRelease,
                                      campaign_manifest, verify_release)
from habench.prov.records import Agent
from habench.prov.store import ProvStore
from habench.types import SealedError

CAMPAIGN = "c-test"
LEVELS_SHA = "5" * 64


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          capture_output=True, text=True, check=True)
    return done.stdout.strip()


def plan_dict(**over: Any) -> dict[str, Any]:
    d = {
        "region": "us-east-2",
        "acm_price": {"usd_per_unit": 0.0005, "unit_chars": 100, "min_units": 1},
        "token_prices": {"fake.model-a": {"input_usd_per_mtok": 1.0, "output_usd_per_mtok": 2.0}},
        "profiles": [{"name": "pa", "model_id": "fake.model-a", "temperature": None}],
        "max_tokens": 100,
        "cap_usd": 1.0,  # below the ledger's 1.5: a test run only proceeds under the release's cap
        "retry": {"max_attempts": 2, "backoff_s": 0.0, "retryable": ["ThrottlingException"]},
        "block_spacing_s": 0.0,
        "seed": 7,
        "smoke": {"texts": 1, "repetitions": 2},
        "pilot": {"texts": 2, "repetitions": 3, "references": 1, "blocks": 1},
        "price_source": "test fixture",
        "campaign_id": CAMPAIGN,
        "test": {"texts": 1, "repetitions": 3, "references": 2, "blocks": 1},  # one text: both roles need one block
    }
    d.update(over)
    return {k: v for k, v in d.items() if v is not None}


def write_snapshots(root: Path) -> Path:
    meds = [101, 102, 201, 301, 302, 303, 401]
    v2 = root / "snapshots" / "v2"
    v2.mkdir(parents=True)
    pq.write_table(pa.table({"id_medication": meds, "ds_text_submitted": [f"texto submetido {m}" for m in meds]}),
                   v2 / "hd_int_med_disease_api_response.parquet")
    pq.write_table(pa.table({"id_medication": meds, "ds_indication": [f"indicado para dor {m}" for m in meds]}),
                   v2 / "hd_translate_eng_leaflet_section.parquet")
    return root / "snapshots"


class Rel:
    """A repo frozen at `code_commit`, Study B opened, and the user's release of CAMPAIGN."""

    def __init__(self, tmp_path: Path) -> None:
        self.repo, self.data = tmp_path / "repo", tmp_path / "data"
        for name, text in (("src/a.py", "code\n"), ("scripts/campaign_watchdog.py", "# watchdog\n")):
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_text(text, encoding="utf-8")
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "code")
        self.code_commit = git(self.repo, "rev-parse", "HEAD")
        for name, text in (("docs/campanha/preregistro_estudo_c_teste.md", "pré-registro\n"),
                           (PLAN_FILE, yaml.safe_dump(plan_dict())), ("repro/split_manifest.csv", MANIFEST_CSV),
                           ("repro/freeze_manifest.json", json.dumps({"sealed_test_levels_sha256": LEVELS_SHA}))):
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_text(text, encoding="utf-8")
        self.snapshots = write_snapshots(self.data)
        self.write_manifest()
        self.sealed = self.data / "truth" / "sealed"
        self.sealed.mkdir(parents=True)
        self.levels = self.sealed / "test_levels.json"
        self.levels.write_text('{"levels": "sealed"}', encoding="utf-8")
        self.levels.chmod(0)
        self.write_unseal()
        self.ledger = self.data / "campaign" / "ledger.jsonl"
        ledger = Ledger(self.ledger)
        ledger.reserve(attempt_id="a1", run_id="pilot-x", usd=2.0, cap_usd=30.0, run_budget_usd=30.0)
        ledger.reconcile(attempt_id="a1", usd=1.5, basis="measured")
        self.record = release.release_path(self.data, CAMPAIGN)
        self.record.parent.mkdir(parents=True)
        self.write_record()

    @property
    def plan(self) -> Path:
        return self.repo / PLAN_FILE

    @property
    def manifest(self) -> Path:
        return self.repo / "repro" / "campaign_test_manifest.json"

    def write_manifest(self, **over: Any) -> None:
        m = {**campaign_manifest(self.repo, self.data, CAMPAIGN, self.code_commit), **over}
        self.manifest.write_text(json.dumps(m), encoding="utf-8")

    def write_unseal(self, **over: Any) -> None:
        rec = {"preregistration": "osf.io/b", "date": "2026-11-01",
               "freeze_manifest_sha256": sha((self.repo / "repro" / "freeze_manifest.json").read_bytes()),
               "sealed_levels_sha256": LEVELS_SHA, **over}
        (self.sealed / "unseal.json").write_text(json.dumps({k: v for k, v in rec.items() if v is not None}),
                                                 encoding="utf-8")

    def write_record(self, **over: Any) -> None:
        rec = {"campaign_id": CAMPAIGN, "preregistration": "osf.io/c", "date": "2026-11-02",
               "campaign_manifest_sha256": sha(self.manifest.read_bytes()), "code_commit": self.code_commit,
               "plan_sha256": sha(self.plan.read_bytes()), "run_ids": ["ctest-01"], "additional_usd": 20.0,
               "ledger_spent_usd_at_authorization": 1.5, "cap_usd": 21.5, **over}
        self.record.write_text(json.dumps({k: v for k, v in rec.items() if v is not None}), encoding="utf-8")

    def verify(self) -> VerifiedRelease:
        return verify_release(CAMPAIGN, repo=self.repo, data_dir=self.data, plan_path=self.plan,
                              ledger_path=self.ledger)

    def refused(self, fragment: str) -> list[str]:
        with pytest.raises(ReleaseRefused) as exc:
            self.verify()
        assert any(fragment in r for r in exc.value.reasons), exc.value.reasons
        return exc.value.reasons


@pytest.fixture
def rel(tmp_path: Path) -> Rel:
    if os.geteuid() == 0:
        pytest.skip("mode 000 does not stop root from reading the sealed list")
    return Rel(tmp_path)


def snapshot(*roots: Path) -> dict[Path, tuple[int, bytes | None]]:
    out = {}
    for root in roots:
        for p in sorted(root.rglob("*")):
            if ".git" in p.parts:
                continue
            mode = p.stat().st_mode
            readable = stat.S_ISREG(mode) and os.access(p, os.R_OK)
            out[p] = (mode, p.read_bytes() if readable else None)
    return out


# ---- accepted --------------------------------------------------------------------------------------------------


def test_valid_release_verifies_and_writes_nothing(rel: Rel) -> None:
    before = snapshot(rel.repo, rel.data)
    r = rel.verify()
    assert (r.campaign_id, r.code_commit, r.run_ids) == (CAMPAIGN, rel.code_commit, ("ctest-01",))
    assert (r.additional_usd, r.cap_usd) == (20.0, 21.5)
    assert r.record_sha256 == sha(rel.record.read_bytes()) and r.plan_sha256 == sha(rel.plan.read_bytes())
    assert snapshot(rel.repo, rel.data) == before


def test_spending_of_the_released_runs_keeps_it_valid(rel: Rel) -> None:
    ledger = Ledger(rel.ledger)
    ledger.reserve(attempt_id="t1", run_id="ctest-01", usd=0.5, cap_usd=21.5, run_budget_usd=20.0)
    rel.verify()  # a resumed run re-verifies with its own spending in the ledger


def test_a_verified_release_cannot_be_forged() -> None:
    with pytest.raises(ReleaseRefused) as exc:
        VerifiedRelease(CAMPAIGN, "r" * 64, "p" * 64, "c" * 40, ("ctest-01",), 1.0, 1.0, token=object())
    assert isinstance(exc.value, SealedError)


# ---- Study B first ---------------------------------------------------------------------------------------------


def test_refused_while_study_b_is_sealed(rel: Rel) -> None:
    (rel.sealed / "unseal.json").unlink()
    rel.refused("no Study B unseal record")


@pytest.mark.parametrize("over, fragment", [
    ({"freeze_manifest_sha256": "0" * 64}, "does not cite the sha256 of repro/freeze_manifest.json"),
    ({"sealed_levels_sha256": "0" * 64}, "does not cite the sealed list"),
    ({"preregistration": None}, "lacks preregistration"),
    ({"date": "2026-11-03"}, "predates the opening of Study B"),
])
def test_refused_with_an_invalid_study_b_record(rel: Rel, over: dict[str, Any], fragment: str) -> None:
    rel.write_unseal(**over)
    rel.refused(fragment)


def test_the_release_does_not_open_study_b(rel: Rel, monkeypatch: pytest.MonkeyPatch) -> None:
    """Seal isolation: with the code check forced open and a complete C release, Study B stays closed for the
    lack of its own record, and verifying the release creates nothing under truth/sealed."""
    monkeypatch.setenv("HAB_DATA_DIR", str(rel.data))
    monkeypatch.setattr(seal, "code_reasons", lambda repo, commit: [])
    (rel.sealed / "unseal.json").unlink()
    sealed_before = snapshot(rel.sealed)
    seal.cache_clear()
    assert seal.gate_reasons(rel.repo) == [f"no unseal record at {rel.sealed / 'unseal.json'}"]
    assert not seal.is_open("test")
    with pytest.raises(ReleaseRefused):
        rel.verify()
    rel.write_unseal()
    rel.verify()
    (rel.sealed / "unseal.json").unlink()
    seal.cache_clear()
    assert not seal.is_open("test")
    assert snapshot(rel.sealed) == sealed_before
    seal.cache_clear()


# ---- the record ------------------------------------------------------------------------------------------------


def test_refused_without_a_record(rel: Rel) -> None:
    rel.record.unlink()
    rel.refused("no Study C release record")


@pytest.mark.parametrize("field", ["campaign_id", "preregistration", "date", "campaign_manifest_sha256",
                                   "code_commit", "plan_sha256", "run_ids", "additional_usd",
                                   "ledger_spent_usd_at_authorization", "cap_usd"])
def test_refused_when_a_field_is_missing(rel: Rel, field: str) -> None:
    rel.write_record(**{field: None})
    rel.refused(f"release record lacks {field}")


def test_refused_for_another_campaign(rel: Rel) -> None:
    rel.write_record(campaign_id="other")
    rel.refused("names campaign 'other'")


def test_record_that_is_not_json_is_refused(rel: Rel) -> None:
    rel.record.write_text("{not json", encoding="utf-8")
    rel.refused("is not readable JSON")


def test_campaign_id_cannot_leave_the_release_directory(rel: Rel) -> None:
    with pytest.raises(ValueError):
        verify_release("../release/c-test", repo=rel.repo, data_dir=rel.data, plan_path=rel.plan,
                       ledger_path=rel.ledger)


# ---- manifest, code and plan -----------------------------------------------------------------------------------


def test_refused_when_the_manifest_hash_differs(rel: Rel) -> None:
    rel.write_record(campaign_manifest_sha256="0" * 64)
    rel.refused("campaign_manifest_sha256 is not the sha256")


def test_refused_when_a_listed_file_changed(rel: Rel) -> None:
    (rel.repo / "docs/campanha/preregistro_estudo_c_teste.md").write_text("editado\n", encoding="utf-8")
    rel.refused("docs/campanha/preregistro_estudo_c_teste.md is not the file recorded")


def test_refused_when_a_required_file_is_not_listed(rel: Rel) -> None:
    files = {p: sha((rel.repo / p).read_bytes()) for p in MANIFEST_FILES if p != "scripts/campaign_watchdog.py"}
    rel.write_manifest(files=files)
    rel.write_record()
    rel.refused("does not list scripts/campaign_watchdog.py")


def test_refused_when_a_text_snapshot_changed(rel: Rel) -> None:
    (rel.data / DATA_FILES[1]).write_bytes(b"other texts")
    rel.refused(f"<data-dir>/{DATA_FILES[1]} is not the file recorded")


def test_refused_when_the_manifest_does_not_bind_the_snapshots(rel: Rel) -> None:
    rel.write_manifest(data_files={})
    rel.write_record()
    rel.refused("does not list exactly the data files")


def test_refused_when_the_manifest_names_another_commit(rel: Rel) -> None:
    rel.write_manifest(code_commit="0" * 40)
    rel.write_record()
    rel.refused("has code_commit")


def test_refused_on_uncommitted_code(rel: Rel) -> None:
    (rel.repo / "src" / "a.py").write_text("changed\n", encoding="utf-8")
    rel.refused("uncommitted changes in frozen paths")


def test_refused_on_a_later_code_commit(rel: Rel) -> None:
    (rel.repo / "src" / "b.py").write_text("new\n", encoding="utf-8")
    git(rel.repo, "add", "src/b.py")
    git(rel.repo, "commit", "-q", "-m", "more code")
    rel.refused("code differs from code_commit")


def test_refused_when_the_plan_differs(rel: Rel) -> None:
    rel.plan.write_text(yaml.safe_dump(plan_dict(seed=8)), encoding="utf-8")
    reasons = rel.refused("plan_sha256 is not the sha256 of")
    assert any("is not the file recorded" in r for r in reasons)


@pytest.mark.parametrize("over, fragment", [({"campaign_id": "other"}, "names campaign 'other'"),
                                            ({"test": None, "campaign_id": None}, "has no test section")])
def test_refused_for_a_plan_of_another_campaign(rel: Rel, over: dict[str, Any], fragment: str) -> None:
    rel.plan.write_text(yaml.safe_dump(plan_dict(**over)), encoding="utf-8")
    rel.write_manifest()
    rel.write_record()
    rel.refused(fragment)


# ---- money -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("over, fragment", [
    ({"cap_usd": 30.0}, "is not ledger_spent_usd_at_authorization + additional_usd"),
    ({"additional_usd": 0}, "additional_usd must be a number > 0"),
    ({"additional_usd": "20"}, "additional_usd must be a number > 0"),
    ({"ledger_spent_usd_at_authorization": 1.0, "cap_usd": 21.0}, "the record says 1.000000"),
    ({"run_ids": "ctest-01"}, "run_ids must be a non-empty list"),
])
def test_refused_on_inconsistent_amounts(rel: Rel, over: dict[str, Any], fragment: str) -> None:
    rel.write_record(**over)
    rel.refused(fragment)


def test_refused_when_another_run_spent_after_the_authorization(rel: Rel) -> None:
    Ledger(rel.ledger).reserve(attempt_id="x1", run_id="other-run", usd=0.25, cap_usd=30.0, run_budget_usd=1.0)
    rel.refused("1.750000 USD spent outside")


# ---- CLI -------------------------------------------------------------------------------------------------------


class Cli:
    def __init__(self, rel: Rel, tmp_path: Path) -> None:
        self.rel = rel
        self.campaign = tmp_path / "campaign"
        self.schedule = tmp_path / "work" / "schedule.json"

    def common(self) -> list[str]:
        return ["--data-dir", str(self.rel.data), "--ledger", str(self.rel.ledger),
                "--campaign-dir", str(self.campaign)]

    def plan_test(self, *extra: str) -> int:
        return cli.main(["plan-test", "--plan", str(self.rel.plan), "--out", str(self.schedule), *extra,
                         *self.common()], env={})

    def run(self, run_id: str, *extra: str, env: dict[str, str] | None = None) -> int:
        return cli.main(["run", "--schedule", str(self.schedule), "--plan", str(self.rel.plan), "--run-id", run_id,
                         *extra, *self.common()], env=env or {})


@pytest.fixture
def c(rel: Rel, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Cli:
    monkeypatch.setattr(cli, "REPO_ROOT", rel.repo)
    return Cli(rel, tmp_path)


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeBackends:
    f = FakeBackends()
    monkeypatch.setattr(cli, "real_backends", lambda auth, plan: f.backends())
    return f


def test_cli_without_release_refuses_and_writes_nothing(c: Cli, capsys: pytest.CaptureFixture[str]) -> None:
    c.rel.record.unlink()
    assert c.plan_test() == cli.EXIT_REFUSED
    assert not c.schedule.exists()
    assert cli.main(["verify-release", "--plan", str(c.rel.plan), *c.common()], env={}) == cli.EXIT_REFUSED
    assert "no Study C release record" in capsys.readouterr().err


def test_cli_verify_release(c: Cli, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["verify-release", "--plan", str(c.rel.plan), *c.common()], env={}) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["cap_usd"] == 21.5 and out["run_ids"] == ["ctest-01"]


def test_cli_test_schedule_reads_only_the_test_partition_and_is_private(c: Cli) -> None:
    assert c.plan_test() == 0
    s = Schedule.load(c.schedule)
    assert s.kind == "test" and {x.medication for x in s.calls} <= {301, 302, 303}
    assert len(s.calls) == 1 * 3 * (1 + 2 * 1)
    assert stat.S_IMODE(c.schedule.stat().st_mode) == 0o600
    assert c.plan_test() == cli.EXIT_USAGE  # never overwritten


@pytest.mark.parametrize("option, value", [("--manifest", "repro/split_manifest.csv"), ("--snapshots", "snapshots")])
def test_cli_test_schedule_reads_only_the_bound_files(c: Cli, capsys: pytest.CaptureFixture[str], option: str,
                                                      value: str) -> None:
    base = c.rel.repo if option == "--manifest" else c.rel.data
    assert c.plan_test(option, str(base / value)) == cli.EXIT_USAGE
    assert "drop --manifest and --snapshots" in capsys.readouterr().err and not c.schedule.exists()


def test_cli_estimate_of_a_test_schedule_uses_the_release_cap(c: Cli, capsys: pytest.CaptureFixture[str]) -> None:
    assert c.plan_test() == 0
    capsys.readouterr()
    argv = ["estimate", "--schedule", str(c.schedule), "--plan", str(c.rel.plan), *c.common()]
    assert cli.main(argv, env={}) == 0
    assert "remaining=20.000000 (cap 21.500000 USD)" in capsys.readouterr().out
    c.rel.record.unlink()
    assert cli.main(argv, env={}) == cli.EXIT_REFUSED


def test_cli_run_reverifies_the_release(c: Cli, fake: FakeBackends, capsys: pytest.CaptureFixture[str]) -> None:
    assert c.plan_test() == 0
    assert c.run("ctest-01") == 0  # dry
    c.rel.record.unlink()
    assert c.run("ctest-01") == cli.EXIT_REFUSED
    assert c.run("ctest-01", "--paid", "--budget-usd", "5", env={"HAB_PAID_CALLS": "1"}) == cli.EXIT_REFUSED
    assert fake.n_acm == fake.n_translate == 0 and not c.campaign.exists()


def test_cli_run_refuses_unreleased_run_ids_and_budgets(c: Cli, fake: FakeBackends,
                                                        capsys: pytest.CaptureFixture[str]) -> None:
    assert c.plan_test() == 0
    paid = {"HAB_PAID_CALLS": "1"}
    assert c.run("ctest-02", "--paid", "--budget-usd", "5", env=paid) == cli.EXIT_REFUSED
    assert c.run("ctest-01", "--paid", "--budget-usd", "20.5", env=paid) == cli.EXIT_REFUSED
    assert c.run("ctest-01", "--paid", env=paid) == cli.EXIT_REFUSED
    err = capsys.readouterr().err
    assert "is not one of the released" in err and "at most the released 20.0 USD" in err
    assert fake.n_acm == fake.n_translate == 0 and not c.campaign.exists()


def test_cli_paid_test_run_uses_the_release_cap_and_records_it(c: Cli, fake: FakeBackends,
                                                               capsys: pytest.CaptureFixture[str]) -> None:
    assert c.plan_test() == 0
    capsys.readouterr()
    assert c.run("ctest-01", "--paid", "--budget-usd", "20", env={"HAB_PAID_CALLS": "1"}) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "completed" and result["n_ok"] == 9  # the plan's own cap (1.0 < 1.5 spent) would stop it
    run_dir = c.campaign / "ctest-01"
    assert json.loads((run_dir / "run.json").read_text(encoding="utf-8"))["kind"] == "test"
    (agent,) = [r for r in ProvStore(run_dir / "prov.jsonl").read() if isinstance(r, Agent)]
    assert agent.attrs["campaign_release_sha256"] == sha(c.rel.record.read_bytes())


def test_cli_release_cap_stops_the_run(c: Cli, fake: FakeBackends, capsys: pytest.CaptureFixture[str]) -> None:
    c.rel.write_record(additional_usd=0.001, cap_usd=1.501)
    assert c.plan_test() == 0
    capsys.readouterr()
    assert c.run("ctest-01", "--paid", "--budget-usd", "0.001", env={"HAB_PAID_CALLS": "1"}) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "cap_reached" and result["n_ok"] < 9
    assert Ledger(c.rel.ledger).totals().spent_usd <= 1.501 + 1e-9


def test_cli_rehearsal_needs_no_release_and_never_runs_paid(c: Cli, fake: FakeBackends,
                                                            capsys: pytest.CaptureFixture[str]) -> None:
    c.rel.record.unlink()
    (c.rel.sealed / "unseal.json").unlink()
    assert c.plan_test("--rehearsal", "--summary") == 0
    s = Schedule.load(c.schedule)
    assert s.kind == "rehearsal" and {x.medication for x in s.calls} <= {101, 102, 201}
    assert '"inclusion_prob"' in capsys.readouterr().out
    assert c.run("r1", "--paid", "--budget-usd", "5", env={"HAB_PAID_CALLS": "1"}) == cli.EXIT_REFUSED
    assert fake.n_acm == fake.n_translate == 0 and not c.campaign.exists()
    assert c.run("r1") == 0  # dry
