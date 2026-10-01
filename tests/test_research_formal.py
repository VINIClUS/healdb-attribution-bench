"""research/formal: the property registry, the committed results and (marker `formal`) a fresh run of Alloy and TLC."""

import json
import re

import pytest

from habench.research import formal

ID = re.compile(r"^(ALS|TLA)-[A-Z]+-\d{2}$")
RAW = {"alloy": {"SAT", "UNSAT"}, "tlc": {"no_error", "invariant_violated", "property_violated"}}
PASSING = {"UNSAT", "no_error"}


@pytest.fixture(scope="module")
def props():
    return formal.load_properties()


@pytest.fixture(scope="module")
def results():
    return json.loads(formal.RESULTS.read_text(encoding="utf-8"))


def test_registry_is_well_formed(props):
    ids = [p["id"] for p in props]
    assert len(ids) == len(set(ids))
    for p in props:
        assert ID.match(p["id"]), p["id"]
        assert p["tool"] in RAW and (formal.FORMAL / p["file"]).is_file()
        assert p["rq"] and p["question"].strip() and p["statement"].strip() and p["finding"].strip()
        source = (formal.FORMAL / p["file"]).read_text(encoding="utf-8")
        for r in p["runs"]:
            assert r["role"] in {"check", "mutant", "witness"} and r["expect"] in RAW[p["tool"]]
            if p["tool"] == "alloy":
                assert re.search(rf"^\s*(run|check)\s+{re.escape(r['command'])}\b", source, re.M), r["command"]
            else:
                cfg = formal.FORMAL / r["config"]
                assert cfg.is_file() and cfg.name.startswith(formal.FORMAL.joinpath(p["file"]).stem + "_")
                assert (r["expect"] == "invariant_violated") == ("violated" in r)
                if "violated" in r:
                    assert re.search(rf"^{re.escape(r['violated'])} ==", source, re.M), r["violated"]


def test_every_passing_check_has_a_witness_or_mutant(props):
    """Non-vacuity: a property whose check passes is paired with an instance that must exist or a variant that fails."""
    for p in props:
        if any(r["role"] == "check" and r["expect"] in PASSING for r in p["runs"]):
            assert any(r["role"] in {"witness", "mutant"} or r["expect"] not in PASSING for r in p["runs"]), p["id"]


def test_every_tlc_configuration_is_used(props):
    used = {r["config"] for p in props for r in p["runs"] if "config" in r}
    on_disk = {f"tla/{c.name}" for c in (formal.FORMAL / "tla").glob("*.cfg")}
    assert on_disk == used


def test_results_match_the_registry_and_agree(props, results):
    expected = [(p["id"], i, r) for p in props for i, r in enumerate(p["runs"], start=1)]
    assert [(r["property"], r["run"]) for r in results["runs"]] == [(pid, i) for pid, i, _ in expected]
    for (pid, _, spec), got in zip(expected, results["runs"], strict=True):
        assert got["role"] == spec["role"] and got["expect"] == spec["expect"], pid
        assert got.get("command") == spec.get("command") and got.get("config") == spec.get("config"), pid
        assert got["raw"] == spec["expect"] and got["agrees"], (pid, got["raw"])
        if got["tool"] == "tlc":
            assert got["violated"] == spec.get("violated")
            assert got["states_generated"] >= got["distinct_states"] > 0


def test_results_name_the_pinned_tools(results):
    pins = formal.toolchains()
    assert results["tools"]["alloy"] == {"version": pins["alloy"]["version"], "sha256": pins["alloy"]["sha256"]}
    tla = results["tools"]["tla2tools"]
    assert (tla["version"], tla["sha256"]) == (pins["tla2tools"]["version"], pins["tla2tools"]["sha256"])


@pytest.mark.formal
def test_fresh_run_reproduces_the_committed_results(results, tmp_path, monkeypatch):
    monkeypatch.setenv("HAB_RESEARCH_LOGS", str(tmp_path))
    assert formal.run_all() == results
