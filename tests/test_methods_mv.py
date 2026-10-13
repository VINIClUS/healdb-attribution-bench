"""MV: frozen M plus the variability policy θ (docs/campanha/spec_h2.md §8; EX-H2-12..17)."""

import json
import subprocess
import sys

import pytest

from habench.methods import mv as mv_mod
from habench.methods.base import ArtifactRef, ContrastInfo, Explanation, PresenceMap, Query, Unavailable
from habench.methods.mv import MV1, MV2, MV3, L2Projection
from habench.types import SYSTEM_ICD10_WHO, AssocKey, OutputState, Presence

K_CHG = AssocKey(1, SYSTEM_ICD10_WHO, "hier:x", "E11")  # absent in x0, present in x1
K_SAME = AssocKey(1, SYSTEM_ICD10_WHO, "hier:x", "C61")  # present in both
K_UNAV = AssocKey(2, SYSTEM_ICD10_WHO, "hier:x", "J45")  # medication 2 unavailable in x1


class FakeEnv:
    """Finals of x0/x1 and reference `final` artifacts; nothing else is needed by the policy (M is faked)."""

    def __init__(self, refs: list[PresenceMap]):
        self.f = {"x0": PresenceMap([K_SAME]), "x1": PresenceMap([K_SAME, K_CHG], unavailable=[2])}
        self.arts = [ArtifactRef("ax0", "final", "x0"), ArtifactRef("ax1", "final", "x1"),
                     ArtifactRef("asrc", "source_pt", "")]
        self.blobs = {}
        for i, r in enumerate(refs, 1):
            a = ArtifactRef(f"aref{i}", "final", f"r{i}")
            self.arts.append(a)
            self.blobs[a.ref] = json.dumps(r.to_json()).encode()
        self.reads: list[str] = []

    def contrast(self):
        return ContrastInfo("v", ("x0", "x1"), SYSTEM_ICD10_WHO, 16)

    def artifacts(self):
        return tuple(self.arts)

    def read(self, ref):
        self.reads.append(ref.ref)
        return self.blobs.get(ref.ref, b"{}")

    def final(self, run):
        return self.f[run]


class FakeM:
    """Stands in for frozen M: a fixed verdict per query, recording what it was shown."""

    seen: list = []

    def explain(self, env, queries):
        FakeM.seen.append(tuple(a.run for a in env.artifacts()))
        out = {}
        for q in queries:
            if q.key == K_CHG:
                out[q.qid] = Explanation(q.qid, OutputState.EXPLICACAO_VERIFICADA, ((("ev:1",),),), notes=("m",))
            elif q.key == K_UNAV:
                out[q.qid] = Explanation(q.qid, OutputState.INFORMACAO_INSUFICIENTE, reason="evidencia_oculta")
            else:
                out[q.qid] = Explanation(q.qid, OutputState.AUSENCIA_DE_MUDANCA)
        return out


@pytest.fixture(autouse=True)
def fake_m(monkeypatch):
    FakeM.seen = []
    monkeypatch.setattr(mv_mod, "M", FakeM)


Q = [Query("qc", K_CHG), Query("qs", K_SAME), Query("qu", K_UNAV)]
PRESENT_X1 = PresenceMap([K_SAME, K_CHG])
ABSENT_X1 = PresenceMap([K_SAME])
UNAVAILABLE = PresenceMap([], unavailable=[1])


def test_ex_h2_12_fires_when_m_reaches_theta():
    out = MV2().explain(FakeEnv([PRESENT_X1, PRESENT_X1, ABSENT_X1]), Q)
    e = out["qc"]
    assert e.state == OutputState.COMPATIVEL_COM_VARIABILIDADE and e.families == () and e.certificates == ()
    assert ("refs=3", "reproduz_x1=2", "theta=2", "m_estado=explicacao_verificada") == e.notes[-4:]


def test_ex_h2_13_keeps_m_below_theta():
    e = MV2().explain(FakeEnv([PRESENT_X1, ABSENT_X1, ABSENT_X1]), Q)["qc"]
    assert e.state == OutputState.EXPLICACAO_VERIFICADA and e.families == ((("ev:1",),),)
    assert e.notes == ("m", "refs=3", "reproduz_x1=1", "theta=2", "m_estado=explicacao_verificada")


def test_ex_h2_14_insufficient_references_are_marked():
    e = MV3().explain(FakeEnv([PRESENT_X1, PRESENT_X1]), Q)["qc"]
    assert e.state == OutputState.EXPLICACAO_VERIFICADA
    assert e.notes[-1] == mv_mod.INSUFFICIENT and "refs=2" in e.notes


def test_ex_h2_15_unavailable_reference_never_counts():
    e = MV1().explain(FakeEnv([UNAVAILABLE, ABSENT_X1]), Q)["qc"]
    assert e.state == OutputState.EXPLICACAO_VERIFICADA
    assert "refs=1" in e.notes and "reproduz_x1=0" in e.notes
    e = MV2().explain(FakeEnv([UNAVAILABLE, PRESENT_X1, PRESENT_X1]), Q)["qc"]
    assert e.state == OutputState.COMPATIVEL_COM_VARIABILIDADE and "refs=2" in e.notes


def test_ex_h2_16_no_divergence_or_unavailable_pair_keeps_m():
    out = MV1().explain(FakeEnv([PRESENT_X1, PRESENT_X1, PRESENT_X1]), Q)
    assert out["qs"] == Explanation("qs", OutputState.AUSENCIA_DE_MUDANCA)
    assert out["qu"] == Explanation("qu", OutputState.INFORMACAO_INSUFICIENTE, reason="evidencia_oculta")


def test_ex_h2_17_without_references_mv_is_m():
    env = FakeEnv([])
    assert MV1().explain(env, Q) == FakeM().explain(env, Q)
    assert env.reads == []  # no reference read, no extra cost


def test_m_never_sees_reference_runs():
    MV2().explain(FakeEnv([PRESENT_X1, ABSENT_X1]), Q)
    assert FakeM.seen and all(set(runs) <= {"x0", "x1", ""} for runs in FakeM.seen)


def test_projection_refuses_reference_reads():
    env = FakeEnv([PRESENT_X1])
    proj = L2Projection(env)
    assert {a.run for a in proj.artifacts()} == {"x0", "x1", ""}
    with pytest.raises(Unavailable):
        proj.read(ArtifactRef("aref1", "final", "r1"))


def test_classes_are_addressable_and_thresholds_distinct():
    assert [(c().theta, c().name) for c in (MV1, MV2, MV3)] == [(1, "mv1"), (2, "mv2"), (3, "mv3")]


def test_mv_imports_no_truth_side_package():
    code = ("import sys, habench.methods.mv; "
            "print([m for m in sys.modules if m.startswith(('habench.pipeline','habench.oracle','habench.scenarios',"
            "'habench.campaign','habench.env.broker'))])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "[]"
