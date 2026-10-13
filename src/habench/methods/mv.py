"""Method MV: frozen M plus the variability policy θ over reference realizations (docs/campanha/spec_h2.md §8).

Per contrast:
1. **M, unchanged.** `M()` (rigor "strict", the calibrated value of repro/calibration.json) runs on `L2Projection(env)`,
   which hides every artifact of a run other than x0, x1 and "" (the references): M never sees them.
2. **References.** The `final` artifacts of the other runs are the references: re-executions of x0's configuration
   (the L3 view protocol, spec §7).
3. **Policy.** For a query whose x0 and x1 states are available and differ (observed divergence in the pair): `m` is the
   number of references with x1's state, among the `n_val` references whose state is available (an UNAVAILABLE
   reference never counts, and is never read as absence). If `m >= θ`, x0's configuration already produces x1's
   state in independent realizations, and the output is `compativel_com_variabilidade`; otherwise M's output stays.
4. Queries without observed divergence or with an unavailable state keep M's output. Nothing is declared
   deterministic: agreement of the references is never used as proof of determinism.

With no reference artifact (L2 views) MV returns M's outputs unchanged, byte for byte. With references, every changed
query gets the notes `refs`, `reproduz_x1`, `theta` and `m_estado`, plus `referencias_insuficientes` when fewer than θ
references are available (the policy could not fire).

Imported inside the method process: only `habench.methods`, `habench.types` and the standard library.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from habench.methods.base import (
    NOT_VISIBLE,
    ArtifactRef,
    ContrastInfo,
    Env,
    EvalResult,
    Explanation,
    Meter,
    PresenceMap,
    Query,
    Unavailable,
    presence,
    validated,
)
from habench.methods.m import M
from habench.types import AssocKey, OutputState, Presence

BASE_RUNS = frozenset({"x0", "x1", ""})
INSUFFICIENT = "referencias_insuficientes"


class L2Projection:
    """The `Env` of frozen M inside MV: `env` without the artifacts of runs other than x0, x1 and ""."""

    def __init__(self, env: Env) -> None:
        self._env = env

    def contrast(self) -> ContrastInfo:
        return self._env.contrast()

    def artifacts(self) -> Sequence[ArtifactRef]:
        return tuple(a for a in self._env.artifacts() if a.run in BASE_RUNS)

    def read(self, ref: ArtifactRef) -> bytes:
        if ref.run not in BASE_RUNS:
            raise Unavailable(NOT_VISIBLE, ref.ref)
        return self._env.read(ref)

    def config(self, run: str) -> Mapping[str, str]:
        return self._env.config(run)

    def executed_config(self, run: str) -> Mapping[str, str]:
        return self._env.executed_config(run)

    def final(self, run: str) -> Mapping[AssocKey, Presence]:
        return self._env.final(run)

    def factors(self) -> Sequence[str]:
        return self._env.factors()

    def capability(self) -> str:
        return self._env.capability()

    def evaluate(self, apply: frozenset[str]) -> EvalResult:
        return self._env.evaluate(apply)

    def meter(self) -> Meter:
        return self._env.meter()


def reference_finals(env: Env) -> list[PresenceMap]:
    """The finals of the reference runs, in run-label order."""
    refs = sorted((a for a in env.artifacts() if a.kind == "final" and a.run not in BASE_RUNS), key=lambda a: a.run)
    return [PresenceMap.from_json(json.loads(env.read(a))) for a in refs]


@dataclass(frozen=True)
class MV:
    theta: int = 2
    name: str = "mv2"

    def explain(self, env: Env, queries: Sequence[Query]) -> Mapping[str, Explanation]:
        out = dict(M().explain(L2Projection(env), queries))
        finals = reference_finals(env)
        if not finals:
            return out
        f0, f1 = env.final("x0"), env.final("x1")
        for q in queries:
            s0, s1 = presence(f0, q.key), presence(f1, q.key)
            if Presence.UNAVAILABLE in (s0, s1) or s0 == s1:
                continue
            states = [presence(f, q.key) for f in finals]
            n_val = sum(s != Presence.UNAVAILABLE for s in states)
            m = sum(s == s1 for s in states)
            e = out[q.qid]
            notes = (f"refs={n_val}", f"reproduz_x1={m}", f"theta={self.theta}", f"m_estado={e.state.value}")
            if m >= self.theta:
                out[q.qid] = validated(Explanation(q.qid, OutputState.COMPATIVEL_COM_VARIABILIDADE,
                                                   notes=(*e.notes, *notes)))
            else:
                out[q.qid] = replace(e, notes=(*e.notes, *notes, *((INSUFFICIENT,) if n_val < self.theta else ())))
        return out


@dataclass(frozen=True)
class MV1(MV):
    theta: int = 1
    name: str = "mv1"


@dataclass(frozen=True)
class MV2(MV):
    theta: int = 2
    name: str = "mv2"


@dataclass(frozen=True)
class MV3(MV):
    theta: int = 3
    name: str = "mv3"
