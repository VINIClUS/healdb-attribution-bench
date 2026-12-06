#!/usr/bin/env python3
"""Assemble relatorio_resultados_prototipos.md from fonte/secoes/*.md and dados/valores.json.

Placeholders: {{id}}, {{id.field.sub}} and {{id.field!fmt}}; '!' separates the format
because source keys contain '|'. Generated tables: {{tabela:fontes}} and {{tabela:git}}.
Fails if any placeholder is left unresolved.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "relatorio_resultados_prototipos.md"
MARCA = re.compile(r"\{\{([^{}]+?)\}\}")
CASA = str(Path.home())
RAIZES = [  # longest first; source paths are recorded relative to ~
    ("~/code/healdb-attribution-bench/", "<main>/"),
    ("~/code/hab-wt/", "<wt>/"),
    ("~/hab-data/", "<HAB_DATA_DIR>/"),
]


def curto(caminho: str) -> str:
    if caminho.startswith(CASA + "/"):
        caminho = "~" + caminho[len(CASA):]
    for a, b in RAIZES:
        if caminho.startswith(a):
            return b + caminho[len(a):]
    return caminho


def decimal(x: float, casas: int) -> str:
    s = f"{x:,.{casas}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return s.replace("-", "−")


def formatar(v, fmt: str) -> str:
    if isinstance(v, str):  # quoted snippets keep their words; only the source's Markdown ** is dropped
        return v.replace("**", "")
    if isinstance(v, bool):
        return "sim" if v else "não"
    if fmt == "s":
        if isinstance(v, int) or float(v).is_integer():
            fmt = "i"
        else:
            raise ValueError(f"número sem formato explícito: {v!r}")
    if fmt == "i":
        return decimal(round(v), 0)
    m = re.fullmatch(r"(f|p|ic|faixa)(\d)", fmt)
    if not m:
        raise ValueError(f"formato desconhecido: {fmt}")
    tipo, casas = m.group(1), int(m.group(2))
    if tipo == "f":
        return decimal(v, casas)
    if tipo == "p":
        return decimal(100 * v, casas) + "%"
    lo, hi = v
    return f"[{decimal(lo, casas)}; {decimal(hi, casas)}]" if tipo == "ic" else f"{decimal(lo, casas)}–{decimal(hi, casas)}"


def resolver(valores: dict, chave: str):
    vid, *campos = chave.split(".")
    reg = valores[vid]
    x = reg["valor"]
    for c in campos:
        if c == "ic" and isinstance(x, dict):
            x = x.get("ci95") or x.get("ci") or [x["ci_low"], x["ci_high"]]
        else:
            x = x[int(c)] if isinstance(x, list) else x[c]
    return x, reg["fmt"]


def tabela_fontes(dados: dict) -> str:
    linhas = ["| id | tipo | arquivo | versão | SHA-256 (12) |", "|---|---|---|---|---|"]
    for fid, f in sorted(dados["fontes"].items()):
        if "arquivos" in f:
            arq = f"{len(f['arquivos'])} arquivos em `{curto(str(Path(f['arquivos'][0]['caminho']).parent))}/`"
            versao, sha = "não rastreado", "—"
        else:
            arq = f"`{curto(f['caminho'])}`"
            versao = f"`{f['commit'][:7]}` (blob `{f['blob'][:7]}`)" if "commit" in f else "não rastreado"
            sha = f"`{f['sha256'][:12]}`"
        linhas.append(f"| `{fid}` | {f['tipo']} | {arq} | {versao} | {sha} |")
    return "\n".join(linhas)


def tabela_git() -> str:
    antes = json.loads((RAIZ / "dados" / "estado_git_antes.json").read_text())
    linhas = ["| repositório ou worktree | branch | HEAD | estado antes |", "|---|---|---|---|"]
    for nome, r in antes["repos"].items():
        st = r["status_porcelain"]
        estado = "limpo" if not st else f"{len(st)} entradas preexistentes ({', '.join(sorted({x[:2].strip() for x in st}))})"
        linhas.append(f"| {nome} (`{curto(r['path'])}`) | `{r['branch']}` | `{r['head'][:7]}` | {estado} |")
    return "\n".join(linhas)


def tabela_formal(valores: dict) -> str:
    runs = valores["f_lista"]["valor"]
    linhas = ["| propriedade | enunciado (`properties.yaml`) | execuções (papel: n × resultado bruto) |", "|---|---|---|"]
    for p in valores["f_props"]["valor"]:
        cont: dict[tuple[str, str], int] = {}
        for r in runs:
            if r["property"] == p["id"]:
                cont[(r["role"], r["raw"])] = cont.get((r["role"], r["raw"]), 0) + 1
        res = "; ".join(f"{papel}: {n} × {bruto}" for (papel, bruto), n in sorted(cont.items()))
        linhas.append(f"| `{p['id']}` | {p['statement']} | {res} |")
    return "\n".join(linhas)


def montar() -> tuple[str, set[str]]:
    """Return the report text and the ids of the values it uses; writes nothing."""
    dados = json.loads((RAIZ / "dados" / "valores.json").read_text())
    valores = dados["valores"]
    texto = "\n".join(p.read_text().rstrip() + "\n" for p in sorted((RAIZ / "fonte" / "secoes").glob("*.md")))
    usados: set[str] = set()
    erros: list[str] = []

    def troca(m: re.Match) -> str:
        corpo = m.group(1).strip()
        if corpo == "tabela:fontes":
            return tabela_fontes(dados)
        if corpo == "tabela:git":
            return tabela_git()
        if corpo == "revisao":
            rev = RAIZ / "fonte" / "revisao.md"
            return rev.read_text().strip() if rev.exists() else "Pendente: a revisão ainda não foi feita."
        if corpo == "tabela:formal":
            usados.update({"f_props", "f_lista"})
            return tabela_formal(valores)
        chave, _, fmt = corpo.partition("!")
        try:
            x, padrao = resolver(valores, chave)
            usados.add(chave.split(".")[0])
            return formatar(x, fmt or padrao)
        except (KeyError, IndexError, TypeError, ValueError) as e:
            erros.append(f"{corpo}: {e!r}")
            return m.group(0)

    linhas = []
    for linha in texto.splitlines():
        nova = MARCA.sub(troca, linha)
        if linha.lstrip().startswith("|") and "{{" in linha:
            # pipes inside substituted text would split table cells: escape them
            nova = MARCA.sub(lambda m: troca(m).replace("|", "\\|") if not m.group(1).startswith("tabela:") else troca(m), linha)
        linhas.append(nova)
    saida = "\n".join(linhas) + "\n"
    if erros:
        sys.exit("marcadores não resolvidos:\n" + "\n".join(erros))
    return saida, usados


def main() -> None:
    saida, usados = montar()
    SAIDA.write_text(saida)
    (RAIZ / "dados" / "usados.json").write_text(json.dumps(sorted(usados), indent=1) + "\n")
    print(f"{SAIDA.name}: {len(saida.splitlines())} linhas, {len(usados)} valores usados")


if __name__ == "__main__":
    main()
