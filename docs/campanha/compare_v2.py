"""Smoke vs V2: each InferICD10CM response of a smoke run against the response HealDB V2 stored for the same text.

Exploratory (Study C). The smoke submits V2's exact `ds_text_submitted`; V2's `ds_api_response`
(snapshots/v2/hd_int_med_disease_api_response.parquet) is the response HealDB stored for it. Compared per medication:
  - the submitted text: schedule input against V2 `ds_text_submitted` (must be equal);
  - level 2: canonical JSON without ResponseMetadata (habench.campaign.compare.level2_canonical). Key order does not
    matter there; the V2 copy went through a MySQL JSON column, which reorders keys;
  - ModelVersion;
  - entity spans (Text, Category, Type, BeginOffset, EndOffset), with the score change of the spans found in both;
  - ICD-10-CM codes: the top concept of each entity, and every listed concept.
Repetitions of a text in the run are compared among themselves by `habench.campaign compare`; here every ok response
is compared with V2 and the counts say whether they agree.

Lives outside the frozen code paths (docs/campanha) on purpose: it was written after the P4 freeze.

usage: uv run --frozen --extra campaign python docs/campanha/compare_v2.py --run-dir <hab-data>/campaign/smoke-02 \
           --schedule <hab-data>/campaign/schedules/smoke.json [--snapshots <hab-data>/snapshots] [--out FILE]
"""

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq

from habench.campaign.compare import level2_canonical

KIND_ACM = "acm.infer_icd10_cm"


def run_responses(run_dir: Path) -> dict[int, list[dict]]:
    """Medication -> parsed responses of the ok ACM attempts, in run order."""
    out: dict[int, list[dict]] = defaultdict(list)
    for line in open(run_dir / "prov.jsonl", encoding="utf-8"):
        d = json.loads(line)
        if d.get("kind") != KIND_ACM or d.get("status") != "ok":
            continue
        raw = run_dir / "raw" / f"{d['id'].removeprefix('urn:uuid:')}.json"
        out[int(d["attrs"]["medication"])].append(json.loads(raw.read_text(encoding="utf-8")))
    return out


def spans(r: dict) -> dict[tuple, float]:
    return {(e["Text"], e["Category"], e["Type"], e["BeginOffset"], e["EndOffset"]): e["Score"]
            for e in r.get("Entities", [])}


def top_codes(r: dict) -> set[str]:
    return {e["ICD10CMConcepts"][0]["Code"] for e in r.get("Entities", []) if e.get("ICD10CMConcepts")}


def all_codes(r: dict) -> set[str]:
    return {c["Code"] for e in r.get("Entities", []) for c in e.get("ICD10CMConcepts", [])}


def jaccard(a: set, b: set) -> float:
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def compare(now: dict, v2: dict) -> dict:
    sn, sv = spans(now), spans(v2)
    shared = sn.keys() & sv.keys()
    tn, tv, an, av = top_codes(now), top_codes(v2), all_codes(now), all_codes(v2)
    return {
        "level2_equal": level2_canonical(now) == level2_canonical(v2),
        "model_version_now": now.get("ModelVersion"), "model_version_v2": v2.get("ModelVersion"),
        "entities_now": len(sn), "entities_v2": len(sv), "spans_equal": sn.keys() == sv.keys(),
        "spans_jaccard": jaccard(set(sn), set(sv)),
        "score_abs_diff_mean": statistics.fmean(abs(sn[k] - sv[k]) for k in shared) if shared else None,
        "top_codes_equal": tn == tv, "top_codes_jaccard": jaccard(tn, tv),
        "top_codes_only_now": sorted(tn - tv), "top_codes_only_v2": sorted(tv - tn),
        "all_codes_equal": an == av, "all_codes_jaccard": jaccard(an, av),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--schedule", type=Path, required=True)
    ap.add_argument("--snapshots", type=Path, default=Path("/home/vinicius/hab-data/snapshots"))
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    responses = run_responses(args.run_dir)
    submitted = {int(c["medication"]): c["input_text"] for c in json.loads(args.schedule.read_text())["calls"]}
    table = pq.read_table(args.snapshots / "v2" / "hd_int_med_disease_api_response.parquet")
    rows = []
    for med in sorted(responses):
        v2_rows = table.filter(pc.equal(table["id_medication"], med)).to_pylist()
        assert len(v2_rows) == 1, f"medication {med}: {len(v2_rows)} V2 rows"
        v2 = v2_rows[0]
        v2_resp = json.loads(v2["ds_api_response"])
        per = [compare(r, v2_resp) for r in responses[med]]
        first = per[0]
        rows.append({"medication": med, "n_ok": len(per), "text_equal_v2": submitted[med] == v2["ds_text_submitted"],
                     "chars": len(submitted[med]),
                     "all_repetitions_same_vs_v2": all(p == first for p in per), **first})

    n = len(rows)
    summary = {
        "medications": n, "ok_responses": sum(r["n_ok"] for r in rows),
        "texts_equal_v2": sum(r["text_equal_v2"] for r in rows),
        "repetitions_agree_vs_v2": sum(r["all_repetitions_same_vs_v2"] for r in rows),
        "level2_equal_v2": sum(r["level2_equal"] for r in rows),
        "model_versions_now": sorted({str(r["model_version_now"]) for r in rows}),
        "model_versions_v2": sorted({str(r["model_version_v2"]) for r in rows}),
        "spans_equal_v2": sum(r["spans_equal"] for r in rows),
        "spans_jaccard_mean": statistics.fmean(r["spans_jaccard"] for r in rows),
        "score_abs_diff_mean": statistics.fmean(r["score_abs_diff_mean"] for r in rows
                                                if r["score_abs_diff_mean"] is not None),
        "top_codes_equal_v2": sum(r["top_codes_equal"] for r in rows),
        "top_codes_jaccard_mean": statistics.fmean(r["top_codes_jaccard"] for r in rows),
        "all_codes_equal_v2": sum(r["all_codes_equal"] for r in rows),
        "all_codes_jaccard_mean": statistics.fmean(r["all_codes_jaccard"] for r in rows),
        "entities_now": sum(r["entities_now"] for r in rows), "entities_v2": sum(r["entities_v2"] for r in rows),
    }
    doc = {"summary": summary, "per_medication": rows}
    text = json.dumps(doc, indent=1, ensure_ascii=False)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
