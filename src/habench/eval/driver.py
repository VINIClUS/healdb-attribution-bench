"""Evaluation driver (SPEC 9, 10, 13): score a runner batch against the truth and write the analysis tables.

Inputs (dev/cal; the sealed test partition only through the central gate `habench.seal`, for `score`):
- `runs/<partition>/<batch>/<cid>/<view>__<capability>__b<budget>__<method>.json` (γ's `runner.batch`);
- `truth/<partition>/contrasts/<cid>.json` and `truth/<partition>/scenarios/<cid>.json`;
- `repro/calibration.json` (M's calibrated id, DP-7) and `repro/analysis/precision_sim.json` (H1a mode, DP-9).

Outputs:
- `analysis/<partition>/<batch>/queries.parquet` under the data dir: one row per
  method × view × capability × budget × contrast × query, with its status (scored, n/a, ineligible, no truth);
- CSV tables in `repro/analysis/<partition>_<batch>/`: metrics with group-cluster bootstrap CIs, counts,
  abstentions, costs, the H1a/H1b estimands and the primary decision (Holm over H1a, H1b, H2), labelled
  confirmatory on test and exploratory on dev/cal;
- `analysis/<partition>/<batch>/manifest.json`: the sha256 of every truth file read, of the batch manifests and of
  the parquet, so an analysis always names the truth it scored. `summary.json` carries the digests.

A missing or failed execution is scored as `falha_de_execucao`, never as absence of an association.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from habench import seal
from habench.data.splits import partition_of_med
from habench.eval.metrics import ATTRIBUTIONS, BAD, CATEGORICAL_STATES, CHANGED_CELLS, Cost, QueryRecord, costs
from habench.eval.score import Certificate, Output, score_query
from habench.eval.stats import DEFAULT_SEED, IDENTITY_NOTE, holm, ni_pvalue, sup_pvalue
from habench.oracle.truth import CellSpec, ContrastTruth, read_truth, structural_na
from habench.types import OutputState, SealedError

REPO = Path(__file__).resolve().parents[3]
B_DEFAULT = 2000
EXPLORATORY_PARTITIONS = ("dev", "cal")
EXPLORATORY = "exploratório (dev/cal)"
CONFIRMATORY = "confirmatório (teste)"
STRICT_M = "m"  # M's id when calibration is missing or found no acceptable value (DP-7)
ALPHA = 0.025  # one-sided, family-wise over the primary hypotheses (SPEC 13.3)
ALL = "*"


# ---------------------------------------------------------------------- loading and scoring


@dataclass(frozen=True)
class Contrast:
    truth: ContrastTruth
    subfamily: str

    @property
    def group(self) -> str:
        return self.truth.contrast.group


@dataclass
class Scoring:
    rows: list[dict] = field(default_factory=list)  # every (execution, query), whatever its status
    records: list[QueryRecord] = field(default_factory=list)  # scored rows only
    records_k0: list[QueryRecord] = field(default_factory=list)  # the same rows scored with universe K0
    k0_missing: int = 0  # rows identified over U without their K = ∅ twin (wall-clock budget): K0 unavailable
    costs: list[tuple[Cost, str, str]] = field(default_factory=list)  # (cost, origin, family) per execution run
    subfamily: dict[str, str] = field(default_factory=dict)  # cid -> subfamily


def check_partition(partition: str, *, confirmatory: bool = False) -> None:
    """dev/cal always; the sealed partition only for confirmatory scoring, and only through the central gate."""
    if partition in EXPLORATORY_PARTITIONS:
        return
    if partition not in seal.SEALED:
        raise ValueError(f"unknown partition {partition!r}")
    if not confirmatory:
        raise SealedError(f"the {partition} partition is never used for calibration or precision (dev/cal only)")
    seal.require_open(partition)


def label(partition: str) -> str:
    return CONFIRMATORY if partition in seal.SEALED else EXPLORATORY


def check_meds(meds: Iterable[int]) -> None:
    """Every medication's partition must be open; a medication outside the split manifest (toy data) is not
    sealed."""
    for m in meds:
        try:
            p = partition_of_med(m)
        except KeyError:
            continue
        seal.require_open(p)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _record(read: dict[str, str] | None, root: Path, path: Path) -> None:
    if read is not None:
        read[path.relative_to(root).as_posix()] = file_sha256(path)


def load_truths(truth_dir: Path, read: dict[str, str] | None = None,
                partition: str | None = None) -> dict[str, Contrast]:
    """All contrasts of a partition's truth; `read` collects relative path -> sha256 of every file read.
    With `partition`, every truth must belong to it."""
    out = {}
    for path in sorted((truth_dir / "contrasts").glob("*.json")):
        t = read_truth(path)
        seal.require_open(t.partition)
        if partition is not None and t.partition != partition:
            raise ValueError(f"{path.name}: truth of partition {t.partition!r} under {partition!r}")
        _record(read, truth_dir, path)
        meta = truth_dir / "scenarios" / path.name
        sub = ""
        if meta.exists():
            sub = json.loads(meta.read_text())["subfamily"]
            _record(read, truth_dir, meta)
        out[t.cid] = Contrast(t, sub)
    return out


def parse_output(e: Mapping | None, error: str | None) -> Output:
    if e is None:
        return Output(OutputState.FALHA_DE_EXECUCAO, reason="execution_error" if error else "missing_output")
    try:
        return Output.of(e["state"], e.get("families") or (), [tuple(c) for c in e.get("certificates") or ()],
                         e.get("reason") or "")
    except (KeyError, ValueError, TypeError):
        return Output(OutputState.FALHA_DE_EXECUCAO, reason="invalid_output")


def load_handles(truth_dir: Path, vid: str | None, read: dict[str, str] | None = None) -> dict[str, str]:
    """The view's opaque patch handles -> D members (`views.layout.BrokerSide`, truth side only)."""
    path = truth_dir / "views" / f"{vid}.json"
    if not vid or not path.exists():
        return {}
    _record(read, truth_dir, path)
    return {h: m for h, m in json.loads(path.read_text())["handles"]}


def translate(out: Output, log: Iterable[Iterable[str]], h2m: Mapping[str, str]) -> tuple[Output, list[list[str]]]:
    """Method outputs and the ledger speak in view handles; the truth speaks in D members."""
    def tr(S: Iterable[str]) -> frozenset[str]:
        unknown = [f for f in S if f.startswith("ev:") and f not in h2m]
        if unknown:
            raise KeyError(f"patch handles without a broker side: {unknown}")
        return frozenset(h2m.get(f, f) for f in S)

    fams = tuple(frozenset(tr(S) for S in F) for F in out.families)
    certs = tuple(Certificate(c.kind, tr(c.subject), c.value) for c in out.certificates)
    return Output(out.state, fams, certs, out.reason), [sorted(tr(S)) for S in log]


def _row(rec: Mapping, c: Contrast, qid: str, **kw) -> dict:
    return {
        "method": rec["method"], "view": rec["view"], "capability": rec["capability"], "budget": rec["budget"],
        "contrast": c.truth.cid, "group": c.group, "scenario_family": c.truth.scenario_family,
        "subfamily": c.subfamily, "origin": c.truth.origin, "qid": qid, "status": "scored", "cell": "",
        "state": "", "outcome": "", "reason": "", "families": "", "equivalent_to": "", "detail": "", **kw,
    }


def score_execution(rec: Mapping, c: Contrast, source: Mapping | None = None,
                    handles: Mapping[str, str] | None = None
                    ) -> tuple[list[dict], list[QueryRecord], list[QueryRecord], int]:
    """Rows for one execution file, its scored records, the same records scored with universe K0 (rescored only
    where the cell has a K0 entry), and how many records were identified over U without a K0 twin; `source` is the
    executed record of an equivalent (reported-equal) cell and `handles` the handle -> member map of the executed
    view."""
    t = c.truth
    h2m = handles or {}
    view, cap = rec["view"], rec["capability"]
    na = structural_na(t.contrast, view, cap)
    run = source if source is not None else rec
    equiv = f"{run['view']}|{run['capability']}" if source is not None else ""
    rows, recs, recs_k0, k0_missing = [], [], [], 0
    exps = run.get("explanations") or {}
    for q in t.queries:
        base = {"equivalent_to": equiv}
        if na:
            rows.append(_row(rec, c, q.qid, status="na_estrutural", detail=na, **base))
            continue
        if not q.eligible:
            rows.append(_row(rec, c, q.qid, status="inelegivel", detail=f"{q.x0.value}/{q.x1.value}", **base))
            continue
        tview, tcap = run["view"], run["capability"]
        out, log = translate(parse_output(exps.get(q.qid), run.get("error")), run.get("log") or (), h2m)
        try:
            s = score_query(t, q.qid, out, CellSpec.of(tview, tcap), budget=int(rec["budget"]), log=log)
        except KeyError:
            rows.append(_row(rec, c, q.qid, status="sem_verdade", state=out.state.value,
                             detail="cell not in the truth package (U not built or not covered)", **base))
            continue
        fams = json.dumps([sorted(sorted(S) for S in F) for F in out.families]) if out.families else ""
        rows.append(_row(rec, c, q.qid, cell=s.cell, state=s.state.value, outcome=s.outcome, reason=s.reason,
                         families=fams, **base))
        r = QueryRecord(rec["method"], view, cap, int(rec["budget"]), t.cid, c.group, t.scenario_family,
                        t.origin, q.qid, s.cell, s.state.value, s.outcome, s.reason, out.families, q.F_star)
        recs.append(r)
        if (tview, tcap) in q.ident_k0:
            k = score_query(t, q.qid, out, CellSpec.of(tview, tcap), budget=int(rec["budget"]), log=log,
                            universe="K0")
            recs_k0.append(replace(r, cell=k.cell, state=k.state.value, outcome=k.outcome, reason=k.reason))
        elif (tview, tcap) in q.ident and CellSpec.of(tview, tcap).u_needed(bool(t.contrast.prep_factors)):
            k0_missing += 1  # identified over U without its twin (time-budget batches: cal-v1, dev-s60)
        else:  # no U behind the cell (singleton, SPEC 8.4): K = ∅ changes nothing
            recs_k0.append(r)
    return rows, recs, recs_k0, k0_missing


def score_batch(runs_dir: Path, truths: Mapping[str, Contrast], truth_dir: Path,
                read: dict[str, str] | None = None) -> Scoring:
    sc = Scoring(subfamily={cid: c.subfamily for cid, c in truths.items()})
    for cdir in sorted(p for p in runs_dir.iterdir() if p.is_dir()):
        c = truths.get(cdir.name)
        if c is None:
            raise FileNotFoundError(f"no truth for contrast {cdir.name}")
        check_meds(c.truth.contrast.meds)
        files = {p.name: json.loads(p.read_text()) for p in sorted(cdir.glob("*.json"))}
        for name, rec in files.items():
            # follow the chain of equivalences to a real execution (older batches have L3 -> L2 x R-B -> L2 x R-A)
            src, seen = None, {name}
            while link := (src or rec).get("equivalent_to"):
                v, cap = link
                key = f"{v}__{cap}__b{rec['budget']}__{rec['method']}.json"
                if key in seen:
                    raise ValueError(f"{cdir.name}/{name}: cycle of equivalences through {key}")
                seen.add(key)
                src = files.get(key)
                if src is None:
                    raise FileNotFoundError(f"{cdir.name}/{name}: equivalent source {v}|{cap} missing")
            run = src if src is not None else rec
            rows, recs, recs_k0, k0_missing = score_execution(rec, c, src,
                                                              load_handles(truth_dir, run.get("vid"), read))
            sc.rows += rows
            sc.records += recs
            sc.records_k0 += recs_k0
            sc.k0_missing += k0_missing
            if src is None and "meter" in rec:
                m = rec["meter"]
                cost = Cost(rec["method"], rec["view"], rec["capability"], int(rec["budget"]), c.truth.cid,
                            len(c.truth.queries), int(m.get("evaluations", 0)), int(m.get("bytes_read", 0)),
                            float(m.get("cpu_seconds", 0.0)) + float(m.get("child_cpu_seconds", 0.0)),
                            int(m.get("peak_rss", 0)), {"wall_seconds": float(m.get("wall_seconds", 0.0)),
                                                        "error": float(bool(rec.get("error")))})
                sc.costs.append((cost, c.truth.origin, c.truth.scenario_family))
    return sc


def write_parquet(rows: Sequence[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = list(rows[0]) if rows else ["method"]
    table = pa.table({k: [r[k] for r in rows] for k in cols})
    pq.write_table(table, path)


# ---------------------------------------------------------------------- ratio metrics with cluster bootstrap

def _cat(r: QueryRecord) -> bool:
    return r.cell in (*CHANGED_CELLS, "incompleta") and r.state in CATEGORICAL_STATES


# per-record (numerator, denominator) predicates; the numerator counts only records in the denominator, and the ratio
# sum(num) / sum(den) is 0 when the denominator is 0 (SPEC 10.2)
RATIOS: dict[str, tuple] = {
    "cobertura": (lambda r: r.outcome == "correto_sustentado", lambda r: r.cell in CHANGED_CELLS),
    "cobertura_bruta": (lambda r: r.state in CATEGORICAL_STATES, lambda r: r.cell in CHANGED_CELLS),
    "risco_seletivo": (lambda r: _cat(r) and r.outcome in BAD, _cat),
    "risco_comprometido": (lambda r: _cat(r) and r.outcome in BAD, lambda r: _cat(r) and r.outcome != "nao_comprometido"),
    "falha_rate": (lambda r: r.outcome == "falha", lambda r: r.cell in CHANGED_CELLS),
    "unchanged_coverage": (lambda r: r.outcome == "correto_sustentado", lambda r: r.cell == "inalterado"),
}


def _null_false(r: QueryRecord) -> bool:
    return r.scenario_family == "N" and r.cell == "inalterado" and r.state in ATTRIBUTIONS


def group_arrays(records: Sequence[QueryRecord], groups: Sequence[str]) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Per group, the numerator and denominator of every ratio metric (null control included)."""
    gi = {g: i for i, g in enumerate(groups)}
    n = len(groups)
    out = {k: (np.zeros(n), np.zeros(n)) for k in (*RATIOS, "null_group_rate", "null_false_per_contrast")}
    null_c: dict[int, set] = defaultdict(set)
    null_hit: dict[int, bool] = defaultdict(bool)
    for r in records:
        i = gi[r.group]
        for k, (num, den) in RATIOS.items():
            if den(r):
                out[k][0][i] += bool(num(r))
                out[k][1][i] += 1
        if r.scenario_family == "N":
            null_c[i].add(r.contrast)
            if _null_false(r):
                out["null_false_per_contrast"][0][i] += 1
                null_hit[i] = True
    for i, cs in null_c.items():
        out["null_false_per_contrast"][1][i] = len(cs)
        out["null_group_rate"][1][i] = 1
        out["null_group_rate"][0][i] = float(null_hit[i])
    return out


def _ratio(num: np.ndarray, den: np.ndarray) -> np.ndarray:
    return np.divide(num, den, out=np.zeros_like(num, dtype=float), where=den > 0)


def bootstrap_index(n: int, B: int, seed: int) -> np.ndarray:
    """The same draw as `stats.paired_cluster_bootstrap` (PCG64(seed), B × n group indices)."""
    return np.random.Generator(np.random.PCG64(seed)).integers(0, n, size=(B, n))


def ratio_table(records: Sequence[QueryRecord], *, B: int, seed: int) -> dict[str, dict]:
    """Estimate, 95% percentile CI over the resampled groups, and denominators, for every ratio metric."""
    groups = sorted({r.group for r in records})
    if not groups:
        return {}
    arrs = group_arrays(records, groups)
    idx = bootstrap_index(len(groups), B, seed)
    out = {}
    for k, (num, den) in arrs.items():
        est = float(_ratio(np.array([num.sum()]), np.array([den.sum()]))[0])
        reps = _ratio(num[idx].sum(axis=1), den[idx].sum(axis=1))
        lo, hi = np.percentile(reps, [2.5, 97.5])
        out[k] = {"estimate": est, "ci_low": float(lo), "ci_high": float(hi), "numerator": float(num.sum()),
                  "denominator": float(den.sum()), "n_groups": int((den > 0).sum())}
    return out


# ---------------------------------------------------------------------- tables


CONFIG = ("method", "view", "capability", "budget")


def strata(items: Iterable, origin, family) -> dict[tuple[str, str], list]:
    """Every (origin, family) stratum, plus the per-origin and overall margins marked "*"."""
    out: dict[tuple[str, str], list] = defaultdict(list)
    for x in items:
        o, f = origin(x), family(x)
        for key in ((o, f), (o, ALL), (ALL, ALL)):
            out[key].append(x)
    return dict(sorted(out.items()))


def metrics_rows(records: Sequence[QueryRecord], *, B: int, seed: int) -> list[dict]:
    by_cfg: dict[tuple, list] = defaultdict(list)
    for r in records:
        by_cfg[tuple(getattr(r, k) for k in CONFIG)].append(r)
    rows = []
    for cfg, rs in sorted(by_cfg.items()):
        for (o, f), srs in strata(rs, lambda r: r.origin, lambda r: r.scenario_family).items():
            for metric, v in ratio_table(srs, B=B, seed=seed).items():
                if v["denominator"] == 0:
                    continue
                rows.append({**dict(zip(CONFIG, cfg)), "origin": o, "scenario_family": f, "metric": metric, **v})
    return rows


def count_rows(rows: Sequence[dict]) -> list[dict]:
    """|Q_c|, |Q_inc|, |Q_ind|, |Q_u| and the unscored rows (n/a, ineligible, no truth), per config × stratum."""
    by_cfg: dict[tuple, list] = defaultdict(list)
    for r in rows:
        by_cfg[tuple(r[k] for k in CONFIG)].append(r)
    out = []
    for cfg, rs in sorted(by_cfg.items()):
        for (o, f), srs in strata(rs, lambda r: r["origin"], lambda r: r["scenario_family"]).items():
            scored = [r for r in srs if r["status"] == "scored"]
            cnt = Counter(r["status"] for r in srs)
            out.append({
                **dict(zip(CONFIG, cfg)), "origin": o, "scenario_family": f,
                "Q_c": sum(r["cell"] in CHANGED_CELLS for r in scored),
                "Q_inc": sum(r["cell"] == "incompleta" for r in scored),
                "Q_ind": sum(r["cell"] == "indeterminado" for r in scored),
                "Q_u": sum(r["cell"] == "inalterado" for r in scored),
                "na_estrutural": cnt["na_estrutural"], "inelegivel": cnt["inelegivel"],
                "sem_verdade": cnt["sem_verdade"], "equivalent": sum(bool(r["equivalent_to"]) for r in srs),
                "execution_failures": sum(r["state"] == OutputState.FALHA_DE_EXECUCAO.value for r in scored),
            })
    return out


def abstention_rows(records: Sequence[QueryRecord]) -> list[dict]:
    """Abstentions by state, reason and adequacy (SPEC 10.3), per config × stratum."""
    c: Counter = Counter()
    for r in records:
        if r.outcome not in ("abstencao_apropriada", "abstencao_desnecessaria"):
            continue
        cfg = tuple(getattr(r, k) for k in CONFIG)
        for o, f in ((r.origin, r.scenario_family), (r.origin, ALL), (ALL, ALL)):
            c[(*cfg, o, f, r.cell, r.state, r.reason, r.outcome)] += 1
    keys = (*CONFIG, "origin", "scenario_family", "cell", "state", "reason", "adequacy")
    return [{**dict(zip(keys, k)), "n": v} for k, v in sorted(c.items(), key=lambda kv: tuple(map(str, kv[0])))]


def cost_rows(items: Sequence[tuple[Cost, str, str]]) -> list[dict]:
    """Raw cost per contrast and amortized per query (SPEC 10.3), per config × stratum."""
    by_cfg: dict[tuple, list] = defaultdict(list)
    for cost, o, f in items:
        by_cfg[tuple(getattr(cost, k) for k in CONFIG)].append((cost, o, f))
    out = []
    for cfg, xs in sorted(by_cfg.items()):
        for (o, f), sx in strata(xs, lambda x: x[1], lambda x: x[2]).items():
            cs = [x[0] for x in sx]
            row = {**dict(zip(CONFIG, cfg)), "origin": o, "scenario_family": f, **costs(cs)}
            row["wall_seconds_per_contrast"] = float(np.mean([c.extra.get("wall_seconds", 0.0) for c in cs]))
            row["execution_errors"] = int(sum(c.extra.get("error", 0.0) for c in cs))
            out.append(row)
    return out


# ---------------------------------------------------------------------- H1a / H1b on dev/cal (exploratory)


H1A_FAMILIES = ("F", "M", "O", "X")
# outside every confirmatory estimand: X(i), the real V1_TO_V2 bundle and its components (D2), and X(iii), the
# public §7.2 example (D7.10); a crossed copy in the family-I sample keeps its subfamily and is excluded too
NON_CONFIRMATORY_SUBFAMILIES = ("v1_to_v2_", "iii")


def confirmatory_contrast(subfamily: Mapping[str, str], cid: str) -> bool:
    return not subfamily.get(cid, "").startswith(NON_CONFIRMATORY_SUBFAMILIES)
H1B_STRATA = {  # stratum -> (arm with the effective evidence, arm without it, capability), SPEC 13.1
    "divergencia": ("L2-R", "L2-R-A3", "R-A"),
    "perda_de_replay": ("L2-M", "L2-R", "R-C"),
}


def paired(records: Sequence[QueryRecord], arm_a: tuple, arm_b: tuple, keep) -> list[tuple[QueryRecord, QueryRecord]]:
    """Queries present in both arms (same method, contrast, query), arm = (view, capability, budget)."""
    idx = {(r.view, r.capability, r.budget, r.contrast, r.qid): r for r in records}
    out = []
    for r in records:
        if (r.view, r.capability, r.budget) != arm_a or not keep(r):
            continue
        o = idx.get((*arm_b, r.contrast, r.qid))
        if o is not None:
            out.append((r, o))
    return out


def _delta_bootstrap(pairs: Sequence[tuple], num, den, *, B: int, seed: int) -> tuple[float, np.ndarray, list[str]]:
    """Δ = ratio(arm A) − ratio(arm B), both pooled per query; groups resampled with the same draw for both arms."""
    groups = sorted({a.group for a, _ in pairs})
    gi = {g: i for i, g in enumerate(groups)}
    n = len(groups)
    na, da, nb, db = (np.zeros(n) for _ in range(4))
    for a, b in pairs:
        i = gi[a.group]
        na[i] += num(a)
        da[i] += den(a)
        nb[i] += num(b)
        db[i] += den(b)
    est = float(_ratio(np.array([na.sum()]), np.array([da.sum()]))[0] - _ratio(np.array([nb.sum()]), np.array([db.sum()]))[0])
    idx = bootstrap_index(n, B, seed)
    reps = _ratio(na[idx].sum(1), da[idx].sum(1)) - _ratio(nb[idx].sum(1), db[idx].sum(1))
    return est, reps, groups


def _estimand_row(name: str, est: float, reps: np.ndarray, *, test: str, n_pairs: int, n_groups: int,
                  label: str = EXPLORATORY, **extra) -> dict:
    identity = est == 0.0 and bool(np.all(reps == 0.0))
    p = ni_pvalue(reps, -0.02) if test == "ni" else sup_pvalue(reps)
    lo, hi = np.percentile(reps, [2.5, 97.5]) if reps.size else (np.nan, np.nan)
    return {
        "estimand": name, "label": label, "estimate": est, "ci_low": float(lo), "ci_high": float(hi),
        "test": {"ni": "não inferioridade a −0,02", "sup": "superioridade"}[test],
        "pvalue": "" if identity else p, "identity_by_construction": identity,
        "note": IDENTITY_NOTE if identity else "", "n_queries": n_pairs, "n_groups": n_groups, **extra,
    }


def _empty_row(name: str, why: str, *, label: str = EXPLORATORY, **extra) -> dict:
    return {"estimand": name, "label": label, "estimate": "", "ci_low": "", "ci_high": "", "test": "",
            "pvalue": "", "identity_by_construction": "", "note": why, "n_queries": 0, "n_groups": 0, **extra}


H1A_PRIMARY = "H1a b=16 (primário)"
H1B_PRIMARY = "H1b conjunto"
H1B_K0 = "H1b sensibilidade K = ∅ (pré-declarada, fora do Holm)"


def h1a_rows(records: Sequence[QueryRecord], subfamily: Mapping[str, str], *, B: int, seed: int,
             method: str = STRICT_M, label: str = EXPLORATORY) -> list[dict]:
    """Δa = cob(L2-R) − cob(L2-M), M, R-A, per budget (16 primary); F/M/O/X without X(iii); NI at −0.02."""
    rows = []
    for b in (16, 32, 64):
        rs = [r for r in records if r.method == method and r.scenario_family in H1A_FAMILIES
              and confirmatory_contrast(subfamily, r.contrast)]
        pairs = paired(rs, ("L2-R", "R-A", b), ("L2-M", "R-A", b), lambda r: r.cell in CHANGED_CELLS)
        name = H1A_PRIMARY if b == 16 else f"H1a b={b} (secundário)"
        if not pairs:
            rows.append(_empty_row(name, "no paired scored queries", label=label))
            continue
        est, reps, groups = _delta_bootstrap(pairs, lambda r: r.outcome == "correto_sustentado", lambda r: 1,
                                             B=B, seed=seed)
        rows.append(_estimand_row(name, est, reps, test="ni", n_pairs=len(pairs), n_groups=len(groups), label=label))
    return rows


def _h1b_pairs(records: Sequence[QueryRecord], method: str, budget: int) -> tuple[list, list, dict]:
    """Per stratum: the pairs in a changed cell in both arms, all pairs with a complete family, and |Q_ind| per arm."""
    rs = [r for r in records if r.method == method and r.budget == budget]
    common, sens, qind = [], [], {}
    for stratum, (a, b, cap) in H1B_STRATA.items():
        all_pairs = paired(rs, (a, cap, budget), (b, cap, budget), lambda r: r.F_star is not None)
        both = [(x, y) for x, y in all_pairs if x.cell in CHANGED_CELLS and y.cell in CHANGED_CELLS]
        common.append((stratum, both))
        sens.append((stratum, all_pairs))
        qind[stratum] = (sum(x.cell == "indeterminado" for x, _ in all_pairs),
                         sum(y.cell == "indeterminado" for _, y in all_pairs))
    return common, sens, qind


_COV = (lambda r: r.outcome == "correto_sustentado", lambda r: 1)


def _h1b_joint(name: str, sets: Sequence[tuple[str, list]], qind: Mapping[str, tuple[int, int]], *, B: int, seed: int,
               label: str, guard: bool) -> dict:
    pairs = [p for _, ps in sets for p in ps]
    extra = {"Q_ind_com": sum(v[0] for v in qind.values()), "Q_ind_sem": sum(v[1] for v in qind.values())}
    if not pairs:
        return _empty_row(name, "no paired scored queries in the family-I strata", label=label, **extra)
    est, reps, groups = _delta_bootstrap(pairs, *_COV, B=B, seed=seed)
    row = _estimand_row(name, est, reps, test="sup", n_pairs=len(pairs), n_groups=len(groups), label=label, **extra)
    if guard:
        rest, rreps, _ = _delta_bootstrap(
            pairs, lambda r: _cat(r) and r.outcome in BAD, lambda r: _cat(r) and r.outcome != "nao_comprometido",
            B=B, seed=seed)
        p975 = float(np.percentile(rreps, 97.5))
        row |= {"guard_risk_delta": rest, "guard_p97_5": p975, "guard_ok": p975 <= 0.02}
    return row


def h1b_rows(records: Sequence[QueryRecord], *, B: int, seed: int, method: str = STRICT_M, budget: int = 16,
             label: str = EXPLORATORY, records_k0: Sequence[QueryRecord] | None = None, k0_missing: int = 0,
             subfamily: Mapping[str, str] | None = None) -> list[dict]:
    """Δb (joint per-query ratio over the two strata, then each stratum), guard on committed risk, |Q_ind| per arm,
    the sensitivity that counts `indeterminado` as not covered, and the pre-declared sensitivity K = ∅ (D7.7,
    DP-11) on `records_k0`, outside Holm. With `subfamily`, X(i) and X(iii) contrasts are left out (D2, D7.10)."""
    if subfamily is not None:
        records = [r for r in records if confirmatory_contrast(subfamily, r.contrast)]
        if records_k0 is not None:
            records_k0 = [r for r in records_k0 if confirmatory_contrast(subfamily, r.contrast)]
    common, sens, qind = _h1b_pairs(records, method, budget)
    rows = [_h1b_joint(H1B_PRIMARY, common, qind, B=B, seed=seed, label=label, guard=True),
            _h1b_joint("H1b sensibilidade: indeterminado não coberto", sens, qind, B=B, seed=seed, label=label,
                       guard=False)]
    for stratum, pairs in common:
        rows.append(_h1b_joint(f"H1b estrato {stratum} (secundário)", [(stratum, pairs)], {stratum: qind[stratum]},
                               B=B, seed=seed, label=label, guard=False))
    if records_k0 is None:
        rows.append(_empty_row(H1B_K0, "not scored with universe K0", label=label))
    elif k0_missing:
        rows.append(_empty_row(H1B_K0, f"K = ∅ unavailable: {k0_missing} rows identified over U without their "
                                       "ident_k0 twin (wall-clock identification budget)", label=label))
    else:
        k0_common, _, k0_qind = _h1b_pairs(records_k0, method, budget)
        rows.append(_h1b_joint(H1B_K0, k0_common, k0_qind, B=B, seed=seed, label=label, guard=True))
    rows.append(_empty_row("H2", "not executed: the test campaign is not authorized; enters Holm with p = 1 "
                                 "(SPEC 13.1, D7.3)", label=label))
    return rows


# ---------------------------------------------------------------------- primary decision (Holm)


def primary_rows(estimands: Sequence[Mapping], *, label: str = EXPLORATORY, h1a_estimate_only: bool = False,
                 alpha: float = ALPHA) -> list[dict]:
    """Holm at one-sided α over H1a, H1b and H2 (SPEC 13.3, D7.3), with the forced p = 1 of each rule:
    H1a under identity by construction (DP-8) or in estimate mode (SPEC 13.6, DP-9); H1b when the risk guard fails
    (DP-10); H2 always, since the test campaign is not authorized (DP-15); any hypothesis without scored pairs."""
    by = {r["estimand"]: r for r in estimands}

    def p_of(row: Mapping, forced: Sequence[tuple[bool, str]]) -> tuple[object, float, str]:
        computed = row["pvalue"]
        if row["n_queries"] == 0:
            return computed, 1.0, "não executada: sem consultas pareadas pontuadas"
        for cond, why in forced:
            if cond:
                return computed, 1.0, why
        return computed, float(computed), ""

    h1a, h1b = by[H1A_PRIMARY], by[H1B_PRIMARY]
    hyps = [
        ("H1a", h1a, p_of(h1a, [(h1a_estimate_only, "modo estimativa: o n dimensionado não cabe no teste (DP-9)"),
                               (h1a["identity_by_construction"] is True, f"{IDENTITY_NOTE} (DP-8)")])),
        ("H1b", h1b, p_of(h1b, [(h1b.get("guard_ok") is False, "guarda de risco falhou (DP-10)")])),
        ("H2", by.get("H2", {}), ("", 1.0, "campanha de teste não autorizada (D7.3, DP-15)")),
    ]
    reject = holm([p for _, _, (_, p, _) in hyps], alpha=alpha)
    return [{"hypothesis": h, "label": label, "estimate": row.get("estimate", ""), "ci_low": row.get("ci_low", ""),
             "ci_high": row.get("ci_high", ""), "pvalue_computed": computed, "pvalue": p, "forced_p1_reason": why,
             "alpha": alpha, "holm_reject": rej, "decision": "rejeitada" if rej else "não rejeitada"}
            for (h, row, (computed, p, why)), rej in zip(hyps, reject)]


# ---------------------------------------------------------------------- frozen inputs (cal)


def calibrated_method(repo: Path = REPO) -> str:
    """M's id frozen by `calibrate` (`repro/calibration.json`, field `value`); the strict M when the file is missing
    or the value is null (DP-7)."""
    path = repo / "repro" / "calibration.json"
    value = json.loads(path.read_text(encoding="utf-8")).get("value") if path.exists() else None
    return value or STRICT_M


def h1a_estimate_only(repo: Path = REPO) -> bool:
    """H1a is confirmatory only when the precision simulation's smallest n reaching the target power is at most the
    expected number of test groups with H1a pairs, both fixed on cal before the freeze (SPEC 13.6, DP-9). A missing
    file or field means estimate mode, the conservative reading."""
    path = repo / "repro" / "analysis" / "precision_sim.json"
    if not path.exists():
        return True
    sim = json.loads(path.read_text(encoding="utf-8"))
    n, expected = sim.get("smallest_n"), sim.get("expected_test_n")
    return n is None or expected is None or n > expected


# ---------------------------------------------------------------------- CSV and entry point


def write_csv(rows: Sequence[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols: list[str] = []
    for r in rows:
        cols += [k for k in r if k not in cols]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols or ["empty"], lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: _fmt(v) for k, v in r.items()})


def _fmt(v: object) -> object:
    return f"{v:.6g}" if isinstance(v, float) else v


@dataclass(frozen=True)
class Paths:
    runs: Path
    truth: Path
    parquet: Path
    tables: Path


def paths(partition: str, batch: str, data_dir: Path, repo: Path = REPO, *, confirmatory: bool = False) -> Paths:
    check_partition(partition, confirmatory=confirmatory)
    return Paths(data_dir / "runs" / partition / batch, data_dir / "truth" / partition,
                 data_dir / "analysis" / partition / batch / "queries.parquet",
                 repo / "repro" / "analysis" / f"{partition}_{batch}")


def score(partition: str, batch: str, *, data_dir: Path, repo: Path = REPO, B: int = B_DEFAULT,
          seed: int = DEFAULT_SEED) -> dict:
    """Score a batch: dev/cal always (exploratory), test only when the central gate is open (confirmatory)."""
    p = paths(partition, batch, data_dir, repo, confirmatory=True)
    lab = label(partition)
    method = calibrated_method(repo)
    estimate_only = h1a_estimate_only(repo)
    read: dict[str, str] = {}
    truths = load_truths(p.truth, read, partition)
    sc = score_batch(p.runs, truths, p.truth, read)
    if sc.k0_missing and partition in seal.SEALED:  # the frozen runner builds every U entry with its twin
        raise RuntimeError(f"{sc.k0_missing} rows identified over U without their ident_k0 twin: the test truth "
                           "was not built with the frozen work budget")
    write_parquet(sc.rows, p.parquet)
    write_csv(metrics_rows(sc.records, B=B, seed=seed), p.tables / "metrics.csv")
    write_csv(count_rows(sc.rows), p.tables / "counts.csv")
    write_csv(abstention_rows(sc.records), p.tables / "abstentions.csv")
    write_csv(cost_rows(sc.costs), p.tables / "costs.csv")
    na = Counter((r["scenario_family"], r["method"]) for r in sc.rows if r["status"] == "na_estrutural")
    write_csv([{"scenario_family": f, "method": m, "na_estrutural": n} for (f, m), n in sorted(na.items())],
              p.tables / "na_by_family.csv")
    est = (h1a_rows(sc.records, sc.subfamily, B=B, seed=seed, method=method, label=lab)
           + h1b_rows(sc.records, B=B, seed=seed, method=method, label=lab, records_k0=sc.records_k0,
                      k0_missing=sc.k0_missing, subfamily=sc.subfamily))
    write_csv(est, p.tables / "estimands.csv")
    primary = primary_rows(est, label=lab, h1a_estimate_only=estimate_only)
    write_csv(primary, p.tables / "primary.csv")
    frozen = {name: file_sha256(f) for name in ("calibration.json", "analysis/precision_sim.json")
              if (f := repo / "repro" / name).exists()}
    summary = {
        "partition": partition, "batch": batch, "label": lab, "B": B, "seed": seed,
        "method_m": method, "h1a_mode": "estimativa" if estimate_only else "confirmatório",
        "frozen_inputs_sha256": frozen,
        "primary": {r["hypothesis"]: {"pvalue": r["pvalue"], "decision": r["decision"],
                                      "forced_p1_reason": r["forced_p1_reason"]} for r in primary},
        "contrasts": len({r["contrast"] for r in sc.rows}), "groups": len({r["group"] for r in sc.rows}),
        "rows": len(sc.rows), "scored": len(sc.records), "status": dict(Counter(r["status"] for r in sc.rows)),
        "parquet": str(p.parquet),
    }
    manifest = {
        "truth_dir": str(p.truth), "truth_files": dict(sorted(read.items())),
        "runs_manifests": {f.name: file_sha256(f) for f in sorted(p.runs.glob("manifest*.json"))},
        "parquet_sha256": file_sha256(p.parquet), "frozen_inputs": frozen,
    }
    (p.parquet.parent / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    summary |= {
        "truth_files": len(read), "parquet_sha256": manifest["parquet_sha256"],
        "truth_sha256": hashlib.sha256(json.dumps(manifest["truth_files"], sort_keys=True).encode()).hexdigest(),
        "runs_manifests_sha256": hashlib.sha256(
            json.dumps(manifest["runs_manifests"], sort_keys=True).encode()).hexdigest(),
    }
    (p.tables / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    return summary

