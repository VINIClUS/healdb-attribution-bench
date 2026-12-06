
### 5.7 Custos, latência e falhas registrados

**Custos registrados (US$).** O ledger usa preço de tabela, não fatura, e lança as falhas pelo pior caso.

| item | US$ | base | fonte |
|---|---|---|---|
| AWS, de `smoke-01` a `smoke-02` (até 2026-10-01) | {{led_ate_0110!f6}} | ledger, conciliado por tentativa | `ledger.jsonl` |
| AWS, `probe-05` e `canary-bedrock-02` | {{led_0112!f8}} | ledger | `ledger.jsonl` |
| AWS, `pilot-01` | {{p_led_run!f7}} | ledger; {{p_led_wc!f7}} dele são falhas a pior caso | `ledger.jsonl` |
| AWS, `ctest-01` | {{c_led_run!f7}} | ledger; {{c_led_wc!f7}} dele são falhas a pior caso | `ledger.jsonl`; igual à soma do bloco `execution` da análise ({{c_x_usd!f7}}) e ao `run_spent_usd` do estado final |
| **AWS, total do ledger** | **{{led_total!f6}}** | — | `ledger.jsonl` |
| auditoria U4 da fase H2, por modelo | {{custo_u4!f4}} | registro do relatório de avaliação | `relatorio_avaliacao.md` §13.3 |
| revisão independente do fechamento de H2, por modelo | {{custo_rev!f4}} | idem | idem |
| soma deste relatório: ledger AWS + auditorias | {{soma_relatorio!f4}} | soma feita aqui, de reservas distintas | — |

- **Composição do `ctest-01`:** ACM isolado {{c_x.acm_isolated|-.usd_actual!f4}}, pipelines {{c_x_usd_pipe!f4}} e traduções {{c_x_usd_trad!f6}}.
- **Autorização.** O teto cumulativo autorizado era de US$ 37,565904. A folga restante não é autorização.

**Latência do `ctest-01`, em ms** (bloco `execution`):

| condição | tentativas | ok | mediana | p90 | máximo |
|---|---|---|---|---|---|
| ACM isolado | {{c_x.acm_isolated|-.attempts}} | {{c_x.acm_isolated|-.ok}} | {{c_x.acm_isolated|-.latency_ms.median!i}} | {{c_x.acm_isolated|-.latency_ms.p90!i}} | {{c_x.acm_isolated|-.latency_ms.max!i}} |
| pipeline `commercial` | {{c_x.full_pipeline|commercial.attempts}} | {{c_x.full_pipeline|commercial.ok}} | {{c_x.full_pipeline|commercial.latency_ms.median!i}} | {{c_x.full_pipeline|commercial.latency_ms.p90!i}} | {{c_x.full_pipeline|commercial.latency_ms.max!i}} |
| pipeline `commercial_t0` | {{c_x.full_pipeline|commercial_t0.attempts}} | {{c_x.full_pipeline|commercial_t0.ok}} | {{c_x.full_pipeline|commercial_t0.latency_ms.median!i}} | {{c_x.full_pipeline|commercial_t0.latency_ms.p90!i}} | {{c_x.full_pipeline|commercial_t0.latency_ms.max!i}} |
| pipeline `open_weights` | {{c_x.full_pipeline|open_weights.attempts}} | {{c_x.full_pipeline|open_weights.ok}} | {{c_x.full_pipeline|open_weights.latency_ms.median!i}} | {{c_x.full_pipeline|open_weights.latency_ms.p90!i}} | {{c_x.full_pipeline|open_weights.latency_ms.max!i}} |
| tradução `commercial` | {{c_x.translation_isolated|commercial.attempts}} | {{c_x.translation_isolated|commercial.ok}} | {{c_x.translation_isolated|commercial.latency_ms.median!i}} | {{c_x.translation_isolated|commercial.latency_ms.p90!i}} | {{c_x.translation_isolated|commercial.latency_ms.max!i}} |
| tradução `commercial_t0` | {{c_x.translation_isolated|commercial_t0.attempts}} | {{c_x.translation_isolated|commercial_t0.ok}} | {{c_x.translation_isolated|commercial_t0.latency_ms.median!i}} | {{c_x.translation_isolated|commercial_t0.latency_ms.p90!i}} | {{c_x.translation_isolated|commercial_t0.latency_ms.max!i}} |
| tradução `open_weights` | {{c_x.translation_isolated|open_weights.attempts}} | {{c_x.translation_isolated|open_weights.ok}} | {{c_x.translation_isolated|open_weights.latency_ms.median!i}} | {{c_x.translation_isolated|open_weights.latency_ms.p90!i}} | {{c_x.translation_isolated|open_weights.latency_ms.max!i}} |

**Falhas.**
- **No `ctest-01`:**
  - 4 `ThrottlingException`, que pararam o runner e foram retomadas;
  - 1 `ConnectionClosedError`, repetida com sucesso;
  - 1 `ModelErrorException` terminal.
- **No piloto:** {{p_falhas}} `ConnectionClosedError`, sem retentativa.
- **No Estudo B:** nenhuma chamada paga. O `cal-v1` registra 0 erros de execução.
- **Custo computacional:** só o registrado (cerca de 10 h em 8 processos no `cal-v1`). Não houve medição sistemática de CPU por método neste relatório.
