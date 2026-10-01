"""Audit I3: M's dummy rules (`methods.evidence_rules`, through `M._dummies` on the L2-M view) against the reference
certificate (`oracle.dummies.certificate`), query by query and factor by factor, on dev evidence.

M's rules must be a sound subset: every factor M certifies must be certified by the reference (and be a true
dummy on the truth table). M certifying less is allowed (more evaluations); the differences are tallied by factor.
Heavy: `uv run pytest -q -s -m dumps tests/test_methods_dummy_differential.py`.
"""

from __future__ import annotations

import shutil
from collections import Counter

import pytest

from habench.env.broker import BrokerEnv
from habench.methods.m import M, inventory
from habench.oracle import dummies
from habench.oracle.hybrids import Hybrids, all_subsets
from habench.runner.batch import Batch, load_inputs
from habench.scenarios.generate import generate, manifest_groups

SEED = 20260930
GROUPS = 5  # the smoke groups, where the audit measured M > necessity


def _true_dummy(h: Hybrids, key, f: str) -> bool:
    """f never changes the state of `key` over the admissible subsets (ground truth on the hybrid table)."""
    for S in all_subsets(tuple(sorted(h.D))):
        S = frozenset(S)
        if f in S or not h.admissible(S) or not h.admissible(S | {f}):
            continue
        if h.state(S, key) != h.state(S | {f}, key):
            return False
    return True


def differential(tmp_path, n_groups: int = GROUPS):
    ev, hier, texts = load_inputs("dev")
    groups = sorted(manifest_groups("dev"), key=lambda g: g[0])[:n_groups]
    scs = generate("dev", seed=SEED, groups=groups, evidence=ev, hier=hier)
    b = Batch("dev", "differential", ev, hier, texts, data_dir=tmp_path, seed=SEED)
    tally: Counter = Counter()
    less: Counter = Counter()  # (factor kind, reason) where the reference certifies and M does not
    unsound: list = []
    for sc in scs:
        c = sc.contrast
        hyb = Hybrids(c, ev, hier)
        view_dir, side = b.view(c, "L2-M")
        env = BrokerEnv(side, c, ev, hier, view_dir, "R-A", None)
        inv = inventory(env)
        D = tuple(sorted(env.factors()))
        to_member = dict(side.handles)
        m = M()
        for _, key in sc.queries:
            mine = {to_member.get(h, h) for h in m._dummies(inv, D, key)}
            for f in sorted(c.D):
                ref = dummies.certificate(hyb, key, f)
                got = f in mine
                kind = "patch" if f.startswith("patch:") else f
                tally[(kind, got, ref)] += 1
                if got and not ref:
                    unsound.append((c.cid, key, f, _true_dummy(hyb, key, f)))
                elif ref and not got:
                    less[(kind, _why(inv, f, m, key))] += 1
        shutil.rmtree(view_dir)
    return len(scs), tally, less, unsound


def _why(inv, f: str, m: M, key) -> str:
    if inv.evidence is None:
        return "no visible evidence"
    if f.startswith("patch:"):
        return "rule 0 needs byte-identical x0/x1 responses"
    if f in ("ent_thr", "icd_thr"):
        return "a relevant score lies in the closed band [lo, hi]" if m._levels(inv, f) else "levels not visible"
    return "no method-side rule for this factor (reference: semantics rule 2/3)"


@pytest.mark.dumps
def test_m_dummy_rules_are_a_sound_subset_of_the_reference(tmp_path):
    n, tally, less, unsound = differential(tmp_path)
    total = sum(tally.values())
    print(f"\ncontrasts {n}, (query, factor) pairs {total}")
    for (kind, got, ref), k in sorted(tally.items()):
        print(f"  {kind:10s} M={int(got)} ref={int(ref)}: {k}")
    print("M < ref by reason:")
    for (kind, why), k in sorted(less.items(), key=lambda x: -x[1]):
        print(f"  {kind:10s} {k:6d}  {why}")
    print("M certifies, ref rejects:", len(unsound), unsound[:10])
    assert n > 0 and total > 0
    assert not unsound, unsound[:10]
