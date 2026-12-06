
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
| TR-01, TR-02 e modelos formais | relatórios técnicos com afirmações classificadas por estado de evidência e verificação formal limitada (Alloy e TLA+) | `research-tr-v1` @ `1a93175` | {{f_runs}} execuções conforme o esperado; a revisão humana dos relatórios estava "prevista" e não há registro dela |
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
| replay SQL histórico | `historical/replay.py`: Docker, MySQL {{a_replay_mysql}} e commit `405a10c` do HealDB | reexecutar o código original e comparar com o dump | `entity`, `trait` e `md` iguais, com 1 valor diferente em 1 ULP, explicado (§5.1) | a 1.ª execução falhou em silêncio: {{a_fk}} erros de FK e código de saída 0. Mostra reprodutibilidade num ambiente reconstruído, não no ambiente original |
| igualdade em 3 níveis | `pipeline/equality.py`, `campaign/compare.py` | separar diferença de bytes, de extração e de decisão | A (repetibilidade), `smoke-02` e C (b) | o nível escolhido muda a conclusão: na execução de 2024 só a ordem de `Attributes` variou (§5.1) |
| oráculo e cenários | `oracle/`, `scenarios/` | verdade conhecida por construção, com edições semissintéticas sinalizadas | auditoria final: {{aud_bf_tab}} tabelas aleatórias com 0 divergências contra força bruta, e {{aud_vd_ctr}} contrastes e {{aud_vd_q}} consultas de verdade armazenada conferidos | a verdade vale para os fatores desenhados. A origem real ou semissintética é inferível pelos métodos (D8.1). Mudança semissintética não é mudança natural |
| vistas e isolamento | `views/`, `env/` (broker, RPC, processo filho) | o método vê só a vista e o broker, sem rótulos, famílias nem sementes | auditoria final: 2 achados bloqueantes. B1, `pickle` no canal do broker, foi corrigido com "{{rv_b1}}". B2, `os.open(dir_fd)`, com "{{rv_b2}}". `scan_leaks` em produção: {{rv_scan}} vistas reais, 0 acertos | as correções vieram depois da auditoria e não foram auditadas. `os.stat` dos metadados da verdade continua visível (D8.2). O canal D-H2.23 seguiu aberto na fase H2 (§5.4) |
| métodos M, B0–B3 e BugDoc | `methods/` (`m`, `search`, `evidence_rules`, `b0`–`b3`, `bugdoc_adapter`) | M atribui só com verificação e se abstém com motivo explícito | `cal-v1` (§5.2); aceitação de M: {{b_aceite_m}} consultas, 0 divergências do oráculo | o risco de M é medido contra o oráculo do próprio projeto. As regras do dummy de M formam um subconjunto ("{{rv_d86}}"). A ordem de handles do BugDoc afeta registros (D8.7) |
| pontuação e estatística | `eval/` (`score`, `metrics`, `stats`, `calibrate`, `precision_sim`) | classificação por precedência, bootstrap por grupo, Holm e CP | auditoria final: repontuação de {{aud_resc}} linhas sem divergência, na amostra dev `smoke5` | a potência depende da correlação intragrupo (§5.2). Em H2, o IC teve cobertura abaixo da nominal (§5.4) |
| portão de selagem | `seal.py`, `truth/sealed/unseal.json` | impedir a materialização do teste sem registro de abertura | passo 0 do B: `require_open("test")` levantou `SealedError` com o teste fechado (§5.3) | o portão foi aberto pela sessão por delegação explícita. Não impede a leitura por quem administra os dados. Os registros externos são gists secretos, que a conta que os criou pode editar ou apagar |
| campanha: agenda, runner, ledger, watchdog e liberação | `campaign/`, `scripts/campaign_watchdog.py`; `release.py` e `schedule.py` de teste em `study-c` | gasto sob teto, falha contabilizada a pior caso, parada em throttling, liberação ligada ao pré-registro | `ctest-01`: {{c_x_tent}} tentativas conciliadas no ledger (US$ {{c_led_run!f7}}); {{c_wd_stops}} paradas, todas retomadas; 0 tentativas interrompidas (§5.6) | o ledger usa preço de tabela, não é fatura. A região que atendeu não é conhecida. Das chamadas posteriores às retomadas, há só a marcação pelo instante registrado em `execucoes.md`; as atividades `attempt_interrupted` não foram verificadas aqui, e a sensibilidade do §3.7 não foi executada |
| proveniência PROV-DM | `prov/` | registrar entidades, atividades e agentes de cada chamada e análise | `ctest-01`, segundo `execucoes.md`: "{{c_exec_prov}}" (o `prov.jsonl` não foi lido aqui) [6] | **registrar proveniência não equivale a garantir correção.** O registro não passou por auditoria independente |
| MV_θ (P2) | `methods/mv.py` e `eval/h2*.py`, em `h2-close` | responder `compativel_com_variabilidade` quando ao menos θ referências reproduzem o estado | fase H2 (§5.4) | θ* veio de recuo, não de calibração bem-sucedida. O erro tipo I ficou acima da tolerância. Só dev/cal |
| kit Q3 | `annotation/` (amostragem, planilhas, concordância, adjudicação) | anotação humana das associações frente à bula | nenhuma: a anotação não foi autorizada | — |
| modelos formais | `research/formal/` em `research-tr` | explorar propriedades da gravação histórica e da derivação | {{f_runs}} execuções Alloy/TLC com o resultado esperado (§6.3) | escopos pequenos; não é prova; não muda o estado de nenhuma afirmação |
