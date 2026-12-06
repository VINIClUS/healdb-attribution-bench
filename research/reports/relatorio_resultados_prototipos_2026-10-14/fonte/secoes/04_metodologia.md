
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
| dev | {{d4_dev_g}} | {{d4_dev_m}} | desenvolvimento; H2 em dev |
| cal | {{d4_cal_g}} | {{d4_cal_m}} | calibração (`cal-v1`, θ de H2) |
| test (selado) | {{d4_test_g}} | {{d4_test_m}} | teste confirmatório do B, não executado; amostra de 150 grupos do `ctest-01` |
| reserva | {{d4_res_g}} | {{d4_res_m}} | não usada |
| **total** | {{d4_tot_g}} | {{d4_tot_m}} | |

- **Uso das partições.** Calibração, adequação do universo e cotas usam só dev e cal.
- **Exposição prévia.** O planejamento olhou agregados do corpus inteiro (D2). Os números do Estudo A sobre o "corpus inteiro" são descritivos por isso.

### 4.3 Unidades, consultas e métricas

**Unidade de inferência.**
- Nos estudos B e H2, a unidade é o grupo documental; no C, o texto.
- Repetições do mesmo texto, contrastes do mesmo grupo e chamadas do mesmo bloco **não são observações independentes**.
- Por isso, os ICs reamostram grupos (B, H2) ou textos (C), com B = 2.000 e `PCG64(20260930)`.
- Proporção sem evento recebe só um limite superior, e cada estudo usa o seu:
  - no C e nos controles de H2, CP com α = 0,025, ou 1 − 0,025^(1/n), que dá 0,0243 para n = 150;
  - no Estudo A, CP unilateral de 95% ("{{a_cp_nota}}");
  - no piloto do C, a regra dos três, 3/n (`{{p_regra3}}` em `analise_piloto.py`);
  - no B, o protocolo v1.0 manda relatar o CP por grupo ("{{pv10_cp}}"), mas as saídas do `cal-v1` não o trazem, e este relatório não o calcula.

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
| região | `us-west-2` com perfis geográficos dos EUA no piloto e no `ctest-01` (`run.json`: `region` = {{c_run_reg}}); a região que atendeu cada tradução não é informada pelo serviço. O `smoke-02` rodou em `us-east-2`, só com ACM | C |
| condições do C | ACM isolado sobre o texto submetido da V2; tradução isolada; pipeline completo, com o ACM sobre "What this medication is indicated for:\n" + tradução + "\n\n", cortado em 10.000 caracteres | C |
| repetições do C | 5 realizações por texto e perfil (3 referências e 2 avaliações), em 5 blocos separados por ≥ 3.600 s | `ctest-01` |
| datas | Estudo A e `cal-v1`: 2026-09-30 a 10-01; `pilot-01`: 2026-10-12 a 10-13; H2: 2026-10-13 a 10-14; `ctest-01`: 2026-10-14 | — |

### 4.5 Falhas, exclusões e dados ausentes

- **Regra geral.** Falha ou ausência de execução nunca é lida como ausência de associação (protocolo v1.0 §8.3). Saída ausente também não é saída estável.
- **`cal-v1`.** Das {{b_sum.rows}} linhas, {{b_sum.status.scored}} foram pontuadas e {{b_sum.status.sem_verdade}} ficaram `sem_verdade`, fora dos denominadores.
- **H2.**
  - Em dev, {{h2_dev_counts.units_formed}} das {{h2_dev_counts.units}} unidades se formaram; em cal, {{h2_cal_counts.units_formed}} de {{h2_cal_counts.units}}. "{{h2_unid_def}}" São 4 por grupo.
  - Na condição pipeline de dev, {{h2_u125}} unidades se formaram, e a análise primária usa {{h2_A.test.units}}: uma unidade de `open_weights` se formou sem contrastes, porque todas as famílias foram descartadas (`fechamento_h2.md`, linhas 153–155).
  - Houve 0 execuções com erro e 0 unidades excluídas por falha.
  - {{h2_dev.excluded_misto}} consultas "mistas" ficaram fora da comparação primária em dev.
- **C.**
  - No `ctest-01`, uma tradução terminou em falha e o pipeline que dependia dela não foi executado.
  - Por isso um texto do perfil `commercial_t0` ficou com 4 realizações, e algumas estatísticas desse perfil têm denominador 149 (§5.6).
  - No piloto houve {{p_falhas}} falhas e {{p_naoexec}} pipelines não executados.
- **Estados distintos** usados neste relatório:
  - **não executado:** previsto e não rodado;
  - **não medido:** a métrica não existe na saída;
  - **não localizado:** a fonte não foi achada;
  - **não aplicável;**
  - **zero:** medido, e o resultado foi 0.
