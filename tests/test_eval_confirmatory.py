"""The confirmatory path of `habench.eval`: test partition behind the gate, Holm, M's calibrated id, K = ∅."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from test_eval_driver import read_csv, write_batch

from habench import seal
from habench.eval import calibrate as cal_mod
from habench.eval import driver, precision
from habench.eval.__main__ import main
from habench.eval.metrics import QueryRecord
from habench.eval.score import Output, score_query
from habench.oracle.truth import CellSpec, Identification, read_truth, write_truth
from habench.types import OutputState, SealedError

OTHER = frozenset({frozenset({"cut"})})


@pytest.fixture
def gate_open(monkeypatch):
    monkeypatch.setattr(seal, "is_open", lambda partition: True)


def as_test(data):
    """Move a dev batch to the test partition (`write_truth` refuses test truths, so the field is rewritten)."""
    for sub in ("truth", "runs"):
        (data / sub / "dev").rename(data / sub / "test")
    for path in (data / "truth" / "test" / "contrasts").glob("*.json"):
        obj = json.loads(path.read_text())
        path.write_text(json.dumps({**obj, "partition": "test"}))
    return data


# ---------------------------------------------------------------------- gate and label


def test_score_on_test_needs_the_gate(tmp_path):
    data = as_test(write_batch(tmp_path / "data"))
    with pytest.raises(SealedError):
        driver.score("test", "b", data_dir=data, repo=tmp_path / "repo", B=20)
    with pytest.raises(SealedError):
        driver.load_truths(data / "truth" / "test")
    assert not (tmp_path / "repo").exists() and not (data / "analysis").exists()


def test_score_on_test_with_the_gate_open_is_confirmatory(tmp_path, gate_open):
    data = as_test(write_batch(tmp_path / "data"))
    assert main(["--data-dir", str(data), "--repo", str(tmp_path / "repo"), "--B", "20", "score", "--partition",
                 "test", "--batch", "b"]) == 0
    tables = tmp_path / "repo" / "repro" / "analysis" / "test_b"
    summary = json.loads((tables / "summary.json").read_text())
    assert summary["label"] == driver.CONFIRMATORY == "confirmatório (teste)"
    assert summary["status"] == {"na_estrutural": 1, "scored": 21, "sem_verdade": 6}
    assert {r["label"] for r in read_csv(tables / "estimands.csv")} == {driver.CONFIRMATORY}
    assert {r["label"] for r in read_csv(tables / "primary.csv")} == {driver.CONFIRMATORY}
    assert (data / "analysis" / "test" / "b" / "manifest.json").exists()


def test_dev_cal_stay_exploratory(tmp_path, gate_open):
    data = write_batch(tmp_path / "data")
    s = driver.score("dev", "b", data_dir=data, repo=tmp_path / "repo", B=20)
    assert s["label"] == driver.EXPLORATORY
    tables = tmp_path / "repo" / "repro" / "analysis" / "dev_b"
    assert {r["label"] for r in read_csv(tables / "primary.csv")} == {driver.EXPLORATORY}


def test_calibrate_and_precision_never_on_test_even_with_the_gate_open(tmp_path, gate_open):
    with pytest.raises(SealedError):
        driver.paths("test", "b", tmp_path)
    with pytest.raises(SealedError):
        precision.run("test", "b", data_dir=tmp_path, repo=tmp_path)
    with pytest.raises(ValueError):  # an unknown partition is not "open"
        driver.paths("reserve", "b", tmp_path, confirmatory=True)
    with pytest.raises(SystemExit):
        main(["--data-dir", str(tmp_path), "precision", "--partition", "test", "--batch", "b"])
    assert cal_mod.driver.paths("cal", "b", tmp_path).runs == tmp_path / "runs" / "cal" / "b"


def test_truths_of_another_partition_are_refused(tmp_path, gate_open):
    data = write_batch(tmp_path / "data")
    (data / "truth" / "dev").rename(data / "truth" / "test")  # dev truths under test/
    with pytest.raises(ValueError, match="partition"):
        driver.load_truths(data / "truth" / "test", partition="test")


def test_test_medications_need_the_gate(monkeypatch):
    monkeypatch.setattr(driver, "partition_of_med", lambda m: "test")
    with pytest.raises(SealedError):
        driver.check_meds([1])
    monkeypatch.setattr(seal, "is_open", lambda partition: True)
    driver.check_meds([1])
    monkeypatch.setattr(driver, "partition_of_med", lambda m: {}[m])  # outside the split manifest (toy data)
    monkeypatch.setattr(seal, "is_open", lambda partition: partition != "test")
    driver.check_meds([1])


# ---------------------------------------------------------------------- primary decision (Holm)


def est_rows(h1a_p=0.001, h1b_p=0.01, *, identity=False, guard_ok=True, h1b_pairs=10):
    h1a = {"estimand": driver.H1A_PRIMARY, "estimate": 0.0, "ci_low": -0.01, "ci_high": 0.01,
           "pvalue": "" if identity else h1a_p, "identity_by_construction": identity, "n_queries": 10}
    h1b = {"estimand": driver.H1B_PRIMARY, "estimate": 0.1, "ci_low": 0.05, "ci_high": 0.15,
           "pvalue": h1b_p if h1b_pairs else "", "identity_by_construction": False if h1b_pairs else "",
           "n_queries": h1b_pairs, **({"guard_ok": guard_ok} if h1b_pairs else {})}
    return [h1a, h1b, {"estimand": "H2", "pvalue": "", "n_queries": 0}]


def decisions(rows):
    return {r["hypothesis"]: (r["pvalue"], r["holm_reject"], r["forced_p1_reason"]) for r in rows}


def test_holm_over_the_three_primary_hypotheses():
    d = decisions(driver.primary_rows(est_rows()))
    # sorted p: 0.001 <= 0.025/3, 0.01 <= 0.025/2, then H2 = 1 stops
    assert d["H1a"] == (0.001, True, "") and d["H1b"] == (0.01, True, "")
    assert d["H2"][:2] == (1.0, False) and "não autorizada" in d["H2"][2]
    d = decisions(driver.primary_rows(est_rows(h1b_p=0.02)))
    assert d["H1a"][1] and not d["H1b"][1]  # 0.02 > 0.025/2
    d = decisions(driver.primary_rows(est_rows(h1a_p=0.01, h1b_p=0.001)))
    assert d["H1a"][1] and d["H1b"][1]
    d = decisions(driver.primary_rows(est_rows(h1a_p=0.009, h1b_p=0.03)))
    assert not d["H1a"][1] and not d["H1b"][1]  # 0.009 > 0.025/3: step-down stops at the first


def test_forced_p1_rules():
    d = decisions(driver.primary_rows(est_rows(identity=True)))
    assert d["H1a"] == (1.0, False, "identidade por construção (DP-8)")
    assert d["H1b"][:2] == (0.01, False)  # the family keeps three members: 0.01 > 0.025/3 (DP-8)
    assert decisions(driver.primary_rows(est_rows(h1b_p=0.005, identity=True)))["H1b"][:2] == (0.005, True)
    d = decisions(driver.primary_rows(est_rows(guard_ok=False)))
    assert d["H1b"] == (1.0, False, "guarda de risco falhou (DP-10)")
    d = decisions(driver.primary_rows(est_rows(), h1a_estimate_only=True))
    assert d["H1a"][:2] == (1.0, False) and "DP-9" in d["H1a"][2]
    d = decisions(driver.primary_rows(est_rows(h1b_pairs=0)))
    assert d["H1b"][:2] == (1.0, False) and d["H1b"][2].startswith("não executada")
    rows = driver.primary_rows(est_rows(guard_ok=False))
    assert next(r for r in rows if r["hypothesis"] == "H1b")["pvalue_computed"] == 0.01


def test_score_writes_the_primary_table(tmp_path):
    data = write_batch(tmp_path / "data")
    sim = tmp_path / "repo" / "repro" / "analysis" / "precision_sim.json"
    sim.parent.mkdir(parents=True)
    sim.write_text(json.dumps({"smallest_n": 300, "expected_test_n": 400}))  # confirmatory mode (DP-9)
    s = driver.score("dev", "b", data_dir=data, repo=tmp_path / "repo", B=20)
    rows = {r["hypothesis"]: r for r in read_csv(tmp_path / "repo" / "repro" / "analysis" / "dev_b" / "primary.csv")}
    assert set(rows) == {"H1a", "H1b", "H2"}
    assert rows["H1a"]["forced_p1_reason"] == "identidade por construção (DP-8)"  # the toy L2-R and L2-M agree
    assert rows["H1b"]["forced_p1_reason"].startswith("não executada")  # no family-I strata in the toy batch
    assert {r["decision"] for r in rows.values()} == {"não rejeitada"}
    assert s["primary"]["H2"]["pvalue"] == 1.0 and s["h1a_mode"] == "confirmatório"


# ---------------------------------------------------------------------- M's calibrated id


def test_calibrated_method_and_fallback(tmp_path):
    assert driver.calibrated_method(tmp_path) == "m"
    path = tmp_path / "repro" / "calibration.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"value": None}))
    assert driver.calibrated_method(tmp_path) == "m"
    path.write_text(json.dumps({"value": "m_lenient"}))
    assert driver.calibrated_method(tmp_path) == "m_lenient"


def test_score_and_precision_use_the_calibrated_id(tmp_path):
    data = write_batch(tmp_path / "data", lenient=True)
    repo = tmp_path / "repo"
    (repo / "repro").mkdir(parents=True)
    (repo / "repro" / "calibration.json").write_text(json.dumps({"value": "m_lenient"}))
    s = driver.score("dev", "b", data_dir=data, repo=repo, B=20)
    assert s["method_m"] == "m_lenient" and "calibration.json" in s["frozen_inputs_sha256"]
    # L2-M coverage of the H1a pairs: m_lenient 3/4 (unduly exclusive on c2), strict M 2/4 (abstains on c1, c2)
    doc = precision.run("dev", "b", data_dir=data, repo=repo, replicas=5, B=20, n_grid=(100,), sensitivity=(),
                        out=tmp_path / "p.json")
    assert doc["method"] == "m_lenient" and doc["inputs"]["base_coverage"] == 0.75


def test_h1a_mode_follows_the_precision_simulation(tmp_path):
    assert driver.h1a_estimate_only(tmp_path)  # no simulation: estimate, the conservative reading
    path = tmp_path / "repro" / "analysis" / "precision_sim.json"
    path.parent.mkdir(parents=True)
    for doc, estimate in (({"smallest_n": 300}, True), ({"smallest_n": 300, "expected_test_n": 400}, False),
                          ({"smallest_n": 400, "expected_test_n": 400}, False),
                          ({"smallest_n": 450, "expected_test_n": 400}, True),
                          ({"smallest_n": None, "expected_test_n": 400}, True)):
        path.write_text(json.dumps(doc))
        assert driver.h1a_estimate_only(tmp_path) is estimate, doc


def test_expected_test_n_scales_the_share_of_groups_with_pairs(tmp_path):
    manifest = tmp_path / "split.csv"
    rows = [("g%d" % i, part) for i, part in enumerate(["cal"] * 200 + ["test"] * 600 + ["dev"] * 3)]
    manifest.write_text("group_id,partition\n" + "".join(f"{g},{p}\n" for g, p in rows))
    assert precision.partition_groups("test", manifest) == 600
    assert precision.expected_test_n({"n_groups": 150}, "cal", manifest) == 450


# ---------------------------------------------------------------------- K = ∅


def ambiguous(F):
    return Identification(frozenset({F, OTHER}), frozenset({F, OTHER}), True, "U, K = ∅")


def test_score_query_universe_k0(tmp_path):
    data = write_batch(tmp_path / "data")
    t = read_truth(data / "truth" / "dev" / "contrasts" / "c0.json")
    q = t.query("qa")
    cell = ("L2-R", "R-A")
    t0 = replace(t, queries=tuple(replace(x, ident_k0={cell: ambiguous(x.F_star)}) if x.qid == "qa" else x
                                  for x in t.queries))
    out = Output(OutputState.ALTERNATIVAS, (q.F_star, OTHER))
    assert score_query(t0, "qa", out, CellSpec.of(*cell), budget=16).cell == "identificado"
    k0 = score_query(t0, "qa", out, CellSpec.of(*cell), budget=16, universe="K0")
    assert (k0.cell, k0.outcome) == ("ambiguo", "correto_sustentado")
    # a cell without a K0 entry keeps the default identification
    assert score_query(t0, "qa", out, CellSpec.of("L2-M", "R-A"), budget=16, universe="K0").cell == "identificado"
    with pytest.raises(ValueError):
        score_query(t0, "qa", out, CellSpec.of(*cell), budget=16, universe="K1")


def test_score_batch_rescores_only_the_k0_cells(tmp_path):
    data = write_batch(tmp_path / "data")
    path = data / "truth" / "dev" / "contrasts" / "c0.json"
    t = read_truth(path)
    # work budget: every entry built over U has its K = ∅ twin; only c0/qa in L2-R × R-A changes under K = ∅
    with_twins(path.parent)
    t = replace(t, queries=tuple(replace(x, ident_k0={**x.ident, ("L2-R", "R-A"): ambiguous(x.F_star)})
                                 if x.qid == "qa" else replace(x, ident_k0=dict(x.ident)) for x in t.queries))
    write_truth(t, path)
    truth = data / "truth" / "dev"
    sc = driver.score_batch(data / "runs" / "dev" / "b", driver.load_truths(truth), truth)
    assert len(sc.records_k0) == len(sc.records) and not sc.k0_missing
    diff = [(a, b) for a, b in zip(sc.records, sc.records_k0) if a != b]
    # c0/qa in L2-R × R-A, executed and through the R-B equivalence: a V answer is unduly exclusive under K = ∅
    assert {(a.view, a.capability) for a, _ in diff} == {("L2-R", "R-A"), ("L2-R", "R-B")}
    assert all((a.contrast, a.qid, a.cell, b.cell, b.outcome) == ("c0", "qa", "identificado", "ambiguo",
                                                                  "indevidamente_exclusivo") for a, b in diff)


def test_h1b_k0_sensitivity_row():
    F = frozenset({frozenset({"ent_thr"})})

    def rec(view, cap, g, q, cell, outcome):
        return QueryRecord("m", view, cap, 16, f"c{g}", f"g{g}", "I", "real", q, cell, "explicacao_verificada",
                           outcome, F_star=F)

    rs = [r for g in range(4) for r in (rec("L2-R", "R-A", g, "q0", "identificado", "correto_sustentado"),
                                        rec("L2-R-A3", "R-A", g, "q0", "identificado", "indevidamente_exclusivo"))]
    # under K = ∅ the code-link arm is ambiguous for its V answer: no longer covered
    k0 = [replace(r, cell="ambiguo", outcome="indevidamente_exclusivo") if r.view == "L2-R" else r for r in rs]
    est = {r["estimand"]: r for r in driver.h1b_rows(rs, B=50, seed=1, records_k0=k0)}
    assert est[driver.H1B_PRIMARY]["estimate"] == pytest.approx(1.0)
    row = est[driver.H1B_K0]
    assert row["estimate"] == pytest.approx(0.0) and row["n_queries"] == 4 and "guard_ok" in row
    # the sensitivity is outside Holm: the primary decision reads only the default joint row
    primary = {r["hypothesis"]: r for r in driver.primary_rows(driver.h1a_rows([], {}, B=50, seed=1)
                                                                + list(est.values()))}
    assert primary["H1b"]["estimate"] == pytest.approx(1.0)


def test_x_i_and_x_iii_are_outside_every_confirmatory_estimand(tmp_path):
    sub = {"a": "ii_sampled", "b": "v1_to_v2_bundle", "c": "v1_to_v2_components", "d": "iii_ex07", "e": "alt_occ"}
    assert [cid for cid in sub if driver.confirmatory_contrast(sub, cid)] == ["a", "e"]
    data = write_batch(tmp_path / "data")
    for meta in (data / "truth" / "dev" / "scenarios").glob("*.json"):
        meta.write_text(json.dumps({"subfamily": "v1_to_v2_bundle"}))
    driver.score("dev", "b", data_dir=data, repo=tmp_path / "repo", B=20)
    rows = {r["hypothesis"]: r for r in read_csv(tmp_path / "repo" / "repro" / "analysis" / "dev_b" / "primary.csv")}
    assert rows["H1a"]["forced_p1_reason"].startswith("não executada")


def test_eval_exclusion_agrees_with_the_scenario_flag():
    """The evaluation's subfamily rule (X(i) and X(iii)) and the runner's `confirmatory` flag (X(i); X(iii) is never
    generated on test) must not drift apart."""
    from habench.scenarios.base import is_confirmatory

    for sub in ("v1_to_v2_bundle", "v1_to_v2_components", "ii_sampled", "alt_occ", "border_eq"):
        family = "X" if sub.startswith(("v1_to_v2", "ii")) else ("I" if sub.startswith("alt") else "F")
        assert driver.confirmatory_contrast({"c": sub}, "c") == is_confirmatory(family, sub), sub
    assert not driver.confirmatory_contrast({"c": "iii_ex07"}, "c")


def test_h1b_k0_row_is_unavailable_without_k0_truths():
    est = {r["estimand"]: r for r in driver.h1b_rows([], B=20, seed=1, records_k0=[], k0_missing=3)}
    assert "3 rows identified over U without their ident_k0 twin" in str(est[driver.H1B_K0])


def with_twins(contrasts: Path) -> None:
    """What the work budget writes: an `ident_k0` twin (here equal) for every `ident` entry built over U, none for
    the singletons of cells that need no U (SPEC 8.4)."""
    for path in contrasts.glob("*.json"):
        t = read_truth(path)
        prep = bool(t.contrast.prep_factors)
        write_truth(replace(t, queries=tuple(
            replace(x, ident_k0={k: v for k, v in x.ident.items() if CellSpec.of(*k).u_needed(prep)})
            for x in t.queries)), path)


def with_u_cell(path: Path, twin: bool) -> None:
    """c0/qa identified over U in L1 × R-C (a cell that needs U; the toy truth leaves it out), with or without the
    `ident_k0` twin the work budget writes."""
    t = read_truth(path)
    assert CellSpec.of("L1", "R-C").u_needed(bool(t.contrast.prep_factors))
    t = replace(t, queries=tuple(
        replace(x, ident={**x.ident, ("L1", "R-C"): ambiguous(x.F_star)},
                ident_k0={("L1", "R-C"): ambiguous(x.F_star)} if twin else {}) if x.qid == "qa" else x
        for x in t.queries), necessity={**t.necessity, ("L1", "R-C"): t.necessity[("L2-M", "R-A")]})
    write_truth(t, path)


def test_k0_is_unavailable_when_a_u_cell_has_no_twin(tmp_path):
    data = write_batch(tmp_path / "data")
    truth = data / "truth" / "dev"
    with_u_cell(truth / "contrasts" / "c0.json", twin=False)  # wall-clock budget (cal-v1, dev-s60)
    sc = driver.score_batch(data / "runs" / "dev" / "b", driver.load_truths(truth), truth)
    assert sc.k0_missing == 1 and len(sc.records_k0) == len(sc.records) - 1
    # the singletons of L2 × R-A cells (no U, SPEC 8.4) never need a twin
    with_u_cell(truth / "contrasts" / "c0.json", twin=True)
    sc = driver.score_batch(data / "runs" / "dev" / "b", driver.load_truths(truth), truth)
    assert not sc.k0_missing and len(sc.records_k0) == len(sc.records)


def test_score_on_test_refuses_u_entries_without_twin(tmp_path, gate_open):
    data = write_batch(tmp_path / "data")
    with_u_cell(data / "truth" / "dev" / "contrasts" / "c0.json", twin=False)
    as_test(data)
    with pytest.raises(RuntimeError, match="1 rows identified over U without their ident_k0 twin"):
        driver.score("test", "b", data_dir=data, repo=tmp_path / "repo", B=20)