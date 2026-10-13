"""Campaign batches of the H2 phase, scored and analyzed (docs/campanha/spec_h2.md §§9-16). Truth-side code that only
reads files: the truths, campaign layers, unit records and view sides of a partition and the run records of a batch.

- `score_batch`: one `h2.Row` per (expected execution, eligible query), contrast by contrast. An execution of the
  §15 matrix without a record is scored as `falha` (`missing_output`), never dropped. The batch-level checks of §15
  run on the way: MV@L2 ≡ M@L2 byte for byte; the M part of every MV@L3 ≡ M@L2 after handle translation; the policy
  recomputed offline from the reference states of the truth ≡ the MV@L3 outputs.
- `policy_units`: per unit (condition, group, profile), the queries of H2 with M's outputs, x1's state and the
  reference states. They give procedure (B), the leave-one-block-out sensitivity and a second, independent
  computation of the observed L3 statistics.
- `analyze`: the H2 comparisons (primary and secondary), the ratio metrics with group bootstrap CIs, the ACM-isolated
  control, the reference-loss curve, the block diagnostics, P§9.4 and the costs. Everything is exploratory (dev/cal).
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import itertools
import json
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from habench import seal
from habench.campaign import h2_matrix
from habench.campaign.contrasts import N_CAMPAIGN
from habench.campaign.h2_matrix import CampaignCell
from habench.campaign.realizations import ACM_ISOLATED, PIPELINE
from habench.eval import h2
from habench.eval.driver import EXPLORATORY, _ratio, bootstrap_index, load_handles, parse_output, translate
from habench.eval.h2 import ATTRIBUTIONS, Arm, GroupStats, Row
from habench.eval.score import Output
from habench.eval.stats import DEFAULT_SEED, STABILITY_SEEDS, clopper_pearson_upper
from habench.methods.mv import INSUFFICIENT
from habench.oracle.truth import read_truth
from habench.types import CATEGORICAL, OutputState, Presence

COMPATIVEL = OutputState.COMPATIVEL_COM_VARIABILIDADE.value
UNAVAILABLE = Presence.UNAVAILABLE.value
CATEGORICAL_STATES = frozenset(s.value for s in CATEGORICAL)
BAD = frozenset({"errado", "indevidamente_exclusivo"})
MV_NOTES = ("refs=", "reproduz_x1=", "theta=", "m_estado=")
HANDLE = re.compile(r"ev:[0-9a-f]{8}")
PILOT_ANALYSIS = Path("/home/vinicius/hab-data/campaign/pilot-01/analysis.json")
MISMATCH_SAMPLES = 20


# ---------------------------------------------------------------------- loading


@dataclass(frozen=True)
class ContrastFacts:
    """What the analysis keeps of one contrast after scoring it: the campaign layer and x0/x1 per query."""

    cid: str
    layer: Mapping
    states: Mapping[str, tuple[str, str]]  # qid -> (x0, x1)

    @property
    def unit(self) -> tuple[str, str, str]:
        u = self.layer["unit"]
        return u["condition"], u["group"], u["profile"] or ACM_ISOLATED


@dataclass(frozen=True)
class BatchSpec:
    data_dir: Path
    partition: str
    name: str
    preset: str
    theta: int | None
    groups: tuple[str, ...]
    manifests_sha256: Mapping[str, str]

    @property
    def truth_dir(self) -> Path:
        return self.data_dir / "truth" / self.partition

    @property
    def runs_dir(self) -> Path:
        return self.data_dir / "runs" / self.partition / self.name


def batch_spec(data_dir: Path, partition: str, name: str) -> BatchSpec:
    """The settings of a finished batch from its shard manifests: every shard present, done, and agreeing."""
    seal.require_open(partition)
    if partition not in ("dev", "cal"):
        raise ValueError(f"campaign batches are dev or cal, not {partition!r}")
    runs = data_dir / "runs" / partition / name
    paths = sorted(runs.glob("manifest.shard-*.json"))
    if not paths:
        raise FileNotFoundError(f"no shard manifest in {runs}")
    ms = [json.loads(p.read_text()) for p in paths]
    fixed = {(m["preset"], m["theta"], m["shard"]["count"]) for m in ms}
    if len(fixed) != 1:
        raise ValueError(f"the shards of {name} disagree on preset, θ or shard count: {sorted(fixed, key=str)}")
    preset, theta, count = fixed.pop()
    if sorted(m["shard"]["index"] for m in ms) != list(range(count)):
        raise ValueError(f"{name}: shards missing ({len(ms)} of {count})")
    unfinished = [m["shard"]["index"] for m in ms if m["attempts"][-1]["status"] != "done"]
    if unfinished:
        raise ValueError(f"{name}: shards not done: {unfinished}")
    return BatchSpec(data_dir, partition, name, preset, theta, tuple(sorted({g for m in ms for g in m["groups"]})),
                     {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})


def unit_records(spec: BatchSpec) -> dict[tuple[str, str, str], dict]:
    groups = set(spec.groups)
    out = {}
    for p in sorted((spec.truth_dir / "units").glob("*.json")):
        u = json.loads(p.read_text())
        if u["group"] in groups:
            out[(u["condition"], u["group"], u["profile"] or ACM_ISOLATED)] = u
    return out


# ---------------------------------------------------------------------- the checks of spec §15


def _mv_tail(notes: Sequence[str]) -> tuple[list[str], dict[str, str] | None]:
    """M's notes and the notes MV appends to a query with observed divergence (spec §8), or None."""
    k = 5 if notes and notes[-1] == INSUFFICIENT else 4
    tail = list(notes[-k:]) if len(notes) >= k else []
    if len(tail) >= 4 and all(n.startswith(p) for n, p in zip(tail, MV_NOTES)):
        return list(notes[:-k]), {p[:-1]: n[len(p):] for n, p in zip(tail, MV_NOTES)} | (
            {INSUFFICIENT: "1"} if k == 5 else {})
    return list(notes), None


def _translated(e: Mapping | None, error: str | None, handles: Mapping[str, str]) -> tuple[Output, list[str], object]:
    out, _ = translate(parse_output(e, error), (), handles)
    notes = [HANDLE.sub(lambda m: handles.get(m.group(0), m.group(0)), n) for n in (e or {}).get("notes") or ()]
    return out, notes, (e or {}).get("confidence")


def offline_policy(x0: str, x1: str, refs: Sequence[str], theta: int) -> tuple[bool, int, int] | None:
    """MV's policy (spec §8) from states: (fires, n_val, m), or None without observed divergence."""
    if UNAVAILABLE in (x0, x1) or x0 == x1:
        return None
    m = sum(s == x1 for s in refs)
    return m >= theta, sum(s != UNAVAILABLE for s in refs), m


@dataclass
class Checks:
    """Counters and the first mismatches of the three batch-level checks (spec §15)."""

    compared: Counter = field(default_factory=Counter)
    mismatches: dict[str, list] = field(default_factory=lambda: defaultdict(list))
    n_mismatches: Counter = field(default_factory=Counter)

    def fail(self, check: str, detail: Mapping) -> None:
        self.n_mismatches[check] += 1
        if len(self.mismatches[check]) < MISMATCH_SAMPLES:
            self.mismatches[check].append(dict(detail))

    def to_json(self) -> dict:
        names = sorted(set(self.compared) | set(self.n_mismatches))
        return {k: {"compared": self.compared[k], "mismatches": self.n_mismatches[k],
                    "first": self.mismatches.get(k, [])} for k in names}

    @property
    def ok(self) -> bool:
        return not sum(self.n_mismatches.values())


def check_contrast(checks: Checks, cid: str, layer: Mapping, states: Mapping[str, tuple[str, str]],
                   recs: Mapping[CampaignCell, dict], truth_dir: Path) -> None:
    by = {c: r for c, r in recs.items() if not r.get("missing")}
    for cell, rec in by.items():
        if not cell.method.startswith("mv"):
            continue
        base = CampaignCell(cell.view.replace("L3", "L2"), cell.capability, cell.budget, "m")
        m_rec = by.get(base)
        if cell.view.startswith("L2"):
            if m_rec is not None:
                checks.compared["mv_l2_equals_m_l2"] += 1
                same = (json.dumps(rec.get("explanations"), sort_keys=True)
                        == json.dumps(m_rec.get("explanations"), sort_keys=True)
                        and rec.get("error") == m_rec.get("error"))
                if not same:
                    checks.fail("mv_l2_equals_m_l2", {"cid": cid, "cell": cell.name})
            continue
        theta = int(cell.method[2:])
        side = json.loads((truth_dir / "campaign_views" / f"{rec['vid']}.json").read_text())
        refs = [call for _, call in side["labels"]]
        if cell.k is not None and len(refs) != cell.k:
            checks.fail("reference_subset", {"cid": cid, "cell": cell.name, "refs": len(refs)})
        if rec.get("error") or (m_rec is not None and m_rec.get("error")):
            checks.compared["skipped_execution_error"] += 1
            continue
        h3 = load_handles(truth_dir, rec.get("vid"))
        h2m = load_handles(truth_dir, m_rec.get("vid")) if m_rec is not None else {}
        exps = rec.get("explanations") or {}
        for qid, (x0, x1) in states.items():
            e3 = exps.get(qid)
            out3, notes3, conf3 = _translated(e3, None, h3)
            m_notes, tail = _mv_tail(notes3)
            # a view without references (k = 0) leaves MV = M, without notes (spec §8, item 5; EX-H2-17)
            want = offline_policy(x0, x1, [layer["reference_states"][qid][c] for c in refs], theta) if refs else None
            checks.compared["offline_policy"] += 1
            got = None if tail is None else (out3.state.value == COMPATIVEL, int(tail["refs"]),
                                             int(tail["reproduz_x1"]))
            if got != want or (tail is not None and int(tail["theta"]) != theta):
                checks.fail("offline_policy", {"cid": cid, "cell": cell.name, "qid": qid, "want": want, "got": got})
            if m_rec is None:
                continue
            out2, notes2, conf2 = _translated((m_rec.get("explanations") or {}).get(qid), None, h2m)
            checks.compared["m_part_of_mv_l3"] += 1
            if out3.state.value == COMPATIVEL and tail is not None:
                same = tail["m_estado"] == out2.state.value and m_notes == notes2
            else:
                same = (out3, m_notes, conf3) == (out2, notes2, conf2)
            if not same:
                checks.fail("m_part_of_mv_l3", {"cid": cid, "cell": cell.name, "qid": qid})


# ---------------------------------------------------------------------- scoring


@dataclass
class Scored:
    spec: BatchSpec
    rows: list[Row] = field(default_factory=list)
    contrasts: dict[str, ContrastFacts] = field(default_factory=dict)
    units: dict[tuple[str, str, str], dict] = field(default_factory=dict)
    checks: Checks = field(default_factory=Checks)
    costs: list[dict] = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)
    view_bytes: dict[str, list[int]] = field(default_factory=lambda: defaultdict(list))


def score_batch(spec: BatchSpec) -> Scored:
    sc = Scored(spec, units=unit_records(spec))
    td = spec.truth_dir
    known = set()
    for key, u in sorted(sc.units.items()):
        sc.counts["units"] += 1
        sc.counts["units_formed"] += bool(u["formed"])
        cells = h2_matrix.cells(spec.preset, spec.theta, condition=u["condition"], group=u["group"],
                                profile=u["profile"], k_eff=u["k_eff"])
        for cid in u["cids"]:
            known.add(cid)
            t = read_truth(td / "contrasts" / f"{cid}.json")
            layer = json.loads((td / "campaign" / f"{cid}.json").read_text())
            if layer["cid"] != cid or layer["unit"]["group"] != u["group"]:
                raise ValueError(f"campaign layer of {cid} does not belong to unit {key}")
            recs = {}
            for cell in cells:
                path = spec.runs_dir / cid / f"{cell.name}.json"
                recs[cell] = json.loads(path.read_text()) if path.exists() else {"missing": True}
            states = {q.qid: (q.x0.value, q.x1.value) for q in t.queries}
            check_contrast(sc.checks, cid, layer, states, recs, td)
            sc.counts["contrasts"] += 1
            sc.counts["queries_ineligible"] += sum(not q.eligible for q in t.queries)
            for cell, rec in recs.items():
                sc.rows += score_record(rec, cell, t, layer, u, td)
                sc.counts["executions"] += 1
                sc.counts["executions_missing"] += bool(rec.get("missing"))
                sc.counts["executions_error"] += bool(rec.get("error"))
                if not rec.get("missing"):
                    sc.costs.append(cost_row(rec, cell, layer, u, len(t.queries)))
                    vm = td / "view_manifests" / f"{rec['vid']}.json"
                    if vm.exists():
                        sc.view_bytes[f"{cell.view}|k{cell.k}"].append(int(json.loads(vm.read_text())["bytes"]))
            sc.contrasts[cid] = ContrastFacts(cid, layer, states)
    stray = sorted(p.name for p in spec.runs_dir.iterdir() if p.is_dir() and p.name not in known)
    if stray:
        raise ValueError(f"run directories without a unit record in {spec.name}: {stray[:5]}")
    return sc


def score_record(rec: Mapping, cell: CampaignCell, t, layer: Mapping, unit: Mapping, truth_dir: Path) -> list[Row]:
    handles = load_handles(truth_dir, rec.get("vid"))
    exps = rec.get("explanations") or {}
    profile = unit["profile"] or ACM_ISOLATED
    rows = []
    for q in t.queries:
        if q.qid not in layer["cells"]:
            continue  # ineligible: counted with the contrast
        out, log = translate(parse_output(exps.get(q.qid), rec.get("error")), rec.get("log") or (), handles)
        c, outcome, sens = h2.score_campaign(t, layer, q.qid, out, cell.view, cell.capability, budget=cell.budget,
                                             log=log)
        rows.append(Row(cell.method, cell.view, cell.capability, cell.budget, cell.k, t.cid, unit["group"], profile,
                        unit["condition"], layer["family"], layer["subfamily"], bool(layer["confirmatory"]),
                        layer["null_qualified"], q.qid, c, h2.stratum(c, layer["family"], bool(layer["confirmatory"])),
                        out.state.value, outcome, sens, out.reason))
    return rows


def cost_row(rec: Mapping, cell: CampaignCell, layer: Mapping, unit: Mapping, n_queries: int) -> dict:
    m = rec.get("meter") or {}
    return {"method": cell.method, "view": cell.view, "budget": cell.budget, "k": cell.k, "cid": layer["cid"],
            "condition": unit["condition"],
            "profile": unit["profile"] or ACM_ISOLATED, "queries": n_queries,
            "evaluations": int(m.get("evaluations", 0)), "bytes_read": int(m.get("bytes_read", 0)),
            "cpu_seconds": float(m.get("cpu_seconds", 0.0)) + float(m.get("child_cpu_seconds", 0.0)),
            "wall_seconds": float(m.get("wall_seconds", 0.0)), "peak_rss": int(m.get("peak_rss", 0)),
            "error": bool(rec.get("error"))}


# ---------------------------------------------------------------------- the policy, offline


@dataclass(frozen=True, slots=True)
class PolicyQuery:
    null: bool  # counts for (i): a Q_u ∪ Q_v query of a qualified N contrast
    qc: bool  # counts for (ii)
    attributed: bool  # M's state is V or A
    covered: bool  # M's outcome is correto_sustentado
    failed: bool  # M's outcome is falha: a null query that failed leaves its unit out of (i)
    x1: str | None  # x1's state when the pair diverges with both states available; None: the policy never fires
    refs: tuple[str, ...]  # state of each valid reference of the unit under c0, in `PolicyUnit.references` order


@dataclass(frozen=True)
class PolicyUnit:
    condition: str
    group: str
    profile: str
    pair: tuple[str, str]
    references: tuple[str, ...]
    blocks: Mapping[str, int]  # call id -> block, for the references and the pair
    queries: tuple[PolicyQuery, ...]

    def stats(self, theta: int, sel: Sequence[int] | None = None) -> tuple[int, int, int, int, int, int, int]:
        """`GroupStats.sums` of the unit with the references `sel` (indices, repeats allowed; None: each once), and 1
        if the unit is left out of (i) for a failed null query (as `h2.group_stats`)."""
        sel = range(len(self.references)) if sel is None else sel
        fa2 = fa3 = null = cs2 = cs3 = n_qc = 0
        failed = any(q.null and q.failed for q in self.queries)
        for q in self.queries:
            fired = q.x1 is not None and sum(q.refs[i] == q.x1 for i in sel) >= theta
            if q.null and not failed:
                null = 1
                fa2 |= q.attributed
                fa3 |= q.attributed and not fired
            if q.qc:
                n_qc += 1
                cs2 += q.covered
                cs3 += q.covered and not fired
        return int(fa2), int(fa3), null, cs2, cs3, n_qc, int(failed)

    def draw_table(self, theta: int) -> np.ndarray:
        """(draws, 2): the unit's L3 (FA, correto_sustentado) under every equally likely ordered draw of its references
        with replacement (procedure (B))."""
        k = len(self.references)
        rows = [self.stats(theta, sel) for sel in itertools.product(range(k), repeat=k)]
        return np.array([[r[1], r[4]] for r in rows], dtype=np.int64)


def policy_units(sc: Scored, l2: Arm, *, condition: str = PIPELINE, profiles: Iterable[str] | None = None
                 ) -> list[PolicyUnit]:
    """The units of the region from the L2 arm's rows (M's outputs), the truth and the unit records."""
    wanted = None if profiles is None else set(profiles)
    per: dict[tuple[str, str, str], list[PolicyQuery]] = defaultdict(list)
    refs_of: dict[tuple[str, str, str], tuple[str, ...]] = {}
    for r in sc.rows:
        if r.condition != condition or not l2.selects(r) or (wanted is not None and r.profile not in wanted):
            continue
        null = h2.null_query(r)
        qc = r.stratum == "Q_c"
        if not (null or qc):
            continue
        f = sc.contrasts[r.cid]
        refs = tuple(sorted(f.layer["valid_references"]))
        if refs_of.setdefault(f.unit, refs) != refs:
            raise ValueError(f"unit {f.unit}: contrasts with different references")
        x0, x1 = f.states[r.qid]
        diverges = UNAVAILABLE not in (x0, x1) and x0 != x1
        per[f.unit].append(PolicyQuery(null, qc, r.state in ATTRIBUTIONS, r.outcome == "correto_sustentado",
                                       r.outcome == "falha", x1 if diverges else None,
                                       tuple(f.layer["reference_states"][r.qid][c] for c in refs)))
    out = []
    for key in sorted(per):
        u = sc.units[key]
        blocks = {c: int(b) for c, _, b in (*u["draw"]["references"], *u["draw"]["pair"])}
        out.append(PolicyUnit(key[0], key[1], key[2], tuple(c for c, _, _ in u["draw"]["pair"]), refs_of[key], blocks,
                              tuple(per[key])))
    return out


def unit_group_stats(units: Iterable[PolicyUnit], theta: int, *, draws: bool = False,
                     sel: Callable[[PolicyUnit], Sequence[int] | None] = lambda u: None) -> list[GroupStats]:
    by: dict[str, list] = defaultdict(list)
    for u in units:
        by[u.group].append(u)
    out = []
    for g in sorted(by):
        s = [int(x) for x in np.array([u.stats(theta, sel(u)) for u in by[g]], dtype=np.int64).sum(axis=0)]
        tables = tuple(u.draw_table(theta) for u in by[g]) if draws else ()
        out.append(GroupStats(g, *s[:6], excluded=s[6], draws=tables))
    return out


def leave_one_block_out(units: Sequence[PolicyUnit], theta: int) -> dict[str, dict]:
    """Spec §12: without the realizations of one block, a unit whose pair touches it drops (pair not formed) and the
    others lose the references of that block; Δ_i and Δ_ii recomputed offline."""
    out = {}
    for b in sorted({x for u in units for x in u.blocks.values()}):
        kept = [u for u in units if all(u.blocks[c] != b for c in u.pair)]
        gs = unit_group_stats(kept, theta, sel=lambda u: [i for i, c in enumerate(u.references) if u.blocks[c] != b])
        out[str(b)] = {"delta_i": h2.delta_i(gs), "delta_ii": h2.delta_ii(gs), "units_dropped": len(units) - len(kept),
                       "references_dropped": sum(u.blocks[c] == b for u in kept for c in u.references)}
    return out


def block_agreement(sc: Scored, condition: str = PIPELINE) -> dict[str, dict]:
    """Per block, how often the c0 state of a realization of that block (E_a or a reference) agrees with each other
    realization of its unit, over the eligible queries of the repetition contrasts N(c) (and N(a) without ρ)."""
    agree: Counter = Counter()
    total: Counter = Counter()
    for f in sc.contrasts.values():
        if f.unit[0] != condition or f.layer["subfamily"] not in (N_CAMPAIGN, "a_empty_D"):
            continue
        u = sc.units[f.unit]
        blocks = {c: int(b) for c, _, b in (*u["draw"]["references"], *u["draw"]["pair"])}
        e_a = u["draw"]["pair"][0][0]
        for qid in f.layer["cells"]:
            st = {e_a: f.states[qid][0], **f.layer["reference_states"][qid]}
            for c, s in st.items():
                others = [s2 for c2, s2 in st.items() if c2 != c]
                agree[blocks[c]] += sum(s == s2 for s2 in others)
                total[blocks[c]] += len(others)
    return {str(b): {"agreement": agree[b] / total[b], "pairs": total[b]} for b in sorted(total)}


# ---------------------------------------------------------------------- ratio metrics with group bootstrap CIs


def _cat(r: Row, strata: tuple[str, ...]) -> bool:
    return r.stratum in strata and r.state in CATEGORICAL_STATES


S102 = ("Q_c", "Q_inc")  # S§10.2
CAMPAIGN = ("Q_c", "Q_inc", "Q_v")  # U3
# per-row (numerator, denominator) predicates; the ratio sum(num) / sum(den) is 0 when the denominator is 0
RATIOS: dict[str, tuple[Callable[[Row], bool], Callable[[Row], bool]]] = {
    "cobertura": (lambda r: r.outcome == "correto_sustentado", lambda r: r.stratum == "Q_c"),
    "cobertura_bruta": (lambda r: r.state in CATEGORICAL_STATES, lambda r: r.stratum == "Q_c"),
    "risco_seletivo": (lambda r: r.outcome in BAD, lambda r: _cat(r, S102)),
    "risco_comprometido": (lambda r: r.outcome in BAD, lambda r: _cat(r, S102) and r.outcome != "nao_comprometido"),
    "risco_seletivo_campanha": (lambda r: r.outcome in BAD, lambda r: _cat(r, CAMPAIGN)),
    "risco_comprometido_campanha": (lambda r: r.outcome in BAD,
                                    lambda r: _cat(r, CAMPAIGN) and r.outcome != "nao_comprometido"),
    "fa_por_consulta": (lambda r: r.state in ATTRIBUTIONS, lambda r: r.stratum in ("Q_u", "Q_v")),
    "cobertura_q_u": (lambda r: r.outcome == "correto_sustentado", lambda r: r.stratum == "Q_u"),
    "cobertura_q_v": (lambda r: r.outcome == "correto_sustentado", lambda r: r.stratum == "Q_v"),
    "alternativas": (lambda r: r.state == OutputState.ALTERNATIVAS.value, lambda r: r.stratum == "Q_c"),
    "falha": (lambda r: r.outcome == "falha", lambda r: r.stratum != "Q_misto"),
}


def group_arrays(rows: Sequence[Row], groups: Sequence[str]) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Per group, numerator and denominator of every ratio metric, plus FA per qualified N contrast."""
    gi = {g: i for i, g in enumerate(groups)}
    n = len(groups)
    out = {k: (np.zeros(n), np.zeros(n)) for k in (*RATIOS, "fa_por_contraste_n")}
    n_hit: dict[str, bool] = {}
    n_group: dict[str, int] = {}
    for r in rows:
        i = gi[r.group]
        for k, (num, den) in RATIOS.items():
            if den(r):
                out[k][0][i] += bool(num(r))
                out[k][1][i] += 1
        if r.family == "N" and r.null_qualified:
            n_group[r.cid] = i
            n_hit[r.cid] = n_hit.get(r.cid, False) or (r.stratum in ("Q_u", "Q_v") and r.state in ATTRIBUTIONS)
    for cid, i in n_group.items():
        out["fa_por_contraste_n"][0][i] += n_hit[cid]
        out["fa_por_contraste_n"][1][i] += 1
    return out


def ratio_table(rows: Sequence[Row], groups: Sequence[str], *, B: int, seed: int) -> dict[str, dict]:
    arrs = group_arrays(rows, groups)
    idx = bootstrap_index(len(groups), B, seed)
    out = {}
    for k, (num, den) in arrs.items():
        est = float(_ratio(np.array([num.sum()]), np.array([den.sum()]))[0])
        lo, hi = np.percentile(_ratio(num[idx].sum(axis=1), den[idx].sum(axis=1)), [2.5, 97.5])
        out[k] = {"estimate": est, "ci_low": float(lo), "ci_high": float(hi), "numerator": float(num.sum()),
                  "denominator": float(den.sum()), "n_groups": int((den > 0).sum())}
    return out


def paired_ratio_table(a: Sequence[Row], b: Sequence[Row], *, B: int, seed: int) -> dict[str, dict]:
    """b − a for every ratio metric, resampling the groups of both arms together."""
    groups = sorted({r.group for r in (*a, *b)})
    if not groups:
        return {}
    xa, xb = group_arrays(a, groups), group_arrays(b, groups)
    idx = bootstrap_index(len(groups), B, seed)
    out = {}
    for k in xa:
        (na, da), (nb, db) = xa[k], xb[k]
        est = float(_ratio(np.array([nb.sum()]), np.array([db.sum()]))[0]
                    - _ratio(np.array([na.sum()]), np.array([da.sum()]))[0])
        reps = _ratio(nb[idx].sum(axis=1), db[idx].sum(axis=1)) - _ratio(na[idx].sum(axis=1), da[idx].sum(axis=1))
        lo, hi = np.percentile(reps, [2.5, 97.5])
        out[k] = {"estimate": est, "ci_low": float(lo), "ci_high": float(hi)}
    return out


def abstentions(rows: Iterable[Row]) -> dict[str, int]:
    c = Counter((r.stratum, r.state, r.reason, r.outcome) for r in rows
                if r.outcome in ("abstencao_apropriada", "abstencao_desnecessaria"))
    return {"|".join(k): v for k, v in sorted(c.items())}


def strata_counts(rows: Iterable[Row]) -> dict[str, int]:
    return dict(sorted(Counter(r.stratum for r in rows).items()))


# ---------------------------------------------------------------------- the analysis


def _component(c: h2.Component) -> dict:
    return {"estimate": c.estimate, "ci": list(c.ci), "pvalue": c.pvalue, "n_groups": c.n_groups, "branch": c.branch}


def _test(gs: Sequence[GroupStats], *, B: int, seed: int, resampling: str = "A") -> dict:
    """The H2 test and its descriptive companions: the per-group indicator of the brief (any FA among all the null
    units of the group, next to the per-unit one of D-H2.7) with the exact group-level upper bound of S§13.4."""
    r = h2.h2_test(gs, B=B, seed=seed, resampling=resampling)
    gi = [g for g in gs if g.units]
    k2, k3 = sum(g.fa2 > 0 for g in gi), sum(g.fa3 > 0 for g in gi)
    return {"i": _component(r.i), "ii": _component(r.ii), "loss_groups": r.loss_groups, "p_h2": r.p_h2,
            "fa_l2": sum(g.fa2 for g in gs) / max(1, sum(g.units for g in gs)),
            "fa_l3": sum(g.fa3 for g in gs) / max(1, sum(g.units for g in gs)),
            "cob_l2": sum(g.cs2 for g in gs) / max(1, sum(g.n_qc for g in gs)),
            "cob_l3": sum(g.cs3 for g in gs) / max(1, sum(g.n_qc for g in gs)),
            "units": sum(g.units for g in gs), "units_excluded_falha": sum(g.excluded for g in gs),
            "n_qc": sum(g.n_qc for g in gs),
            "group_indicator": {"groups": len(gi), "fa_l2_groups": k2, "fa_l3_groups": k3,
                                "fa_l2": k2 / len(gi) if gi else 0.0, "fa_l3": k3 / len(gi) if gi else 0.0,
                                "delta": (k2 - k3) / len(gi) if gi else 0.0,
                                "cp_upper_fa_l3": clopper_pearson_upper(k3, len(gi)) if gi else None}}


def compare(sc: Scored, l2: Arm, l3: Arm, *, B: int, seed: int, condition: str = PIPELINE,
            keep: Callable[[Row], bool] = lambda r: True) -> dict:
    """One L2 × L3 comparison: the H2 statistics (procedure (A)), both arms' ratio metrics and their paired
    differences. Secondary unless it is the primary region."""
    rows = [r for r in sc.rows if keep(r)]
    try:
        pairs = h2.pair_rows(rows, l2, l3, condition=condition)
    except ValueError as e:
        return {"error": str(e)}
    if not pairs:
        return {"empty": True}
    a = [p[0] for p in pairs.values()]
    b = [p[1] for p in pairs.values()]
    groups = sorted({r.group for r in a})
    return {"arms": {"l2": dataclasses.asdict(l2), "l3": dataclasses.asdict(l3)}, "condition": condition,
            "pairs": len(pairs),
            "groups": len(groups), "h2": _test(h2.group_stats(pairs), B=B, seed=seed),
            "l2": ratio_table(a, groups, B=B, seed=seed), "l3": ratio_table(b, groups, B=B, seed=seed),
            "l3_minus_l2": paired_ratio_table(a, b, B=B, seed=seed),
            "strata": strata_counts(a), "abstentions_l2": abstentions(a), "abstentions_l3": abstentions(b),
            "excluded_misto": sum(r.stratum == "Q_misto" for r in a)}


def p94(units: Sequence[PolicyUnit]) -> dict:
    """P§9.4, descriptive: per query, the fraction of the unit's references whose c0 state is x1's state."""
    out = {}
    for name, pick in (("Q_c", lambda q: q.qc), ("Q_v_null", lambda q: q.null and q.x1 is not None)):
        fr = [sum(s == q.x1 for s in q.refs) / len(q.refs) for u in units for q in u.queries
              if pick(q) and q.x1 is not None and q.refs]
        out[name] = ({"n": len(fr), "mean": float(np.mean(fr)), "quartiles": [float(x) for x in
                                                                              np.percentile(fr, [25, 50, 75])]}
                     if fr else {"n": 0})
    return out


def cost_table(costs: Sequence[dict]) -> dict[str, dict]:
    by: dict[str, list[dict]] = defaultdict(list)
    for c in costs:
        name = f"{c['condition']}|{c['view']}|b{c['budget']}|{c['method']}" + ("" if c["k"] is None else f"|k{c['k']}")
        by[name].append(c)
    out = {}
    for name, cs in sorted(by.items()):
        nq = sum(c["queries"] for c in cs)
        out[name] = {"executions": len(cs), "queries": nq, "errors": sum(c["error"] for c in cs),
                     "peak_rss_max": max(c["peak_rss"] for c in cs)}
        for f in ("evaluations", "bytes_read", "cpu_seconds", "wall_seconds"):
            tot = sum(c[f] for c in cs)
            out[name] |= {f"{f}_per_contrast": tot / len(cs), f"{f}_per_query": tot / nq if nq else 0.0}
    return out


def reference_money(units: Mapping[tuple[str, str, str], dict], pilot_analysis: Path = PILOT_ANALYSIS) -> dict:
    """Money of the references at the pilot-01 rates: translation + ACM per pipeline realization, ACM per isolated
    one; per profile, for the units of the batch and for the test design (150 texts × 3 references)."""
    ex = json.loads(pilot_analysis.read_text())["summary"]["execution"]

    def per_call(k: str) -> float:
        return ex[k]["usd_actual"] / ex[k]["calls_terminal"]

    rate = {p: per_call(f"full_pipeline|{p}") + per_call(f"translation_isolated|{p}")
            for p in ("commercial", "commercial_t0", "open_weights")} | {ACM_ISOLATED: per_call("acm_isolated|-")}
    refs: Counter = Counter()
    for (_, _, profile), u in units.items():
        refs[profile] += u["k_eff"]
    return {"usd_per_reference": rate, "batch_references": dict(refs),
            "batch_usd": {p: refs[p] * rate[p] for p in sorted(refs)},
            "test_design_usd": {p: 150 * 3 * r for p, r in rate.items()},
            "source": str(pilot_analysis)}


def analyze(sc: Scored, *, B: int = 2000, seed: int = DEFAULT_SEED, theta: int | None = None,
            pilot_analysis: Path = PILOT_ANALYSIS) -> dict:
    """Every number of the batch report. In a dev batch the primary region is MV_θ*@L2-R × MV_θ*@L3-R, R-A, b16,
    pipeline, all profiles (spec §11); a cal batch has the θ sweep instead (h2_calibrate)."""
    spec = sc.spec
    theta = spec.theta if theta is None else theta
    out: dict = {"label": EXPLORATORY, "partition": spec.partition, "batch": spec.name, "preset": spec.preset,
                 "theta": theta, "B": B, "seed": seed, "groups": list(spec.groups),
                 "manifests_sha256": dict(spec.manifests_sha256), "counts": dict(sorted(sc.counts.items())),
                 "consistency": sc.checks.to_json(), "consistency_ok": sc.checks.ok,
                 "costs": cost_table(sc.costs),
                 "view_bytes_mean": {k: float(np.mean(v)) for k, v in sorted(sc.view_bytes.items())},
                 "money": reference_money(sc.units, pilot_analysis),
                 "block_agreement": block_agreement(sc)}
    mvs = [f"mv{t}" for t in h2_matrix.THETAS] if spec.preset == "cal" else [f"mv{theta}"]
    l2_method = "m" if spec.preset == "cal" else f"mv{theta}"
    comps: dict[str, dict] = {}
    for mv in mvs:
        t = int(mv[2:])
        l2, l3 = Arm(l2_method, "L2-R"), Arm(mv, "L3-R")
        comps[f"{mv}|L2-R×L3-R|b16"] = compare(sc, l2, l3, B=B, seed=seed)
        comps[f"{mv}|L2-R×L3-R|b16|acm_isolated"] = compare(sc, l2, l3, B=B, seed=seed, condition=ACM_ISOLATED)
        for p in ("commercial", "commercial_t0", "open_weights"):
            comps[f"{mv}|L2-R×L3-R|b16|{p}"] = compare(sc, l2, l3, B=B, seed=seed,
                                                       keep=lambda r, p=p: r.profile == p)
        units = policy_units(sc, l2)
        offline = [(g.group, g.sums, g.excluded) for g in unit_group_stats(units, t) if any(g.sums) or g.excluded]
        executed = [(g.group, g.sums, g.excluded) for g in h2.group_stats(h2.pair_rows(sc.rows, l2, l3))
                    if any(g.sums) or g.excluded]
        out.setdefault("policy_recomputation", {})[mv] = {"units": len(units), "equal_to_executed": offline == executed}
        out.setdefault("blocks_leave_one_out", {})[mv] = leave_one_block_out(units, t)
        out.setdefault("p94", {})[mv] = p94(units)
    if spec.preset == "dev":
        mv = f"mv{theta}"
        comps[f"{mv}|L2-M×L3-M|b16"] = compare(sc, Arm("m", "L2-M"), Arm(mv, "L3-M"), B=B, seed=seed)
        comps[f"{mv}|L2-R×L3-R|b64"] = compare(sc, Arm("m", "L2-R", budget=64), Arm(mv, "L3-R", budget=64), B=B,
                                               seed=seed)
        with_k = {k: {r.cid for r in sc.rows if r.k == k} for k in h2_matrix.REFLOSS_K}
        sample = set().union(*with_k.values())
        out["refloss"] = {f"k{k}": compare(sc, Arm(mv, "L2-R"), Arm(mv, "L3-R", k=k), B=B, seed=seed,
                                           keep=lambda r, cids=cids: r.cid in cids) for k, cids in with_k.items()}
        out["refloss"]["full"] = compare(sc, Arm(mv, "L2-R"), Arm(mv, "L3-R"), B=B, seed=seed,
                                         keep=lambda r: r.cid in sample)
        out["primary"] = primary(sc, theta, B=B, seed=seed)
    out["comparisons"] = comps
    out["families"] = {f"{r_method}|{view}": {fam: ratio_table(rs, sorted({r.group for r in rs}), B=B, seed=seed)
                                              for fam, rs in _by_family(sc.rows, r_method, view).items()}
                       for r_method, view in sorted({(r.method, r.view) for r in sc.rows if r.budget == 16
                                                     and r.k is None})}
    return out


def _by_family(rows: Iterable[Row], method: str, view: str) -> dict[str, list[Row]]:
    by: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        if r.method == method and r.view == view and r.budget == 16 and r.k is None and r.condition == PIPELINE:
            by[r.family].append(r)
    return dict(sorted(by.items()))


def primary(sc: Scored, theta: int, *, B: int, seed: int) -> dict:
    """The primary region (spec §11), with both resampling procedures and the seed stability of S§13.2."""
    mv = f"mv{theta}"
    l2, l3 = Arm(mv, "L2-R"), Arm(mv, "L3-R")
    units = policy_units(sc, l2)
    gs = unit_group_stats(units, theta, draws=True)
    out = {"region": {"method": mv, "l2": "L2-R", "l3": "L3-R", "capability": "R-A", "budget": 16,
                      "condition": PIPELINE, "profiles": "all"}}
    for proc in h2.RESAMPLING:
        runs = {s: _test(gs, B=B, seed=s, resampling=proc) for s in STABILITY_SEEDS}
        shift = max(max(r[c]["ci"][j] for r in runs.values()) - min(r[c]["ci"][j] for r in runs.values())
                    for c in ("i", "ii") for j in (0, 1))
        res = {"test": runs[seed] if seed in runs else _test(gs, B=B, seed=seed, resampling=proc),
               "stability": {"max_shift": shift, "stable": shift <= 0.005, "seeds": list(STABILITY_SEEDS)}}
        if shift > 0.005:  # S§13.2
            res["test_B10000"] = _test(gs, B=10000, seed=seed, resampling=proc)
        out[proc] = res
    return out


# ---------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="habench.eval.h2_batch")
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--partition", required=True, choices=("dev", "cal"))
    ap.add_argument("--batch", required=True)
    ap.add_argument("--out", type=Path, required=True, help="analysis JSON")
    ap.add_argument("--rows", type=Path, help="scored rows (parquet), outside the repository")
    ap.add_argument("-B", type=int, default=2000)
    a = ap.parse_args(argv)
    sc = score_batch(batch_spec(a.data_dir, a.partition, a.batch))
    res = analyze(sc, B=a.B)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1, sort_keys=True, default=_jsonable) + "\n")
    if a.rows:
        from habench.eval.driver import write_parquet

        write_parquet([{f: getattr(r, f) for f in Row.__dataclass_fields__} for r in sc.rows], a.rows)
    print(json.dumps({"rows": len(sc.rows), "consistency_ok": sc.checks.ok, **dict(sc.counts)}, sort_keys=True))
    return 0 if sc.checks.ok else 1


def _jsonable(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, tuple):
        return list(x)
    raise TypeError(type(x))


if __name__ == "__main__":
    raise SystemExit(main())
