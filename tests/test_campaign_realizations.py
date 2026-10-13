"""Realizations of a pilot run (campaign.realizations): terminal states, ids, level 2, sealing and the 3 + 2 draw.

The runs are written by the real Runner against scripted fake services over synthetic texts, so every record, file
name and attribute has the format of a real run. Nothing here reads the real pilot (test_campaign_pilot_h2.py does).
"""

import dataclasses
import json
import shutil
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml

from habench.campaign import cli
from habench.campaign.acm import AcmOutcome
from habench.campaign.calls import Condition, Role, Schedule, ScheduledCall, pipeline_acm_text, sha256_text
from habench.campaign.compare import level2_canonical
from habench.campaign.money import Ledger
from habench.campaign.plan import Plan, Profile, plan_from_dict
from habench.campaign.realizations import (
    ACM_ISOLATED, EVALUATION, FAILED, NOT_EXECUTED, OK, PIPELINE, REFERENCE, Draw, Realization, Unit, emulate,
    load_pilot,
)
from habench.campaign.runner import Backends, Runner
from habench.campaign.schedule import ManifestRow, plan_pilot
from habench.campaign.texts import DictTextSource
from habench.campaign.translate import TranslationOutcome
from habench.data import splits
from habench.scenarios.ids import rng_for
from habench.types import SealedError

ROOT = Path(__file__).resolve().parents[1]
STAMP = "2026-01-01T00:00:00.000000Z"
MODEL_VERSION = "9.9.9"
GROUPS = {"gaaaaaaaaaaa1": (101, "dev"), "gaaaaaaaaaaa2": (201, "cal"), "gaaaaaaaaaaa3": (102, "dev")}

# Index (in call order) of the translation attempt that triggers each scripted behavior.
TR_FAIL = 3  # non-retryable failure: the translation fails and its pipeline call is not executed
TR_CRLF = 7  # output with an interior \r\n
TR_THROTTLE = 11  # the pipeline call's first ACM attempt is throttled and the retry succeeds
TR_REJECT = 17  # the pipeline call's ACM attempt fails for good
THROTTLE, REJECT = "[throttle once]", "[reject]"
TRANSLATIONS = {
    TR_CRLF: "Indicated for fungal infections.\r\nAlso for mycoses.  ",
    TR_THROTTLE: f"Indicated for fungal infections. {THROTTLE}",
    TR_REJECT: f"Indicated for fungal infections. {REJECT}",
}
VARIANTS = ("  Indicated for fungal infections.\n", "Indicated for the treatment of fungal infections.",
            "For fungal infections and mycoses.")


# ------------------------------------------------------------------ a run written by the real Runner


def acm_outcome(text: str, request_id: str, error_code: str | None = None) -> AcmOutcome:
    ok = error_code is None
    entities = [{"Id": 0, "Text": "fungal infections", "Score": 0.5,
                 "ICD10CMConcepts": [{"Code": "C" + sha256_text(text)[:3], "Score": 0.25}]}]
    # The parsed response carries ResponseMetadata and the raw body does not, as in a real run.
    parsed = {"Entities": entities, "ModelVersion": MODEL_VERSION,
              "ResponseMetadata": {"RequestId": request_id, "HTTPStatusCode": 200, "RetryAttempts": 0}}
    raw = json.dumps({"ModelVersion": MODEL_VERSION, "Entities": entities}, separators=(",", ":")).encode("utf-8")
    return AcmOutcome(ok=ok, started=STAMP, ended=STAMP, latency_ms=1.0, region="us-west-2",
                      endpoint="https://fake.invalid", input_chars=len(text), raw_body=raw if ok else None,
                      response=parsed if ok else None, model_version=MODEL_VERSION if ok else None,
                      request_id=request_id, http_date=None, http_status=200 if ok else 400,
                      error_type=None if ok else "ClientError", error_code=error_code,
                      error_message=None if ok else "refused")


def translation_outcome(profile: Profile, prompt: str, request_id: str, output: str | None,
                        error_code: str | None = None) -> TranslationOutcome:
    ok = error_code is None
    return TranslationOutcome(
        ok=ok, started=STAMP, ended=STAMP, latency_ms=1.0, region="us-west-2", endpoint="https://fake.invalid",
        model_id=profile.model_id, temperature=profile.temperature, max_tokens=4096,
        prompt_sha256=sha256_text(prompt), raw_body=b'{"output":"x"}' if ok else None,
        response={"output": {"text": output}} if ok else None, output_text=output if ok else None,
        stop_reason="end_turn" if ok else None, input_tokens=40 if ok else None, output_tokens=10 if ok else None,
        service_latency_ms=400 if ok else None, request_id=request_id, http_date=None,
        http_status=200 if ok else 400, error_type=None if ok else "ClientError", error_code=error_code,
        error_message=None if ok else "refused")


class Services:
    """Scripted ACM and translation services; behavior is keyed on the translation attempt's index (markers in the
    translated text carry it to the pipeline call's ACM attempt)."""

    def __init__(self) -> None:
        self.n_translations = self.n_acm = 0
        self.throttled: set[str] = set()

    def translate(self, profile: Profile, prompt: str, max_tokens: int) -> TranslationOutcome:
        n, self.n_translations = self.n_translations, self.n_translations + 1
        request_id = f"req-tr-{n}"
        if n == TR_FAIL:
            return translation_outcome(profile, prompt, request_id, None, "AccessDeniedException")
        return translation_outcome(profile, prompt, request_id, TRANSLATIONS.get(n, VARIANTS[n % 3]))

    def acm(self, text: str) -> AcmOutcome:
        n, self.n_acm = self.n_acm, self.n_acm + 1
        request_id = f"req-acm-{n}"
        if REJECT in text:
            return acm_outcome(text, request_id, "ValidationException")
        if THROTTLE in text and text not in self.throttled:
            self.throttled.add(text)
            return acm_outcome(text, request_id, "ThrottlingException")
        return acm_outcome(text, request_id)


class Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def make_plan() -> Plan:
    d = yaml.safe_load((ROOT / "repro" / "campaign_plan.template.yaml").read_text(encoding="utf-8"))
    d["profiles"] = [{"name": "commercial", "model_id": "m-com", "temperature": None},
                     {"name": "open_weights", "model_id": "m-open", "temperature": None}]
    d["token_prices"] = {"m-com": {"input_usd_per_mtok": 1.0, "output_usd_per_mtok": 2.0},
                         "m-open": {"input_usd_per_mtok": 1.0, "output_usd_per_mtok": 2.0}}
    d["pilot"] = {"texts": len(GROUPS), "repetitions": 10, "references": 6, "blocks": 10}
    d["block_spacing_s"] = 0
    return plan_from_dict(d)


@dataclass(frozen=True)
class Built:
    run_dir: Path
    schedule_path: Path
    schedule: Schedule


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Built:
    root = tmp_path_factory.mktemp("pilot")
    plan = make_plan()
    rows = [ManifestRow(g, part, (med,), 1, "s1", 0.5) for g, (med, part) in GROUPS.items()]
    texts = DictTextSource(
        {med: f"What this medication is indicated for:\nIndication {med}.\n\n" for med, _ in GROUPS.values()},
        {med: f" Indicação {med}, tratamento de infecções fúngicas." for med, _ in GROUPS.values()})
    schedule = plan_pilot(rows, "m" * 64, plan, "p" * 64, texts)
    schedule_path = root / "schedule.json"
    schedule.save(schedule_path)
    services, clock = Services(), Clock()
    result = Runner(schedule, plan, run_dir=root / "run", run_id="pilot-fake", ledger=Ledger(None),
                    backends=Backends(acm=services.acm, translate=services.translate), budget_usd=100.0,
                    sleep=clock.sleep, clock=clock.time).run()
    assert result.status == "completed"
    return Built(root / "run", schedule_path, schedule)


@pytest.fixture(autouse=True)
def fake_manifest(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Partitions of the synthetic medications; the data dir points at an empty directory."""
    install_manifest(monkeypatch, {med: part for med, part in GROUPS.values()})
    monkeypatch.setenv("HAB_DATA_DIR", str(tmp_path / "hab-data"))


def install_manifest(monkeypatch: pytest.MonkeyPatch, part_of: dict[int, str]) -> None:
    by_part = {p: tuple(sorted(m for m, q in part_of.items() if q == p)) for p in splits.PARTITIONS}
    monkeypatch.setattr(splits, "_manifest", lambda: (by_part, part_of))


@pytest.fixture
def units(built: Built) -> list[Unit]:
    return load_pilot(built.run_dir, built.schedule_path)


@pytest.fixture
def run_copy(built: Built, tmp_path: Path) -> Path:
    """A private copy of the run to corrupt; the schedule stays where it is."""
    shutil.copytree(built.run_dir, tmp_path / "run")
    return tmp_path / "run"


# ------------------------------------------------------------------ independent readers of the run


def prov_rows(run_dir: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (run_dir / "prov.jsonl").read_text(encoding="utf-8").splitlines()]


def call_records(run_dir: Path, call_id: str) -> list[dict[str, Any]]:
    return [r for r in prov_rows(run_dir) if r["record"] == "activity" and r["attrs"].get("call_id") == call_id]


def short(record_id: str) -> str:
    return record_id.removeprefix("urn:uuid:")


def terminal_attempt(run_dir: Path, call_id: str) -> dict[str, Any]:
    ends = [r for r in call_records(run_dir, call_id) if r["attrs"].get("terminal") is not None]
    assert len(ends) == 1
    return ends[0]


def expected_ids(run_dir: Path, *call_ids: str) -> tuple[str, ...]:
    out = set(call_ids)
    for call_id in call_ids:
        for r in call_records(run_dir, call_id):
            out.add(short(r["id"]))
            if r["attrs"].get("request_id"):
                out.add(r["attrs"]["request_id"])
    return tuple(sorted(out))


def realizations(units: list[Unit]) -> list[Realization]:
    return [r for u in units for r in u.realizations]


def one(items: list[Realization]) -> Realization:
    assert len(items) == 1, [r.call_id for r in items]
    return items[0]


def rewrite_prov(run_dir: Path, edit) -> None:
    """Replace prov.jsonl by the lines `edit(row)` returns for each row (a list; empty drops the row)."""
    out = []
    for row in prov_rows(run_dir):
        out += edit(row)
    (run_dir / "prov.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in out), encoding="utf-8")


# ------------------------------------------------------------------ the shape of a loaded run


def test_constants_agree_with_the_campaign_code():
    assert (OK, FAILED, NOT_EXECUTED) == cli.TERMINAL_STATES
    assert (PIPELINE, ACM_ISOLATED) == (str(Condition.FULL_PIPELINE), str(Condition.ACM_ISOLATED))
    assert (REFERENCE, EVALUATION) == (str(Role.REFERENCE), str(Role.EVALUATION))


def test_one_realization_per_scheduled_acm_call(built: Built, units: list[Unit]):
    acm_calls = [c for c in built.schedule.calls if c.service.value == "acm"]
    assert len(acm_calls) == 3 * (10 + 2 * 10)
    assert sorted(r.call_id for r in realizations(units)) == sorted(c.call_id for c in acm_calls)
    assert len(units) == 3 * 3
    assert all(len(u.realizations) == 10 for u in units)
    assert all(Counter(r.role for r in u.realizations) == {REFERENCE: 6, EVALUATION: 4} for u in units)


def test_units_are_sorted_and_carry_the_partition(units: list[Unit]):
    keys = [(u.condition, u.group, u.profile or "") for u in units]
    assert keys == sorted(keys)
    assert Counter(u.condition for u in units) == {ACM_ISOLATED: 3, PIPELINE: 6}
    for u in units:
        med, part = GROUPS[u.group]
        assert (u.med, u.partition) == (med, part)
        assert [r.repetition for r in u.realizations] == list(range(10))
        assert {(r.condition, r.group, r.med, r.profile) for r in u.realizations} == {
            (u.condition, u.group, u.med, u.profile)}
        assert (u.profile is None) == (u.condition == ACM_ISOLATED)


def test_roles_and_blocks_come_from_the_schedule(built: Built, units: list[Unit]):
    scheduled = {c.call_id: c for c in built.schedule.calls}
    for r in realizations(units):
        c = scheduled[r.call_id]
        assert (r.role, r.block, r.repetition, r.group, r.med) == (str(c.role), c.block, c.repetition, c.group_id,
                                                                   c.medication)
        assert r.block == r.repetition  # the pilot has as many blocks as repetitions


def test_status_counts(units: list[Unit]):
    assert Counter(r.status for r in realizations(units)) == {OK: 88, NOT_EXECUTED: 1, FAILED: 1}
    for r in realizations(units):
        assert r.available == (r.status == OK)
        assert (r.level2 is None) == (not r.available) == (r.model_version is None)
        assert r.ids == tuple(sorted(set(r.ids)))


# ------------------------------------------------------------------ one realization of each kind


def test_ok_pipeline_realization(built: Built, units: list[Unit]):
    scheduled = {c.call_id: c for c in built.schedule.calls}
    ok = [r for r in realizations(units) if r.condition == PIPELINE and r.status == OK and r.translation_en
          and r.translation_en != r.translation_en.strip() and "\r\n" not in r.translation_en]
    r = ok[0]
    parent = scheduled[scheduled[r.call_id].parent]
    end = terminal_attempt(built.run_dir, r.call_id)
    assert (end["kind"], end["attrs"]["terminal"], r.uuid) == ("acm.infer_icd10_cm", "ok", short(end["id"]))
    assert r.model_version == MODEL_VERSION == end["model_returned"]
    # level 2: the parsed response without ResponseMetadata, canonical; the raw body gives the same string
    parsed = json.loads((built.run_dir / "raw" / f"{r.uuid}.json").read_text(encoding="utf-8"))
    body = json.loads((built.run_dir / "raw" / f"{r.uuid}.body").read_text(encoding="utf-8"))
    assert "ResponseMetadata" in parsed and "ResponseMetadata" not in body
    assert r.level2 == level2_canonical(parsed) == level2_canonical(body)
    assert "ResponseMetadata" not in r.level2 and " " not in r.level2.replace("fungal infections", "")
    # the translation is the parent's terminal output, unstripped; the submitted text is what the ACM got
    parent_end = terminal_attempt(built.run_dir, parent.call_id)
    translation = (built.run_dir / "outputs" / f"{short(parent_end['id'])}.txt").read_bytes().decode("utf-8")
    assert r.translation_en == translation != translation.strip()
    assert r.submitted_text == pipeline_acm_text(translation)
    assert r.submitted_text == (built.run_dir / "inputs" / f"{r.uuid}.txt").read_bytes().decode("utf-8")
    assert r.ids == expected_ids(built.run_dir, r.call_id, parent.call_id)
    assert len(r.ids) == 6  # two call ids, two attempt ids, two request ids


def test_translation_text_is_read_byte_exact(units: list[Unit]):
    r = one([r for r in realizations(units) if r.translation_en and "\r\n" in r.translation_en])
    assert r.status == OK and r.translation_en == TRANSLATIONS[TR_CRLF]
    assert r.submitted_text == pipeline_acm_text(r.translation_en)
    assert r.submitted_text == "What this medication is indicated for:\nIndicated for fungal infections.\r\n" \
                               "Also for mycoses.\n\n"


def test_failed_translation_leaves_the_acm_call_not_executed(built: Built, units: list[Unit]):
    r = one([r for r in realizations(units) if r.status == NOT_EXECUTED])
    scheduled = {c.call_id: c for c in built.schedule.calls}
    parent = scheduled[scheduled[r.call_id].parent]
    assert r.condition == PIPELINE and not r.available
    assert (r.uuid, r.level2, r.translation_en, r.submitted_text, r.model_version) == (None,) * 5
    skip = terminal_attempt(built.run_dir, r.call_id)
    assert skip["kind"] == "campaign.call_not_executed" and skip["attrs"]["terminal"] == NOT_EXECUTED
    assert terminal_attempt(built.run_dir, parent.call_id)["attrs"]["terminal"] == FAILED
    # the leak-scan terms cover the skip record and the parent's failed attempt, with its request id
    assert short(skip["id"]) in r.ids and "req-tr-3" in r.ids and parent.call_id in r.ids
    assert r.ids == expected_ids(built.run_dir, r.call_id, parent.call_id)


def test_failed_acm_attempt_then_ok_retry(built: Built, units: list[Unit]):
    r = one([r for r in realizations(units) if THROTTLE in (r.translation_en or "")])
    attempts = call_records(built.run_dir, r.call_id)
    assert [(a["status"], a["attrs"]["terminal"]) for a in attempts] == [("error", None), ("ok", "ok")]
    assert [a["attrs"]["attempt"] for a in attempts] == [1, 2]
    assert r.status == OK and r.uuid == short(attempts[1]["id"])  # the terminal attempt, not the first
    assert short(attempts[0]["id"]) in r.ids and short(attempts[1]["id"]) in r.ids
    assert attempts[0]["attrs"]["request_id"] != attempts[1]["attrs"]["request_id"]
    assert {a["attrs"]["request_id"] for a in attempts} <= set(r.ids)
    assert r.submitted_text == pipeline_acm_text(r.translation_en)
    assert r.level2 is not None and r.model_version == MODEL_VERSION


def test_failed_acm_call_keeps_its_attempt_and_text_but_no_content(built: Built, units: list[Unit]):
    r = one([r for r in realizations(units) if r.status == FAILED])
    end = terminal_attempt(built.run_dir, r.call_id)
    assert REJECT in (r.translation_en or "") and end["status"] == "error"
    assert r.uuid == short(end["id"]) and not r.available
    assert r.submitted_text == pipeline_acm_text(r.translation_en)
    assert (built.run_dir / "inputs" / f"{r.uuid}.txt").read_bytes().decode("utf-8") == r.submitted_text
    assert (r.level2, r.model_version) == (None, None)
    assert end["attrs"]["request_id"] in r.ids


def test_skip_record_that_ended_failed_is_a_failed_realization(built: Built, run_copy: Path, units: list[Unit]):
    # The runner records a skip with terminal=failed when the attempts are exhausted; the campaign code reads the
    # terminal attribute, so the call is failed, and it has no terminal attempt to name.
    skipped = one([r for r in realizations(units) if r.status == NOT_EXECUTED])
    rewrite_prov(run_copy, lambda row: [{**row, "attrs": {**row["attrs"], "terminal": FAILED}}]
                 if row["record"] == "activity" and row["kind"] == "campaign.call_not_executed" else [row])
    r = one([r for r in realizations(load_pilot(run_copy, built.schedule_path)) if r.call_id == skipped.call_id])
    assert r.status == FAILED and not r.available
    assert (r.uuid, r.level2, r.submitted_text, r.model_version) == (None,) * 4
    assert r.ids == skipped.ids


def test_interrupted_attempts_are_leak_scan_terms(built: Built, run_copy: Path, units: list[Unit]):
    r = next(r for r in realizations(units) if r.condition == ACM_ISOLATED)
    orphan = {"record": "activity", "kind": "campaign.attempt_interrupted", "id": "urn:uuid:interrupted-attempt",
              "status": "interrupted", "started": STAMP, "ended": None, "endpoint": None, "region": None,
              "model_returned": None, "config": {}, "code": {}, "error": None, "consumption": {}, "dependencies": {},
              "attrs": {"call_id": r.call_id, "run_id": "pilot-fake"}}
    with open(run_copy / "prov.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(orphan) + "\n")
    again = one([x for x in realizations(load_pilot(run_copy, built.schedule_path)) if x.call_id == r.call_id])
    assert (again.status, again.uuid) == (OK, r.uuid)  # the interruption is not a terminal record
    assert set(again.ids) == set(r.ids) | {"interrupted-attempt"}


def test_acm_isolated_realization(built: Built, units: list[Unit]):
    scheduled = {c.call_id: c for c in built.schedule.calls}
    isolated = [r for r in realizations(units) if r.condition == ACM_ISOLATED]
    assert len(isolated) == 30 and {r.status for r in isolated} == {OK}
    for r in isolated:
        c = scheduled[r.call_id]
        assert r.submitted_text == c.input_text and sha256_text(r.submitted_text) == c.input_sha256
        assert (r.profile, r.translation_en) == (None, None)
        assert r.ids == expected_ids(built.run_dir, r.call_id) and len(r.ids) == 3
    for u in units:
        if u.condition == ACM_ISOLATED:  # the same input every time: one level-2 response per unit
            assert len({r.level2 for r in u.realizations}) == 1


def test_level2_varies_within_pipeline_units_only(units: list[Unit]):
    varying = Counter(u.condition for u in units if len({r.level2 for r in u.realizations if r.available}) > 1)
    assert varying == {PIPELINE: 6}


# ------------------------------------------------------------------ refusals


def test_schedule_with_another_hash_is_refused(built: Built, run_copy: Path):
    manifest = json.loads((run_copy / "run.json").read_text(encoding="utf-8"))
    (run_copy / "run.json").write_text(json.dumps({**manifest, "schedule_sha256": "0" * 64}), encoding="utf-8")
    with pytest.raises(ValueError, match="not the schedule"):
        load_pilot(run_copy, built.schedule_path)


def test_edited_schedule_is_refused(built: Built, run_copy: Path, tmp_path: Path):
    edited = tmp_path / "edited.json"
    edited.write_text(built.schedule_path.read_text(encoding="utf-8").replace("Indication 101", "Indication 999"),
                      encoding="utf-8")
    with pytest.raises(ValueError, match="not the schedule"):
        load_pilot(run_copy, edited)


def with_schedule(run_copy: Path, tmp_path: Path, schedule: Schedule) -> Path:
    """Write `schedule` and bind it to the run copy (a matching hash in run.json)."""
    path = tmp_path / "other.json"
    schedule.save(path)
    manifest = json.loads((run_copy / "run.json").read_text(encoding="utf-8"))
    manifest["schedule_sha256"] = sha256_text(path.read_text(encoding="utf-8"))
    (run_copy / "run.json").write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_only_pilot_runs_load(built: Built, run_copy: Path, tmp_path: Path):
    path = with_schedule(run_copy, tmp_path, dataclasses.replace(built.schedule, kind="rehearsal"))
    with pytest.raises(ValueError, match="not a pilot run"):
        load_pilot(run_copy, path)


def test_scheduled_text_must_match_its_hash(built: Built, run_copy: Path, tmp_path: Path):
    calls = list(built.schedule.calls)
    i = next(i for i, c in enumerate(calls) if c.condition is Condition.ACM_ISOLATED)
    calls[i] = dataclasses.replace(calls[i], input_text=calls[i].input_text + "x")
    path = with_schedule(run_copy, tmp_path, dataclasses.replace(built.schedule, calls=tuple(calls)))
    with pytest.raises(ValueError, match="scheduled text does not match"):
        load_pilot(run_copy, path)


def test_test_partition_medication_raises_sealed_error_before_the_run_is_read(
        built: Built, run_copy: Path, monkeypatch: pytest.MonkeyPatch):
    install_manifest(monkeypatch, {101: "dev", 201: "test", 102: "dev"})
    (run_copy / "prov.jsonl").unlink()  # a ValueError about it would mean the run was opened first
    with pytest.raises(SealedError, match="test"):
        load_pilot(run_copy, built.schedule_path)


def test_test_partition_is_refused_even_if_the_lookup_alone_says_so(
        built: Built, run_copy: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(splits, "partition_of_med", lambda med: "test" if med == 201 else "dev")
    (run_copy / "prov.jsonl").unlink()
    with pytest.raises(SealedError):
        load_pilot(run_copy, built.schedule_path)


def test_reserve_and_unknown_medications_are_refused(built: Built, run_copy: Path, monkeypatch: pytest.MonkeyPatch):
    install_manifest(monkeypatch, {101: "dev", 201: "reserve", 102: "dev"})
    with pytest.raises(ValueError, match="only dev and cal"):
        load_pilot(run_copy, built.schedule_path)
    install_manifest(monkeypatch, {101: "dev", 102: "dev"})
    with pytest.raises(ValueError, match="not in the split manifest"):
        load_pilot(run_copy, built.schedule_path)


def test_scheduled_call_without_a_terminal_record_raises(built: Built, run_copy: Path, units: list[Unit]):
    r = next(r for r in realizations(units) if r.condition == PIPELINE and r.status == OK)
    rewrite_prov(run_copy,
                 lambda row: [] if row["record"] == "activity" and row["id"] == f"urn:uuid:{r.uuid}" else [row])
    with pytest.raises(ValueError, match=f"{r.call_id} has no terminal record"):
        load_pilot(run_copy, built.schedule_path)


def test_two_terminal_records_for_a_call_raise(built: Built, run_copy: Path, units: list[Unit]):
    r = next(r for r in realizations(units) if r.condition == ACM_ISOLATED)
    rewrite_prov(run_copy, lambda row: [row, {**row, "id": "urn:uuid:dup"}]
                 if row["record"] == "activity" and row["id"] == f"urn:uuid:{r.uuid}" else [row])
    with pytest.raises(ValueError, match="2 terminal records"):
        load_pilot(run_copy, built.schedule_path)


def test_level2_of_body_and_parsed_response_must_agree(built: Built, run_copy: Path, units: list[Unit]):
    r = next(r for r in realizations(units) if r.status == OK)
    path = run_copy / "raw" / f"{r.uuid}.json"
    path.write_text(path.read_text(encoding="utf-8").replace("0.25", "0.75"), encoding="utf-8")
    with pytest.raises(ValueError, match="level 2 of the raw body differs"):
        load_pilot(run_copy, built.schedule_path)


def test_stored_body_must_match_its_recorded_hash(built: Built, run_copy: Path, units: list[Unit]):
    r = next(r for r in realizations(units) if r.status == OK)
    path = run_copy / "raw" / f"{r.uuid}.body"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="stored body does not match"):
        load_pilot(run_copy, built.schedule_path)


def test_pipeline_input_must_be_the_text_built_from_the_translation(built: Built, run_copy: Path, units: list[Unit]):
    r = next(r for r in realizations(units) if r.condition == PIPELINE and r.status == OK)
    path = run_copy / "inputs" / f"{r.uuid}.txt"
    path.write_bytes(path.read_bytes().replace(b"\n\n", b"\n"))
    with pytest.raises(ValueError, match="not the text built from the translation"):
        load_pilot(run_copy, built.schedule_path)


def test_pipeline_input_must_match_the_recorded_hash(built: Built, run_copy: Path, units: list[Unit]):
    r = next(r for r in realizations(units) if r.condition == PIPELINE and r.status == OK)
    used = next(row["object"] for row in prov_rows(run_copy)
                if row["record"] == "relation" and row["kind"] == "used" and row["subject"] == f"urn:uuid:{r.uuid}")
    rewrite_prov(run_copy, lambda row: [{**row, "sha256": "0" * 64}] if row["record"] == "entity"
                 and row["id"] == used else [row])
    with pytest.raises(ValueError, match="does not match its recorded sha256"):
        load_pilot(run_copy, built.schedule_path)


def test_isolated_text_sent_must_be_the_scheduled_text(built: Built, run_copy: Path, units: list[Unit]):
    r = next(r for r in realizations(units) if r.condition == ACM_ISOLATED)
    used = next(row["object"] for row in prov_rows(run_copy)
                if row["record"] == "relation" and row["kind"] == "used" and row["subject"] == f"urn:uuid:{r.uuid}")
    rewrite_prov(run_copy, lambda row: [{**row, "sha256": "0" * 64}] if row["record"] == "entity"
                 and row["id"] == used else [row])
    with pytest.raises(ValueError, match="not the scheduled text"):
        load_pilot(run_copy, built.schedule_path)


def test_ok_attempt_whose_response_is_not_stored_raises(built: Built, run_copy: Path, units: list[Unit]):
    r = next(r for r in realizations(units) if r.status == OK)
    rewrite_prov(run_copy, lambda row: [{**row, "attrs": {k: v for k, v in row["attrs"].items() if k != "json_file"}}]
                 if row["record"] == "entity" and row["attrs"].get("json_file") == f"raw/{r.uuid}.json" else [row])
    with pytest.raises(ValueError, match="response is not stored"):
        load_pilot(run_copy, built.schedule_path)


def test_two_medications_in_a_group_are_refused(built: Built, run_copy: Path, tmp_path: Path):
    calls = list(built.schedule.calls)
    i = next(i for i, c in enumerate(calls) if c.condition is Condition.ACM_ISOLATED)
    calls[i] = dataclasses.replace(calls[i], medication=102)
    path = with_schedule(run_copy, tmp_path, dataclasses.replace(built.schedule, calls=tuple(calls)))
    with pytest.raises(ValueError, match="more than one medication"):
        load_pilot(run_copy, path)


def test_pipeline_parent_must_be_the_translation_of_the_same_text(built: Built, run_copy: Path, tmp_path: Path):
    calls = list(built.schedule.calls)
    i, child = next((i, c) for i, c in enumerate(calls) if c.condition is Condition.FULL_PIPELINE)
    other = next(c for c in calls if c.condition is Condition.TRANSLATION_ISOLATED and c.repetition != child.repetition)
    calls[i] = dataclasses.replace(child, parent=other.call_id)
    path = with_schedule(run_copy, tmp_path, dataclasses.replace(built.schedule, calls=tuple(calls)))
    with pytest.raises(ValueError, match="not the translation of the same text"):
        load_pilot(run_copy, path)


# ------------------------------------------------------------------ the emulation draw


def test_load_is_repeatable(built: Built, units: list[Unit]):
    assert load_pilot(built.run_dir, built.schedule_path) == units


def test_emulate_follows_the_spec_recipe(units: list[Unit]):
    for u in units:
        rng = rng_for(20260930, "h2-emulation", u.group, u.profile or "acm_isolated")
        refs = [r for r in u.realizations if r.role == REFERENCE]
        evals = [r for r in u.realizations if r.role == EVALUATION]
        draw = emulate(u)
        assert draw.references == tuple(rng.sample(refs, 3))  # references first,
        assert draw.pair == tuple(rng.sample(evals, 2))  # then the ordered pair
        assert len({r.repetition for r in draw.references}) == 3 and all(r.role == REFERENCE for r in draw.references)
        assert draw.pair[0] != draw.pair[1] and all(e.role == EVALUATION for e in draw.pair)


def test_emulate_is_deterministic_across_reloads(built: Built, units: list[Unit]):
    again = load_pilot(built.run_dir, built.schedule_path)
    assert [emulate(u) for u in units] == [emulate(u) for u in again]
    assert [emulate(u) for u in units] == [emulate(u) for u in units]


def test_emulate_differs_across_units_seeds_and_sizes(units: list[Unit]):
    def shape(d: Draw) -> tuple:
        return tuple(r.repetition for r in d.references), tuple(e.repetition for e in d.pair)

    assert len({shape(emulate(u)) for u in units}) >= 2
    assert [shape(emulate(u)) for u in units] != [shape(emulate(u, seed=7)) for u in units]
    assert all(len(emulate(u, n_references=2).references) == 2 for u in units)


# ---- the draw on units built by hand: availability never changes it


def realization(rep: int, role: str, status: str = OK) -> Realization:
    ok = status == OK
    return Realization(call_id=f"c{rep}", condition=PIPELINE, group="g1", med=1, profile="commercial", repetition=rep,
                       block=rep, role=role, status=status, uuid=f"u{rep}" if status != NOT_EXECUTED else None,
                       level2="{}" if ok else None, translation_en="t", submitted_text="s",
                       model_version="1" if ok else None, ids=(f"c{rep}",))


def unit_with(down: dict[int, str] | None = None) -> Unit:
    """Repetitions 0-5 are references, 6-9 evaluations; `down` maps a repetition to a non-ok status."""
    down = down or {}
    rs = tuple(realization(i, REFERENCE if i < 6 else EVALUATION, down.get(i, OK)) for i in range(10))
    return Unit("dev", "g1", 1, PIPELINE, "commercial", rs)


def reps(rs) -> tuple[int, ...]:
    return tuple(r.repetition for r in rs)


def test_complete_draw_forms_a_pair_with_three_references():
    draw = emulate(unit_with())
    assert (draw.formed, draw.k_eff, draw.reason) == (True, 3, "")
    assert draw.valid_references == draw.references


@pytest.mark.parametrize("status", [FAILED, NOT_EXECUTED])
@pytest.mark.parametrize("member", [0, 1])
def test_pair_is_not_formed_when_a_drawn_evaluation_is_unavailable(status: str, member: int):
    base = emulate(unit_with())
    draw = emulate(unit_with({base.pair[member].repetition: status}))
    assert reps(draw.pair) == reps(base.pair) and reps(draw.references) == reps(base.references)  # no redraw
    assert (draw.formed, draw.reason) == (False, "evaluation_unavailable")
    assert draw.k_eff == 3  # the references are not affected


def test_undrawn_evaluations_do_not_matter():
    base = emulate(unit_with())
    undrawn = {r.repetition: FAILED for r in unit_with().realizations
               if r.role == EVALUATION and r.repetition not in reps(base.pair)}
    assert len(undrawn) == 2
    draw = emulate(unit_with(undrawn))
    assert (draw.formed, draw.reason, reps(draw.pair)) == (True, "", reps(base.pair))


def test_unavailable_references_lower_k_eff_without_a_redraw():
    base = emulate(unit_with())
    draw = emulate(unit_with({base.references[0].repetition: FAILED, base.references[2].repetition: NOT_EXECUTED}))
    assert reps(draw.references) == reps(base.references) and reps(draw.pair) == reps(base.pair)
    assert draw.k_eff == 1 and reps(draw.valid_references) == (base.references[1].repetition,)
    assert draw.formed  # k_eff < 3 does not stop the pair
    undrawn = {r.repetition: FAILED for r in unit_with().realizations
               if r.role == REFERENCE and r.repetition not in reps(base.references)}
    assert emulate(unit_with(undrawn)).k_eff == 3
    nothing = emulate(unit_with({i: FAILED for i in range(6)}))
    assert (nothing.k_eff, nothing.valid_references, nothing.formed) == (0, (), True)


def test_emulate_needs_enough_realizations():
    thin = Unit("dev", "g1", 1, PIPELINE, "commercial", unit_with().realizations[3:])  # 3 references, 4 evaluations
    assert emulate(thin).k_eff == 3
    with pytest.raises(ValueError, match="cannot draw 4 \\+ 2"):
        emulate(thin, n_references=4)
    few = Unit("dev", "g1", 1, PIPELINE, "commercial", unit_with().realizations[:7])  # one evaluation
    with pytest.raises(ValueError, match="cannot draw"):
        emulate(few)


def test_acm_isolated_unit_is_keyed_on_the_control_name():
    rs = tuple(dataclasses.replace(r, condition=ACM_ISOLATED, profile=None) for r in unit_with().realizations)
    control = Unit("dev", "g1", 1, ACM_ISOLATED, None, rs)
    rng = rng_for(20260930, "h2-emulation", "g1", "acm_isolated")
    assert emulate(control).references == tuple(rng.sample([r for r in rs if r.role == REFERENCE], 3))
    assert reps(emulate(control).references) != reps(emulate(unit_with()).references) or \
        reps(emulate(control).pair) != reps(emulate(unit_with()).pair)  # a different key, a different draw


def test_schedule_call_type_is_unchanged():
    # load_pilot reads these ScheduledCall fields; a rename in the campaign code must fail here first
    names = {f.name for f in dataclasses.fields(ScheduledCall)}
    assert {"call_id", "block", "group_id", "medication", "repetition", "profile", "input_text", "input_sha256",
            "parent", "role", "condition", "service"} <= names
