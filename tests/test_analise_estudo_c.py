"""Study C analysis script (`docs/campanha/analise_estudo_c.py`): the statistics on synthetic units and, with the
pilot run (`-m dumps`), the reproduction of the pilot's block tables and the input check of (f1)."""

import importlib.util
import json
import math
import os
from itertools import combinations
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "docs" / "campanha" / "analise_estudo_c.py"
PILOT = Path(os.environ.get("HAB_DATA_DIR", "/home/vinicius/hab-data")) / "campaign" / "pilot-01"
PROFILES = ("commercial", "commercial_t0", "open_weights")


@pytest.fixture(scope="module")
def c():
    spec = importlib.util.spec_from_file_location("analise_estudo_c", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def real(block: int, value, role: str = "reference", status: str = "ok", **extra) -> dict:
    """One synthetic realization with every field the analyses read."""
    return {"call_id": f"c{block}{value}", "block": block, "repetition": block, "role": role, "input": f"in-{value}",
            "model_version": "v1", "l1": f"l1-{value}", "l2": f"l2-{value}", "l3": (value,),
            "l3_set": frozenset({value}) if status == "ok" else frozenset(), "decision_status": status,
            "v1_set": frozenset({value}) if status == "ok" else frozenset(), "v1_status": status,
            "text": f"text {value}", "normalized": f"text {value}", **extra}


def unit(values: list, statuses: list | None = None) -> list[dict]:
    """Five realizations in blocks 0-4: three references, then two evaluations (the test design)."""
    statuses = statuses or ["ok"] * len(values)
    return [real(b, v, "reference" if b < 3 else "evaluation", s) for b, (v, s) in enumerate(zip(values, statuses))]


def test_block_shares_are_symmetric_shares_of_the_other_realizations(c):
    shares = c.block_shares(unit(["A", "A", "B", "A", "A"]), "v1_set")
    assert shares == {0: 0.75, 1: 0.75, 2: 0.0, 3: 0.75, 4: 0.75}


def test_two_realizations_in_one_block_stop_the_analysis(c):
    obs = unit(["A", "A", "A"])
    obs[1]["block"] = 0
    with pytest.raises(ValueError, match="same block"):
        c.block_shares(obs, "v1_set")


def test_fewer_than_two_realizations_give_no_share(c):
    assert c.block_shares(unit(["A"]), "v1_set") is None


def test_unavailable_decision_is_excluded_never_an_empty_set(c):
    units = {(c.PIPELINE, 1, "commercial"): unit(["A"] * 5, ["ok", "ok", "failed", "ok", "ok"])}
    out = c.block_section(units, c.Boot([1], 20), c.PIPELINE, "v1_set", "v1_status")
    assert out["realizations_decision_unavailable"] == 1
    assert set(out["by_profile"]["commercial"]) == {"0", "1", "3", "4"}  # read as an empty set, block 2 would be 0
    assert all(x["estimate"] == 1.0 for x in out["by_profile"]["commercial"].values())


def test_block_section_by_profile_and_pooled(c):
    units = {(c.PIPELINE, 1, "commercial"): unit(["A", "A", "A", "A", "A"]),
             (c.PIPELINE, 2, "commercial"): unit(["A", "B", "A", "B", "A"]),
             (c.PIPELINE, 1, "open_weights"): unit(["A", "A", "A", "A", "B"]),
             (c.PIPELINE, 3, "open_weights"): unit(["A"])}
    out = c.block_section(units, c.Boot([1, 2, 3], 50), c.PIPELINE, "v1_set", "v1_status")
    assert out["units"] == 4 and out["units_fewer_than_2_available"] == 1
    assert out["by_profile"]["commercial"]["1"]["estimate"] == pytest.approx((1.0 + 0.25) / 2)
    assert out["by_profile"]["open_weights"]["4"]["estimate"] == 0.0
    assert out["pooled"]["4"]["estimate"] == pytest.approx((1.0 + 0.5 + 0.0) / 3)
    assert out["by_profile_range"]["open_weights"] == [0.0, 0.75]


def test_clopper_pearson_upper_bound(c):
    for n in (1, 7, 150):
        assert c.cp_upper(0, n) == pytest.approx(1 - 0.025 ** (1 / n))
        assert c.cp_upper(n, n) == 1.0
    assert c.cp_upper(1, 150) < c.cp_upper(2, 150) < c.cp_upper(10, 150)


def test_varied_in_five_is_the_exact_mean_over_subsamples(c):
    vals = ["a", "a", "a", "b", "b", "c", "a", "a", "b", "a"]
    brute = [len({vals[i] for i in s}) > 1 for s in combinations(range(len(vals)), 5)]
    assert c.varied_in(vals) == pytest.approx(sum(brute) / len(brute))
    assert c.varied_in(["a"] * 5) == 0.0 and c.varied_in(["a"] * 4) is None


def test_evaluation_seen_is_the_mean_over_reference_choices(c):
    refs, evs = ["a", "b", "a", "c", "a", "b"], ["a", "c", "d", "b"]
    obs = [real(i, v, "reference") for i, v in enumerate(refs)] + [real(6 + i, v, "evaluation")
                                                                    for i, v in enumerate(evs)]
    brute = [sum(e in {f"text {r}" for r in ch} for e in [f"text {v}" for v in evs]) / len(evs)
             for ch in combinations(refs, 3)]
    assert c.evaluation_seen(obs, "text", None) == pytest.approx(sum(brute) / len(brute))
    assert c.evaluation_seen(obs[:2] + obs[6:], "text", None) is None


def test_bootstrap_is_deterministic_and_centred_on_the_estimate(c):
    parts = {m: (v, 1) for m, v in zip(range(30), [i % 3 / 2 for i in range(30)])}
    a, b = c.Boot(list(range(30)), 200).mean(parts), c.Boot(list(range(30)), 200).mean(parts)
    assert a == b
    assert a["estimate"] == pytest.approx(sum(v for v, _ in parts.values()) / 30)
    assert a["ci95"][0] <= a["estimate"] <= a["ci95"][1]


def test_rate_without_events_has_only_the_bound(c):
    out = c.rate(c.Boot([1, 2, 3], 20), {1: False, 2: False, 3: False})
    assert out["with"] == 0 and "ci95" not in out
    assert out["cp_upper_97_5"] == pytest.approx(1 - 0.025 ** (1 / 3))


def synthetic_units(c) -> dict:
    units = {}
    for m in (1, 2, 3, 4):
        units[(c.ACM, m, None)] = unit(["A"] * 5)
        for p in PROFILES:
            vals = ["A", "A", "B", "A", "A"] if (m + len(p)) % 2 else ["A"] * 5
            units[(c.TRANSLATION, m, p)] = unit(vals)
            units[(c.PIPELINE, m, p)] = unit(vals)
    return units


def test_analyze_end_to_end_on_synthetic_units(c):
    out = c.analyze(synthetic_units(c), [], [], b=50, pilot_units=synthetic_units(c))
    assert out["texts"] == 4
    assert out["f2_block_agreement_implementation_secondary"]["status"] == "not_executed"
    assert out["b_acm"]["acm_isolated"]["l2"]["with"] == 0
    assert out["b_acm"]["acm_isolated"]["l2"]["cp_upper_97_5"] == pytest.approx(1 - 0.025 ** (1 / 4))
    for p in PROFILES:
        assert 0.0 <= out["a_pipeline_pairs_differing_v2"][p]["estimate"] <= 1.0
        assert set(out["f1_block_agreement_v1_primary"]["pipeline"]["by_profile"][p]) == {"0", "1", "2", "3", "4"}
    test, pilot = out["e_harmonized"]["test"], out["e_harmonized"]["pilot"]
    for key, per in test.items():  # same units on both sides: same point estimates, intervals only on the test side
        for p, metrics in per.items():
            for name, x in metrics.items():
                assert x["estimate"] == pilot[key][p][name]["estimate"] and "ci95" not in pilot[key][p][name]
    assert out["d_t0_vs_default"]["texts"] == 4
    json.dumps(out, default=list)


@pytest.fixture(scope="module")
def pilot(c):
    if not (PILOT / "prov.jsonl").is_file():
        pytest.skip("pilot-01 run directory not available")
    return c.load_units(PILOT)


@pytest.mark.dumps
def test_pilot_block_tables_are_reproduced(c, pilot):
    units = pilot[0]
    stored = json.loads((PILOT / "analysis.json").read_text(encoding="utf-8"))["summary"]["agreement_by_block"]
    boot = c.Boot(sorted({m for _, m, _ in units}), 10)
    for condition, field, status, name in ((c.TRANSLATION, "text", None, "translation"),
                                           (c.PIPELINE, "l3_set", "decision_status", "pipeline_l3")):
        out = c.block_section(units, boot, condition, field, status)
        got = {p: {b: round(x["estimate"], 4) for b, x in t.items()} for p, t in out["by_profile"].items()}
        assert got == stored[name]


@pytest.mark.dumps
def test_pilot_v1_decision_does_not_depend_on_the_input_form(c, pilot):
    units, _, _, check = pilot
    assert check["responses"] > 0 and check["v1_level2_differs_from_raw_body"] == 0
    assert not any(o[s] in c.UNAVAILABLE for obs in units.values() for o in obs
                   for s in ("decision_status", "v1_status") if s in o)
    f1 = c.block_section(units, c.Boot(sorted({m for _, m, _ in units}), 10), c.PIPELINE, "v1_set", "v1_status")
    assert f1["units"] == 180 and f1["units_fewer_than_2_available"] == 0
    assert all(math.isfinite(x["estimate"]) for t in f1["by_profile"].values() for x in t.values())
