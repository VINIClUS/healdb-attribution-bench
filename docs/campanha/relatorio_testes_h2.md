# Relatório de testes da fase H2 (lead ι) — 2026-10-13

**Estado:** relatório do lead. Cada item do pedido (decisão 7) aponta para testes da suíte e para as conferências em
lote sobre os dados reais de dev/cal. As linhas de resultado são as das execuções registradas na seção final, sem
edição.
- A auditoria independente (`docs/auditorias/h2_iota.md`, sobre o candidato `ebb94e0`) veio depois deste relatório.
- As correções estão em `docs/auditorias/h2_iota_resposta.md` e na seção "Depois da auditoria".

Convenções:
- `arquivo::teste` é um teste da suíte padrão (sem `docker`, `paid` ou `dumps`), salvo marca `[dumps]`.
- "Lote" é uma conferência executada sobre os lotes reais `h2-cal-v1` e `h2-dev-v1` em `/home/vinicius/hab-data/h2/`
  (análise em `repro/analysis/h2_devcal/<lote>.json`, chave `consistency` e afins).

## 1. Isolamento entre referências e avaliações

O que se exige: as referências não recebem nada das avaliações, e a vista L2 não tem nenhum traço de referência.
- **Sorteio 3 + 2** (spec §2): as referências são sorteadas antes do par, e uma avaliação indisponível não provoca
  novo sorteio.
  - `test_campaign_realizations.py::test_emulate_follows_the_spec_recipe`,
    `test_complete_draw_forms_a_pair_with_three_references`,
    `test_pair_is_not_formed_when_a_drawn_evaluation_is_unavailable`, `test_undrawn_evaluations_do_not_matter`,
    `test_unavailable_references_lower_k_eff_without_a_redraw`.
- **Finais das referências** sob c0 calculadas sobre a evidência da própria referência, com h vazio:
  `test_views_campaign.py::test_finals_are_x0_and_x1_on_e_a_and_h_empty_on_each_reference`,
  `test_reference_finals_do_not_depend_on_whether_the_view_has_traces`.
- **L2 sem referências; L3 = L2 + referências:**
  - `test_views_campaign.py::test_l2_views_hold_the_profile_kinds_for_x0_and_x1_only`,
    `test_l3_is_l2_plus_the_reference_artifacts`, `test_m_on_the_l2_projection_of_an_l3_view_equals_m_on_the_l2_view`;
  - `test_methods_mv.py::test_m_never_sees_reference_runs`, `test_projection_refuses_reference_reads`,
    `test_ex_h2_17_without_references_mv_is_m`.
- **Lote:**
  - `mv_l2_equals_m_l2`: MV@L2-R byte-idêntico a M@L2-R em todo contraste;
  - `m_part_of_mv_l3`: a parte de M dentro de MV@L3 é igual a M@L2, depois da tradução de handles.

## 2. Ausência de vazamento de verdade

- **Vistas:** sem papel, bloco, repetição, perfil, id de chamada nem id de patch. Rótulos opacos em ordem de HMAC.
  Nenhum id de realização fora dos mapas de rótulos, e nenhum de avaliação.
  - `test_views_campaign.py::test_views_carry_no_role_block_repetition_profile_or_patch_id`,
    `test_labels_follow_the_hmac_order_of_the_call_ids`,
    `test_no_realization_id_outside_the_label_maps_and_none_of_an_evaluation`,
    `test_handles_and_ids_do_not_link_the_views_of_a_contrast`.
- **Varredura de vazamento:** termos de campanha estruturais sempre varridos; termos de contexto só quando os textos
  públicos não os usam.
  - `test_views_campaign.py::test_campaign_leak_scan_is_clean_and_covers_every_realization`,
    `test_context_terms_are_scanned_only_when_the_public_texts_lack_them`,
    `test_a_role_word_the_texts_use_is_not_a_leak_but_every_other_word_still_is`.
- **Processo do método** (hook de auditoria): não abre o mapa de rótulos e lê as finais das referências só pela vista.
  - `test_views_campaign.py::test_a_method_cannot_open_the_label_map`,
    `test_mv_reads_the_reference_finals_of_the_l3_view_through_the_isolated_runner`;
  - núcleo: `test_isolation_hook.py` (leitura fora da vista, sockets, processos).
- **Importações:** MV não importa pacote do lado da verdade.
  `test_methods_mv.py::test_mv_imports_no_truth_side_package`.
- **Lote:** `view_leaks` = 0 em cada shard (resumo do runner).

## 3. Equivalência dos pares avaliados

- **Mesmos bytes:** x0/x1 de L3 byte-idênticos aos de L2
  (`test_views_campaign.py::test_l3_is_l2_plus_the_reference_artifacts`).
- **Mesmas consultas e mesma verdade nos dois braços:** `eval.h2.pair_rows` recusa consultas sem par
  (`test_eval_h2.py::test_unpaired_queries_are_refused`). A célula de campanha precisa coincidir com a do oráculo
  (`test_campaign_cell_must_match_the_oracle_cell`).
- **Conferências em lote:** `test_eval_h2_batch.py::test_consistent_records_pass_every_check`,
  `test_each_check_catches_its_mismatch`.
- **Lote:** as três conferências do §15 sem divergência. A análise recusa um lote com conferência falha
  (`h2_calibrate.calibrate`).

## 4. Fidelidade das intervenções

- **ρ reproduz E_b no nível 2.** Respostas com bytes diferentes mas iguais no nível 2 não geram ρ.
  - `test_campaign_contrasts.py::test_rho_reproduces_e_b_at_level_2`,
    `test_rho_absent_when_equal_at_level_2_even_if_bytes_differ`;
  - a vista recusa um caso que não reproduz E_b:
    `test_views_campaign.py::test_a_view_that_cannot_reproduce_e_b_at_level_2_is_refused`.
- **`ModelVersion` nunca é editada**, e versões mistas deixam a unidade não formada:
  `test_campaign_contrasts.py::test_rho_refuses_key_set_and_model_version_differences`,
  `test_mixed_model_versions_leave_the_unit_unformed`.
- **Contrastes válidos:** |D| ≤ 6, ρ presente onde deve, par igual só com contrastes deliberados, par não formado sem
  contrastes.
  - `test_campaign_contrasts.py::test_unit_contrasts_are_valid_bounded_and_carry_rho`,
    `test_equal_pair_has_no_rho_and_deliberate_contrasts_only`, `test_unformed_pair_builds_nothing`.
- **Leitura do piloto:**
  - o corpo bruto confere com o prov, e o nível 2 do corpo é igual ao da resposta;
  - `[dumps] test_campaign_pilot_h2.py::test_decision_on_level2_equals_decision_on_the_raw_body`,
    `test_level2_variation_matches_the_pilot_analysis`.
- **Nenhuma chamada externa ou paga:**
  - `test_h2_offline.py`: os módulos de H2 não carregam o SDK da AWS, não referenciam bibliotecas de rede, construtor
    de cliente nem `HAB_PAID_CALLS`, e o runner só executa métodos pelo runner isolado;
  - depois da auditoria (A-2), o fecho transitivo dos imports:
    - `test_h2_offline.py::test_the_import_closure_reaches_no_collection_or_aws_module_and_no_network_library` cobre
      os módulos de H2 e o script de diagnóstico;
    - `test_the_record_kinds_copied_in_realizations_are_those_of_the_collection_runner` confere as constantes que
      substituem o import do runner de coleta;
  - `test_guards.py`: rede e credenciais bloqueadas nos testes.

## 5. Identificação de variabilidade e estados inconclusivos

- **Pontuação:** EX-H2-01..11, tabela de `variabilidade` total, estratos.
  - `test_eval_h2.py::test_scoring_examples`, `test_variability_table_is_total`, `test_stratum_assignment`;
  - `test_eval_h2.py::test_policy_examples_point_at_existing_tests` amarra EX-H2-12..17 aos testes de MV.
- **Política** (EX-H2-12..17): disparo com m ≥ θ, saída de M abaixo de θ, `referencias_insuficientes`, referência
  indisponível que não conta, inalterada e vista sem referências.
  - `test_methods_mv.py::test_ex_h2_12_fires_when_m_reaches_theta` … `test_ex_h2_17_without_references_mv_is_m`.
- **Células de campanha e camada de verdade:**
  `test_campaign_contrasts.py::test_campaign_cells_variabilidade_misto_and_deliberate`, `test_truth_layer`.
- **Política recalculada offline:** `test_eval_h2_batch.py::test_offline_policy`,
  `test_mv_tail_splits_the_notes_mv_appends`. As células k = 0 (MV = M, sem notas) entram em
  `test_consistent_records_pass_every_check` e `test_each_check_catches_its_mismatch`.
- **Falha nunca é "sem atribuição":**
  - `test_eval_h2.py::test_a_failed_null_query_leaves_its_unit_out_of_i`;
  - `test_runner_campaign.py::test_missing_execution_is_scored_as_failure_and_never_as_no_attribution`.
- **Lote:** `offline_policy` sem divergência, e a política recalculada igual às saídas executadas de MV
  (`policy_recomputation`).

## 6. Determinismo do replay local

- **Leitura e sorteio:** `test_campaign_realizations.py::test_load_is_repeatable`,
  `test_emulate_is_deterministic_across_reloads`;
  `[dumps] test_campaign_pilot_h2.py::test_load_twice_gives_equal_units_and_emulation_is_deterministic`.
- **Vistas:** `test_views_campaign.py::test_rebuild_is_byte_identical_and_removes_stale_files`.
- **Lote de ponta a ponta:** `test_runner_campaign.py::test_rerun_from_scratch_is_identical`,
  `test_resume_recomputes_nothing_and_a_stale_layer_is_refused`.
- **Dados reais:** o smoke de 2 grupos de cal reconstruído do zero com a mesma chave
  (`/home/vinicius/hab-data/h2/reproduction.json`).
- **Digests por árvore no manifesto** (depois da auditoria, A-5):
  - teste: `test_eval_h2_manifest.py::test_tree_digests_ignore_timings_and_shard_manifests_and_name_their_listing`;
  - listagens por arquivo em `/home/vinicius/hab-data/h2/digests/`.

## 7. Dependência por grupo e blocos temporais

- **Reamostragem por grupo:**
  - `test_eval_h2.py::test_group_dependence_duplicated_groups_narrow_nothing_spuriously`;
  - `test_procedure_a_draws_the_stats_module_bootstrap`: (A) é o bootstrap do Estudo B.
- **Procedimento (B):**
  - `test_eval_h2.py::test_procedure_b_with_constant_draws_is_procedure_a`,
    `test_procedure_b_redraws_the_references_inside_each_unit` (8/27 por multiplicidade);
  - tabelas de sorteio: `test_eval_h2_batch.py::test_policy_unit_statistics_and_reference_draws`.
- **Blocos:** `test_eval_h2_batch.py::test_leave_one_block_out`.
- **Lote:** `blocks_leave_one_out` e `block_agreement` na análise.

## 8. Estabilidade da inferência estatística

- **Testes de H2:** `test_eval_h2.py::test_superiority_and_noninferiority_reject_with_clear_effects`,
  `test_large_loss_is_not_noninferior`, `test_unit_indicator_and_coverage_by_group`.
- **Calibração:** regra de θ, inclusive o recuo, em
  `test_eval_h2_batch.py::test_theta_rule_admissible_then_coverage_then_risk_then_larger_theta` e
  `test_theta_rule_without_admissible_value_falls_back_to_the_strictest`.
- **Holm do Estudo B com H2 = p 1** inalterado: `test_eval_confirmatory.py`.
- **Simulação:** `test_eval_h2_sim.py` e `test_eval_h2_refs.py`.
- **Lote:** estabilidade com as sementes 20260930/31/32 (`primary.stability` na análise de dev).

## 9. Eventos raros e ausência de eventos

- **Ramo U2 de zero eventos** e (ii) com perda zero: `test_eval_h2.py::test_zero_loss_events_use_the_exact_u2_bound`.
- **Indicador literal por grupo** com o limite exato de Clopper–Pearson, inclusive com zero grupos:
  `test_eval_h2_batch.py::test_group_indicator_counts_groups_with_any_fa_and_bounds_l3_exactly`.
- **Lote:** `group_indicator.cp_upper_fa_l3` e o controle ACM isolado relatados. Nenhum bootstrap degenerado é
  apresentado como prova de risco zero.

## Núcleo congelado, Estudo B e selagem

- **Núcleo:** `test_h2_frozen_core.py`. 255 arquivos do núcleo conferidos contra `720f606` e 14 da coleta contra
  `038fddb`.
- **Selagem:**
  - `test_runner_campaign.py::test_test_partition_is_sealed`;
  - `test_campaign_contrasts.py::test_sealed_partition_is_refused`;
  - `test_views_campaign.py::test_test_partition_is_sealed_and_bad_arguments_touch_nothing`;
  - `test_campaign_realizations.py::test_test_partition_medication_raises_sealed_error_before_the_run_is_read`;
  - `test_h2_frozen_core.py::test_listing_never_enters_sealed_or_test_subtrees`.
- **Guarda das árvores do Estudo B:** listagens `listing-01..` em `/home/vinicius/hab-data/h2/guard/`, comparadas à
  base `listing-00-baseline.json`.

## Execuções registradas

Todas no worktree `lead-iota`, em 2026-10-13.

**Suíte** (padrão, sem `docker`, `paid` nem `dumps`):
- No candidato à auditoria, com `tests/test_eval_h2_manifest.py`: `uv run pytest -q` → `1411 passed, 57 deselected,
  3 xfailed, 3 warnings in 190.93s (0:03:10)`.
- Depois do commit da simulação, antes dos testes do manifesto: `1409 passed, 57 deselected, 3 xfailed, 3 warnings
  in 190.05s (0:03:10)`.
- Base da fase (`study-c` @ `038fddb`): `1174 passed, 49 deselected, 3 xfailed, 3 warnings in 130.38s`.

**Testes avulsos:**
- `uv run pytest -q -m dumps tests/test_campaign_pilot_h2.py` → `8 passed in 7.65s`.
- `uv run pytest -q tests/test_h2_frozen_core.py tests/test_h2_offline.py tests/test_eval_confirmatory.py
  tests/test_guards.py tests/test_isolation_hook.py` → `45 passed in 4.00s`.
- `uv run pytest -q tests/test_eval_h2_refs.py tests/test_eval_h2_sim.py` → `71 passed in 22.52s`.

**Invariantes do núcleo** (listas de caminhos de `repro/h2_frozen_core.json`):
- `git diff 720f60675eb21366b82c36716ff69ea523dbf357 -- <255 arquivos do núcleo>`: 0 linhas.
- `git diff 038fddbbda251950e931de7161fb76ea71150105 -- <14 arquivos da coleta>`: 0 linhas.

**Guarda do Estudo B** (`uv run python -m habench.runner.campaign guard --data-dir /home/vinicius/hab-data/h2
--label <rótulo>`): `01-pre-smoke`, `02-post-smoke`, `03-post-cal`, `04-post-dev`, `05-post-sim` e, depois da
auditoria, `06-post-audit`, `07-final` e `08-post-replay` dão todas `"identical": true` e `"diffs": []`.

**Selagem.** Sob `/home/vinicius/hab-data/h2/{truth,runs,views}` só existem `cal/` e `dev/`, e nenhum caminho contém
`test`.

**Conferências em lote do §15:**

| lote | MV@L2 ≡ M@L2 | parte de M em MV@L3 | política offline | política por unidade | vazamentos | erros / ausentes |
|---|---|---|---|---|---|---|
| `h2-smoke-cal` | 131 / 0 | 3.855 / 0 | 3.855 / 0 | — | 0 | 0 / 0 |
| `h2-cal-v1` | 809 / 0 | 18.453 / 0 | 18.453 / 0 | iguais (MV1–3, 51 unidades) | 0 | 0 / 0 |
| `h2-dev-v1` | 2.094 / 0 | 76.002 / 0 | 76.002 / 0 | iguais (MV3, 124 unidades) | 0 | 0 / 0 |

A primeira análise de dev falhou na conferência da política offline nas células k = 0. O defeito era da conferência,
não de MV; foi corrigido e testado (`2efd092`, `resultados_h2_devcal.md` §1).

**Reprodução:**
- Smoke reconstruído do zero com a mesma chave: verdade 1.318/1.318 e saídas 655/655 idênticas, sem os tempos
  (`/home/vinicius/hab-data/h2/reproduction.json`).
- Estados das 6 referências e sensibilidade a novo sorteio, refeitos com o código final: byte a byte idênticos.
- A calibração refeita offline com o sorteio do lote reproduz `repro/calibration_h2.json` (12.654 linhas, 0
  divergências).

## Depois da auditoria

**Auditoria independente** (U4). Um Opus headless separado auditou o candidato `ebb94e0` no worktree `audit-iota`:
`docs/auditorias/h2_iota.md`, US$ 10,34, 152 turnos, 40 min. O veredito é **candidato com correções**, com
0 bloqueantes, 0 importantes e 6 menores. A resposta, achado a achado, está em `docs/auditorias/h2_iota_resposta.md`.
- O relatório veio do branch do auditor (`00ba5d7`) por `git checkout audit-iota -- docs/auditorias/h2_iota.md`,
  sem merge.
- Guarda do Estudo B depois da auditoria: `06-post-audit` dá `"identical": true` e `"diffs": []`.

**Correções:**
- **Código** (A-2, A-5):
  - `campaign/realizations.py` sem o import do runner de coleta;
  - `eval/h2_manifest.py` com digests por árvore.
- **Testes:** três novos, dois em `test_h2_offline.py` e um em `test_eval_h2_manifest.py`.
  - Um mutante com o import do runner reposto faz 2 testes falharem.
  - O arquivo voltou byte a byte.
- **Documentos** (A-1, A-3, A-4, A-6): D-H2.22–24 e a errata da base no spec, marcadas como acréscimos depois da
  auditoria; §6.2 do pré-registro; §10 da simulação.
- **Simulação com os nulos literais do §14.3** (A-1, opcional): `repro/analysis/h2_precision_sim_literal.json`.
  - Mesma classificação (**exploratória**, com (A)).
  - Erro tipo I com (A) de 0,091 a 0,256.
  - Fora dos nulos, a saída é idêntica à decisória.

**Execuções** (no worktree `lead-iota`, com as correções):
- **Suíte:** `uv run pytest -q` → `1414 passed, 57 deselected, 3 xfailed, 3 warnings in 186.55s (0:03:06)`.
- **Avulsos:**
  - `uv run pytest -q -m dumps tests/test_campaign_pilot_h2.py` → `8 passed in 6.65s`;
  - `uv run pytest -q tests/test_h2_frozen_core.py tests/test_h2_offline.py tests/test_eval_confirmatory.py
    tests/test_guards.py tests/test_isolation_hook.py tests/test_eval_h2_manifest.py` → `50 passed in 3.94s`.
- **Invariantes:**
  - `git diff 720f606 -- <255 arquivos do núcleo>`: 0 linhas;
  - `git diff 038fddb -- <14 arquivos da coleta>`: 0 linhas.
- **Simulação literal:** 86.000 réplicas, saída de status 0, 29 min 59 s.
- **Replay com o código final** (`d342778`), já que os replays anteriores rodaram antes da mudança em
  `realizations.py`.
  - Comando: `uv run python -m habench.runner.campaign run --data-dir /tmp/iota_replay --partition cal --batch
    h2-cal-v1 --preset cal --groups g0c9de27d6a59,g44d39c6e5e7b --keep-views`, com a chave H2.
  - Resultado: 8 unidades, 75 contrastes, 375 execuções e 0 vazamentos.
  - Comparado arquivo a arquivo com as listagens do manifesto: verdade 758/758 e execuções 375/375 idênticas.
  - Guarda `08-post-replay`: idêntica à base.
