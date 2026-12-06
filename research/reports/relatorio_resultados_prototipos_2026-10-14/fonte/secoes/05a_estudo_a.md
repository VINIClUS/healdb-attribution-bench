
## 5. Resultados por estudo

Cada subseção segue a mesma estrutura: pergunta; configuração e evidência; resultados quantitativos; interpretação; limitações; conclusão restrita.

### 5.1 Estudo A — reconstrução histórica (concluído; exploratório e descritivo)

**Pergunta.**
- As tabelas publicadas do HealDB podem ser rederivadas exatamente a partir das respostas armazenadas do ACM?
- O que varia entre respostas do ACM para o mesmo texto, entre traduções do mesmo texto em português e entre as versões V1 e V2?

**Configuração e evidência.**
- **Insumos:** dumps do REDU, com md5 conferido ("{{a_md5}}"), e 7.447 respostas por versão.
- **Código:** `src/habench/pipeline/` e `src/habench/historical/` em `<main>`.
- **Resultados:** `docs/estudo_a/resultados_estudo_a.json`, `texto_v1.json`, `repro/replay_manifest.json` e o relatório técnico `docs/estudo_a/relatorio_estudo_a.md`, todos em `<main>` @ `44b30ed`.
- **Classificação:** exploratório e descritivo.

**Resultados quantitativos.**

*Rederivação pelo núcleo.* Comparação com os dumps, em todas as colunas:

| versão | tabela | linhas | resultado |
|---|---|---|---|
| V1 | `entity` | {{a_ent_v1}} | igual, inclusive na ordem da chave primária |
| V1 | `trait` | {{a_trait_v1}} | igual |
| V1 | `hd_medication_disease` | {{a_md_v1}} | igual, com os ids |
| V1 | `hd_medication_disease_extend` | {{a_ext_v1}} | igual, mas a **regra foi inferida** |
| V2 | `entity_icd` | {{a_icd_v2}} | igual |
| V2 | `entity_trait` | {{a_trait_v2}} | igual |
| V2 | `cutoff_audit` | {{a_cut_v2}} | igual, sem `dt_created` |
| V2 | `hd_medication_disease` | {{a_md_v2}} | igual |

*Replay SQL do commit `405a10c` do HealDB* (MySQL {{a_replay_mysql}}, em Docker, 2026-09-30):
- A primeira execução falhou em silêncio: {{a_fk}} linhas com erro de chave estrangeira, código de saída 0 e nenhuma linha gravada. A correção está registrada como "{{a_fix}}".
- A segunda execução reproduziu `entity` ({{a_replay.tables.entity.n_replay}} linhas), `trait` ({{a_replay.tables.trait.n_replay}}) e `md` ({{a_replay.tables.md.n_replay}}) com ordem igual.
- A única exceção é um valor de `vl_score`, que difere em 1 ULP e está explicado na lista de exceções do manifesto.

*Validação cruzada do núcleo contra o SQL histórico, em 100 configurações sobre dev:*
- Pela comparação estrita (ids, ordem e todas as colunas), "{{a_xval_estrita}}".
- Pela chave natural, "{{a_xval_natural}}" concordam.
- A diferença vem da ordem de leitura sem `ORDER BY`, que afeta ids e desempates do nome do traço principal.

*Texto submetido na V1.* A reconstrução `(P + s + "\n\n" + H + s)[:10000]` confere com os trechos posicionados:
- {{a_txt.spans_ok}} de {{a_txt.spans}} trechos, em {{a_txt.responses_all_spans_ok}} respostas;
- mas cobre só {{a_txt.frac_covered!p2}} dos caracteres.

O estado da afirmação é `inferido_compativel`, não `rederivado_verificado`.

*Repetibilidade do ACM.* A comparação é feita no nível 2 (conteúdo da extração), entre medicamentos com o mesmo texto submetido:

| execução | versão do ACM | grupos com repetição | medicamentos | pares | pares diferentes | grupos diferentes | limite superior (CP unilateral de 95%) da fração de grupos diferentes |
|---|---|---|---|---|---|---|---|
| V1 | 3.0.0.20231001 | {{a_rep.v1.overall.n_texts_with_repeats}} | {{a_rep.v1.overall.n_meds_in_groups}} | {{a_rep.v1.overall.n_pairs}} | {{a_rep.v1.overall.n_pairs_differing}} | {{a_rep.v1.overall.n_groups_differing}} | {{a_rep.v1.overall.upper95_differing_group_fraction!f4}} |
| V2 | 3.2.0.20251001 | {{a_rep.v2.overall.n_texts_with_repeats}} | {{a_rep.v2.overall.n_meds_in_groups}} | {{a_rep.v2.overall.n_pairs}} | {{a_rep.v2.overall.n_pairs_differing}} | {{a_rep.v2.overall.n_groups_differing}} | {{a_rep.v2.overall.upper95_differing_group_fraction!f4}} |
| 2024 (`g0327`) | 2.7.0.20231001 | {{a_rep.g0327.overall.n_texts_with_repeats}} | {{a_rep.g0327.overall.n_meds_in_groups}} | {{a_rep.g0327.overall.n_pairs}} | {{a_rep.g0327.overall.n_pairs_differing}} | {{a_rep.g0327.overall.n_groups_differing}} | {{a_rep.g0327.overall.upper95_differing_group_fraction!f4}} |

Em 2024, "{{a_attr}}". Entidades, conceitos, escores e traços são iguais.

*Variação da tradução histórica* (corpus inteiro, por texto em português normalizado; descritivo, D2):
- {{a_tr.n_groups_with_repeats}} grupos com repetição ({{a_tr.n_meds_in_groups}} medicamentos);
- {{a_tr.n_groups_with_distinct_english}} grupos com mais de uma tradução em inglês;
- {{a_tr.n_english_variant_pairs}} pares de variantes;
- distância de edição: mediana de {{a_tr.distance_absolute.median!i}}, p90 de {{a_tr.distance_absolute.p90!i}} e máximo de {{a_tr.distance_absolute.max!i}} caracteres;
- distância normalizada: mediana de {{a_tr.distance_normalized.median!f4}} e p90 de {{a_tr.distance_normalized.p90!f4}}.

*Contraste V1→V2 de pós-processamento* (dev + cal, {{a_c.n_medications}} medicamentos):
- {{a_c.n_keys_v1}} chaves de associação na V1 e {{a_c.n_keys_v2}} na V2;
- {{a_c.appear}} aparecem e {{a_c.disappear}} desaparecem;
- histograma de forma (famílias de tabela-verdade com 1, 2, 3 ou 4 conjuntos mínimos suficientes): 1 → {{a_c.shape_histogram.1}}, 2 → {{a_c.shape_histogram.2}}, 3 → {{a_c.shape_histogram.3}}, 4 → {{a_c.shape_histogram.4}};
- {{a_c.non_monotone}} mudanças não monotônicas;
- {{a_c.distinct_truth_tables_changed}} tabelas-verdade distintas entre as que mudam.
- Participação de cada fator em algum conjunto mínimo:
  - `sel` {{a_c.participation.sel}};
  - `occ` {{a_c.participation.occ}};
  - `trait` {{a_c.participation.trait}};
  - `icd_thr` {{a_c.participation.icd_thr}};
  - `ent_thr` {{a_c.participation.ent_thr}};
  - `map` {{a_c.participation.map}}.
- No corpus inteiro, só como descrição (D2): {{a_cf.n_keys_v1}} chaves V1, {{a_cf.appear}} que aparecem e {{a_cf.disappear}} que desaparecem.

**Interpretação.**
- **Rederivação.** O núcleo reproduz as tabelas publicadas a partir das respostas armazenadas. Nos dados observados, isso sustenta a premissa das vistas rederiváveis (L2-R): a derivação é função das respostas armazenadas.
- **Repetibilidade do ACM.**
  - Nas amostras V1 e V2, não houve variação no nível 2.
  - Na execução de 2024 houve variação, mas só numa parte da resposta que o pós-processamento ignora. Logo, a variação foi real no nível 2 e sem efeito no nível 3.
- **Tradução.** Já variava historicamente; a mediana da distância normalizada é de {{a_tr.distance_normalized.median!p1}}.

**Limitações.**
- A regra de `extend` e o texto submetido na V1 são inferidos.
- A repetibilidade vem de medicamentos distintos com texto igual, não de reexecuções controladas.
- Não ter havido variação em {{a_rep.v1.overall.n_pairs}} pares não implica variação nula na população: o limite superior é {{a_rep.v1.overall.upper95_differing_group_fraction!f4}} para a fração de grupos.
- Igualdade com o dump não mostra que o pipeline histórico estivesse certo.
- O replay mostra reprodutibilidade num ambiente reconstruído, não no ambiente original.

**Conclusão restrita.**
- Com as respostas armazenadas, as tabelas V1 e V2 são reproduzíveis exatamente pelo núcleo e, para `entity`, `trait` e `md` da V1, pelo código histórico.
- Nas amostras observadas, o ACM não variou no conteúdo da extração em V1 nem em V2.
- Não há afirmação aqui sobre determinismo do serviço nem sobre correção das associações.
