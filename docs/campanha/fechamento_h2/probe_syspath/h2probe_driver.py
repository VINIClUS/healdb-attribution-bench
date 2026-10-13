"""PROBE ONLY (H2 closing, D-H2.23): runs `h2probe_method:SysPathProbe` through the real `env.rpc.run_isolated`
on a synthetic view and a synthetic truth root (the toy world of `tests/test_env_rpc.py`), and prints the probe's
notes as JSON. No H2 or Study B data is touched.

Launch it as a module (`python [-P] -m h2probe_driver <scratch> <repo>`) with PYTHONPATH pointing at this directory,
from the cwd under test."""

from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path

from habench.env.broker import BrokerEnv
from habench.env.rpc import run_isolated
from habench.methods.base import Query
from habench.oracle import toy
from habench.oracle.contrast import make_contrast
from habench.pipeline.catalog import V1
from habench.types import SYSTEM_ICD10_WHO, AssocKey
from habench.views.layout import BrokerSide, Entry, Manifest

MED = 900_000_001


def main(scratch: Path, repo: Path) -> int:
    view, truth = scratch / "view", scratch / "truth"
    view.mkdir(parents=True, exist_ok=True)
    truth.mkdir(parents=True, exist_ok=True)
    (view / "a1.bin").write_bytes(b"hello")
    (view / "manifest.json").write_text(Manifest("v1", (Entry("a1", "acm_response", "x0", "00"),)).to_json(),
                                        encoding="utf-8")
    canary = truth / "campaign_views" / "vid.json"
    canary.parent.mkdir(exist_ok=True)
    canary.write_text(secrets.token_hex(8))
    hier = toy.hierarchy()
    c = make_contrast("c", "g", [MED], "who", V1, V1.with_(ent_thr=0.58), check_sealed=False)
    env = BrokerEnv(BrokerSide("v1", "dev", c.cid, "L2-R", ()), c,
                    toy.evidence({MED: toy.response([toy.entity(1, 0.59, [("C61", 0.9)])])}), hier, view, "R-A", None)
    os.environ["H2PROBE_TARGETS"] = os.pathsep.join(str(p) for p in (
        repo / "repro" / "corpus_groups.csv", repo / "docs" / "campanha" / "resultados_h2_devcal.md",
        repo / "src" / "habench" / "eval" / "h2.py", canary))
    os.environ["H2PROBE_STAT"] = str(canary)
    out = run_isolated("h2probe_method:SysPathProbe", env, [Query("q1", AssocKey(MED, SYSTEM_ICD10_WHO, hier.version,
                                                                                    "C61"))],
                       view_dir=view, truth_root=truth, timeout=120)
    notes = list(out.explanations["q1"].notes) if out.error is None else []
    print(json.dumps({"parent_cwd": os.getcwd(), "parent_sys_path0": sys.path[0], "error": out.error,
                      "child_notes": notes}, indent=1))
    return 0 if out.error is None else 1


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))
