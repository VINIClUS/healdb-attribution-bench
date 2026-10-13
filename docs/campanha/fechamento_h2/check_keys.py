"""Closing check 6.3, gap 1 (main session, 2026-10-13): D-H2.15 on the dev/cal data.

D-H2.15 (spec §5): the candidate keys of a campaign contrast are those of E_a and of E_b. The Study B rule
(`scenarios.queries.candidate_keys`, frozen core) already holds the keys present in either final; the union adds the
candidate keys of E_b present in neither final.

The units are rebuilt in memory (`load_pilot`, `emulate`, `build_unit`; nothing is written). For every contrast:
- the rebuilt query ids must equal the stored truth (`truth/<p>/contrasts/<cid>.json`);
- with ρ: the key sets of E_a and E_b are computed separately with the frozen `candidate_keys`, the extra keys
  (E_b only) are counted, none may be present in either final of the contrast, the stored sample must be the sample
  of the union, and the sample that E_a's keys alone would give is compared with it (the effect of D-H2.15).

Independence: partial. It reuses the frozen key rule, the hybrid runner and the campaign sampler; what it checks is
that the executed data follow D-H2.15 and how much D-H2.15 changed, not the key rule itself.

Run from the closing worktree: `uv run --frozen --offline python -I docs/campanha/fechamento_h2/check_keys.py --out
<json>`.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from habench.campaign import contrasts as cc
from habench.campaign.realizations import emulate, load_pilot
from habench.oracle.hybrids import Hybrids
from habench.pipeline.mapping import load_hierarchy
from habench.runner.campaign import PILOT_DIR, PILOT_SCHEDULE
from habench.scenarios.queries import candidate_keys, qid_of

H2 = Path("/home/vinicius/hab-data/h2")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    hier = load_hierarchy("v1")
    units = [u for u in load_pilot(PILOT_DIR, PILOT_SCHEDULE) if u.partition in ("cal", "dev")]
    tot: Counter = Counter()
    bad: list[dict] = []
    per_family: Counter = Counter()
    for unit in units:
        build = cc.build_unit(unit, emulate(unit), hier)
        tot["units"] += 1
        tot["units_formed"] += build.formed
        for cs in build.scenarios:
            c = cs.contrast
            tot["contrasts"] += 1
            stored = json.loads((H2 / "truth" / unit.partition / "contrasts" / f"{c.cid}.json").read_text())
            stored_q = {q["qid"] for q in stored["queries"]}
            rebuilt_q = {qid for qid, _ in cs.scenario.queries}
            if stored_q != rebuilt_q:
                bad.append({"cid": c.cid, "problem": "rebuilt queries differ from the stored truth"})
                continue
            rho = build.rho
            if rho is None:
                continue
            tot["contrasts_with_rho"] += 1
            h = Hybrids(c, build.evidence_a, hier)
            ka = set(candidate_keys(h))
            kb = set(candidate_keys(Hybrids(c, h.evidence.patched([rho]), hier)))
            union = sorted(ka | kb)
            if union != cc.campaign_keys(h, rho):
                bad.append({"cid": c.cid, "problem": "campaign_keys is not the union"})
            extra = kb - ka
            present = set(h.run(frozenset()).present) | set(h.run(frozenset(h.D)).present)
            if extra & present:
                bad.append({"cid": c.cid, "problem": "an extra key is present in a final"})
            null = cs.scenario.family == "N"
            s_union = cc.sample_campaign_queries(h, union, cid=c.cid, null=null)
            if {qid for qid, _ in s_union.queries} != stored_q:
                bad.append({"cid": c.cid, "problem": "stored sample is not the sample of the union"})
            s_a = cc.sample_campaign_queries(h, sorted(ka), cid=c.cid, null=null)
            extra_q = {qid_of(c.cid, k) for k in extra}
            sampled_extra = stored_q & extra_q
            changed_extra = {qid_of(c.cid, k) for k in s_union.changed} & extra_q
            tot["candidate_keys_ea"] += len(ka)
            tot["candidate_keys_union"] += len(union)
            tot["extra_keys"] += len(extra)
            tot["contrasts_with_extra_keys"] += bool(extra)
            tot["extra_keys_changed"] += len(changed_extra)
            tot["sampled_queries"] += len(stored_q)
            tot["sampled_extra_queries"] += len(sampled_extra)
            tot["contrasts_whose_sample_differs_without_d_h2_15"] += {q for q, _ in s_a.queries} != stored_q
            per_family[f"{cs.scenario.family}:extra_sampled"] += len(sampled_extra)
    out = {"totals": dict(tot), "per_family": dict(per_family), "problems": bad, "ok": not bad}
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("totals", "ok")}, indent=1))
    print(f"problems: {len(bad)}", bad[:5])
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
