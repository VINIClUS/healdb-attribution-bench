"""Closing check 6.2 (main session, 2026-10-13): what differs between the decisive simulation output
(`repro/analysis/h2_precision_sim.json`, marginal nulls) and the literal-null rerun of the audit's A-1
(`repro/analysis/h2_precision_sim_literal.json`). The lead's response says: only `nulls`, `settings.null_marginal`
and `timing`. This lists every differing leaf path, grouped by its first two keys.

Run from the closing worktree: `python3 -I docs/campanha/fechamento_h2/check_sim_delta.py --out <json>`.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
EXPECTED = ("nulls", "settings.null_marginal", "timing")


def leaves(o, path=()):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from leaves(v, (*path, str(k)))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from leaves(v, (*path, str(i)))
    else:
        yield path, o


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    dec = dict(leaves(json.loads((REPO / "repro/analysis/h2_precision_sim.json").read_text())))
    lit = dict(leaves(json.loads((REPO / "repro/analysis/h2_precision_sim_literal.json").read_text())))
    differ = sorted(p for p in dec.keys() | lit.keys() if dec.get(p, "<absent>") != lit.get(p, "<absent>"))
    groups = Counter(".".join(p[:2]) if p[0] == "settings" else p[0] for p in differ)
    unexpected = sorted(g for g in groups if g not in EXPECTED)
    out = {"leaves": {"decisive": len(dec), "literal": len(lit)}, "differing_leaves": len(differ),
           "by_group": dict(sorted(groups.items())), "unexpected_groups": unexpected,
           "settings_null_marginal": [dec.get(("settings", "null_marginal")), lit.get(("settings", "null_marginal"))],
           "ok": not unexpected}
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
