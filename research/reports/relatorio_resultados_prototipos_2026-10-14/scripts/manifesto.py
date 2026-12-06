#!/usr/bin/env python3
"""Write manifest.json: cut-off date, repositories and versions, inputs and outputs with SHA-256,
generation commands, tool versions and the scope of the review. Reads only; paths are relative to ~.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
CASA = str(Path.home())
PASTA = "~/code/hab-wt/research-tr/research/reports/relatorio_resultados_prototipos_2026-10-14/"
BUILD = "~/code/hab-wt/research-tr/research/build/relatorio_resultados_prototipos_2026-10-14/"
CONTEXTO = [  # read for definitions and context; no value is extracted from them
    ("~/code/healdb-attribution-bench/docs/SPEC.md", "~/code/healdb-attribution-bench", "definições do Estudo B (SPEC v0.2.1)"),
    ("~/code/hab-wt/h2-close/docs/campanha/spec_h2.md", "~/code/hab-wt/h2-close", "adendo exploratório v0.3-H2"),
    ("~/code/HealDB/readme.md", "~/code/HealDB", "descrição do pipeline do HealDB (§2.1)"),
    ("~/code/healdb-attribution-bench/docs/relatorios/relatorio_prototipo_acm.html", "~/code/healdb-attribution-bench",
     "referências [1]–[3] do §10.7"),
    ("~/code/HealDB/doc/PROVENIENCIA_NLP_V1.md", None, "F1: datas das versões V1 e V2 (§2.1); não rastreado no clone"),
    ("~/code/HealDB/doc/RECONSTRUCAO_V1_MATRIZ.md", None, "F2: V1, V2 e dumps (§2.1); não rastreado no clone"),
]
NAO_LIDOS = [
    "truth/sealed/* e o conteúdo de unseal.json (selagem do teste)",
    "prov.jsonl e agendas com textos do teste (campanhas do Estudo C)",
    "hmac.key",
    "conteúdo dos logs de shard do test-v1 (só os tamanhos em bytes)",
    "repro/split_manifest.csv: só o SHA-256",
    "~/.aws, config.py do HealDB, caminhos prehist_* do workspace e arquivos compactados",
    "linha de execucoes.md com identificadores de caso da AWS",
    "arquivos pessoais ou de terceiros no diretório do ThesisBench (só README.md e pyproject.toml foram lidos)",
]


def disco(caminho: str) -> Path:
    return Path(caminho).expanduser()


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def sem_casa(s: str) -> str:
    return s.replace(CASA + "/", "~/")


def comando(*args: str) -> str:
    r = subprocess.run(list(args), capture_output=True, text=True)
    return sem_casa((r.stdout or r.stderr).strip().splitlines()[0]) if (r.stdout or r.stderr).strip() else ""


def git(repo: str, *args: str) -> str:
    r = subprocess.run(["git", "--no-optional-locks", "-C", str(disco(repo)), *args],
                       capture_output=True, text=True, check=True)
    return r.stdout.strip()


def resumo_git(estado: dict) -> dict:
    return {"capturado": estado["captured_local"],
            "repos": {n: {"caminho": r["path"], "branch": r["branch"], "head": r["head"],
                          "entradas_git_status": r["status_porcelain"], **({"tags": r["tags"]} if "tags" in r else {})}
                      for n, r in estado["repos"].items()}}


def diferencas(antes: dict, depois: dict) -> list[str]:
    out = []
    for nome, a in antes["repos"].items():
        d = depois["repos"][nome]
        for campo in ("head", "branch"):
            if a[campo] != d[campo]:
                out.append(f"{nome}: {campo} {a[campo]} -> {d[campo]}")
        if a.get("tags") != d.get("tags"):
            out.append(f"{nome}: tags mudaram")
        novas = sorted(set(d["status_porcelain"]) - set(a["status_porcelain"]))
        sumidas = sorted(set(a["status_porcelain"]) - set(d["status_porcelain"]))
        out += [f"{nome}: nova entrada {x}" for x in novas] + [f"{nome}: entrada sumiu {x}" for x in sumidas]
    return out


def contexto() -> list[dict]:
    out = []
    for caminho, repo, papel in CONTEXTO:
        p = disco(caminho)
        e = {"caminho": caminho, "papel": papel, "sha256": sha256(p), "bytes": p.stat().st_size}
        if repo:
            rel = str(p.relative_to(disco(repo)))
            head = git(repo, "rev-parse", "HEAD")
            blob = git(repo, "rev-parse", f"HEAD:{rel}")
            if blob != git(repo, "hash-object", str(p)):
                sys.exit(f"{caminho}: difere do blob em HEAD")
            e.update(commit=head, blob=blob)
        out.append(e)
    return out


def saidas() -> list[dict]:
    fora = {"manifest.json", "dados/verificacao.json"}
    out = []
    for p in sorted(RAIZ.rglob("*")):
        rel = str(p.relative_to(RAIZ))
        if p.is_file() and rel not in fora and "__pycache__" not in rel:
            out.append({"arquivo": rel, "sha256": sha256(p), "bytes": p.stat().st_size})
    return out


def main() -> None:
    dados = json.loads((RAIZ / "dados" / "valores.json").read_text())
    fontes, valores = dados["fontes"], dados["valores"]
    usados = json.loads((RAIZ / "dados" / "usados.json").read_text())
    antes = json.loads((RAIZ / "dados" / "estado_git_antes.json").read_text())
    depois = json.loads((RAIZ / "dados" / "estado_git_depois.json").read_text())
    revisao = RAIZ / "fonte" / "revisao.md"
    diretos: dict[str, int] = {}
    for v in valores.values():
        if v.get("fonte"):
            diretos[v["fonte"]] = diretos.get(v["fonte"], 0) + 1
    versoes: dict[str, list[str]] = {}
    for fid, f in fontes.items():
        chave = f"{f['repo']} @ {f['commit']}" if "commit" in f else "não rastreado (HAB_DATA_DIR ou clone do HealDB)"
        versoes.setdefault(chave, []).append(fid)
    ctest = disco(fontes["c_analise"]["caminho"])
    manifesto = {
        "relatorio": "Relatório consolidado de resultados dos protótipos de pesquisa — HealDB / healdb-attribution-bench",
        "data_de_corte": "2026-10-14",
        "gerado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "pasta": PASTA,
        "preparado_por": "sessão do Claude Code com o modelo Claude Opus 5.5 (claude-opus-5-5), segundo a própria sessão",
        "hospedagem": "arquivos novos e não rastreados no worktree research-tr (branch research-tr-v1); nenhum arquivo "
                      "rastreado foi editado; sem commit, push, merge, reset, checkout ou alteração de tags",
        "ultimas_evidencias_primarias": [
            {"o_que": "commit 44b30ed em main", "instante": git("~/code/healdb-attribution-bench", "show", "-s",
                                                                 "--format=%cI", "44b30ed")},
            {"o_que": "<HAB_DATA_DIR>/campaign/ctest-01/analysis_estudo_c.json (mtime)",
             "instante": datetime.fromtimestamp(ctest.stat().st_mtime, timezone.utc).astimezone().isoformat(timespec="seconds")},
        ],
        "estado_git": {"antes": resumo_git(antes), "depois": resumo_git(depois),
                       "diferencas": diferencas(antes, depois),
                       "redacao_do_retrato_antes": antes.get("redacao")},
        "versoes_das_fontes": versoes,
        "entradas": [{"id": fid, **f, "valores_extraidos": diretos.get(fid, 0)} for fid, f in fontes.items()],
        "entradas_de_contexto": contexto(),
        "nao_lidos_por_regra": NAO_LIDOS,
        "valores": {"extraidos": len(valores), "usados_no_md": len(usados) if isinstance(usados, list) else usados,
                    "arquivo": "dados/valores.json"},
        "saidas": saidas(),
        "fora_da_pasta": {"intermediarios_latex": BUILD,
                          "nota": "caminho já ignorado por research-tr/.gitignore (/research/build/)"},
        "nao_cobertos_por_este_manifesto": ["manifest.json", "dados/verificacao.json (escrito depois, por scripts/verificar.py)"],
        "comandos": {
            "tudo": "make -C " + PASTA + " tudo",
            "passos": ["python3 -I -B scripts/extrair.py", "python3 -I -B scripts/montar.py",
                       "python3 -I -B scripts/figuras.py", "python3 -I -B scripts/matriz.py",
                       "python3 -I -B scripts/md_para_tex.py",
                       "pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error -output-directory=<build> "
                       "latex/main.tex (até 4 passagens; TEXINPUTS=latex:../common:figuras; SOURCE_DATE_EPOCH=1792018800; "
                       "FORCE_SOURCE_DATE=1)",
                       "python3 -I -B scripts/estado.py dados/estado_git_depois.json",
                       "python3 -I -B scripts/manifesto.py", "python3 -I -B scripts/verificar.py"],
            "figuras": "pdflatex -no-shell-escape em <build>/figuras e pdftoppm -png -r 150",
            "nao_usados": "alvos formal e research de research/Makefile (Java, Alloy, TLC); nenhum script do projeto foi executado",
        },
        "ferramentas": {"python": sys.version.split()[0], "pyyaml": yaml.__version__,
                        "pdflatex": comando("pdflatex", "--version"), "pdftoppm": comando("pdftoppm", "-v"),
                        "make": comando("make", "--version"), "git": comando("git", "--version"),
                        "preambulo_comum": "research/reports/common/preamble.tex (rastreado em research-tr)"},
        "revisao": revisao.read_text().strip() if revisao.exists() else "não feita",
        "limites": [
            "nenhuma chamada a Bedrock, Comprehend Medical ou outro serviço externo; nenhum gasto",
            "nenhuma coleta, campanha, onda ou reexecução; Estudo B, Q3, (f2) e a sensibilidade do §3.7 não executados",
            "a análise única do Estudo C não foi repetida; nenhum teste, intervalo, bootstrap ou subgrupo novo",
            "conjuntos selados não abertos; nenhuma autorização ou arquivo de abertura criado ou modificado",
            "nenhuma suíte de testes foi executada para este relatório; as contagens citadas são históricas",
            "a revisão por outro agente de modelo não equivale a auditoria dos experimentos nem dos commits congelados",
        ],
    }
    texto = json.dumps(manifesto, ensure_ascii=False, indent=1) + "\n"
    if CASA in texto:
        sys.exit("manifest.json teria um caminho absoluto da pasta pessoal")
    (RAIZ / "manifest.json").write_text(texto)
    print(f"manifest.json: {len(manifesto['entradas'])} entradas, {len(manifesto['saidas'])} saídas, "
          f"{len(manifesto['estado_git']['diferencas'])} diferenças de git")


if __name__ == "__main__":
    main()
