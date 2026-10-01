"""Claim registries of TR-01 and TR-02 (research/claims/*.yaml): loading and validation.

The state vocabulary and its evidence/limits invariants are those of the protocol (§6.5): `habench.types.ClaimState`
and `habench.prov.claims.Claim`. On top of them, the registries carry:
- `verificacao`: pacote | workspace | git_doc | relato (who checked: this package, a hashed workspace output, git
  objects of the authorized commits or doc/ files, or only the prose of F1/F2);
- `metodo` (only with rederivado_verificado): python_limpo | replay_historico | script_workspace;
- `alternativas` (only with inferido_compativel): the known alternatives;
- `ledger` / `divergencia`: the id in repro/claims_study_a.yaml; a different state must be explained;
- `formal`: properties of research/formal/properties.yaml. A formal model is never the only basis of a state that
  needs evidence.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from habench.prov.claims import Claim
from habench.types import ClaimState

REPO = Path(__file__).resolve().parents[3]
CLAIMS_DIR = REPO / "research" / "claims"
LEDGER = REPO / "repro" / "claims_study_a.yaml"
REPORTS = {"TR-01": CLAIMS_DIR / "tr01.yaml", "TR-02": CLAIMS_DIR / "tr02.yaml"}

VERIFICACAO = ("pacote", "workspace", "git_doc", "relato")
METODO = ("python_limpo", "replay_historico", "script_workspace")
CLAIM_ID = re.compile(r"^TR[12]-C\d{2}$")
RQ_ID = re.compile(r"^RQ[12]-\d{2}$")
FORMAL_ONLY = re.compile(r"^(ALS|TLA)-[A-Z]+-\d{2}\b")


def load(report: str) -> dict:
    return yaml.safe_load(REPORTS[report].read_text(encoding="utf-8"))


def ledger_states(path: Path = LEDGER) -> dict[str, str]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {e["id"]: e["state"] for section in doc.values() if isinstance(section, list) for e in section}


def problems(doc: dict, ledger: dict[str, str], properties: set[str]) -> list[str]:
    """Every violation of the registry rules in one report (empty when valid)."""
    out = []
    rqs = [q["id"] for q in doc["perguntas"]]
    if len(rqs) != len(set(rqs)) or not all(RQ_ID.match(q) for q in rqs):
        out.append("perguntas: ids repetidos ou malformados")
    ids = [c["id"] for c in doc["claims"]]
    if len(ids) != len(set(ids)):
        out.append("claims: ids repetidos")
    for c in doc["claims"]:
        cid = c["id"]
        if not CLAIM_ID.match(cid) or c.get("rq") not in rqs:
            out.append(f"{cid}: id ou rq inválido")
        try:
            state = ClaimState(c["estado"])
            Claim(cid, c.get("origem", ""), c["afirmacao"], state, tuple(c.get("evidencias", [])),
                  c.get("limites", ""), "")
        except ValueError as e:
            out.append(f"{cid}: {e}")
            continue
        if c.get("verificacao") not in VERIFICACAO:
            out.append(f"{cid}: verificacao inválida")
        if ("metodo" in c) != (state is ClaimState.REDERIVADO_VERIFICADO) or c.get("metodo", METODO[0]) not in METODO:
            out.append(f"{cid}: metodo exigido só (e sempre) com rederivado_verificado")
        if "alternativas" in c and (state is not ClaimState.INFERIDO_COMPATIVEL or not c["alternativas"]):
            out.append(f"{cid}: alternativas só com inferido_compativel")
        if state in {ClaimState.ARMAZENADO, ClaimState.REDERIVADO_VERIFICADO, ClaimState.REFUTADO}:
            if all(FORMAL_ONLY.match(e) for e in c["evidencias"]):
                out.append(f"{cid}: um modelo formal não pode ser a única evidência de {state}")
        for prop in c.get("formal", []):
            if prop not in properties:
                out.append(f"{cid}: propriedade formal desconhecida {prop}")
        if "ledger" in c:
            if c["ledger"] not in ledger:
                out.append(f"{cid}: ledger {c['ledger']} não existe")
            elif ledger[c["ledger"]] != state and not c.get("divergencia", "").strip():
                out.append(f"{cid}: estado {state} difere do ledger ({ledger[c['ledger']]}) sem divergencia")
            elif ledger[c["ledger"]] == state and "divergencia" in c:
                out.append(f"{cid}: divergencia declarada, mas o estado é o do ledger")
        elif "divergencia" in c:
            out.append(f"{cid}: divergencia sem ledger")
    return out
