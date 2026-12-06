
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
| `smoke-01` | 2026-09-30 | "{{ex_smoke01}}": conta sem assinatura do ACM | {{s01_led!f4}}, pior caso das falhas |
| `canary-bedrock-01` | 2026-09-30 | "{{ex_canary01}}": conta em verificação | incluído na soma abaixo |
| `probe-01` a `probe-04` | 2026-09-30 a 10-01 | ACM sem assinatura e depois ok ("{{ex_probe03}}"); Bedrock limitado por throttling | incluído na soma abaixo |
| `smoke-02` | 2026-10-01, us-east-2, só ACM | "{{ex_smoke02}}" | {{s02_led!f4}} |
| `probe-05`, `canary-bedrock-02` | 2026-10-12, us-west-2 | "{{ex_probe05}}" e "{{ex_canary02}}" | {{led_0112!f8}} os dois |
| `pilot-01` | 2026-10-12 a 10-13, us-west-2 | "{{ex_pilot}}" | {{p_led_run!f7}} |

Soma no ledger até 2026-10-01, de `smoke-01` a `smoke-02`: US$ {{led_ate_0110!f6}}.

**Resultados quantitativos.**

*`smoke-02`: 20 textos × 5 chamadas ao ACM, mesmo texto.*
- **Entre si.** {{s2_dif}} dos {{s2_pares}} pares diferiram no nível 2.
- **Contra as respostas publicadas da V2.**
  - O texto submetido é igual em {{s2_v2.texts_equal_v2}}/20, e o nível 2 em {{s2_v2.level2_equal_v2}}/20.
  - A `ModelVersion` mudou de 3.2.0.20251001 para 3.3.0.20251001.
  - Trechos iguais em {{s2_v2.spans_equal_v2}}/20 (Jaccard médio de {{s2_v2.spans_jaccard_mean!f3}}).
  - Código principal igual em {{s2_v2.top_codes_equal_v2}}/20; todos os códigos iguais em {{s2_v2.all_codes_equal_v2}}/20.
  - {{s2_v2.entities_now}} entidades nos dois lados.
  - Diferença média absoluta de escore de {{s2_v2.score_abs_diff_mean!f3}}.

*`pilot-01`: 60 textos (43 dev e 17 cal) × 3 perfis × 10 realizações.*

**Contagens de chamadas:**
- {{p_prev}} chamadas previstas e {{p_tent}} tentativas, sem retentativas;
- {{p_ok}} ok;
- {{p_falhas}} falhas `ConnectionClosedError`, na primeira chamada Bedrock de alguns blocos;
- {{p_naoexec}} pipelines não executados por dependerem dessas traduções.

**Variação observada:**
- **ACM isolado.** 0 de {{p.acm_isolated.l2.units}} textos variaram nos níveis 1, 2 e 3; o limite superior pela regra dos três (3/{{p.acm_isolated.l2.units}}), não por CP, é {{p.acm_isolated.l2.upper95_if_none!f2}}. Na mesma entrada dentro do pipeline, 0 de {{p.acm_same_input.groups}} grupos variaram.
- **Tradução.** Variou em {{p.translation.commercial.text.varying}}, {{p.translation.commercial_t0.text.varying}} e {{p.translation.open_weights.text.varying}} dos 60 textos. As médias de saídas distintas foram {{p.translation.commercial.distinct_text_mean!f2}}, {{p.translation.commercial_t0.distinct_text_mean!f2}} e {{p.translation.open_weights.distinct_text_mean!f2}} em 10 realizações.
- **Temperatura 0 contra padrão.** O perfil com temperatura 0 teve menos saídas distintas em {{p.temperature_contrast.t0_fewer_distinct}} textos, o mesmo número em {{p.temperature_contrast.same_distinct}} e mais em {{p.temperature_contrast.t0_more_distinct}}.
- **Pipeline completo.** O conjunto de decisão variou em {{p.pipeline.commercial.l3_set.varying}}, {{p.pipeline.commercial_t0.l3_set.varying}} e {{p.pipeline.open_weights.l3_set.varying}} dos 60 textos.
  - Pares diferentes no nível 3: {{p.pipeline.commercial.pairs_l3_differ}}/{{p.pipeline.commercial.pairs}}, {{p.pipeline.commercial_t0.pairs_l3_differ}}/{{p.pipeline.commercial_t0.pairs}} e {{p.pipeline.open_weights.pairs_l3_differ}}/{{p.pipeline.open_weights.pairs}}.
  - Entre pares com a mesma entrada para o ACM, 0 diferiram.
- **Concordância por bloco** (definição do piloto, 10 blocos):
  - decisão V2: {{p_ab_pipe_commercial_min}}–{{p_ab_pipe_commercial_max}}, {{p_ab_pipe_commercial_t0_min}}–{{p_ab_pipe_commercial_t0_max}} e {{p_ab_pipe_open_weights_min}}–{{p_ab_pipe_open_weights_max}};
  - tradução: {{p_ab_trad_commercial_min}}–{{p_ab_trad_commercial_max}}, {{p_ab_trad_commercial_t0_min}}–{{p_ab_trad_commercial_t0_max}} e {{p_ab_trad_open_weights_min}}–{{p_ab_trad_open_weights_max}}.
  - Pela definição (f1) do pré-registro, calculada depois sobre o piloto: "{{c_exec_f1p}}".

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

O pré-registro diz: "{{c_pre_conf}}". Os resultados são **estimativas descritivas pré-registradas**. Pré-registrar não torna o estudo confirmatório.

**Configuração e evidência.**
- **Pré-registro v1.0.** SHA-256 `a5735783…744d`, com texto e scripts em `study-c` @ `4767701` e congelamento formal em `9a1f87e`. Registro externo em gist secreto, criado pela sessão por delegação (URL omitida).
- **Liberação.** O registro foi escrito pela sessão por delegação explícita, mas o pré-registro previa que o registro fosse criado pela pessoa responsável e que a sessão nunca o criasse nem preenchesse (linha 65). O `execucoes.md` chama isso de desvio de procedimento quanto a quem executa. Autorização: "{{c_lib_teto}}".
- **Amostra.** "{{c_sel}}". São 150 textos, um por grupo, sorteados por estrato entre os 600 de teste do B, depois da abertura do B.
- **Execução.**
  - Agenda de 5.250 chamadas: 750 do ACM isolado, 2.250 traduções e 2.250 pipelines.
  - Lançamento às 09:39:57 (12:39:57Z) de 2026-10-14; `run.json` com `kind` = {{c_run_kind}} e `region` = {{c_run_reg}}.
  - "{{c_exec_dur}}".
- **Análise única.** `analise_estudo_c.py` (`script_sha256` `{{c_script}}`), executado uma vez, com saída `analysis_estudo_c.json`.
  - Bootstrap por texto, com B = {{c_boot.B}} e `{{c_boot.rng}}`.
  - ACM: uma só `ModelVersion` (3.3.0.20251001).

*Contabilidade das chamadas* (`09-status-final.log`, bloco `execution` da análise e watchdog):

| estado | contagem | observação |
|---|---|---|
| previstas na agenda | {{c_st_prev}} | soma de ok, falhas e não executadas no estado final |
| executadas até estado terminal | {{c_x_term}} | uma por chamada prevista executada |
| tentativas | {{c_x_tent}} | inclui 4 `ThrottlingException` que pararam o runner e 1 `ConnectionClosedError` repetida com sucesso após 5 s |
| ok | {{c_st_ok}} | ACM isolado {{c_st.calls.acm_isolated.ok}}; pipeline {{c_st.calls.full_pipeline.ok}}; tradução {{c_st.calls.translation_isolated.ok}} |
| falha terminal | {{c_st.calls.translation_isolated.failed}} | `ModelErrorException` (HTTP 424) numa tradução `commercial_t0` |
| não executada | {{c_st.calls.full_pipeline.not_executed}} | o pipeline que dependia dessa tradução |
| tentativas interrompidas | {{c_st.interrupted_attempts}} | — |
| chamadas fora da campanha | `run_id` com tentativas no ledger em 2026-10-14 (UTC): {{led_runs_1014}} | — |

*Segmentos do runner* (watchdog; {{c_wd_starts}} inícios e {{c_wd_stops}} paradas, todas por throttling em `translate|open_weights` no início de um bloco):

| segmento | início (UTC) | fim (UTC) | tentativas |
|---|---|---|---|
| 1 | 12:39:57 | 12:43:39, parada | {{c_wd_1}} |
| 2 | 13:45:01 | 14:06:23, parada | {{c_wd_2}} |
| 3 | 15:07:30 | 15:34:25, parada | {{c_wd_3}} |
| 4 | 16:35:33 | 18:00:13, parada | {{c_wd_4}} |
| 5 | 19:01:14 | 19:26:27, fim normal | {{c_wd_5}} |
| **total** | | | {{c_wd_soma}} |

- **Retomadas.** Cada retomada foi feita após cerca de 1 h, como manda o §3.7.
- **O que o §3.7 prometia** ("{{c_pre_marca}} {{c_pre_sens}}"):
  - **marcação pelo instante:** existe. O `execucoes.md` registra: "{{c_exec_marca}}";
  - **atividades `attempt_interrupted`:** não verificadas, porque o `prov.jsonl` fica fora da leitura deste relatório. O estado final traz `interrupted_attempts` = 0;
  - **sensibilidade que as exclui:** não existe. O `execucoes.md` registra: "{{c_exec_sens}}".

  A sensibilidade é **não executada**, não "resultado igual a zero".

**Resultados quantitativos** (150 textos, salvo indicação).

*(a) Pares de realizações do pipeline com conjuntos de associações V2 diferentes* (média sobre textos):

| perfil | estimativa | IC |
|---|---|---|
| `commercial` | {{c_a.commercial.estimate!f3}} | {{c_a.commercial.ci95!ic3}} |
| `commercial_t0` | {{c_a.commercial_t0.estimate!f3}} | {{c_a.commercial_t0.ci95!ic3}} |
| `open_weights` | {{c_a.open_weights.estimate!f3}} | {{c_a.open_weights.ci95!ic3}} |

*(b) ACM.*
- **ACM isolado.** {{c_b.acm_isolated.l1.with}}/{{c_b.acm_isolated.l1.texts}} textos variaram no nível 1, {{c_b.acm_isolated.l2.with}} no nível 2, {{c_b.acm_isolated.l3.with}} no nível 3, {{c_b.acm_isolated.l3_set.with}} no conjunto de decisão V2 e {{c_b.acm_isolated.v1_set.with}} no conjunto V1.
- **Dentro da mesma versão** do modelo, o resultado foi o mesmo.
- **Mesma entrada dentro do pipeline.** {{c_b.same_input.l2.with}} de {{c_b.same_input_texts}} textos variaram, em {{c_b.same_input_groups}} grupos de mesma entrada.
- **Limite.** O limite CP superior para a fração de textos com variação é {{c_b.acm_isolated.l2.cp_upper_97_5!f4}} em cada caso.

*(c) Tradução isolada:*

| perfil | textos com variação (exata) | com espaços colapsados | distância normalizada média [IC] | mediana das medianas (caracteres) |
|---|---|---|---|---|
| `commercial` | {{c_c.commercial.varied_exact.with}}/150 ({{c_c.commercial.varied_exact.share!f3}}) | {{c_c.commercial.varied_whitespace_collapsed.with}} | {{c_c.commercial.normalized_edit_mean.estimate!f4}} {{c_c.commercial.normalized_edit_mean.ci95!ic4}} | {{c_c.commercial.edit_median_of_medians_chars.estimate!f2}} |
| `commercial_t0` | {{c_c.commercial_t0.varied_exact.with}}/150 ({{c_c.commercial_t0.varied_exact.share!f3}}) | {{c_c.commercial_t0.varied_whitespace_collapsed.with}} | {{c_c.commercial_t0.normalized_edit_mean.estimate!f4}} {{c_c.commercial_t0.normalized_edit_mean.ci95!ic4}} | {{c_c.commercial_t0.edit_median_of_medians_chars.estimate!f2}} |
| `open_weights` | {{c_c.open_weights.varied_exact.with}}/150 ({{c_c.open_weights.varied_exact.share!f3}}) | {{c_c.open_weights.varied_whitespace_collapsed.with}} | {{c_c.open_weights.normalized_edit_mean.estimate!f4}} {{c_c.open_weights.normalized_edit_mean.ci95!ic4}} | {{c_c.open_weights.edit_median_of_medians_chars.estimate!f2}} |

![Figura 2 — `ctest-01` (150 textos de teste; descritivo): por perfil, a fração de textos cuja tradução isolada variou (c) e a estimativa (a) com o IC do script. O ACM isolado não variou (0/150) e não aparece. As duas medidas têm unidades diferentes (textos e pares de realizações).](figuras/fig_c_perfis.png)

*(d) `commercial_t0` contra `commercial`, em número de saídas distintas de tradução.*
- Menos em {{c_d.t0_fewer.estimate!f3}} dos textos, IC {{c_d.t0_fewer.ci95!ic3}}.
- Igual em {{c_d.same.estimate!f3}}, IC {{c_d.same.ci95!ic3}}.
- Mais em {{c_d.t0_more.estimate!f3}}, ou 0/150. O IC do bootstrap é degenerado. O limite CP para 0/150, {{c_b.acm_isolated.l2.cp_upper_97_5!f4}} (o mesmo de (b)), foi calculado no relato, fora do script.

*(e) Comparação harmonizada com o piloto* (as mesmas estatísticas; o piloto tem 60 textos dev/cal e 10 realizações, o teste 150 textos e 5):

| estatística | perfil | teste | piloto |
|---|---|---|---|
| pares com conjunto V2 diferente | `commercial` / `commercial_t0` / `open_weights` | {{c_e.test.full_pipeline|l3_set.commercial.pair_share.estimate!f3}} / {{c_e.test.full_pipeline|l3_set.commercial_t0.pair_share.estimate!f3}} / {{c_e.test.full_pipeline|l3_set.open_weights.pair_share.estimate!f3}} | {{c_e.pilot.full_pipeline|l3_set.commercial.pair_share.estimate!f3}} / {{c_e.pilot.full_pipeline|l3_set.commercial_t0.pair_share.estimate!f3}} / {{c_e.pilot.full_pipeline|l3_set.open_weights.pair_share.estimate!f3}} |
| pares com conjunto V1 diferente | idem | {{c_e.test.full_pipeline|v1_set.commercial.pair_share.estimate!f3}} / {{c_e.test.full_pipeline|v1_set.commercial_t0.pair_share.estimate!f3}} / {{c_e.test.full_pipeline|v1_set.open_weights.pair_share.estimate!f3}} | {{c_e.pilot.full_pipeline|v1_set.commercial.pair_share.estimate!f3}} / {{c_e.pilot.full_pipeline|v1_set.commercial_t0.pair_share.estimate!f3}} / {{c_e.pilot.full_pipeline|v1_set.open_weights.pair_share.estimate!f3}} |
| pares de tradução diferentes | idem | {{c_e.test.translation_isolated|text.commercial.pair_share.estimate!f3}} / {{c_e.test.translation_isolated|text.commercial_t0.pair_share.estimate!f3}} / {{c_e.test.translation_isolated|text.open_weights.pair_share.estimate!f3}} | {{c_e.pilot.translation_isolated|text.commercial.pair_share.estimate!f3}} / {{c_e.pilot.translation_isolated|text.commercial_t0.pair_share.estimate!f3}} / {{c_e.pilot.translation_isolated|text.open_weights.pair_share.estimate!f3}} |
| tradução variou nas 5 realizações | idem | {{c_e.test.translation_isolated|text.commercial.varied_in_5.estimate!f3}} / {{c_e.test.translation_isolated|text.commercial_t0.varied_in_5.estimate!f3}} / {{c_e.test.translation_isolated|text.open_weights.varied_in_5.estimate!f3}} | {{c_e.pilot.translation_isolated|text.commercial.varied_in_5.estimate!f3}} / {{c_e.pilot.translation_isolated|text.commercial_t0.varied_in_5.estimate!f3}} / {{c_e.pilot.translation_isolated|text.open_weights.varied_in_5.estimate!f3}} |
| decisão V2 da avaliação vista entre as 3 referências | idem | {{c_e.test.full_pipeline|l3_set.commercial.evaluation_seen_in_3_references.estimate!f3}} / {{c_e.test.full_pipeline|l3_set.commercial_t0.evaluation_seen_in_3_references.estimate!f3}} / {{c_e.test.full_pipeline|l3_set.open_weights.evaluation_seen_in_3_references.estimate!f3}} | {{c_e.pilot.full_pipeline|l3_set.commercial.evaluation_seen_in_3_references.estimate!f3}} / {{c_e.pilot.full_pipeline|l3_set.commercial_t0.evaluation_seen_in_3_references.estimate!f3}} / {{c_e.pilot.full_pipeline|l3_set.open_weights.evaluation_seen_in_3_references.estimate!f3}} |
| ACM isolado, pares diferentes | — | {{c_e.test.acm_isolated|l2.-.pair_share.estimate!f3}} | {{c_e.pilot.acm_isolated|l2.-.pair_share.estimate!f3}} |

- Em (e), "variou nas 5" para `commercial_t0` usa {{c_e.test.translation_isolated|text.commercial_t0.varied_in_5.texts}} textos, por causa do texto com 4 realizações. Por isso difere de (c), que usa 150.

*(f1) Concordância entre blocos, primária do C* (definição da letra do spec_h2 §12, base V1):
- **Pipeline, por perfil.** Intervalo de A(b) nos 5 blocos:
  - `commercial` {{c_f1.pipeline.by_profile_range.commercial!faixa3}};
  - `commercial_t0` {{c_f1.pipeline.by_profile_range.commercial_t0!faixa3}};
  - `open_weights` {{c_f1.pipeline.by_profile_range.open_weights!faixa3}}.
- **Perfis juntos.** {{c_f1.pipeline.pooled_range!faixa3}}. Por bloco: {{c_f1.pipeline.pooled.0.estimate!f3}}, {{c_f1.pipeline.pooled.1.estimate!f3}}, {{c_f1.pipeline.pooled.2.estimate!f3}}, {{c_f1.pipeline.pooled.3.estimate!f3}} e {{c_f1.pipeline.pooled.4.estimate!f3}}, com {{c_f1.pipeline.units}} unidades ({{c_f1.pipeline.pooled.2.units}} no terceiro bloco).
- **ACM isolado.** {{c_f1.acm_isolated.pooled.0.estimate!f3}} em todos os blocos.
- **Conferência do corpo bruto.** Em {{c_f1raw.v1_level2_differs_from_raw_body}} de {{c_f1raw.responses}} respostas, a decisão V1 sobre o nível 2 difere da decisão sobre o corpo bruto; no piloto, {{c_f1raw_p.v1_level2_differs_from_raw_body}} de {{c_f1raw_p.responses}}.

*(f2)* Estado "{{c_f2.status}}". Motivo registrado: a análise de `h2_batch` exige um lote H2 sobre o teste, e o C não tem esse lote.

*(f3) Concordância entre blocos da tradução:*
- perfis juntos: {{c_f3.pooled_range!faixa3}};
- `commercial` {{c_f3.by_profile_range.commercial!faixa3}};
- `commercial_t0` {{c_f3.by_profile_range.commercial_t0!faixa3}};
- `open_weights` {{c_f3.by_profile_range.open_weights!faixa3}}.

**Interpretação.**
- **ACM.** Não houve variação do ACM na amostra (0/150, CP ≤ {{c_b.acm_isolated.l2.cp_upper_97_5!f3}}). Isso **não prova** determinismo do serviço, nem fora da versão 3.3.0.20251001 e da janela de 2026-10-14.
- **De onde vem a variação.** A do pipeline acompanha a da tradução: é maior em `commercial`, menor em `commercial_t0` e intermediária em `open_weights`.
- **Temperatura 0.** Reduziu a variação na maioria dos textos, sem eliminá-la.
- **Teste contra piloto.** A variação do pipeline foi menor no teste que no piloto. As partições, o número de realizações e o período diferem, e a diferença não foi testada.
- **Agregados não dizem correção.** Concordância com a V2 ou entre realizações não diz nada sobre correção clínica.

**Limitações.**
- **Sem hipótese confirmatória:** (f2) e a sensibilidade do §3.7 não foram executadas.
- **Uma versão do ACM e uma janela de 6 h 46 min.** Região de atendimento desconhecida. O Bedrock devolve só o id pedido, então mudanças internas do modelo não seriam visíveis.
- **Acesso prévio aos dados.** "{{c_pre_acesso}}" (2026-10-13). Além disso, os textos foram sorteados depois da abertura do B.
- **Limites CP fora do script.** "{{c_exec_cpnota}}"
- **Retomadas.** As 4 retomadas mudam o espaçamento entre blocos previsto, e a sensibilidade que as trataria não existe.

**Conclusão restrita.** Nos 150 textos do teste, em 2026-10-14:
- o ACM isolado não variou;
- a tradução por LLM variou na maioria dos textos;
- a variação da tradução se propagou às associações V2 em {{c_a.commercial_t0.estimate!p0}} a {{c_a.commercial.estimate!p0}} dos pares de realizações, conforme o perfil.

São estimativas descritivas pré-registradas, sem hipótese testada.
