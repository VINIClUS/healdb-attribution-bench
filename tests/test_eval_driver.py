"""End to end: a synthetic runner batch through `python -m habench.eval score|calibrate|precision`."""

import csv
import hashlib
import json

import pyarrow.parquet as pq
import pytest

from habench.eval import calibrate as cal_mod
from habench.eval import driver, precision
from habench.eval.__main__ import main
from habench.oracle import toy
from habench.oracle.contrast import make_contrast
from habench.oracle.hybrids import Hybrids
from habench.oracle.truth import CellSpec, build_truth, write_truth
from habench.pipeline.catalog import V1
from habench.pipeline.evidence import JsonEdit, Patch
from habench.types import SYSTEM_ICD10_WHO, AssocKey, SealedError

HIER = toy.hierarchy()
MEDS = (900_000_001, 900_000_002, 900_000_003, 900_000_004)
HANDLE = "ev:abcd1234"
TRUTH_CELLS = [CellSpec.of("L2-R", "R-A"), CellSpec.of("L2-M", "R-A")]


def key(med: int, code: str) -> AssocKey:
    return AssocKey(med, SYSTEM_ICD10_WHO, HIER.version, code)


def contrasts():
    """Four contrasts in four groups: three real ({ent_thr}), one patched ({ent_thr, patch:p1} jointly)."""
    out = []
    for i, med in enumerate(MEDS[:3]):
        c = make_contrast(f"c{i}", f"g{i}", [med], "who", V1, V1.with_(ent_thr=0.55))
        ev = toy.evidence({med: toy.response([toy.entity(1, 0.58, [("C61", 0.9)]), toy.entity(2, 0.9, [("R50.9", 0.9)])])})
        out.append((c, ev, "F", "trait", [("qa", key(med, "C61")), ("qu", key(med, "R509"))]))
    med = MEDS[3]
    p1 = Patch("p1", (JsonEdit(med, ("Entities", 0, "Score"), 0.58),))
    c = make_contrast("c3", "g3", [med], "who", V1, V1.with_(ent_thr=0.55), patches=[p1])
    ev = toy.evidence({med: toy.response([toy.entity(1, 0.50, [("C61", 0.9)])])})
    out.append((c, ev, "X", "ii_sampled", [("qa", key(med, "C61"))]))
    return out


def explanation(state, families=(), certificates=()):
    return {"state": state, "families": families, "certificates": certificates, "reason": "", "confidence": None,
            "notes": []}


def correct(c):
    """A backed, correct V output in view handles (patch members exposed as HANDLE)."""
    h = lambda S: [HANDLE if f.startswith("patch:") else f for f in S]  # noqa: E731
    D = list(c.D)
    certs = [["final", [], False], ["final", h(D), True]]
    certs += [["eval", h([f]), False] for f in D] if len(D) > 1 else []
    return explanation("explicacao_verificada", [[h(D)]], certs), [h([f]) for f in D] if len(D) > 1 else []


def write_batch(root, partition="dev", batch="b", lenient=False):
    for c, ev, fam, sub, queries in contrasts():
        t = build_truth(Hybrids(c, ev, HIER), queries, partition=partition, scenario_family=fam, cells=TRUTH_CELLS)
        write_truth(t, root / "truth" / partition / "contrasts" / f"{c.cid}.json")
        (root / "truth" / partition / "scenarios").mkdir(parents=True, exist_ok=True)
        (root / "truth" / partition / "scenarios" / f"{c.cid}.json").write_text(json.dumps({"subfamily": sub}))
        vid = f"v{c.cid}"
        handles = [[HANDLE, "patch:p1"]] if c.patches else []
        (root / "truth" / partition / "views").mkdir(parents=True, exist_ok=True)
        (root / "truth" / partition / "views" / f"{vid}.json").write_text(json.dumps({"handles": handles}))
        d = root / "runs" / partition / batch / c.cid
        d.mkdir(parents=True, exist_ok=True)
        good, log = correct(c)
        exps = {"qa": good, "qu": explanation("ausencia_de_mudanca")}
        meter = {"evaluations": len(log) + 2, "bytes_read": 10, "cpu_seconds": 0.5, "peak_rss": 1,
                 "child_cpu_seconds": 0.0, "wall_seconds": 1.0}
        methods = {"m": exps}
        if lenient:
            # strict M abstains on c1 and c2; lenient M answers both, c2 without backing (unduly exclusive):
            # higher coverage (3/4 against 2/4) but committed risk 1/4 > 5%
            methods["m_lenient"] = dict(exps)
            if c.cid == "c2":
                methods["m_lenient"]["qa"] = explanation("explicacao_verificada", good["families"])
            if c.cid in ("c1", "c2"):
                methods["m"] = {**exps, "qa": explanation("informacao_insuficiente")}
        for m, ex in methods.items():
            for view in ("L2-R", "L2-M"):
                rec = {"cid": c.cid, "vid": vid, "view": view, "capability": "R-A", "budget": 16, "method": m,
                       "explanations": ex, "meter": meter, "error": None, "log": log}
                (d / f"{view}__R-A__b16__{m}.json").write_text(json.dumps(rec))
            (d / f"L2-R__R-B__b16__{m}.json").write_text(json.dumps(
                {"cid": c.cid, "vid": vid, "view": "L2-R", "capability": "R-B", "budget": 16, "method": m,
                 "equivalent_to": ["L2-R", "R-A"]}))
            (d / f"L1__R-C__b16__{m}.json").write_text(json.dumps(
                {"cid": c.cid, "vid": vid, "view": "L1", "capability": "R-C", "budget": 16, "method": m,
                 "explanations": {}, "meter": meter, "error": "boom", "log": []}))
    return root


def read_csv(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def test_score_end_to_end(tmp_path):
    data = write_batch(tmp_path / "data")
    assert main(["--data-dir", str(data), "--repo", str(tmp_path / "repo"), "--B", "50", "score", "--partition", "dev",
                 "--batch", "b"]) == 0
    assert (data / "analysis" / "dev" / "b" / "queries.parquet").exists()
    summary = json.loads((tmp_path / "repo" / "repro" / "analysis" / "dev_b" / "summary.json").read_text())
    assert summary["rows"] == 28 and summary["status"] == {"na_estrutural": 1, "scored": 21, "sem_verdade": 6}


def test_score_records_the_truth_it_read(tmp_path):
    data = write_batch(tmp_path / "data")
    args = ["--data-dir", str(data), "--repo", str(tmp_path / "repo"), "--B", "50", "score", "--partition", "dev",
            "--batch", "b"]
    assert main(args) == 0
    manifest = json.loads((data / "analysis" / "dev" / "b" / "manifest.json").read_text())
    truth = data / "truth" / "dev"
    assert manifest["truth_files"] and all(
        hashlib.sha256((truth / rel).read_bytes()).hexdigest() == h for rel, h in manifest["truth_files"].items())
    assert manifest["parquet_sha256"] == hashlib.sha256(
        (data / "analysis" / "dev" / "b" / "queries.parquet").read_bytes()).hexdigest()
    summary_path = tmp_path / "repo" / "repro" / "analysis" / "dev_b" / "summary.json"
    first = json.loads(summary_path.read_text())["truth_sha256"]
    path = next((truth / "contrasts").glob("*.json"))
    path.write_text(path.read_text() + " ")  # same truth, different bytes
    assert main(args) == 0
    assert json.loads(summary_path.read_text())["truth_sha256"] != first


def test_equivalence_chains_resolve_to_the_executed_cell(tmp_path):
    data = write_batch(tmp_path / "data")
    runs = data / "runs" / "dev" / "b"
    for d in runs.iterdir():
        (d / "L3-R__R-B__b16__m.json").write_text(json.dumps(
            {"cid": d.name, "view": "L3-R", "capability": "R-B", "budget": 16, "method": "m",
             "equivalent_to": ["L2-R", "R-B"]}))
    truth = data / "truth" / "dev"
    sc = driver.score_batch(runs, driver.load_truths(truth), truth)
    l3 = [r for r in sc.rows if r["view"] == "L3-R" and r["capability"] == "R-B"]
    l2 = [r for r in sc.rows if r["view"] == "L2-R" and r["capability"] == "R-B"]
    assert l3 and {r["equivalent_to"] for r in l3} == {"L2-R|R-A"}
    key = lambda r: (r["contrast"], r["qid"])
    assert sorted((key(r), r["status"], r["state"]) for r in l3) == sorted((key(r), r["status"], r["state"]) for r in l2)
    d = next(runs.iterdir())
    (d / "L3-R__R-B__b16__m.json").write_text(json.dumps(
        {"cid": d.name, "view": "L3-R", "capability": "R-B", "budget": 16, "method": "m",
         "equivalent_to": ["L3-R", "R-B"]}))
    with pytest.raises(ValueError, match="cycle"):
        driver.score_batch(runs, driver.load_truths(truth), truth)


def test_score_tables(tmp_path):
    data = write_batch(tmp_path / "data")
    s = driver.score("dev", "b", data_dir=data, repo=tmp_path / "repo", B=50)
    rows = pq.read_table(data / "analysis" / "dev" / "b" / "queries.parquet").to_pylist()
    assert len(rows) == s["rows"] == 4 * 7  # 4 files × 7 queries
    by = {(r["contrast"], r["view"], r["capability"], r["qid"]): r for r in rows}
    # the patched contrast's L1 cell is n/a estrutural (SPEC 7.3, v0.2.1); unpatched L1 has no truth (U not built)
    assert by[("c3", "L1", "R-C", "qa")]["status"] == "na_estrutural"
    assert by[("c0", "L1", "R-C", "qa")]["status"] == "sem_verdade"
    assert by[("c0", "L1", "R-C", "qa")]["state"] == "falha_de_execucao"  # an error is never absence
    # handles are translated before scoring; the equivalent cell reports the executed cell's result
    assert by[("c3", "L2-R", "R-A", "qa")]["outcome"] == "correto_sustentado"
    assert by[("c0", "L2-R", "R-A", "qa")]["outcome"] == "correto_sustentado"
    assert by[("c0", "L2-R", "R-B", "qa")]["equivalent_to"] == "L2-R|R-A"
    assert by[("c0", "L2-R", "R-B", "qa")]["outcome"] == "correto_sustentado"
    tables = tmp_path / "repo" / "repro" / "analysis" / "dev_b"
    m = {(r["view"], r["capability"], r["origin"], r["scenario_family"], r["metric"]): r
         for r in read_csv(tables / "metrics.csv") if r["method"] == "m"}
    assert float(m[("L2-R", "R-A", "*", "*", "cobertura")]["estimate"]) == 1.0
    assert m[("L2-R", "R-A", "*", "*", "cobertura")]["denominator"] == "4"
    assert float(m[("L2-R", "R-A", "real", "F", "unchanged_coverage")]["estimate"]) == 1.0
    assert ("L2-R", "R-A", "semisynthetic", "X", "cobertura") in m  # always stratified by origin and family
    counts = {(r["view"], r["capability"], r["origin"], r["scenario_family"]): r for r in read_csv(tables / "counts.csv")
              if r["method"] == "m"}
    assert counts[("L1", "R-C", "semisynthetic", "X")]["na_estrutural"] == "1"
    assert counts[("L2-R", "R-A", "*", "*")]["Q_c"] == "4" and counts[("L2-R", "R-A", "*", "*")]["Q_u"] == "3"
    assert read_csv(tables / "na_by_family.csv") == [{"scenario_family": "X", "method": "m", "na_estrutural": "1"}]
    est = {r["estimand"]: r for r in read_csv(tables / "estimands.csv")}
    h1a = est["H1a b=16 (primário)"]
    assert h1a["identity_by_construction"] == "True" and h1a["pvalue"] == "" and h1a["label"] == driver.EXPLORATORY
    costs = {(r["view"], r["origin"], r["scenario_family"]): r for r in read_csv(tables / "costs.csv")
             if r["method"] == "m" and r["capability"] == "R-A"}
    assert float(costs[("L2-R", "*", "*")]["cpu_seconds_per_contrast"]) == 0.5
    assert float(costs[("L2-R", "*", "*")]["cpu_seconds_per_query"]) == pytest.approx(4 * 0.5 / 7)


def test_bootstrap_ci_matches_stats_module(tmp_path):
    from habench.eval.stats import paired_cluster_bootstrap

    data = write_batch(tmp_path / "data")
    sc = driver.score_batch(data / "runs" / "dev" / "b", driver.load_truths(data / "truth" / "dev"), data / "truth" / "dev")
    rs = [r for r in sc.records if (r.method, r.view, r.capability) == ("m", "L2-R", "R-A")]
    rs[0] = rs[0].__class__(**{**rs[0].__dict__, "outcome": "errado"}) if rs[0].cell == "identificado" else rs[0]
    tab = driver.ratio_table(rs, B=200, seed=7)
    groups = sorted({r.group for r in rs})
    per = {g: [r for r in rs if r.group == g] for g in groups}

    def cov(gs):
        recs = [r for g in gs for r in per[g]]
        num = sum(r.outcome == "correto_sustentado" and r.cell in ("identificado", "ambiguo") for r in recs)
        den = sum(r.cell in ("identificado", "ambiguo") for r in recs)
        return num / den if den else 0.0

    ref = paired_cluster_bootstrap(groups, cov, B=200, seed=7)
    assert tab["cobertura"]["estimate"] == pytest.approx(ref.estimate)
    assert (tab["cobertura"]["ci_low"], tab["cobertura"]["ci_high"]) == pytest.approx(ref.ci())


def test_sealed_and_unknown_partitions(tmp_path):
    with pytest.raises(SealedError):
        driver.paths("test", "b", tmp_path)
    with pytest.raises(SealedError):
        driver.paths("test", "b", tmp_path, confirmatory=True)
    with pytest.raises(ValueError):
        driver.paths("reserve", "b", tmp_path)
    with pytest.raises(SealedError):  # the gate is closed: no unseal record
        main(["--data-dir", str(tmp_path), "--repo", str(tmp_path / "repo"), "score", "--partition", "test",
              "--batch", "b"])
    with pytest.raises(SystemExit):
        main(["--data-dir", str(tmp_path), "precision", "--partition", "test", "--batch", "b"])


def test_calibrate_prefers_the_value_within_risk(tmp_path):
    data = write_batch(tmp_path / "data", partition="cal", batch="cal1", lenient=True)
    (tmp_path / "repo").mkdir()
    doc = cal_mod.calibrate("cal1", data_dir=data, repo=cal_mod.driver.REPO, B=50, out=tmp_path / "calibration.json")
    assert doc["value"] == "m"
    sweep = {s["value"]: s for s in doc["sweep"]}
    assert sweep["m"]["risco_comprometido"]["estimate"] == 0.0
    assert sweep["m_lenient"]["risco_comprometido"]["estimate"] > 0.05
    assert sweep["m_lenient"]["cobertura"]["estimate"] > sweep["m"]["cobertura"]["estimate"]
    assert json.loads((tmp_path / "calibration.json").read_text())["commit"]
    with pytest.raises(SealedError):
        cal_mod.driver.paths("test", "x", data)


def test_icc_and_precision_inputs(tmp_path):
    assert precision.icc1([[1, 1], [0, 0], [1, 1], [0, 0]]) == pytest.approx(1.0)
    assert precision.icc1([[0, 0], [0, 0]]) is None
    assert precision.icc1([[1, 0], [1, 0], [0, 1]]) < 0
    data = write_batch(tmp_path / "data")
    doc = precision.run("dev", "b", data_dir=data, repo=tmp_path / "repo", replicas=5, B=20, n_grid=(100,),
                        sensitivity=(0.1,), out=tmp_path / "p.json")
    assert doc["method"] == "m"  # no calibration file: strict M (DP-7)
    assert [s["icc"] for s in doc["sensitivity"]] == [0.1] and len(doc["sensitivity"][0]["power"]) == 1
    x = doc["inputs"]
    assert x["group_sizes"] == [1, 1, 1, 1] and x["queries_per_contrast"] == [1, 1, 1, 1]
    assert x["icc"] == 0.0 and x["icc_raw"] is None and x["base_coverage"] == 1.0
    assert doc["alpha_level"] == pytest.approx(1 - 0.025 / 3)
    assert doc["n_grid"] == [100] and len(doc["power"]) == 1
    assert isinstance(doc["expected_test_n"], int)


def test_h1b_joint_estimator_guard_and_q_ind():
    from habench.eval.metrics import QueryRecord

    F = frozenset({frozenset({"ent_thr"})})

    def rec(view, cap, g, q, cell, outcome, state="explicacao_verificada"):
        return QueryRecord("m", view, cap, 16, f"c{g}", f"g{g}", "I", "real", q, cell, state, outcome, F_star=F)

    rs = []
    for g in range(4):
        # divergence stratum: with the code link correct, without it unduly exclusive on q0
        rs += [rec("L2-R", "R-A", g, "q0", "identificado", "correto_sustentado"),
               rec("L2-R-A3", "R-A", g, "q0", "identificado", "indevidamente_exclusivo")]
        # replay-loss stratum: q1 identified in both arms; q2 indeterminado without the trace (leaves both arms)
        rs += [rec("L2-M", "R-C", g, "q1", "identificado", "correto_sustentado"),
               rec("L2-R", "R-C", g, "q1", "identificado", "correto_sustentado"),
               rec("L2-M", "R-C", g, "q2", "identificado", "correto_sustentado"),
               rec("L2-R", "R-C", g, "q2", "indeterminado", "abstencao_apropriada", "informacao_insuficiente")]
    est = {r["estimand"]: r for r in driver.h1b_rows(rs, B=100, seed=1)}
    joint = est["H1b conjunto"]
    assert joint["estimate"] == pytest.approx(1.0 - 0.5)  # 8/8 against 4/8 correct over the common pairs
    assert joint["n_queries"] == 8 and joint["Q_ind_com"] == 0 and joint["Q_ind_sem"] == 4
    assert joint["guard_risk_delta"] == pytest.approx(0.0 - 0.5) and joint["guard_ok"]
    sens = est["H1b sensibilidade: indeterminado não coberto"]
    assert sens["n_queries"] == 12 and sens["estimate"] == pytest.approx(12 / 12 - 4 / 12)
    assert est["H1b estrato perda_de_replay (secundário)"]["identity_by_construction"] is True
    assert est["H2"]["note"].startswith("not executed")
    assert est[driver.H1B_K0]["note"] == "not scored with universe K0"
