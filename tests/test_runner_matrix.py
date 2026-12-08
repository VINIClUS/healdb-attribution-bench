import json
from dataclasses import dataclass

from habench.oracle import toy
from habench.oracle.contrast import make_contrast
from habench.oracle.truth import CellSpec
from habench.pipeline.catalog import V1
from habench.runner.batch import Batch, IdentConfig
from habench.runner.matrix import (
    CAPABILITIES,
    DEFAULT_METHODS,
    INFO_VIEWS,
    calibrated_id,
    cells,
    patch_na,
    structural_na,
)
from habench.types import SYSTEM_ICD10_WHO, AssocKey
from habench.views.build import Texts

HIER = toy.hierarchy()
MED = 930_000_001


@dataclass(frozen=True)
class Sc:
    contrast: object
    family: str
    subfamily: str
    queries: tuple
    inclusion: dict
    notes: tuple = ()
    confirmatory: bool = True


def _toy_scenario():
    ev = toy.evidence({MED: toy.response([toy.entity(1, 0.58, [("C61", 0.9)])])})
    c = make_contrast("cbatch", "g", [MED], "who", V1, V1.with_(ent_thr=0.55), check_sealed=False)
    key = AssocKey(MED, SYSTEM_ICD10_WHO, HIER.version, "C61")
    return ev, Sc(c, "F", "ent_thr", (("q1", key),), {"q1": 1.0})


def test_patch_na_is_exactly_the_cells_without_the_full_response():
    views = (*INFO_VIEWS, "L3-R", "L3-M")
    for v in views:
        for cap in CAPABILITIES:
            if structural_na(v, cap):
                continue
            assert patch_na(v, cap) == (not CellSpec.of(v, cap).full_response), (v, cap)
    assert patch_na("L1", "R-C") and patch_na("L2-M-A2", "R-A") and not patch_na("L2-M", "R-A")


def test_patch_contrast_drops_l1_for_every_method_and_reports_it():
    na: list = []
    plain = cells("F", info_cross=True)
    patched = cells("F", has_patch=True, info_cross=True, na=na)
    assert sorted(patched + na) == sorted(plain)
    assert {(x.view, x.capability) for x in na if x.method != "m"} == {("L1", "R-C")}
    assert {x.method for x in na if x.view == "L1"} == set(DEFAULT_METHODS)
    assert not any(x.view == "L1" for x in patched)


def test_every_equivalence_points_to_a_cell_that_runs():
    """Audit m2: one hop always reaches an executed cell (eval resolves a single hop)."""
    for has_prep in (False, True):
        cs = cells("I", has_prep=has_prep)
        run = {(x.view, x.capability, x.budget, x.method) for x in cs if x.runs}
        for x in cs:
            if not x.runs:
                assert (*x.equivalent_to, x.budget, x.method) in run, x
    l3 = {x.equivalent_to for x in cells("I") if x.view == "L3-M" and x.capability == "R-B"}
    assert l3 == {("L2-M", "R-A")}


# ---------------------------------------------------------------------- calibrated M id (DP-7)


def _repo(path, value="__absent__"):
    path.mkdir(exist_ok=True)
    (path / "repro").mkdir()
    if value != "__absent__":
        (path / "repro" / "calibration.json").write_text(json.dumps({"value": value}))
    return path


def _crossed(cs, method):
    return {(c.view, c.capability) for c in cs if c.method == method and c.view in ("N1", "L2-R-A1")}


def test_calibrated_id_reader_agrees_with_the_driver(tmp_path):
    from habench.eval.driver import calibrated_method

    repos = {name: _repo(tmp_path / name, value)
             for name, value in (("absent", "__absent__"), ("null", None), ("lenient", "m_lenient"), ("strict", "m"))}
    for repo in repos.values():
        assert calibrated_id(repo) == calibrated_method(repo)
    assert calibrated_id(repos["absent"]) == "m" and calibrated_id(repos["null"]) == "m"
    assert calibrated_id(repos["lenient"]) == "m_lenient"


def test_default_calibrated_id_keeps_m_crossed():
    cs = cells("I", calibrated="m")
    assert _crossed(cs, "m") and not _crossed(cs, "m_lenient")
    assert cs == cells("I", methods=DEFAULT_METHODS, calibrated="m")


def test_calibrated_m_lenient_is_crossed_when_in_methods():
    cs = cells("I", methods=("b0", "m_lenient"), calibrated="m_lenient")
    assert _crossed(cs, "m_lenient") and not _crossed(cs, "b0")
    assert not any(c.method == "m" for c in cs)


def test_calibrated_m_lenient_absent_from_methods_is_not_crossed():
    cs = cells("I", methods=("b0", "m"), calibrated="m_lenient")
    assert _crossed(cs, "m") and not any(c.method == "m_lenient" for c in cs)


def test_m_lenient_not_crossed_when_calibration_is_m():
    cs = cells("I", methods=("m", "m_lenient"), calibrated="m")
    assert _crossed(cs, "m") and not _crossed(cs, "m_lenient")


def test_both_methods_sweep_crosses_both_when_calibrated_is_m_lenient():
    cs = cells("I", methods=("m", "m_lenient"), calibrated="m_lenient")
    assert _crossed(cs, "m") and _crossed(cs, "m_lenient")


def test_calibrated_id_is_read_at_call_time(tmp_path, monkeypatch):
    import habench.runner.matrix as mx

    repo = _repo(tmp_path, None)
    monkeypatch.setattr(mx.calibrated_id, "__defaults__", (repo,))
    assert not _crossed(cells("I", methods=("m_lenient",)), "m_lenient")
    (repo / "repro" / "calibration.json").write_text(json.dumps({"value": "m_lenient"}))
    assert _crossed(cells("I", methods=("m_lenient",)), "m_lenient")


def test_no_crossing_without_info_cross():
    assert not _crossed(cells("F", calibrated="m_lenient", methods=("m_lenient",)), "m_lenient")


# ---------------------------------------------------------------------- B3 on N1/N2 (DP-6)


def _native(cs):
    return [c for c in cs if c.method == "b3" and c.view in ("N1", "N2")]


def test_native_b3_cells_are_off_by_default_and_need_b3():
    assert not _native(cells("F"))
    assert not _native(cells("I", calibrated="m"))
    assert not _native(cells("I", native_b3=True, methods=("b0", "m"), calibrated="m"))


def test_native_b3_adds_the_four_cells_at_the_primary_budget_on_crossed_contrasts():
    cs = cells("I", native_b3=True, calibrated="m")
    assert {(c.view, c.capability, c.budget) for c in _native(cs)} == {
        (v, cap, 16) for v in ("N1", "N2") for cap in ("R-A", "R-C")}
    assert all(c.runs for c in _native(cs))
    assert len(cs) == len(cells("I", calibrated="m")) + 4
    # N1/N2 need identification over U, which only crossed contrasts carry
    assert not _native(cells("F", native_b3=True))
    assert _native(cells("F", native_b3=True, info_cross=True, calibrated="m"))


def test_native_b3_cells_follow_patch_na():
    na: list = []
    cs = cells("I", native_b3=True, has_patch=True, na=na, calibrated="m")
    assert sorted(cs + na) == sorted(cells("I", native_b3=True, calibrated="m"))
    assert len(_native(cs)) == 4
    assert all(CellSpec.of(c.view, c.capability).full_response for c in cs)


class _NativeBatch(Batch):
    def cells_for(self, scenario, na=None):
        return cells(scenario.family, methods=self.methods, info_cross=True, native_b3=True, na=na)


def test_b3_runs_well_formed_on_n1_n2_under_ra_and_rc(tmp_path):
    from habench.eval import driver

    ev, sc = _toy_scenario()
    b = _NativeBatch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path, methods=("b3",),
                     info_fraction=1.0, ident=IdentConfig(1.0))
    counts = b.run([sc])
    assert counts["errors"] == 0
    run_dir = tmp_path / "runs" / "dev" / "t" / "cbatch"
    got = {}
    for view in ("N1", "N2"):
        for cap in ("R-A", "R-C"):
            rec = json.loads((run_dir / f"{view}__{cap}__b16__b3.json").read_text())
            got[view, cap] = rec["explanations"]["q1"]
    for view in ("N1", "N2"):
        assert got[view, "R-C"]["state"] == "informacao_insuficiente"  # B3 abstains on output diffs only
        assert got[view, "R-A"]["state"] in {"explicacao_verificada", "informacao_insuficiente"}
    truth_dir = tmp_path / "truth" / "dev"
    scoring = driver.score_batch(run_dir.parent, driver.load_truths(truth_dir), truth_dir)
    rows = [r for r in scoring.rows if r["view"] in ("N1", "N2")]
    assert {(r["view"], r["capability"]) for r in rows} == {(v, c) for v in ("N1", "N2") for c in ("R-A", "R-C")}
    assert {r["status"] for r in rows} == {"scored"}
