# Relatório consolidado de resultados dos protótipos de pesquisa — HealDB / healdb-attribution-bench

| campo | valor |
|---|---|
| natureza | relatório técnico de prototipação e investigação em preparação para pesquisa; não é publicação, não passou por revisão por pares e não é validação científica |
| data de corte | 2026-10-14. Últimas evidências primárias consultadas: commit `44b30ed` em `main` (16:39 -03) e `ctest-01/analysis_estudo_c.json` (16:34 -03). Retrato "antes" do Git: 2026-10-14T18:45:56-03:00 |
| preparação | sessão do Claude Opus 5.5 (Claude Code), só por leitura de arquivos locais, sem nova execução experimental, sem chamada externa e sem commit. Nenhuma revisão humana do texto até a data de corte. A revisão descrita no §10.6 foi feita por outro agente de modelo e **não equivale a auditoria** dos experimentos nem dos commits congelados |
| local | `research/reports/relatorio_resultados_prototipos_2026-10-14/` no worktree `research-tr` (branch `research-tr-v1`), em arquivos não rastreados |
| convenções | vírgula decimal; "IC" é intervalo de 95% por bootstrap percentil com reamostragem por grupo ou texto, salvo indicação; "CP" é o limite superior exato de Clopper–Pearson para zero eventos, unilateral de 95% no Estudo A e de 97,5% (α = 0,025) em H2 e no C; horários em -03 salvo "Z"/UTC |
| rastreabilidade | os números de resultado são inseridos por script a partir das fontes (§10.5). `matriz_evidencias.csv` liga cada afirmação central a fonte, versão, localizador e SHA-256 |

Caminhos usam raízes simbólicas: `<main>` é o repositório `healdb-attribution-bench` (branch `main`), `<wt>/<nome>` é um
worktree dele (`h2-close`, `study-c`, `research-tr`, `auditf`) e `<HAB_DATA_DIR>` é o diretório de dados fora do
repositório.

## 1. Resumo executivo

**Problema.** Uma associação medicamento–doença do HealDB pode mudar entre duas execuções do pipeline que a produz, por exemplo entre as versões publicadas V1 e V2. O trabalho pergunta qual explicação para essa mudança é sustentada pela evidência disponível, qual depende de reexecução e quando a evidência não basta. O HealDB é de terceiros e não foi modificado; os protótipos o tratam como sistema-objeto.

**O que foi implementado** (§3):
- **P1, o banco de testes `habench`:** reimplementação verificável do pipeline V1/V2, oráculo de atribuição, cenários reais e semissintéticos, vistas de evidência isoladas, o método proposto M, as linhas de base B0–B3 e BugDoc, pontuação e portão de selagem do teste.
- **P2**, a extensão exploratória MV_θ, com reexecuções de referência. **P3**, o harness da campanha paga (Comprehend Medical e Bedrock), com ledger, watchdog e proveniência PROV. **P4**, o ferramental de reconstrução histórica.

**Resultados, cada um com a sua classificação:**
- **Estudo A (descritivo, concluído).** As tabelas publicadas foram rederivadas com igualdade exata a partir das respostas armazenadas (43.194 associações V1 e 27.861 V2). Nas amostras de repetição, nenhum par de respostas do ACM diferiu na extração (0 de 1.554 pares na V1 e 0 de 1.937 na V2), o que não prova determinismo.
- **Estudo B, calibração `cal-v1` (exploratória, na própria amostra).** M cobriu 0,864 das consultas elegíveis com risco comprometido 0 (0/15.297), medido contra o oráculo do próprio projeto. B3 cobriu 0,810, com risco de 0,177. Em cenários semissintéticos, a cobertura de M caiu para 0,691.
- **Estudo B, teste confirmatório: não executado.** O teste foi aberto, e uma onda foi lançada e cancelada a pedido em cerca de 4 min, sem saída. H1a, H1b e H2 continuam sem teste confirmatório.
- **Fase H2 (exploratória, dev/cal, congelada).** Com o procedimento (A), o recomendado: as referências não reduziram a fração de unidades com atribuição falsa (diferença 0 em (i); p de H2 = 1, que não demonstra ausência de efeito; com (B), 0,335). A cobertura mudou −0,0095 (IC [−0,024; 0,000]), e a não inferioridade à margem de −0,02 não foi demonstrada. Em simulação, o erro tipo I do teste de (ii) com (A) ficou entre 0,091 e 0,254, acima da tolerância de 0,028. O commit final não teve auditoria independente.
- **Estudo C, `ctest-01` (descritivo pré-registrado, 150 textos do teste, 2026-10-14).** O ACM isolado não variou em nenhum texto (limite superior CP de 0,024). A tradução por LLM variou em 144, 86 e 103 dos 150 textos, nos perfis `commercial`, `commercial_t0` e `open_weights`. No pipeline completo, a fração de pares de realizações com conjuntos de associações V2 diferentes foi de 0,288, 0,091 e 0,189. Das 5.250 chamadas previstas, 5.248 terminaram ok, a um custo registrado de US$ 8,98.

**O que não é sustentado.** Nenhuma hipótese confirmatória foi testada. Nada aqui mostra correção clínica das associações, generalização para outros pipelines ou desempenho de M fora dos cenários construídos pelo próprio projeto. Concordar com a V2 não equivale a estar correto.

**Pendências principais:** a execução do teste do B (o portão segue aberto); a análise (f2) e a sensibilidade do §3.7 do C; a anotação humana Q3, não autorizada; a auditoria independente dos commits congelados.


## 2. Problema, perguntas e escopo

### 2.1 O HealDB e o papel dele neste trabalho

- **O que é.** O HealDB é uma base aberta, em português, de associações medicamento–doença extraídas das indicações de bulas brasileiras. É de terceiros e está descrito em artigos do SBBD 2023 e de um workshop do ADBIS 2024 [1, 2]. As versões estão publicadas no REDU [3]; as datas vêm dos levantamentos F1 e F2 (§2.6):
  - **V1** = v1.0, de 2025-07-18;
  - **V2** = v2.0, de 2026-09-08.
- **Como funciona, segundo o `readme.md` do HealDB (`8ea0479`) e os levantamentos F1 e F2.**
  - Os textos de indicação em português são traduzidos para o inglês (historicamente por modelos GPT da OpenAI e pelo SeamlessM4T).
  - O texto traduzido vai ao `InferICD10CM` do Amazon Comprehend Medical (ACM) [4].
  - As respostas JSON ficam armazenadas.
  - Delas saem tabelas MySQL: `entity`, `trait`, `hd_medication_disease` e `hd_medication_disease_extend` na V1, e `entity_icd`, `entity_trait`, `cutoff_audit` e `hd_medication_disease` na V2.
- **O que este trabalho fez com ele.**
  - Não modificou o HealDB. O clone local está em `8ea0479` e tem só arquivos novos não rastreados, entre eles o protocolo v0.2 e os levantamentos F1 e F2 (§2.6).
  - Tratou o HealDB como sistema-objeto: as reimplementações e as medições estão no `habench` (§3).
  - Nada nas fontes atribui a este trabalho a autoria do HealDB original, nem vínculo acadêmico ou publicação.

### 2.2 Formulação inicial: protocolo experimental v0.2

O protocolo v0.2 (`<main>/docs/protocolo/Protocolo_Experimental_HealDB_Revisado_v0_2.md`) se declara "proposta para discussão e posterior pré-registro". Ele "não representa experimento executado, hipóteses confirmadas ou protocolo já registrado". Os levantamentos F1 e F2 entram nele como premissas, descritos como evidência preliminar fornecida pela pessoa responsável pela pesquisa (linha 25).

- **Objetivo.** Desenvolver e avaliar um método que determine, para cada mudança de uma associação, três coisas: quais explicações a evidência disponível sustenta, quais dependem de reexecução e quando a evidência é insuficiente. A avaliação mede correção, cobertura, abstenção e custo.
- **Perguntas:**
  - **Q1**: quais mudanças existem e o que delas se recupera (descritiva);
  - **Q2**: atribuição, informação e custo;
  - **Q3**: qualidade das associações tendo a bula como referência, não a eficácia terapêutica.
- **Hipóteses:**
  - **H1a**: um perfil reduzido e rederivável de evidência dá a mesma cobertura que a materialização completa, com replay verificável;
  - **H1b**: a evidência de execução efetiva tem valor;
  - **H2**: reexecuções de referência reduzem as atribuições falsas sem perder cobertura além de uma margem de 2 pontos percentuais.
- **Estudos:**
  - **A**: reconstrução histórica;
  - **B**: benchmark controlado;
  - **C**: execução prospectiva.

  Cada estudo traz no protocolo o que *não* demonstra.
- **Unidade e níveis de igualdade.** A unidade é a tripla (grupo documental, contraste, associação), e a inferência é feita por grupo. A igualdade entre execuções tem três níveis:
  - **1**: bytes brutos;
  - **2**: conteúdo da extração;
  - **3**: decisão.

### 2.3 Operacionalização e revisões exploratórias

| documento | papel | estado na data de corte |
|---|---|---|
| `docs/SPEC.md` v0.2.1 | operacionaliza o v0.2: saídas, pontuação e métricas (§4.3), em `<main>` | congelado com o código em `freeze-v1.0` |
| `docs/deviations.md`, D1–D8 | desvios e decisões, entre eles as partições (D4), a exposição do corpus inteiro no planejamento (D2) e limitações de auditoria (D8) | congelado; D6 desatualizado quanto ao Estudo C (§10.4) |
| `docs/campanha/spec_h2.md`, v0.3-H2 | adendo exploratório da fase H2: política MV_θ e vista L3 | só em `h2-close` @ `9ca2df1` |
| `docs/campanha/preregistro_estudo_c_teste.md`, v1.0 | pré-registro descritivo do teste do C | `study-c` @ `4767701` (texto); congelamento formal em `9a1f87e` |

### 2.4 Protocolo congelado: confirmatório v1.0

O arquivo é `<main>/docs/protocolo_confirmatorio_v1_0.md`, congelado em 2026-10-01 na tag `freeze-v1.0`, que aponta para `b49c6e7`. O código congelado é o `720f606`. O título já declara o limite: "Protocolo confirmatório v1.0 — HealDB (Estudo B, teste bloqueado)".

- **Entradas fixadas em cal:**
  - `CAL` = M estrito;
  - `PREC` = 100;
  - `N_H1A` = 561;
  - `N_WORK` = 42552.
- **População do teste:** "600 grupos documentais, 822 medicamentos", com semente 20260930.
- **Família de hipóteses:** "Holm sobre os três contrastes primários H1a, H1b e H2, com α = 0,025 unilateral". Uma hipótese não executada entra com p = 1.
- **H1a:** declarada confirmatória ("Modo fixado no congelamento: H1a é confirmatória, porque `PREC` = 100 ≤ `N_H1A` = 561"), mas com identidade por construção. Por isso entra no Holm com p = 1 (§5.2).
- **Seções desatualizadas.** O §9 do v1.0 diz que o piloto do C não rodou e que a campanha de teste não foi executada. As duas coisas aconteceram depois (§5.5–5.6). O registro delas está em `execucoes.md` e no §13 de `relatorio_avaliacao.md`, não no protocolo, que é congelado.

### 2.5 Fora do escopo

- **Q3, a qualidade das associações frente à bula.** O kit de anotação existe, mas a anotação humana não foi autorizada.
- **Correção clínica.** Nenhum resultado aqui compara associações a uma verdade clínica.
- **Why-Diff.** Não foi reimplementado (D8.5).
- **ThesisBench.** É uma ferramenta separada (§3.1). O README a define como "Ferramenta local, em linha de comando, para analisar publicações e componentes de uma…" (versão 0.1.0, licença Apache-2.0). Não compartilha código com o `habench` e não entra nos resultados.
- **Outros produtos** que não tratam da atribuição de mudanças no HealDB.

### 2.6 Glossário e desambiguação

| termo | sentido neste relatório | não confundir com |
|---|---|---|
| Estudo A, B, C | os três estudos do protocolo v0.2 §3 | os procedimentos de reamostragem (A) e (B) da fase H2 (§5.4); "A = US$25", o adicional autorizado ao C (§5.6). **"Proposta A/B" não foi localizada em nenhuma fonte** |
| V1, V2 | versões publicadas do HealDB (REDU v1.0 e v2.0) | — |
| L0, L1, L2-R, L2-M, L3-R, L3-M, N1, N2 | vistas de evidência: o que o método enxerga da proveniência | versões de protótipo; níveis de igualdade |
| níveis 1, 2, 3 | níveis de igualdade entre execuções: bytes, extração, decisão | vistas L; os níveis de cenário da lista selada do teste, que este relatório não leu |
| R-A, R-B, R-C | capacidade de replay disponível ao método | — |
| M | método proposto | a família M de cenários |
| famílias N, F, M, O, P, X, I | famílias de cenários: N é o controle nulo; X(i) é o contraste real V1→V2 | — |
| MV_θ, θ, θ* | M mais a política de variabilidade; θ é o mínimo de referências que reproduzem o estado | — |
| FA | atribuição falsa: explicação verificada (V) ou alternativas (A) numa consulta sem mudança causal (Q_u) | risco seletivo, que é calculado sobre Q_c |
| (a)–(f3) | rótulos das análises do pré-registro C §5. f1, f2 e f3 **não** são métricas padronizadas (§4.3) | F1 e F2, os levantamentos prévios do HealDB (`PROVENIENCIA_NLP_V1.md` e `RECONSTRUCAO_V1_MATRIZ.md`) |
| "38" | dois conjuntos diferentes com o mesmo tamanho: as 38 execuções Alloy/TLC do `research-tr` (§6.3) e as "38 verificações" do ThesisBench, que ficam fora do escopo | — |
| perfis `commercial`, `commercial_t0`, `open_weights` | configurações de tradução do C (§4.4) | — |


## 3. Protótipos e mecanismos

### 3.1 Inventário

Um estudo não corresponde a um protótipo. O Estudo A usa P1 e P4. O B usa P1. A fase H2 usa P1 e P2. O C usa P3 e, na análise, partes de P1.

| item | natureza | onde vive (branch @ commit) | estado na data de corte |
|---|---|---|---|
| HealDB V1/V2 | sistema-objeto de terceiros [1–3] | clone local, `main` @ `8ea0479` | não modificado |
| **P1** `habench` | protótipo principal: pipeline V1/V2, oráculo, cenários, vistas, ambiente isolado com broker, métodos, pontuação, estatística e portão de selagem | `<main>`. O código congelado é o `720f606` (tag `freeze-v1.0` → `b49c6e7`); `main` está em `44b30ed` | implementado; avaliado só em dev/cal |
| **P2** MV_θ | extensão exploratória de M com reexecuções de referência | `h2-close` @ `9ca2df1` (tag `h2-exploratory-freeze-v1`) | avaliado em dev/cal; congelado como exploratório |
| **P3** harness de campanha | infraestrutura do Estudo C: planos, agendas, runner, ledger, watchdog, registro de liberação, comparação em 3 níveis e scripts de análise | base em `<main>`. A versão de teste está em `study-c`: texto do pré-registro e scripts em `4767701`, congelamento formal em `9a1f87e` | executado no `smoke-02`, no `pilot-01` e no `ctest-01` |
| **P4** ferramental histórico | rederivação, replay SQL em Docker e validação cruzada (Estudo A) | `<main>`, `src/habench/historical/` | executado |
| kit Q3 | ferramental de anotação | `<main>`, `src/habench/annotation/` | não usado: a anotação não foi autorizada |
| TR-01, TR-02 e modelos formais | relatórios técnicos com afirmações classificadas por estado de evidência e verificação formal limitada (Alloy e TLA+) | `research-tr-v1` @ `1a93175` | 38 execuções conforme o esperado; a revisão humana dos relatórios estava "prevista" e não há registro dela |
| ThesisBench | ferramenta auxiliar separada | repositório próprio, `release/v0.1.0-readiness` @ `19b8858`, sem tags | fora dos resultados (§2.5) |

### 3.2 Como o P1 funciona

1. **Pipeline e contrastes.** O núcleo (`src/habench/pipeline/`) reimplementa a derivação V1 e V2 a partir das respostas do ACM.
   - Um *contraste* troca um conjunto de fatores de configuração entre duas execuções (x0 e x1), por exemplo limiares, regras de seleção ou traços.
   - Cada consulta pergunta se uma associação mudou e por quê.
2. **Oráculo.** `src/habench/oracle/` calcula, para cada contraste, a tabela-verdade dos fatores e as explicações corretas, inclusive em contrastes híbridos.
3. **Cenários.** `src/habench/scenarios/` gera as famílias de contraste:
   - N, o controle nulo;
   - F, M, O e X, mudanças de fatores, com X(i) sendo o contraste real V1→V2;
   - P, preparação, que fica só catalogada;
   - I, ablações de evidência.

   Os cenários semissintéticos editam respostas JSON do ACM. Cada edição é uma intervenção registrada só no pacote de verdade.
4. **Vistas.** `src/habench/views/` monta o que cada método enxerga:
   - L0, a vista nativa;
   - L1, L2-R e L2-M, níveis crescentes de proveniência;
   - N1 e N2, emulações;
   - ablações A1–A6 e C1–C4.

   O método roda num processo filho com hook de auditoria e Landlock. Fala só com o broker de avaliação (`src/habench/env/`), por RPC em JSON. As vistas passam por `scan_leaks`, que procura nomes de família, rótulos ou sementes.
5. **Métodos** (`src/habench/methods/`):
   - **B0** compara saídas e nunca atribui causa;
   - **B1** lista configurações divergentes;
   - **B2** aponta a primeira divergência;
   - **B3** usa a referência nativa com replay;
   - **BugDoc** é adaptado [5];
   - **M**, o proposto, busca uma explicação verificada por reexecução sob orçamento `b`. Se não a encontra, abstém-se com motivo explícito: `orcamento_esgotado`, `informacao_insuficiente` ou `contrafactual_indisponivel`.

   M tem dois rigores de verificação, `m` (estrito) e `m_lenient`. Falha de execução é um estado à parte, nunca ausência de associação.
6. **Pontuação** (`src/habench/eval/`). Cada resposta é classificada com a precedência `errado` > `indevidamente_exclusivo` > `nao_comprometido` > `correto_sustentado`, mais as abstenções apropriadas ou desnecessárias. As métricas estão no §4.3.
7. **Portão de selagem** (`src/habench/seal.py`). Sem `truth/sealed/unseal.json`, nenhuma verdade, vista ou execução da partição de teste pode ser materializada: o código levanta `SealedError`.

### 3.3 Mecanismos: o que fazem, o que se avaliou e o que não garantem

| mecanismo | implementação | propriedade pretendida | evidência de avaliação | limitação e o que **não** garante |
|---|---|---|---|---|
| rederivação V1/V2 | `pipeline/` (`core`, `tables_v1`, `tables_v2`, `semantics`) | reproduzir as tabelas publicadas a partir das respostas armazenadas | Estudo A: igualdade exata em todas as tabelas comparadas (§5.1) | regra de `extend` inferida; o texto submetido na V1 é só inferido; igualdade com o dump não prova que o pipeline histórico estivesse certo |
| replay SQL histórico | `historical/replay.py`: Docker, MySQL 8.0.33 e commit `405a10c` do HealDB | reexecutar o código original e comparar com o dump | `entity`, `trait` e `md` iguais, com 1 valor diferente em 1 ULP, explicado (§5.1) | a 1.ª execução falhou em silêncio: 744.590 erros de FK e código de saída 0. Mostra reprodutibilidade num ambiente reconstruído, não no ambiente original |
| igualdade em 3 níveis | `pipeline/equality.py`, `campaign/compare.py` | separar diferença de bytes, de extração e de decisão | A (repetibilidade), `smoke-02` e C (b) | o nível escolhido muda a conclusão: na execução de 2024 só a ordem de `Attributes` variou (§5.1) |
| oráculo e cenários | `oracle/`, `scenarios/` | verdade conhecida por construção, com edições semissintéticas sinalizadas | auditoria final: 20.000 tabelas aleatórias com 0 divergências contra força bruta, e 180 contrastes e 2.611 consultas de verdade armazenada conferidos | a verdade vale para os fatores desenhados. A origem real ou semissintética é inferível pelos métodos (D8.1). Mudança semissintética não é mudança natural |
| vistas e isolamento | `views/`, `env/` (broker, RPC, processo filho) | o método vê só a vista e o broker, sem rótulos, famílias nem sementes | auditoria final: 2 achados bloqueantes. B1, `pickle` no canal do broker, foi corrigido com "Canal em JSON. Regressão com o exploit da auditoria (γ4, `02b6d31`)". B2, `os.open(dir_fd)`, com "Landlock no processo do método, como defesa em profundidade (γ4, `28560aa`, `a448343`)". `scan_leaks` em produção: 1.265 vistas reais, 0 acertos | as correções vieram depois da auditoria e não foram auditadas. `os.stat` dos metadados da verdade continua visível (D8.2). O canal D-H2.23 seguiu aberto na fase H2 (§5.4) |
| métodos M, B0–B3 e BugDoc | `methods/` (`m`, `search`, `evidence_rules`, `b0`–`b3`, `bugdoc_adapter`) | M atribui só com verificação e se abstém com motivo explícito | `cal-v1` (§5.2); aceitação de M: 346.971 consultas, 0 divergências do oráculo | o risco de M é medido contra o oráculo do próprio projeto. As regras do dummy de M formam um subconjunto ("subconjunto correto, com 0 certificados indevidos (D8.6)"). A ordem de handles do BugDoc afeta registros (D8.7) |
| pontuação e estatística | `eval/` (`score`, `metrics`, `stats`, `calibrate`, `precision_sim`) | classificação por precedência, bootstrap por grupo, Holm e CP | auditoria final: repontuação de 138.023 linhas sem divergência, na amostra dev `smoke5` | a potência depende da correlação intragrupo (§5.2). Em H2, o IC teve cobertura abaixo da nominal (§5.4) |
| portão de selagem | `seal.py`, `truth/sealed/unseal.json` | impedir a materialização do teste sem registro de abertura | passo 0 do B: `require_open("test")` levantou `SealedError` com o teste fechado (§5.3) | o portão foi aberto pela sessão por delegação explícita. Não impede a leitura por quem administra os dados. Os registros externos são gists secretos, que a conta que os criou pode editar ou apagar |
| campanha: agenda, runner, ledger, watchdog e liberação | `campaign/`, `scripts/campaign_watchdog.py`; `release.py` e `schedule.py` de teste em `study-c` | gasto sob teto, falha contabilizada a pior caso, parada em throttling, liberação ligada ao pré-registro | `ctest-01`: 5.254 tentativas conciliadas no ledger (US$ 8,9807429); 4 paradas, todas retomadas; 0 tentativas interrompidas (§5.6) | o ledger usa preço de tabela, não é fatura. A região que atendeu não é conhecida. Das chamadas posteriores às retomadas, há só a marcação pelo instante registrado em `execucoes.md`; as atividades `attempt_interrupted` não foram verificadas aqui, e a sensibilidade do §3.7 não foi executada |
| proveniência PROV-DM | `prov/` | registrar entidades, atividades e agentes de cada chamada e análise | `ctest-01`, segundo `execucoes.md`: "cada atividade traz `campaign_release_sha256` `cd3927ee…e387` e `git_commit` `9a1f87e`, com `git_dirty` falso" (o `prov.jsonl` não foi lido aqui) [6] | **registrar proveniência não equivale a garantir correção.** O registro não passou por auditoria independente |
| MV_θ (P2) | `methods/mv.py` e `eval/h2*.py`, em `h2-close` | responder `compativel_com_variabilidade` quando ao menos θ referências reproduzem o estado | fase H2 (§5.4) | θ* veio de recuo, não de calibração bem-sucedida. O erro tipo I ficou acima da tolerância. Só dev/cal |
| kit Q3 | `annotation/` (amostragem, planilhas, concordância, adjudicação) | anotação humana das associações frente à bula | nenhuma: a anotação não foi autorizada | — |
| modelos formais | `research/formal/` em `research-tr` | explorar propriedades da gravação histórica e da derivação | 38 execuções Alloy/TLC com o resultado esperado (§6.3) | escopos pequenos; não é prova; não muda o estado de nenhuma afirmação |


## 4. Metodologia de avaliação

### 4.1 Tipos de evidência

| tipo | o que mostra | onde aparece | o que não mostra |
|---|---|---|---|
| validação funcional (testes automatizados) | o código faz o especificado nos casos testados | §6.1 | não valida hipótese científica |
| verificação formal limitada | ausência de contraexemplo em escopos pequenos, e contraexemplos para comportamentos históricos | §6.3 | não é prova universal |
| avaliação empírica | medidas sobre dados reais e semissintéticos, nas partições e versões declaradas | §5 | nada fora dessas populações e versões |
| comparação científica confirmatória | teste pré-registrado com controle de erro sobre dados selados | **nenhuma executada** (§5.3) | — |

### 4.2 Corpus, grupos e partições

- **Corpus.** São os 7.447 medicamentos com resposta do ACM nos dumps do REDU.
- **Grupos documentais.** Um grupo reúne os medicamentos de mesmo texto de indicação. As partições são por grupo (D4):

| partição | grupos | medicamentos | uso |
|---|---|---|---|
| dev | 461 | 1.082 | desenvolvimento; H2 em dev |
| cal | 200 | 286 | calibração (`cal-v1`, θ de H2) |
| test (selado) | 600 | 822 | teste confirmatório do B, não executado; amostra de 150 grupos do `ctest-01` |
| reserva | 3.826 | 5.257 | não usada |
| **total** | 5.087 | 7.447 | |

- **Uso das partições.** Calibração, adequação do universo e cotas usam só dev e cal.
- **Exposição prévia.** O planejamento olhou agregados do corpus inteiro (D2). Os números do Estudo A sobre o "corpus inteiro" são descritivos por isso.

### 4.3 Unidades, consultas e métricas

**Unidade de inferência.**
- Nos estudos B e H2, a unidade é o grupo documental; no C, o texto.
- Repetições do mesmo texto, contrastes do mesmo grupo e chamadas do mesmo bloco **não são observações independentes**.
- Por isso, os ICs reamostram grupos (B, H2) ou textos (C), com B = 2.000 e `PCG64(20260930)`.
- Proporção sem evento recebe só um limite superior, e cada estudo usa o seu:
  - no C e nos controles de H2, CP com α = 0,025, ou 1 − 0,025^(1/n), que dá 0,0243 para n = 150;
  - no Estudo A, CP unilateral de 95% ("O limite superior é unilateral de 95%");
  - no piloto do C, a regra dos três, 3/n (`RULE_OF_THREE = 3.0` em `analise_piloto.py`);
  - no B, o protocolo v1.0 manda relatar o CP por grupo ("Limite superior exato unilateral de Clopper–Pearson no nível de grupo, com α = 0,025"), mas as saídas do `cal-v1` não o trazem, e este relatório não o calcula.

**Métricas do Estudo B** (SPEC §10.2, sobre as consultas da vista e do contraste):

| métrica | definição |
|---|---|
| cobertura (sustentada) | #`correto_sustentado` em Q_c / \|Q_c\|. Q_c é o conjunto das consultas com mudança causal identificável |
| cobertura bruta | #respostas categóricas em Q_c / \|Q_c\| |
| risco seletivo | (#`errado` + #`indevidamente_exclusivo`) / #categóricas, sobre Q_c ∪ Q_inc |
| risco comprometido | mesmo numerador; o denominador exclui as respostas `nao_comprometido` |
| controle nulo | fração de grupos com ≥ 1 atribuição falsa nos contrastes N, e número de atribuições falsas por contraste N |

**Métricas de H2** (spec_h2):
- **FA por unidade (FA_u).** A unidade é (grupo, perfil). FA_u é a fração de unidades com ao menos uma atribuição falsa.
- **H2(i).** Δ_i = FA_u(L2) − FA_u(L3), teste de superioridade.
- **H2(ii).** Δ_ii = cob(L3) − cob(L2) > −0,02, teste de não inferioridade.
- **Secundárias:** FA por consulta e por contraste N, cobertura de Q_v (consultas cuja mudança vem de variabilidade de execução) e duas formas de risco comprometido.
  - A do SPEC §10.2.
  - A "de campanha", com outro denominador. A calibração de θ usou esta, com alvo ≤ 0,05.

**Métricas do Estudo C** (pré-registro §5). Os rótulos (a)–(f3) são do pré-registro. **Não** são métricas padronizadas da literatura.

| rótulo | definição resumida | papel |
|---|---|---|
| (a) | fração de pares de realizações do pipeline completo cujos conjuntos de associações V2 diferem; média sobre textos | descritiva |
| (b) | textos com variação do ACM isolado nos níveis 1, 2 e 3 (e conjuntos derivados), com limite CP | descritiva |
| (c) | tradução: textos com saídas distintas, distância de edição normalizada e mediana das medianas | descritiva |
| (d) | `commercial_t0` contra `commercial`: o perfil com temperatura 0 tem menos, o mesmo número ou mais saídas distintas? | descritiva |
| (e) | comparação harmonizada com o piloto, com as mesmas estatísticas nos dois conjuntos | descritiva |
| (f1) | **primária do C**: concordância entre blocos pela letra do spec_h2 §12, base V1, conjunto de associações presentes. A(b) é a média, sobre as unidades, de #{r' ≠ r : D_r' = D_r}/(\|R_u\|−1) | descritiva |
| (f2) | concordância por bloco pela implementação de `h2_batch` | **não executada**: exige um lote H2 sobre o teste |
| (f3) | concordância entre blocos da tradução | descritiva |

### 4.4 Modelos, versões, regiões e datas

| item | valor | onde se aplica |
|---|---|---|
| ACM `ModelVersion` | 2.7.0.20231001 (execução de 2024); 3.0.0.20231001 (V1); 3.2.0.20251001 (V2); 3.3.0.20251001 (2026-10) | A; `smoke-02`, `pilot-01` e `ctest-01` |
| perfil `commercial` | `us.amazon.nova-lite-v1:0`, temperatura não enviada | C |
| perfil `commercial_t0` | o mesmo modelo, temperatura 0,0 | C |
| perfil `open_weights` | `us.meta.llama3-3-70b-instruct-v1:0`, temperatura não enviada | C |
| parâmetros comuns | `maxTokens` 4096; `topP` nunca enviado | C |
| região | `us-west-2` com perfis geográficos dos EUA no piloto e no `ctest-01` (`run.json`: `region` = us-west-2); a região que atendeu cada tradução não é informada pelo serviço. O `smoke-02` rodou em `us-east-2`, só com ACM | C |
| condições do C | ACM isolado sobre o texto submetido da V2; tradução isolada; pipeline completo, com o ACM sobre "What this medication is indicated for:\n" + tradução + "\n\n", cortado em 10.000 caracteres | C |
| repetições do C | 5 realizações por texto e perfil (3 referências e 2 avaliações), em 5 blocos separados por ≥ 3.600 s | `ctest-01` |
| datas | Estudo A e `cal-v1`: 2026-09-30 a 10-01; `pilot-01`: 2026-10-12 a 10-13; H2: 2026-10-13 a 10-14; `ctest-01`: 2026-10-14 | — |

### 4.5 Falhas, exclusões e dados ausentes

- **Regra geral.** Falha ou ausência de execução nunca é lida como ausência de associação (protocolo v1.0 §8.3). Saída ausente também não é saída estável.
- **`cal-v1`.** Das 4.169.648 linhas, 3.843.641 foram pontuadas e 326.007 ficaram `sem_verdade`, fora dos denominadores.
- **H2.**
  - Em dev, 168 das 172 unidades se formaram; em cal, 68 de 68. "As unidades são (grupo, perfil), na condição pipeline (3 perfis), mais o controle ACM isolado." São 4 por grupo.
  - Na condição pipeline de dev, 125 unidades se formaram, e a análise primária usa 124: uma unidade de `open_weights` se formou sem contrastes, porque todas as famílias foram descartadas (`fechamento_h2.md`, linhas 153–155).
  - Houve 0 execuções com erro e 0 unidades excluídas por falha.
  - 829 consultas "mistas" ficaram fora da comparação primária em dev.
- **C.**
  - No `ctest-01`, uma tradução terminou em falha e o pipeline que dependia dela não foi executado.
  - Por isso um texto do perfil `commercial_t0` ficou com 4 realizações, e algumas estatísticas desse perfil têm denominador 149 (§5.6).
  - No piloto houve 9 falhas e 9 pipelines não executados.
- **Estados distintos** usados neste relatório:
  - **não executado:** previsto e não rodado;
  - **não medido:** a métrica não existe na saída;
  - **não localizado:** a fonte não foi achada;
  - **não aplicável;**
  - **zero:** medido, e o resultado foi 0.


## 5. Resultados por estudo

Cada subseção segue a mesma estrutura: pergunta; configuração e evidência; resultados quantitativos; interpretação; limitações; conclusão restrita.

### 5.1 Estudo A — reconstrução histórica (concluído; exploratório e descritivo)

**Pergunta.**
- As tabelas publicadas do HealDB podem ser rederivadas exatamente a partir das respostas armazenadas do ACM?
- O que varia entre respostas do ACM para o mesmo texto, entre traduções do mesmo texto em português e entre as versões V1 e V2?

**Configuração e evidência.**
- **Insumos:** dumps do REDU, com md5 conferido ("o md5 declarado foi recalculado e confere em 9 de 9"), e 7.447 respostas por versão.
- **Código:** `src/habench/pipeline/` e `src/habench/historical/` em `<main>`.
- **Resultados:** `docs/estudo_a/resultados_estudo_a.json`, `texto_v1.json`, `repro/replay_manifest.json` e o relatório técnico `docs/estudo_a/relatorio_estudo_a.md`, todos em `<main>` @ `44b30ed`.
- **Classificação:** exploratório e descritivo.

**Resultados quantitativos.**

*Rederivação pelo núcleo.* Comparação com os dumps, em todas as colunas:

| versão | tabela | linhas | resultado |
|---|---|---|---|
| V1 | `entity` | 274.010 | igual, inclusive na ordem da chave primária |
| V1 | `trait` | 469.957 | igual |
| V1 | `hd_medication_disease` | 43.194 | igual, com os ids |
| V1 | `hd_medication_disease_extend` | 44.233 | igual, mas a **regra foi inferida** |
| V2 | `entity_icd` | 375.595 | igual |
| V2 | `entity_trait` | 107.543 | igual |
| V2 | `cutoff_audit` | 75.119 | igual, sem `dt_created` |
| V2 | `hd_medication_disease` | 27.861 | igual |

*Replay SQL do commit `405a10c` do HealDB* (MySQL 8.0.33, em Docker, 2026-09-30):
- A primeira execução falhou em silêncio: 744.590 linhas com erro de chave estrangeira, código de saída 0 e nenhuma linha gravada. A correção está registrada como "Correção (`1c505b0`, sessão principal)".
- A segunda execução reproduziu `entity` (274.010 linhas), `trait` (469.957) e `md` (43.194) com ordem igual.
- A única exceção é um valor de `vl_score`, que difere em 1 ULP e está explicado na lista de exceções do manifesto.

*Validação cruzada do núcleo contra o SQL histórico, em 100 configurações sobre dev:*
- Pela comparação estrita (ids, ordem e todas as colunas), "0 de 100 configurações iguais, inclusive a V1".
- Pela chave natural, "100 de 100 configurações" concordam.
- A diferença vem da ordem de leitura sem `ORDER BY`, que afeta ids e desempates do nome do traço principal.

*Texto submetido na V1.* A reconstrução `(P + s + "\n\n" + H + s)[:10000]` confere com os trechos posicionados:
- 235.557 de 235.557 trechos, em 7.189 respostas;
- mas cobre só 36,95% dos caracteres.

O estado da afirmação é `inferido_compativel`, não `rederivado_verificado`.

*Repetibilidade do ACM.* A comparação é feita no nível 2 (conteúdo da extração), entre medicamentos com o mesmo texto submetido:

| execução | versão do ACM | grupos com repetição | medicamentos | pares | pares diferentes | grupos diferentes | limite superior (CP unilateral de 95%) da fração de grupos diferentes |
|---|---|---|---|---|---|---|---|
| V1 | 3.0.0.20231001 | 197 | 600 | 1.554 | 0 | 0 | 0,0151 |
| V2 | 3.2.0.20251001 | 319 | 909 | 1.937 | 0 | 0 | 0,0093 |
| 2024 (`g0327`) | 2.7.0.20231001 | 193 | 591 | 1.547 | 24 | 15 | 0,1172 |

Em 2024, "As 15 diferenças de 2024 estão todas só na ordem do array `Attributes`". Entidades, conceitos, escores e traços são iguais.

*Variação da tradução histórica* (corpus inteiro, por texto em português normalizado; descritivo, D2):
- 516 grupos com repetição (1.890 medicamentos);
- 471 grupos com mais de uma tradução em inglês;
- 2.658 pares de variantes;
- distância de edição: mediana de 30, p90 de 99 e máximo de 3.838 caracteres;
- distância normalizada: mediana de 0,0752 e p90 de 0,2007.

*Contraste V1→V2 de pós-processamento* (dev + cal, 1.368 medicamentos):
- 11.669 chaves de associação na V1 e 12.028 na V2;
- 6.862 aparecem e 6.503 desaparecem;
- histograma de forma (famílias de tabela-verdade com 1, 2, 3 ou 4 conjuntos mínimos suficientes): 1 → 8.699, 2 → 3.676, 3 → 946, 4 → 44;
- 1.302 mudanças não monotônicas;
- 285 tabelas-verdade distintas entre as que mudam.
- Participação de cada fator em algum conjunto mínimo:
  - `sel` 7.821;
  - `occ` 4.644;
  - `trait` 4.483;
  - `icd_thr` 3.096;
  - `ent_thr` 802;
  - `map` 0.
- No corpus inteiro, só como descrição (D2): 34.101 chaves V1, 27.405 que aparecem e 18.284 que desaparecem.

**Interpretação.**
- **Rederivação.** O núcleo reproduz as tabelas publicadas a partir das respostas armazenadas. Nos dados observados, isso sustenta a premissa das vistas rederiváveis (L2-R): a derivação é função das respostas armazenadas.
- **Repetibilidade do ACM.**
  - Nas amostras V1 e V2, não houve variação no nível 2.
  - Na execução de 2024 houve variação, mas só numa parte da resposta que o pós-processamento ignora. Logo, a variação foi real no nível 2 e sem efeito no nível 3.
- **Tradução.** Já variava historicamente; a mediana da distância normalizada é de 7,5%.

**Limitações.**
- A regra de `extend` e o texto submetido na V1 são inferidos.
- A repetibilidade vem de medicamentos distintos com texto igual, não de reexecuções controladas.
- Não ter havido variação em 1.554 pares não implica variação nula na população: o limite superior é 0,0151 para a fração de grupos.
- Igualdade com o dump não mostra que o pipeline histórico estivesse certo.
- O replay mostra reprodutibilidade num ambiente reconstruído, não no ambiente original.

**Conclusão restrita.**
- Com as respostas armazenadas, as tabelas V1 e V2 são reproduzíveis exatamente pelo núcleo e, para `entity`, `trait` e `md` da V1, pelo código histórico.
- Nas amostras observadas, o ACM não variou no conteúdo da extração em V1 nem em V2.
- Não há afirmação aqui sobre determinismo do serviço nem sobre correção das associações.


### 5.2 Estudo B — calibração `cal-v1` (exploratória, na própria amostra de calibração)

**Pergunta.**
- Na partição cal, como M e as linhas de base se comportam em cobertura, risco e abstenção?
- Que valores tomam os estimandos de H1a e H1b?
- Que entradas (`CAL`, `PREC`) o teste confirmatório herda?

**Configuração e evidência.**
- **Lote.** `cal-v1`, com o código `90de134`. Esse código é **anterior** ao congelado (`720f606`) e às correções pós-auditoria (γ4).
- **Cobertura do lote:**
  - os 200 grupos de cal;
  - 4.254 contrastes;
  - 312.783 células executadas, das quais 93.060 equivalentes;
  - 0 erros;
  - "cerca de 10 h para 4.254 contrastes em 8 processos".
- **Pontuação.** 4.169.648 linhas: 3.843.641 pontuadas e 326.007 sem verdade, sobre 192 grupos.
- **Artefatos.** `repro/analysis/cal_cal-v1/*`, `repro/calibration.json` e `repro/analysis/precision_sim.json`, em `<main>`.
- **Classificação.** O rótulo dos artefatos é "exploratório (dev/cal)". O campo `h1a_mode` = "confirmatório" registra o **modo fixado para o teste**, não uma classificação deste lote.
- **Equivalência com o código congelado.**
  - Foi conferida em 108 contrastes de cal, rodados com o código congelado:
    - verdades: 108 iguais;
    - registros: 10.669 iguais e 20 diferentes com explicação (ordem de handles do BugDoc).
  - As entradas de identificação diferem em 169 (`ident`) e 193 (`ident_k0`), como esperado ("Entradas de identificação diferentes: 169 em `ident`, entre o orçamento por relógio e o por trabalho").

**Resultados quantitativos.**

*Métodos, região primária* (vista L2-M, capacidade R-A, orçamento b = 16, todas as origens e famílias; 17.695 consultas elegíveis em 189 grupos):

| método | cobertura sustentada [IC] (n/N) | cobertura bruta (n) | risco comprometido [IC] (n/N) | risco seletivo (n/N) |
|---|---|---|---|---|
| M (`m`) | 0,864 [0,850; 0,878] (15.297/17.695) | 0,864 (15.297) | 0,000 (0/15.297) | 0,000 (0/15.297) |
| M leniente | 0,864 (15.297/17.695) | igual a M | igual a M | igual a M |
| B3 | 0,810 [0,798; 0,822] (14.337/17.695) | 0,984 (17.411) | 0,177 [0,165; 0,188] (3.074/17.411) | 0,177 (3.074/17.411) |
| BugDoc | 0,668 [0,656; 0,680] (11.815/17.695) | 0,999 (17.677) | 0,332 [0,319; 0,343] (5.862/17.677) | 0,332 (5.862/17.677) |
| B2 | 0,000 (0/17.695) | 0,970 (17.166) | 1,000 (15.917/15.917) | 0,927 (15.917/17.166) |
| B1 | 0,000 (0/17.695) | 0,959 (16.973) | 1,000 (13.181/13.181) | 0,777 (13.181/16.973) |
| B0 | 0,000 (0/17.695) | 0,000 (0) | não aplicável (nenhuma resposta categórica) | não aplicável |

![Figura 1 — `cal-v1`, região primária (L2-M × R-A, b = 16): cobertura sustentada e risco comprometido por método, com os valores da tabela acima (`metrics.csv`). B0 fica de fora por não dar resposta categórica. Calibração exploratória, na própria amostra.](figuras/fig_b_metodos.png)

*Por origem do cenário* (mesma região):

| método | real: cobertura (n/N) | real: risco comprometido | semissintético: cobertura (n/N) | semissintético: risco comprometido |
|---|---|---|---|---|
| M | 0,922 (12.262/13.300) | 0,000 (0/12.262) | 0,691 (3.035/4.395) | 0,000 (0/3.035) |
| B3 | 0,914 (12.154/13.300) | 0,078 (1.033/13.187) | 0,497 (2.183/4.395) | 0,483 (2.041/4.224) |
| BugDoc | 0,873 (11.617/13.300) | 0,125 (1.665/13.282) | 0,045 (198/4.395) | 0,955 (4.197/4.395) |

*Abstenções de M.* São 2.398 ao todo, todas por orçamento esgotado: 1.348 desnecessárias e 1.050 apropriadas.

*Controle nulo* (contrastes N). O máximo, entre os 7 métodos, de grupos com atribuição falsa foi 0 de 192. O máximo de atribuições falsas foi 0 em 576 contrastes. Zero na amostra não é risco zero: as saídas do `cal-v1` não trazem o limite CP por grupo (§4.3).

*Capacidade de replay limitada* (R-C, b = 16):
- M estrito cobre 0,169 em L2-M e 0,188 em L2-R, com risco 0.
- M leniente cobre 0,769 e 0,714, com risco comprometido de 0,008 e 0,062.
- Em L1 × R-C:
  - M estrito não dá nenhuma resposta categórica (cobertura bruta de 0,000);
  - M leniente responde em 0,685 das consultas (1.947/2.841), com risco comprometido de 1,000: todas as respostas comprometidas estão erradas ou são indevidamente exclusivas.

*Estimandos* (`estimands.csv`; exploratórios):

| estimando | estimativa [IC] | p | consultas | grupos | observação |
|---|---|---|---|---|---|
| H1a, b = 16 (primário) | 0 | — | 12.306 | 187 | identidade por construção: Δ ≡ 0 em b = 16, 32 e 64. Entra no Holm com p = 1 (DP-8) |
| H1b conjunto | 0,468 [0,458; 0,476] | 0,00049975, o piso 1/(B + 1) do bootstrap | 7.005 | 188 | guarda aprovada pelo critério do código (Δ risco = 0; p97,5 do bootstrap = 0, degenerado com zero eventos, e o protocolo diz: "Nunca usar bootstrap degenerado como prova de risco zero (P§11.3)"); \|Q_ind\| = 458 com e 1.959 sem evidência |
| H1b, sensibilidade com `indeterminado` contado como não coberto | 0,481 | — | 9.022 | 188 | — |
| H1b, estrato "divergência" | 0,950 [0,933; 0,966] | — | 3.448 | 188 | secundário |
| H1b, estrato "perda de replay" | 0 | — | 3.557 | 187 | identidade por construção |
| H1b com K = ∅ | não executado | — | — | — | "K = ∅ unavailable: 286719 rows identified over U without their ident_k0 twin (wall-clock identification budget)" |
| H2 | não executado | — | — | — | entra no Holm com p = 1 |

**Atenção.** O `primary.csv` traz para H1b a decisão "rejeitada". É um **ensaio exploratório do Holm** sobre cal, a mesma partição que fixou `CAL` e `PREC`. **Não é achado** e não deve ser citado como rejeição de hipótese.

*Entradas herdadas pelo teste:*
- **`CAL`** (`repro/calibration.json`, commit `3e74555123086ba379c8dc20755e10434316b526`). M estrito e leniente cobrem 0,889 (21.892/24.612), com risco 0, em 187 grupos. A região não é a da tabela de métodos: o campo `region` junta as vistas L2-R e L2-M, nas famílias F, M, O e X, sem as subfamílias X(i) e X(iii).
  - O arquivo também registra 48.890 consultas no total. O denominador da cobertura é só o das consultas Q_c.
  - Os dois rigores empatam; fica `m`.
- **`PREC`** (`precision_sim.json`). O menor n com potência ≥ 0,8 é 100 grupos, e o n esperado de teste é 561.
  - Com correlação intragrupo (ICC) de 0,05, a potência em 600 grupos cai para 0,715.
  - Com ICC de 0,2, cai para 0,260.

**Interpretação.**
- **M contra B3, na região primária.** M teve cobertura sustentada maior que a de B3 e risco comprometido 0. B3 respondeu quase tudo, mas com risco de 0,177.
- **Onde estão as diferenças.** Concentram-se nos cenários semissintéticos:
  - a cobertura de M cai de 0,922 (real) para 0,691;
  - o risco de B3 sobe de 0,078 para 0,483;
  - o de BugDoc, de 0,125 para 0,955.
- **Linhas de base sem atribuição.** B1 e B2 respondem quase sempre, mas nunca de forma sustentada. B0 não atribui.
- **Replay limitado (R-C).** O risco de M deixa de ser 0 quando o rigor é relaxado. O risco 0 depende do rigor de verificação e da capacidade de replay.
- **Cobertura alta com risco alto não é bom resultado:** é o caso de B1, B2 e, nos semissintéticos, de B3 e BugDoc.

**Limitações.**
- **Dentro da amostra.** A mesma partição cal fixou `CAL` e `PREC` e produziu estes números. Eles não estimam o desempenho no teste.
- **Código anterior ao congelado.** O código é `90de134`, não o congelado. A equivalência foi verificada só em 108 contrastes.
- **Orçamento por relógio.** O orçamento de identificação de U foi por relógio: "1.356 das 1.740 expansões calculadas" foram cortadas por tempo. Isso torna parte da identificação dependente da máquina.
- **Oráculo do próprio projeto.** O risco de M é medido contra esse oráculo, e as regras do dummy de M formam um subconjunto (D8.6). Risco 0 aqui não é evidência independente de correção, nem limite para a população: não há CP por grupo nas saídas.
- **Origem inferível.** A origem do cenário é inferível (D8.1).
- **Universo não identificado.** A sensibilidade K = ∅ ficou indisponível. Nota do `estimands.csv`: "K = ∅ unavailable: 286719 rows identified over U without their ident_k0 twin (wall-clock identification budget)".
- **Grupos de cada análise:**
  - 200 na partição;
  - 192 pontuados;
  - 189 na tabela de métodos;
  - 188 em H1b;
  - 187 em H1a e na calibração.

  São subconjuntos com consultas elegíveis em cada análise (§10.4).

**Conclusão restrita.** Em cal, dentro da amostra e com código anterior ao congelado:
- M estrito obteve a maior cobertura sustentada entre os métodos (empatado com M leniente), sem resposta comprometida errada contra o oráculo do projeto;
- as linhas de base com alta cobertura bruta tiveram risco alto.

Nada disso é teste de hipótese.

### 5.3 Estudo B — teste confirmatório `test-v1` (aberto; não executado; sem resultados)

**Pergunta.** Testar H1a, H1b e H2 nos 600 grupos selados de teste, com Holm a α = 0,025 (§2.4).

**Configuração e evidência.** Protocolo v1.0 e código `720f606`. Os logs estão em `<HAB_DATA_DIR>/b-test-v1/logs/`; o registro narrativo, em `docs/campanha/execucoes.md`.

| etapa | estado | instante (2026-10-14, -03) | evidência |
|---|---|---|---|
| configuração e passo 0 | feito | 08:08–08:25 | SHA-256 do protocolo conferido; teste fechado; `require_open` levantou `SealedError`; suíte `1.054 passed` em 121,47 s; `-m dumps` `49 passed` em 899,21 s |
| registro externo do protocolo | feito pela sessão, por delegação explícita | ~09:06 (12:06:10Z) | gist secreto no GitHub, que a conta que o criou pode editar ou apagar; URL omitida |
| abertura (`unseal.json`) | feita pela sessão, por delegação explícita | antes de 09:10 | `habench.seal status` = `test: OPEN` |
| agendamento | feito | — | lançador por ondas, 3 ondas previstas e "~30–35 h" de máquina |
| lançamento da onda 0 | feito | 09:10:19 | `waves.tsv`: 8 linhas `start` e 0 linhas `end` |
| início efetivo | **sem evidência de trabalho** | — | os 8 logs de shard e o do lançador somam **0 bytes** |
| cancelamento | feito a pedido da pessoa responsável | 09:14:24 | `execucoes.md`, linha 836 |
| coleta, pontuação e análise | **não executadas** | — | não existe verdade, vista nem execução de teste em `HAB_DATA_DIR` |

**Resultados quantitativos.** Nenhum. Não há métrica do teste, e nenhuma foi lida.

**Interpretação.** O portão aberto e o processo lançado **não demonstram execução**. Nenhuma hipótese confirmatória foi testada.

**Limitações.**
- O portão segue aberto ("o portão segue `test: OPEN`") sem execução correspondente.
- A abertura e o registro externo foram feitos pela sessão, por delegação explícita da pessoa responsável. O protocolo os previa como atos dela.
- O registro externo é um gist secreto, prova mais fraca que um registro no OSF ou no Zenodo.
- Os 150 grupos do `ctest-01` foram sorteados entre os 600 de teste do B depois da abertura (§5.6).

**Conclusão restrita.** O Estudo B não tem resultado confirmatório. Uma nova execução depende de decisão da pessoa responsável.


### 5.4 Fase H2 — reexecuções de referência (exploratória; dev/cal; congelada)

**Pergunta.** Dar ao método reexecuções de referência, na vista L3, reduz as atribuições falsas sem perda de cobertura além de 2 pontos percentuais?

**Configuração e evidência.**
- **Método.** MV_θ é M mais uma política de variabilidade: responde `compativel_com_variabilidade` quando ao menos θ das referências sob a configuração x0 reproduzem o estado de x1.
- **Dados.** Realizações do `pilot-01` reaproveitadas offline: 43 grupos dev e 17 cal, sem chamadas pagas. A unidade é (grupo, perfil).
- **Região primária.**
  - MV_θ* com L2-R contra L3-R;
  - capacidade R-A e b = 16;
  - condição pipeline completo;
  - os 3 perfis agregados;
  - inferência por grupo.
- **Fontes.** `repro/calibration_h2.json`, `repro/analysis/h2_devcal/*`, `repro/analysis/h2_precision_sim{,_literal}.json`, `docs/campanha/resultados_h2_devcal.md` e `docs/campanha/fechamento_h2.md`, todas em `h2-close` @ `9ca2df1` (tag `h2-exploratory-freeze-v1`).

| lote | partição | unidades (formadas) | contrastes | execuções | erros |
|---|---|---|---|---|---|
| `h2-smoke-cal` | cal | 8 (8) | 131 | 655 | 0 |
| `h2-cal-v1` | cal | 68 (68) | 809 | 4.045 | 0 |
| `h2-dev-v1` | dev | 172 (168) | 2.094 | 15.291 | 0 |

**Consistência e reprodução.**
- MV em L2 coincide com M em L2: 809/0 (cal) e 2.094/0 (dev), em comparações/divergências.
- M aparece como parte de MV em L3: 18.453/0 e 76.002/0.
- O lote de fumaça reconstruído do zero saiu idêntico: verdade 1.318/1.318 e saídas 655/655.

**Resultados quantitativos.**

*Calibração de θ em cal* (`h2-cal-v1`, |Q_c| = 704, alvo: risco comprometido "de campanha" ≤ 0,05):

| θ | cobertura (n/704) | risco comprometido de campanha (n/N) | risco comprometido S§10.2 (n/N) | FA por consulta (n/N) | FA por contraste N (n/N) |
|---|---|---|---|---|---|
| 1 | 0,812 (572) | 0,089 (60/677) | 0,095 (60/632) | 0/3.454 | 0/153 |
| 2 | 0,844 (594) | 0,084 (57/675) | 0,059 (37/631) | 20/3.454 | 7/153 |
| 3 | 0,866 (610) | 0,085 (57/671) | 0,027 (17/627) | 40/3.454 | 13/153 |
| sem política (M em L2-R) | 0,889 (626) | 0,066 (44/670) | 0,000 (0/626) | 44/3.454 | 16/153 |

**Escolha de θ.**
- Nenhum θ atingiu o alvo: a lista de admissíveis é vazia.
- θ* = 3 saiu pelo **recuo** pré-declarado (DP-7), o θ mais estrito.
- Em 1.000 ressorteios, θ* = 3 em 87,6% e θ* = 2 em 12,4%.
- Nenhum θ foi admissível em 775 dos 1.000.

*Primária em dev* (`h2-dev-v1`):
- 124 unidades em 43 grupos;
- |Q_c| = 2.522, em 39 grupos com Q_c.

| quantidade | procedimento (A): reamostragem estável (desvio máx. 0,00029) | procedimento (B): instável (desvio 0,0066), B = 10.000 |
|---|---|---|
| FA_u em L2 → L3 | 0,1774 → 0,1774 | igual |
| (i): Δ_i | 0, identidade, p_i = 1 | 0, IC [0,0000; 0,0397], p_i = 0,186 |
| cobertura em L2 → L3 | 0,8236 → 0,8140 | igual |
| (ii): Δ_ii | −0,0095, IC [−0,0241; 0,0000], p_ii = 0,067 | −0,0095, IC [−0,0346; −0,0029], p_ii = 0,335 |
| p_H2 = max(p_i, p_ii) | 1 | 0,335; com B = 2.000, 0,340 |
| grupos com perda de cobertura | 3 | igual |
| grupos com alguma FA | 12/43 nos dois braços; CP superior para L3 de 0,437 | igual |

*Secundárias em dev* (mesma região; `comparisons`):

| métrica | L2 | L3 | L3 − L2 [IC] |
|---|---|---|---|
| FA por consulta | 0,0891 (1.232/13.822) | 0,0706 (976/13.822) | −0,0185 [−0,0336; −0,0001] |
| FA por contraste N | 65/371 | 65/371 | 0 |
| cobertura de Q_v | 0,000 (0/1.278) | 0,206 (263/1.278) | 0,206 |
| risco comprometido de campanha | 0,372 (1.232/3.309) | 0,302 (1.002/3.318) | — |
| risco comprometido S§10.2 | 0,0000 (0/2.077) | 0,0125 (26/2.079) | 0,0125 |

- **Origem das FA.** Em L2, M atribui 1.232 das 1.278 consultas de Q_v ao handle ρ, como `explicacao_verificada`. Isso é `errado`.
- **Concentração.** A mudança de ruído se concentra em poucos grupos: "14 dos 43 grupos têm alguma consulta de Q_v; os 5 maiores têm 396, 312, 199, 167 e 111 (93% do total)".
- **Controle do ACM isolado.**
  - Nenhum grupo teve FA em L3: 0 de 43 em dev e 0 de 17 em cal.
  - Os limites CP superiores são 0,082 e 0,195.
- **Concordância entre blocos (diagnóstico).**
  - Pela definição implementada no código: 0,973–0,991 em dev e 0,985–0,999 em cal.
  - Pela letra do spec §12, segundo a errata E-7: "dão 0,772–0,879 em dev e 0,773–0,950 em" cal.
  - As duas definições dão números diferentes e nenhuma é decisória.

*Simulação da regra de decisão* (n = 150 grupos, R = 10.000 réplicas por nulo; tolerância do erro tipo I de 0,0281):

| nulo | erro tipo I com (A), marginal (decisório) | (A), literal | (B), marginal | (B), literal |
|---|---|---|---|---|
| (i) | 0,0000 | 0,0000 | 0,0000 | 0,0000 |
| (ii) difuso | 0,2541 | 0,2342 | 0,0000 | 0,0000 |
| (ii) concentrado K = 4 | 0,2521 | 0,2558 | 0,2389 | 0,2413 |
| (ii) concentrado K = 6 | 0,2384 | 0,2421 | 0,1813 | 0,1856 |
| (ii) concentrado K = 12 | 0,1565 | 0,1607 | 0,0546 | 0,0558 |
| (ii) concentrado K = 25 | 0,0947 | 0,0972 | 0,0027 | 0,0028 |
| (ii) concentrado K = 50 | 0,0913 | 0,0913 | 0,0000 | 0,0000 |

**Potência e cobertura dos ICs no cenário de planejamento.**
- Potência:
  - com (A), 1,000 para (i) e 1,000 para (ii);
  - com (B), 0,643 para (ii);
  - no cenário sem perda de cobertura, a potência de (ii) é 0,000.
- Cobertura dos ICs, para nominal de 0,95:
  - com (A), 0,930 para Δ_i e 0,882 para Δ_ii;
  - com (B), 0,835 e 0,022.
- Pelo cálculo analítico, com zero eventos o p de (ii) é 0,0483 em n = 150; são precisos 183 grupos para rejeitar.
- A recomendação gravada é: classificação "exploratória", reamostragem "A", `type1_ok` = não e `power_ok` = sim.

**Auditorias e congelamento.**
- **U4**, sobre `ebb94e0`: "Candidato com correções. Nenhum achado bloqueante ou importante.". Custo de US$ 10,3358.
- **Revisão independente do fechamento**, sobre `dba98e4`: "Candidato com correções. 0 bloqueantes, 1 importante e 5 menores". Custo de US$ 11,0315. A própria revisão diz: "Este veredito não cria congelamento."
- **Aceitação final.** Foi feita pela sessão principal em `d5e9840`; o manifesto do congelamento está em `9ca2df1`, com a tag de 2026-10-14.
- **O que o fechamento declara** (§16.2):
  - "H2 permanece exploratória.";
  - "θ* = 3 é recuo operacional, não limiar certificado.";
  - "p_H2 = 1 não demonstra ausência de efeito.";
  - "O problema de erro tipo I permanece.";
  - "O congelamento não converte resultados exploratórios em confirmatórios.";
  - "O commit final não foi auditado independentemente.".

**Interpretação.**
- **(i): nenhuma diferença observada por unidade.** A fração de unidades com alguma FA foi a mesma nos dois braços, com 12 de 43 grupos afetados.
- **FA por consulta: queda secundária.** A FA por consulta variou −0,0185 (−21% em relação ao valor em L2). Essa é uma medida secundária, por consulta: **efeito por consulta não é efeito por grupo**, e o critério primário é por unidade.
- **(ii): não inferioridade não demonstrada.** A perda de cobertura estimada é pequena, mas a não inferioridade a −0,02 não foi demonstrada. Com (A), o IC vai até −0,0241, abaixo de −0,02.
- **p_H2 = 1.** Resulta da identidade em (i) e não demonstra ausência de efeito.
- **Simulação.** Com (A), o teste de (ii) rejeita nulos verdadeiros em 9% a 26% das réplicas, somadas as definições marginal e literal. Por isso, com essa regra, nem um p pequeno teria valor confirmatório.
- **Cobertura alta com risco alto.** Em dev, M em L2 tem cobertura alta, mas risco comprometido de campanha de 0,372. **Cobertura alta com risco alto não é bom resultado.** L3 reduz esse risco, ao custo de um risco S§10.2 maior que zero.

**Limitações.**
- **Só dev/cal.** As realizações vêm do piloto, sem coleta própria.
- **θ* por recuo.** Não é limiar certificado.
- **Erro tipo I e ICs.** Com (A), o erro tipo I ficou acima da tolerância em todos os nulos de (ii); com (B), nos concentrados com K = 4, 6 e 12. A cobertura dos ICs ficou abaixo da nominal.
- **Canal de isolamento.** "Canal aberto em dev/cal e não realizado": o processo do método podia ler `docs/`, `repro/`, `src/` e metadados `os.stat` sob a raiz da verdade em dev/cal. Não há registro de que isso tenha sido usado.
- **Ramo P§9.2.** "No ramo de P§9.2, a regra implementada mantém a saída de M onde a letra pede ampliar a região de inconclusão".
- **U2 e poucos eventos.** "U2 cobre só zero eventos": "poucos eventos" fica sem tratamento.
- **Patches.** "Os patches de integração são preparados e não aplicados".
- **Erratas.** Há erratas E-1 a E-11 no fechamento. Uma delas, a E-7, é a da definição da concordância por blocos.
- **Sem auditoria independente do commit final.** Itens não refeitos depois da revisão:
  - a simulação literal a partir do código;
  - o mutante A-2;
  - o `verify_release` em `study-c`;
  - a suíte padrão.

  A última suíte registrada é a de `4d75e6a` (§6.1).

**Conclusão restrita.**
- Em dev/cal, as referências de L3 não reduziram a fração de unidades com atribuição falsa. A cobertura caiu pouco, sem não inferioridade demonstrada.
- A regra de decisão planejada não controla o erro tipo I nos nulos simulados: com (A), em nenhum nulo de (ii); com (B), não nos concentrados com K = 4, 6 e 12.
- H2 permanece exploratória e não foi testada no teste do B nem no C.


### 5.5 Estudo C — execuções preliminares e piloto (exploratórios)

**Pergunta.**
- O harness consegue chamar os serviços com custo controlado?
- Qual é a ordem de grandeza da variação do ACM, da tradução e do pipeline completo em dev/cal?

**Configuração e evidência.**
- **Planos.** O congelado previa us-east-2. O piloto e o teste usaram o plano geográfico em us-west-2.
- **Registro.** Tabela de execuções em `docs/campanha/execucoes.md`, linhas 30–42.
- **Artefatos.** `<HAB_DATA_DIR>/campaign/<run_id>/` e o ledger.

| run | data | resultado registrado | US$ no ledger |
|---|---|---|---|
| `smoke-01` | 2026-09-30 | "100/100 falhas `SubscriptionRequiredException`": conta sem assinatura do ACM | 0,4875, pior caso das falhas |
| `canary-bedrock-01` | 2026-09-30 | "3/3 falhas `AccessDeniedException`": conta em verificação | incluído na soma abaixo |
| `probe-01` a `probe-04` | 2026-09-30 a 10-01 | ACM sem assinatura e depois ok ("ACM: ok (HTTP 200, `ModelVersion` 3.3.0.20251001, 986 ms)"); Bedrock limitado por throttling | incluído na soma abaixo |
| `smoke-02` | 2026-10-01, us-east-2, só ACM | "100/100 ok, 1 tentativa cada; `ModelVersion` 3.3.0.20251001; latência mediana de 1,07 s" | 0,4875 |
| `probe-05`, `canary-bedrock-02` | 2026-10-12, us-west-2 | "2/2 ok." e "3/3 ok, 1 tentativa cada" | 0,00106786 os dois |
| `pilot-01` | 2026-10-12 a 10-13, us-west-2 | "4.182/4.200 ok. 9 falhas `ConnectionClosedError`" | 11,5689624 |

Soma no ledger até 2026-10-01, de `smoke-01` a `smoke-02`: US$ 0,995874.

**Resultados quantitativos.**

*`smoke-02`: 20 textos × 5 chamadas ao ACM, mesmo texto.*
- **Entre si.** 0 dos 200 pares diferiram no nível 2.
- **Contra as respostas publicadas da V2.**
  - O texto submetido é igual em 20/20, e o nível 2 em 0/20.
  - A `ModelVersion` mudou de 3.2.0.20251001 para 3.3.0.20251001.
  - Trechos iguais em 12/20 (Jaccard médio de 0,947).
  - Código principal igual em 16/20; todos os códigos iguais em 13/20.
  - 386 entidades nos dois lados.
  - Diferença média absoluta de escore de 0,142.

*`pilot-01`: 60 textos (43 dev e 17 cal) × 3 perfis × 10 realizações.*

**Contagens de chamadas:**
- 4.200 chamadas previstas e 4.191 tentativas, sem retentativas;
- 4.182 ok;
- 9 falhas `ConnectionClosedError`, na primeira chamada Bedrock de alguns blocos;
- 9 pipelines não executados por dependerem dessas traduções.

**Variação observada:**
- **ACM isolado.** 0 de 60 textos variaram nos níveis 1, 2 e 3; o limite superior pela regra dos três (3/60), não por CP, é 0,05. Na mesma entrada dentro do pipeline, 0 de 258 grupos variaram.
- **Tradução.** Variou em 56, 37 e 50 dos 60 textos. As médias de saídas distintas foram 7,87, 3,47 e 4,75 em 10 realizações.
- **Temperatura 0 contra padrão.** O perfil com temperatura 0 teve menos saídas distintas em 51 textos, o mesmo número em 9 e mais em 0.
- **Pipeline completo.** O conjunto de decisão variou em 38, 21 e 29 dos 60 textos.
  - Pares diferentes no nível 3: 1.178/2.682, 529/2.673 e 776/2.664.
  - Entre pares com a mesma entrada para o ACM, 0 diferiram.
- **Concordância por bloco** (definição do piloto, 10 blocos):
  - decisão V2: 0,52–0,59, 0,77–0,82 e 0,66–0,74;
  - tradução: 0,14–0,17, 0,55–0,59 e 0,35–0,40.
  - Pela definição (f1) do pré-registro, calculada depois sobre o piloto: "A(b) vai de 0,716 a 0,777 (`commercial`), de 0,863 a 0,889 (`commercial_t0`) e de 0,798 a 0,826 (`open_weights`)".

**Interpretação.**
- Em dev/cal, a variação do pipeline vem da tradução.
- Com a mesma entrada, o ACM não variou em nenhum caso observado.
- A temperatura 0 reduziu a variação da tradução, mas não a eliminou.

**Limitações.**
- Amostra pequena, de 60 textos.
- As falhas se concentram no início dos blocos.
- A região que atendeu não é conhecida.
- O log de proveniência da comparação do piloto (`pilot-01.compare.log`) tem 0 B.

**Conclusão restrita.** O harness funcionou com custo registrado. O piloto motivou a fase H2 e serviu de comparação harmonizada para o teste.

### 5.6 Estudo C — campanha de teste `ctest-01` (descritivo pré-registrado)

**Pergunta.** Nos textos do teste, quanto variam entre execuções repetidas, por perfil:
- o ACM isolado;
- a tradução isolada;
- o pipeline completo?

O pré-registro diz: "Sem H2, o Estudo C não tem hipótese confirmatória.". Os resultados são **estimativas descritivas pré-registradas**. Pré-registrar não torna o estudo confirmatório.

**Configuração e evidência.**
- **Pré-registro v1.0.** SHA-256 `a5735783…744d`, com texto e scripts em `study-c` @ `4767701` e congelamento formal em `9a1f87e`. Registro externo em gist secreto, criado pela sessão por delegação (URL omitida).
- **Liberação.** O registro foi escrito pela sessão por delegação explícita, mas o pré-registro previa que o registro fosse criado pela pessoa responsável e que a sessão nunca o criasse nem preenchesse (linha 65). O `execucoes.md` chama isso de desvio de procedimento quanto a quem executa. Autorização: "adicional A = US$25 e teto cumulativo de 12,565904 + 25 = US$37,565904".
- **Amostra.** "150 dos 600 grupos, nenhum rejeitado". São 150 textos, um por grupo, sorteados por estrato entre os 600 de teste do B, depois da abertura do B.
- **Execução.**
  - Agenda de 5.250 chamadas: 750 do ACM isolado, 2.250 traduções e 2.250 pipelines.
  - Lançamento às 09:39:57 (12:39:57Z) de 2026-10-14; `run.json` com `kind` = test e `region` = us-west-2.
  - "de 09:39:57 a 16:26:27, ou 6 h 46 min, contra as ~4,45 h previstas".
- **Análise única.** `analise_estudo_c.py` (`script_sha256` `a2cdb2db0393695a5e440d1cf1f65f1e4d12f30b8ebbd3c32925815bc0136da0`), executado uma vez, com saída `analysis_estudo_c.json`.
  - Bootstrap por texto, com B = 2.000 e `PCG64(20260930)`.
  - ACM: uma só `ModelVersion` (3.3.0.20251001).

*Contabilidade das chamadas* (`09-status-final.log`, bloco `execution` da análise e watchdog):

| estado | contagem | observação |
|---|---|---|
| previstas na agenda | 5.250 | soma de ok, falhas e não executadas no estado final |
| executadas até estado terminal | 5.249 | uma por chamada prevista executada |
| tentativas | 5.254 | inclui 4 `ThrottlingException` que pararam o runner e 1 `ConnectionClosedError` repetida com sucesso após 5 s |
| ok | 5.248 | ACM isolado 750; pipeline 2.249; tradução 2.249 |
| falha terminal | 1 | `ModelErrorException` (HTTP 424) numa tradução `commercial_t0` |
| não executada | 1 | o pipeline que dependia dessa tradução |
| tentativas interrompidas | 0 | — |
| chamadas fora da campanha | `run_id` com tentativas no ledger em 2026-10-14 (UTC): ctest-01 | — |

*Segmentos do runner* (watchdog; 5 inícios e 4 paradas, todas por throttling em `translate|open_weights` no início de um bloco):

| segmento | início (UTC) | fim (UTC) | tentativas |
|---|---|---|---|
| 1 | 12:39:57 | 12:43:39, parada | 176 |
| 2 | 13:45:01 | 14:06:23, parada | 952 |
| 3 | 15:07:30 | 15:34:25, parada | 1.082 |
| 4 | 16:35:33 | 18:00:13, parada | 2.066 |
| 5 | 19:01:14 | 19:26:27, fim normal | 978 |
| **total** | | | 5.254 |

- **Retomadas.** Cada retomada foi feita após cerca de 1 h, como manda o §3.7.
- **O que o §3.7 prometia** ("As chamadas executadas depois de uma retomada ficam marcadas pelo instante registrado em `execucoes.md` e pelas atividades `campaign.attempt_interrupted`. Há uma sensibilidade que as exclui."):
  - **marcação pelo instante:** existe. O `execucoes.md` registra: "O instante da retomada marca as chamadas posteriores a ela.";
  - **atividades `attempt_interrupted`:** não verificadas, porque o `prov.jsonl` fica fora da leitura deste relatório. O estado final traz `interrupted_attempts` = 0;
  - **sensibilidade que as exclui:** não existe. O `execucoes.md` registra: "O script congelado não a implementa".

  A sensibilidade é **não executada**, não "resultado igual a zero".

**Resultados quantitativos** (150 textos, salvo indicação).

*(a) Pares de realizações do pipeline com conjuntos de associações V2 diferentes* (média sobre textos):

| perfil | estimativa | IC |
|---|---|---|
| `commercial` | 0,288 | [0,229; 0,347] |
| `commercial_t0` | 0,091 | [0,059; 0,126] |
| `open_weights` | 0,189 | [0,139; 0,239] |

*(b) ACM.*
- **ACM isolado.** 0/150 textos variaram no nível 1, 0 no nível 2, 0 no nível 3, 0 no conjunto de decisão V2 e 0 no conjunto V1.
- **Dentro da mesma versão** do modelo, o resultado foi o mesmo.
- **Mesma entrada dentro do pipeline.** 0 de 150 textos variaram, em 471 grupos de mesma entrada.
- **Limite.** O limite CP superior para a fração de textos com variação é 0,0243 em cada caso.

*(c) Tradução isolada:*

| perfil | textos com variação (exata) | com espaços colapsados | distância normalizada média [IC] | mediana das medianas (caracteres) |
|---|---|---|---|---|
| `commercial` | 144/150 (0,960) | 144 | 0,0606 [0,0549; 0,0664] | 21,75 |
| `commercial_t0` | 86/150 (0,573) | 85 | 0,0107 [0,0082; 0,0134] | 0,00 |
| `open_weights` | 103/150 (0,687) | 103 | 0,0257 [0,0212; 0,0305] | 5,00 |

![Figura 2 — `ctest-01` (150 textos de teste; descritivo): por perfil, a fração de textos cuja tradução isolada variou (c) e a estimativa (a) com o IC do script. O ACM isolado não variou (0/150) e não aparece. As duas medidas têm unidades diferentes (textos e pares de realizações).](figuras/fig_c_perfis.png)

*(d) `commercial_t0` contra `commercial`, em número de saídas distintas de tradução.*
- Menos em 0,900 dos textos, IC [0,847; 0,947].
- Igual em 0,100, IC [0,053; 0,153].
- Mais em 0,000, ou 0/150. O IC do bootstrap é degenerado. O limite CP para 0/150, 0,0243 (o mesmo de (b)), foi calculado no relato, fora do script.

*(e) Comparação harmonizada com o piloto* (as mesmas estatísticas; o piloto tem 60 textos dev/cal e 10 realizações, o teste 150 textos e 5):

| estatística | perfil | teste | piloto |
|---|---|---|---|
| pares com conjunto V2 diferente | `commercial` / `commercial_t0` / `open_weights` | 0,288 / 0,091 / 0,189 | 0,437 / 0,199 / 0,297 |
| pares com conjunto V1 diferente | idem | 0,098 / 0,023 / 0,071 | 0,251 / 0,121 / 0,191 |
| pares de tradução diferentes | idem | 0,865 / 0,386 / 0,537 | 0,847 / 0,432 / 0,629 |
| tradução variou nas 5 realizações | idem | 0,960 / 0,570 / 0,687 | 0,912 / 0,574 / 0,797 |
| decisão V2 da avaliação vista entre as 3 referências | idem | 0,827 / 0,966 / 0,933 | 0,692 / 0,896 / 0,837 |
| ACM isolado, pares diferentes | — | 0,000 | 0,000 |

- Em (e), "variou nas 5" para `commercial_t0` usa 149 textos, por causa do texto com 4 realizações. Por isso difere de (c), que usa 150.

*(f1) Concordância entre blocos, primária do C* (definição da letra do spec_h2 §12, base V1):
- **Pipeline, por perfil.** Intervalo de A(b) nos 5 blocos:
  - `commercial` 0,883–0,915;
  - `commercial_t0` 0,975–0,980;
  - `open_weights` 0,927–0,932.
- **Perfis juntos.** 0,929–0,940. Por bloco: 0,940, 0,929, 0,937, 0,935 e 0,939, com 450 unidades (449 no terceiro bloco).
- **ACM isolado.** 1,000 em todos os blocos.
- **Conferência do corpo bruto.** Em 0 de 2.999 respostas, a decisão V1 sobre o nível 2 difere da decisão sobre o corpo bruto; no piloto, 0 de 2.391.

*(f2)* Estado "not_executed". Motivo registrado: a análise de `h2_batch` exige um lote H2 sobre o teste, e o C não tem esse lote.

*(f3) Concordância entre blocos da tradução:*
- perfis juntos: 0,393–0,412;
- `commercial` 0,118–0,145;
- `commercial_t0` 0,592–0,635;
- `open_weights` 0,453–0,475.

**Interpretação.**
- **ACM.** Não houve variação do ACM na amostra (0/150, CP ≤ 0,024). Isso **não prova** determinismo do serviço, nem fora da versão 3.3.0.20251001 e da janela de 2026-10-14.
- **De onde vem a variação.** A do pipeline acompanha a da tradução: é maior em `commercial`, menor em `commercial_t0` e intermediária em `open_weights`.
- **Temperatura 0.** Reduziu a variação na maioria dos textos, sem eliminá-la.
- **Teste contra piloto.** A variação do pipeline foi menor no teste que no piloto. As partições, o número de realizações e o período diferem, e a diferença não foi testada.
- **Agregados não dizem correção.** Concordância com a V2 ou entre realizações não diz nada sobre correção clínica.

**Limitações.**
- **Sem hipótese confirmatória:** (f2) e a sensibilidade do §3.7 não foram executadas.
- **Uma versão do ACM e uma janela de 6 h 46 min.** Região de atendimento desconhecida. O Bedrock devolve só o id pedido, então mudanças internas do modelo não seriam visíveis.
- **Acesso prévio aos dados.** "a sessão principal leu a coluna `stratum` das 600 linhas de teste" (2026-10-13). Além disso, os textos foram sorteados depois da abertura do B.
- **Limites CP fora do script.** "Os limites CP de (d), (e) e (f1) não estão na saída do script."
- **Retomadas.** As 4 retomadas mudam o espaçamento entre blocos previsto, e a sensibilidade que as trataria não existe.

**Conclusão restrita.** Nos 150 textos do teste, em 2026-10-14:
- o ACM isolado não variou;
- a tradução por LLM variou na maioria dos textos;
- a variação da tradução se propagou às associações V2 em 9% a 29% dos pares de realizações, conforme o perfil.

São estimativas descritivas pré-registradas, sem hipótese testada.


### 5.7 Custos, latência e falhas registrados

**Custos registrados (US$).** O ledger usa preço de tabela, não fatura, e lança as falhas pelo pior caso.

| item | US$ | base | fonte |
|---|---|---|---|
| AWS, de `smoke-01` a `smoke-02` (até 2026-10-01) | 0,995874 | ledger, conciliado por tentativa | `ledger.jsonl` |
| AWS, `probe-05` e `canary-bedrock-02` | 0,00106786 | ledger | `ledger.jsonl` |
| AWS, `pilot-01` | 11,5689624 | ledger; 0,0250287 dele são falhas a pior caso | `ledger.jsonl` |
| AWS, `ctest-01` | 8,9807429 | ledger; 0,0175614 dele são falhas a pior caso | `ledger.jsonl`; igual à soma do bloco `execution` da análise (8,9807429) e ao `run_spent_usd` do estado final |
| **AWS, total do ledger** | **21,546647** | — | `ledger.jsonl` |
| auditoria U4 da fase H2, por modelo | 10,3358 | registro do relatório de avaliação | `relatorio_avaliacao.md` §13.3 |
| revisão independente do fechamento de H2, por modelo | 11,0315 | idem | idem |
| soma deste relatório: ledger AWS + auditorias | 42,9139 | soma feita aqui, de reservas distintas | — |

- **Composição do `ctest-01`:** ACM isolado 2,1650, pipelines 6,5820 e traduções 0,233743.
- **Autorização.** O teto cumulativo autorizado era de US$ 37,565904. A folga restante não é autorização.

**Latência do `ctest-01`, em ms** (bloco `execution`):

| condição | tentativas | ok | mediana | p90 | máximo |
|---|---|---|---|---|---|
| ACM isolado | 750 | 750 | 1.166 | 1.751 | 3.652 |
| pipeline `commercial` | 750 | 750 | 1.183 | 1.749 | 5.817 |
| pipeline `commercial_t0` | 749 | 749 | 1.188 | 1.766 | 6.042 |
| pipeline `open_weights` | 750 | 750 | 1.194 | 1.745 | 4.556 |
| tradução `commercial` | 750 | 750 | 820 | 1.438 | 4.443 |
| tradução `commercial_t0` | 750 | 749 | 791 | 1.472 | 4.762 |
| tradução `open_weights` | 755 | 750 | 1.121 | 2.513 | 11.406 |

**Falhas.**
- **No `ctest-01`:**
  - 4 `ThrottlingException`, que pararam o runner e foram retomadas;
  - 1 `ConnectionClosedError`, repetida com sucesso;
  - 1 `ModelErrorException` terminal.
- **No piloto:** 9 `ConnectionClosedError`, sem retentativa.
- **No Estudo B:** nenhuma chamada paga. O `cal-v1` registra 0 erros de execução.
- **Custo computacional:** só o registrado (cerca de 10 h em 8 processos no `cal-v1`). Não houve medição sistemática de CPU por método neste relatório.


## 6. Validação de engenharia e reprodutibilidade

### 6.1 Suítes de teste: contagens históricas, datadas

**Nenhuma suíte foi executada para este relatório.** As contagens abaixo são registros históricos e valem só para o código e a data indicados.

| suíte | código | data | resultado registrado | fonte |
|---|---|---|---|---|
| padrão | congelamento `freeze-v1.0` | 2026-10-01 | `1.054 passed, 49 deselected, 3 xfailed`, em 154,80 s | `<HAB_DATA_DIR>/orchestration/suite-final.log`, linha 99 |
| padrão | `main`, no passo 0 do teste do B | 2026-10-14 08:10 | `1.054 passed, 49 deselected, 3 xfailed`, em 121,47 s | `b-test-v1/logs/00d-pytest-default.log`, linha 24 |
| `-m dumps` | `main`, no passo 0 do teste do B | 2026-10-14 08:25 | `49 passed`, em 899,21 s | `b-test-v1/logs/00e-pytest-dumps.log` |
| padrão | `h2-close` @ `4d75e6a` | 2026-10-13 | `1.414 passed, 57 deselected, 3 xfailed`, em 192,18 s | `<HAB_DATA_DIR>/h2/closing/logs/11-pytest-default.log`, linha 29 |
| padrão | `study-c` | 2026-10-14, antes do registro | `1.185 passed, 51 deselected, 3 xfailed` | só a narrativa de `execucoes.md`, linha 793. **O log não foi localizado** |
| testes do `research-tr` | `research-tr-v1` | — | **não localizado**: não há log de testes; a mensagem do commit `92123d8` registra só as execuções formais ("38 runs as expected") | — |

Testes aprovados mostram que o código faz o que os testes verificam. **Não validam nenhuma hipótese científica.**

### 6.2 Auditorias

A auditoria final, a U4 e a revisão do fechamento de H2 se declaram feitas por sessões separadas do modelo Opus; o cabeçalho da GATE 2 não identifica quem auditou. Nenhuma fonte registra auditoria humana. "Independente" quer dizer outra sessão, não outra pessoa.

| auditoria | objeto | veredito | escopo e o que não cobre |
|---|---|---|---|
| GATE 2 (`docs/auditorias/gate2_spec.md`) | SPEC e exemplos, "no commit `9890669`" | "Aprovar com correções." "Contagem: 3 bloqueantes, 13 importantes e 5 menores." | a especificação, não o código final |
| final, antes do congelamento (`auditf:docs/auditorias/final.md`) | "a partir de `main` em `bdcc3d9`" (2026-10-01) | "Veredito: congelar com correções": 2 bloqueantes (B1, B2), 5 importantes (I1–I5) e menores ("Os achados menores (m1 a m7)") | código e dados até `bdcc3d9`. Segundo o próprio parecer, "Nenhum achado afeta a correção do oráculo, das tabelas de pontuação, da selagem do teste ou do controle de gasto" |
| U4 da fase H2 (`h2-close:docs/auditorias/h2_iota.md`) | `ebb94e0` | "Candidato com correções. Nenhum achado bloqueante ou importante." | fase H2 até `ebb94e0` |
| revisão do fechamento de H2 (`h2-close:docs/auditorias/h2_fechamento.md`) | `dba98e4` | "Candidato com correções. 0 bloqueantes, 1 importante e 5 menores" | não cria congelamento; não cobre o que veio depois de `dba98e4` |

**Sem auditoria independente:**
- as correções posteriores a `bdcc3d9` e o código congelado `720f606`;
- o commit final de H2, `9ca2df1`;
- o pré-registro do C e o congelamento formal dele (`4767701`, `9a1f87e`);
- os commits de `main` de 2026-10-14, com os registros de execução e de análise do C;
- o `ctest-01`;
- este relatório.

A revisão deste relatório (§10.6) **não equivale a auditoria** dos experimentos nem dos commits congelados.

### 6.3 Verificação formal limitada (TR-01, TR-02)

- **Ferramentas:** Alloy 6.2.0 e tla2tools v1.7.4.
- **Execuções:** 38 com o resultado esperado, 16 Alloy e 22 TLC.
  - Papéis: 24 verificações, 11 testemunhas e 3 mutantes.
  - Resultados brutos: 9 SAT, 7 UNSAT, 6 sem erro, 14 invariantes violadas e 2 propriedades violadas.
- O próprio arquivo de resultados adverte: "Raw outcomes of bounded analyses. No counterexample means: none within the scopes or constants recorded here; it is not a proof."

| propriedade | enunciado (`properties.yaml`) | execuções (papel: n × resultado bruto) |
|---|---|---|
| `ALS-NLP-01` | Com passos que decidem cada par isoladamente, o conjunto final não depende da ordem dos passos, e md é `extend` menos os pares que o portão descarta. | check: 5 × UNSAT; mutant: 1 × SAT; witness: 1 × SAT |
| `ALS-NLP-02` | As contagens depois de cada passo independem da ordem dos passos. | check: 1 × SAT; witness: 1 × SAT |
| `ALS-NLP-03` | Com o upsert em que vence a última ocorrência de cada par, reordenar `Entities` preserva a decisão de md; reordenar `Attributes` preserva a decisão e a linha gravada em `entity`. | check: 2 × SAT; check: 2 × UNSAT; witness: 3 × SAT |
| `TLA-ACM-01` | Toda tentativa que falha fica registrada no banco. | check: 1 × invariant_violated; check: 1 × no_error; witness: 1 × invariant_violated |
| `TLA-ACM-02` | Uma resposta gravada não é substituída por outra posterior. | check: 1 × invariant_violated; check: 1 × no_error; witness: 1 × invariant_violated |
| `TLA-ACM-03` | Todo medicamento selecionado numa fase é tentado e a tentativa acaba registrada. | check: 1 × no_error; mutant: 2 × property_violated |
| `TLA-ACM-04` | Na política V1, a tabela observada (L respondido na fase 2 e R na fase 3, ambos com o corte) é alcançável pela leitura de F1 (L falhou sem corte na fase 1; R respondeu na fase 1 com a tradução antiga e foi sobrescrito) e por uma história em que as linhas gravadas são as únicas tentativas. | witness: 2 × invariant_violated |
| `TLA-DER-01` | Todo snapshot publicado é coerente: `entity` vem das respostas gravadas e md vem de `entity`, sem linhas repetidas. | check: 3 × invariant_violated; check: 1 × no_error; witness: 2 × invariant_violated |
| `TLA-DER-02` | A md nunca tem duas linhas do mesmo par. | check: 1 × invariant_violated; check: 1 × no_error |
| `TLA-DER-03` | Quando a md observada tem ids 1..n e nenhum par repetido, houve uma única execução do `link` que inseriu linhas ou a última foi precedida de TRUNCATE. | check: 2 × invariant_violated; check: 1 × no_error |

- **Leitura do TR-02.** "A política de gravação da V1 apaga falhas e respostas substituídas". Segundo o TR-02, por isso a leitura das fases da V1 é indecidível (TLA-ACM-04).
- **Limites.**
  - Os resultados valem nos escopos e constantes registrados. São pequenos e não são prova universal.
  - Os resultados formais não mudam o estado de nenhuma afirmação dos TRs.
- **Estados das afirmações dos TRs.** Classificação dos próprios TRs, sem revisão humana registrada:

| relatório | afirmações | `armazenado` | `rederivado_verificado` | `inferido_compativel` | `refutado` | `nao_determinado` |
|---|---|---|---|---|---|---|
| TR-01 | 24 | 10 | 9 | 2 | 1 | 2 |
| TR-02 | 31 | 9 | 10 | 10 | 1 | 1 |

### 6.4 Reprodutibilidade e equivalência: o que cada evidência mostra

| nível | o que foi mostrado | evidência | o que não foi mostrado |
|---|---|---|---|
| repetibilidade computacional | o mesmo código e os mesmos dados dão a mesma saída | lote de fumaça de H2 reconstruído do zero ("verdade 1.318/1.318 e saídas 655/655") | repetição em outra máquina; reexecução independente |
| equivalência entre versões do código | duas versões do código dão as mesmas verdades e registros | 108 contrastes entre o código do `cal-v1` e o congelado: 108 verdades iguais, 10.669 registros iguais e 20 com diferença explicada | os outros contrastes do `cal-v1`; as entradas de identificação diferem (§5.2) |
| suficiência do nível 2 | decidir sobre o nível 2 dá o mesmo que decidir sobre o corpo bruto da resposta | C: 0/2.999 decisões V1 diferentes | outras versões do ACM e outros textos |
| reprodução de tabelas | as tabelas publicadas saem dos dados armazenados | Estudo A (§5.1): núcleo e replay SQL | reprodução do ambiente original; das chamadas externas históricas |
| generalização científica | — | **não demonstrada** | resultados fora de dev/cal (B, H2), fora dos 150 textos e da janela de 2026-10-14 (C), e para outros pipelines |

**Variação de serviço não é o mesmo que reprodutibilidade de código.** No C, não ter observado variação do ACM descreve o serviço numa versão e numa janela; não é propriedade do protótipo.

### 6.5 Congelamentos e versões: onde vive cada definição

| artefato | onde | versão | relatado em `main`? |
|---|---|---|---|
| protocolo confirmatório v1.0, SPEC, código congelado do B | `main` | tag `freeze-v1.0` → `b49c6e7`; `code_commit` `720f606` | sim |
| resultados do `cal-v1` e `calibration.json` | `main` | código do lote `90de134`; arquivo gravado em `3e74555` | sim |
| spec_h2, MV_θ, lotes e simulações de H2 | `h2-close` | tag `h2-exploratory-freeze-v1` → `9ca2df1` | só os resultados, em `relatorio_avaliacao.md` §13 e `execucoes.md` |
| pré-registro do C, scripts de análise, manifesto da campanha de teste | `study-c` | `4767701` (texto e scripts); `9a1f87e` (congelamento formal) | só os resultados |
| saídas do `ctest-01` e do piloto | `<HAB_DATA_DIR>/campaign/` | não versionadas; SHA-256 no §10.1 | — |
| TR-01, TR-02 e modelos formais | `research-tr-v1` | `1a93175` | não |

Integrar `h2-close` ou `study-c` em `main` mudaria os caminhos congelados que o portão do B confere. Por isso a integração ficou pendente ("Os patches de integração são preparados e não aplicados").


## 7. Síntese transversal

| categoria | itens (estudo; classificação) |
|---|---|
| **capacidade implementada e demonstrada** (engenharia; o que foi verificado funciona nos casos verificados) | rederivação exata das tabelas V1 e V2 a partir das respostas armazenadas (A); replay do código histórico num ambiente reconstruído (A); oráculo conferido contra força bruta (auditoria final); isolamento do método com broker em JSON, hook e Landlock, e `scan_leaks` sem acertos em 1.265 vistas reais, com correções não auditadas; portão de selagem que bloqueou o teste fechado (B, passo 0); campanha paga sob teto, com ledger conciliado por tentativa e watchdog que parou e permitiu retomar (4 paradas; C); proveniência PROV ligada a commit e estado limpo, segundo `execucoes.md` (C) |
| **benefício observado experimentalmente**, sem valor confirmatório | em cal e na própria amostra de calibração, M teve cobertura sustentada maior que B3 e BugDoc, com risco comprometido 0 contra o oráculo do projeto (B; exploratório); em dev, L3 reduziu a FA por consulta em −21% e passou a cobrir 20,6% de Q_v (H2; secundário, exploratório; por consulta, sem redução na fração de unidades com FA); a temperatura 0 reduziu a variação da tradução em 90% dos textos (C; descritivo) |
| **hipótese sem suporte nos dados disponíveis** | H2(i) em dev: nenhuma redução da fração de unidades com FA; H2(ii) em dev: não inferioridade não demonstrada; a regra de decisão de H2 não controla o erro tipo I nos nulos simulados (com (A), o procedimento recomendado; com (B), também não nos concentrados com K = 4, 6 e 12); H1a em cal: identidade por construção, sem informação (p = 1 por regra, não por dado) |
| **ainda não avaliado** | H1a, H1b e H2 no teste (B não executado); (f2) e a sensibilidade do §3.7 (C); Q3 (anotação humana); generalização para outras partições, versões do ACM, regiões, modelos de tradução e pipelines; correção clínica das associações; auditoria independente dos commits finais |

**Regras de leitura aplicadas em todo o texto:**
- Não observar variação não prova determinismo.
- Concordar com a V2 não é correção clínica.
- Nenhum erro na amostra não significa risco zero na população.
- p = 1, ou a falta de significância, não é ausência de efeito.
- Efeito por consulta não é efeito por grupo.
- Cobertura alta com risco alto não é bom resultado.
- Pré-registro não torna um estudo confirmatório.
- Testes aprovados não validam hipóteses.


## 8. Limitações e ameaças à validade

| limitação | resultado afetado | consequência para a interpretação |
|---|---|---|
| o Estudo B só tem resultados em cal, e a mesma partição fixou `CAL` e `PREC` | comparação de métodos e estimandos (§5.2) | os números não estimam o desempenho no teste e não são evidência confirmatória |
| o `cal-v1` rodou com o código `90de134`, anterior ao congelado | §5.2 | a equivalência foi verificada em 108 contrastes; diferenças fora dessa amostra não estão descartadas |
| oráculo, cenários e intervenções semissintéticas são do próprio projeto | §5.2, §5.4 | o risco 0 de M não é evidência independente de correção; o desempenho em mudanças naturais fora de X(i) é desconhecido |
| a origem do cenário é inferível (D8.1), o `os.stat` da verdade é visível (D8.2) e o canal D-H2.23 ficou aberto em dev/cal | §5.2, §5.4 | um método poderia, em princípio, usar informação lateral. Não há registro de uso, mas isso não foi excluído por construção |
| o orçamento de identificação de U foi por relógio (1.356 de 1.740 expansões cortadas) | H1b; K = ∅ | parte da identificação depende da máquina, e a sensibilidade K = ∅ ficou indisponível |
| em H2, θ* veio do recuo, o erro tipo I ficou acima da tolerância e os ICs ficaram abaixo da cobertura nominal | §5.4 | nenhum p de H2 tem valor confirmatório |
| H2 usou realizações do piloto, offline | §5.4 | não testa referências coletadas no teste |
| o teste do B não foi executado e o portão ficou aberto | §5.3 | não há conclusão confirmatória; o estado aberto exige decisão |
| acesso prévio aos dados: o planejamento usou agregados do corpus inteiro (D2); a coluna `stratum` dos 600 grupos de teste foi lida em 2026-10-13; os 150 textos do C foram sorteados depois da abertura do B | B (teste futuro) e C | ameaça à separação entre planejamento e teste. Os métodos e as análises congelados antes limitam a ameaça, mas não a eliminam |
| os registros externos são gists secretos feitos pela sessão; a abertura do B e a liberação do C também foram feitas por delegação explícita, onde os protocolos previam atos da pessoa responsável | B, C | a prova de pré-registro é mais fraca que OSF ou Zenodo, e há um desvio de procedimento quanto a quem executa |
| o C tem uma versão do ACM, uma janela de 6 h 46 min, região que atendeu desconhecida e Bedrock sem versão interna visível | §5.6 | a ausência de variação e as frações de variação não se generalizam no tempo nem entre versões |
| no C, as chamadas posteriores às 4 retomadas só têm a marcação pelo instante; a sensibilidade do §3.7 não foi executada | §5.6 | o efeito das pausas sobre as frações não foi avaliado |
| os limites CP de (d), (e) e (f1) foram calculados no relato | §5.6 | não fazem parte da análise única congelada |
| repetições, contrastes e blocos não são observações independentes | todos | os ICs reamostram grupos ou textos; contagens de pares não são o n efetivo |
| sem auditoria independente de `720f606`, `9ca2df1`, `4767701`, `9a1f87e` e dos commits de `main` de 2026-10-14 | todos | a correção dos números depende da verificação das próprias sessões e das auditorias anteriores |
| o ledger usa preço de tabela, com falhas a pior caso | §5.7 | os custos não são fatura |
| não há verdade clínica: as referências são o oráculo, a V2 ou a bula (Q3, não feita) | A, B, C | nada aqui fala de correção clínica |
| fontes de 2026-10-01 superadas: §§1, 7, 11 e 12 de `relatorio_avaliacao.md`, D6 e o §9 do protocolo v1.0 | leitura das fontes | este relatório usa o §13 de `relatorio_avaliacao.md` e `execucoes.md` para o estado de 2026-10-14 |
| este relatório foi gerado por modelo, sem revisão humana | todo o texto | a revisão por outro agente (§10.6) não é auditoria |


## 9. Conclusões e pendências

**Qual é o problema de pesquisa?** Atribuir, por associação, a mudança entre duas execuções de um pipeline com proveniência parcial (§2). O HealDB é o caso de estudo.
- A questão é decidir quando a evidência sustenta uma explicação, quando ela depende de reexecução e quando é preciso abster-se.
- Também se mede a qualidade dessas decisões: correção, cobertura, abstenção e custo.

**O que foi implementado e como funciona?** Quatro protótipos (§3):
- P1, o `habench`: pipeline, oráculo, cenários, vistas isoladas, métodos e pontuação;
- P2, a extensão MV_θ;
- P3, o harness de campanha com ledger, watchdog e PROV;
- P4, o ferramental histórico.

O HealDB não foi modificado.

**Quais mecanismos de qualidade, proveniência, diagnóstico e reprodutibilidade existem?** Igualdade em três níveis, oráculo conferido, isolamento com varredura de vazamento, portão de selagem, ledger com teto, watchdog, PROV-DM, manifestos com SHA-256 e congelamentos por tag (§3.3).
- Cada mecanismo tem limites declarados.
- Registrar proveniência não garante correção.

**Como os protótipos foram avaliados?**
- Por testes datados, auditorias por modelo e verificação formal limitada.
- Por estudos empíricos em dev/cal (A, B `cal-v1`, H2, piloto do C) e por uma campanha descritiva pré-registrada no teste (C).
- **Não houve comparação confirmatória** (§4.1).

**Quais são os resultados e as limitações?**
- **O que os resultados sustentam:**
  - a rederivação exata das tabelas históricas;
  - a ausência de variação do ACM nas amostras observadas;
  - a variação da tradução por LLM e a propagação dela às associações, nos 150 textos e na janela do teste;
  - em cal, dentro da própria amostra e só de forma exploratória, um M com cobertura sustentada maior que as linhas de base e risco 0 contra o oráculo do projeto.
- **O que não sustentam:**
  - nenhuma de H1a, H1b ou H2 como hipótese confirmada;
  - nenhuma afirmação de correção clínica;
  - nenhuma generalização para fora das partições, versões e janelas medidas.
- **H2 em dev não teve suporte** com o procedimento (A), e a regra de decisão dela não controla o erro tipo I. Com (B), o p de H2 foi 0,335, que também não permite rejeitar a hipótese nula.
- **O que falta:**
  - o teste do B;
  - (f2) e a sensibilidade do §3.7;
  - Q3;
  - auditorias independentes dos commits finais;
  - revisão humana.

**Próximos passos possíveis.** São propostas que dependem de decisão da pessoa responsável; este relatório não autoriza nenhum deles.
1. Decidir o destino do teste do B: executar as 3 ondas, com "~30–35 h" de máquina, ou registrar o cancelamento e o estado do portão.
2. Pedir auditoria independente de `720f606`, `9ca2df1` e `4767701`/`9a1f87e` antes de qualquer uso confirmatório.
3. Para H2, desenhar e pré-registrar uma regra com erro tipo I controlado antes de coletar dados novos. Os dados de dev/cal já vistos não podem calibrá-la e testá-la ao mesmo tempo.
4. Se a sensibilidade do §3.7 do C for desejada, registrá-la como desvio declarado, com código revisado, sem reabrir a análise única.
5. Autorizar ou não a anotação Q3, que é a única via prevista para falar de qualidade frente à bula.
6. Fazer revisão humana deste relatório e dos TR-01/TR-02.


## 10. Apêndice de evidências

### 10.1 Índice das fontes usadas

O tipo segue a prioridade do pedido:
1. resultado, manifesto ou log;
2. protocolo ou pré-registro;
3. código ou configuração;
4. auditoria ou relatório técnico;
5. narrativa.

Nas fontes rastreadas, `extrair.py` confere que o arquivo no disco é igual ao blob do commit indicado. Os SHA-256 completos estão em `manifest.json`.

| id | tipo | arquivo | versão | SHA-256 (12) |
|---|---|---|---|---|
| `a_rel` | 4 | `<main>/docs/estudo_a/relatorio_estudo_a.md` | `44b30ed` (blob `47593dc`) | `5e9516e7572a` |
| `a_replay` | 1 | `<main>/repro/replay_manifest.json` | `44b30ed` (blob `f68b586`) | `d4ad419ff35a` |
| `a_res` | 1 | `<main>/docs/estudo_a/resultados_estudo_a.json` | `44b30ed` (blob `48ebfbf`) | `8b02ff2e22cc` |
| `a_texto` | 1 | `<main>/docs/estudo_a/texto_v1.json` | `44b30ed` (blob `a23eba7`) | `6a2f662ba1e2` |
| `aud_final` | 4 | `<wt>/auditf/docs/auditorias/final.md` | `c6c0043` (blob `028df1e`) | `c83c9a8c4ec0` |
| `aud_gate2` | 4 | `<main>/docs/auditorias/gate2_spec.md` | `44b30ed` (blob `9527409`) | `c0f04a979a99` |
| `aud_h2f` | 4 | `<wt>/h2-close/docs/auditorias/h2_fechamento.md` | `9ca2df1` (blob `1eb52ac`) | `29c53eecea2c` |
| `aud_iota` | 4 | `<wt>/h2-close/docs/auditorias/h2_iota.md` | `9ca2df1` (blob `3ea06ea`) | `b829857bc8fe` |
| `b_abst` | 1 | `<main>/repro/analysis/cal_cal-v1/abstentions.csv` | `44b30ed` (blob `90deaf3`) | `707e7d73eee9` |
| `b_calib` | 1 | `<main>/repro/calibration.json` | `44b30ed` (blob `1414863`) | `e0e09f9b1bcb` |
| `b_eqf` | 1 | `<HAB_DATA_DIR>/orchestration/cal-eqf.check.txt` | não rastreado | `df1ba0a2ddff` |
| `b_estimands` | 1 | `<main>/repro/analysis/cal_cal-v1/estimands.csv` | `44b30ed` (blob `7f6b96b`) | `098b5f3aa7f6` |
| `b_metrics` | 1 | `<main>/repro/analysis/cal_cal-v1/metrics.csv` | `44b30ed` (blob `7781aa6`) | `4c13527b60de` |
| `b_prec` | 1 | `<main>/repro/analysis/precision_sim.json` | `44b30ed` (blob `e4b8e89`) | `2b2b5b72e1e9` |
| `b_primary` | 1 | `<main>/repro/analysis/cal_cal-v1/primary.csv` | `44b30ed` (blob `cb578fc`) | `0b86e8e97ebe` |
| `b_relaval` | 4 | `<main>/docs/relatorio_avaliacao.md` | `44b30ed` (blob `7c0344e`) | `176f4eea89f4` |
| `b_summary` | 1 | `<main>/repro/analysis/cal_cal-v1/summary.json` | `44b30ed` (blob `12463eb`) | `8454396e68b0` |
| `bt_00d` | 1 | `<HAB_DATA_DIR>/b-test-v1/logs/00d-pytest-default.log` | não rastreado | `1ac12e0d1d9e` |
| `bt_00e` | 1 | `<HAB_DATA_DIR>/b-test-v1/logs/00e-pytest-dumps.log` | não rastreado | `e5a1e13cdda4` |
| `bt_logs` | 1 | 9 arquivos em `<HAB_DATA_DIR>/b-test-v1/logs/` | não rastreado | — |
| `bt_waves` | 1 | `<HAB_DATA_DIR>/b-test-v1/logs/waves.tsv` | não rastreado | `293e414db7f8` |
| `c_analise` | 1 | `<HAB_DATA_DIR>/campaign/ctest-01/analysis_estudo_c.json` | não rastreado | `61a6a85fad74` |
| `c_exec` | 5 | `<main>/docs/campanha/execucoes.md` | `44b30ed` (blob `3db4d70`) | `733f58b69d89` |
| `c_prereg` | 2 | `<wt>/study-c/docs/campanha/preregistro_estudo_c_teste.md` | `9a1f87e` (blob `ba19715`) | `a573578320cf` |
| `c_run` | 1 | `<HAB_DATA_DIR>/campaign/ctest-01/run.json` | não rastreado | `ef210a21deac` |
| `c_status` | 1 | `<HAB_DATA_DIR>/campaign/study-c-test-v1.preflight/09-status-final.log` | não rastreado | `e4eb89874bdf` |
| `c_wd` | 1 | `<HAB_DATA_DIR>/campaign/ctest-01.watchdog.log` | não rastreado | `4af7513107ab` |
| `dev_md` | 2 | `<main>/docs/deviations.md` | `44b30ed` (blob `84570f9`) | `1595c8d7609a` |
| `f_props_yaml` | 3 | `<wt>/research-tr/research/formal/properties.yaml` | `1a93175` (blob `23e0402`) | `70a4698a8917` |
| `f_res` | 1 | `<wt>/research-tr/research/generated/formal-results.json` | `1a93175` (blob `c5e3811`) | `4a75bceb1341` |
| `f_tr01_yaml` | 4 | `<wt>/research-tr/research/claims/tr01.yaml` | `1a93175` (blob `3073d7c`) | `07a2cc11faad` |
| `f_tr02_yaml` | 4 | `<wt>/research-tr/research/claims/tr02.yaml` | `1a93175` (blob `0ffb81e`) | `9e6ceb0ba241` |
| `freeze_rec` | 4 | `<main>/docs/freeze_record.md` | `44b30ed` (blob `10da3ac`) | `6a8189ce92b2` |
| `h2_cal` | 1 | `<wt>/h2-close/repro/calibration_h2.json` | `9ca2df1` (blob `834c498`) | `ebc9da168eae` |
| `h2_calv1` | 1 | `<wt>/h2-close/repro/analysis/h2_devcal/h2-cal-v1.json` | `9ca2df1` (blob `43d84be`) | `c1cf43ee3452` |
| `h2_dev` | 1 | `<wt>/h2-close/repro/analysis/h2_devcal/h2-dev-v1.json` | `9ca2df1` (blob `dcb1d08`) | `40463eb40785` |
| `h2_fech` | 4 | `<wt>/h2-close/docs/campanha/fechamento_h2.md` | `9ca2df1` (blob `e3316d5`) | `400640584e90` |
| `h2_redraw` | 1 | `<wt>/h2-close/repro/analysis/h2_devcal/h2_redraw_sweep.json` | `9ca2df1` (blob `70e3e72`) | `ff528e930093` |
| `h2_res` | 4 | `<wt>/h2-close/docs/campanha/resultados_h2_devcal.md` | `9ca2df1` (blob `baf2efc`) | `2b3f386fc1c5` |
| `h2_sim` | 1 | `<wt>/h2-close/repro/analysis/h2_precision_sim.json` | `9ca2df1` (blob `e403637`) | `10090396d69b` |
| `h2_simlit` | 1 | `<wt>/h2-close/repro/analysis/h2_precision_sim_literal.json` | `9ca2df1` (blob `9475b8d`) | `23bc921e2b5c` |
| `ledger` | 1 | `<HAB_DATA_DIR>/campaign/ledger.jsonl` | não rastreado | `8cc277e7ae83` |
| `p_analise` | 1 | `<HAB_DATA_DIR>/campaign/pilot-01/analysis.json` | não rastreado | `6f7d484a0a96` |
| `p_script` | 3 | `<main>/docs/campanha/analise_piloto.py` | `44b30ed` (blob `12b7bab`) | `3e74bed0c93c` |
| `proto_v02` | 2 | `<main>/docs/protocolo/Protocolo_Experimental_HealDB_Revisado_v0_2.md` | `44b30ed` (blob `d9a90ed`) | `7bfed6c0d54d` |
| `proto_v10` | 2 | `<main>/docs/protocolo_confirmatorio_v1_0.md` | `44b30ed` (blob `075af0d`) | `ec98d7ca693d` |
| `s2_cmp` | 1 | `<HAB_DATA_DIR>/campaign/smoke-02/compare.json` | não rastreado | `531c1f2df880` |
| `s2_v2` | 1 | `<HAB_DATA_DIR>/campaign/smoke-02/compare_v2.json` | não rastreado | `9c3786724c05` |
| `split_csv` | 1 | `<main>/repro/split_manifest.csv` | `44b30ed` (blob `10d9f33`) | `19aaca6e8b52` |
| `t_suite_h2` | 1 | `<HAB_DATA_DIR>/h2/closing/logs/11-pytest-default.log` | não rastreado | `3af76b050919` |
| `t_suite_main` | 1 | `<HAB_DATA_DIR>/orchestration/suite-final.log` | não rastreado | `c3cd2b0d3d3a` |
| `tb_pyproject` | 3 | `~/code/ThesisBench/pyproject.toml` | `19b8858` (blob `3bcc568`) | `ca49c713da92` |
| `tb_readme` | 5 | `~/code/ThesisBench/README.md` | `19b8858` (blob `1d78e10`) | `264a5d9f8e20` |
| `tr02_impl` | 4 | `<wt>/research-tr/research/reports/tr02_proveniencia_nlp_v1/sections/17-implicacoes.tex` | `1a93175` (blob `9a109ce`) | `bc89206e09c5` |

Fontes de contexto, sem valor extraído, também listadas com SHA-256 em `manifest.json`:
- `<main>/docs/SPEC.md` e `<wt>/h2-close/docs/campanha/spec_h2.md`, para as definições;
- `~/code/HealDB/readme.md` (rastreado em `8ea0479`), para a descrição do pipeline do HealDB;
- `<main>/docs/relatorios/relatorio_prototipo_acm.html` e o protocolo v0.2, para as referências do §10.7;
- F1 e F2 (`~/code/HealDB/doc/PROVENIENCIA_NLP_V1.md` e `RECONSTRUCAO_V1_MATRIZ.md`, não rastreados), para as datas das versões.

### 10.2 Estado do Git

**Antes** (2026-10-14T18:45:56-03:00, `git --no-optional-locks`, sem atualizar índices):

| repositório ou worktree | branch | HEAD | estado antes |
|---|---|---|---|
| healdb-attribution-bench (main) (`~/code/healdb-attribution-bench`) | `main` | `44b30ed` | limpo |
| worktree research-tr (`<wt>/research-tr`) | `research-tr-v1` | `1a93175` | limpo |
| worktree h2-close (`<wt>/h2-close`) | `h2-close` | `9ca2df1` | limpo |
| worktree study-c (`<wt>/study-c`) | `study-c` | `9a1f87e` | limpo |
| worktree auditf (`<wt>/auditf`) | `audit-final` | `c6c0043` | limpo |
| worktree audit-iota (`<wt>/audit-iota`) | `audit-iota` | `00ba5d7` | limpo |
| worktree audit-h2-close (`<wt>/audit-h2-close`) | `audit-h2-close` | `0d3e742` | limpo |
| worktree iota (`<wt>/iota`) | `lead-iota` | `4d75e6a` | limpo |
| ThesisBench (`~/code/ThesisBench`) | `release/v0.1.0-readiness` | `19b8858` | 2 entradas preexistentes (??) |
| HealDB (`~/code/HealDB`) | `main` | `8ea0479` | 5 entradas preexistentes (??) |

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
| número de grupos no B | 200 na partição; 192 pontuados; 189 na tabela de métodos; 188 em H1b; 187 em H1a e `CAL` | cada número fica com a sua análise; são subconjuntos com consultas elegíveis |
| erro tipo I de H2 com (A) | o §13.2 de `relatorio_avaliacao.md` diz "o erro tipo I dos nulos de (ii) com (A) vai de 0,091 a 0,256". O fechamento separa o marginal decisório (0,091–0,254) do literal (0,091–0,256) | os dois intervalos aparecem separados (§5.4) |
| concordância entre blocos em dev/cal | definição do código: 0,973–0,991 (dev) e 0,985–0,999 (cal). Pela letra do spec, segundo a errata E-7: "dão 0,772–0,879 em dev e 0,773–0,950 em" cal | as duas aparecem como diagnóstico; nenhuma decide |
| "determinismo" do ACM | `execucoes.md` registra: "No teste, o ACM foi determinístico na mesma entrada." | aqui se diz só que não houve variação na amostra (0/150, CP ≤ 0,024) |
| tradução `commercial_t0` em (c) e em (e) | (c): 0,573 em 150 textos; (e): 0,570 em 149 textos | as duas ficam, com os denominadores explícitos |
| limites CP de (d), (e) e (f1) | não estão na saída do script ("Os limites CP de (d), (e) e (f1) não estão na saída do script.") | relatados como cálculo de relato, fora da análise única |
| `manifest_sha256` do `run.json` do `ctest-01` | vale `19aaca6e8b527e1e97738e022d22f0e125e9fb669bbb6ea449a3a3ee8c41761b`, que é o SHA-256 de `repro/split_manifest.csv` (`19aaca6e8b527e1e97738e022d22f0e125e9fb669bbb6ea449a3a3ee8c41761b`). O manifesto da campanha de teste é outro: "`campaign_manifest_sha256` \| `68d58ca84ac590e52389b765bdfa2a2e2afdcd918c0efceb008bf2a7c980fd1b`" | os dois hashes ficam identificados; não é falha de integridade |
| campo `commit` de `repro/calibration.json` | vale `3e74555123086ba379c8dc20755e10434316b526`, não o `code_commit` `720f606`; o registro do congelamento traz errata | relatado com a errata |
| atos de abertura e liberação | o protocolo v1.0 e o pré-registro do C os previam como atos da pessoa responsável (o pré-registro, linha 65: a sessão nunca cria nem preenche o registro); foram feitos pela sessão, por delegação explícita | relatado como desvio de procedimento quanto a quem executa |
| textos de 2026-10-01 | §§1, 7, 11 e 12 de `relatorio_avaliacao.md` ("Os §§1–12 são de 2026-10-01 e ficam como registro"), D6 e o §9 do protocolo v1.0 estão desatualizados quanto ao C; a cópia de `relatorio_avaliacao.md` em `research-tr` é um rascunho de 2026-10-01 | usados só para o estado de 2026-10-01 |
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

Em 2026-10-14, um agente de modelo separado, sem ferramentas de edição, revisou só para leitura o `.md` e a matriz desta pasta, na versão anterior às correções abaixo. **Não é auditoria dos experimentos nem dos commits congelados.** Nenhuma pessoa revisou o texto.

- **Leu na íntegra:** o relatório, a matriz, o `README.md` e `dados/verificacao.json`.
- **Conferiu:**
  - cerca de 250 valores contra os arquivos primários, sem nenhuma divergência numérica;
  - a aritmética declarada;
  - as classificações e os estados;
  - as regras de interpretação do pedido;
  - a redação e a privacidade dos dois arquivos.
- **Não conferiu:**
  - os tempos de 121,47 s e 899,21 s (logs não abertos);
  - as atividades `attempt_interrupted` do `prov.jsonl`;
  - o PDF e o LaTeX;
  - `SPEC.md` e `spec_h2.md`.
- **Limites seguidos:**
  - não rodou `make`, scripts do projeto, testes nem CLIs;
  - não usou a rede nem MCP;
  - não leu dados selados, `unseal.json`, `prov.jsonl`, `hmac.key`, logs de shard nem a linha 307 de `execucoes.md`.
- **Achados.** Foram 0 bloqueantes, 7 importantes e 19 menores, todos tratados nesta versão. Os importantes:
  - o estado desta revisão, antes dado como pendente;
  - o limite do piloto, que agora traz o rótulo de regra dos três;
  - os rótulos do histograma de forma e da participação no Estudo A;
  - a marcação pelo instante, separada da sensibilidade do §3.7;
  - no §6.4, a repetibilidade separada da equivalência entre versões e da suficiência do nível 2;
  - a guarda de H1b com bootstrap degenerado, e a falta de CP por grupo no B, agora declaradas;
  - a linguagem neutra para a pessoa responsável, inclusive com paráfrase de citações que usavam o masculino genérico.
- **Os menores:**
  - o procedimento (A) passou a ter rótulo no resumo e nas conclusões de H2;
  - as unidades de H2 foram explicadas;
  - o bloco passou a ser indicado sem índice de zero;
  - o p do bootstrap aparece como piso;
  - as citações perderam as marcações `**` das fontes;
  - a proveniência foi atribuída a `execucoes.md`;
  - entrou uma nota sobre auditorias feitas por modelo;
  - a origem das referências foi indicada;
  - as figuras passaram a usar vírgula decimal;
  - a matriz recebeu ajustes de classificação e de estado.
- **Depois das correções** não houve segunda revisão. Elas foram conferidas por `make verificar` e pela leitura da sessão que escreveu o relatório.

### 10.7 Referências

1. M. J. A. Martins e C. B. Medeiros. *Linking Heterogeneous Health Data Sources in Brazil Centered on Drug Leaflet Processing*. Anais do XXXVIII SBBD, 2023, p. 366–371. doi:10.5753/sbbd.2023.233356.
2. M. J. A. Martins e C. B. Medeiros. *Construction of Open Data Sources for Data Interoperability in Brazilian Health Information Systems*. New Trends in Database and Information Systems — ADBIS 2024 Workshop Papers, 2024, p. 117–129.
3. M. J. A. da S. Martins e C. M. B. Medeiros. *HealDB — an open portuguese language database for health information systems*. REDU, 2025. doi:10.25824/redu/24I1FH (versões 1.0 e 2.0).
4. Amazon Web Services. *InferICD10CM*, Amazon Comprehend Medical API Reference.
5. R. Lourenço, J. Freire e D. Shasha. *BugDoc: Algorithms to Debug Computational Processes*. SIGMOD 2020. doi:10.1145/3318464.3389763.
6. L. Moreau e P. Missier (orgs.). *PROV-DM: The PROV Data Model*. W3C, 2013.

Origem das referências: [1]–[3] seguem a lista de `<main>/docs/relatorios/relatorio_prototipo_acm.html`, que já traz iniciais diferentes para os artigos e para o conjunto de dados; [4]–[6] seguem as referências E2, E4 e E1 do protocolo v0.2. Nenhuma foi conferida fora do ambiente local.
