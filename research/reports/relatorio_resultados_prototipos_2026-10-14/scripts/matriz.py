#!/usr/bin/env python3
"""Build matriz_evidencias.csv from fonte/afirmacoes.yaml and dados/valores.json.

A field token "=id.path!fmt" is replaced by the formatted value; the sources of all
referenced values fill the source, location, version and SHA-256 columns.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
REF = re.compile(r"=([a-zA-Z][a-zA-Z0-9_]*(?:\.[^\s!;,)\]]+)*)(?:!([a-z]+\d?))?")
COLUNAS = ["id", "afirmacao", "estudo", "prototipo", "versao", "run_id", "populacao", "unidade", "metrica",
           "condicao", "numerador", "denominador", "valor", "ic", "classificacao", "estado", "fonte",
           "localizacao", "versao_fonte", "sha256", "tipo_fonte", "limitacao", "divergencia", "secao"]
ESTADOS = {"medido", "zero", "não executado", "não localizado", "não aplicável"}


def carregar_montar():
    spec = importlib.util.spec_from_file_location("montar", RAIZ / "scripts" / "montar.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def gerar() -> str:
    """Return the CSV text of the matrix; writes nothing."""
    montar = carregar_montar()
    dados = json.loads((RAIZ / "dados" / "valores.json").read_text())
    valores, fontes = dados["valores"], dados["fontes"]
    afirmacoes = yaml.safe_load((RAIZ / "fonte" / "afirmacoes.yaml").read_text())
    linhas = []
    for a in afirmacoes:
        extra = set(a) - set(COLUNAS)
        if extra:  # an unquoted comma in a YAML flow mapping silently splits a field
            sys.exit(f"{a['id']}: campos inesperados {sorted(extra)}")
        if a["estado"] not in ESTADOS:
            sys.exit(f"{a['id']}: estado inválido {a['estado']!r}")
        refs: list[str] = []

        def troca(m: re.Match) -> str:
            chave = m.group(1).rstrip(".")
            x, padrao = montar.resolver(valores, chave)
            refs.append(chave.split(".")[0])
            return montar.formatar(x, m.group(2) or padrao)

        linha = {k: REF.sub(troca, str(a.get(k, "")).strip()) for k in COLUNAS if k in a}
        ids_fonte = []
        for vid in dict.fromkeys(refs):
            for fid in valores[vid]["fontes"]:
                if fid not in ids_fonte:
                    ids_fonte.append(fid)
        locs = [f"{vid}: {valores[vid]['localizador']}" for vid in dict.fromkeys(refs)]
        linha["fonte"] = " ; ".join(montar.curto(fontes[f].get("caminho", "")) or fontes[f]["descricao"] for f in ids_fonte)
        linha["localizacao"] = " ; ".join(locs)
        linha["versao_fonte"] = " ; ".join(fontes[f]["commit"][:7] if "commit" in fontes[f] else "não rastreado"
                                           for f in ids_fonte)
        linha["sha256"] = " ; ".join(fontes[f].get("sha256", "") for f in ids_fonte)
        linha["tipo_fonte"] = " ; ".join(str(fontes[f]["tipo"]) for f in ids_fonte)
        if not ids_fonte:
            sys.exit(f"{a['id']}: afirmação sem referência a fonte")
        linhas.append({k: linha.get(k, "") for k in COLUNAS})
    fh = io.StringIO()
    w = csv.DictWriter(fh, fieldnames=COLUNAS)
    w.writeheader()
    w.writerows(linhas)
    return fh.getvalue()


def main() -> None:
    texto = gerar()
    with open(RAIZ / "matriz_evidencias.csv", "w", newline="", encoding="utf-8") as fh:
        fh.write(texto)
    print(f"matriz_evidencias.csv: {len(texto.splitlines()) - 1} afirmações")


if __name__ == "__main__":
    main()
