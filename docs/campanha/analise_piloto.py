"""Pilot §9.2 (Study C): variability of each component of a campaign run at levels 1, 2 and 3.

Exploratory (Study C, dev/cal groups only). Reads one run directory (prov.jsonl, raw/, outputs/) and writes only --out.
`habench.campaign compare` already gives levels 1 and 2 per ACM key and the equality and edit distance of the
translations; it has no level 3 and does not link a pipeline call to the text it sent. Here, per unit:
  - ACM isolated (one medication, the same English text, 10 repetitions): distinct responses at levels 1, 2 and 3,
    within each ModelVersion stratum;
  - translation isolated (medication x profile, the same Portuguese prompt): distinct outputs, exact and with
    whitespace collapsed;
  - full pipeline (medication x profile, translation then ACM): distinct translated inputs and distinct responses at
    levels 1, 2 and 3; how often each association is present; whether level-3 changes come with an input change;
  - ACM by input: every ok ACM response grouped by (medication, SHA-256 of the text sent), which tests the ACM on
    identical inputs across both conditions.
Level 3 is HealDB V2's decision on the response (habench.pipeline: preset V2, WHO key space, v2 hierarchy): the set
of present associations, and, stricter, `equal_level3` over their attributes. Units are reported whole and split by
role (6 reference + 4 evaluation realizations); per block, the mean share of the unit's other repetitions that agree
with the block's output (symmetric, so no mode and no tie-breaking towards any repetition).
A unit with no variation in n units bounds the per-unit probability of variation at about 3/n (95%, rule of three).
Failed calls and calls not executed are counted apart and never read as content.

Lives outside the frozen code paths (docs/campanha) on purpose: it was written after the P4 freeze.

usage: uv run --frozen --extra campaign python docs/campanha/analise_piloto.py \
           --run-dir <hab-data>/campaign/pilot-01 [--out FILE]
"""

import argparse
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from dataclasses import astuple
from pathlib import Path

from habench.campaign.compare import level2_canonical
from habench.pipeline.catalog import V2
from habench.pipeline.core import run as run_core
from habench.pipeline.evidence import Evidence
from habench.pipeline.mapping import load_hierarchy

KIND_ACM = "acm.infer_icd10_cm"
KIND_TRANSLATE = "bedrock.converse"
KIND_SKIP = "campaign.call_not_executed"
ROLES = ("reference", "evaluation")
RULE_OF_THREE = 3.0


def uid(record: dict) -> str:
    return record["id"].removeprefix("urn:uuid:")


def load_run(run_dir: Path) -> tuple[list[dict], list[dict]]:
    """Service attempts in file order, each with the SHA-256 of the input it used; and the calls not executed."""
    records = [json.loads(line) for line in open(run_dir / "prov.jsonl", encoding="utf-8")]
    entities = {r["id"]: r for r in records if r.get("record") == "entity"}
    used = {r["subject"]: r["object"] for r in records if r.get("record") == "relation" and r["kind"] == "used"}
    attempts = []
    for r in records:
        if r.get("kind") in (KIND_ACM, KIND_TRANSLATE):
            entity = entities.get(used.get(r["id"]))
            attempts.append({**r, "input_sha256": entity["sha256"] if entity else None})
    return attempts, [r for r in records if r.get("kind") == KIND_SKIP]


class Decider:
    """HealDB V2 decision on one ACM response body: association -> attributes (level 3)."""

    def __init__(self) -> None:
        self.hierarchy = load_hierarchy("v2")
        self.cache: dict[tuple[int, str], tuple[str, dict]] = {}

    def __call__(self, med: int, body: str) -> tuple[str, dict]:
        key = (med, hashlib.sha256(body.encode("utf-8")).hexdigest())
        if key not in self.cache:
            result = run_core(V2, Evidence.from_responses([(med, body)]), self.hierarchy)
            self.cache[key] = (result.status[med], dict(result.attrs))
        return self.cache[key]


def observation(run_dir: Path, a: dict, decide: Decider) -> dict:
    """What one ok attempt produced, reduced to the values compared across repetitions."""
    at = a["attrs"]
    obs = {"call_id": at["call_id"], "role": at["role"], "block": at["block"], "repetition": at["repetition"],
           "input": a["input_sha256"]}
    if a["kind"] == KIND_TRANSLATE:
        text = (run_dir / "outputs" / f"{uid(a)}.txt").read_text(encoding="utf-8")
        return {**obs, "text": text, "normalized": " ".join(text.split())}
    body = (run_dir / "raw" / f"{uid(a)}.body").read_bytes()
    status, attrs = decide(int(at["medication"]), body.decode("utf-8"))
    return {**obs, "model_version": a.get("model_returned"), "l1": hashlib.sha256(body).hexdigest(),
            "l2": level2_canonical(json.loads((run_dir / "raw" / f"{uid(a)}.json").read_text(encoding="utf-8"))),
            "decision_status": status,
            "l3_set": frozenset(attrs), "l3": tuple(sorted((astuple(k), astuple(v)) for k, v in attrs.items()))}


def n_distinct(obs: list[dict], field: str) -> int:
    return len({o[field] for o in obs})


def agreement_by_block(obs: list[dict], field: str) -> dict[int, float]:
    """Block -> share of the unit's other repetitions with the same value (no mode, so no tie-breaking)."""
    counts = Counter(o[field] for o in obs)
    return {o["block"]: (counts[o[field]] - 1) / (len(obs) - 1) for o in obs} if len(obs) > 1 else {}


def presence(obs: list[dict]) -> dict[str, int]:
    """Association -> number of repetitions where it is present (only the unstable ones: 0 < count < n)."""
    counts = Counter(k for o in obs for k in o["l3_set"])
    return {f"{k.system}:{k.code}": c for k, c in sorted(counts.items()) if c < len(obs)}


def union_size(obs: list[dict]) -> int:
    return len(set().union(*(o["l3_set"] for o in obs)))


def by_role(obs: list[dict], fields: tuple[str, ...]) -> dict:
    out = {}
    for role in ROLES:
        part = [o for o in obs if o["role"] == role]
        out[role] = {"n_ok": len(part), **{f"distinct_{f}": n_distinct(part, f) for f in fields}} if part else None
    ref = {o.get("l3_set", o.get("text")) for o in obs if o["role"] == "reference"}
    ev = [o.get("l3_set", o.get("text")) for o in obs if o["role"] == "evaluation"]
    out["evaluation_seen_in_reference"] = sum(v in ref for v in ev) if ev and ref else None
    return out


def acm_unit(obs: list[dict]) -> dict:
    strata = defaultdict(list)
    for o in obs:
        strata[o["model_version"]].append(o)
    return {"n_ok": len(obs), "model_versions": sorted(map(str, strata)),
            "decision_status": sorted({o["decision_status"] for o in obs}),
            **{f"distinct_{f}": n_distinct(obs, f) for f in ("l1", "l2", "l3_set", "l3")},
            "within_version": {str(v): {f"distinct_{f}": n_distinct(s, f) for f in ("l1", "l2", "l3_set", "l3")}
                               for v, s in sorted(strata.items(), key=lambda kv: str(kv[0]))},
            "unstable_associations": presence(obs),
            "roles": by_role(obs, ("l2", "l3_set"))}


def pipeline_unit(obs: list[dict]) -> dict:
    row = acm_unit(obs)
    pairs = [(a, b) for i, a in enumerate(obs) for b in obs[i + 1:]]
    l3_pairs = [(a, b) for a, b in pairs if a["l3_set"] != b["l3_set"]]
    return {**row, "distinct_input": n_distinct(obs, "input"), "associations_union": union_size(obs),
            "pairs": len(pairs), "pairs_l3_differ": len(l3_pairs),
            "pairs_l3_differ_same_input": sum(a["input"] == b["input"] for a, b in l3_pairs),
            "pairs_same_input_l2_differ": sum(a["input"] == b["input"] and a["l2"] != b["l2"] for a, b in pairs)}


def translation_unit(obs: list[dict]) -> dict:
    return {"n_ok": len(obs), "distinct_text": n_distinct(obs, "text"),
            "distinct_normalized": n_distinct(obs, "normalized"), "roles": by_role(obs, ("text",)),
            "chars": sorted({len(o["text"]) for o in obs})}


def stats(values: list[float]) -> dict | None:
    if not values:
        return None
    values = sorted(values)
    return {"n": len(values), "median": statistics.median(values), "p90": values[int(0.9 * (len(values) - 1))],
            "max": values[-1], "sum": sum(values)}


def execution(attempts: list[dict], skipped: list[dict]) -> dict:
    out: dict[str, dict] = {}
    groups = defaultdict(list)
    for a in attempts:
        groups[f'{a["attrs"]["condition"]}|{a["attrs"].get("profile") or "-"}'].append(a)
    for key, group in sorted(groups.items()):
        finals = [a for a in group if a["attrs"].get("terminal") in ("ok", "failed")]
        ok = [a for a in group if a["status"] == "ok"]
        out[key] = {
            "attempts": len(group), "calls_terminal": len(finals),
            "ok": sum(a["attrs"]["terminal"] == "ok" for a in finals),
            "failed": sum(a["attrs"]["terminal"] == "failed" for a in finals),
            "errors": dict(Counter(str((a.get("error") or {}).get("code")) for a in group if a["status"] != "ok")),
            "latency_ms": stats([a["consumption"]["latency_ms"] for a in ok]),
            "usd_actual": sum(a["consumption"].get("usd_actual") or 0.0 for a in group),
            "input_tokens": stats([a["consumption"]["input_tokens"] for a in ok if "input_tokens" in a["consumption"]]),
            "output_tokens": stats([a["consumption"]["output_tokens"] for a in ok
                                    if "output_tokens" in a["consumption"]]),
            "stop_reasons": dict(Counter(a["consumption"]["stop_reason"] for a in ok
                                         if "stop_reason" in a["consumption"])),
            "acm_units": sum(a["consumption"].get("units") or 0 for a in ok),
        }
    out["not_executed"] = dict(Counter(f'{r["attrs"].get("condition")}|{r["attrs"].get("profile") or "-"}'
                                       for r in skipped))
    return out


def varying(rows: list[dict], field: str) -> dict:
    n = len(rows)
    k = sum(r[field] > 1 for r in rows)
    return {"units": n, "varying": k, "upper95_if_none": round(RULE_OF_THREE / n, 4) if n and not k else None}


def block_table(units: dict[str, list[dict]], field: str) -> dict[str, dict[int, float]]:
    out = {}
    for name, unit_obs in units.items():
        per_block = defaultdict(list)
        for obs in unit_obs:
            for block, share in agreement_by_block(obs, field).items():
                per_block[block].append(share)
        out[name] = {b: round(statistics.fmean(v), 4) for b, v in sorted(per_block.items())}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    attempts, skipped = load_run(args.run_dir)
    decide = Decider()
    units: dict[tuple, list[dict]] = defaultdict(list)
    for a in attempts:
        at = a["attrs"]
        if a["status"] == "ok" and at.get("terminal") == "ok":
            units[(at["condition"], int(at["medication"]), at.get("profile"))].append(
                observation(args.run_dir, a, decide))

    acm_rows, tr_rows, pipe_rows = [], [], []
    for (condition, med, profile), obs in sorted(units.items(), key=lambda kv: (kv[0][0], kv[0][1], str(kv[0][2]))):
        obs.sort(key=lambda o: o["repetition"])
        head = {"medication": med, "profile": profile}
        if condition == "acm_isolated":
            acm_rows.append({**head, **acm_unit(obs)})
        elif condition == "translation_isolated":
            tr_rows.append({**head, **translation_unit(obs)})
        elif condition == "full_pipeline":
            pipe_rows.append({**head, **pipeline_unit(obs)})

    by_input = defaultdict(list)
    for (condition, med, _), obs in units.items():
        if condition in ("acm_isolated", "full_pipeline"):
            for o in obs:
                by_input[(med, o["input"])].append(o)
    input_rows = [{"medication": med, "input": sha, "n_ok": len(obs),
                   **{f"distinct_{f}": n_distinct(obs, f) for f in ("l1", "l2", "l3_set", "l3")}}
                  for (med, sha), obs in sorted(by_input.items()) if len(obs) > 1]

    profiles = sorted({r["profile"] for r in tr_rows})
    tr = {p: [r for r in tr_rows if r["profile"] == p] for p in profiles}
    pipe = {p: [r for r in pipe_rows if r["profile"] == p] for p in profiles}
    t0 = {r["medication"]: r["distinct_text"] for r in tr.get("commercial_t0", [])}
    default = {r["medication"]: r["distinct_text"] for r in tr.get("commercial", [])}
    both = sorted(t0.keys() & default.keys())
    summary = {
        "execution": execution(attempts, skipped),
        "acm_isolated": {f: varying(acm_rows, f"distinct_{f}") for f in ("l1", "l2", "l3_set", "l3")}
        | {"model_versions": sorted({v for r in acm_rows for v in r["model_versions"]})},
        "acm_same_input": {"groups": len(input_rows),
                           **{f"groups_varying_{f}": sum(r[f"distinct_{f}"] > 1 for r in input_rows)
                              for f in ("l1", "l2", "l3_set", "l3")}},
        "translation": {p: {"text": varying(rows, "distinct_text"), "normalized": varying(rows, "distinct_normalized"),
                            "distinct_text_mean": statistics.fmean(r["distinct_text"] for r in rows)}
                        for p, rows in tr.items()},
        "temperature_contrast": {"medications": len(both),
                                 "t0_fewer_distinct": sum(t0[m] < default[m] for m in both),
                                 "same_distinct": sum(t0[m] == default[m] for m in both),
                                 "t0_more_distinct": sum(t0[m] > default[m] for m in both)},
        "pipeline": {p: {"input": varying(rows, "distinct_input"), "l2": varying(rows, "distinct_l2"),
                         "l3_set": varying(rows, "distinct_l3_set"), "l3": varying(rows, "distinct_l3"),
                         "pairs": sum(r["pairs"] for r in rows),
                         "pairs_l3_differ": sum(r["pairs_l3_differ"] for r in rows),
                         "pairs_l3_differ_same_input": sum(r["pairs_l3_differ_same_input"] for r in rows),
                         "associations_union": sum(r["associations_union"] for r in rows),
                         "unstable_associations": sum(len(r["unstable_associations"]) for r in rows),
                         "unstable_by_count": dict(sorted(Counter(
                             f'{c}/{r["n_ok"]}' for r in rows for c in r["unstable_associations"].values()).items()))}
                     for p, rows in pipe.items()},
        "agreement_by_block": {
            "translation": block_table({p: [units[("translation_isolated", r["medication"], p)] for r in rows]
                                        for p, rows in tr.items()}, "text"),
            "pipeline_l3": block_table({p: [units[("full_pipeline", r["medication"], p)] for r in rows]
                                        for p, rows in pipe.items()}, "l3_set"),
        },
    }
    doc = {"summary": summary, "acm_isolated": acm_rows, "translation": tr_rows, "pipeline": pipe_rows,
           "acm_by_input": input_rows}
    text = json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=True, default=list)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
