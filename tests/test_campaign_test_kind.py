"""Study C test design (campaign.schedule.plan_test): rehearsal and test kinds, roles 3 + 2, one repetition per block,
quota redistribution, the unchanged pilot, retries of connection drops and timeouts, and the test plan file."""

import dataclasses
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

import pytest
from test_campaign_runner import (Clock, Fakes, attempts, make_runner, prov, reconciles, reserves, schedule_of,
                                  tr_call, tr_fail, tr_ok)
from test_campaign_schedule import GuardedSource, make_plan, meds_outside, synthetic
import yaml

from habench.campaign import release as release_mod
from habench.campaign.calls import Condition, Role
from habench.campaign.plan import Plan, RepeatDesign, plan_from_dict
from habench.campaign.release import VerifiedRelease
from habench.campaign.schedule import (ManifestRow, ScheduleError, check_schedule, plan_pilot, plan_smoke,
                                       plan_test, selection_summary)
from habench.campaign.texts import DictTextSource
from habench.types import SealedError

ROOT = Path(__file__).resolve().parents[1]
DESIGN = RepeatDesign(texts=30, repetitions=5, references=3, blocks=5)


def plan_with_test(**over: object) -> Plan:
    return dataclasses.replace(make_plan(), campaign_id="c-test", test=DESIGN, **over)


def released(plan_sha256: str, campaign_id: str = "c-test") -> VerifiedRelease:
    """What verify_release returns for an accepted record (tests of the planner only)."""
    return VerifiedRelease(campaign_id, "r" * 64, plan_sha256, "c" * 40, ("ctest-01",), 20.0, 21.5,
                           token=release_mod._RELEASE_TOKEN)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---- the pilot is unchanged ------------------------------------------------------------------------------------


def test_pilot_and_smoke_schedules_are_byte_identical_to_the_pilot_01_code() -> None:
    """Golden hashes computed with the code of pilot-01 (58a45da) on the synthetic fixture."""
    rows, texts = synthetic()
    pilot = plan_pilot(rows, "m" * 64, make_plan(), "p" * 64, texts)
    smoke = plan_smoke(rows, "m" * 64, make_plan(), "p" * 64, texts)
    assert (len(pilot.calls), sha(pilot.to_json())) == (
        4200, "cedcf4b18374ab75383ad457784b169b72aa8f95907c23575c010c3e41646790")
    assert (len(smoke.calls), sha(smoke.to_json())) == (
        100, "4f9c6c0ef41ff0b9a4832c3d9b6334fa969b588eb79785b1340799d4cfe4e116")


def test_pilot_keeps_the_strict_quota() -> None:
    rows, texts = synthetic()
    starved = {m: None for r in rows if r.stratum == "c" for m in r.medications}
    with pytest.raises(ValueError, match="stratum 'c'"):
        plan_pilot(rows, "m" * 64, make_plan(), "p" * 64, DictTextSource({**texts._submitted, **starved}, texts._pt))


# ---- rehearsal and test kinds ----------------------------------------------------------------------------------


def test_rehearsal_without_release_reads_only_dev_cal() -> None:
    rows, texts = synthetic()
    guarded = GuardedSource(texts, meds_outside(rows, {"dev", "cal"}))
    s = plan_test(rows, "m" * 64, plan_with_test(), "p" * 64, guarded, None)
    assert s.kind == "rehearsal"
    n_profiles = len(make_plan().profiles)
    assert len(s.calls) == DESIGN.texts * DESIGN.repetitions * (1 + 2 * n_profiles)
    assert len({c.group_id for c in s.calls}) == DESIGN.texts  # one text per group


def test_test_kind_reads_only_the_test_partition() -> None:
    rows, texts = synthetic()
    plan = dataclasses.replace(plan_with_test(), test=dataclasses.replace(DESIGN, texts=10))
    guarded = GuardedSource(texts, meds_outside(rows, {"test"}))
    s = plan_test(rows, "m" * 64, plan, "p" * 64, guarded, released("p" * 64))
    assert s.kind == "test"
    test_groups = {r.group_id for r in rows if r.partition == "test"}
    assert {c.group_id for c in s.calls} == test_groups


@pytest.mark.parametrize("release", [object(), "release"])
def test_anything_but_a_verified_release_keeps_the_test_sealed(release: object) -> None:
    rows, texts = synthetic()
    with pytest.raises(SealedError):
        plan_test(rows, "m" * 64, plan_with_test(), "p" * 64, texts, release)  # type: ignore[arg-type]


@pytest.mark.parametrize("plan_sha, campaign", [("q" * 64, "c-test"), ("p" * 64, "other")])
def test_a_release_of_another_plan_keeps_the_test_sealed(plan_sha: str, campaign: str) -> None:
    rows, texts = synthetic()
    guarded = GuardedSource(texts, meds_outside(rows, set()))
    with pytest.raises(SealedError, match="does not cover this plan"):
        plan_test(rows, "m" * 64, plan_with_test(), "p" * 64, guarded, released(plan_sha, campaign))


def test_plan_without_a_test_section_is_refused() -> None:
    rows, texts = synthetic()
    with pytest.raises(ValueError, match="no test section"):
        plan_test(rows, "m" * 64, make_plan(), "p" * 64, texts, None)


def test_rehearsal_call_ids_differ_from_the_pilot() -> None:
    rows, texts = synthetic()
    pilot = plan_pilot(rows, "m" * 64, make_plan(), "p" * 64, texts)
    rehearsal = plan_test(rows, "m" * 64, plan_with_test(), "p" * 64, texts, None)
    assert not {c.call_id for c in pilot.calls} & {c.call_id for c in rehearsal.calls}


def test_rehearsal_is_reproducible() -> None:
    rows, texts = synthetic()
    a = plan_test(rows, "m" * 64, plan_with_test(), "p" * 64, texts, None)
    b = plan_test(rows, "m" * 64, plan_with_test(), "p" * 64, texts, None)
    assert a.to_json() == b.to_json()


# ---- roles and blocks ------------------------------------------------------------------------------------------


def test_three_references_two_evaluations_one_repetition_per_block() -> None:
    rows, texts = synthetic()
    s = plan_test(rows, "m" * 64, plan_with_test(), "p" * 64, texts, None)
    units: dict[tuple[int, str | None], list] = defaultdict(list)
    for c in s.calls:
        if c.condition is not Condition.FULL_PIPELINE:
            units[(c.medication, c.profile)].append(c)
        assert c.block == c.repetition  # repetition r runs in block r
    for members in units.values():
        assert sorted(c.repetition for c in members) == [0, 1, 2, 3, 4]
        assert Counter(c.role for c in members) == {Role.REFERENCE: 3, Role.EVALUATION: 2}
    for block in range(DESIGN.blocks):
        in_block = [c for c in s.calls if c.block == block]
        assert {c.role for c in in_block} == {Role.REFERENCE, Role.EVALUATION}
        assert {c.condition for c in in_block} == set(Condition) - {Condition.SMOKE}
    by_id = {c.call_id: c for c in s.calls}
    for c in s.calls:
        if c.parent is not None:
            p = by_id[c.parent]
            assert (c.role, c.block, c.repetition) == (p.role, p.block, p.repetition) and p.order < c.order


def test_check_schedule_enforces_the_test_design() -> None:
    rows, texts = synthetic()
    plan = plan_with_test()
    s = plan_test(rows, "m" * 64, plan, "p" * 64, texts, None)
    victim = next(c for c in s.calls if c.condition is Condition.ACM_ISOLATED and c.role is Role.EVALUATION)
    flipped = tuple(dataclasses.replace(c, role=Role.REFERENCE) if c.call_id == victim.call_id else c
                    for c in s.calls)
    with pytest.raises(ScheduleError, match="4 references, expected 3"):
        check_schedule(dataclasses.replace(s, calls=flipped), plan)
    with pytest.raises(ScheduleError, match="no design"):
        check_schedule(s, make_plan())


# ---- quota -----------------------------------------------------------------------------------------------------


def starved_pool() -> tuple[list[ManifestRow], DictTextSource]:
    """Test groups of one medication: stratum a 20 (15 ineligible), b 20, c 10."""
    rows, sub, pt = [], {}, {}
    for stratum, n, bad in (("a", 20, 15), ("b", 20, 0), ("c", 10, 0)):
        for i in range(n):
            med = 1000 + len(rows)
            rows.append(ManifestRow(f"g{len(rows):04d}", "test", (med,), 1, stratum, 0.5))
            sub[med] = None if i < bad else f"submitted text {med}"
            pt[med] = f"indicação em português {med}"
    return rows, DictTextSource(sub, pt)


def test_shortfall_is_redistributed_by_largest_remainder() -> None:
    rows, texts = starved_pool()
    plan = dataclasses.replace(plan_with_test(), test=dataclasses.replace(DESIGN, texts=20))
    s = plan_test(rows, "m" * 64, plan, "p" * 64, texts, released("p" * 64))
    stratum = {r.group_id: r.stratum for r in rows}
    chosen = Counter(stratum[g] for g in {c.group_id for c in s.calls})
    # quotas 8/8/4; a has 5 eligible groups; the 3 missing go to b and c by their unvisited groups (12, 6): 2 and 1
    assert chosen == {"a": 5, "b": 10, "c": 5}
    assert sorted(m for m, _ in s.excluded) == list(range(1000, 1015))
    summary = selection_summary(s, rows)
    assert summary["a"] == {"groups": 20, "chosen": 5, "rejected": 15, "inclusion_prob": 0.25}
    assert summary["b"]["chosen"] == 10 and summary["c"]["inclusion_prob"] == 0.5


def test_shortfall_beyond_the_pool_raises() -> None:
    rows, texts = starved_pool()
    plan = dataclasses.replace(plan_with_test(), test=dataclasses.replace(DESIGN, texts=36))
    with pytest.raises(ValueError, match="only 35 eligible groups for 36 texts"):
        plan_test(rows, "m" * 64, plan, "p" * 64, texts, released("p" * 64))


# ---- retries of the test plan ----------------------------------------------------------------------------------


def load_test_plan() -> Plan:
    raw = (ROOT / "repro" / "campaign_plan_test_usw2geo.yaml").read_text(encoding="utf-8")
    return plan_from_dict(yaml.safe_load(raw))


@pytest.mark.parametrize("code", ["ConnectionClosedError", "ReadTimeoutError"])
def test_connection_drop_and_timeout_are_retried_with_a_new_reservation(tmp_path: Path, code: str) -> None:
    plan = load_test_plan()
    fakes = Fakes(tr_fn=lambda n, p, prompt: tr_fail(p, prompt, code) if n == 0 else tr_ok(p, prompt))
    runner = make_runner(tmp_path, schedule_of(tr_call(0)), fakes, plan=plan, clock=Clock())
    result = runner.run()
    assert result.n_ok == 1 and result.n_failed == 0 and len(fakes.tr_calls) == 2
    res = reserves(runner.ledger)
    assert len({e["attempt_id"] for e in res}) == 2 and [e["meta"]["attempt"] for e in res] == [1, 2]
    rec = reconciles(runner.ledger)
    assert rec[res[0]["attempt_id"]]["basis"] == "worst_case_failed"
    assert rec[res[0]["attempt_id"]]["usd"] == pytest.approx(res[0]["usd"])
    acts = attempts(prov(tmp_path))
    assert [a.attrs["terminal"] for a in acts] == [None, "ok"]
    assert {a.attrs["repetition"] for a in acts} == {0}  # a retry is not a repetition


def test_the_pilot_plan_did_not_retry_connection_drops(tmp_path: Path) -> None:
    raw = (ROOT / "repro" / "campaign_plan_us_west_2_geo.yaml").read_text(encoding="utf-8")
    plan = plan_from_dict(yaml.safe_load(raw))
    fakes = Fakes(tr_fn=lambda n, p, prompt: tr_fail(p, prompt, "ConnectionClosedError"))
    result = make_runner(tmp_path, schedule_of(tr_call(0)), fakes, plan=plan).run()
    assert result.n_failed == 1 and len(fakes.tr_calls) == 1


# ---- the test plan file ----------------------------------------------------------------------------------------


def test_test_plan_differs_from_the_pilot_plan_only_where_declared() -> None:
    pilot = plan_from_dict(yaml.safe_load((ROOT / "repro" / "campaign_plan_us_west_2_geo.yaml").read_text("utf-8")))
    test = load_test_plan()
    changed = {f.name for f in dataclasses.fields(Plan) if getattr(pilot, f.name) != getattr(test, f.name)}
    assert changed == {"retry", "price_source", "campaign_id", "test"}
    assert test.retry.retryable == (*pilot.retry.retryable, "ConnectionClosedError")
    assert (test.retry.max_attempts, test.retry.backoff_s) == (pilot.retry.max_attempts, pilot.retry.backoff_s)
    assert test.campaign_id == "study-c-test-v1"
    assert test.test == RepeatDesign(texts=150, repetitions=5, references=3, blocks=5)
    assert test.cap_usd == pilot.cap_usd == 30.0  # the test cap comes from the user's release record
