"""The real pilot-01 run (dev and cal groups) read as realizations: counts, failures, variation at levels 2 and 3.

Reads about 2,400 ACM responses from <HAB_DATA_DIR>/campaign/pilot-01 and runs HealDB V2 on each of them twice (on
the level-2 text and on the raw body). Run it alone: uv run pytest -m dumps tests/test_campaign_pilot_h2.py
A missing run directory is an error, not a skip.
"""

import json
import os
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest

from habench.campaign.calls import pipeline_acm_text, sha256_text
from habench.campaign.realizations import (
    ACM_ISOLATED, EVALUATION, FAILED, NOT_EXECUTED, OK, PIPELINE, REFERENCE, Realization, Unit, emulate, load_pilot,
)
from habench.pipeline.catalog import V2
from habench.pipeline.core import run as run_core
from habench.pipeline.evidence import Evidence
from habench.pipeline.mapping import load_hierarchy

pytestmark = pytest.mark.dumps

DATA_DIR = Path(os.environ.get("HAB_DATA_DIR", "/home/vinicius/hab-data"))
RUN_DIR = DATA_DIR / "campaign" / "pilot-01"
SCHEDULE = DATA_DIR / "campaign" / "schedules" / "pilot_usw2geo.json"
PROFILES = ("commercial", "commercial_t0", "open_weights")


class Decider:
    """HealDB V2 decision on one ACM response text (the Decider of docs/campanha/analise_piloto.py)."""

    def __init__(self) -> None:
        self.hierarchy = load_hierarchy("v2")
        self.cache: dict[tuple[int, str], dict] = {}

    def __call__(self, med: int, text: str) -> dict:
        key = (med, sha256_text(text))
        if key not in self.cache:
            self.cache[key] = dict(run_core(V2, Evidence.from_responses([(med, text)]), self.hierarchy).attrs)
        return self.cache[key]


@pytest.fixture(scope="module")
def units() -> list[Unit]:
    return load_pilot(RUN_DIR, SCHEDULE)


@pytest.fixture(scope="module")
def analysis() -> dict:
    return json.loads((RUN_DIR / "analysis.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def decide() -> Decider:
    return Decider()


def pipeline(units: list[Unit], profile: str) -> list[Unit]:
    return [u for u in units if u.condition == PIPELINE and u.profile == profile]


def varying(units: list[Unit], key: Callable[[Realization], object]) -> int:
    """Units whose available realizations have more than one distinct value of `key`."""
    return sum(len({key(r) for r in u.realizations if r.available}) > 1 for u in units)


def test_sixty_groups_and_240_units_of_six_references_and_four_evaluations(units: list[Unit]):
    pairs = {(u.group, u.partition) for u in units}
    assert len(pairs) == len({g for g, _ in pairs}) == 60  # one partition per group
    assert Counter(p for _, p in pairs) == {"dev": 43, "cal": 17}
    assert len(units) == 240
    assert Counter(u.condition for u in units) == {ACM_ISOLATED: 60, PIPELINE: 180}
    assert all(len(pipeline(units, p)) == 60 for p in PROFILES)
    assert {len({u.med for u in units if u.group == g}) for g, _ in pairs} == {1}  # one medication per group
    for u in units:
        assert len(u.realizations) == 10
        assert Counter(r.role for r in u.realizations) == {REFERENCE: 6, EVALUATION: 4}
        assert [r.repetition for r in u.realizations] == list(range(10))
        assert all(r.block == r.repetition for r in u.realizations)  # spec §1: in the pilot the block is the repetition


def test_not_executed_calls_per_profile(units: list[Unit], analysis: dict):
    not_executed = Counter(u.profile for u in units for r in u.realizations if r.status == NOT_EXECUTED)
    assert not_executed == {"commercial": 2, "commercial_t0": 3, "open_weights": 4}
    assert analysis["summary"]["execution"]["not_executed"] == {f"full_pipeline|{p}": n
                                                                for p, n in not_executed.items()}
    assert all(r.status == OK for u in units if u.condition == ACM_ISOLATED for r in u.realizations)
    assert not [r for u in units for r in u.realizations if r.status == FAILED]  # only translations failed
    for u in units:
        for r in u.realizations:
            assert r.available == (r.status == OK) == (r.level2 is not None) == (r.uuid is not None)
            assert (r.status == NOT_EXECUTED) == (r.submitted_text is None)


def test_pipeline_realizations_carry_the_translation_and_the_text_sent(units: list[Unit]):
    for u in units:
        for r in u.realizations:
            if u.condition == ACM_ISOLATED:
                assert r.translation_en is None and r.profile is None and r.submitted_text
            elif r.available:
                assert r.translation_en and r.submitted_text == pipeline_acm_text(r.translation_en)
            else:
                assert r.translation_en is None  # the translation failed, so nothing was sent
            assert r.call_id in r.ids and (r.uuid is None or r.uuid in r.ids)
            assert r.ids == tuple(sorted(set(r.ids)))
            if r.available:  # call id, attempt id and request id; a pipeline call also has its translation's
                assert len(r.ids) == (3 if u.condition == ACM_ISOLATED else 6)


def test_level2_variation_matches_the_pilot_analysis(units: list[Unit], analysis: dict):
    assert {p: varying(pipeline(units, p), lambda r: r.level2) for p in PROFILES} == {
        "commercial": 56, "commercial_t0": 37, "open_weights": 47}
    assert {p: analysis["summary"]["pipeline"][p]["l2"]["varying"] for p in PROFILES} == {
        "commercial": 56, "commercial_t0": 37, "open_weights": 47}
    isolated = [u for u in units if u.condition == ACM_ISOLATED]
    assert varying(isolated, lambda r: r.level2) == 0 == analysis["summary"]["acm_isolated"]["l2"]["varying"]


def test_v2_decision_variation_matches_the_pilot_analysis(units: list[Unit], analysis: dict, decide: Decider):
    def decision(r: Realization) -> frozenset:
        return frozenset(decide(r.med, r.level2))

    assert {p: varying(pipeline(units, p), decision) for p in PROFILES} == {
        "commercial": 38, "commercial_t0": 21, "open_weights": 29}
    assert {p: analysis["summary"]["pipeline"][p]["l3_set"]["varying"] for p in PROFILES} == {
        "commercial": 38, "commercial_t0": 21, "open_weights": 29}
    assert varying([u for u in units if u.condition == ACM_ISOLATED], decision) == 0


def test_evaluation_decisions_seen_among_the_references(units: list[Unit], decide: Decider):
    def seen_in_references(of: list[Unit]) -> tuple[int, int]:
        """As the analysis counts them: only units with an available reference and an available evaluation."""
        seen = total = 0
        for u in of:
            refs = {frozenset(decide(r.med, r.level2)) for r in u.realizations if r.role == REFERENCE and r.available}
            evals = [frozenset(decide(r.med, r.level2)) for r in u.realizations
                     if r.role == EVALUATION and r.available]
            if refs and evals:
                seen += sum(d in refs for d in evals)
                total += len(evals)
        return seen, total

    assert {p: seen_in_references(pipeline(units, p)) for p in PROFILES} == {
        "commercial": (179, 240), "commercial_t0": (221, 238), "open_weights": (211, 238)}


def test_decision_on_level2_equals_decision_on_the_raw_body(units: list[Unit], decide: Decider):
    checked = 0
    for u in units:
        for r in u.realizations:
            if r.available:
                body = (RUN_DIR / "raw" / f"{r.uuid}.body").read_bytes().decode("utf-8")
                assert decide(r.med, r.level2) == decide(r.med, body), (r.call_id, r.uuid)
                checked += 1
    assert checked == 2391  # 600 ACM isolated + 1,791 full-pipeline calls that ended ok


def test_load_twice_gives_equal_units_and_emulation_is_deterministic(units: list[Unit]):
    again = load_pilot(RUN_DIR, SCHEDULE)
    assert again == units
    draws = [emulate(u) for u in units]
    assert draws == [emulate(u) for u in again]
    for u, d in zip(units, draws):
        refs = [r for r in u.realizations if r.role == REFERENCE]
        evals = [r for r in u.realizations if r.role == EVALUATION]
        assert len(d.references) == 3 and set(d.references) <= set(refs)
        assert d.pair[0] != d.pair[1] and set(d.pair) <= set(evals)
        assert d.formed == all(e.available for e in d.pair)
        assert d.reason == ("" if d.formed else "evaluation_unavailable")
        assert d.k_eff == sum(r.available for r in d.references)
    assert len({(tuple(r.repetition for r in d.references), tuple(e.repetition for e in d.pair))
                for d in draws}) > 10  # draws differ across units
