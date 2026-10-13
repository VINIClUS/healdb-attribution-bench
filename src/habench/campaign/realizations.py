"""Realizations of a pilot run and the 3 + 2 emulation draw of the H2 phase (docs/campanha/spec_h2.md §§1-2).

A realization is one scheduled ACM call read back from a run directory: `acm_isolated` (the same submitted text every
time) or `full_pipeline` (the ACM text built from the output of its parent translation call). Its state is the
campaign's terminal-state rule (`campaign.cli._read_run`): the record of the call with `attrs.terminal` in
(ok, failed, not_executed). Only an `ok` call is available. A call that failed or was not executed carries no
content (no level-2 response, no model version) and is never read as the absence of an association.

Only dev and cal medications load: a test-partition medication raises SealedError before any file of the run is read.
Everything is read-only.
"""

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from habench.campaign.calls import Condition, Schedule, ScheduledCall, Service, pipeline_acm_text, sha256_text
from habench.campaign.compare import level2_canonical
from habench.data import splits
from habench.prov.records import Activity, Entity, Relation, RelationKind, from_dict
from habench.prov.store import read_json_lines
from habench.scenarios.ids import rng_for
from habench.types import SealedError

PIPELINE = "full_pipeline"
ACM_ISOLATED = "acm_isolated"
REFERENCE = "reference"
EVALUATION = "evaluation"
OK, FAILED, NOT_EXECUTED = "ok", "failed", "not_executed"

EMULATION_SEED = 20260930
OPEN_PARTITIONS = ("dev", "cal")
_TERMINAL_STATES = (OK, FAILED, NOT_EXECUTED)  # campaign.cli.TERMINAL_STATES
# The record kinds of campaign.runner, copied so that no H2 module imports the paid runner (test_h2_offline.py).
KIND_ACM = "acm.infer_icd10_cm"
KIND_TRANSLATE = "bedrock.converse"
KIND_SKIP = "campaign.call_not_executed"
KIND_ORPHAN = "campaign.attempt_interrupted"
_CALL_KINDS = (KIND_ACM, KIND_TRANSLATE, KIND_ORPHAN, KIND_SKIP)
_ROLES = (REFERENCE, EVALUATION)


@dataclass(frozen=True)
class Realization:
    """One scheduled ACM call. `ids` are the leak-scan terms: every uuid, call_id and request_id of the records of
    this call and of its parent translation call (attempts, interrupted attempts and skip records)."""

    call_id: str
    condition: str  # PIPELINE | ACM_ISOLATED
    group: str
    med: int
    profile: str | None  # None for ACM_ISOLATED
    repetition: int
    block: int
    role: str  # REFERENCE | EVALUATION, from the schedule
    status: str  # OK | FAILED | NOT_EXECUTED
    uuid: str | None  # terminal ACM attempt id without "urn:uuid:"; None if the call has no terminal attempt
    level2: str | None  # compare.level2_canonical of the parsed ACM response; None unless OK
    translation_en: str | None  # PIPELINE: the parent translation's output text; ACM_ISOLATED: None
    submitted_text: str | None  # exact text sent to the ACM by the terminal attempt; None if not executed
    model_version: str | None  # None unless OK
    ids: tuple[str, ...]  # sorted, unique

    @property
    def available(self) -> bool:
        return self.status == OK


@dataclass(frozen=True)
class Unit:
    """All the realizations of one (group, condition, profile): 10 in the pilot, 6 references and 4 evaluations."""

    partition: str  # "dev" | "cal"
    group: str
    med: int
    condition: str
    profile: str | None
    realizations: tuple[Realization, ...]  # sorted by repetition


@dataclass(frozen=True)
class Draw:
    """The emulation draw of one unit. Unavailable drawn realizations stay in it: nothing is redrawn."""

    references: tuple[Realization, ...]  # in draw order
    pair: tuple[Realization, Realization]  # (E_a, E_b), in draw order

    @property
    def formed(self) -> bool:
        return all(e.available for e in self.pair)

    @property
    def valid_references(self) -> tuple[Realization, ...]:
        return tuple(r for r in self.references if r.available)

    @property
    def k_eff(self) -> int:
        return len(self.valid_references)

    @property
    def reason(self) -> str:
        return "" if self.formed else "evaluation_unavailable"


def emulate(unit: Unit, *, n_references: int = 3, seed: int = EMULATION_SEED) -> Draw:
    """One seeded draw per unit (spec §2): `n_references` of the references, then an ordered pair of evaluations,
    uniformly and without replacement, whatever their availability."""
    rng = rng_for(seed, "h2-emulation", unit.group, unit.profile or ACM_ISOLATED)
    references = [r for r in unit.realizations if r.role == REFERENCE]
    evaluations = [r for r in unit.realizations if r.role == EVALUATION]
    if len(references) < n_references or len(evaluations) < 2:
        raise ValueError(f"unit {unit.group}/{unit.profile}: {len(references)} references and {len(evaluations)} "
                         f"evaluations, cannot draw {n_references} + 2")
    drawn = tuple(rng.sample(sorted(references, key=lambda r: r.repetition), n_references))
    e_a, e_b = rng.sample(sorted(evaluations, key=lambda r: r.repetition), 2)
    return Draw(references=drawn, pair=(e_a, e_b))


# ---------------------------------------------------------------- provenance of the run


def _uuid(record_id: str) -> str:
    return record_id.removeprefix("urn:uuid:")


@dataclass(frozen=True)
class _Run:
    """What the provenance store of a run directory says about its calls."""

    root: Path
    records: dict[str, list[Activity]]  # call_id -> attempt, interruption and skip records, in file order
    entities: dict[str, Entity]
    used: dict[str, str]  # activity id -> id of the entity it used
    generated: dict[str, str]  # activity id -> id of the entity it generated

    @staticmethod
    def read(root: Path) -> "_Run":
        path = root / "prov.jsonl"
        if not path.is_file():
            raise ValueError(f"no provenance store at {path}")
        records: dict[str, list[Activity]] = defaultdict(list)
        entities: dict[str, Entity] = {}
        used: dict[str, str] = {}
        generated: dict[str, str] = {}
        for row in read_json_lines(path):
            rec = from_dict(row)
            if isinstance(rec, Activity):
                if rec.kind in _CALL_KINDS and rec.attrs.get("call_id") is not None:
                    records[rec.attrs["call_id"]].append(rec)
            elif isinstance(rec, Entity):
                entities[rec.id] = rec
            elif isinstance(rec, Relation) and rec.kind is RelationKind.USED:
                used[rec.subject] = rec.object
            elif isinstance(rec, Relation) and rec.kind is RelationKind.WAS_GENERATED_BY:
                generated[rec.object] = rec.subject
        return _Run(root, dict(records), entities, used, generated)

    def terminal(self, call_id: str) -> Activity | None:
        """The record that ended the call; a call has at most one."""
        ends = [a for a in self.records.get(call_id, []) if a.attrs.get("terminal") in _TERMINAL_STATES]
        if len(ends) > 1:
            raise ValueError(f"call {call_id} has {len(ends)} terminal records")
        return ends[0] if ends else None

    def input_of(self, attempt: Activity) -> Entity:
        entity = self.entities.get(self.used.get(attempt.id, ""))
        if entity is None:
            raise ValueError(f"attempt {_uuid(attempt.id)} has no input entity")
        return entity

    def output_of(self, attempt: Activity) -> Entity | None:
        return self.entities.get(self.generated.get(attempt.id, ""))

    def read_stored(self, entity: Entity, attr: str, folder: str, attempt: Activity, suffix: str) -> bytes | None:
        """Bytes of the file the entity records under `attr`, which must be `<folder>/<attempt uuid><suffix>`;
        None when the entity records no such file (the runner does not store what the secret check refused)."""
        rel = entity.attrs.get(attr)
        if rel is None:
            return None
        expected = f"{folder}/{_uuid(attempt.id)}{suffix}"
        if rel != expected:
            raise ValueError(f"attempt {_uuid(attempt.id)}: {attr} is {rel!r}, expected {expected!r}")
        return (self.root / rel).read_bytes()


def _ids(call: ScheduledCall, parent: ScheduledCall | None, run: _Run) -> tuple[str, ...]:
    out = {call.call_id}
    records = list(run.records.get(call.call_id, []))
    if parent is not None:
        out.add(parent.call_id)
        records += run.records.get(parent.call_id, [])
    for a in records:
        out.add(_uuid(a.id))
        if a.attrs.get("request_id"):
            out.add(str(a.attrs["request_id"]))
    return tuple(sorted(out))


def _translation(parent: ScheduledCall, run: _Run) -> str | None:
    """Output text of the parent translation call when it ended ok and the runner stored the text."""
    end = run.terminal(parent.call_id)
    if end is None or end.kind != KIND_TRANSLATE or end.attrs["terminal"] != OK:
        return None
    entity = run.output_of(end)
    data = None if entity is None else run.read_stored(entity, "text_file", "outputs", end, ".txt")
    return None if data is None else data.decode("utf-8")  # exact bytes: read_text would fold \r\n


def _submitted(call: ScheduledCall, translation: str | None, attempt: Activity, run: _Run) -> str:
    """The text the terminal attempt sent to the ACM, checked against what the schedule and the provenance say."""
    sent = run.input_of(attempt)
    if call.condition is Condition.ACM_ISOLATED:
        if sent.sha256 != call.input_sha256:
            raise ValueError(f"attempt {_uuid(attempt.id)}: the text sent is not the scheduled text")
        return _scheduled_text(call)
    if translation is None:
        raise ValueError(f"{call.call_id} was executed but its translation has no stored output")
    data = run.read_stored(sent, "file", "inputs", attempt, ".txt")
    if data is None:
        raise ValueError(f"attempt {_uuid(attempt.id)}: the input text was not stored")
    text = data.decode("utf-8")
    if text != pipeline_acm_text(translation):
        raise ValueError(f"attempt {_uuid(attempt.id)}: the stored input is not the text built from the translation")
    if sent.sha256 != sha256_text(text):
        raise ValueError(f"attempt {_uuid(attempt.id)}: the stored input does not match its recorded sha256")
    return text


def _scheduled_text(call: ScheduledCall) -> str:
    """Input text of an `acm_isolated` call, whose SHA-256 must be the schedule's."""
    if call.input_text is None or sha256_text(call.input_text) != call.input_sha256:
        raise ValueError(f"{call.call_id}: the scheduled text does not match its sha256")
    return call.input_text


def _level2(attempt: Activity, run: _Run) -> str:
    """Level 2 of the parsed response, which must agree with level 2 of the raw body."""
    entity = run.output_of(attempt)
    parsed = None if entity is None else run.read_stored(entity, "json_file", "raw", attempt, ".json")
    body = None if entity is None else run.read_stored(entity, "body_file", "raw", attempt, ".body")
    if entity is None or parsed is None or body is None:
        raise ValueError(f"attempt {_uuid(attempt.id)} ended ok but its response is not stored")
    if entity.sha256 != hashlib.sha256(body).hexdigest():
        raise ValueError(f"attempt {_uuid(attempt.id)}: the stored body does not match its recorded sha256")
    level2 = level2_canonical(json.loads(parsed.decode("utf-8")))
    if level2_canonical(json.loads(body.decode("utf-8"))) != level2:
        raise ValueError(f"attempt {_uuid(attempt.id)}: level 2 of the raw body differs from the parsed response")
    return level2


def _realization(call: ScheduledCall, parent: ScheduledCall | None, run: _Run) -> Realization:
    end = run.terminal(call.call_id)
    if end is None:
        raise ValueError(f"scheduled call {call.call_id} has no terminal record in {run.root}")
    if str(call.role) not in _ROLES:
        raise ValueError(f"{call.call_id}: role {str(call.role)!r} is neither a reference nor an evaluation")
    if call.condition is Condition.ACM_ISOLATED:
        _scheduled_text(call)  # whether or not it was sent
    translation = None if parent is None else _translation(parent, run)
    status = end.attrs["terminal"]
    uuid = submitted = level2 = model_version = None
    if end.kind == KIND_ACM:
        if status == NOT_EXECUTED or (end.status == "ok") != (status == OK):
            raise ValueError(f"attempt {_uuid(end.id)}: status {end.status!r} with terminal {status!r}")
        uuid, submitted = _uuid(end.id), _submitted(call, translation, end, run)
        if status == OK:
            level2, model_version = _level2(end, run), end.model_returned
    elif end.kind != KIND_SKIP:
        raise ValueError(f"call {call.call_id}: terminal record of kind {end.kind!r}")
    return Realization(call_id=call.call_id, condition=str(call.condition), group=call.group_id, med=call.medication,
                       profile=call.profile, repetition=call.repetition, block=call.block, role=str(call.role),
                       status=status, uuid=uuid, level2=level2, translation_en=translation, submitted_text=submitted,
                       model_version=model_version, ids=_ids(call, parent, run))


# ---------------------------------------------------------------- loading


def _partitions(meds: set[int]) -> dict[int, str]:
    """Partition of each medication; anything but dev and cal is refused (SealedError for the test partition)."""
    ordered = sorted(meds)
    # Naming an open partition makes a sealed medication a refusal even if the central gate were open.
    splits.check_not_sealed(ordered, partition="dev")
    out: dict[int, str] = {}
    for med in ordered:
        try:
            part = splits.partition_of_med(med)
        except KeyError:
            raise ValueError(f"medication {med} is not in the split manifest") from None
        if part == "test":
            raise SealedError(f"medication {med} belongs to the sealed test partition")
        if part not in OPEN_PARTITIONS:
            raise ValueError(f"medication {med} is in the {part!r} partition: only dev and cal load here")
        out[med] = part
    return out


def load_pilot(run_dir: Path, schedule_path: Path) -> list[Unit]:
    """Every ACM call of the pilot run `run_dir` as a realization, grouped in units sorted by (condition, group,
    profile). `schedule_path` must be the run's schedule: its SHA-256 is the one in run.json (for a file written by
    `Schedule.save` this is also the runner's hash of `Schedule.to_json()`)."""
    manifest = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    raw = schedule_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["schedule_sha256"]:
        raise ValueError(f"{schedule_path} is not the schedule of {run_dir}: its sha256 differs from run.json")
    schedule = Schedule.from_json(raw.decode("utf-8"))
    if schedule.kind != "pilot" or manifest.get("kind") != "pilot":
        raise ValueError(f"not a pilot run: schedule kind {schedule.kind!r}, run kind {manifest.get('kind')!r}")
    calls = [c for c in schedule.calls if c.service is Service.ACM
             and c.condition in (Condition.ACM_ISOLATED, Condition.FULL_PIPELINE)]
    partition_of = _partitions({c.medication for c in calls})  # before the run's files are read
    meds_of_group: dict[str, set[int]] = defaultdict(set)
    for c in calls:
        meds_of_group[c.group_id].add(c.medication)
    if any(len(meds) > 1 for meds in meds_of_group.values()):
        raise ValueError("a campaign group has more than one medication (D-H2.14)")

    run = _Run.read(run_dir)
    by_id = {c.call_id: c for c in schedule.calls}
    members: dict[tuple[str, str, str | None], list[Realization]] = defaultdict(list)
    for call in calls:
        parent: ScheduledCall | None = None
        if call.condition is Condition.FULL_PIPELINE:
            parent = by_id.get(call.parent or "")
            if (parent is None or parent.service is not Service.TRANSLATE
                    or parent.condition is not Condition.TRANSLATION_ISOLATED
                    or (parent.group_id, parent.medication, parent.profile, parent.repetition)
                    != (call.group_id, call.medication, call.profile, call.repetition)):
                raise ValueError(f"{call.call_id}: its parent is not the translation of the same text, profile and "
                                 f"repetition")
        r = _realization(call, parent, run)
        members[(r.condition, r.group, r.profile)].append(r)

    units = []
    for (condition, group, profile), rs in sorted(members.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2] or "")):
        if len({r.repetition for r in rs}) != len(rs):
            raise ValueError(f"unit {group}/{profile}: repeated repetition numbers")
        med = rs[0].med
        units.append(Unit(partition=partition_of[med], group=group, med=med, condition=condition, profile=profile,
                          realizations=tuple(sorted(rs, key=lambda r: r.repetition))))
    return units
