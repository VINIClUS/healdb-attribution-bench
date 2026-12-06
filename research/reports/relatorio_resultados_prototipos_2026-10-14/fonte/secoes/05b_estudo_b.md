
### 5.2 Estudo B — calibração `cal-v1` (exploratória, na própria amostra de calibração)

**Pergunta.**
- Na partição cal, como M e as linhas de base se comportam em cobertura, risco e abstenção?
- Que valores tomam os estimandos de H1a e H1b?
- Que entradas (`CAL`, `PREC`) o teste confirmatório herda?

**Configuração e evidência.**
- **Lote.** `cal-v1`, com o código `90de134`. Esse código é **anterior** ao congelado (`720f606`) e às correções pós-auditoria (γ4).
- **Cobertura do lote:**
  - os 200 grupos de cal;
  - {{b_sum.contrasts}} contrastes;
  - {{b_cells}} células executadas, das quais {{b_cells_eq}} equivalentes;
  - 0 erros;
  - "{{b_horas_cal}}".
- **Pontuação.** {{b_sum.rows}} linhas: {{b_sum.status.scored}} pontuadas e {{b_sum.status.sem_verdade}} sem verdade, sobre {{b_sum.groups}} grupos.
- **Artefatos.** `repro/analysis/cal_cal-v1/*`, `repro/calibration.json` e `repro/analysis/precision_sim.json`, em `<main>`.
- **Classificação.** O rótulo dos artefatos é "{{b_sum.label}}". O campo `h1a_mode` = "{{b_sum.h1a_mode}}" registra o **modo fixado para o teste**, não uma classificação deste lote.
- **Equivalência com o código congelado.**
  - Foi conferida em 108 contrastes de cal, rodados com o código congelado:
    - verdades: {{b_eqf_truth}} iguais;
    - registros: {{b_eqf_req}} iguais e {{b_eqf_rexp}} diferentes com explicação (ordem de handles do BugDoc).
  - As entradas de identificação diferem em {{b_eqf_qid}} (`ident`) e {{b_eqf_qid0}} (`ident_k0`), como esperado ("{{fr_ident}}").

**Resultados quantitativos.**

*Métodos, região primária* (vista L2-M, capacidade R-A, orçamento b = 16, todas as origens e famílias; {{b_m_cob.denominator}} consultas elegíveis em {{b_m_cob.n_groups}} grupos):

| método | cobertura sustentada [IC] (n/N) | cobertura bruta (n) | risco comprometido [IC] (n/N) | risco seletivo (n/N) |
|---|---|---|---|---|
| M (`m`) | {{b_m_cob.estimate!f3}} {{b_m_cob.ic!ic3}} ({{b_m_cob.numerator}}/{{b_m_cob.denominator}}) | {{b_m_cobb.estimate!f3}} ({{b_m_cobb.numerator}}) | {{b_m_risc.estimate!f3}} ({{b_m_risc.numerator}}/{{b_m_risc.denominator}}) | {{b_m_rsel.estimate!f3}} ({{b_m_rsel.numerator}}/{{b_m_rsel.denominator}}) |
| M leniente | {{b_ml_cob.estimate!f3}} ({{b_ml_cob.numerator}}/{{b_ml_cob.denominator}}) | igual a M | igual a M | igual a M |
| B3 | {{b_b3_cob.estimate!f3}} {{b_b3_cob.ic!ic3}} ({{b_b3_cob.numerator}}/{{b_b3_cob.denominator}}) | {{b_b3_cobb.estimate!f3}} ({{b_b3_cobb.numerator}}) | {{b_b3_risc.estimate!f3}} {{b_b3_risc.ic!ic3}} ({{b_b3_risc.numerator}}/{{b_b3_risc.denominator}}) | {{b_b3_rsel.estimate!f3}} ({{b_b3_rsel.numerator}}/{{b_b3_rsel.denominator}}) |
| BugDoc | {{b_bd_cob.estimate!f3}} {{b_bd_cob.ic!ic3}} ({{b_bd_cob.numerator}}/{{b_bd_cob.denominator}}) | {{b_bd_cobb.estimate!f3}} ({{b_bd_cobb.numerator}}) | {{b_bd_risc.estimate!f3}} {{b_bd_risc.ic!ic3}} ({{b_bd_risc.numerator}}/{{b_bd_risc.denominator}}) | {{b_bd_rsel.estimate!f3}} ({{b_bd_rsel.numerator}}/{{b_bd_rsel.denominator}}) |
| B2 | {{b_b2_cob.estimate!f3}} ({{b_b2_cob.numerator}}/{{b_b2_cob.denominator}}) | {{b_b2_cobb.estimate!f3}} ({{b_b2_cobb.numerator}}) | {{b_b2_risc.estimate!f3}} ({{b_b2_risc.numerator}}/{{b_b2_risc.denominator}}) | {{b_b2_rsel.estimate!f3}} ({{b_b2_rsel.numerator}}/{{b_b2_rsel.denominator}}) |
| B1 | {{b_b1_cob.estimate!f3}} ({{b_b1_cob.numerator}}/{{b_b1_cob.denominator}}) | {{b_b1_cobb.estimate!f3}} ({{b_b1_cobb.numerator}}) | {{b_b1_risc.estimate!f3}} ({{b_b1_risc.numerator}}/{{b_b1_risc.denominator}}) | {{b_b1_rsel.estimate!f3}} ({{b_b1_rsel.numerator}}/{{b_b1_rsel.denominator}}) |
| B0 | {{b_b0_cob.estimate!f3}} ({{b_b0_cob.numerator}}/{{b_b0_cob.denominator}}) | {{b_b0_cobb.estimate!f3}} ({{b_b0_cobb.numerator}}) | não aplicável (nenhuma resposta categórica) | não aplicável |

![Figura 1 — `cal-v1`, região primária (L2-M × R-A, b = 16): cobertura sustentada e risco comprometido por método, com os valores da tabela acima (`metrics.csv`). B0 fica de fora por não dar resposta categórica. Calibração exploratória, na própria amostra.](figuras/fig_b_metodos.png)

*Por origem do cenário* (mesma região):

| método | real: cobertura (n/N) | real: risco comprometido | semissintético: cobertura (n/N) | semissintético: risco comprometido |
|---|---|---|---|---|
| M | {{b_m_real.estimate!f3}} ({{b_m_real.numerator}}/{{b_m_real.denominator}}) | {{b_m_real_r.estimate!f3}} ({{b_m_real_r.numerator}}/{{b_m_real_r.denominator}}) | {{b_m_semi.estimate!f3}} ({{b_m_semi.numerator}}/{{b_m_semi.denominator}}) | {{b_m_semi_r.estimate!f3}} ({{b_m_semi_r.numerator}}/{{b_m_semi_r.denominator}}) |
| B3 | {{b_b3_real.estimate!f3}} ({{b_b3_real.numerator}}/{{b_b3_real.denominator}}) | {{b_b3_real_r.estimate!f3}} ({{b_b3_real_r.numerator}}/{{b_b3_real_r.denominator}}) | {{b_b3_semi.estimate!f3}} ({{b_b3_semi.numerator}}/{{b_b3_semi.denominator}}) | {{b_b3_semi_r.estimate!f3}} ({{b_b3_semi_r.numerator}}/{{b_b3_semi_r.denominator}}) |
| BugDoc | {{b_bd_real.estimate!f3}} ({{b_bd_real.numerator}}/{{b_bd_real.denominator}}) | {{b_bd_real_r.estimate!f3}} ({{b_bd_real_r.numerator}}/{{b_bd_real_r.denominator}}) | {{b_bd_semi.estimate!f3}} ({{b_bd_semi.numerator}}/{{b_bd_semi.denominator}}) | {{b_bd_semi_r.estimate!f3}} ({{b_bd_semi_r.numerator}}/{{b_bd_semi_r.denominator}}) |

*Abstenções de M.* São {{b_abs_total}} ao todo, todas por orçamento esgotado: {{b_abs_desn.n}} desnecessárias e {{b_abs_aprop.n}} apropriadas.

*Controle nulo* (contrastes N). O máximo, entre os 7 métodos, de grupos com atribuição falsa foi {{b_nulo_max}} de {{b_nulo_m.denominator}}. O máximo de atribuições falsas foi {{b_nulo_ctr_max}} em {{b_nulo_ctr_m.denominator}} contrastes. Zero na amostra não é risco zero: as saídas do `cal-v1` não trazem o limite CP por grupo (§4.3).

*Capacidade de replay limitada* (R-C, b = 16):
- M estrito cobre {{b_rc_m_l2m.estimate!f3}} em L2-M e {{b_rc_m_l2r.estimate!f3}} em L2-R, com risco 0.
- M leniente cobre {{b_rc_ml_l2m.estimate!f3}} e {{b_rc_ml_l2r.estimate!f3}}, com risco comprometido de {{b_rc_ml_l2m_r.estimate!f3}} e {{b_rc_ml_l2r_r.estimate!f3}}.
- Em L1 × R-C:
  - M estrito não dá nenhuma resposta categórica (cobertura bruta de {{b_rc_m_l1.estimate!f3}});
  - M leniente responde em {{b_rc_ml_l1.estimate!f3}} das consultas ({{b_rc_ml_l1.numerator}}/{{b_rc_ml_l1.denominator}}), com risco comprometido de {{b_rc_ml_l1_r.estimate!f3}}: todas as respostas comprometidas estão erradas ou são indevidamente exclusivas.

*Estimandos* (`estimands.csv`; exploratórios):

| estimando | estimativa [IC] | p | consultas | grupos | observação |
|---|---|---|---|---|---|
| H1a, b = 16 (primário) | {{b_h1a.estimate!i}} | — | {{b_h1a.n_queries}} | {{b_h1a.n_groups}} | identidade por construção: Δ ≡ 0 em b = 16, 32 e 64. Entra no Holm com p = 1 (DP-8) |
| H1b conjunto | {{b_h1b.estimate!f3}} [{{b_h1b.ci_low!f3}}; {{b_h1b.ci_high!f3}}] | {{b_h1b.pvalue!f8}}, o piso 1/(B + 1) do bootstrap | {{b_h1b.n_queries}} | {{b_h1b.n_groups}} | guarda aprovada pelo critério do código (Δ risco = {{b_h1b.guard_risk_delta!i}}; p97,5 do bootstrap = {{b_h1b.guard_p97_5!i}}, degenerado com zero eventos, e o protocolo diz: "{{pv10_degen}}"); \|Q_ind\| = {{b_h1b.Q_ind_com}} com e {{b_h1b.Q_ind_sem}} sem evidência |
| H1b, sensibilidade com `indeterminado` contado como não coberto | {{b_h1b_sens.estimate!f3}} | — | {{b_h1b_sens.n_queries}} | {{b_h1b_sens.n_groups}} | — |
| H1b, estrato "divergência" | {{b_h1b_div.estimate!f3}} [{{b_h1b_div.ci_low!f3}}; {{b_h1b_div.ci_high!f3}}] | — | {{b_h1b_div.n_queries}} | {{b_h1b_div.n_groups}} | secundário |
| H1b, estrato "perda de replay" | {{b_h1b_perda.estimate!i}} | — | {{b_h1b_perda.n_queries}} | {{b_h1b_perda.n_groups}} | identidade por construção |
| H1b com K = ∅ | não executado | — | — | — | "{{b_k0.note}}" |
| H2 | não executado | — | — | — | entra no Holm com p = 1 |

**Atenção.** O `primary.csv` traz para H1b a decisão "{{b_prim_h1b.decision}}". É um **ensaio exploratório do Holm** sobre cal, a mesma partição que fixou `CAL` e `PREC`. **Não é achado** e não deve ser citado como rejeição de hipótese.

*Entradas herdadas pelo teste:*
- **`CAL`** (`repro/calibration.json`, commit `{{b_cal_commit}}`). M estrito e leniente cobrem {{b_cal.cobertura.estimate!f3}} ({{b_cal.cobertura.numerator}}/{{b_cal.cobertura.denominator}}), com risco 0, em {{b_cal.n_groups}} grupos. A região não é a da tabela de métodos: o campo `region` junta as vistas L2-R e L2-M, nas famílias F, M, O e X, sem as subfamílias X(i) e X(iii).
  - O arquivo também registra {{b_cal.n_queries}} consultas no total. O denominador da cobertura é só o das consultas Q_c.
  - Os dois rigores empatam; fica `m`.
- **`PREC`** (`precision_sim.json`). O menor n com potência ≥ 0,8 é {{b_prec.smallest_n}} grupos, e o n esperado de teste é {{b_prec.expected_test_n}}.
  - Com correlação intragrupo (ICC) de 0,05, a potência em {{b_prec_ngrid600}} grupos cai para {{b_prec_icc05!f3}}.
  - Com ICC de 0,2, cai para {{b_prec_icc20!f3}}.

**Interpretação.**
- **M contra B3, na região primária.** M teve cobertura sustentada maior que a de B3 e risco comprometido 0. B3 respondeu quase tudo, mas com risco de {{b_b3_risc.estimate!f3}}.
- **Onde estão as diferenças.** Concentram-se nos cenários semissintéticos:
  - a cobertura de M cai de {{b_m_real.estimate!f3}} (real) para {{b_m_semi.estimate!f3}};
  - o risco de B3 sobe de {{b_b3_real_r.estimate!f3}} para {{b_b3_semi_r.estimate!f3}};
  - o de BugDoc, de {{b_bd_real_r.estimate!f3}} para {{b_bd_semi_r.estimate!f3}}.
- **Linhas de base sem atribuição.** B1 e B2 respondem quase sempre, mas nunca de forma sustentada. B0 não atribui.
- **Replay limitado (R-C).** O risco de M deixa de ser 0 quando o rigor é relaxado. O risco 0 depende do rigor de verificação e da capacidade de replay.
- **Cobertura alta com risco alto não é bom resultado:** é o caso de B1, B2 e, nos semissintéticos, de B3 e BugDoc.

**Limitações.**
- **Dentro da amostra.** A mesma partição cal fixou `CAL` e `PREC` e produziu estes números. Eles não estimam o desempenho no teste.
- **Código anterior ao congelado.** O código é `90de134`, não o congelado. A equivalência foi verificada só em 108 contrastes.
- **Orçamento por relógio.** O orçamento de identificação de U foi por relógio: "{{b_u_cortes}} das {{b_u_total}} expansões calculadas" foram cortadas por tempo. Isso torna parte da identificação dependente da máquina.
- **Oráculo do próprio projeto.** O risco de M é medido contra esse oráculo, e as regras do dummy de M formam um subconjunto (D8.6). Risco 0 aqui não é evidência independente de correção, nem limite para a população: não há CP por grupo nas saídas.
- **Origem inferível.** A origem do cenário é inferível (D8.1).
- **Universo não identificado.** A sensibilidade K = ∅ ficou indisponível. Nota do `estimands.csv`: "{{b_k0.note}}".
- **Grupos de cada análise:**
  - 200 na partição;
  - {{b_sum.groups}} pontuados;
  - {{b_m_cob.n_groups}} na tabela de métodos;
  - {{b_h1b.n_groups}} em H1b;
  - {{b_h1a.n_groups}} em H1a e na calibração.

  São subconjuntos com consultas elegíveis em cada análise (§10.4).

**Conclusão restrita.** Em cal, dentro da amostra e com código anterior ao congelado:
- M estrito obteve a maior cobertura sustentada entre os métodos (empatado com M leniente), sem resposta comprometida errada contra o oráculo do projeto;
- as linhas de base com alta cobertura bruta tiveram risco alto.

Nada disso é teste de hipótese.

### 5.3 Estudo B — teste confirmatório `test-v1` (aberto; não executado; sem resultados)

**Pergunta.** Testar H1a, H1b e H2 nos {{d4_test_g}} grupos selados de teste, com Holm a α = 0,025 (§2.4).

**Configuração e evidência.** Protocolo v1.0 e código `720f606`. Os logs estão em `<HAB_DATA_DIR>/b-test-v1/logs/`; o registro narrativo, em `docs/campanha/execucoes.md`.

| etapa | estado | instante (2026-10-14, -03) | evidência |
|---|---|---|---|
| configuração e passo 0 | feito | 08:08–08:25 | SHA-256 do protocolo conferido; teste fechado; `require_open` levantou `SealedError`; suíte `{{bt_suite}} passed` em {{bt_suite_t!f2}} s; `-m dumps` `{{bt_dumps}} passed` em {{bt_dumps_t!f2}} s |
| registro externo do protocolo | feito pela sessão, por delegação explícita | ~09:06 (12:06:10Z) | gist secreto no GitHub, que a conta que o criou pode editar ou apagar; URL omitida |
| abertura (`unseal.json`) | feita pela sessão, por delegação explícita | antes de 09:10 | `habench.seal status` = `test: OPEN` |
| agendamento | feito | — | lançador por ondas, 3 ondas previstas e "{{bt_duracao}}" de máquina |
| lançamento da onda 0 | feito | 09:10:19 | `waves.tsv`: {{bt_ondas}} linhas `start` e {{bt_ondas_fim}} linhas `end` |
| início efetivo | **sem evidência de trabalho** | — | os 8 logs de shard e o do lançador somam **{{bt_bytes}} bytes** |
| cancelamento | feito a pedido da pessoa responsável | 09:14:24 | `execucoes.md`, linha 836 |
| coleta, pontuação e análise | **não executadas** | — | não existe verdade, vista nem execução de teste em `HAB_DATA_DIR` |

**Resultados quantitativos.** Nenhum. Não há métrica do teste, e nenhuma foi lida.

**Interpretação.** O portão aberto e o processo lançado **não demonstram execução**. Nenhuma hipótese confirmatória foi testada.

**Limitações.**
- O portão segue aberto ("{{bt_estado}}") sem execução correspondente.
- A abertura e o registro externo foram feitos pela sessão, por delegação explícita da pessoa responsável. O protocolo os previa como atos dela.
- O registro externo é um gist secreto, prova mais fraca que um registro no OSF ou no Zenodo.
- Os 150 grupos do `ctest-01` foram sorteados entre os 600 de teste do B depois da abertura (§5.6).

**Conclusão restrita.** O Estudo B não tem resultado confirmatório. Uma nova execução depende de decisão da pessoa responsável.
