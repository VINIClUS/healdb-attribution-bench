# Pré-registro do Estudo C — campanha de teste (150 × 5) — RASCUNHO (2026-10-13)

**Estado do documento: rascunho, não congelado.**
- A parte de coleta (§3) está proposta e fixada neste rascunho.
- A parte de H2 (§6) fica pendente da fase de H2 (`docs/tasks/lead-iota.md`).
- O código da coleta, no branch `study-c`, é provisório. Nada recebe hash de congelamento antes de a fase de H2 fechar, porque ela pode acrescentar condições ou chamadas.

**Estado da campanha: BLOCKED** (§2). Nenhuma chamada paga foi feita para esta campanha, e o teste segue selado.

Registro de contexto e decisões: `docs/campanha/execucoes.md`, seção "Campanha de teste (150 × 5) — preparação (2026-10-13)", em `main`.

## 1. Objeto e relação com os protocolos

- **Protocolo v1.0 §9.1.** O Estudo C é a campanha prospectiva de teste. Ela segue P§9 (protocolo v0.2 §§9.1–9.3) e S§13.1, S§13.2 e S§13.5.
- **H2 (S§13.1, R18)** é um contraste composto, avaliado por interseção-união: `p_H2 = max(p_i, p_ii)`.
  - (i) A fração de grupos nulos com falsa atribuição é menor em L3 que em L2 (superioridade).
  - (ii) `cob(L3) − cob(L2) > −0,02` (não inferioridade).
- **DP-15.** H2 entra por este pré-registro próprio, com α próprio. As conclusões de H1a e H1b ficam fixadas com `p_H2 = 1` na abertura do teste do Estudo B, e o Holm delas não é revisitado.
- **O M congelado não avalia H2.** `methods/m.py` nunca emite `compativel_com_variabilidade`, e `views/profiles.py` define L3 = L2. Por isso a fase de H2 vem antes da coleta (decisão D-A do usuário, 2026-10-13).
- **Q3** é análise separada. Por ora só existe o kit.

## 2. Ordem e pré-requisitos

A campanha só passa a READY_FOR_AUTHORIZATION quando os três primeiros itens estiverem cumpridos:

1. **Fase de H2** concluída, auditada e congelada (D-A).
2. **Estudo B** pré-registrado e aberto pelo usuário, com um `truth/sealed/unseal.json` válido, antes de qualquer liberação do C (D-B). O código confere isso (`habench.campaign.release`).
3. **Este pré-registro** finalizado e congelado, com hash, manifesto da campanha e registro externo à escolha do usuário.
4. **Autorização específica do usuário**, cobrindo:
   - o escopo 150 × 5 e os três perfis;
   - a região us-west-2 com perfis geo;
   - o valor adicional em US$ e o teto derivado (§3.8);
   - a liberação estreita: só `study-c-test-v1` e os `run_ids` nomeados;
   - o modo desanexado com watchdog;
   - `env -u` só na linha do runner.

## 3. Coleta (proposta fixada neste rascunho)

### 3.1 Identificadores e arquivos

| item | valor |
|---|---|
| `campaign_id` | `study-c-test-v1` |
| `run_ids` | `ctest-01`; um canário depois da autorização, se houver, também entra em `run_ids` (§3.8) |
| plano | `repro/campaign_plan_test_usw2geo.yaml`. Difere do plano do `pilot-01` (`repro/campaign_plan_us_west_2_geo.yaml`) só em: `campaign_id`, seção `test`, `ConnectionClosedError` retentável e `price_source`. `cap_usd` continua 30,0 (o teto da campanha vem do registro de liberação) |
| partição | `repro/split_manifest.csv`, SHA-256 `19aaca6e8b527e1e97738e022d22f0e125e9fb669bbb6ea449a3a3ee8c41761b`, o mesmo do manifesto do congelamento P4 |
| textos | `<HAB_DATA_DIR>/snapshots/v2/hd_int_med_disease_api_response.parquet` (`7947f47ed988937592de13da5f4cd249efcd60fc705cb12be343f2b486b7358f`) e `hd_translate_eng_leaflet_section.parquet` (`aee2c6760ef023a971664ea33552fbbdec29d6822bd42fa91138fe23504416cb`). Ficam ligados no manifesto da campanha (`data_files`) |
| watchdog | `scripts/campaign_watchdog.py`, SHA-256 `597730e340fe02b3370ff19f312e09ecd51f8e3ac71aab064486b0f9f2002469`, cópia literal do que acompanhou o `pilot-01` |
| manifesto da campanha | `repro/campaign_test_manifest.json`, escrito no congelamento com `release.campaign_manifest`. Lista este documento, o plano, a partição, o watchdog e os textos |
| registro de liberação | `<HAB_DATA_DIR>/campaign/release/study-c-test-v1.json`, **criado pelo usuário**. A sessão nunca o cria nem o preenche |

### 3.2 Amostragem

- **População:** os 600 grupos da partição `test`.
- **150 textos, um por grupo**, alocados por estrato (`stratum` do manifesto) de forma proporcional, pelos maiores restos, com empates resolvidos pelo nome.
- **Caminhada.** Em cada estrato, os grupos são visitados numa ordem com semente, `sha256("20260930|test|stratum|<estrato>")`. O sufixo `test` separa esta caminhada da do piloto. Em cada grupo visitado entra o menor medicamento elegível.
- **Elegibilidade**, as mesmas regras do piloto:
  - texto submetido V2 presente, não vazio e com no máximo 10.000 caracteres;
  - indicação em português presente, não em branco e com mais de 10 caracteres (o HealDB apaga traduções de indicações com 10 ou menos).
- **Regra de cota.** Um estrato sem elegíveis suficientes fica com todos os seus elegíveis. O déficit vai, pelos maiores restos, aos estratos que ainda têm grupos não visitados, em proporção a esses grupos. O passo se repete até 150. Se o teste inteiro não tiver 150 elegíveis: BLOCKED.
- **Registro.** Os medicamentos visitados e inelegíveis ficam em `Schedule.excluded`, só com ids e motivos. Por estrato: grupos, escolhidos, rejeitados e probabilidade operacional de inclusão (`plan-test --summary`).
- **Acesso.** A caminhada lê os textos de todos os grupos de teste visitados, inclusive os inelegíveis, e isso só acontece depois da liberação.
- **Reprodutibilidade.** `plan-test` roda para dois caminhos; os hashes têm de ser iguais, e o SHA-256 vai para `execucoes.md` antes do primeiro `run`. O ensaio dev/cal (`schedules/rehearsal-150x5.json`, `e521b1bb07d2b30d56b003095cdb167bd38bd871241131f33d582203e10fc681`) teve 5.250 chamadas e nenhum excluído, e saiu igual em duas gerações.

### 3.3 Condições, perfis, repetições e blocos

- **Condições (P§9.1):**
  - ACM isolado, sobre o texto submetido V2;
  - tradução isolada da indicação em português, por perfil;
  - pipeline completo: ACM sobre `"What this medication is indicated for:\n" + tradução.strip() + "\n\n"`, cortado em 10.000 caracteres.
- **Prompt:** `Translate to English and return only the translation: {text}`. O português é cortado em 6.000 caracteres. A chamada leva só a mensagem do usuário, sem prompt de sistema e sem cache.
- **Perfis**, com os parâmetros efetivos verificados no `prov.jsonl` do piloto:

  | perfil | modelo (perfil geo dos EUA) | temperatura |
  |---|---|---|
  | `commercial` | `us.amazon.nova-lite-v1:0` | omitida (padrão do serviço) |
  | `commercial_t0` | `us.amazon.nova-lite-v1:0` | 0,0, enviada |
  | `open_weights` | `us.meta.llama3-3-70b-instruct-v1:0` | omitida |

  - `maxTokens` é 4096; `topP` nunca é enviado.
  - Região us-west-2. A rota geo atende em us-east-1, us-east-2 ou us-west-2, e a região que atendeu não é devolvida. O ACM roda em us-west-2.
- **Cinco execuções totais** por texto e perfil, e por texto no ACM isolado: 3 referências e 2 realizações de avaliação.
  - Os papéis são fixados antes da coleta por permutação com semente e ficam gravados na agenda.
  - Cada pipeline herda papel, bloco e repetição da sua tradução.
  - Os pares-alvo são idênticos em L2 e L3; só as referências adicionais ficam acessíveis em L3 (P§9.2). O uso disso na análise fica para a fase de H2.
- **Blocos:**
  - a repetição r roda no bloco r, em 5 blocos;
  - o início de blocos consecutivos fica espaçado de pelo menos 3.600 s;
  - a ordem dentro de cada bloco é embaralhada com semente, com cada pipeline depois da sua tradução;
  - as três condições e as duas funções aparecem em todo bloco (`check_schedule`), o que dá controles nulos em todos os blocos (P§9.3).
- **Chamadas:** 750 do ACM isolado, 2.250 traduções e 2.250 pipelines, 5.250 antes das retentativas.

### 3.4 Respostas, igualdade e versões

- **Igualdade em três níveis**, como no piloto:
  1. bytes do corpo;
  2. JSON canônico (`compare.level2_canonical`);
  3. decisão do HealDB V2 sobre a resposta: o conjunto de associações presentes e `equal_level3` sobre os atributos.
- **Versões.** Uma mudança de `ModelVersion` do ACM abre um estrato novo. O Bedrock não devolve versão (`model_returned` é o id pedido), e versão igual não prova ausência de mudança interna.
- **Falha não é vazio.** Toda tentativa tem registro próprio. Falhas e chamadas `not_executed` são contadas à parte e nunca lidas como ausência de associação.

### 3.5 Retentativas

- **Limites.** Até 3 tentativas por chamada, com espera de 5 s × o número da tentativa.
- **Códigos retentáveis:** os do piloto mais `ConnectionClosedError`. As 9 falhas do `pilot-01` foram quedas de conexão marcadas como não retentáveis.
- **Retentativa não é repetição.** Ela usa o mesmo `call_id` e fica ligada à anterior por `wasInformedBy`.
- **Reservas.** Cada tentativa reserva o pior caso antes de rodar, e uma falha é conciliada pelo pior caso. Uma tentativa interrompida fica como reserva pendente: na retomada, é conciliada pelo pior caso e conta entre as 3.
- **Interação com o watchdog (§3.6).** Throttling para a execução já na primeira falha, antes de qualquer retentativa. Um erro retentável de outro tipo, como `ConnectionClosedError`, ganha uma retentativa. Se ela também falhar, são duas falhas seguidas no mesmo fluxo, e o watchdog para a execução. A terceira tentativa só acontece depois de uma retomada (§3.7), com pausa de pelo menos 3.600 s.

### 3.6 Regras de interrupção (o watchdog com hash)

O watchdog lê `prov.jsonl` e o ledger a partir do ponto em que estão quando ele inicia. Ele envia SIGTERM ao grupo de processos do runner, e SIGKILL se o grupo continuar vivo 15 s depois, no primeiro destes casos:
- **Throttling:** `ThrottlingException` ou `TooManyRequestsException`, qualquer que seja a mensagem. Isso acontece antes da política de retentativa.
- **Acesso ou validação:** HTTP 401 ou 403, ou um código iniciado por `AccessDenied`, `SubscriptionRequired`, `UnrecognizedClient`, `ExpiredToken`, `InvalidSignature`, `ValidationException` ou `ResourceNotFound`.
- **Duas falhas seguidas no mesmo fluxo** sem sucesso desse fluxo entre elas. Os fluxos são o ACM e cada perfil de tradução. Falhas de outros fluxos não contam nem zeram a sequência: falha no ACM, falha em `commercial` e nova falha no ACM param a execução.
- **Janela:** 5 falhas entre as últimas 50 tentativas.
- **Ledger:** uma conciliação acima da sua reserva.

**Condições de lançamento:**
- O pai do runner tem de colhê-lo (*reap*). O watchdog e o runner sobem com `setsid nohup` a partir de um shell que termina, como no piloto, e o init colhe os dois.
- Se o watchdog sair com 1 sem linha `STOP` no log, ele falhou (por exemplo, numa linha JSON malformada). O operador envia SIGTERM ao grupo do runner, e o estado passa a INTERRUPTED_SAFE.

### 3.7 Retomada

- **Quando retomar.** Só depois de uma interrupção por falha de infraestrutura ou por throttling, com pausa de pelo menos 3.600 s desde a parada. A retomada usa o mesmo `run_id` e a mesma agenda, e a liberação é reconferida.
- **Quando bloquear.** Um segundo throttling no mesmo bloco, um erro de acesso ou validação, ou uma conciliação acima da reserva levam a BLOCKED. Daí em diante, só com decisão do usuário.
- **Marcação.** As chamadas executadas depois de uma retomada ficam marcadas pelo instante registrado em `execucoes.md` e pelas atividades `campaign.attempt_interrupted`. Há uma sensibilidade que as exclui.
- **O que nunca muda:** não há repetições extras, o teto não sobe, e a amostra e os perfis não são reduzidos.

### 3.8 Dinheiro

- **Teto cumulativo** da campanha: o gasto total do ledger na autorização mais o adicional autorizado (`cap_usd` do registro de liberação).
- **`--budget-usd`** não passa do adicional.
- **Por tentativa:** o pior caso é reservado antes, num ledger com `flock`.
- **Canários ou testes de pré-voo** depois da autorização entram em `run_ids`, e o custo deles sai do adicional. Qualquer outro gasto no ledger depois da autorização invalida a liberação: o código recusa, e o usuário precisa de um registro novo.

## 4. Orçamento preliminar (2026-10-13)

Script: `docs/campanha/orcamento_estudo_c.py`, que lê o ledger, a agenda e o `prov.jsonl` do `pilot-01`. Saída: `<HAB_DATA_DIR>/campaign/budget/study-c-test-2026-10-13.json`, SHA-256 `5daddf56929bba31c2eb7df07f1a89da069da8deacf85c3a77101f69f681f912`, reproduzida duas vezes.

**Preços.**
- Price List pública da AWS, consultada por HTTPS em 2026-10-13. Arquivos e hashes ficam em `<HAB_DATA_DIR>/campaign/prices/2026-10-13/`.
- Os preços são iguais aos do plano:
  - InferICD10CM: US$0,0005 por unidade;
  - Nova Lite: US$0,00006 por 1K tokens de entrada e US$0,00024 por 1K de saída;
  - Llama 3.3 70B: US$0,00072 por 1K tokens, nos dois sentidos.
- Não verificável (N):
  - a unidade do ACM, 100 caracteres com mínimo de 1, que vem da página de preços registrada em 2026-10-12;
  - qual SKU fatura o perfil geo;
  - o arredondamento da fatura;
  - o saldo e os créditos da conta.

**Taxas do piloto.** O texto-repetição médio custou US$0,019282 (mínimo 0,002059, máximo 0,126663). Um texto-repetição é 1 ACM isolado, 3 traduções e 3 pipelines, e o custo inclui as falhas pelo pior caso.

| estimativa (US$) | esperado | P50 | P95 | P99 | máximo |
|---|---|---|---|---|---|
| bootstrap de 150 dos 60 textos do piloto (B = 2000, PCG64(20260930)) | 14,52 | 14,43 | 17,09 | 18,19 | 20,33 |
| sensibilidade: faixas de comprimento do teste (evento de acesso, §8) | 11,38 | 11,32 | 12,43 | 12,82 | 13,70 |

- **Retentativas novas.** As duas linhas já somam US$0,055 de retentativas de `ConnectionClosedError`: as 9 traduções que falharam no piloto, cada uma com uma tradução a mais e o filho do pipeline.
- **Faixas de comprimento.** O teste tem mais textos curtos (L0) e menos longos (L3) que dev/cal, daí a sensibilidade mais barata. A faixa `empty` tem só 2 textos no piloto.

| adicional A (US$) | teto (12,565904 + A) | P(parada pelo teto) | idem, sensibilidade |
|---|---|---|---|
| 10,0 | 22,565904 | 1,000 | 0,994 |
| 12,5 | 25,065904 | 0,923 | 0,048 |
| 15,0 | 27,565904 | 0,365 | 0,000 |
| 17,5 | 30,065904 | 0,031 | 0,000 |
| 20,0 | 32,565904 | 0,001 | 0,000 |
| 25,0 | 37,565904 | 0,000 | 0,000 |
| 30,0 | 42,565904 | 0,000 | 0,000 |

- **Risco de parada.** P(custo + 0,05 > A), sendo 0,05 a maior reserva de uma chamada. O "teto" usa o gasto do ledger em 2026-10-13. Na autorização vale o gasto daquele dia.
- **Limites por chamada:** ACM isolado ≤ US$0,045, pipeline ≤ US$0,05 e tradução ≤ US$0,0075.
- **Pior caso de toda a agenda:** US$119,90 com uma tentativa por chamada e US$359,71 com três. "within cap: False" no `estimate` e as 815 chamadas planejadas no ensaio a seco sob o teto atual de US$30 vêm das reservas pelo pior caso. Não são o custo esperado.
- **Duração:** cerca de 4,45 h sem paradas, ou 4 × 3.600 s mais o último bloco, que leva uns 1.617 s com 1.050 chamadas a 1,54 s por chamada (mediana do piloto). Cada parada com retomada (§§3.5–3.7) acrescenta pelo menos 1 h.
- **Regras:**
  - se a fase de H2 acrescentar chamadas, o orçamento é refeito;
  - se o conservador (P99) não couber no adicional autorizado, a campanha fica BLOCKED, sem reduzir amostra nem perfis.
  - O usuário escolhe A, até o teto de planejamento de US$30. **Sugestão, não decisão:** A ≥ US$20.

## 5. Análises secundárias e descritivas (fixadas aqui; nenhuma é confirmatória antes da fase de H2)

- **Unidade de inferência: o grupo (texto).** Bootstrap de grupos com reposição, B = 2000, PCG64(20260930), preservando todas as repetições do grupo.
- **(a) Conjunto de associações por perfil.** Para cada texto, a proporção de pares de realizações com conjuntos de associações diferentes (nível 3), depois a média sobre os textos. A métrica por pares não depende do número de repetições.
- **(b) ACM isolado e ACM com entrada idêntica,** agrupando as duas condições pelo SHA-256 do texto enviado. Conta textos com variação. Com 0 variações em n grupos, o limite superior Clopper–Pearson unilateral a 97,5% é `1 − 0,025^{1/n}`.
- **(c) Tradução,** por perfil:
  - textos com saídas distintas, exatas e com espaços colapsados;
  - distância de edição: a média, por texto, de Levenshtein/max(len) sobre todos os pares de saídas ok, inclusive os idênticos;
  - a mediana das medianas por texto, em caracteres brutos.

  São as definições do piloto.
- **(d) t = 0 contra o padrão.** Por texto, o número de saídas distintas em `commercial_t0` comparado com `commercial`: menos, igual ou mais.
- **(e) Comparação harmonizada com o piloto,** que teve 10 execuções contra as 5 do teste:
  - métricas por pares;
  - "variou em 5" no piloto: a média sobre as subamostras C(n_ok, 5) de cada texto;
  - "avaliação entre referências": 3 das 6 referências do piloto, com média sobre as C(6, 3) escolhas.

  Partição e composição de estratos diferem (dev/cal × teste), e isso é declarado. Não é teste de hipótese.
- **(f) Concordância por bloco**, como no piloto.
- **Falhas e `not_executed`** por condição e perfil, sempre à parte.

## 6. Pendente da fase de H2 (não decidido aqui)

Ver `docs/tasks/lead-iota.md`.
- O estimando operacional de H2 na campanha (S§13.1): grupo nulo, falsa atribuição e cobertura sob ruído. Inclui quais intervenções deliberadas valem e como são pontuadas.
- θ de variabilidade com 3 referências e a sua calibração em cal (S§13.5). O `pilot-01` tem 17 grupos de cal.
- O bootstrap com blocos dentro dos grupos (S§13.2).
- A simulação de precisão.
- O modo, confirmatório ou só de estimativa, o α próprio (DP-15) e a regra de decisão.
- Os scripts de análise congelados.
- Se a fase acrescentar condições ou chamadas, o plano, a agenda, o orçamento e o §3 mudam numa versão nova deste rascunho.

## 7. Roteiro de execução (proposto; só vale depois dos quatro pré-requisitos)

1. Reverificar os preços na Price List pública, se o usuário renovar a exceção D-C, e registrar.
2. **Congelar:**
   - fazer o commit do código no branch (`code_commit`);
   - escrever `repro/campaign_test_manifest.json` com `release.campaign_manifest(repo, data_dir, "study-c-test-v1", code_commit)`;
   - fazer o commit do manifesto;
   - registrar os hashes.
3. **Usuário:**
   - pré-registro e `unseal.json` do Estudo B;
   - pré-registro deste documento;
   - o registro de liberação, com os campos:
     - `campaign_id`, `preregistration` e `date`;
     - `campaign_manifest_sha256`, `code_commit` e `plan_sha256`;
     - `run_ids`;
     - `additional_usd`, `ledger_spent_usd_at_authorization` (o `spent` que o `estimate` imprime naquele dia) e `cap_usd`.
4. **Sessão:** `uv run --frozen python -m habench.campaign verify-release --plan repro/campaign_plan_test_usw2geo.yaml` tem de sair com 0.
5. **Agenda:**
   - rodar `plan-test --plan repro/campaign_plan_test_usw2geo.yaml --out <C>/schedules/study-c-test-v1.json` e, de novo, com `--out <C>/schedules/study-c-test-v1.check.json`;
   - a segunda cópia também contém textos de teste: nunca vai para `/tmp`, fica com modo 0600 sob o prefixo negado aos workers e é apagada depois de os hashes conferirem;
   - conferir que os SHA-256 são iguais e registrá-los;
   - a agenda fica com modo 0600.
6. **Conferência:** `estimate` (com o teto da liberação) e `run` a seco.
7. **Lançamento**, igual ao do piloto: primeiro o watchdog, depois o runner, os dois com `setsid nohup` a partir de um shell que termina. `env -u AWS_SHARED_CREDENTIALS_FILE -u AWS_CONFIG_FILE -u AWS_EC2_METADATA_DISABLED` vai só na linha do runner, que usa `--paid --budget-usd <A>`. Antes disso, a sessão principal acrescenta a exceção estreita no CLAUDE.md.
8. **Supervisão:** o log do watchdog e o `status`. Se o watchdog falhar (§3.6): SIGTERM ao grupo do runner e INTERRUPTED_SAFE.
9. **Fim:** `status`, `compare` e a análise congelada, rodada uma vez.

## 8. Evento de acesso (declarado)

Em 2026-10-13, a sessão principal leu a coluna `stratum` das 600 linhas de teste de `repro/split_manifest.csv` e tabulou as faixas de comprimento do texto em inglês: L0 159, L1 227, L2 132, L3 59, `empty` 23.
- É metadado comitado; nenhum texto de teste foi lido.
- As contagens entram só na sensibilidade do orçamento (§4), que o usuário aceita ou recusa.
- O script do orçamento não relê as linhas de teste.

## 9. Em aberto para o congelamento

- **Watchdog:** um código de saída próprio para falha interna, distinto do 1 de STOP. Seria versão nova, com hash novo.
- **Manifesto da campanha:** um comando de CLI para escrevê-lo, no lugar da chamada direta a `campaign_manifest`.
- **Arquivos do manifesto:** a lista pode crescer com a fase de H2 (scripts de análise).
- **Preços:** reverificação.
- **Registro externo** do pré-registro, à escolha do usuário.
