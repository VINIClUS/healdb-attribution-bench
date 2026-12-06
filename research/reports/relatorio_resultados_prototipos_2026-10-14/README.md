# Relatório consolidado de resultados dos protótipos (corte em 2026-10-14)

Pasta gerada numa sessão do Claude Code (modelo Claude Opus 5.5), só por leitura das fontes locais. Os arquivos são novos e não rastreados no
worktree `research-tr`. Nada foi commitado. Nenhuma pessoa revisou o texto até a data de corte.

## Entregáveis

| arquivo | o que é |
|---|---|
| `relatorio_resultados_prototipos.md` | o relatório completo, em Markdown |
| `relatorio_resultados_prototipos.pdf` | o mesmo texto, compilado com `pdflatex -no-shell-escape` |
| `matriz_evidencias.csv` | as afirmações centrais e as fontes de cada uma: versão, localizador, SHA-256, classificação e limitação |
| `manifest.json` | data de corte, repositórios e versões, entradas e saídas com SHA-256, comandos e versões das ferramentas |

## Como os arquivos se ligam

- `fonte/registro.yaml` declara cada fonte e cada valor citado, com o localizador: ponteiro JSON, filtro CSV, ou
  linha mais trecho literal.
- `scripts/extrair.py` lê as fontes e grava `dados/valores.json`. Nas fontes rastreadas, confere se o arquivo no
  disco é igual ao blob do commit declarado.
- `scripts/montar.py` junta `fonte/secoes/*.md` e troca cada marcador `{{id.campo!formato}}` pelo valor extraído.
  Nenhum número de resultado foi digitado à mão.
- `scripts/matriz.py` monta a matriz a partir de `fonte/afirmacoes.yaml`.
- `scripts/figuras.py` desenha as duas figuras com pgfplots, a partir de `dados/valores.json`.
- `scripts/md_para_tex.py` converte o `.md` em `latex/corpo.tex`. O PDF usa `latex/main.tex`, o preâmbulo comum
  `../common/preamble.tex` e `latex/preambulo_local.tex`.
- `scripts/estado.py` tira o retrato do Git. O retrato "antes" (`dados/estado_git_antes.json`) foi tirado uma vez,
  antes de qualquer arquivo ser criado, e depois redigido: caminhos relativos a `~` e linhas de `git status` de
  ThesisBench e HealDB trocadas por SHA-256. O campo `redacao` registra isso.
- `scripts/manifesto.py` grava `manifest.json`; `scripts/verificar.py` grava `dados/verificacao.json`.

## Como regenerar

```sh
make tudo        # valores, .md, figuras, matriz, PDF, retrato "depois", manifesto e verificação
make verificar   # só as verificações
```

Requisitos: `python3` com PyYAML, TeX Live com `pdflatex`, `pdftoppm` e `git`. Os intermediários de LaTeX vão para
`research/build/relatorio_resultados_prototipos_2026-10-14/`, caminho que o `.gitignore` já ignora.

## Limites

- Os alvos só leem as fontes. Nenhum chama serviço externo, roda experimento ou executa scripts do projeto.
- Os alvos `formal` e `research` de `research/Makefile`, que rodam Java, Alloy e TLC, não são usados.
- Ficam de fora, por regra: dados selados, `unseal.json`, `prov.jsonl`, agendas de teste, `hmac.key` e o conteúdo
  dos logs de shard do teste do Estudo B. A lista completa está em `manifest.json`.
- A revisão descrita no §10.6 do relatório foi feita por outro agente de modelo. Não equivale a auditoria dos
  experimentos nem dos commits congelados.
