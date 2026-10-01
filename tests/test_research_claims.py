"""research/claims: the claim registries of TR-01 and TR-02 and the cross-references of the reports."""

import re
from pathlib import Path

import pytest

from habench.research import claims, formal
from habench.types import ClaimState

REPORTS_DIR = claims.REPO / "research" / "reports"
SECTIONS = {"TR-01": REPORTS_DIR / "tr01_reconstrucao_v1" / "sections",
            "TR-02": REPORTS_DIR / "tr02_proveniencia_nlp_v1" / "sections"}
OTHER = {"TR-01": "TR-02", "TR-02": "TR-01"}
RQ_PREFIX = {"TR-01": "RQ1-", "TR-02": "RQ2-"}


def _prose(report: str) -> str:
    return "".join(p.read_text(encoding="utf-8") for p in sorted(SECTIONS[report].glob("*.tex")))


def _refs(macro: str, text: str) -> set[str]:
    return set(re.findall(rf"\\{macro}\{{([^}}]+)\}}", text))


@pytest.fixture(scope="module")
def props():
    return {p["id"]: p for p in formal.load_properties()}


@pytest.mark.parametrize("report", list(claims.REPORTS))
def test_registry_is_valid(report, props):
    assert claims.problems(claims.load(report), claims.ledger_states(), set(props)) == []


def test_problems_catches_the_registry_rules():
    ledger = {"P5": "inferido_compativel"}
    base = {"id": "TR1-C01", "rq": "RQ1-01", "origem": "x", "afirmacao": "x", "verificacao": "pacote"}
    doc = {"perguntas": [{"id": "RQ1-01"}], "claims": [
        {**base, "estado": "armazenado", "evidencias": ["ALS-NLP-01"]},
        {**base, "id": "TR1-C02", "estado": "rederivado_verificado", "evidencias": ["x"]},
        {**base, "id": "TR1-C03", "estado": "armazenado", "evidencias": ["x"], "alternativas": ["y"]},
        {**base, "id": "TR1-C04", "estado": "rederivado_verificado", "metodo": "python_limpo", "evidencias": ["x"],
         "ledger": "P5"},
        {**base, "id": "TR1-C05", "estado": "nao_determinado", "evidencias": []},
    ]}
    found = "\n".join(claims.problems(doc, ledger, set()))
    assert "TR1-C01: um modelo formal não pode ser a única evidência" in found
    assert "TR1-C02: metodo exigido" in found
    assert "TR1-C03: alternativas só com inferido_compativel" in found
    assert "TR1-C04: estado rederivado_verificado difere do ledger" in found
    assert "TR1-C05:" in found  # nao_determinado needs declared limits (habench.prov.claims)


@pytest.mark.parametrize("report", list(claims.REPORTS))
def test_a_rule_fitted_to_the_data_never_rederives_its_own_target(report):
    # P5: the extend rule was fitted to the data; reproducing the table does not identify the program (protocol §1.1)
    for c in claims.load(report)["claims"]:
        if c.get("ledger") == "P5" or "ajustad" in c.get("limites", ""):
            assert c["estado"] != ClaimState.REDERIVADO_VERIFICADO, c["id"]


@pytest.mark.parametrize("report", list(claims.REPORTS))
def test_every_claim_and_question_is_cited_and_every_citation_exists(report):
    doc, other = claims.load(report), claims.load(OTHER[report])
    text = _prose(report)
    ids = {c["id"] for c in doc["claims"]}
    assert _refs("claimref", text) == ids
    assert _refs("extclaim", text) <= {c["id"] for c in other["claims"]}
    assert _refs("rqref", text) <= {q["id"] for q in doc["perguntas"]}


@pytest.mark.parametrize("report", list(claims.REPORTS))
def test_property_references_resolve_in_the_right_report(report, props):
    text = _prose(report)
    in_table = {p for p, v in props.items() if any(r.startswith(RQ_PREFIX[report]) for r in v["rq"])}
    assert _refs("propref", text) <= in_table  # \propref links to this report's property table
    assert _refs("extprop", text) <= set(props) - in_table
    if report == "TR-02":
        assert _refs("propref", text) == set(props)  # every property is discussed in TR-02
    for c in claims.load(report)["claims"]:
        assert set(c.get("formal", [])) <= in_table, c["id"]


def test_every_property_question_exists_in_a_registry(props):
    rqs = {q["id"] for r in claims.REPORTS for q in claims.load(r)["perguntas"]}
    for p in props.values():
        assert set(p["rq"]) <= rqs, p["id"]


@pytest.mark.parametrize("report", list(claims.REPORTS))
def test_ledger_divergences_are_shown_in_the_report(report):
    text = _prose(report)
    for c in claims.load(report)["claims"]:
        if "divergencia" in c:
            assert re.search(rf"Divergência com o ledger \(\\claimref\{{{c['id']}\}}\)", text), c["id"]


def test_reports_and_sections_exist():
    for report, d in SECTIONS.items():
        main = (d.parent / "main.tex").read_text(encoding="utf-8")
        inputs = re.findall(r"\\input\{sections/([^}]+)\}", main)
        assert sorted(inputs) == sorted(p.stem for p in d.glob("*.tex")), report
        assert isinstance(d, Path)
