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
| `probe-02` | 2026-10-01 00:01 UTC | `probe.json` | ACM: `SubscriptionRequiredException`. Bedrock: `ThrottlingException` "Too many tokens per day" logo depois da virada do dia UTC, ou seja, cota diária efetivamente zero e não esgotada | US$0,0040 (pior caso das falhas) |
| `probe-02` | 2026-10-01 00:02 UTC | `probe.json` | ACM: `SubscriptionRequiredException`. Bedrock: "Too many tokens per day" já na primeira chamada do novo dia UTC: a cota diária efetiva da conta é zero | US$0,0040 (pior caso das falhas) |

**Total do ledger:** US$0,5005, todo de falhas conciliadas pelo pior caso (D5). O serviço recusou as requisições antes de processá-las.

**Situação:** a campanha continua bloqueada (D6), por dois motivos.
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
HAB_PAID_CALLS=1 uv run --extra campaign python -m habench.campaign run --plan repro/campaign_plan.yaml \
  --schedule /home/vinicius/hab-data/campaign/schedules/pilot.json --run-id pilot-01 --paid --budget-usd 29
```

Antes disso, repetir o smoke (`smoke.json`, run id novo) e conferir o critério de seguir.

## Como retomar (quando a conta estiver liberada)

**Ações do titular da conta (us-east-2).** A sessão principal não altera configurações de conta.
1. **Comprehend Medical.** Resolver o `SubscriptionRequiredException`: concluir a verificação/ativação da conta para o serviço; se persistir, falar com o suporte AWS.
2. **Bedrock.** Pedir aumento das cotas diárias de tokens on-demand (Service Quotas, Amazon Bedrock) de `amazon.nova-lite-v1:0` e `meta.llama3-3-70b-instruct-v1:0`, ou esperar a conta amadurecer. Com cota zero, até a primeira chamada do dia é recusada.

**Comandos, a partir da raiz do repositório e só pela sessão principal:**
1. **Sonda** (pior caso US$0,002):

   `HAB_PAID_CALLS=1 uv run --extra campaign python -m habench.campaign run --plan repro/campaign_plan.yaml --schedule /home/vinicius/hab-data/campaign/schedules/probe.json --run-id probe-NN --paid --budget-usd 0.01`
2. **Smoke** (100 ACM, pior caso US$0,49), com `--schedule .../smoke.json --run-id smoke-02 --budget-usd 2`. Depois:
   - `uv run python -m habench.campaign compare --run-id smoke-02`;
   - comparar com as respostas V2 armazenadas.
3. **Seguir ou não:**
   - `uv run python -m habench.campaign estimate --plan repro/campaign_plan.yaml --schedule /home/vinicius/hab-data/campaign/schedules/pilot.json`;
   - o custo medido por chamada no smoke vezes as chamadas do piloto tem de ficar ≤ ~US$25.
4. **Piloto.** São 4.200 chamadas e no mínimo cerca de 10 h, por causa do espaçamento de 3.600 s entre blocos. Rodar desanexado:

   `setsid nohup env HAB_PAID_CALLS=1 uv run --extra campaign python -m habench.campaign run --plan repro/campaign_plan.yaml --schedule /home/vinicius/hab-data/campaign/schedules/pilot.json --run-id pilot-01 --paid --budget-usd 25 > /home/vinicius/hab-data/campaign/pilot-01.log 2>&1 &`

   A execução retoma pelo mesmo `--run-id` e para no teto cumulativo de US$30 do ledger.
5. **Análise exploratória:**
   - `uv run python -m habench.campaign compare --run-id pilot-01`;
   - as funções de referência e avaliação (6 + 4) estão fixadas na agenda.
