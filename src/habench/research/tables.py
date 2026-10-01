"""LaTeX tables of TR-01 and TR-02, generated from the registries and the committed JSON: `... generate`.

Inputs: research/claims/*.yaml, research/formal/properties.yaml, research/evidence/*.yaml and
research/generated/{formal-results,evidence-values,rederived-values}.json; habench.views.profiles for the coverage
table. Output: research/generated/tex/*.tex, never edited by hand (the default suite regenerates them in a temporary
directory and compares bytes).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path

import yaml

from habench.research import claims, formal
from habench.views import profiles

REPO = Path(__file__).resolve().parents[3]
RESEARCH = REPO / "research"
GENERATED = RESEARCH / "generated"
TEX_DIR = GENERATED / "tex"
HEADER = "% Gerado por `python -m habench.research generate`. Não editar: a fonte está em research/.\n"

STATE_NAMES = {
    "armazenado": "armazenado", "rederivado_verificado": "rederivado e verificado",
    "inferido_compativel": "inferido, compatível", "refutado": "refutado", "nao_determinado": "não determinado",
}
ROLE_NAMES = {"check": "verificação", "mutant": "mutante", "witness": "testemunha"}
_SPECIAL = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#", "%": r"\%",
            "^": r"\textasciicircum{}", "~": r"\textasciitilde{}", "_": r"\_"}


def _escape(s: str) -> str:
    return "".join(_SPECIAL.get(ch, ch) for ch in s)


def _quotes(s: str) -> str:
    out, opening = [], True
    for ch in s:
        if ch == '"':
            out.append("``" if opening else "''")
            opening = not opening
        else:
            out.append(ch)
    return "".join(out)


def code(s: str) -> str:
    body = _escape(s).replace(r"\_", r"\_\allowbreak{}").replace("/", r"/\allowbreak{}").replace('"', r"\textquotedbl{}")
    return r"\texttt{" + body + "}"


def tex(s: str) -> str:
    """Plain text with `code` spans (as in the YAML registries) to LaTeX; a line may break after "/"."""
    parts = str(s).split("`")
    return "".join(code(p) if i % 2 else _quotes(_escape(p)).replace("/", r"/\allowbreak{}") for i, p in enumerate(parts))


def num(n) -> str:
    """pt-BR number: 274010 -> 274.010; 35.57 -> 35,57."""
    if isinstance(n, str):
        return n
    if isinstance(n, int):
        return f"{n:,}".replace(",", ".")
    whole, _, frac = f"{n}".partition(".")
    return num(int(whole)) + ("," + frac if frac else "")


def longtable(spec: str, head: list[str], rows: Iterable[list[str]], caption: str, label: str,
              size: str = r"\footnotesize") -> str:
    spec = spec.replace("p{", r">{\raggedright\arraybackslash}p{")
    head_line = " & ".join(rf"\textbf{{{h}}}" for h in head) + r" \\"
    body = "\n".join(" & ".join(r) + r" \\" for r in rows)
    return (HEADER + "{" + size + "\n" + rf"\begin{{longtable}}{{{spec}}}" + "\n"
            + rf"\caption{{{caption}}}\label{{{label}}}\\" + "\n\\toprule\n" + head_line + "\n\\midrule\n\\endfirsthead\n"
            + r"\multicolumn{" + str(len(head)) + r"}{l}{\emph{(continuação)}}\\" + "\n\\toprule\n" + head_line
            + "\n\\midrule\n\\endhead\n\\bottomrule\n\\endlastfoot\n" + body + "\n\\end{longtable}\n}\n")


# --- claims ------------------------------------------------------------------------------------------------------

def _claim_rows(doc: dict, states: set[str]) -> list[list[str]]:
    return [[rf"\leavevmode\phantomsection\label{{claim:{c['id']}}}\texttt{{{c['id']}}}", tex(c["afirmacao"]),
             tex(c["origem"]), tex(c["verificacao"].replace("_", " "))]
            for c in doc["claims"] if c["estado"] in states]


def claims_by_state(report: str, group: str, states: set[str], caption: str) -> str:
    doc = claims.load(report)
    rows = _claim_rows(doc, states)
    if not rows:
        return HEADER + r"\emph{Nenhuma afirmação deste relatório tem esse estado.}" + "\n"
    key = report.lower().replace("-", "")
    return longtable(r"p{1.5cm}p{8.3cm}p{2.2cm}p{1.9cm}", ["ID", "Afirmação", "Origem", "Verificação"], rows,
                     caption, f"tab:{key}-{group}")


def claims_matrix(report: str) -> str:
    """Appendix: state, evidence, limits and ledger of every claim (the evidence matrix)."""
    doc = claims.load(report)
    rows = []
    for c in doc["claims"]:
        extra = []
        if c.get("metodo"):
            extra.append("método: " + c["metodo"].replace("_", " "))
        if c.get("ledger"):
            extra.append("ledger: " + c["ledger"])
        if c.get("formal"):
            extra.append("formal: " + ", ".join(rf"\propref{{{p}}}" for p in c["formal"]))
        evid = "; ".join(tex(e) for e in c.get("evidencias", [])) or "—"
        lim = tex(c.get("limites", "")) or "—"
        if c.get("alternativas"):
            lim += r"\par\emph{Alternativas:} " + "; ".join(tex(a) for a in c["alternativas"])
        if c.get("divergencia"):
            lim += r"\par\emph{Divergência com o ledger:} " + tex(c["divergencia"])
        rows.append([rf"\hyperref[claim:{c['id']}]{{\texttt{{{c['id']}}}}}",
                     STATE_NAMES[c["estado"]] + (r"\par " + r"\par ".join(extra) if extra else ""), evid, lim])
    key = report.lower().replace("-", "")
    return longtable(r"p{1.5cm}p{2.6cm}p{5.4cm}p{4.8cm}", ["ID", "Estado", "Evidências", "Limites"], rows,
                     f"Matriz de evidências do {report}: estado, base e limites de cada afirmação.",
                     f"tab:{key}-matriz", size=r"\scriptsize")


def questions(report: str) -> str:
    doc = claims.load(report)
    items = "\n".join(rf"\item[\textbf{{{q['id']}}}]\leavevmode\phantomsection\label{{rq:{q['id']}}} {tex(q['texto'])} \emph{{({tex(q['origem'])})}}"
                      for q in doc["perguntas"])
    return HEADER + r"\begin{description}" + "\n" + items + "\n" + r"\end{description}" + "\n"


# --- formal properties -------------------------------------------------------------------------------------------

def _run_text(run: dict) -> str:
    raw = run["raw"]
    if run["tool"] == "alloy":
        found = raw == "SAT"
        meaning = {("check", True): "contraexemplo", ("check", False): "sem contraexemplo",
                   ("mutant", True): "contraexemplo", ("mutant", False): "sem contraexemplo",
                   ("witness", True): "instância encontrada", ("witness", False): "sem instância"}[(run["role"], found)]
    else:
        violated = raw in {"invariant_violated", "property_violated"}
        meaning = {("check", True): "contraexemplo", ("check", False): "sem violação",
                   ("mutant", True): "contraexemplo", ("mutant", False): "sem violação",
                   ("witness", True): "cenário alcançável", ("witness", False): "cenário inalcançável"}[(run["role"], violated)]
    return meaning


def _scope(run: dict) -> str:
    if run["tool"] == "alloy":
        s = run["scope"]
        extra = ", ".join(s["scopes"])
        return f"{s['overall']} ({extra}); seq {s['maxseq']}; int {s['bitwidth']}"
    return ", ".join(f"{k}={str(v).strip(chr(34))}" for k, v in run["constants"].items())


def properties_table(report: str) -> str:
    rq_prefix = "RQ1-" if report == "TR-01" else "RQ2-"
    doc = json.loads(formal.RESULTS.read_text(encoding="utf-8"))
    results, tools = doc["runs"], doc["tools"]
    names = {"alloy": f"Alloy {tools['alloy']['version']}",
             "tlc": "TLA+ / TLC " + ", ".join(v.split()[0] for v in tools["tla2tools"]["tlc"])}
    rows = []
    for p in formal.load_properties():
        if not any(r.startswith(rq_prefix) for r in p["rq"]):
            continue
        runs = [r for r in results if r["property"] == p["id"]]
        summary = "; ".join(f"{ROLE_NAMES[r['role']]}: {_run_text(r)}" for r in runs)
        tool = names[p["tool"]]
        rqs = ", ".join(rf"\hyperref[rq:{r}]{{{r}}}" if r.startswith(rq_prefix) else r for r in p["rq"])
        rows.append([rf"\leavevmode\phantomsection\label{{prop:{p['id']}}}\texttt{{{p['id']}}}",
                     tex(p["question"]) + rf"\par ({rqs})", tool,
                     tex(p["finding"]) + r"\par\emph{Execuções:} " + summary,
                     code(p["file"]) + r"\par " + str(len(runs)) + " execuções; tabela "
                     + rf"\ref{{tab:{report.lower().replace('-', '')}-execucoes}}"])
    key = report.lower().replace("-", "")
    return longtable(r"p{1.5cm}p{3.2cm}p{1.8cm}p{5.3cm}p{2.6cm}",
                     ["ID", "Questão", "Formalismo", "Resultado", "Evidência"], rows,
                     f"Propriedades formais citadas pelo {report}. Sem contraexemplo significa: nenhum nos escopos "
                     "registrados (tabela de execuções), não uma prova.", f"tab:{key}-propriedades", size=r"\scriptsize")


def runs_table(report: str) -> str:
    rq_prefix = "RQ1-" if report == "TR-01" else "RQ2-"
    ids = {p["id"] for p in formal.load_properties() if any(r.startswith(rq_prefix) for r in p["rq"])}
    rows = []
    for r in json.loads(formal.RESULTS.read_text(encoding="utf-8"))["runs"]:
        if r["property"] not in ids:
            continue
        cmd = r.get("command") or Path(r["config"]).name.removesuffix(".cfg")
        cmd_tex = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", r"\\allowbreak{}", code(cmd))  # break CamelCase names
        states = (f"{num(r['distinct_states'])} distintos" + (f"; traço de {r['trace_states']}" if r.get("trace_states") else "")
                  if r["tool"] == "tlc" else "—")
        rows.append([rf"\hyperref[prop:{r['property']}]{{\texttt{{{r['property']}}}}}", ROLE_NAMES[r["role"]],
                     cmd_tex, tex(_scope(r)), code(r["raw"]) + (r" \checkmark" if r["agrees"] else r" \textbf{(diverge)}"),
                     states])
    key = report.lower().replace("-", "")
    return longtable(r"p{1.6cm}p{1.55cm}p{3.7cm}p{3.2cm}p{2.2cm}p{1.6cm}",
                     ["ID", "Papel", "Comando ou configuração", "Escopo ou constantes", "Resultado bruto", "Estados"],
                     rows, "Execuções do Alloy e do TLC (research/generated/formal-results.json). \\checkmark: igual ao "
                     "esperado em research/formal/properties.yaml.", f"tab:{key}-execucoes", size=r"\scriptsize")


# --- evidence tables ---------------------------------------------------------------------------------------------

def _evidence() -> dict:
    return json.loads((GENERATED / "evidence-values.json").read_text(encoding="utf-8"))["arquivos"]


def _rederived() -> dict:
    return json.loads((GENERATED / "rederived-values.json").read_text(encoding="utf-8"))


def matrix(open_version: bool) -> str:
    rows = _evidence()["matriz.csv"]["valores"]
    out = []
    for r in rows:
        if (r["O0605"] == "excl.") == open_version:
            continue
        name = code(r["tabela"])
        if open_version:
            out.append([name, tex(r["O0605"]), tex(r["V1_20250711"]), tex(r["V2_20260828"]), tex(r["DDL2026_OS"]),
                        tex(r["codigo_2026"]), tex(r["linhas_0605_V1"]), tex(r["linhas_V2"])])
        else:
            out.append([name, tex(r["C0605"]), tex(r["V1_20250711"]), tex(r["V2_20260828"]),
                        tex(r["DDL2026_Complete"]), tex(r["codigo_2026"]), tex(r["linhas_0605_V1"])])
    if open_version:
        return longtable(r"p{4.2cm}p{1.7cm}p{1.9cm}p{2.6cm}p{1.4cm}p{4.6cm}p{1.6cm}p{1.4cm}",
                         ["Tabela", "0605 OpenSource", "V1 (20250711)", "V2 (20260828) vs V1", "DDL 2026 vs 0605",
                          "Código 2026 (\\texttt{src/})", "Linhas 0605 = V1", "Linhas V2"], out,
                         "Matriz das tabelas da versão aberta (F2 §4), gerada de \\texttt{out/matriz.csv}.",
                         "tab:tr01-matriz-aberta", size=r"\scriptsize")
    return longtable(r"p{4.6cm}p{1.8cm}p{1.2cm}p{1.2cm}p{2.6cm}p{2.6cm}p{1.8cm}",
                     ["Tabela", "0605 Complete", "V1", "V2", "DDL Complete 2026 vs 0605", "Código 2026 (\\texttt{src/})",
                      "Linhas 0605"], out,
                     "Matriz das tabelas exclusivas do Complete (F2 §5), gerada de \\texttt{out/matriz.csv}.",
                     "tab:tr01-matriz-complete", size=r"\scriptsize")


def redu_files() -> str:
    files = json.loads((REPO / "repro" / "sources_manifest.json").read_text(encoding="utf-8"))["redu"]["files"]
    rows = [[code(f["name"]), str(f["dataverse_file_id"]), ", ".join(f"V{v}" for v in f["dataset_versions"]),
             num(f["local"]["bytes"]), code(f["md5_stated"][:8] + "…"), r"\checkmark" if f["md5_match"] else r"\textbf{não}"]
            for f in sorted(files, key=lambda f: f["dataverse_file_id"])]
    return longtable(r"p{5.8cm}p{0.9cm}p{1.4cm}p{1.8cm}p{2.1cm}p{1.5cm}",
                     ["Arquivo no REDU", "Id", "Versões", "Bytes", "md5", "md5 confere"], rows,
                     "Arquivos do depósito \\texttt{doi:10.25824/redu/24I1FH} (F2 §2), gerados de "
                     "\\texttt{repro/sources\\_manifest.json}: o md5 publicado pela API e o recalculado sobre o arquivo "
                     "baixado.", "tab:tr01-redu")


def _path(doc: dict, path: str):
    for part in path.split("/"):
        doc = doc[part]
    return doc


def f2_targets() -> str:
    spec = yaml.safe_load((RESEARCH / "evidence" / "f2_targets.yaml").read_text(encoding="utf-8"))["alvos"]
    red = _rederived()
    rows = []
    for t in spec:
        got = _path(red, t["caminho"])
        shown = round(got) if t.get("arredondar") else got
        rows.append([tex(t["grandeza"]), num(t["f2"]), num(got), r"\checkmark" if shown == t["f2"] else r"\textbf{não}"])
    return longtable(r"p{8.4cm}p{1.8cm}p{1.8cm}p{1.4cm}", ["Grandeza (F2 §6)", "F2", "Pacote", "Confere"], rows,
                     "Números de F2 §6 recomputados pelo pacote (\\texttt{research/generated/rederived-values.json}); "
                     "quase todos sem saída registrada no workspace.", "tab:tr01-rederivados")


def _pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f}".replace(".", ",") + r"\%"


def md_overlap() -> str:
    ov = _rederived()["md_sobreposicao"]
    names = {"codigo_bruto": "código bruto", "normalizado_4": "normalizado para 4 caracteres",
             "categoria_3": "categoria (3 caracteres)"}
    rows = [[name, f"{num(ov['niveis'][k]['na_v2'])} de {num(ov['niveis'][k]['pares_v1'])}",
             _pct(ov["niveis"][k]["na_v2"], ov["niveis"][k]["pares_v1"])] for k, name in names.items()]
    return longtable(r"p{6.0cm}p{3.6cm}p{1.6cm}", ["Nível de comparação", "Pares V1 na V2", r"\%"], rows,
                     "Pares (medicamento, código) da md V1 que aparecem na md V2 (F2 §6), recomputados de "
                     "\\texttt{research/generated/rederived-values.json}.", "tab:tr01-md-sobreposicao")


def ext_id_types() -> str:
    by_type = _rederived()["ext_id"]["ext_id"]["por_tipo"]
    rows = []
    for t, v in by_type.items():
        if t == "DRUGBANK_ID":
            continue
        if t == "DRUGBANK":
            rows.append([code("DRUGBANK") + " → " + code("DRUGBANK_ID"), num(v["v1"]), num(by_type["DRUGBANK_ID"]["v2"]),
                         num(v["mantidos_sob_drugbank_id"]) + " (sob o novo código)", "–"])
        else:
            rows.append([code(t), num(v["v1"]), num(v["v2"]), num(v["mantidos"]),
                         num(v.get("mantidos_dt_updated_alterado", 0))])
    return longtable(r"p{4.4cm}p{1.4cm}p{1.4cm}p{3.6cm}p{3.0cm}",
                     ["Tipo", "V1", "V2", "Mantidos da V1", "Mantidos com \\texttt{dt\\_updated} alterado"], rows,
                     "\\texttt{hd\\_active\\_ingredient\\_ext\\_id} por tipo (F2 §6), recomputado de "
                     "\\texttt{research/generated/rederived-values.json}.", "tab:tr01-ext-id")


def nlp_recovery() -> str:
    red = _rederived()["nlp_recuperacao"]
    part = {r["categoria"]: r for r in _evidence()["extend_v2_particao.csv"]["valores"] if r["secao"] == "particao"}
    extend, total = int(part["recuperado"]["pares"]), int(part["total"]["pares"])
    rows = [[code("entity") + " → " + code("entity_icd"), num(red["entity"]["linhas_v1"]),
             f"{num(red['entity']['recuperados'])} ({_pct(red['entity']['recuperados'], red['entity']['pares_v1'])})",
             "pacote"],
            [code("trait") + " → " + code("entity_trait"), num(red["trait"]["linhas_v1"]),
             f"{num(red['trait']['recuperadas'])} ({_pct(red['trait']['recuperadas'], red['trait']['triplas_v1'])})",
             "pacote"],
            [code("extend") + " → " + code("cutoff_audit"), num(total), f"{num(extend)} ({_pct(extend, total)})",
             "workspace"]]
    return longtable(r"p{5.2cm}p{1.8cm}p{3.6cm}p{2.0cm}", ["V1 → V2", "Linhas V1", "Recuperado na V2", "Verificação"],
                     rows, "Conteúdo das tabelas de NLP da V1 que reaparece nas substitutas da V2 (F2 §6).",
                     "tab:tr01-nlp")


def insert_crosscheck() -> str:
    status = {r["table"]: r["data_status"] for r in _evidence()["dados.csv"]["valores"]}
    rows = []
    for t, v in _rederived()["insert_crosscheck"]["tabelas"].items():
        layer = status.get(t, "")
        same = layer.startswith("=") == v["linhas_iguais"]
        rows.append([code(t), tex(layer), "iguais" if v["linhas_iguais"] else "diferentes",
                     r"\checkmark" if same else r"\textbf{não}"])
    return longtable(r"p{5.6cm}p{4.2cm}p{2.2cm}p{1.6cm}",
                     ["Tabela em comum", "Camada de dados (MySQL)", "Linhas \\texttt{INSERT}", "Mesma conclusão"], rows,
                     "Verificação cruzada de F2 §8: as linhas \\texttt{INSERT} dos dumps V1 e V2, comparadas sem MySQL "
                     "nas colunas comuns, contra a classificação da camada de dados (\\texttt{out/dados.csv}).",
                     "tab:tr01-insert", size=r"\scriptsize")


def funnels() -> str:
    rows = []
    for r in _evidence()["extend_funil.csv"]["valores"]:
        seq = "md" if r["sequencia"].startswith("md") else "\\texttt{extend}"
        rows.append([seq, r["passo"], tex(r["condicao"]), tex(r["linhas_do_codigo_405a10c"]),
                     num(int(r["restantes"])), num(int(r["removidos_no_passo"])) if r["removidos_no_passo"].isdigit() else "–"])
    return longtable(r"p{1.1cm}p{1.0cm}p{6.4cm}p{1.6cm}p{1.6cm}p{1.8cm}",
                     ["Funil", "Passo", "Condição", "Linhas do código", "Restam", "Removidos"], rows,
                     "Funis de \\texttt{entity} a md e a \\texttt{extend} na ordem do código de \\texttt{405a10c} "
                     "(F1 §2.3), gerados de \\texttt{out/extend\\_funil.csv}.", "tab:tr02-funis")


PARTITION_LABELS = {
    "recuperado": "Recuperados: o par é o conceito top-1 de alguma entidade no `cutoff_audit`",
    "estrutural": "Estruturais: na V2 só nas posições 2–5, e nunca top-1 na V1",
    "reordenacao": "Reordenados pelo ACM: top-1 na V1, na V2 só nas posições 2–5",
    "fora_top5": "Fora do top-5 da V2",
    "mesma_entidade_outro_codigo": "— a mesma entidade foi detectada na V2, com outros códigos",
    "trecho_dentro_do_texto_v2_sem_entidade": "— o trecho, dentro do texto da V2, não foi extraído como entidade",
    "todos_os_trechos_alem_do_texto_v2": "— o trecho passa do fim do texto da V2",
    "resposta_v2_vazia": "Resposta da V2 vazia",
    "total": "Total",
}


def partition() -> str:
    """F1's rows: the partition of the CSV, with the pairs outside the top-5 split as in its section of offsets mapped
    from the second copy (the one F1 uses)."""
    csv = _evidence()["extend_v2_particao.csv"]["valores"]
    top = {r["categoria"]: r for r in csv if r["secao"] == "particao"}
    split = [r for r in csv if r["secao"] == "fora_top5_offsets_mapeados_da_copia_2"]
    ordered = [top["recuperado"], top["estrutural"], top["reordenacao"], top["fora_top5"], *split,
               top["resposta_v2_vazia"], top["total"]]
    rows = [[tex(PARTITION_LABELS[r["categoria"]]), num(int(r["pares"])), tex(r["pct"].replace(".", ",")),
             num(int(r["medicamentos"])) if r["medicamentos"] else "–"] for r in ordered]
    return longtable(r"p{7.4cm}p{1.6cm}p{1.4cm}p{2.4cm}", ["Categoria", "Pares", r"\%", "Medicamentos"], rows,
                     "Partição dos pares de \\texttt{extend} contra a V2 (F1 §2.6), gerada de "
                     "\\texttt{out/extend\\_v2\\_particao.csv}.", "tab:tr02-particao")


def replay() -> str:
    rows = [[code(r["table"]), num(int(r["rows_healdb"])), num(int(r["rows_v1"])), tex(r["fingerprint_equal"]),
             tex(r["except_healdb_minus_v1"]) + " / " + tex(r["except_v1_minus_healdb"]),
             tex(r["id_range_healdb"] or "–")]
            for r in _evidence()["replay_405a10c.csv"]["valores"]]
    return longtable(r"p{4.4cm}p{1.5cm}p{1.5cm}p{1.8cm}p{2.0cm}p{2.2cm}",
                     ["Tabela", "Replay", "V1", "Impressão digital igual", "EXCEPT (dois sentidos)", "Ids do replay"],
                     rows, "Replay do código de \\texttt{405a10c} contra a V1 (F1 §3.3), gerado de "
                     "\\texttt{out/replay\\_405a10c.csv}.", "tab:tr02-replay")


def backspace() -> str:
    rows = [[tex(r["variante"]), r["fase"], num(int(r["linhas_v2"])), num(int(r["reproduz_exato"])), num(int(r["difere"]))]
            for r in _evidence()["v2_backspace_check.csv"]["valores"]]
    return longtable(r"p{5.4cm}p{1.0cm}p{1.8cm}p{2.4cm}p{1.6cm}",
                     ["Variante do SQL", "Fase", "Linhas V2", "Reproduz exatamente", "Difere"], rows,
                     "Variantes do SQL da V2 executadas no MySQL do replay (F1 §4.6), geradas de "
                     "\\texttt{out/v2\\_backspace\\_check.csv}.", "tab:tr02-backspace")


def hypotheses() -> str:
    hyp = _evidence()["acm_text_v1_resumo.json"]["valores"]["/e_hipoteses/hipoteses"]
    rows = [[code(k), tex(v.get("descricao", "")), num(v["todas_ok"]), num(v["spans_ok"])] for k, v in hyp.items()]
    return longtable(r"p{3.0cm}p{7.2cm}p{1.8cm}p{1.8cm}",
                     ["Hipótese", "Texto candidato", "Respostas com todos os trechos", "Trechos certos"], rows,
                     "Hipóteses sobre o texto enviado ao ACM (F1 §4.3), geradas de "
                     "\\texttt{out/acm\\_text\\_v1\\_resumo.json}; 7.189 respostas com entidades e 235.557 trechos.",
                     "tab:tr02-hipoteses", size=r"\scriptsize")


def _utc(start: str, end: str) -> str:
    d0, t0 = start.rstrip("Z").split("T")
    d1, t1 = end.rstrip("Z").split("T")
    return f"{d0} {t0}–{t1}" if d0 == d1 else f"{d0} {t0} a {d1} {t1}"


def phases() -> str:
    acm = _evidence()["acm_text_v1_resumo.json"]["valores"]
    rows = []
    for version, fases in (("V1", acm["/g_fases/v1"]["fases"]), ("V2", acm["/i_v2/fases_pelo_date"])):
        for f in fases:
            ids = (", ".join(map(str, f["ids"])) if f["ids"]
                   else f"{num(f['id_min'])} a {num(f['id_max'])}" + (", em ordem crescente" if f["ids_em_ordem_crescente_de_horario"] else ""))
            longest = num(f["max_len_candidato"]) + ("" if f["max_len_candidato"] == f["max_len_enviado"]
                                                    else " → " + num(f["max_len_enviado"]))
            rows.append([version, str(f["fase"]), _utc(f["inicio_utc"], f["fim_utc"]), num(f["n"]), ids, longest])
    return longtable(r"p{1.2cm}p{0.8cm}p{3.3cm}p{1.7cm}p{4.4cm}p{2.2cm}",
                     ["Versão", "Fase", "Horário (UTC)", "Respostas", "Ids", "Maior texto"], rows,
                     "Fases das execuções do ACM pelas datas HTTP gravadas nas respostas (F1 §4.5 e §4.6), geradas de "
                     "\\texttt{out/acm\\_text\\_v1\\_resumo.json}. Maior texto: candidato e, se cortado, enviado.",
                     "tab:tr02-fases")


def layers() -> str:
    c = _evidence()["acm_text_v1_resumo.json"]["valores"]["/d_camadas/camadas"]
    spec = [("sem_entidade", "sem entidades", "nada"), ("so_copia1", "trechos só na 1ª cópia", "a duplicação não é testada"),
            ("so_copia2", "trechos só na 2ª cópia", "–"),
            ("ambas", "trechos nas duas cópias", "a duplicação e o comprimento exato de \\texttt{s} ficam fixados"),
            ("fora_das_copias", "trechos fora das duas cópias", "–")]
    rows = [[name, num(c[k]), what] for k, name, what in spec]
    return longtable(r"p{5.0cm}p{1.8cm}p{6.6cm}", ["Situação", "Respostas", "O que fica verificado"], rows,
                     "Camadas de verificabilidade do texto reconstruído (F1 §4.4), geradas de "
                     "\\texttt{out/acm\\_text\\_v1\\_resumo.json}.", "tab:tr02-camadas")


def coverage() -> str:
    spec = yaml.safe_load((RESEARCH / "evidence" / "artifact_kinds.yaml").read_text(encoding="utf-8"))["artefatos"]
    views = ("L1", "L2-R", "L2-M", "N1", "N2")
    rows = [[tex(a["artefato"]), tex(a["na_v1"]), code(a["tipo"]) if a["tipo"] else "—",
             *[r"\checkmark" if a["tipo"] in profiles.kinds(v) else "" for v in views]] for a in spec]
    return longtable(r"p{4.6cm}p{2.6cm}p{2.0cm}" + "c" * len(views),
                     ["Artefato (F1 §5)", "Na V1", "Tipo", *views], rows,
                     "Artefatos de F1 §5 e as vistas controladas do protocolo (§6.2), geradas de "
                     "\\texttt{research/evidence/artifact\\_kinds.yaml} e \\texttt{habench.views.profiles}. L3-R e L3-M "
                     "mostram os mesmos tipos de L2-R e L2-M.", "tab:tr02-cobertura")


def inventory() -> str:
    inv = json.loads((GENERATED / "evidence-values.json").read_text(encoding="utf-8"))["inventario"]
    rows = [[code("scripts/" + n), num(v["bytes"]), code(v["sha256"][:16]), ""] for n, v in inv["scripts"].items()]
    rows += [[code("out/" + n), num(v["bytes"]), code(v["sha256"][:16]),
              ", ".join(code(s) for s in v["nomeado_por"]) or "nenhum script o nomeia"] for n, v in inv["out"].items()]
    return longtable(r"p{5.0cm}p{1.6cm}p{2.6cm}p{5.0cm}", ["Arquivo", "Bytes", "SHA-256 (início)", "Nomeado por"], rows,
                     "Inventário do workspace de reconstrução (scripts e saídas; arquivos \\texttt{prehist*} não são "
                     "lidos). Hashes completos em \\texttt{research/generated/evidence-values.json}.",
                     "tab:inventario", size=r"\scriptsize")


def traceability(report: str) -> str:
    doc = yaml.safe_load((RESEARCH / "migration" / "traceability.yaml").read_text(encoding="utf-8"))
    rows = [[tex(e["secao"]), ", ".join(rf"\ref{{{lab}}}" for lab in e["destino"]), tex(e["mudanca"])]
            for e in doc[report]]
    key = report.lower().replace("-", "")
    return longtable(r"p{4.6cm}p{2.4cm}p{7.6cm}", ["Seção do original", "Seção nova", "Mudança semântica"], rows,
                     f"Matriz de rastreabilidade da migração ({report}): cada seção do original, onde está no "
                     "relatório e o que mudou.", f"tab:{key}-rastreabilidade")


def all_tables() -> dict[str, str]:
    groups = {"confirmadas": {"armazenado", "refutado"}, "reproduzidas": {"rederivado_verificado"},
              "inferidas": {"inferido_compativel"}, "lacunas": {"nao_determinado"}}
    captions = {"confirmadas": "Afirmações observadas em artefatos armazenados, e as refutadas",
                "reproduzidas": "Afirmações rederivadas e verificadas", "inferidas": "Afirmações inferidas, compatíveis com a evidência",
                "lacunas": "Afirmações não determinadas"}
    out = {}
    for report in ("TR-01", "TR-02"):
        key = report.lower().replace("-", "")
        for g, states in groups.items():
            out[f"{key}-afirmacoes-{g}.tex"] = claims_by_state(report, g, states, f"{captions[g]} ({report}).")
        out[f"{key}-matriz-evidencias.tex"] = claims_matrix(report)
        out[f"{key}-perguntas.tex"] = questions(report)
        out[f"{key}-propriedades.tex"] = properties_table(report)
        out[f"{key}-execucoes.tex"] = runs_table(report)
        out[f"{key}-rastreabilidade.tex"] = traceability(report)
    out |= {"tr01-matriz-aberta.tex": matrix(True), "tr01-matriz-complete.tex": matrix(False),
            "tr01-rederivados.tex": f2_targets(), "tr01-redu.tex": redu_files(), "tr01-md-sobreposicao.tex": md_overlap(),
            "tr01-ext-id.tex": ext_id_types(), "tr01-nlp.tex": nlp_recovery(), "tr01-insert.tex": insert_crosscheck(), "tr02-funis.tex": funnels(),
            "tr02-particao.tex": partition(), "tr02-replay.tex": replay(), "tr02-backspace.tex": backspace(),
            "tr02-hipoteses.tex": hypotheses(), "tr02-fases.tex": phases(), "tr02-camadas.tex": layers(), "tr02-cobertura.tex": coverage(), "inventario.tex": inventory()}
    return out


def generate(out_dir: Path = TEX_DIR) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, content in sorted(all_tables().items()):
        path = out_dir / name
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written
