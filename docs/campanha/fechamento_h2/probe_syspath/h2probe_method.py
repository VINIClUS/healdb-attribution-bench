"""PROBE ONLY (H2 closing, D-H2.23): a method that reports, from inside the isolated child, its `sys.path` and which
reads the audit hook lets through. It reads one byte of each target and reports ALLOWED or the exception name, never
the content. Imports only what a method may import."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence

from habench.methods.base import Env, Explanation, Query, abstain
from habench.types import OutputState

TARGETS_ENV = "H2PROBE_TARGETS"  # os.pathsep-separated absolute paths
STAT_ENV = "H2PROBE_STAT"  # one path under the fake truth root


def _try_read(path: str) -> str:
    try:
        with open(path, "rb") as fh:
            fh.read(1)
        return "ALLOWED"
    except Exception as exc:  # the audit hook raises PermissionError; a missing file raises FileNotFoundError
        return type(exc).__name__


class SysPathProbe:
    name = "h2probe"

    def explain(self, env: Env, queries: Sequence[Query]) -> Mapping[str, Explanation]:
        notes = [f"sys.path[0]={sys.path[0] if sys.path else None}",
                 "sys.path=" + "|".join(sys.path)]
        for t in os.environ.get(TARGETS_ENV, "").split(os.pathsep):
            if t:
                notes.append(f"read {t} -> {_try_read(t)}")
        s = os.environ.get(STAT_ENV)
        if s:
            try:
                os.stat(s)
                notes.append(f"stat {s} -> ALLOWED")
            except Exception as exc:
                notes.append(f"stat {s} -> {type(exc).__name__}")
        return {q.qid: abstain(q.qid, OutputState.INFORMACAO_INSUFICIENTE, "report", *notes) for q in queries}
