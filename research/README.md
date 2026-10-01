# research/ — relatórios técnicos TR-01 e TR-02

Conversão dos levantamentos de 2026-09-29 em relatórios técnicos LaTeX (pt-BR), versionados e reproduzíveis:

| Relatório | Origem | Assunto |
|---|---|---|
| TR-01 (`reports/tr01_reconstrucao_v1/`) | F2, `RECONSTRUCAO_V1_MATRIZ.md` | o que a V1 é, o que a V2 e os dumps preservam dela, que código gera cada tabela |
| TR-02 (`reports/tr02_proveniencia_nlp_v1/`) | F1, `PROVENIENCIA_NLP_V1.md` | proveniência da pipeline NLP da V1: o que é derivável, inferível ou perdido |

A fonte canônica passa a ser o LaTeX, mais os registros e os modelos formais. Os dois Markdown ficam em `sources/` como
arquivo imutável, com hash testado. A correspondência seção a seção está em `migration/traceability.yaml`.

## Estrutura

```
sources/                 F1 e F2 byte a byte + SOURCES.sha256 (não editar)
claims/tr01.yaml tr02.yaml   registro de afirmações (TR1-Cnn, TR2-Cnn) e perguntas de pesquisa (RQ1-nn, RQ2-nn)
evidence/workspace_values.yaml   o que se lê de $HAB_WORKSPACE/out, com o SHA-256 de cada arquivo
evidence/f2_targets.yaml         números de F2 que o pacote recomputa, com o valor de F2
evidence/artifact_kinds.yaml     linhas de F1 §5 e o tipo de artefato de habench.views.profiles
migration/traceability.yaml      título antigo -> \label novo -> mudança semântica
migration/numeros.yaml           exceções da rastreabilidade numérica, cada uma com o motivo
formal/properties.yaml           propriedades ALS-*/TLA-*: questão, enunciado, achado, execuções esperadas
formal/alloy/*.als  formal/tla/*.tla *.cfg   modelos e configurações do TLC
formal/toolchains.lock           Alloy 6.2.0 e tla2tools v1.7.4 com SHA-256 (os jars não são versionados)
reports/common/                  preâmbulo e referências BibTeX comuns
reports/tr0*/main.tex sections/  os relatórios
generated/                       só saídas de comandos, versionadas (ver generated/README.md)
build/  site/generated/          PDFs e HTML (fora do git)
```

O código fica em `src/habench/research/`: `claims`, `evidence`, `rederive`, `formal`, `tables`, `numbers`, `check` e
`site`, todos chamados por `python -m habench.research <comando>`.

## Como gerar

```sh
make -C research research   # toolchain, formal, generate, check, reports, site
make -C research reports    # research/build/tr01/main.pdf e research/build/tr02/main.pdf
make -C research site       # research/site/generated/index.html, tr01/main.html, tr02/main.html e os PDFs
make -C research alloy      # só Alloy (ou `tla`), comparado com generated/formal-results.json, sem gravar
make -C research check      # registros, tabelas geradas e números (offline, rápido)
```

Requisitos:
- o venv do repositório (`uv sync`);
- Java 17 ou mais recente (usado: Temurin 21.0.12.1);
- os jars de `formal/toolchains.lock`, em `HAB_ALLOY_JAR` / `HAB_TLA_JAR` (padrão: `$HAB_DATA_DIR/tools/`).
  `make toolchain` confere o SHA-256;
- TeX Live com `pdflatex`, `bibtex` e `make4ht` (usados: TeX Live 2025, pdfTeX 1.40.28, make4ht v0.4d).

`SOURCE_DATE_EPOCH` é fixo no Makefile, e duas compilações dão PDFs idênticos byte a byte. Os logs completos do Alloy
e do TLC vão para `$HAB_DATA_DIR/research/formal-logs/`, nunca para o repositório.

`make research` não roda `extract` nem `rederive`, porque dependem de dados fora do repositório. As saídas deles estão
versionadas em `generated/`:
- `make extract` relê `$HAB_WORKSPACE/out` (só leitura). Recusa um arquivo cujo SHA-256 difira do registrado e nunca
  abre arquivos `prehist*`;
- `make rederive` recomputa os números de F2 a partir dos dumps (`HAB_DUMPS_DIR`) e dos snapshots (`HAB_DATA_DIR`).
  Grava só agregados do corpus, nenhuma saída por medicamento.

## Classificação das afirmações

Cada afirmação tem um `estado` do protocolo v0.2 (§6.5; `habench.types.ClaimState`), com os invariantes de evidência e
limites de `habench.prov.claims`:

| Estado | Quando | Rótulo do enunciado |
|---|---|---|
| `armazenado` | lido diretamente de um artefato guardado | OBSERVED |
| `rederivado_verificado` | recomputado e comparado exatamente; `metodo`: `python_limpo`, `replay_historico` ou `script_workspace` | REPRODUCED |
| `inferido_compativel` | compatível com toda a evidência, sem observação direta; com `alternativas`, uma hipótese entre outras | INFERRED / HYPOTHESIZED |
| `refutado` | contradito pela evidência | — |
| `nao_determinado` | nada registrado decide | UNKNOWN |

`verificacao` diz quem conferiu:
- `pacote`: este repositório reexecutou;
- `workspace`: saída de script com hash, não reexecutada;
- `git_doc`: objetos git dos commits autorizados ou arquivos de `doc/`;
- `relato`: só a prosa de F1/F2.

Outras regras dos registros:
- `ledger` liga a afirmação a `repro/claims_study_a.yaml`. Um estado diferente do ledger exige `divergencia`, e o
  relatório mostra a divergência.
- Um modelo formal nunca é a única evidência de `armazenado`, `rederivado_verificado` ou `refutado`.
- Uma regra ajustada aos dados não rederiva o próprio alvo.
- Lacunas aparecem nos relatórios como blocos **OPEN RESEARCH QUESTION**: o que falta, por que não se infere e que
  evidência resolveria.

Os níveis de proveniência são os do protocolo (§6.1–6.2, `habench.views.profiles`), não a escada L0–L3 do enunciado da
conversão. O TR-02 explica a diferença.

## Verificação formal

- **Propriedades.** Cada propriedade de `formal/properties.yaml` responde a uma pergunta de F1/F2 ou do protocolo.
  Suas execuções têm papel `check`, `witness` (o cenário é alcançável) ou `mutant` (a versão enfraquecida precisa dar
  contraexemplo).
- **Resultados.** `generated/formal-results.json` guarda o resultado bruto, o escopo ou as constantes, as versões e as
  contagens do TLC (`-workers 1`). Não guarda horários nem saídas completas.
- **Leitura.** "Sem contraexemplo" vale só nos escopos registrados; não é prova. Formalizar também não é validar:
  os modelos representam a semântica do código de `405a10c` e os requisitos do §6.5, e os fatos empíricos vêm dos
  dados.
- **Lean.** Não foi usado. A única proposição abstrata candidata, a comutação de filtros que decidem cada par, é um
  lema de conjuntos sem ganho sobre a verificação limitada.

## Testes

```sh
.venv/bin/python -m pytest tests/test_research_*.py -q             # offline, na suíte padrão
.venv/bin/python -m pytest -m formal tests/test_research_formal.py  # Alloy e TLC
.venv/bin/python -m pytest -m latex tests/test_research_reports.py  # compilação, determinismo, HTML
.venv/bin/python -m pytest -m dumps tests/test_research_evidence.py tests/test_research_rederive.py
```

A suíte padrão confere:
- os hashes dos originais;
- o registro (estados, evidências, ledger, regras formais e de ajuste);
- as citações `\claimref`, `\propref` e `\rqref` nos dois sentidos;
- que todo título de F1/F2 tem destino existente;
- as tabelas geradas byte a byte;
- a ausência de marcadores de pendência;
- a rastreabilidade numérica nos dois sentidos;
- que `research/` não cita valor da grade de limiares que o scanner do congelamento ainda não cite.

## Ao editar

- Texto: em `reports/`. Afirmações e perguntas: em `claims/*.yaml`, citadas no texto por `\claimref{ID}`.
- Depois de mudar um registro ou um JSON, rode `make -C research generate check`.
- Um número novo no texto precisa estar numa fonte (originais, documentos e JSON do pacote, `generated/*.json`). Se
  não estiver, entra em `migration/numeros.yaml` com o motivo. Antes de registrar a exceção, trate a diferença como
  possível erro de transcrição.
- Não editar `sources/` nem `generated/`.
