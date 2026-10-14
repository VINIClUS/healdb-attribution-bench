# Execuções da campanha (Estudo C) — registro da sessão principal

Só a sessão principal executa chamadas pagas. Todas usam o plano `repro/campaign_plan.yaml` e o ledger cumulativo `/home/vinicius/hab-data/campaign/ledger.jsonl`, com teto de US$30.

Cada execução guarda sua proveniência em `/home/vinicius/hab-data/campaign/<run_id>/`:
- `prov.jsonl`;
- `run.json`;
- `raw/`, com os corpos HTTP brutos.

As agendas ficam em `/home/vinicius/hab-data/campaign/schedules/`.

## Agendas

| arquivo | origem | chamadas | pior caso (1 tentativa) |
|---|---|---|---|
| `smoke.json` | `plan-smoke` | 100 ACM (20 textos dev × 5, `ds_text_submitted` exato da V2) | US$0,4875 |
| `pilot.json` | `plan-pilot` | 600 ACM isolado, 1.800 traduções, 1.800 ACM do pipeline | US$96,18 (limite rígido; o esperado é bem menor, ver abaixo) |
| `canary_bedrock.json` | subconjunto do piloto: 1 tradução por perfil, o texto PT mais curto, bloco 0 | 3 | US$0,005 |
| `probe.json` | 1 ACM (o texto do smoke mais curto, 118 caracteres) + 1 tradução Nova Lite | 2 | US$0,002 |

**Estimativa do piloto** (`estimate`, textos reais):
- ACM isolado: US$2,72, exato.
- Pipeline completo: valor esperado de US$8,16. É um proxy e não um limite: cada texto é precificado pelo texto ACM da V2 do mesmo medicamento.
- Traduções: no máximo US$3,46.

O esperado total fica abaixo de US$15, dentro do critério de seguir (≤ ~US$25). Mesmo assim, a execução paga reserva o custo exato de cada texto e para no teto.

## Execuções

| run_id | data | agenda | resultado | ledger |
|---|---|---|---|---|
| `smoke-dry` | 2026-09-30 | `smoke.json` | simulação: 100 chamadas planejadas, nada gravado | — |
| `smoke-01` | 2026-09-30 17:37–17:38 UTC | `smoke.json` | 100/100 falhas `SubscriptionRequiredException` ("The AWS Access Key Id needs a subscription for the service") | US$0,4875 (pior caso das falhas) |
| `canary-bedrock-01` | 2026-09-30 17:39 UTC | `canary_bedrock.json` | 3/3 falhas `AccessDeniedException` ("Your account is currently being verified…") | US$0,0050 (pior caso das falhas) |
| `probe-01` | 2026-09-30 18:10 UTC | `probe.json` | ACM: `SubscriptionRequiredException` de novo. Bedrock (Nova Lite): `ThrottlingException` "Too many tokens per day, please wait before trying again." já na primeira chamada do dia, com 3 tentativas pela política de retentativa | US$0,0040 (pior caso das falhas) |
| `probe-02` | 2026-10-01 00:01:34–00:01:52 UTC | `probe.json` | ACM: `SubscriptionRequiredException`. Bedrock: `ThrottlingException` "Too many tokens per day" já na primeira chamada do novo dia UTC: a cota diária efetiva da conta é zero | US$0,0040 (pior caso das falhas) |
| `probe-03` | 2026-10-01 18:48:45–18:49:02 UTC | `probe.json` | ACM: **ok** (HTTP 200, `ModelVersion` 3.3.0.20251001, 986 ms). Bedrock (Nova Lite, perfil AWS default): `ThrottlingException` (HTTP 429) "Too many tokens per day, please wait before trying again." nas 3 tentativas | US$0,0040: US$0,001 do ACM (2 unidades) e US$0,00297 de falhas pelo pior caso |
| `probe-04` | 2026-10-01 19:13:27–19:13:44 UTC | `probe_use1.json` (us-east-1) | ACM: **ok** (HTTP 200, `comprehendmedical.us-east-1`, `ModelVersion` 3.3.0.20251001). Bedrock (Nova Lite on-demand, `bedrock-runtime.us-east-1`): `ThrottlingException` (HTTP 429) "Too many tokens per day" nas 3 tentativas; request ids `aecfa0c9-85f7-4dca-857e-e609816a866c`, `456f1e0a-96fa-4917-b84e-cc5088bf5019`, `39b24c32-9a8e-4dc3-b796-df042b9c9304` | US$0,0040: US$0,001 do ACM e US$0,00297 de falhas pelo pior caso |
| `smoke-02` | 2026-10-01 19:41:09–19:43:19 UTC | `smoke.json`, plano congelado (us-east-2), com watchdog | **100/100 ok**, 1 tentativa cada; `ModelVersion` 3.3.0.20251001; latência mediana de 1,07 s | US$0,4875: 975 unidades × US$0,0005, igual ao estimado |
| `probe-05` | 2026-10-12 17:50:33–17:50:35 UTC | `probe_usw2geo.json`, plano us-west-2 geográfico | **2/2 ok.** ACM (`comprehendmedical.us-west-2`, `ModelVersion` 3.3.0.20251001, 1,10 s). Nova Lite (`us.amazon.nova-lite-v1:0`, 25 → 13 tokens, 1,00 s, `end_turn`): a primeira tradução atendida na conta | US$0,0010046 |
| `canary-bedrock-02` | 2026-10-12 17:51:00–17:51:02 UTC | `canary_bedrock_usw2geo.json` | **3/3 ok**, 1 tentativa cada. `commercial`, `commercial_t0` (t = 0 aceito) e `open_weights` (Llama, `maxTokens` = 4096 aceito) | US$0,00006324 |
| `pilot-01` | 2026-10-12 17:51:50 – 2026-10-13 03:02:30 UTC | `pilot_usw2geo.json`, plano us-west-2 geográfico, com watchdog | **4.182/4.200 ok.** 9 falhas `ConnectionClosedError`, a primeira chamada ao Bedrock dos blocos 1 a 9, e 9 filhos do pipeline não executados. `ModelVersion` 3.3.0.20251001 nas 2.391 respostas do ACM. O watchdog não interveio | US$11,5689624, com as 9 falhas pelo pior caso |

**Total do ledger (2026-10-13):** US$12,565904, com 4.415 pares reserva/conciliação.
- Nenhum pendente e nenhuma conciliação acima da reserva.
- Até 2026-10-01: US$0,995874 (219 pares).
  - US$0,4895 vem de chamadas atendidas: o `smoke-02` e os ACM do `probe-03` e do `probe-04`.
  - O resto é de falhas conciliadas pelo pior caso (D5). O serviço recusou essas requisições antes de processá-las.
- Em 2026-10-12 e 13:
  - `probe-05`: US$0,0010046;
  - `canary-bedrock-02`: US$0,00006324;
  - `pilot-01`: US$11,5689624.

**Situação (2026-10-13).** O piloto §9.2 rodou (`pilot-01`), com o resultado na seção "Resultado do piloto".
- O bloqueio D6 está resolvido: o ACM foi ativado e as cotas do Bedrock estão nos padrões da AWS em us-west-2.
- `docs/deviations.md` está registrado no manifesto do congelamento e não muda. Por isso a resolução fica registrada aqui.

O texto a seguir é a situação em 2026-10-01, mantida como histórico.

**Situação (2026-10-01):** a campanha continua bloqueada (D6), por dois motivos.
- O Comprehend Medical exige assinatura ou ativação da conta.
- O Bedrock recusa por cota diária de tokens, já na primeira chamada. É um sintoma típico de cota zero ou mínima em conta nova.

Os dois problemas pedem ação do titular da conta: concluir a verificação, ativar o serviço ou pedir aumento de cota. A sessão principal não altera configurações da conta.

**Conclusão (2026-10-01 00:02 UTC).** Nesta sessão o piloto §9.2 não pode rodar:
- o Comprehend Medical exige assinatura ou ativação da conta;
- a cota diária de tokens do Bedrock é efetivamente zero, porque a recusa persiste no novo dia UTC.

Resolver isso exige ação do titular da conta. As opções:
- concluir a verificação da conta;
- ativar o Comprehend Medical;
- pedir aumento de cota ("tokens per day") para os modelos do plano via Service Quotas ou AWS Support.

A autorização do usuário (smoke, piloto e teto de US$30) continua válida. O harness está pronto, e o piloto começa com:

```
HAB_PAID_CALLS=1 uv run --frozen --extra campaign python -m habench.campaign run --plan repro/campaign_plan.yaml \
  --schedule /home/vinicius/hab-data/campaign/schedules/pilot.json --run-id pilot-01 --paid --budget-usd 29
```

Antes disso, repetir o smoke (`smoke.json`, run id novo) e conferir o critério de seguir.

### Retomada de 2026-10-01, depois da liberação informada pelo usuário

**O que o usuário informou.**
- O Comprehend Medical e o Bedrock foram ativados.
- A cota diária do Bedrock "já está configurada".
- O Bedrock deve usar o perfil AWS default, e não a chave de API temporária colada no chat.

**Cuidados com a chave.** A chave não foi usada nem gravada. Antes de cada execução, conferimos que nenhuma variável `AWS_BEARER_TOKEN_*` estava definida: com ela, o botocore 1.43.105 assinaria as chamadas ao Bedrock com bearer em vez do perfil.

**Preços conferidos** (Price List pública da AWS, `pricing.us-east-1.amazonaws.com`, us-east-2, e página de preços do Comprehend Medical). Os valores batem com `repro/campaign_plan.yaml`:
- `InferICD10CM` síncrono: US$0,0005 por unidade até 2 M unidades, na publicação de 2026-09-11. Uma unidade são 100 caracteres, com mínimo de 1 unidade por requisição.
- Nova Lite: US$0,00006 por 1K tokens de entrada e US$0,00024 por 1K de saída.
- Llama 3.3 70B: US$0,00072 por 1K tokens, entrada e saída.
- As duas cotações do Bedrock são da publicação de 2026-09-30.

O ledger usa esses preços, não a fatura.

**Agendas conferidas.** As quatro agendas carregam o SHA do plano e do `split_manifest.csv` atuais. Os grupos são só de dev e cal; o piloto tem 3.010 chamadas de dev e 1.190 de cal.

**Watchdog.** As execuções longas rodam acompanhadas de `/home/vinicius/hab-data/orchestration/campaign_watchdog.py`, que fica fora do repositório e não muda código congelado. Ele envia SIGTERM ao grupo de processos do runner:
- no primeiro throttling;
- em qualquer erro de acesso ou validação;
- em 2 falhas seguidas no mesmo fluxo;
- com 5 falhas nas últimas 50 tentativas;
- numa conciliação acima da reserva.

As regras foram testadas sem custo nos `prov.jsonl` de `probe-02` e `canary-bedrock-01` e em arquivos sintéticos. A parada também foi testada num grupo de processos de teste.

**Resultado do `probe-03`.**
- O Comprehend Medical está liberado.
- O Bedrock continua recusando o Nova Lite em us-east-2 pela cota diária de tokens, já na primeira chamada do dia.
  - As chamadas foram a `https://bedrock-runtime.us-east-2.amazonaws.com`.
  - Request ids: `8fa417cc-b073-4c40-ac34-1295c0b11db7`, `6d4be064-2a06-4f5b-8506-0632b3be6787` e `2ebfbbb9-3961-418a-aee1-acbfd94cbba5`.
  - Isso mostra que a cota diária efetiva, com o perfil default, não comporta nem uma requisição. Uma requisição são ~4,1K tokens: ~30 de entrada mais `max_tokens` = 4096, se a cota descontar `max_tokens` na admissão, como faz a cota por minuto.
  - Não mostra que a cota seja zero: um aumento pequeno, de poucos milhares de tokens por dia, também recusaria todas as chamadas.

Pela instrução do usuário (se a sonda ainda desse "Too many tokens per day", parar e avisar), o canário, o smoke e o piloto não foram executados. A demanda de tokens do piloto, para dimensionar a cota, está nesta tabela:

| modelo | chamadas | tokens reais | se a cota descontar `max_tokens` = 4096 por requisição |
|---|---|---|---|
| Nova Lite (`commercial` e `commercial_t0`) | 1.200 | ~0,6 M | ~5,2 M |
| Llama 3.3 70B | 600 | ~0,3 M | ~2,6 M |

O piloto dura cerca de 10 h, então toda essa demanda cai numa única janela de 24 h.

### Desvio: us-east-1 (2026-10-01)

**Superado em 2026-10-01** pelo plano em us-east-2 (seção seguinte). `repro/campaign_plan_us_east_1.yaml` fica no repositório como registro e não é usado. Os ids reservados para ele (`canary-bedrock-02`, `smoke-02`, `pilot-01`) ficam livres.

**Origem.** Instrução do usuário depois do `probe-03`: "us-east-2 não está disponível on-demand, tente us-east-1".

**O que muda.** O piloto passa a usar o plano `repro/campaign_plan_us_east_1.yaml`. As diferenças para `repro/campaign_plan.yaml`, conferidas campo a campo, são:
- `region` = `us-east-1`;
- o texto de `price_source`;
- o modelo do perfil `open_weights` e a chave dele em `token_prices`.

Todo o resto é idêntico: teto, semente, `max_tokens`, retentativas, espaçamento, smoke e piloto.

**O que não muda.** `repro/campaign_plan.yaml` continua igual: tem hash no manifesto do congelamento e é o plano registrado no congelamento. Qual plano uma futura campanha de teste vai usar é decisão do usuário no pré-registro.

**O Comprehend Medical também muda de região.** Uma única `region` do plano cria os dois clientes (`habench.campaign.aws.real_clients`), e o código congelado não permite separar as regiões.
- O sucesso do ACM em us-east-2 (`probe-03`) não vale para us-east-1.
- Regra de parada: se o ACM falhar em us-east-1 com o Bedrock funcionando, parar e relatar.

**Llama 3.3 70B via perfil geográfico.** Segundo a tabela de disponibilidade regional do model card da AWS (consultada em 2026-10-01), o modelo não tem chamada on-demand na região em us-east-1.
- Lá ele só roda pelo perfil de inferência geográfico dos EUA, `us.meta.llama3-3-70b-instruct-v1:0`, cujas regiões de destino são us-east-1, us-east-2 e us-west-2.
- O Converse não informa qual região atendeu. Para o estudo de repetibilidade, isso é um fator de confusão só no perfil `open_weights`, registrado como limitação desses resultados.
- O custo não muda: US$0,00072 por 1K tokens nas três regiões, conferido na Price List.
- O perfil geográfico usa as cotas de inferência entre regiões, que podem não ser as que o usuário aumentou. O canário é a primeira verificação do Llama.

**Nova Lite.** Tem chamada on-demand na região em us-east-1 (`amazon.nova-lite-v1:0`), segundo o model card.

**Preços em us-east-1.** Iguais aos de us-east-2:
- `InferICD10CM`: US$0,0005 por unidade (publicação de 2026-09-11);
- Nova Lite: US$0,00006 por 1K tokens de entrada e US$0,00024 por 1K de saída;
- Llama 3.3 70B: US$0,00072 por 1K tokens, entrada e saída;
- as duas cotações do Bedrock são da publicação de 2026-09-30T23:02:55Z.

**Agendas `*_use1.json`** (em `/home/vinicius/hab-data/campaign/schedules/`):
- `smoke_use1.json` e `pilot_use1.json` foram regenerados com `plan-smoke`/`plan-pilot` a partir do novo plano;
- `probe_use1.json` e `canary_bedrock_use1.json` são cópias com o novo `plan_sha256`;
- as quatro são idênticas às originais, chamada a chamada e na lista de exclusões, exceto pelo `plan_sha256`;
- as execuções a seco e o `estimate` dão os mesmos valores das agendas originais.

**Ids de execução:** `probe-04`, `canary-bedrock-02`, `smoke-02` e `pilot-01`.

**Resultado do `probe-04` (us-east-1).**
- O Comprehend Medical responde em us-east-1.
- O Nova Lite on-demand em us-east-1 é recusado pela cota diária de tokens já na primeira chamada, como em us-east-2.
- Nas duas regiões, a cota diária efetiva não comporta nem uma requisição (~4,1K tokens se `max_tokens` contar). O padrão é o mesmo nas duas regiões, o que indica uma restrição da conta, e não falta de disponibilidade regional.
- Pelos model cards, o Nova Lite também tem chamada on-demand na região em us-east-2, e us-east-2 é a única região com Llama 3.3 70B na região. A recusa em us-east-2 é, portanto, de cota, e não de disponibilidade.

Pela regra do usuário (parar se a sonda ainda der "Too many tokens per day"), o canário, o smoke e o piloto não foram executados. O perfil geográfico do Llama e as cotas entre regiões não foram exercitados. Os comandos são os de "Como retomar", com `--plan repro/campaign_plan_us_east_1.yaml` e `--schedule .../<agenda>_use1.json`.

### Plano em us-east-2 com perfis geográficos (2026-10-01)

**Instrução do usuário:** "faça o plano em us-east-2 e pode alterar a cota ou usar Global/Geo cross-region".

**Chamadas à AWS fora do runner.** O plano aprovado não previa nenhuma. Todas foram de leitura e gratuitas, com o perfil default e sob a permissão de cota do usuário:
- Service Quotas, em us-east-2 e us-east-1: `ListServiceQuotas`, `ListAWSDefaultServiceQuotas`, `ListRequestedServiceQuotaChangeHistory`, `GetServiceQuota` e `GetAWSDefaultServiceQuota`;
- Bedrock, em us-east-2 e us-east-1: `ListFoundationModels` e `ListInferenceProfiles`;
- Support, em us-east-1: `DescribeSeverityLevels`, para saber se a API de suporte está disponível. A resposta foi `SubscriptionRequiredException`: a conta está no plano Basic.

A sessão não fez nenhum pedido de cota. Os dois pedidos abertos são do usuário.

**O que as cotas mostram** (us-east-2, 2026-10-01 16:26 -03):
- **Cotas zeradas.** 257 das 265 cotas de inferência do Bedrock estão aplicadas em 0, embora os padrões da AWS sejam positivos. Entre elas estão todas as do Nova Lite e do Llama 3.3 70B: on-demand, entre regiões e as 48 globais. Em us-east-1 vale o mesmo para os dois modelos. É uma restrição da conta.
- **Cotas positivas.** As únicas cotas de inferência positivas são:
  - o limite diário entre modelos (`Cross-Model Max Tokens Per Day`, 150 M);
  - Guardrails;
  - GPT-5.6 no endpoint bedrock-mantle, que o harness não usa.
- **Disponibilidade.** Segundo `ListFoundationModels`, em us-east-2 o Nova Lite e o Llama 3.3 70B aceitam `ON_DEMAND` e `INFERENCE_PROFILE`. Ou seja, a recusa em us-east-2 é de cota, e não de disponibilidade.
- **Perfis geográficos.** `us.amazon.nova-lite-v1:0` e `us.meta.llama3-3-70b-instruct-v1:0` encaminham para us-east-1, us-east-2 e us-west-2.

| código | cota (us-east-2) | aplicada | padrão AWS | ajustável | rota | situação |
|---|---|---|---|---|---|---|
| `L-45E0AD92` | Model invocation max tokens per day for Amazon Nova Lite (doubled for cross-region calls) | 0 | 5.760.000.000 | não | as duas | falta pedir ao suporte |
| `L-7C42E72A` | Cross-region model inference tokens per minute for Amazon Nova Lite | 0 | 8.000.000 | sim | geográfica | pedido do usuário, caso 179088259000052 |
| `L-89F8391A` | Cross-region model inference requests per minute for Amazon Nova Lite | 0 | 4.000 | não | geográfica | falta pedir ao suporte |
| `L-0E7AA8B7` | Cross-region model inference tokens per minute for Meta Llama 3.3 70B Instruct | 0 | 600.000 | sim | geográfica | pedido do usuário, caso 179088248700589 |
| `L-DEDE703C` | Cross-region model inference requests per minute for Meta Llama 3.3 70B Instruct | 0 | 800 | não | geográfica | falta pedir ao suporte |
| `L-22EF3256` | On-demand model inference requests per minute for Meta Llama 3.3 70B Instruct | 0 | 400 | não | na região | falta pedir ao suporte |
| `L-372A660C` | On-demand model inference tokens per minute for Meta Llama 3.3 70B Instruct | 0 | 300.000 | não | na região | falta pedir ao suporte |

Para o Nova Lite on-demand em us-east-2 não aparece cota por minuto; só a diária.

**Consequência.**
- Os dois pedidos abertos, ambos de tokens por minuto entre regiões, não liberam as chamadas sozinhos. As cotas de requisições por minuto e a cota diária do Nova Lite continuam em 0.
- Essas cotas não aceitam pedido pelo Service Quotas. Precisam entrar nos casos abertos, por resposta do usuário no console; a API de suporte exige plano pago.
- Global não é opção. Os model cards não oferecem perfil global para esses dois modelos, e as cotas globais estão em 0.

**Escolha do plano na hora de rodar.** A escolha é feita com uma leitura gratuita das cotas, sem sonda paga:
- **Plano congelado.** Se `L-45E0AD92`, `L-22EF3256` e `L-372A660C` ficarem positivas, usar `repro/campaign_plan.yaml` com as agendas originais: sem desvio e sem roteamento entre regiões.
- **Plano geográfico.** Se ficarem positivas só as cotas da rota geográfica (`L-45E0AD92`, `L-7C42E72A`, `L-89F8391A`, `L-0E7AA8B7` e `L-DEDE703C`), usar o plano geográfico descrito abaixo.
- **Nenhum dos dois.** Caso contrário, continuar parado.

**Plano geográfico** (`repro/campaign_plan_us_east_2_geo.yaml`).
- **Diferenças para o plano congelado**, conferidas campo a campo:
  - `price_source`;
  - os ids dos três perfis: `us.amazon.nova-lite-v1:0` no comercial e no comercial com t = 0, e `us.meta.llama3-3-70b-instruct-v1:0` no `open_weights`;
  - as chaves de preço correspondentes.
- **O resto é idêntico:** região (us-east-2), teto, semente, `max_tokens`, retentativas, espaçamento, smoke e piloto.
- **Preços.** São iguais nas três regiões de destino para os dois modelos, conferido na Price List.
- **Agendas `*_use2geo.json`:**
  - o smoke e o piloto foram regenerados;
  - a sonda e o canário são cópias;
  - as quatro são idênticas às originais exceto pelo `plan_sha256`;
  - as execuções a seco passam.
- **Fator de confusão.** O Converse não informa qual região atendeu.
  - Com o plano geográfico, isso afeta os três perfis de tradução e também mistura o contraste de temperatura (comercial versus comercial com t = 0).
  - Depois do primeiro canário bem-sucedido, conferir se o corpo bruto traz algum campo de região. Se não trouxer, registrar como limitação de todos os resultados de tradução.

**Smoke.** Como usa só o ACM, que responde em us-east-2, pode rodar com o plano congelado e `smoke.json` em qualquer dos casos.

### Resultado do smoke (`smoke-02`, 2026-10-01)

O usuário autorizou rodar o smoke só com ACM enquanto as cotas do Bedrock estão zeradas. A execução usou o plano congelado e `smoke.json`, sem desvio, com o watchdog. O watchdog viu as 100 tentativas e saiu sem intervir.

**Critério de seguir para o piloto, parte ACM, atendido:**
- 100 de 100 chamadas ok;
- custo igual a 975 × US$0,0005;
- nenhuma reserva pendente.

O piloto continua bloqueado só pelas cotas do Bedrock.

**Repetibilidade na execução** (`smoke-02/compare.json`): 20 textos × 5 repetições em cerca de 2 minutos.
- Em todos os 20 grupos, o corpo HTTP bruto é idêntico nas 5 repetições (nível 1). Nenhum dos 200 pares difere no nível 2.
- `ModelVersion` é 3.3.0.20251001 em todas as respostas.
- Nessa escala não há variação detectável para entrada idêntica. O limite de detecção é o de 5 repetições por texto, numa janela curta.

**Comparação com a V2 armazenada** (`smoke-02/compare_v2.json`, script `docs/campanha/compare_v2.py`, exploratória):

| medida | resultado |
|---|---|
| texto enviado igual ao `ds_text_submitted` da V2 | 20/20 |
| resposta igual à da V2 no nível 2 (JSON canônico sem `ResponseMetadata`) | **0/20** |
| `ModelVersion` | V2: 3.2.0.20251001; agora: 3.3.0.20251001 |
| conjunto de entidades igual (texto, categoria, tipo, posições) | 12/20 (Jaccard médio 0,947) |
| códigos CID-10-CM do conceito principal iguais | 16/20 (Jaccard médio 0,971) |
| todos os códigos listados iguais | 13/20 (Jaccard médio 0,970) |
| entidades no total | 386 na V2 e 386 agora |
| diferença absoluta média de score nas entidades presentes nas duas | 0,142 |

As 5 repetições de cada texto dão a mesma comparação com a V2.

**Leitura (exploratória).**
- Para entrada idêntica, o ACM foi determinístico na janela do smoke.
- Entre a coleta da V2 e hoje, a versão do modelo mudou, e as respostas mudaram com ela: os scores em todas as respostas, as entidades em 8 de 20 textos e o conjunto de códigos principais em 4 de 20.
- Chamar o serviço de novo não reproduz as respostas da V2. A resposta armazenada é a única evidência do que a V2 recebeu.

### Retomada de 2026-10-12

**O que o usuário informou e autorizou.**
- A AWS está funcionando: as cotas do Bedrock foram liberadas depois dos casos de suporte.
- A sessão principal pode usar o AWS CLI com as credenciais root, "com cuidado".
- A sessão principal edita `.claude/settings.json` durante a campanha.
- O escopo é sonda, canário, piloto §9.2, análise exploratória e registro.
- Se alguma cota necessária estiver em 0 ou abaixo do pico da agenda, a sessão para e avisa. Não pede aumento de cota.
- Os relatórios de `docs/relatorios/` entram no git e o marcador do headroom entra no `.gitignore`. Assim a proveniência das execuções grava `git_dirty: false`.

**Liberação do CLI (item aberto).**
- Saíram do `deny` de `.claude/settings.json` só `Bash(aws:*)`, `Bash(rtk aws:*)` e `Bash(rtk proxy aws:*)`.
- O env continua com `AWS_SHARED_CREDENTIALS_FILE` e `AWS_CONFIG_FILE` em `/dev/null`, então testes e subagentes seguem isolados.
- Só os comandos da sessão principal usam `env -u AWS_SHARED_CREDENTIALS_FILE -u AWS_CONFIG_FILE -u AWS_EC2_METADATA_DISABLED`.
- O CLI faz só leituras gratuitas. Toda chamada paga passa pelo runner e pelo ledger.
- **Restaurado em 2026-10-13** (commit `87c4819`). As três entradas voltaram ao `deny`, e o `.claude/settings.json` ficou idêntico ao anterior à liberação. `tests/test_guards.py` passa (5/5), e `aws --version` volta a ser negado.

**Cotas lidas em 2026-10-12.**
- Fonte: Service Quotas, leituras gratuitas. Os JSON estão em `/home/vinicius/hab-data/campaign/quotas/2026-10-12/`, com o ID da conta mascarado.
- A identidade do CLI é o usuário root da conta.
- Em us-east-2, 45 das 911 cotas do Bedrock estão em 0. Em 2026-10-01 eram 257 das 265 cotas de inferência.

| código | cota | us-east-2 | us-east-1 | us-west-2 | pico da agenda |
|---|---|---|---|---|---|
| `L-22EF3256` | On-demand RPM, Llama 3.3 70B | **4** | não existe | não existe | 30 |
| `L-372A660C` | On-demand TPM, Llama 3.3 70B | 300.000 | não lida | não lida | 134K |
| `L-DEDE703C` | Cross-region RPM, Llama 3.3 70B | **8** | **8** | 800 | 30 |
| `L-0E7AA8B7` | Cross-region TPM, Llama 3.3 70B | 600.000 | 600.000 | 600.000 | 134K |
| `L-89F8391A` | Cross-region RPM, Nova Lite | 200 | 200 | 4.000 | 51 |
| `L-7C42E72A` | Cross-region TPM, Nova Lite | 8.000.000 | não lida | 8.000.000 | 227K |
| `L-45E0AD92` | Max tokens per day, Nova Lite | 564.480.001 | não lida | 5.760.000.000 | 5,3M |

- O Llama 3.3 70B não tem cota diária própria.
- Os dois pedidos de cota seguem `CASE_OPENED` (casos 179088259000052 e 179088248700589). Os TPM pedidos estão aplicados. As RPM do Llama em us-east-2 e us-east-1 não subiram.

**Simulação do pico** (local, sem custo).
- Na ordem da agenda do piloto, supondo ACM de 1 s, Nova de 1–4 s e Llama de 2–10 s, o pico fica entre 5 e 15 chamadas do Llama por 60 s.
- A rota on-demand (4 RPM) estoura em todos os cenários.
- A rota geográfica de us-east-2 (8 RPM) estoura sempre que o Llama leva até 4 s. O watchdog pararia o runner no primeiro throttling.

**Decisão.** Pela regra do usuário, a sessão parou e avisou. O usuário escolheu a rota geográfica a partir de us-west-2.

### Plano em us-west-2 com perfis geográficos (2026-10-12)

**O plano.** `repro/campaign_plan_us_west_2_geo.yaml`, SHA-256 `83e06fd518513591eb05fd71095702e7549a75a76ff4760635e6a61b4b910142`. As diferenças foram conferidas campo a campo.
- Contra o plano geográfico de us-east-2: `region` e `price_source`.
- Contra o plano congelado: essas duas, os ids dos três perfis (`us.`) e as chaves de preço.
- O resto é idêntico.

**O ACM também muda para us-west-2.** Uma única região cria os dois clientes.
- O sucesso do ACM em us-east-2 (`smoke-02`) não vale para us-west-2. A sonda confere.
- Uma chamada gratuita de controle (`ListICD10CMInferenceJobs`) respondeu em us-west-2.

**Perfis.** `us.amazon.nova-lite-v1:0` e `us.meta.llama3-3-70b-instruct-v1:0` estão ativos em us-west-2 e encaminham para us-east-1, us-east-2 e us-west-2. O fator de confusão é o mesmo do plano geográfico de us-east-2: a região que atendeu não é informada.

**Preços** (Price List de us-west-2, conferidos em 2026-10-12). Iguais aos do plano:
- `InferICD10CM` síncrono: US$0,0005 por unidade até 2 M, vigência 2024-08-01;
- Nova Lite: US$0,00006 por 1K tokens de entrada e US$0,00024 por 1K de saída;
- Llama 3.3 70B: US$0,00072 por 1K, entrada e saída;
- as duas cotações do Bedrock têm vigência 2026-10-01.

**Agendas `*_usw2geo.json`.**
- O smoke e o piloto foram regenerados com `plan-smoke`/`plan-pilot`. A sonda e o canário são cópias.
- As quatro são idênticas às `*_use2geo.json` exceto pelo `plan_sha256`.
- As execuções a seco da sonda e do canário passam.
- O `estimate` do piloto dá os valores de sempre: ACM isolado US$2,72 (exato), pipeline esperado US$8,16 e traduções até US$3,46.

**Ids de execução:** `probe-05`, `canary-bedrock-02` e `pilot-01`.

**Resultado da sonda e do canário (2026-10-12).**
- **ACM.** Responde em us-west-2 com o mesmo `ModelVersion` de us-east-2 (3.3.0.20251001).
- **Nova Lite.** Os perfis `commercial` e `commercial_t0` deram a mesma tradução da medicação 1895: "Cod is INDICATED for the relief of moderate pain.". Latência de 0,47 a 1,00 s; `latencyMs` do serviço de 271 a 338 ms.
- **Llama 3.3 70B.** Aceitou `maxTokens` = 4096. Traduziu como "Codeine is INDICATED for the relief of moderate pain.": expandiu a marca para o princípio ativo. Usou 61 → 14 tokens, em 0,51 s.
- **Região que atendeu.** Não aparece no corpo nem nos cabeçalhos HTTP, que trazem só `date`, `content-type`, `content-length`, `connection` e `x-amzn-requestid`. Fica registrada como limitação de todos os resultados de tradução, como previsto.
- **Critério de seguir.** Com os tokens reais da ordem de 300 → 250 por tradução, as traduções custam cerca de US$0,3. O total esperado do piloto fica em ~US$11: US$2,72 do ACM isolado, ~US$8,16 do pipeline e ~US$0,3 das traduções. Está abaixo de ~US$25, então segue.
- **Ledger:** US$0,996942, com 224/224 pares e nenhum pendente.
- **Request ids.** `probe-05`: `eca9fcf1-1065-494a-bfa4-9247a0402e57` e `22fe57de-4fc4-41d7-95dc-7b62034e41a0`. `canary-bedrock-02`: `5691be50-197f-4735-ac81-bd3fede39dfa`, `21562b33-b59f-48a7-8c50-41b6f3829051` e `d1c13ada-83ac-4ff1-ac49-d703d1861f7f`.

### Resultado do piloto (`pilot-01`, 2026-10-12 e 13)

**Execução.**
- O plano foi o `repro/campaign_plan_us_west_2_geo.yaml`, com a agenda `pilot_usw2geo.json` (`schedule_sha256` `cc0cf23a…7055`). A proveniência grava o commit `58a45da` com `git_dirty: false`.
- Os 10 blocos começaram exatamente a cada 3.600 s, de 17:51:50 a 02:51:50 UTC. Cada bloco levou cerca de 11 min.
- Foram 4.191 tentativas, uma por chamada; nenhuma chamada foi refeita.
- O watchdog acompanhou tudo e saiu com "runner ended; 4191 service attempts seen".

**Custo e consumo** (ledger a preço público):

| componente | chamadas ok | custo | latência mediana | tokens de entrada / saída |
|---|---|---|---|---|
| ACM isolado | 600 | US$2,72, igual ao estimado | 1,32 s | — |
| ACM do pipeline | 1.791 | US$8,54 (proxy da estimativa: US$8,16) | 1,31 s | — |
| tradução `commercial` | 598 | US$0,039 | 0,87 s | 158.410 / 113.782 |
| tradução `commercial_t0` | 597 | US$0,040 | 0,88 s | 158.029 / 113.546 |
| tradução `open_weights` | 596 | US$0,234 | 1,04 s | 192.857 / 104.905 |

- Todas as traduções terminaram em `end_turn`; nenhuma foi cortada por `max_tokens`.
- O total do piloto foi de US$11,57, contra os ~US$11 esperados depois do canário.

**As 9 falhas.**
- **Onde aconteceram.** Cada uma foi a primeira chamada ao Bedrock de um dos blocos 1 a 9, de 0 a 3 s depois do início do bloco. A latência foi de 3 a 8 ms: a requisição não chegou ao serviço.
- **Causa.** A conexão HTTP reaproveitada foi fechada durante a espera de 1 h entre blocos.
- **Por que viraram falha.** `ConnectionClosedError` não está na lista de erros com retentativa do plano, e as retentativas do botocore estão desligadas (D5). Por isso a chamada terminou como falha, e o filho no pipeline ficou não executado.
- **Unidades afetadas.** 9 unidades de tradução (2 `commercial`, 3 `commercial_t0`, 4 `open_weights`) e os pares delas no pipeline ficaram com 9 repetições em vez de 10. As falhas têm registro próprio e não são lidas como ausência.
- **Para uma próxima execução:** pôr `ConnectionClosedError` na lista de retentativa. Isso muda o plano, então é um desvio.

**Resultados** (exploratórios; `docs/campanha/analise_piloto.py` → `pilot-01/analysis.json`):

| ACM | resultado |
|---|---|
| ACM isolado: textos com mais de uma resposta distinta nas 10 repetições, nos níveis 1, 2 e 3 | **0/60**. O limite de detecção é ≈ 3/60 = 0,05 por texto (95%) |
| ACM com entrada idêntica (isolado e pipeline, por medicamento × SHA-256 do texto): grupos com variação | **0/258** |
| `ModelVersion` | 3.3.0.20251001 nas 2.391 respostas |

| tradução isolada | textos com variação | saídas distintas em 10 (média) | concordância com as outras repetições |
|---|---|---|---|
| `commercial` (Nova Lite, temperatura padrão) | **56/60** | 7,87 | ~0,15 |
| `commercial_t0` (Nova Lite, t = 0) | **37/60** | 3,47 | ~0,57 |
| `open_weights` (Llama 3.3 70B, temperatura padrão) | **50/60** | 4,75 | ~0,37 |

- Colapsar espaços em branco não muda nenhuma contagem.
- **Contraste de temperatura:** t = 0 teve menos saídas distintas que a temperatura padrão em 51 de 60 textos, o mesmo número em 9 e mais em nenhum.

O nível 3 é a decisão V2 do HealDB sobre cada resposta: preset V2, espaço WHO, hierarquia v2.

| pipeline (tradução → ACM → decisão) | unidades com conjunto de associações variável | com atributos variáveis (nível 3 estrito) | associações instáveis / presentes em alguma repetição | pares de repetições com decisão diferente | desses, com a mesma entrada |
|---|---|---|---|---|---|
| `commercial` | **38/60** | 49/60 | 267/499 (0,535) | 1.178/2.682 | **0** |
| `commercial_t0` | **21/60** | 32/60 | 116/418 (0,278) | 529/2.673 | **0** |
| `open_weights` | **29/60** | 38/60 | 221/448 (0,493) | 776/2.664 | **0** |

- **Status da decisão.** Todas as 2.391 respostas do ACM são válidas; não há nenhuma `failed` nem `missing`.
  - 179 das 180 unidades do pipeline têm entidades (`ok`).
  - A outra é o medicamento 2858 (Esmeron) no perfil `open_weights`. As 10 respostas são válidas e sem entidades (`empty`): é ausência real, de execução que aconteceu.
  - As traduções do Llama dessa unidade são traduções completas, não recusas. Com as do Nova, o ACM acha entidades.
- **Funções.** A pergunta é que fração das realizações de avaliação dá uma decisão que já aparece entre as 6 referências da unidade.
  - Na decisão: 179/240 (0,746) em `commercial`, 221/238 (0,929) em `commercial_t0` e 211/238 (0,887) em `open_weights`.
  - No texto traduzido: 60/240 (0,250), 187/238 (0,786) e 153/238 (0,643).
- **Blocos.** A concordância com as outras repetições é plana ao longo das 9 h, sem tendência.
  - Na decisão: `commercial` 0,52–0,59 por bloco, `commercial_t0` 0,77–0,82 e `open_weights` 0,66–0,74.
  - Na tradução: 0,14–0,17, 0,55–0,59 e 0,35–0,40.
- **Exemplo:** medicamento 2186, perfil `commercial_t0`.
  - As 10 traduções são todas distintas, com 4.438 a 4.484 caracteres, e dão 9 conjuntos de associações distintos.
  - Há 23 associações instáveis. Por exemplo, K51 aparece em 8 de 10 e E061 em 1 de 10.

**Leitura (exploratória).**
- **ACM.** Foi determinístico para entrada idêntica ao longo das 9 h, com uma única `ModelVersion`.
- **Origem da variação.** Neste piloto, toda a variação da decisão acompanha a variação da tradução: nenhum par de repetições com o mesmo texto traduzido teve decisão diferente.
- **Temperatura 0.** Reduz a variação, mas não a elimina. 37 de 60 textos ainda variam, e a decisão varia em 21 de 60 unidades. Isso confirma o cuidado do §9.2: temperatura zero não garante repetibilidade.
- **Llama.** Na temperatura padrão, varia menos que o Nova na temperatura padrão e mais que o Nova com t = 0.

**Decisão após o piloto (§9.5; exploratória, dev/cal).**
- **Há variação relevante no desfecho** (presença de associação) no pipeline completo, nos três perfis de tradução, inclusive com t = 0. Ela não vem do tempo, porque é plana entre blocos, e acompanha a tradução, não o ACM.
- **H2.** Não é declarada confirmada nem refutada. No protocolo confirmatório, continua com p = 1 no Holm (D7.3), porque a campanha de teste não está autorizada.
- **Campanha de teste** (150 textos do teste × 5 execuções por perfil, §9.2). Cabe ao usuário decidir se o piloto a justifica, e também o orçamento: o teto de US$30 foi autorizado só para o smoke e o piloto.
  - **Fatos para essa decisão.** Há variação no desfecho. O custo medido foi de US$0,0193 por texto-repetição (US$11,57 / 600, com os três componentes e os três perfis). Nesse ritmo, 750 textos-repetições custariam ~US$14,5, sem retentativas. Os textos do teste podem ter outro comprimento.
  - **O que ela exige, e não foi feito:**
    - autorização do usuário;
    - pré-registro próprio (DP-15);
    - θ calibrado só em cal: deste piloto, só os 17 grupos de cal servem;
    - a abertura do teste selado.

**Limitações.**
- **Região que atendeu.** É desconhecida, porque o perfil geográfico encaminha entre us-east-1, us-east-2 e us-west-2. A variação da tradução pode incluir a do roteamento, e isso também mistura o contraste de temperatura.
- **Região do ACM.** O ACM rodou em us-west-2, e não em us-east-2 como no smoke. A `ModelVersion` é a mesma.
- **Janela única.** Foram uma janela de 9 h e uma `ModelVersion`. O determinismo do ACM vale para essa janela.
- **Falhas.** Há 9 unidades com 9 repetições, por causa das falhas de conexão.
- **Pipeline.** Roda sem o mascaramento `<drug>` (D5). O piloto mistura 43 grupos de dev e 17 de cal.
- **Estatuto.** Nada aqui é confirmatório.

**Saídas** (em `/home/vinicius/hab-data/campaign/pilot-01/`):
- `analysis.json`: SHA-256 `6f7d484a0a962a419e3fa376f963c20d6256f6a7d210f471754927712b7a569d`. O script reproduz o arquivo bit a bit (conferido em duas execuções e a partir de `docs/campanha/`).
- `compare.json` (`habench.campaign compare --run-id pilot-01`, código congelado, 72 min de CPU): SHA-256 `3ff516c7aed62956718928bdc423be63613aaf722936ef0251154ee3c967ce79`. Tem 429 linhas: 249 do ACM e 180 de tradução.
  - **Conferência cruzada com `analysis.json`: 0 divergências.** Foram comparadas 180 linhas de tradução (`n_ok`, saídas distintas exatas e normalizadas) e 240 do ACM (`n_ok`, distintas nos níveis 1 e 2 por `ModelVersion`). As duas implementações são independentes e dão as mesmas contagens por unidade.
  - As 9 linhas restantes do ACM têm `model_version` nulo e `n_ok` = 0. São as 9 chamadas do pipeline não executadas, contadas à parte e sem conteúdo.
- **Distância de edição entre traduções** (do `compare.json`):

  | perfil | pares com texto diferente | distância normalizada média (média dos textos) | mediana das medianas por texto |
  |---|---|---|---|
  | `commercial` | 2.274/2.682 | 0,062 | 25 caracteres |
  | `commercial_t0` | 1.156/2.673 | 0,0097 | 0 |
  | `open_weights` | 1.666/2.664 | 0,040 | 9,5 caracteres |

  Com t = 0, a maioria dos pares é idêntica, e as diferenças que sobram são pequenas. Mesmo assim, elas mudam a decisão em 21 de 60 unidades.

## Como retomar (quando a conta estiver liberada)

Esta seção é histórica. O piloto rodou em 2026-10-12, pelos passos abaixo, com o plano de us-west-2 e `env -u AWS_SHARED_CREDENTIALS_FILE -u AWS_CONFIG_FILE -u AWS_EC2_METADATA_DISABLED` na linha do runner.

**Ações do titular da conta (us-east-2).** A sessão principal não altera configurações de conta.
1. **Comprehend Medical.** Resolvido em 2026-10-01: `probe-03` respondeu com sucesso.
2. **Bedrock.** Pedir aumento das cotas diárias de tokens on-demand (Service Quotas, Amazon Bedrock) de `amazon.nova-lite-v1:0` e `meta.llama3-3-70b-instruct-v1:0`, ou esperar a conta amadurecer. Com cota zero, até a primeira chamada do dia é recusada.

   Em 2026-10-01 a cota foi dada como configurada, mas o `probe-03` ainda foi recusado. Conferir:
   - se o aumento foi aplicado em **us-east-2 (Ohio)**, e não em outra região;
   - se ele vale para chamadas **on-demand na própria região**, e não para inferência entre regiões (perfis `us.`);
   - se o pedido já foi aprovado ou ainda está pendente no histórico de pedidos de cota;
   - se foi feito na mesma conta das credenciais do perfil default;
   - se o valor aplicado é de pelo menos ~4,2K tokens por requisição e da ordem de 0,6 M por dia para o piloto (5,2 M se a cota descontar `max_tokens`).

   A demanda do piloto está na tabela acima.

**Comandos, a partir da raiz do repositório e só pela sessão principal:**
1. **Sonda** (pior caso US$0,002):

   `HAB_PAID_CALLS=1 uv run --frozen --extra campaign python -m habench.campaign run --plan repro/campaign_plan.yaml --schedule /home/vinicius/hab-data/campaign/schedules/probe.json --run-id probe-NN --paid --budget-usd 0.01`
2. **Smoke** (100 ACM, pior caso US$0,49), com `--schedule .../smoke.json --run-id smoke-02 --budget-usd 2`. Depois:
   - `uv run --frozen python -m habench.campaign compare --run-id smoke-02`;
   - comparar com as respostas V2 armazenadas.
3. **Seguir ou não:**
   - `uv run --frozen python -m habench.campaign estimate --plan repro/campaign_plan.yaml --schedule /home/vinicius/hab-data/campaign/schedules/pilot.json`;
   - o custo medido por chamada no smoke vezes as chamadas do piloto tem de ficar ≤ ~US$25.
4. **Piloto.** São 4.200 chamadas e no mínimo cerca de 10 h, por causa do espaçamento de 3.600 s entre blocos. Rodar desanexado:

   Primeiro o watchdog, que lê `prov.jsonl` e o ledger a partir de onde estão quando ele inicia; depois o runner, que escreve o arquivo pid:

   ```
   C=/home/vinicius/hab-data/campaign; rm -f $C/pilot-01.pid
   setsid nohup python3 /home/vinicius/hab-data/orchestration/campaign_watchdog.py --run-dir $C/pilot-01 \
     --ledger $C/ledger.jsonl --pid-file $C/pilot-01.pid --log $C/pilot-01.watchdog.log > /dev/null 2>&1 < /dev/null &
   setsid nohup bash -c "echo \$\$ > $C/pilot-01.pid; exec env HAB_PAID_CALLS=1 uv run --frozen --extra campaign \
     python -m habench.campaign run --plan repro/campaign_plan.yaml --schedule $C/schedules/pilot.json \
     --run-id pilot-01 --paid --budget-usd 25" > $C/pilot-01.log 2>&1 < /dev/null &
   ```

   A execução retoma pelo mesmo `--run-id` e para no teto cumulativo de US$30 do ledger.
   - Uma tentativa interrompida pelo watchdog fica como reserva pendente.
   - Na retomada, ela é conciliada pelo pior caso (`worst_case_orphan`) e conta entre as 3 tentativas da chamada.
5. **Análise exploratória:**
   - `uv run --frozen python -m habench.campaign compare --run-id pilot-01`;
   - as funções de referência e avaliação (6 + 4) estão fixadas na agenda.

## Campanha de teste (150 × 5) — preparação (2026-10-13)

**Pedido.** Briefing do usuário (2026-10-13): preparar a campanha prospectiva de teste do Estudo C (150 textos do teste × 5 execuções totais por perfil, §9.2) e executá-la só com autorização humana específica. O teto de planejamento informado (US$30 adicionais) não é autorização.

**Decisões do usuário (2026-10-13).**
- **H2 antes da coleta.** O M congelado não avalia H2.
  - Ele nunca emite `compativel_com_variabilidade` (`src/habench/methods/m.py:21-22`).
  - L3-R e L3-M são as mesmas vistas de L2-R e L2-M (`src/habench/views/profiles.py:6,19`).
  - Rodar M em L3 daria L3 ≡ L2 por construção, que é identidade e não teste.

  Avaliar H2 exige uma fase formal de desenvolvimento em dev/cal: θ, contrastes e verdade da campanha, pontuação da célula `variabilidade` (SPEC 9.3), θ calibrado em cal (S§13.5), bootstrap com blocos (S§13.2), auditoria e congelamento. A coleta de teste espera essa fase. Olhar desfechos do teste antes impediria um H2 confirmatório nesses grupos.
- **Ordem.** A liberação do Estudo C só vale depois de o usuário pré-registrar e abrir o Estudo B (`truth/sealed/unseal.json`). O Estudo C terá registro de liberação próprio, e `habench.seal` não muda.
- **Preços.**
  - Os preços oficiais atuais vêm da AWS Price List pública, por HTTPS e sem credenciais.
  - É exceção pontual, só de leitura, à regra "No paid or external calls" do `CLAUDE.md`, autorizada pelo usuário para esta verificação.
  - Sem o CLI `aws` e sem WebFetch.
  - Se o download for bloqueado, os preços ficam como não verificados e valem os de 2026-10-12, marcados como desatualizados.

**Contexto recuperado** (V = verificado nesta sessão, sem chamadas pagas; I = informado pelo pesquisador e ainda não verificado; N = não verificável):

| item | estado | |
|---|---|---|
| repositório | `main`, HEAD `80dc95da402c10237d52fecbe2395d6d669576be` (o prefixo `80dc95d` é único), árvore limpa | V |
| remoto | `origin` (github.com/VINIClUS/healdb-attribution-bench). `main` está 126 commits à frente do último `origin/main` conhecido, sem fetch. Diverge de Dec(2026-09-30), "git local e sem remoto". Não foi tocado | V |
| protocolos | v0.2 `7bfed6c0…797a34c` confere com `docs/protocolo/SHA256SUMS`. v1.0 `ec98d7ca…34f9`, manifesto `1c1b3228…8c5d` e tag `freeze-v1.0` conferem com `docs/freeze_record.md` | V |
| código congelado | nenhuma diferença nos caminhos congelados entre o `code_commit` `720f606` e o HEAD. Os 18 commits seguintes são de documentação, `repro/` e `.claude/` | V |
| selo do Estudo B | `truth/sealed/` só tem `test_levels.json`, que não foi lido. Não há `unseal.json`, e `truth/` não tem `test/` | V |
| `pilot-01` | `run.json`: 4.200 chamadas, 4.182 ok, 9 falhas, 9 `not_executed`, 4.191 tentativas, US$11,5689624, `completed`. O watchdog terminou ("runner ended; 4191 service attempts seen") | V |
| processos pagos | nenhum processo do runner nem do watchdog. O pid 44728 de `pilot-01.pid` não existe | V |
| hashes | `compare.json` `3ff516c7…ce79`, `analysis.json` `6f7d484a…569d`, plano us-west-2 `83e06fd5…0142` e agenda `pilot_usw2geo.json` `cc0cf23a…7055` são iguais aos registrados acima | V |
| conferência cruzada | Recomputada de `compare.json` e `analysis.json`. Nas 180 unidades de tradução (`n_ok`, distintas exatas e distintas normalizadas), 0 divergências. Nas 240 linhas do ACM por unidade e `ModelVersion` (`n_ok`, distintas nos níveis 1 e 2), 0 divergências. As 9 linhas com `model_version` nulo são exatamente os filhos de pipeline das 9 traduções que falharam | V |
| distância de edição | Por texto, a média de Levenshtein/max(comprimentos) sobre **todos** os pares não ordenados de traduções ok, inclusive os idênticos (distância 0); depois, a média dos 60 textos: 0,0620, 0,0097 e 0,0396. A "mediana" é a mediana das medianas por texto, em caracteres brutos: 25, 0 e 9,5. Pares por texto: C(n_ok, 2), com totais de 2.682, 2.673 e 2.664 | V |
| t = 0 | conjunto de associações variável em 21 de 60 unidades; tradução variável em 37 de 60 | V |
| parâmetros efetivos (1.800 traduções) | `commercial`: `us.amazon.nova-lite-v1:0`, temperatura omitida. `commercial_t0`: o mesmo modelo, com `temperature` = 0.0 enviado. `open_weights`: `us.meta.llama3-3-70b-instruct-v1:0`, temperatura omitida. Em todas, `maxTokens` = 4096 enviado e `topP` nunca enviado. Clientes em us-west-2; boto3 e botocore 1.43.105; commit `58a45da`, `git_dirty` falso. O Bedrock não devolve versão do modelo (`model_returned` é o id pedido), e a região que atendeu é desconhecida | V |
| ledger | 4.415 pares reserva/conciliação, nenhum pendente e nenhuma conciliação acima da reserva. Total de US$12,565904; saldo sob o teto cumulativo de US$30: US$17,434096 | V |
| autorização da campanha de teste | inexistente: Dec(2026-09-30), "não está autorizada", e protocolo v1.0 §9.1. O deny do `aws` foi restaurado (`87c4819`), e o env aponta as credenciais para `/dev/null` | V |
| testes de guarda verdes ao fim da sessão anterior | ainda não reexecutados nesta sessão | I |
| saldo e créditos da conta AWS; fatura; região que atendeu cada tradução; mudança interna de modelo com a mesma versão | — | N |

**Divergências entre o briefing e as evidências.**
- **"Duas implementações independentes".** A independência é parcial: `analise_piloto.py` importa `level2_canonical` de `habench.campaign.compare`, então a concordância no nível 2 compartilha a canonicalização. O objeto comparado são contagens de saídas distintas por unidade. Elas não provam igualdade de conteúdo nem correção das associações.
- **"Nova t = 0: 0,0097; mediana 0".** A média está na escala normalizada; a mediana, em caracteres brutos.
- **As 9 linhas.** Aparecem com `n_failed` = 1 em `compare.json`, porque a ferramenta não separa `not_executed` de falha. Em `analysis.json` são `not_executed` (2, 3 e 4 por perfil). Não são respostas vazias nem ausência de associações.
- **H2.** O briefing supõe que H2 seja avaliável na campanha. Com o código congelado, não é (ver "Decisões").

**Evento de acesso.**
- Para planejar o orçamento, a sessão leu a coluna `stratum` de todas as linhas de `repro/split_manifest.csv`, inclusive das 600 de teste.
- Contou as faixas de comprimento EN do teste: L0 159, L1 227, L2 132, L3 59, `empty` 23.
- É metadado comitado e usado pelo split. Nenhum texto, resposta ou saída de teste foi lido.
- A estimativa de custo primária usa só dev/cal; essa contagem entra só como sensibilidade.

**Isolamento.**
- Todo código do Estudo C fica no branch `study-c` (worktree `~/code/hab-wt/study-c`). Ele não entra nos caminhos congelados de `main` enquanto o teste do Estudo B não terminar, porque `habench.seal.code_reasons` fecha o portão do B com qualquer diferença em relação ao `code_commit`.
- `main` recebe só documentação. `decisoes.md`, `deviations.md`, `SPEC.md` e os protocolos não mudam: têm hash no manifesto do congelamento.
- O código da coleta preparado agora é provisório. Nada no branch é congelado antes de a fase de H2 fechar, porque ela pode acrescentar condições ou chamadas à agenda.

**Estado: BLOCKED.** Pré-requisitos, nesta ordem:
1. a fase de desenvolvimento de H2 concluída, auditada e congelada;
2. o Estudo B pré-registrado e aberto pelo usuário;
3. o pré-registro do Estudo C finalizado e congelado;
4. a autorização específica do usuário, cobrindo:
   - escopo 150 × 5, perfis e região;
   - adicional em US$ e teto derivado do ledger;
   - liberação estreita dos grupos de teste;
   - modo desanexado com watchdog;
   - `env -u` só na linha do runner.

Nesta preparação não há chamada paga nem abertura do teste.

### Preparação — resumo de fechamento (2026-10-13)

**Commits.** Nenhum push.
- Em `main`: `1c81241` (registro de contexto e decisões) e este resumo.
- No branch `study-c` (worktree `~/code/hab-wt/study-c`, a partir de `1c81241`):
  - `c9340c3` desenho de teste provisório: `plan_test` com liberação e ensaio dev/cal, `campaign.release`, `plan-test` e `verify-release`, e o plano `repro/campaign_plan_test_usw2geo.yaml`;
  - `2ffd38c` cópia literal do watchdog em `scripts/campaign_watchdog.py` (SHA-256 `597730e340fe02b3370ff19f312e09ecd51f8e3ac71aab064486b0f9f2002469`) e testes das regras de parada;
  - `ef00a8f` os snapshots V2 dos textos ligados no manifesto da campanha; a agenda de teste recusa `--snapshots`;
  - `e5bc0e9` script do orçamento preliminar, `docs/campanha/orcamento_estudo_c.py`;
  - `a6d9d2a` rascunho do pré-registro (`docs/campanha/preregistro_estudo_c_teste.md`) e brief da fase de H2 (`docs/tasks/lead-iota.md`).

**O que o código provisório faz** (no branch, não congelado).
- **Agenda de teste.** `plan_test` só abre a partição `test` com uma `VerifiedRelease` do mesmo plano e da mesma campanha; sem ela, planeja um ensaio sobre dev/cal no mesmo desenho.
  - Cotas por estrato, com o déficit de elegíveis redistribuído pelos maiores restos.
  - 3 referências e 2 avaliações; repetição r no bloco r, em 5 blocos.
  - O piloto continua byte a byte: os hashes de ouro sintéticos conferem, e a agenda real do `pilot-01` se regenera com SHA-256 `cc0cf23a…7055`.
- **`verify_release` não escreve nada.** Exige:
  - o registro do usuário em `<HAB_DATA_DIR>/campaign/release/<id>.json`;
  - o `unseal.json` do Estudo B, conferido só por hash e com data anterior à liberação; a lista selada não é lida;
  - o manifesto da campanha e os arquivos que ele lista, inclusive os dois parquet de textos;
  - o código igual ao `code_commit`, e o plano;
  - `cap_usd` = gasto do ledger na autorização + adicional, e nenhum outro gasto no ledger desde a autorização.
- **`run` e `estimate`** de uma agenda de teste reconferem a liberação a cada início ou retomada.
  - O teto passa a ser o da liberação; `--budget-usd` ≤ adicional.
  - O SHA-256 do registro entra na proveniência.
  - Ensaio nunca roda pago.
- **O plano de teste** só difere do plano do piloto em `campaign_id`, `test`, `ConnectionClosedError` retentável e `price_source`. `cap_usd` continua 30,0.

**Preços (D-C).** A Price List pública foi lida por HTTPS (curl, sem credenciais) e o índice de ofertas foi publicado em 2026-10-13T03:50:15Z. Os arquivos estão em `<HAB_DATA_DIR>/campaign/prices/2026-10-13/` e são dados não confiáveis, lidos com `python3 -I`.

| arquivo | versão | SHA-256 |
|---|---|---|
| `offer_index.json` | — | `d2d7f2e3877e7eb20e23612432f94d41b85555118926b3662e622e667cabf83c` |
| `region_index_comprehendmedical.json` | — | `ed84487ddff641596e4f5733d4a2488f647ae7f1b0ef6e702d9b0efeeda3263e` |
| `region_index_AmazonBedrock.json` | — | `b13851e2602c96bed3e548a43752ccd870af00f29a76547d7f9b1761b0828d4e` |
| `region_index_AmazonBedrockFoundationModels.json` | — | `9fb6940208c8378ae2b59df4567d799f27ce3449518a2be6f6f95b428af070c8` |
| `comprehendmedical_us-west-2.json` | 20260911124629 | `7a08f7cb23ab0d442f3cb351d014f88971d96655e88dbf1e3d2db2d73525851c` |
| `AmazonBedrock_us-west-2.json` | 20261010182242 | `a55bfd337456373adf9a8ef07127bee50f17e5c2ef68a959f0987e8f21be049b` |
| `AmazonBedrockFoundationModels_us-west-2.json` | 20261012084008 | `2c5f5197573cb8d69506e610fcd52f230c75024fc5f7d48c5592292cc76f969b` (sem SKU de Nova Lite nem de Llama 3.3) |

- **Preços conferidos (V), iguais aos do plano:**
  - InferICD10CM: US$0,0005 por unidade até 2M unidades/mês (SKU `GP89PE5SUC898PW6`, vigência 2024-08-01);
  - Nova Lite: US$0,00006/0,00024 por 1K tokens (`HJN3FHKSCN79D72P`, `KCCADSF94FEZMYTQ`);
  - Llama 3.3 70B: US$0,00072 por 1K tokens nos dois sentidos (`YG6YJNWVVBZWXEPZ`, `4PHC4EWVFE6CZFY5`).

  Os preços do Bedrock são sob demanda, com vigência 2026-10-01.
- **Não verificáveis (N):**
  - a unidade de 100 caracteres com mínimo de 1, que vem da página de preços registrada em 2026-10-12;
  - qual SKU fatura o perfil geo;
  - o arredondamento da fatura;
  - saldo e créditos.

**Verificações sem custo (V).**
- **Suítes.**
  - Branch `study-c`, numa execução: `1174 passed, 49 deselected, 3 xfailed`, inclusive `test_guards`.
  - `main`: `1054 passed, 49 deselected, 3 xfailed`, o mesmo do congelamento.
- **Selo do Estudo B.** `habench.seal status` em `main` dá `test: closed`, com o único motivo "no unseal record".
- **Hashes de referência.**
  - `sha256sum -c` em `docs/protocolo`: OK;
  - protocolo v1.0: `ec98d7ca…34f9`;
  - manifesto do congelamento: `1c1b3228…8c5d`.
- **`analysis.json` do piloto.** Reproduzido num caminho temporário novo: `6f7d484a…569d`, igual ao original. `pilot-01/` ficou intacto.
- **Ensaio dev/cal** (`<HAB_DATA_DIR>/campaign/schedules/rehearsal-150x5.json`, `e521b1bb07d2b30d56b003095cdb167bd38bd871241131f33d582203e10fc681`, igual em duas gerações).
  - **Agenda:** 5.250 chamadas (750 + 2.250 + 2.250), 0 excluídos.
  - **`estimate`:** pior caso de US$119,90 com uma tentativa e US$359,71 com três.
  - **Execução a seco:** 815 chamadas planejadas sob o teto atual. É artefato das reservas pelo pior caso, não o custo esperado.
- **Nada foi escrito.** O ledger continua com SHA-256 `7e0d42485dd8eae84ec60d479095bd5210e50b4cbd579934e63a9fd13ec32659`, e não há diretório de execução.
- **Sem custo.** Nenhuma chamada à AWS, e nenhum processo de runner ou watchdog ativo.

**Orçamento preliminar** (detalhes no §4 do rascunho; saída `<HAB_DATA_DIR>/campaign/budget/study-c-test-2026-10-13.json`, `5daddf56929bba31c2eb7df07f1a89da069da8deacf85c3a77101f69f681f912`).
- **Custo da campanha:** esperado de US$14,52, P95 de US$17,09 e P99 de US$18,19, pelo bootstrap de 150 dos 60 textos do piloto. A conta já inclui US$0,055 das retentativas novas de `ConnectionClosedError`.
- **Sensibilidade pelas faixas de comprimento do teste:** esperado de US$11,38 e P99 de US$12,82.
- **Risco de parada pelo teto, por adicional A:** 36,5% com A = US$15; 3,1% com US$17,5; 0,1% com US$20; 0 com US$25 ou US$30. O teto é 12,565904 + A.
- **Duração:** cerca de 4,45 h.

**Achados registrados no rascunho.**
- **Regra de sequência do watchdog.** As falhas contam por fluxo: falha no ACM, falha em `commercial` e nova falha no ACM param a execução.
- **Condições do watchdog:**
  - o pai do runner tem de colhê-lo; o lançamento do piloto, com `setsid nohup` a partir de um shell que termina, atende;
  - uma linha JSON malformada encerra o watchdog com saída 1, sem `STOP`, e o operador para o runner (INTERRUPTED_SAFE).
- **Canários depois da autorização entram em `run_ids`.** Qualquer outro gasto invalida a liberação.
- **Agenda de teste:** gerada duas vezes, com o SHA-256 registrado antes do primeiro `run`.

**Estado: BLOCKED**, com os quatro pré-requisitos acima, nesta ordem. Próximo passo: a sessão principal lança a fase de H2 (lead ι, `docs/tasks/lead-iota.md` no branch). As perguntas semânticas bloqueantes desse brief precisam de decisão do usuário antes da implementação.

## Fechamento de 2026-10-14

**Pedido.** Duas instruções do usuário, em 2026-10-14:
1. encerrar e congelar a fase H2 como exploratória, com o mecanismo definido por ele;
2. priorizar o caminho crítico até os resultados finais dos Estudos B e C, sem abrir o B, sem acessar dados selados e sem gastar sem autorização específica.

### H2 congelada como exploratória

| item | valor |
|---|---|
| tag | `h2-exploratory-freeze-v1`, anotada e local. Objeto `914ac763335e14d7eb5f74c1f33bf658f206a478`, commit `9ca2df1860f8ce2967956b739d1c891ba559f665`, no branch `h2-close` |
| commits | `40377ed` (scripts), `d5e9840` (registro: aceitação no §15, congelamento no §16, errata no §17) e `9ca2df1` (manifesto) |
| manifesto | `repro/h2_closing_manifest.json`, SHA-256 do blob `ce7d85d6f81b42bd53fa9f257a6cd63ec9858bec3abe7cc65fe65fe406f49d72`, bloco `freeze` |
| manifesto do lead | `repro/h2_manifest.json`, `3724574eddabf894b1d733375be11ed695a9c20d72dd00923eca824128f87ca0`, sem mudança |
| cópia da evidência de `/tmp` | `/home/vinicius/hab-data/h2/exploratory-freeze-v1/tmp/`, só leitura: 13.633 arquivos e 65.072.300 bytes. `SHA256SUMS` `ae4e12f6719e7d195697bddd1c052bcec8d5d6a7523c78d97e3672b2e83f5e5a` |
| conferências | runs 27 a 36, todos com saída 0 (`/home/vinicius/hab-data/h2/closing/logs/`). O 35, antes da tag, e o 36, depois dela, dão `ok: true` sem problemas |

- **Aceitação.**
  - Feita pela sessão principal, sobre o parecer independente de `dba98e4` (`docs/auditorias/h2_fechamento.md`) e a verificação própria de cada mudança posterior (registro, §15).
  - **O commit final não foi auditado independentemente.**
  - Nenhuma revisão nova foi feita nem pedida, porque nenhuma regra vigente a exige.
- **Declarações.**
  - H2 permanece exploratória.
  - θ* = 3 é recuo operacional, não limiar certificado.
  - p_H2 = 1 não demonstra ausência de efeito.
  - O problema de erro tipo I permanece.
  - O congelamento não converte resultados exploratórios em confirmatórios.
- **Pré-requisito 1 do Estudo C: atendido**, com três ressalvas:
  - a fase é exploratória;
  - o commit final não teve auditoria independente;
  - o canal D-H2.23 continua aberto e é classificado por execução (registro, §16.4; Estudo B abaixo).
- **Patches 01 a 03.** Entram como arquivos e não estão aplicados (run 27). O 03, destinado a este arquivo, fica superado por esta entrada.
- **Evidência reutilizada**, com a correspondência conferida:
  - os pareceres U4 e de fechamento, preservados sem edição;
  - as saídas e os logs 01 a 26: cada entrada do manifesto anterior confere com o disco (run 35);
  - `check_manifest`, com saída idêntica às dos logs 01 e 25 (run 32);
  - `check_engines`, refeito com saída idêntica byte a byte (run 29).
- **Não refeito:**
  - a suíte padrão em `h2-close`, porque `src/` e `tests/` são iguais aos de `4d75e6a`;
  - a simulação literal;
  - o mutante de A-2;
  - `verify_release`.
- **Custo:** nenhuma chamada paga e nenhuma revisão paga em 2026-10-14.

### Estudo B — pronto para a abertura (não aberto)

**Estado.** Não aberto. A abertura cabe só ao usuário (protocolo v1.0 §7.1 e §7.2): registrar o protocolo num serviço escolhido por ele e criar `<HAB_DATA_DIR>/truth/sealed/unseal.json`. Nenhum dado de teste foi gerado ou lido.

**Passo 0 de P§7.3**, rodado antes da abertura, como o protocolo o coloca. Os logs estão em `/home/vinicius/hab-data/b-test-v1/logs/`, no `main` @ `636e449`, com os caminhos congelados iguais aos de `720f606`.

| log | comando | resultado |
|---|---|---|
| `00a` | `sha256sum -c SHA256SUMS` em `docs/protocolo` | OK nas 4 linhas |
| `00b` | `habench.seal status` | `test: closed`, com o único motivo "no unseal record" |
| `00c` | `seal.require_open("test")` | `SealedError`, como o checklist (§10) pede sem registro de abertura |
| `00d` | `uv run --frozen --offline pytest` | `1054 passed, 49 deselected, 3 xfailed`, o mesmo do congelamento |
| `00e` | `uv run --frozen --offline pytest -m dumps` | `49 passed, 1057 deselected`, em 15 min |

`--frozen --offline` só impede o `uv` de reescrever `uv.lock`, que é caminho congelado.

**D-H2.23 no Estudo B: não exige barreira nova.** A classificação segue a regra do usuário de 2026-10-14 e se apoia no código de `720f606` e nos caminhos reais desta máquina.
- **O que o processo do método pode ler.**
  - A política (`views/isolation.py`, `default_policy`) e o Landlock (`landlock`) permitem a vista do contraste, os prefixos do interpretador, as entradas de `sys.path`, `/usr`, `/lib`, `/lib64`, `/etc` e `/dev/null`, `/dev/urandom` e `/dev/random`.
  - O filho nasce por `spawn` (`env/rpc.py`) e herda o `sys.path` do runner. Com o lançamento na raiz e `python -m`, esse `sys.path` é a raiz do repositório (inclusive `.git`), a biblioteca do CPython do `uv`, a venv e `src/` (`python -m site`).
  - Não há diretório de escrita (`scratch` vazio), e a raiz da verdade não pode ficar sob um caminho permitido (`landlock` recusa).
- **Onde o passo 1 grava dados derivados do teste.**
  - A verdade, as vistas e as execuções vão para `HAB_DATA_DIR` = `/home/vinicius/hab-data` (`oracle/truth.py`, `views/build.py`, `runner/batch.py`), fora de todo caminho legível pelo filho.
  - O passo 2 (`eval score`) grava `repro/analysis/test_test-v1/` só depois de todos os shards terminarem, quando não há processo de método.
- **O que sobra.**
  - O `os.stat` sob a raiz da verdade: tamanho e existência, não o conteúdo.
  - É o D8.2 (`docs/deviations.md`, m3), declarado no congelamento P4 para todo processo de método. O protocolo diz que ele "já é limitação conhecida e não invalida sozinho" (§8.4).
- **Consequência.** O que se tornou legível pela parte nova (`docs/`, `repro/`, `src/`) não contém verdade, vista nem execução do teste. O B roda como P§7.3, sem barreira nova, sem `strace` e sem mudar o núcleo.
- **Condição.** Durante o passo 1, nada derivado do teste do B entra no repositório, nem em `.git`, que os worktrees compartilham. Os registros desse período trazem só estado e contagens operacionais, sem métricas.

**Lançador.**
- `/home/vinicius/hab-data/b-test-v1/launch_waves.sh`, SHA-256 `2ce0fb15097f501a72c7cc52be7d337a15d817121736b380772f9d78cb832314`. Fica fora do repositório, porque `scripts/` é caminho congelado.
- Roda o laço de P§7.3 com os argumentos exatos: 3 ondas de 8 shards, a partir da raiz.
  - Tem log por shard, os códigos de saída e `vmstat` a cada 60 s.
  - Não retoma sozinho: um shard que falhe impede a pontuação, e toda retomada é decidida e registrada pela sessão (§8.3, DP-14).
  - A pontuação (passo 2) só roda se os 24 shards saírem com 0.
- Sobe desanexado (`setsid nohup`) só depois de `seal status` responder `test: open`.

**Tempo estimado.** Base: o `cal-v1`, com 8 shards simultâneos de 531 ou 532 contrastes, o mesmo tamanho dos shards do teste (3 × 4.254 contrastes ÷ 24).

| item | `cal-v1` | teste (estimativa) |
|---|---|---|
| tempo decorrido por shard | 8,2–10,0 h (média 9,4 h) | igual por onda |
| CPU por shard | 4,9–6,2 h (média 5,8 h): ~0,6 da parede, com 8 processos em 4 núcleos físicos (8 threads) e swap | igual |
| pico de memória por shard | 2,6–3,75 GiB; somando os picos, ~26 GiB, contra 15 GiB de RAM e 29 GiB de swap | igual |
| **tempo decorrido total** | ~10 h (uma onda) | **~30–35 h** (3 ondas), mais a pontuação, cuja duração não foi medida no `cal-v1` |
| horas de processo | 75 | ~226 |
| horas de CPU | 46 | ~139 |

- **Contenção.** Em 2026-10-14 às 08h, o Chrome ocupava ~3,7 CPUs lógicas e havia 8 GiB de RAM em uso. Com carga assim, cada onda passa das 10 h, e o total pode passar de 40 h.
- O protocolo fixa 8 processos por onda nesta máquina. O número de shards não muda resultados (§7.3), mas não é alterado.
- **O B não termina em 2026-10-14.** O caminho crítico é a abertura pelo usuário seguida de ~30–35 h de máquina.

### Estudo C — pré-registro v1.0 (texto final, não congelado formalmente)

**Commit.** `study-c` @ `476770187d7a49325c31bbc1e1ddabaf9c236659`. O texto foi fixado antes de qualquer abertura do B.

| arquivo | SHA-256 do blob |
|---|---|
| `docs/campanha/preregistro_estudo_c_teste.md` (v1.0) | `a573578320cfa072d98fc02ffbacf99d0c03182a2d6d817f2b9cbd7b03e4744d` |
| `docs/campanha/analise_estudo_c.py` (análise do §5) | `a2cdb2db0393695a5e440d1cf1f65f1e4d12f30b8ebbd3c32925815bc0136da0` |
| `docs/campanha/analise_piloto.py` (reusado) | `3e74bed0c93c604a0524cffc2028233a7df4a99487c206ab2972eb3647603b57` |
| `tests/test_analise_estudo_c.py` | `dc779afee1becaef979e37f085b31502c0bc62a6556dc0584c9a376255a4a89c` |
| `repro/campaign_plan_test_usw2geo.yaml` (plano, `plan_sha256`) | `df0f1bd6a95e50a8edec7f8e4c74bd8d39c8f481ae687ef6c0230899cbce6656` |

**Decisões fixadas,** segundo a instrução do usuário de 2026-10-14, cada uma conferida contra o protocolo (pré-registro, §§5 e 6).
- **H2 fora do Estudo C.**
  - É compatível com o protocolo v1.0: §4.4 e §4.6 (H2 não testada, `p_H2 = 1`), DP-15 e §9.1 (H2 "entraria" por pré-registro próprio).
  - O desenho de coleta não muda, e nada do B é removido.
  - **Consequências:**
    - o Estudo C não tem hipótese confirmatória: os resultados são descritivos pré-registrados;
    - a (f2) é relatada como não executada;
    - o patch 01 não é necessário;
    - o patch 02 fica superado pelo §6 da v1.0. Nenhum dos três patches da fase de H2 foi aplicado.
- **(f1), concordância por bloco primária,** na letra do spec_h2 §12:
  - base V1 (D-H2.13), sobre a resposta de nível 2 (spec_h2 §1);
  - igualdade do conjunto de associações presentes, que equivale à do mapa do SPEC §2 nas decisões disponíveis;
  - todas as realizações disponíveis da unidade;
  - decisões indisponíveis contadas à parte.
- **(f3)** é a tradução por bloco, como no piloto.
- **Intervalos:** bootstrap por texto, B = 2000, PCG64(20260930). Proporções sem evento recebem só o limite de Clopper–Pearson.
- **Pendências do rascunho resolvidas** (pré-registro, §9): o watchdog e `MANIFEST_FILES` ficam como estão, e os scripts de análise entram pelos SHA-256 do texto.

**Verificações (V), sem dado de teste.**
- **Testes da análise:** 11 sintéticos e 2 com o `pilot-01` (`-m dumps`).
  - O script reproduz exatamente as tabelas por bloco gravadas no `analysis.json` do piloto: tradução e pipeline V2, por perfil e bloco.
  - Nas 2.391 respostas ok do piloto, a decisão V1 sobre o nível 2 é igual à decisão sobre o corpo bruto.
  - Nenhuma decisão é indisponível.
- **Suítes:**
  - `study-c`: `1185 passed, 51 deselected, 3 xfailed`, inclusive `test_guards` e `test_campaign_release`;
  - `main`: `1054 passed`, mais `-m dumps` `49 passed` (passo 0 do B).
- **Contexto dev/cal de (f1)** no piloto, exploratório: A(b) vai de 0,716 a 0,777 (`commercial`), de 0,863 a 0,889 (`commercial_t0`) e de 0,798 a 0,826 (`open_weights`). No ACM isolado é 1,000.

**Estado do C: BLOCKED** nos pré-requisitos 2 a 4:
- abertura do B pelo usuário;
- congelamento formal: `code_commit` e `repro/campaign_test_manifest.json`, logo depois da abertura, mais o registro externo deste texto pelo usuário;
- registro de liberação e autorização específica do usuário.

O usuário propôs A = US$25, com teto = gasto do ledger na autorização + 25 (hoje 37,565904). É proposta, não autorização. Nenhuma chamada paga em 2026-10-14.

### Abertura do Estudo B e congelamento formal do C (2026-10-14)

**Abertura do B, delegada.** O usuário pediu à sessão, de forma explícita, que fizesse por ele os dois passos de `docs/freeze_record.md`, "Como abrir o teste". A delegação vale só para a abertura do B. O registro de liberação do C e a autorização paga continuam sendo do usuário.
- **Pré-registro.** Gist secreto no GitHub, na revisão fixada `https://gist.github.com/VINIClUS/12422aadd8fac4bf07815a5a9a97c33d/d51f57aff9d8b6a66826ee7720f41433962228b8`, criado em 2026-10-14T12:06:10Z (relógio do GitHub).
  - Contém `protocolo_confirmatorio_v1_0.md`, cópia byte a byte do arquivo na tag `freeze-v1.0`. O arquivo baixado do gist tem SHA-256 `ec98d7ca693dd82d92a1104b5d4eab91e79ebf9e9775930183277f0edb0a34f9`.
  - Contém também `REGISTRO.md`, que cita a tag (`b49c6e7`), o `code_commit` `720f606` e os SHA-256 do manifesto e da lista selada, e diz que o assistente fez a submissão a pedido do autor.
  - **Limitação:** o dono da conta pode editar ou apagar um gist. As edições ficam no histórico de revisões. A prova é mais fraca que um registro no OSF ou no Zenodo.
- **Registro de abertura.** `<HAB_DATA_DIR>/truth/sealed/unseal.json` traz a URL acima, `date` 2026-10-14 e os SHA-256 `1c1b3228…bd8c5d` (manifesto) e `6556c330…fb66ba` (lista selada).
  - `habench.seal status` responde `test: OPEN`.
  - Nenhum dado de teste foi gerado antes disso.

**Congelamento formal do C** (pré-registro v1.0, §7, passo 2), feito depois da abertura do B e antes do lançamento do B.

| item | valor |
|---|---|
| `code_commit` | `476770187d7a49325c31bbc1e1ddabaf9c236659` (o mesmo do texto v1.0) |
| commit do manifesto | `study-c` @ `9a1f87e` |
| SHA-256 de `repro/campaign_test_manifest.json` | `68d58ca84ac590e52389b765bdfa2a2e2afdcd918c0efceb008bf2a7c980fd1b` |

- O manifesto foi escrito com `release.campaign_manifest(repo, data_dir, "study-c-test-v1", code_commit)`.
- Os seis SHA-256 do manifesto (o pré-registro, o plano, a partição, o watchdog e os dois parquets de textos) são iguais aos da tabela do §3.1 do pré-registro.
- **Estado do C:** continua BLOCKED em duas coisas, as duas do usuário:
  - o registro externo do texto v1.0 (blob `a5735783…744d`);
  - o registro de liberação `study-c-test-v1.json`, com a autorização específica.

**Lançamento do B.**
- O lançador `launch_waves.sh` confere com o SHA-256 `2ce0fb15…2314`.
- Não existe verdade, vista nem execução de teste anterior em `HAB_DATA_DIR`.
- O lançamento vem logo depois deste commit, que só altera documentação. O estado das ondas fica em `/home/vinicius/hab-data/b-test-v1/logs/`.

**Lançamento e cancelamento do B (2026-10-14).**
- **Lançamento:** às 09:10:19, onda 0 (shards 0–7). A pré-checagem `require_open("test")` passou, e o HEAD gravado foi `d05330d`.
- **Cancelamento:** às 09:14:24, a pedido do usuário ("Não precisa lançar as ondas, cancele-as"), por SIGTERM ao grupo de processos do lançador. Eram 18 processos: o lançador, o `vmstat`, 8 `uv` e 8 `python3`, e nenhum sobrou.
  - O `waves.tsv` tem só as 8 linhas `start`, porque o lançador foi encerrado junto e não gravou as linhas `end`.
- **O que ficou em disco:**
  - os logs dos 8 shards estão vazios;
  - não existe verdade, vista nem execução de teste em `HAB_DATA_DIR`, e nenhum arquivo foi gravado fora de `b-test-v1/logs` depois do lançamento;
  - o repositório não mudou;
  - nenhuma métrica foi lida.
- **Estado:**
  - o `unseal.json` continua no lugar, e o portão segue `test: OPEN`;
  - as ondas 1 e 2 não rodaram;
  - um novo lançamento depende de decisão do usuário.

### Estudo C — registro externo, liberação e autorização paga (2026-10-14, delegados)

**Delegação.** Mensagem do usuário de 2026-10-14: "Feito, continue e te autorizo à registrar externamente o texto v1.0 (blob a5735783…744d), escrever o registro de liberação study-c-test-v1.json e dar a autorização paga."
- O pré-registro v1.0 dá esses atos ao usuário: o registro externo (§2, item 3; §7, passo 3) e o registro de liberação (§3.1: "A sessão nunca o cria nem o preenche"). Por essa delegação explícita, a sessão principal os fez em nome dele.
- **Desvio de procedimento, só de quem executa.** O conteúdo dos registros, as conferências do código (`verify_release`) e o desenho são os do texto v1.0. Nada científico mudou.
- **Termos da autorização paga:** os da solicitação consolidada a que o usuário respondeu, com o adicional que ele mesmo propôs:
  - campanha `study-c-test-v1`, só `run_ids` = `["ctest-01"]`, sem canário;
  - 150 × 5, perfis `commercial`, `commercial_t0` e `open_weights`;
  - us-west-2, com perfis geo dos EUA;
  - adicional A = US$25 e teto cumulativo de 12,565904 + 25 = US$37,565904;
  - modo desanexado com o watchdog do manifesto;
  - `env -u AWS_SHARED_CREDENTIALS_FILE -u AWS_CONFIG_FILE -u AWS_EC2_METADATA_DISABLED` só na linha do runner;
  - exceção estreita de `HAB_PAID_CALLS` no `CLAUDE.md`, só para esse runner, acrescentada neste commit e retirada quando o `ctest-01` terminar;
  - preços de 2026-10-13, porque a exceção D-C não foi renovada.
- **Fora da autorização:** outro `run_id`, teto maior, outra região ou outros perfis, o `aws` CLI e qualquer chamada fora do runner.

**Conferência do script de análise, antes do registro.** Execução completa de `analise_estudo_c.py` sobre o `pilot-01` (dev/cal), com `--bootstrap 200`:
- exit 0 em 4.652,7 s (77,5 min), com pico de 376 MB;
- `script_sha256` `a2cdb2db…6da0` e `analise_piloto_sha256` `3e74bed0…3b57`, os do texto v1.0;
- saída `<HAB_DATA_DIR>/campaign/analysis-devcal/pilot01_c_analysis_b200.json`, SHA-256 `5c1a148ceb5d9504b90ad381a48dbe13cd9a11469efedd9f28e626b40e847afc`;
- com o Levenshtein real, as métricas de tradução batem exatamente com o `compare.json` congelado do piloto: mediana das medianas de 25,0, 0,0 e 9,5 caracteres, e 56, 37 e 50 textos com variação. As demais estimativas são iguais às da versão rápida; só os intervalos mudam, porque B mudou.
- Na coleta de teste, a análise deve levar mais que os 40–70 min previstos antes, porque no piloto levou 77,5 min.

**Registro externo.** Gist secreto no GitHub, na revisão fixada `https://gist.github.com/VINIClUS/718665ae9d2194f5d5f0318610aeb859/b77a838ccc39ecd4157726f7ead5133e1e10a986`, criado em 2026-10-14T12:36:49Z (relógio do GitHub).
- `preregistro_estudo_c_teste.md`: cópia byte a byte do blob em `4767701`. O arquivo baixado do gist tem SHA-256 `a573578320cfa072d98fc02ffbacf99d0c03182a2d6d817f2b9cbd7b03e4744d`.
- `REGISTRO.md` (SHA-256 `fa1f04b7b0bd23e76d1ee7a0df91519b86b6b432af33ec5df6cac644bd8adc59`): cita os commits `4767701` e `9a1f87e` e os SHA-256 do texto, do manifesto da campanha, do plano e dos dois scripts de análise. Diz que o assistente submeteu o registro por autorização explícita do autor.
- Os scripts de análise não estão no gist. Ficam no repositório, em `4767701`, fixados pelos SHA-256 do texto.
- As cópias enviadas e as baixadas estão em `<HAB_DATA_DIR>/campaign/registration/study-c-test-v1/`.
- **Limitação:** a mesma do B. O dono da conta pode editar ou apagar um gist, e as edições ficam no histórico de revisões.

**Registro de liberação.** `<HAB_DATA_DIR>/campaign/release/study-c-test-v1.json`, SHA-256 `cd3927eef563350850a5bb5e9f957673ea2b5c93e4e274ecfb081bc59c76e387`.

| campo | valor |
|---|---|
| `preregistration` | a URL fixada acima |
| `date` | 2026-10-14, a mesma do `unseal.json` do B |
| `campaign_manifest_sha256` | `68d58ca84ac590e52389b765bdfa2a2e2afdcd918c0efceb008bf2a7c980fd1b` |
| `code_commit` | `476770187d7a49325c31bbc1e1ddabaf9c236659` |
| `plan_sha256` | `df0f1bd6a95e50a8edec7f8e4c74bd8d39c8f481ae687ef6c0230899cbce6656` |
| `run_ids` | `["ctest-01"]` |
| `additional_usd` | 25,0 |
| `ledger_spent_usd_at_authorization` | 12,565904, o `spent` que o `estimate` imprimiu nesse dia, com o ledger `7e0d4248…2659`, o mesmo de 2026-10-13 |
| `cap_usd` | 37,565904 |

Antes do gist, as cinco conferências do `verify_release` (B aberto, manifesto, código, plano e dinheiro) rodaram sobre um registro em memória e voltaram vazias. O gist só foi criado depois disso.

**Pré-voo** (pré-registro §7, passos 4 a 6). Os logs estão em `<HAB_DATA_DIR>/campaign/study-c-test-v1.preflight/`.

| passo | resultado |
|---|---|
| `verify-release` | exit 0, `record_sha256` `cd3927ee…e387` |
| `plan-test --summary`, duas vezes, com umask 077 | as duas agendas com SHA-256 `c59fe93ef25e7e6eb2525b9015948e3119364f33ea0b8670aa9070ce728b603b` e modo 0600; a cópia de checagem foi apagada depois da conferência |
| agenda `<HAB_DATA_DIR>/campaign/schedules/study-c-test-v1.json` | 5.250 chamadas (750 do ACM isolado, 2.250 traduções e 2.250 pipelines), 0 excluídos |
| `estimate` | pior caso de US$118,73 com uma tentativa; `spent` 12,565904, `remaining` 25,000000, teto 37,565904 |

- **Seleção por estrato** (`--summary`, só contagens; a tabela está no log `02a`): 150 dos 600 grupos, nenhum rejeitado. Nos estratos grandes, a probabilidade de inclusão fica entre 0,25 e 0,26. Pelos maiores restos, três estratos de 1 ou 2 grupos ficaram sem escolhido (L1-P0-M0, L1-P1-M0 e L2-P0-M1).
- **Antes do primeiro `run`.** Este registro, com o SHA-256 da agenda, entra em `main` antes da execução a seco e da coleta (§3.2).

**Lançamento do `ctest-01`** (pré-registro §7, passo 7), em 2026-10-14 às 09:39:57 -03 (12:39:57Z), do worktree `study-c`:

```
C=/home/vinicius/hab-data/campaign; S=/home/vinicius/code/hab-wt/study-c; rm -f $C/ctest-01.pid
setsid nohup python3 $S/scripts/campaign_watchdog.py --run-dir $C/ctest-01 --ledger $C/ledger.jsonl \
  --pid-file $C/ctest-01.pid --log $C/ctest-01.watchdog.log > /dev/null 2>&1 < /dev/null &
setsid nohup bash -c "cd $S && echo \$\$ > $C/ctest-01.pid; exec env -u AWS_SHARED_CREDENTIALS_FILE -u AWS_CONFIG_FILE \
  -u AWS_EC2_METADATA_DISABLED HAB_PAID_CALLS=1 uv run --frozen --extra campaign python -m habench.campaign run \
  --plan repro/campaign_plan_test_usw2geo.yaml --schedule $C/schedules/study-c-test-v1.json --run-id ctest-01 \
  --paid --budget-usd 25" > $C/ctest-01.log 2>&1 < /dev/null &
```

- **Execução a seco antes** (log `04`): exit 0, 1.202 chamadas planejadas sob o teto, artefato das reservas pelo pior caso. Nada foi gravado: não havia diretório `ctest-01/`, e o ledger continuou `7e0d4248…`.
- **Watchdog:** `scripts/campaign_watchdog.py` (`597730e3…2469`), iniciado antes do runner. Ele começou com offset 0 no `prov.jsonl` e 1.923.654 no ledger, e acompanha o grupo de processos 280856.
- **Primeira conferência** (09:41): 77 tentativas, todas ok, sem falha. As 77 conciliações ficaram dentro das reservas, com US$0,065 no total.
- **Proveniência:** cada atividade traz `campaign_release_sha256` `cd3927ee…e387` e `git_commit` `9a1f87e`, com `git_dirty` falso. É o HEAD do `study-c`; nos caminhos congelados, ele é igual ao `code_commit` `4767701`.
- **Duração prevista:** cerca de 4,45 h, porque são 5 blocos com início espaçado de pelo menos 3.600 s. O fim fica por volta das 14h10.
- **Estudo B:** aberto e não executado. As ondas não foram relançadas, porque a última instrução do usuário sobre o B foi cancelá-las. A coleta do C não lê nada do B.

**Interrupção 1 do `ctest-01`, por throttling (§3.6).** Às 09:43:39 -03 (12:43:39Z), o watchdog registrou `STOP throttling` e encerrou o grupo do runner. O motivo foi `ThrottlingException` (HTTP 429, "Too many requests, please wait before trying again") na primeira tentativa da chamada `c82a84deac3f11868`, tradução `open_weights` (`us.meta.llama3-3-70b-instruct-v1:0`), ordem 175, bloco 0.
- **Antes da parada:** 176 tentativas, 175 ok, 0 chamadas terminais com falha e nenhuma tentativa interrompida. O gasto foi de US$0,1746, e nenhuma reserva ficou pendente (`status`).
  - Por condição: ACM isolado 31 ok; pipelines 33 ok; traduções 111 ok.
- **Ritmo antes da parada:** 8 a 11 chamadas de Llama por minuto, 37 ao todo, com 6.761 tokens de entrada e 3.623 de saída.
  - No `pilot-01`, na mesma rota, foram 600 chamadas de Llama, de 5 por minuto ativo na mediana até 13 no máximo, sem nenhum throttling.
  - A causa não foi investigada, porque isso exigiria chamadas à AWS fora do runner, e a autorização não as cobre.
- **Regra aplicada (§3.7):** retomar com o mesmo `run_id` e a mesma agenda depois de pelo menos 3.600 s, ou seja, a partir de 10:43:39 -03, com a liberação reconferida pelo código.
  - Um segundo throttling no bloco 0 leva a BLOCKED, e daí em diante só o usuário decide.
  - O teto, a amostra, os perfis e o desenho não mudam.
- **Sensibilidade do §3.7, sem as chamadas posteriores a uma retomada.** O script congelado (`analise_estudo_c.py`, `a2cdb2db…`) não a implementa: não tem argumento para o instante de retomada nem filtro por tempo.
  - Por isso ela será relatada como **não executada**. O script não muda, e nenhuma análise nova é escrita depois de existirem dados de teste.
  - Registro feito antes de qualquer análise: até aqui só foram lidos estado e contagens operacionais.
  - **Contexto:** com a retomada no bloco 0, só sobrariam as 175 chamadas ok anteriores a ela, todas do bloco 0. A sensibilidade ficaria quase degenerada: sem os outros blocos, não há concordância por bloco.
- **Antes da retomada:** `verify-release` deu exit 0 (log `05`). Nenhum processo da campanha estava vivo, e as 352 linhas do ledger desta execução estavam todas conciliadas.

**Retomada 1 do `ctest-01` (§3.7)**, em 2026-10-14 às 10:45:01 -03 (**13:45:01Z**), 3.682 s depois da parada. Foram usadas as mesmas linhas de comando do lançamento: watchdog primeiro, depois o runner, que acrescenta ao `ctest-01.log`.
- O instante da retomada marca as chamadas posteriores a ela. A sensibilidade que as excluiria não é executada (acima).
- O watchdog novo começou com offsets 473.708 no `prov.jsonl` e 2.001.067 no ledger, e acompanha o grupo 282992.
- **Primeiro minuto:** 40 tentativas, todas ok. A chamada `c82a84deac3f11868` passou na tentativa 2.

**Interrupção 2 do `ctest-01`, por throttling no bloco 1 (§3.6).** Às 11:06:23 -03 (14:06:23Z), o watchdog parou o runner. O motivo foi `ThrottlingException` (HTTP 429) na primeira tentativa da chamada `c778021383a574dbb`, tradução `open_weights`, ordem 1126.
- **Contexto:** o bloco 1 tinha começado às 14:04:38Z, e o bloco 0 já estava completo, com 1.050 chamadas ok.
- **Desde a retomada 1:** 952 tentativas, 951 ok. Foram 136 chamadas de Llama (28.214 tokens de entrada e 15.160 de saída), com 6 por minuto na mediana, 12 no pico de um minuto e 15 nos 61 s anteriores à parada.
- **Total até aqui:** 1.128 tentativas, 1.126 chamadas ok e 2 tentativas com throttling, nenhuma terminal. US$1,8619, sem reserva pendente.
- **Padrão observado:** as duas paradas vieram nos primeiros minutos de um bloco, quando o ritmo de chamadas de Llama sobe. A causa não foi investigada, pelo mesmo motivo da interrupção 1.
- **Regra aplicada (§3.7):** este é o primeiro throttling do bloco 1, então a regra é retomar depois de pelo menos 3.600 s, a partir de 12:06:23 -03. Um segundo throttling no bloco 1 leva a BLOCKED.

**Retomada 2 do `ctest-01` (§3.7)**, às 12:07:30 -03 (**15:07:30Z**), 3.667 s depois da parada. Antes dela, `verify-release` deu exit 0 (log `06`).
- O watchdog novo começou com offsets 3.063.164 no `prov.jsonl` e 2.416.921 no ledger, e acompanha o grupo 285687.
- **Primeiros 50 s:** 36 tentativas, todas ok. A chamada `c778021383a574dbb` passou na tentativa 2.
- **Densidade de Llama na agenda** (só metadados das chamadas): nas 100 primeiras posições de cada bloco há 20 a 28 traduções `open_weights`, contra cerca de 13 por 100 no resto do bloco. A ordem embaralhada põe cada pipeline depois da sua tradução, e por isso as traduções se concentram no começo.
  - As duas paradas caíram nessa faixa, nas posições 175 e 76 do bloco.
  - Os inícios dos blocos 2 a 4 têm a mesma concentração.

**Interrupção 3 do `ctest-01`, por throttling no bloco 2 (§3.6).** Às 12:34:25 -03 (15:34:25Z), o watchdog parou o runner. O motivo foi `ThrottlingException` (HTTP 429) na primeira tentativa da chamada `c3ab65d091b340782`, tradução `open_weights`, ordem 2207, posição 107 do bloco 2.
- **Contexto:** o bloco 2 tinha começado às 15:31:45Z, e os blocos 0 e 1 estavam completos, com 1.050 chamadas ok cada.
- **Falha terminal, sem parada:** às 15:32:38Z, a chamada `c64865d49157c1c49` (tradução `commercial_t0`, ordem 2137) teve `ModelErrorException`, HTTP 424, na primeira tentativa.
  - O plano não lista esse código como retentável, então a chamada ficou terminal como falha. O pipeline que dependia dela fica `not_executed`.
  - As duas ficam contadas à parte (§3.4) e não disparam nenhuma regra do watchdog.
- **Total até aqui:** 2.210 tentativas, 2.206 chamadas ok, 1 chamada terminal com falha e 3 tentativas com throttling, nenhuma terminal. US$3,7199, com as linhas do ledger todas conciliadas.
- **Regra aplicada (§3.7):** é o primeiro throttling do bloco 2, então a regra é retomar depois de pelo menos 3.600 s, a partir de 13:34:25 -03. As três paradas caíram no começo de um bloco.

**Retomada 3 do `ctest-01` (§3.7)**, às 13:35:33 -03 (**16:35:33Z**), 3.668 s depois da parada. Antes dela, `verify-release` deu exit 0 (log `07`).
- O watchdog novo começou com offsets 6.006.180 no `prov.jsonl` e 2.889.841 no ledger, e acompanha o grupo 288630.
- **Primeiros 50 s:** 39 tentativas, todas ok. A chamada `c3ab65d091b340782` passou na tentativa 2.

**Bloco 3** (início às 16:58:24Z): 1.050 chamadas ok, sem throttling. A retomada 3 completou o bloco 2, com 1.048 ok, mais a falha terminal e o `not_executed` do pipeline que dependia dela (`c43381f9289e43902`).

**Interrupção 4 do `ctest-01`, por throttling no bloco 4 (§3.6).** Às 15:00:13 -03 (18:00:13Z), o watchdog parou o runner. O motivo foi `ThrottlingException` (HTTP 429) na primeira tentativa da chamada `c3502e64414167b86`, tradução `open_weights`, ordem 4272, posição 72 do bloco 4.
- **Contexto:** o bloco 4 tinha começado às 17:58:24Z, 3.600 s depois do bloco 3.
- **Antes, no mesmo fluxo:** às 17:58:29Z, a chamada `c2557306be50818c3` teve `ConnectionClosedError` na tentativa 1 e passou na tentativa 2, cinco segundos depois. O sucesso zerou a sequência, e a regra de duas falhas seguidas não disparou.
- **Total até aqui:** 4.276 tentativas, 4.270 chamadas ok, 1 chamada terminal com falha e 1 `not_executed`. Houve 4 tentativas com throttling e 1 `ConnectionClosedError`, nenhuma terminal. US$7,2641, com as linhas do ledger todas conciliadas.
- **Regra aplicada (§3.7):** é o primeiro throttling do bloco 4, então a regra é retomar depois de pelo menos 3.600 s, a partir de 16:00:13 -03.

**Retomada 4 do `ctest-01` (§3.7)**, às 16:01:14 -03 (**19:01:14Z**), 3.661 s depois da parada. Antes dela, `verify-release` deu exit 0 (log `08`).
- O watchdog novo começou com offsets 11.626.542 no `prov.jsonl` e 3.792.475 no ledger, e acompanha o grupo 294074.
- **Primeiros 50 s:** 39 tentativas, todas ok. A chamada `c3502e64414167b86` passou na tentativa 2.

**Fim da coleta do `ctest-01`.** O status ficou `completed` às 16:26:27 -03 (19:26:27Z). O último watchdog registrou "runner ended; 978 service attempts seen", sem `STOP`.

| condição | ok | falha terminal | `not_executed` |
|---|---|---|---|
| ACM isolado | 750 | 0 | 0 |
| tradução isolada | 2.249 | 1 (`commercial_t0`, `ModelErrorException`) | 0 |
| pipeline completo | 2.249 | 0 | 1 (o pipeline da tradução que falhou) |
| **total** | **5.248 de 5.250** | 1 | 1 |

- **5.254 tentativas.** As 4 a mais são os 4 throttlings (blocos 0, 1, 2 e 4), e cada chamada passou na tentativa 2, depois da retomada. Há ainda 1 `ConnectionClosedError`, que passou na tentativa 2, 5 s depois.
  - Nenhuma tentativa ficou interrompida, e nenhuma reserva ficou pendente.
  - Nenhum BLOCKED: nenhum bloco teve um segundo throttling.
- **Versões:** o ACM ficou em `ModelVersion` `3.3.0.20251001`, a mesma do piloto, então há um único estrato de versão. O Bedrock devolve o id pedido.
- **Custo:** US$8,9807429 (`run_spent_usd`).
  - O ledger soma US$21,546647: 12,565904 de antes mais 8,980743.
  - Sob o teto da liberação (37,565904), sobram US$16,019257. Esse saldo não autoriza nenhum outro gasto.
  - O orçamento preliminar esperava US$14,52 (P95 de US$17,09), e US$11,38 pela sensibilidade das faixas de comprimento. O gasto real ficou abaixo dos dois.
- **Duração:** de 09:39:57 a 16:26:27, ou 6 h 46 min, contra as ~4,45 h previstas. A diferença são as 4 pausas de cerca de 1 h do §3.7.
- **Arquivos:** `prov.jsonl` com SHA-256 `eabd163100f815b983c3249a7fc2276e2525a77baf251121f75d0d062786949a`; ledger com `8cc277e7ae83682772552ac2ec7ead62332eb6dea1bc416b0cfd838f13f0ebd7`; status final no log `09`.
- **`CLAUDE.md`:** a exceção estreita de `HAB_PAID_CALLS` foi retirada neste commit, e o arquivo voltou ao texto anterior a `9fb25eb`.
- **Análise:** às 16:26:40 começaram a análise do §5 (`analise_estudo_c.py`, rodada uma vez) e o `compare`. As saídas vão para `ctest-01/analysis_estudo_c.json` e `ctest-01/compare.json`.

### Estudo C — resultados da campanha de teste (`ctest-01`, 2026-10-14)

**Classificação:** estimativas **descritivas pré-registradas** (pré-registro v1.0, §5). Nenhuma é teste de hipótese, nenhuma altera o Estudo B, e `p_H2 = 1` continua no Holm do B.

**Execução da análise**, rodada uma vez, com o comando do §5:
- `uv run --frozen --offline python -I docs/campanha/analise_estudo_c.py --run-dir <HAB_DATA_DIR>/campaign/ctest-01 --pilot-run-dir <HAB_DATA_DIR>/campaign/pilot-01 --out <HAB_DATA_DIR>/campaign/ctest-01/analysis_estudo_c.json`;
- exit 0, em 476,6 s;
- a saída tem SHA-256 `61a6a85fad7490c9d39fc0cbd157d967ab8e4dbc1b5001f7b820ba9942d01db8` e registra `script_sha256` `a2cdb2db…6da0`, `analise_piloto_sha256` `3e74bed0…3b57`, o `prov_sha256` do `ctest-01` (`eabd1631…949a`) e o do piloto (`0eb1859f…a167`);
- bootstrap de grupos com B = 2000 e PCG64(20260930); 150 textos.
- **Conferência de V1:** nas 2.999 respostas ok (750 do ACM isolado mais 2.249 pipelines), a decisão V1 sobre o nível 2 é igual à decisão sobre o corpo bruto. Nenhuma decisão ficou indisponível.
- **`compare`:** `ctest-01/compare.json`, SHA-256 `c285002ac0d609c716dcafb3046a99fa1aa7ab7e3464ee70eb070797ea200a84`, 463,8 s. As métricas de tradução dele são iguais às de (c).

**Ressalva de relato.**
- Em algumas proporções sem evento, o script congelado imprime um intervalo de bootstrap degenerado, [0, 0] ou [1, 1]:
  - (d) "t0 com mais saídas";
  - o ACM em (e);
  - o ACM em (f1).
- A regra comum do §5 manda dar a essas proporções só o limite superior Clopper–Pearson unilateral a 97,5%, `1 − 0,025^{1/n}`, nunca um bootstrap degenerado. Por isso elas aparecem abaixo com esse limite: 0,0243 para n = 150.
- O script não muda, e não há análise nova: é a fórmula pré-registrada aplicada ao número de unidades.
- **Os limites CP de (d), (e) e (f1) não estão na saída do script.** Foram calculados pela sessão principal no relato, com essa regra. É uma escolha de relato e fica declarada como tal. Os limites CP de (b) vêm do próprio script.

**(a) Conjunto de associações (V2) por perfil:** proporção de pares de realizações de pipeline com conjuntos diferentes, média sobre os textos.

| perfil | estimativa | IC 95% |
|---|---|---|
| `commercial` | 0,288 | [0,229; 0,347] |
| `commercial_t0` | 0,091 | [0,059; 0,126] |
| `open_weights` | 0,189 | [0,139; 0,239] |

**(b) ACM.** Nenhum dos 150 textos variou, em nenhum nível (1, 2, 3, conjunto V2 e conjunto V1).
- Vale para o ACM isolado e para os 471 grupos de entrada idêntica, que cobrem os 150 textos.
- Houve um único `ModelVersion`, `3.3.0.20251001`.
- O limite Clopper–Pearson unilateral a 97,5% fica em 0,0243 em todos os casos.

**(c) Tradução por perfil.**

| perfil | textos com saídas distintas (exato) | idem, espaços colapsados | Levenshtein normalizado, média | mediana das medianas (caracteres) |
|---|---|---|---|---|
| `commercial` | 144/150 (0,960; IC [0,927; 0,987]) | 144 | 0,0606 [0,0549; 0,0664] | 21,75 [17; 27] |
| `commercial_t0` | 86/150 (0,573; [0,493; 0,653]) | 85 | 0,0107 [0,0082; 0,0134] | 0 [0; 1] |
| `open_weights` | 103/150 (0,687; [0,607; 0,760]) | 103 | 0,0257 [0,0212; 0,0305] | 5,0 [0; 10,5] |

**(d) t = 0 contra o padrão** (número de saídas distintas de `commercial_t0` contra `commercial`):
- menos em 0,900 dos textos [0,847; 0,947];
- igual em 0,100 [0,053; 0,153];
- mais em nenhum texto, 0/150 (limite CP 0,0243).

**(e) Comparação harmonizada com o piloto.** Os intervalos são só do lado do teste. Partição e composição de estratos diferem (dev/cal contra teste), e isso não é teste de hipótese.

| medida | perfil | teste | piloto |
|---|---|---|---|
| tradução, pares diferentes | `commercial` / `commercial_t0` / `open_weights` | 0,865 [0,824; 0,903] / 0,386 [0,328; 0,443] / 0,537 [0,473; 0,599] | 0,847 / 0,432 / 0,629 |
| tradução, "variou em 5" | idem | 0,960 / 0,570 / 0,687 | 0,912 / 0,574 / 0,797 |
| pipeline, conjunto V2, pares diferentes | idem | 0,288 / 0,091 / 0,189 | 0,437 / 0,199 / 0,297 |
| pipeline, conjunto V1, pares diferentes | idem | 0,098 [0,062; 0,137] / 0,023 [0,005; 0,047] / 0,071 [0,040; 0,104] | 0,251 / 0,121 / 0,191 |
| pipeline, conjunto V2, avaliação entre 3 referências | idem | 0,827 / 0,966 / 0,933 | 0,692 / 0,896 / 0,837 |
| ACM isolado, nível 2 e conjunto V2 | — | 0 pares diferentes (limite CP 0,0243) | 0 |

**(f1) Concordância por bloco, primária** (letra do spec_h2 §12: base V1, conjunto de associações presentes, todas as realizações disponíveis).

| | faixa de A(b) sobre os 5 blocos | envoltória dos IC 95% |
|---|---|---|
| `commercial` | 0,883–0,915 | 0,837–0,948 |
| `commercial_t0` | 0,975–0,980 | 0,950–0,997 |
| `open_weights` | 0,927–0,932 | 0,888–0,963 |
| perfis juntos | 0,929–0,940 | 0,902–0,962 |
| ACM isolado | 1,000 em todos os blocos (150 unidades) | — (nenhuma unidade com discordância, 0 de 150: limite CP de 0,0243 para a fração de unidades com alguma discordância, não para A(b)) |

- Por bloco, com os perfis juntos: 0,940, 0,929, 0,937, 0,935 e 0,939.
- O bloco 2 tem 449 unidades, porque o pipeline `not_executed` de `commercial_t0` fica de fora e não vira conjunto vazio.
- Nenhuma unidade teve menos de 2 realizações, e nenhuma decisão ficou indisponível.

**(f2) Secundária: não executada.** Ela exige um lote de H2 no teste, e H2 está fora do C (§6). O contexto dev/cal (0,973–0,991 em dev e 0,985–0,999 em cal) não tem papel de decisão.

**(f3) Tradução por bloco** (texto exato):
- perfis juntos: 0,393–0,412, com a envoltória dos IC em 0,349–0,456;
- `commercial`: 0,118–0,145;
- `commercial_t0`: 0,592–0,635;
- `open_weights`: 0,453–0,475.

**Não executado:**
- (f2);
- a sensibilidade do §3.7, que excluiria as chamadas posteriores às retomadas. O script congelado não a implementa, e ela ficaria quase degenerada, porque a primeira retomada aconteceu no bloco 0.

**Leitura descritiva**, sem inferência confirmatória:
- No teste, o ACM foi determinístico na mesma entrada.
- A variação da decisão do pipeline acompanha a da tradução: é maior em `commercial`, menor em `commercial_t0` e intermediária em `open_weights`.
- Pela definição primária, a concordância por bloco ficou acima de 0,88 em todos os perfis e blocos, sem padrão visível entre blocos.
- A variação do pipeline ficou menor que no piloto dev/cal. As partições e o número de execuções diferem, e isso não é comparado por teste.

**Estado do Estudo C:** coleta e análise pré-registrada concluídas em 2026-10-14. Os resultados são descritivos pré-registrados, com as ressalvas acima: as 4 retomadas por throttling, (f2) e a sensibilidade do §3.7 não executadas, 1 falha terminal e 1 `not_executed`.
