
## 10. Apêndice de evidências

### 10.1 Índice das fontes usadas

O tipo segue a prioridade do pedido:
1. resultado, manifesto ou log;
2. protocolo ou pré-registro;
3. código ou configuração;
4. auditoria ou relatório técnico;
5. narrativa.

Nas fontes rastreadas, `extrair.py` confere que o arquivo no disco é igual ao blob do commit indicado. Os SHA-256 completos estão em `manifest.json`.

{{tabela:fontes}}

Fontes de contexto, sem valor extraído, também listadas com SHA-256 em `manifest.json`:
- `<main>/docs/SPEC.md` e `<wt>/h2-close/docs/campanha/spec_h2.md`, para as definições;
- `~/code/HealDB/readme.md` (rastreado em `8ea0479`), para a descrição do pipeline do HealDB;
- `<main>/docs/relatorios/relatorio_prototipo_acm.html` e o protocolo v0.2, para as referências do §10.7;
- F1 e F2 (`~/code/HealDB/doc/PROVENIENCIA_NLP_V1.md` e `RECONSTRUCAO_V1_MATRIZ.md`, não rastreados), para as datas das versões.

### 10.2 Estado do Git

**Antes** (2026-10-14T18:45:56-03:00, `git --no-optional-locks`, sem atualizar índices):

{{tabela:git}}

As entradas preexistentes do ThesisBench e do HealDB são diretórios e arquivos não rastreados de antes desta tarefa, e foram preservadas.

**Depois.** O retrato fica em `dados/estado_git_depois.json`. `scripts/verificar.py` confere que só mudou o que esta tarefa criou: a pasta nova no `research-tr` e os intermediários de LaTeX em `research/build/`, que o `.gitignore` já ignora.

Os dois retratos guardam caminhos relativos a `~`. Para ThesisBench e HealDB, guardam só o código de estado e o SHA-256 de cada linha de `git status`, porque ali há arquivos pessoais ou de terceiros. O retrato "antes" foi redigido assim depois de tirado; o campo `redacao` registra quando, como e o SHA-256 do arquivo original.

### 10.3 Execuções citadas

| `run_id` ou lote | estudo | partição | classificação | estado na data de corte |
|---|---|---|---|---|
| Estudo A: rederivação, replay e validação cruzada | A | todas | descritivo | concluído |
| `cal-v1` | B | cal | exploratório | concluído |
| `test-v1` | B | test | confirmatório, se executado | aberto, lançado e cancelado; sem resultados |
| `h2-smoke-cal`, `h2-cal-v1`, `h2-dev-v1` | H2 | cal, dev | exploratório | concluídos e congelados |
| `smoke-01`, `canary-bedrock-01`, `probe-01` a `probe-04` | C | — | operacional | falhas de conta ou throttling (§5.5) |
| `smoke-02`, `probe-05`, `canary-bedrock-02` | C | — | operacional | ok |
| `pilot-01` | C | dev, cal | exploratório | concluído |
| `ctest-01` | C | 150 grupos de teste | descritivo pré-registrado | coleta e análise única concluídas; (f2) e a sensibilidade do §3.7 não executadas |

### 10.4 Divergências entre fontes e como foram tratadas

| tema | o que diverge | tratamento neste relatório |
|---|---|---|
| número de grupos no B | 200 na partição; {{b_sum.groups}} pontuados; {{b_m_cob.n_groups}} na tabela de métodos; {{b_h1b.n_groups}} em H1b; {{b_h1a.n_groups}} em H1a e `CAL` | cada número fica com a sua análise; são subconjuntos com consultas elegíveis |
| erro tipo I de H2 com (A) | o §13.2 de `relatorio_avaliacao.md` diz "{{rv_tipo1}}". O fechamento separa o marginal decisório ({{h2_sim_A_min!f3}}–{{h2_sim_A_max!f3}}) do literal ({{h2_simlit_A_min!f3}}–{{h2_simlit_A_max!f3}}) | os dois intervalos aparecem separados (§5.4) |
| concordância entre blocos em dev/cal | definição do código: {{c_f2.dev_cal_context.dev!faixa3}} (dev) e {{c_f2.dev_cal_context.cal!faixa3}} (cal). Pela letra do spec, segundo a errata E-7: "{{h2_e7}}" cal | as duas aparecem como diagnóstico; nenhuma decide |
| "determinismo" do ACM | `execucoes.md` registra: "{{c_exec_determ}}" | aqui se diz só que não houve variação na amostra (0/150, CP ≤ {{c_b.acm_isolated.l2.cp_upper_97_5!f3}}) |
| tradução `commercial_t0` em (c) e em (e) | (c): {{c_c.commercial_t0.varied_exact.share!f3}} em 150 textos; (e): {{c_e.test.translation_isolated|text.commercial_t0.varied_in_5.estimate!f3}} em {{c_e.test.translation_isolated|text.commercial_t0.varied_in_5.texts}} textos | as duas ficam, com os denominadores explícitos |
| limites CP de (d), (e) e (f1) | não estão na saída do script ("{{c_exec_cpnota}}") | relatados como cálculo de relato, fora da análise única |
| `manifest_sha256` do `run.json` do `ctest-01` | vale `{{c_run_man}}`, que é o SHA-256 de `repro/split_manifest.csv` (`{{split_sha}}`). O manifesto da campanha de teste é outro: "{{ex_manif}}" | os dois hashes ficam identificados; não é falha de integridade |
| campo `commit` de `repro/calibration.json` | vale `{{b_cal_commit}}`, não o `code_commit` `720f606`; o registro do congelamento traz errata | relatado com a errata |
| atos de abertura e liberação | o protocolo v1.0 e o pré-registro do C os previam como atos da pessoa responsável (o pré-registro, linha 65: a sessão nunca cria nem preenche o registro); foram feitos pela sessão, por delegação explícita | relatado como desvio de procedimento quanto a quem executa |
| textos de 2026-10-01 | §§1, 7, 11 e 12 de `relatorio_avaliacao.md` ("{{rv_sec13}}"), D6 e o §9 do protocolo v1.0 estão desatualizados quanto ao C; a cópia de `relatorio_avaliacao.md` em `research-tr` é um rascunho de 2026-10-01 | usados só para o estado de 2026-10-01 |
| "Proposta A/B" | não localizada em nenhuma fonte | não usada |

### 10.5 Como gerar e verificar

Na pasta do relatório, `make tudo` roda, em ordem:
1. `extrair.py`: valores e hashes, a partir de `fonte/registro.yaml`;
2. `montar.py`: o `.md`, a partir de `fonte/secoes/`;
3. `figuras.py`: as figuras, a partir de `dados/valores.json`;
4. `matriz.py`: a matriz;
5. `md_para_tex.py` e `pdflatex -no-shell-escape`: o PDF;
6. `manifesto.py`: o manifesto;
7. `verificar.py`: as verificações.

Detalhes:
- Os scripts rodam com `python3 -I -B`, usam só a biblioteca padrão e o PyYAML do sistema, e só leem as fontes.
- Nenhum alvo chama serviço externo, roda experimento ou executa scripts do projeto.
- Os alvos `formal` e `research` do `research/Makefile`, que rodam Java, Alloy e TLC, **não** são usados.

### 10.6 Alcance da revisão

{{revisao}}

### 10.7 Referências

1. M. J. A. Martins e C. B. Medeiros. *Linking Heterogeneous Health Data Sources in Brazil Centered on Drug Leaflet Processing*. Anais do XXXVIII SBBD, 2023, p. 366–371. doi:10.5753/sbbd.2023.233356.
2. M. J. A. Martins e C. B. Medeiros. *Construction of Open Data Sources for Data Interoperability in Brazilian Health Information Systems*. New Trends in Database and Information Systems — ADBIS 2024 Workshop Papers, 2024, p. 117–129.
3. M. J. A. da S. Martins e C. M. B. Medeiros. *HealDB — an open portuguese language database for health information systems*. REDU, 2025. doi:10.25824/redu/24I1FH (versões 1.0 e 2.0).
4. Amazon Web Services. *InferICD10CM*, Amazon Comprehend Medical API Reference.
5. R. Lourenço, J. Freire e D. Shasha. *BugDoc: Algorithms to Debug Computational Processes*. SIGMOD 2020. doi:10.1145/3318464.3389763.
6. L. Moreau e P. Missier (orgs.). *PROV-DM: The PROV Data Model*. W3C, 2013.

Origem das referências: [1]–[3] seguem a lista de `<main>/docs/relatorios/relatorio_prototipo_acm.html`, que já traz iniciais diferentes para os artigos e para o conjunto de dados; [4]–[6] seguem as referências E2, E4 e E1 do protocolo v0.2. Nenhuma foi conferida fora do ambiente local.
