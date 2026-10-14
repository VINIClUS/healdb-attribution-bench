"""Study C test campaign (`study-c-test-v1`): the analyses of §5 of `docs/campanha/preregistro_estudo_c_teste.md`
on one run directory. Pre-registered and descriptive: no hypothesis is tested (H2 stays out of Study C).

Reuses `analise_piloto.py` (same directory, loaded by path): `load_run`, `observation`, the V2 decider,
`agreement_by_block` and `execution`. Units follow spec_h2 §1: (text, profile) in `translation_isolated` and
`full_pipeline`, (text,) in `acm_isolated`; one text per group. Only attempts with status and terminal `ok` are
realizations. Failed and not-executed calls are counted apart (`execution`) and never read as content or as absence.
A realization whose decision status is `failed` or `missing` is unavailable to the decision statistics and counted
apart; it never becomes an empty set.

- (a) per profile: per text, the share of pairs of pipeline realizations whose V2 sets of present associations
  differ (level 3, §3.4); then the mean over texts;
- (b) ACM isolated, and every ACM response grouped by (text, SHA-256 of the input): texts with variation at levels
  1, 2, 3 (V2 set) and 3 with attributes, overall and within one ModelVersion; exact one-sided 97.5% Clopper–Pearson
  upper bound (P§4.5), with 1 − 0.025^(1/n) when no text varies;
- (c) translation per profile (`habench.campaign.compare.compare_translations`, the pilot's definitions): texts with
  distinct outputs (exact, whitespace collapsed); the mean over texts of the per-text mean of Levenshtein / max(len)
  over all pairs of ok outputs; the median of the per-text medians, in raw characters;
- (d) per text, the distinct outputs of `commercial_t0` against `commercial`: fewer, equal or more;
- (e) against the pilot (`--pilot-run-dir`), on both runs: the per-text pair share; "varied in 5" (the exact mean over
  the C(n, 5) subsamples of a text's realizations); the share of evaluation realizations seen among 3 references
  (the mean over every choice of 3 of the available references: 1 choice in the test, C(6, 3) in the pilot);
- (f1) primary, spec_h2 §12 to the letter: D_r = the set of present associations of
  `pipeline.core.run(V1, Evidence.from_responses([(med, level2_r)]), load_hierarchy("v1"))` (base V1, D-H2.13; the
  content of a realization is its level-2 response, spec_h2 §1); per realization, the share of the unit's other
  available realizations with the same D; A(b) = the mean over the units of the share of their block-b realization,
  by profile, pooled over profiles, and for `acm_isolated`. Units with fewer than 2 available realizations are counted
  apart. The V1 decision on the raw body is also computed, and the responses where it differs are counted;
- (f2) secondary, the current implementation (`h2_batch.block_agreement` at 4d75e6a): it needs an H2 batch on the
  test, which Study C does not run, so it is reported as not executed, never as a number;
- (f3) translation by block: as (f1), with the exact output text, by profile and pooled.

Intervals: group bootstrap over the run's texts (drawn with replacement, every realization of a text kept, the three
profiles together), B = 2000, PCG64(20260930), percentiles 2.5 and 97.5, one index matrix for every statistic. The
blocks cross the texts, so the bootstrap does not absorb block dependence (spec_h2 §12). Shares with no event get only
the Clopper–Pearson bound (no degenerate bootstrap, P§11.3).

usage: uv run --frozen --offline python -I docs/campanha/analise_estudo_c.py --run-dir <run> \
           --pilot-run-dir <hab-data>/campaign/pilot-01 --out <json>
"""

import argparse
import hashlib
import importlib.util
import json
import math
import statistics
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.stats import beta

from habench.campaign.compare import TranslationObservation, compare_translations
from habench.pipeline.catalog import V1
from habench.pipeline.core import run as run_core
from habench.pipeline.evidence import STATUS_FAILED, STATUS_MISSING, Evidence
from habench.pipeline.mapping import load_hierarchy

HERE = Path(__file__).resolve().parent
B_DEFAULT = 2000
SEED = 20260930
ALPHA = 0.025
UNAVAILABLE = (STATUS_FAILED, STATUS_MISSING)
ACM, TRANSLATION, PIPELINE = "acm_isolated", "translation_isolated", "full_pipeline"
# (condition, field, the field holding its decision status or None) of the pair metrics compared with the pilot
HARMONIZED = ((TRANSLATION, "text", None), (PIPELINE, "l3_set", "decision_status"), (PIPELINE, "v1_set", "v1_status"),
              (ACM, "l2", None), (ACM, "l3_set", "decision_status"))
ACM_LEVELS = (("l1", None), ("l2", None), ("l3_set", "decision_status"), ("l3", "decision_status"),
              ("v1_set", "v1_status"))


def _load_pilot_module():
    spec = importlib.util.spec_from_file_location("analise_piloto", HERE / "analise_piloto.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


AP = _load_pilot_module()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class DeciderV1:
    """Base V1 decision (D-H2.13) on one ACM response: (status, frozenset of present associations)."""

    def __init__(self) -> None:
        self.hierarchy = load_hierarchy("v1")
        self.cache: dict[tuple[int, str], tuple[str, frozenset]] = {}

    def __call__(self, med: int, body: str) -> tuple[str, frozenset]:
        key = (med, hashlib.sha256(body.encode("utf-8")).hexdigest())
        if key not in self.cache:
            result = run_core(V1, Evidence.from_responses([(med, body)]), self.hierarchy)
            self.cache[key] = (result.status[med], result.present)
        return self.cache[key]


def load_units(run_dir: Path) -> tuple[dict[tuple, list[dict]], list[dict], list[dict], dict]:
    """Units -> ok realizations in repetition order (V2 fields from `analise_piloto.observation`, plus `v1_status`
    and `v1_set` on the level-2 response); the attempts; the calls not executed; the raw-body check of (f1)."""
    attempts, skipped = AP.load_run(run_dir)
    v2, v1 = AP.Decider(), DeciderV1()
    units: dict[tuple, list[dict]] = defaultdict(list)
    checked = differ = 0
    for a in attempts:
        at = a["attrs"]
        if a["status"] != "ok" or at.get("terminal") != "ok":
            continue
        obs = AP.observation(run_dir, a, v2)
        if a["kind"] == AP.KIND_ACM:
            med = int(at["medication"])
            obs["v1_status"], obs["v1_set"] = v1(med, obs["l2"])
            raw = (run_dir / "raw" / f"{AP.uid(a)}.body").read_bytes().decode("utf-8")
            checked += 1
            differ += v1(med, raw) != (obs["v1_status"], obs["v1_set"])
        units[(at["condition"], int(at["medication"]), at.get("profile"))].append(obs)
    for obs in units.values():
        obs.sort(key=lambda o: o["repetition"])
    return dict(units), attempts, skipped, {"responses": checked, "v1_level2_differs_from_raw_body": differ}


def cp_upper(k: int, n: int, alpha: float = ALPHA) -> float:
    """Exact one-sided (1 − alpha) Clopper–Pearson upper bound for k events in n; 1 − alpha^(1/n) when k = 0."""
    return 1.0 if k >= n else float(beta.ppf(1 - alpha, k + 1, n - k))


class Boot:
    """Group bootstrap over texts: one B × n index matrix drawn once from PCG64(SEED), shared by every statistic."""

    def __init__(self, meds: list[int], b: int) -> None:
        self.meds = sorted(set(meds))
        self.pos = {m: i for i, m in enumerate(self.meds)}
        self.idx = np.random.Generator(np.random.PCG64(SEED)).integers(0, len(self.meds), size=(b, len(self.meds)))

    def mean(self, parts: dict[int, tuple[float, int]], interval: bool = True) -> dict:
        """Σ value / Σ count over the texts: the mean over units (over texts when every count is 1)."""
        s, c = np.zeros(len(self.meds)), np.zeros(len(self.meds))
        for m, (v, k) in parts.items():
            s[self.pos[m]] += v
            c[self.pos[m]] += k
        if not c.sum():
            return {"estimate": None, "units": 0, "texts": 0}
        out = {"estimate": float(s.sum() / c.sum()), "units": int(c.sum()), "texts": int((c > 0).sum())}
        if interval:
            num, den = s[self.idx].sum(axis=1), c[self.idx].sum(axis=1)
            out["ci95"] = [float(x) for x in np.percentile(num[den > 0] / den[den > 0], [2.5, 97.5])]
        return out

    def median(self, values: dict[int, float]) -> dict:
        """The median over texts of one value per text."""
        if not values:
            return {"estimate": None, "texts": 0}
        a = np.full(len(self.meds), np.nan)
        for m, v in values.items():
            a[self.pos[m]] = v
        reps = [float(np.median(row[~np.isnan(row)])) for row in a[self.idx] if (~np.isnan(row)).any()]
        return {"estimate": float(np.median(list(values.values()))), "texts": len(values),
                "ci95": [float(x) for x in np.percentile(reps, [2.5, 97.5])]}


def point(parts: dict[int, tuple[float, int]]) -> dict:
    """Σ value / Σ count, without interval (the pilot side of (e))."""
    n = sum(k for _, k in parts.values())
    return {"estimate": sum(v for v, _ in parts.values()) / n if n else None, "units": n,
            "texts": sum(k > 0 for _, k in parts.values())}


def rate(boot: Boot, flags: dict[int, bool]) -> dict:
    """Texts with the property among the texts with data, the Clopper–Pearson bound, and the bootstrap only if k > 0."""
    n, k = len(flags), sum(flags.values())
    out = {"texts": n, "with": k, "share": k / n if n else None, "cp_upper_97_5": cp_upper(k, n) if n else None}
    if k:
        out["ci95"] = boot.mean({m: (float(v), 1) for m, v in flags.items()})["ci95"]
    return out


def values(obs: list[dict], field: str, status: str | None) -> list:
    return [o[field] for o in obs if status is None or o[status] not in UNAVAILABLE]


def pair_share(vals: list) -> float | None:
    pairs = list(combinations(vals, 2))
    return sum(a != b for a, b in pairs) / len(pairs) if pairs else None


def varied_in(vals: list, k: int = 5) -> float | None:
    """The exact mean, over the C(n, k) subsamples, of 'more than one distinct value'; None if n < k."""
    if len(vals) < k:
        return None
    return 1 - sum(math.comb(c, k) for c in Counter(vals).values()) / math.comb(len(vals), k)


def evaluation_seen(obs: list[dict], field: str, status: str | None, n_refs: int = 3) -> float | None:
    """Share of the evaluation realizations whose value is among n_refs references, averaged over every choice of
    n_refs of the available references; None without evaluations or with fewer references."""
    ok = [o for o in obs if status is None or o[status] not in UNAVAILABLE]
    refs = [o[field] for o in ok if o["role"] == "reference"]
    evs = [o[field] for o in ok if o["role"] == "evaluation"]
    if len(refs) < n_refs or not evs:
        return None
    return statistics.fmean(sum(v in set(ch) for v in evs) / len(evs) for ch in combinations(refs, n_refs))


def block_shares(obs: list[dict], field: str) -> dict | None:
    """Block -> share of the unit's other realizations with the same value; None with fewer than 2 realizations.
    Two realizations of one unit in one block would overwrite each other, so they stop the analysis."""
    blocks = [o["block"] for o in obs]
    if len(set(blocks)) != len(blocks):
        raise ValueError(f"two realizations of one unit in the same block: {blocks}")
    return AP.agreement_by_block(obs, field) if len(obs) > 1 else None


def by_condition(units: dict, condition: str) -> dict:
    """(profile, text) -> realizations of one condition; the profile is "-" in `acm_isolated`."""
    return {(p or "-", m): obs for (c, m, p), obs in units.items() if c == condition}


def section_a(units: dict, boot: Boot, profiles: list[str]) -> dict:
    pipe = by_condition(units, PIPELINE)
    out = {}
    for p in profiles:
        parts = {}
        for (prof, m), obs in pipe.items():
            share = pair_share(values(obs, "l3_set", "decision_status")) if prof == p else None
            if share is not None:
                parts[m] = (share, 1)
        out[p] = boot.mean(parts)
    return out


def section_b(units: dict, boot: Boot) -> dict:
    acm = {m: obs for (_, m), obs in by_condition(units, ACM).items()}
    groups = defaultdict(list)
    for (c, m, _), obs in units.items():
        if c in (ACM, PIPELINE):
            for o in obs:
                groups[(m, o["input"])].append(o)
    same = {k: g for k, g in groups.items() if len(g) > 1}
    out = {"model_versions": sorted({str(o["model_version"]) for obs in acm.values() for o in obs}),
           "acm_isolated": {}, "acm_isolated_within_version": {}, "same_input": {},
           "same_input_groups": len(same), "same_input_texts": len({m for m, _ in same})}
    for field, status in ACM_LEVELS:
        overall, within, flags = {}, {}, {}
        for m, obs in acm.items():
            vals = values(obs, field, status)
            if len(vals) > 1:
                overall[m] = len(set(vals)) > 1
                strata = defaultdict(list)
                for o in obs:
                    if status is None or o[status] not in UNAVAILABLE:
                        strata[str(o["model_version"])].append(o[field])
                within[m] = any(len(set(v)) > 1 for v in strata.values() if len(v) > 1)
        for (m, _), g in same.items():
            vals = values(g, field, status)
            if len(vals) > 1:
                flags[m] = flags.get(m, False) or len(set(vals)) > 1
        out["acm_isolated"][field] = rate(boot, overall)
        out["acm_isolated_within_version"][field] = rate(boot, within)
        out["same_input"][field] = rate(boot, flags)
    return out


def section_c(units: dict, boot: Boot, profiles: list[str]) -> dict:
    tr = by_condition(units, TRANSLATION)
    out = {}
    for p in profiles:
        rows = {}
        for (prof, m), obs in tr.items():
            if prof == p:
                [row] = compare_translations(TranslationObservation(o["call_id"], f"{m}|{p}", o["text"], True)
                                             for o in obs)
                if row.n_ok > 1:
                    rows[m] = row
        out[p] = {"varied_exact": rate(boot, {m: r.n_distinct_exact > 1 for m, r in rows.items()}),
                  "varied_whitespace_collapsed": rate(boot, {m: r.n_distinct_normalized > 1 for m, r in rows.items()}),
                  "normalized_edit_mean": boot.mean({m: (r.norm_edit_mean, 1) for m, r in rows.items()}),
                  "edit_median_of_medians_chars": boot.median({m: float(r.edit_median) for m, r in rows.items()})}
    return out


def section_d(units: dict, boot: Boot) -> dict:
    distinct = {(p, m): len({o["text"] for o in obs}) for (p, m), obs in by_condition(units, TRANSLATION).items()}
    both = sorted(m for p, m in distinct if p == "commercial_t0" and ("commercial", m) in distinct)
    sign = {m: (distinct[("commercial_t0", m)] > distinct[("commercial", m)])
            - (distinct[("commercial_t0", m)] < distinct[("commercial", m)]) for m in both}
    return {"texts": len(both), **{name: boot.mean({m: (float(s == v), 1) for m, s in sign.items()})
                                   for name, v in (("t0_fewer", -1), ("same", 0), ("t0_more", 1))}}


def harmonized(units: dict, boot: Boot | None) -> dict:
    """Per (condition, field) and profile: the mean over texts of the pair share, of 'varied in 5' and of the share of
    evaluations seen among 3 references. Bootstrap intervals when `boot` is given (the test run)."""
    out = {}
    for condition, field, status in HARMONIZED:
        part = by_condition(units, condition)
        per: dict[str, dict] = {}
        for prof in sorted({p for p, _ in part}):
            metrics = {"pair_share": {}, "varied_in_5": {}, "evaluation_seen_in_3_references": {}}
            for (p, m), obs in part.items():
                if p != prof:
                    continue
                vals = values(obs, field, status)
                for name, v in (("pair_share", pair_share(vals)), ("varied_in_5", varied_in(vals)),
                                ("evaluation_seen_in_3_references", evaluation_seen(obs, field, status))):
                    if v is not None:
                        metrics[name][m] = (v, 1)
            per[prof] = {name: boot.mean(parts) if boot else point(parts) for name, parts in metrics.items()}
        out[f"{condition}|{field}"] = per
    return out


def block_section(units: dict, boot: Boot, condition: str, field: str, status: str | None) -> dict:
    """A(b), spec_h2 §12: per block, the mean over units of the share of the unit's other available realizations with
    the same value as its block-b realization; by profile and pooled over profiles, with the range over blocks."""
    per: dict[str, dict[int, dict[int, float]]] = defaultdict(lambda: defaultdict(dict))
    fewer = unavailable = 0
    for (p, m), obs in by_condition(units, condition).items():
        ok = [o for o in obs if status is None or o[status] not in UNAVAILABLE]
        unavailable += len(obs) - len(ok)
        shares = block_shares(ok, field)
        if shares is None:
            fewer += 1
            continue
        for b, share in shares.items():
            per[p][int(b)][m] = share
    blocks = sorted({b for d in per.values() for b in d})
    out = {"units": len(by_condition(units, condition)), "units_fewer_than_2_available": fewer,
           "realizations_decision_unavailable": unavailable, "by_profile": {}, "pooled": {}}
    for p, d in sorted(per.items()):
        out["by_profile"][p] = {str(b): boot.mean({m: (s, 1) for m, s in d[b].items()}) for b in blocks if b in d}
    for b in blocks:
        parts: dict[int, list] = defaultdict(lambda: [0.0, 0])
        for d in per.values():
            for m, s in d.get(b, {}).items():
                parts[m][0] += s
                parts[m][1] += 1
        out["pooled"][str(b)] = boot.mean({m: (v[0], v[1]) for m, v in parts.items()})
    out["by_profile_range"] = {p: [min(x["estimate"] for x in t.values()), max(x["estimate"] for x in t.values())]
                               for p, t in out["by_profile"].items() if t}
    est = [x["estimate"] for x in out["pooled"].values()]
    out["pooled_range"] = [min(est), max(est)] if est else None
    return out


F2_NOT_EXECUTED = {
    "status": "not_executed",
    "reason": "h2_batch.block_agreement needs an H2 batch (contrasts N(c), N(a), eligible queries, c0 states) on the "
              "test; Study C does not run H2 (pre-registration §6), and no H2 test code path exists",
    "dev_cal_context": {"dev": [0.973, 0.991], "cal": [0.985, 0.999],
                        "source": "repro/analysis/h2_devcal at tag h2-exploratory-freeze-v1 (errata E-7)"},
}


def analyze(units: dict, attempts: list[dict], skipped: list[dict], b: int = B_DEFAULT,
            pilot_units: dict | None = None) -> dict:
    meds = sorted({m for (_, m, _) in units})
    boot = Boot(meds, b)
    profiles = sorted({p for (c, _, p) in units if c == TRANSLATION})
    unavailable = Counter(f"{c}|{p or '-'}|{s}" for (c, _, p), obs in units.items() for o in obs
                          for s in ("decision_status", "v1_status") if s in o and o[s] in UNAVAILABLE)
    return {
        "texts": len(meds),
        "execution": AP.execution(attempts, skipped),
        "decision_unavailable": dict(sorted(unavailable.items())),
        "a_pipeline_pairs_differing_v2": section_a(units, boot, profiles),
        "b_acm": section_b(units, boot),
        "c_translation": section_c(units, boot, profiles),
        "d_t0_vs_default": section_d(units, boot),
        "e_harmonized": {"test": harmonized(units, boot),
                         "pilot": harmonized(pilot_units, None) if pilot_units is not None else "not computed"},
        "f1_block_agreement_v1_primary": {"pipeline": block_section(units, boot, PIPELINE, "v1_set", "v1_status"),
                                          "acm_isolated": block_section(units, boot, ACM, "v1_set", "v1_status")},
        "f2_block_agreement_implementation_secondary": F2_NOT_EXECUTED,
        "f3_block_agreement_translation": block_section(units, boot, TRANSLATION, "text", None),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--pilot-run-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--bootstrap", type=int, default=B_DEFAULT)
    args = ap.parse_args()
    units, attempts, skipped, check = load_units(args.run_dir)
    pilot_units, _, _, pilot_check = load_units(args.pilot_run_dir)
    out = {"script_sha256": sha256_file(Path(__file__)), "analise_piloto_sha256": sha256_file(HERE / "analise_piloto.py"),
           "run_dir": str(args.run_dir), "prov_sha256": sha256_file(args.run_dir / "prov.jsonl"),
           "pilot_prov_sha256": sha256_file(args.pilot_run_dir / "prov.jsonl"),
           "bootstrap": {"B": args.bootstrap, "rng": f"PCG64({SEED})", "percentiles": [2.5, 97.5]},
           "f1_raw_body_check": check, "pilot_f1_raw_body_check": pilot_check,
           **analyze(units, attempts, skipped, args.bootstrap, pilot_units)}
    args.out.write_text(json.dumps(out, indent=1, ensure_ascii=False, sort_keys=True, default=list) + "\n",
                        encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("texts", "f1_raw_body_check", "decision_unavailable")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
