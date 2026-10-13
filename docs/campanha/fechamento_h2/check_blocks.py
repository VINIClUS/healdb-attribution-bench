"""Closing check 6.3, gap 2 (main session, 2026-10-13): agreement by temporal block.

Spec §12 ("Blocos temporais", diagnostic, not inferential): "Por bloco, a concordância da decisão de nível 3 com as
demais realizações da unidade." The Study C draft pre-registration §5 (f) says "como no piloto"
(`docs/campanha/analise_piloto.py`: per block, the mean share of the unit's other repetitions with the same level-3
decision, the whole association set).

`h2_batch.block_agreement` computes something narrower: per sampled query of the repetition contrasts N(c) and N(a)
in the pipeline condition, the pairwise agreement of the c0 state between E_a and the drawn references. E_b is left
out. This script reports four versions and compares the first one with the stored analyses:
- (a) the code's definition, recomputed from the stored truth JSON only (no habench import for this part);
- (b) the same, with E_b (its c0 state is x1 of N(c); E_b = E_a at level 2 in N(a));
- (c) the spec's letter read with the pilot's statistic: per unit, the whole V1 decision (the set of associations of
  `pipeline.core.run(V1, …)`) of each of the unit's drawn realizations (E_a, E_b and the valid references), and per
  block the mean share of the unit's other realizations with the same set;
- (d) the pilot's own table, as stored (`pilot-01/analysis.json`, `summary.agreement_by_block.pipeline_l3`): HealDB V2,
  every available realization of the unit (6 references and 4 evaluations), dev and cal pooled, by profile. Read, not
  recomputed (`tests/test_campaign_pilot_h2.py` and the pilot's `compare.json` cover that analysis).

Run from the closing worktree: `uv run --frozen --offline python -I docs/campanha/fechamento_h2/check_blocks.py
--out <json>`. Reads the H2 truth and `pilot-01`; writes only --out.
"""

import argparse
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

H2 = Path("/home/vinicius/hab-data/h2")
REPO = Path(__file__).resolve().parents[3]
N_SUBFAMILIES = ("c_campaign_repetition", "a_empty_D")
PIPELINE = "full_pipeline"
PILOT_ANALYSIS = Path("/home/vinicius/hab-data/campaign/pilot-01/analysis.json")


def from_truth(partition: str) -> dict:
    root = H2 / "truth" / partition
    blocks: dict[str, int] = {}
    for p in sorted((root / "units").glob("*.json")):
        u = json.loads(p.read_text())
        for call_id, _status, block in (*u["draw"]["references"], *u["draw"]["pair"]):
            blocks[call_id] = int(block)
    agree = {"a": Counter(), "b": Counter()}
    total = {"a": Counter(), "b": Counter()}
    n_contrasts = 0
    for p in sorted((root / "campaign").glob("*.json")):
        layer = json.loads(p.read_text())
        if layer["unit"]["condition"] != PIPELINE or layer["subfamily"] not in N_SUBFAMILIES:
            continue
        n_contrasts += 1
        truth = json.loads((root / "contrasts" / p.name).read_text())
        states = {q["qid"]: (q["x0"], q["x1"]) for q in truth["queries"]}
        e_a, e_b = layer["unit"]["a"], layer["unit"]["b"]
        for qid in layer["cells"]:
            base = {e_a: states[qid][0], **layer["reference_states"][qid]}
            for v, st in (("a", base), ("b", {**base, e_b: states[qid][1]})):
                for c, s in st.items():
                    others = [s2 for c2, s2 in st.items() if c2 != c]
                    agree[v][blocks[c]] += sum(s == s2 for s2 in others)
                    total[v][blocks[c]] += len(others)
    return {"contrasts": n_contrasts,
            **{v: {str(b): {"agreement": agree[v][b] / total[v][b], "pairs": total[v][b]} for b in sorted(total[v])}
               for v in ("a", "b")}}


def decision_sets(partition: str) -> dict:
    """Version (c): the whole V1 decision of each drawn realization of every formed pipeline unit."""
    from habench.campaign.realizations import emulate, load_pilot
    from habench.pipeline.catalog import V1
    from habench.pipeline.core import run as run_core
    from habench.pipeline.evidence import Evidence
    from habench.pipeline.mapping import load_hierarchy
    from habench.runner.campaign import PILOT_DIR, PILOT_SCHEDULE

    hier = load_hierarchy("v1")
    per_block: dict[int, list[float]] = defaultdict(list)
    per_profile_block: dict[str, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    units = 0
    for unit in load_pilot(PILOT_DIR, PILOT_SCHEDULE):
        if unit.partition != partition or unit.condition != PIPELINE:
            continue
        draw = emulate(unit)
        if not draw.formed:
            continue
        units += 1
        obs = []
        for r in (*draw.pair, *draw.valid_references):
            res = run_core(V1, Evidence.from_responses([(unit.med, r.level2)]), hier)
            obs.append((r.block, frozenset(res.attrs)))
        counts = Counter(s for _, s in obs)
        for block, s in obs:
            share = (counts[s] - 1) / (len(obs) - 1)
            per_block[block].append(share)
            per_profile_block[unit.profile][block].append(share)
    return {"units": units,
            "pooled": {str(b): {"agreement": statistics.fmean(v), "realizations": len(v)}
                       for b, v in sorted(per_block.items())},
            "by_profile": {p: {str(b): round(statistics.fmean(v), 4) for b, v in sorted(d.items())}
                           for p, d in sorted(per_profile_block.items())}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    out: dict = {}
    for partition, batch in (("cal", "h2-cal-v1"), ("dev", "h2-dev-v1")):
        stored = json.loads((REPO / "repro" / "analysis" / "h2_devcal" / f"{batch}.json").read_text())["block_agreement"]
        t = from_truth(partition)
        out[partition] = {"stored": stored, "a_code_definition": t["a"], "b_with_e_b": t["b"],
                          "n_contrasts": t["contrasts"], "a_equals_stored": t["a"] == stored,
                          "c_decision_sets": decision_sets(partition)}
        for v in ("a_code_definition", "b_with_e_b"):
            vals = [x["agreement"] for x in out[partition][v].values()]
            out[partition][f"{v}_range"] = [min(vals), max(vals)]
        vals = [x["agreement"] for x in out[partition]["c_decision_sets"]["pooled"].values()]
        out[partition]["c_decision_sets_range"] = [min(vals), max(vals)]
    pilot = json.loads((PILOT_ANALYSIS).read_text())["summary"]["agreement_by_block"]["pipeline_l3"]
    out["d_pilot_stored"] = {"source": str(PILOT_ANALYSIS), "pipeline_l3": pilot,
                             "range_by_profile": {p: [min(v.values()), max(v.values())] for p, v in pilot.items()}}
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({p: {k: v for k, v in d.items() if k.endswith("range") or k in ("a_equals_stored", "n_contrasts")}
                      for p, d in out.items() if p != "d_pilot_stored"}, indent=1))
    print(json.dumps(out["d_pilot_stored"]["range_by_profile"]))
    return 0 if all(out[p]["a_equals_stored"] for p in ("cal", "dev")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
