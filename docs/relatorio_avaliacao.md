# Relatório de avaliação — Protocolo HealDB v0.2 (análise, implementação e avaliação)

**Estado:** versão de 2026-10-01, depois do congelamento P4 (tag local `freeze-v1.0`), com a consolidação de 2026-10-14 no §13. Nesse dia, o teste do Estudo B foi aberto e não foi executado. A campanha de teste do Estudo C foi coletada e analisada.

**Escopo autorizado pelo usuário em 2026-09-30:**
- repositório novo e local;
- chamadas pagas só para o smoke e o piloto §9.2, com teto de US$30;
- teste selado até o pré-registro;
- sem push.

**Regra deste relatório:** todo número vem de código versionado deste repositório ou de arquivos de `docs/`/`repro/` com o comando que os gera. Os resultados em dev/cal são **exploratórios**: não são evidência confirmatória das hipóteses.

## 1. Resumo

- **Análise.**
  - Nenhuma das 38 citações do protocolo contradiz a fonte.
  - Duas citam a seção errada (C08, C09), uma não é sustentada pela fonte citada (C23), e E1–E4 não puderam ser verificadas sem acesso externo.
  - Foram 21 checagens de consistência interna e 30 lacunas operacionais, resolvidas no SPEC (R01–R30). Há 12 emendas propostas para a versão confirmatória (`docs/analise/00_analise_protocolo.md`).
- **Implementação.** O pacote `habench` cobre:
  - camada de dados;
  - núcleo pós-ACM parametrizado (V1 e V2 exatos);
  - oráculo de famílias mínimas e identificação sobre universo declarado;
  - cenários N/F/M/O/X/I;
  - vistas L1/L2-R/L2-M/N1/N2 com ablações e isolamento;
  - ambiente `Env` com broker e orçamento;
  - métodos B0–B3, BugDoc, M;
  - runner, pontuação, métricas e estatística;
  - harness da campanha com ledger;
  - kit de anotação.

  São 1.054 testes padrão verdes no código congelado. Os 3 `xfail` estritos registram achados de fidelidade do BugDoc. Os 49 testes `dumps` de fidelidade também estão verdes.
- **Estudo A.** O núcleo rederiva V1 e V2 sem diferenças. O replay SQL do código `405a10c` reproduz `entity`, `trait` e md, com o 1 ULP já descrito em F1. A validação cruzada SQL concorda em 100/100 configurações híbridas.
- **Estudo B (cal, exploratório).** O `cal-v1` cobre os 200 grupos de cal: 4.254 contrastes, 0 erros. M coincide com o oráculo em 346.971 de 346.971 consultas (L2-M × R-A, b = 64). Com replay e b = 16, M cobre 0,864 com risco comprometido 0, contra 0,810 do B3 (risco 0,177) e 0,668 do BugDoc (risco 0,332). Nenhum método atribui mudança no controle nulo. H1a é identidade por construção; em H1b, a razão conjunta é 0,468. Nada disso é evidência confirmatória.
- **Estudo C.** Smoke do ACM executado (`smoke-02`). O piloto continua bloqueado pelas cotas do Bedrock.
  - Smoke: 100/100 ok. As 5 repetições de cada texto têm corpo HTTP idêntico.
  - Contra a V2 armazenada, 0 de 20 respostas iguais. O modelo mudou de 3.2.0 para 3.3.0, e as entidades diferem em 8 de 20 textos e os códigos principais em 4 de 20.
  - Até 2026-10-01 a conta AWS recusou todas as chamadas (D6): o Comprehend Medical exigia assinatura, e o Bedrock aplicava uma cota diária efetivamente zero.
  - Nas sondas de 2026-10-01, depois da liberação informada pelo usuário, o Comprehend Medical respondeu em us-east-2 (`probe-03`) e em us-east-1 (`probe-04`). O Bedrock recusou o Nova Lite on-demand nas duas regiões por "Too many tokens per day", já na primeira chamada.
  - A troca para us-east-1 é um desvio (`repro/campaign_plan_us_east_1.yaml`). Nele o Llama 3.3 70B roda pelo perfil geográfico `us.`.
  - O harness está pronto e validado em simulação.
  - O ledger soma US$0,995874, dos quais US$0,4895 são de chamadas atendidas. O resto são recusas contabilizadas pelo pior caso.
- **Congelamento P4.** Feito, com a tag local `freeze-v1.0`. Antes da tag, foram conferidos o código, os parâmetros e a lista selada contra o manifesto, e uma reexecução de 108 contrastes de cal com o código congelado reproduziu o `cal-v1` (§10). O teste continua selado até o pré-registro (`docs/freeze_record.md`).

## 2. Como foi feito

- **Orquestração** ("Opus gerencia Sonnet").
  - A sessão principal (Opus) coordena gates, merges, chamadas pagas, Docker e decisões. As decisões estão em `docs/decisoes.md`.
  - Leads Opus rodam em sessões headless, cada um na sua worktree e branch. Delegam a subagentes Sonnet (`hab-worker`) e escrevem pessoalmente as partes críticas.
    - Ondas 1–2:
      - α: dados, núcleo e Estudo A;
      - β: análise, SPEC, oráculo e estatística;
      - γ: cenários, vistas, isolamento, ambiente, métodos e runner;
      - δ: proveniência, campanha e kit Q3.
    - Pré-congelamento:
      - ε: protocolo confirmatório;
      - ζ: orçamento determinístico de U e `K = ∅`;
      - η: portão de abertura e caminho de teste;
      - θ: avaliação confirmatória.
  - Duas auditorias Opus independentes:
    - **GATE 2** (`docs/auditorias/gate2_spec.md`): 3 achados bloqueantes, todos corrigidos no SPEC v0.2;
    - **final** (`docs/auditorias/final.md`, branch `audit-final`): veredito "congelar com correções" (§9).
- **Gates.**
  - **GATE 1:** V1 exato antes de qualquer cenário, oráculo ou método.
  - **GATE 2:** SPEC aprovado (v0.2, depois v0.2.1) antes de identificação, M e pontuação.
  - **P4:** congelamento só depois da auditoria final e da calibração em cal (§10).
- **Desvios e decisões:** `docs/deviations.md` (D1–D8) e `docs/decisoes.md`.

## 3. Análise do protocolo

`docs/analise/00_analise_protocolo.md`: citações, consistência, lacunas R01–R30, achados empíricos E01–E17 (re-derivados depois), ameaças à validade e emendas.

Pontos com efeito no desenho:
- **H1a é operacional.** No núcleo determinístico, com replay válido, a diferença de cobertura entre L2-R e L2-M é zero por construção. O SPEC usa `b = 16` como orçamento primário e relata "identidade por construção" quando a variância é nula (D7.9).
- **H2 não é testável historicamente.** Não há variabilidade do ACM sob texto fixo dentro das execuções observadas (Estudo A §4). Ela depende da campanha, que não pôde rodar.
- **`map` é um fator nulo natural** no espaço CID-10/OMS (Estudo A §6).
- **O SPEC fixa o que o protocolo deixava aberto:**
  - unidade de orçamento;
  - referência de identificação por vista;
  - pontuação de `alternativas`;
  - lastro de `explicacao_verificada`;
  - Holm com p = 1 para H2 não executada (D7.3);
  - risco "comprometido" para a calibração (D7.8).

## 4. Implementação

| componente | onde | verificação |
|---|---|---|
| Dados, snapshots e splits | `src/habench/data/`, `repro/split_manifest.csv` | dev 461 grupos (1.082 med.), cal 200 (286), teste 600 (822, selado), reserva 3.826 (5.257) |
| Núcleo V1/V2 | `src/habench/pipeline/` | `-m dumps`: V1 `entity` 274.010, `trait` 469.957, md 43.194 e `extend` 44.233 (regra inferida); V2 `entity_icd` 375.595, `entity_trait` 107.543, `cutoff_audit` 75.119, md 27.861; tudo exato |
| Oráculo e identificação | `src/habench/oracle/` | DP × O(3^n) × BFS e núcleo × força bruta, com hypothesis e sem discrepâncias (A19) |
| Cenários, vistas e isolamento | `src/habench/{scenarios,views}/` | cadeia byte a byte L1 ⊂ L2-R ⊂ L2-M; audit hook; varredura de vazamento |
| Ambiente e métodos | `src/habench/{env,methods}/` | M = oráculo (L2-M × R-A, b = 64) em contrastes de brinquedo e nas 346.971 consultas do `cal-v1` |
| Pontuação e estatística | `src/habench/eval/` | toda célula estado × verdade testada; bootstrap, NI, Holm e limites exatos conferidos com scipy |
| Campanha e proveniência | `src/habench/{campaign,prov}/` | dry-run por padrão; ledger com reserva de pior caso; sem rede nos testes |
| Kit Q3 | `src/habench/annotation/`, `repro/annotation_guide.md` | dados sintéticos; sem anotação humana nesta fase |

## 5. Estudo A — reconstrução histórica

Relatório completo: `docs/estudo_a/relatorio_estudo_a.md`. Estados das afirmações: `repro/claims_study_a.yaml`.

- **Replay SQL de `405a10c`.** Iguala `entity`, `trait` e md, inclusive ids e ordem. Sobra 1 ULP em `entity` (med 560, C49.9), já descrito em F1.
  - A primeira execução falhou em silêncio: o carregamento parcial quebrou a integridade referencial, e o código histórico só imprime o erro. Ficou registrado como achado de ambiente.
- **Validação cruzada.** 100 configurações híbridas sobre os medicamentos dev concordam por (medicamento, código) com o `link` histórico patchado.
- **Repetibilidade do ACM dentro de uma execução** (nível 2):
  - V1: 0 de 197 grupos diferem, limite 95% de 1,51%;
  - V2: 0 de 319, limite 0,93%;
  - 2024: 15 de 193 grupos diferem só na ordem de `Attributes`.
- **Tradução.** 471 dos 516 grupos de português idêntico têm mais de uma tradução inglesa.
- **Contraste V1 → V2 do pós-processamento** (dev+cal, mesmas respostas V1):
  - 6.862 associações aparecem e 6.503 somem;
  - famílias com 1 a 4 conjuntos mínimos: 8.699 / 3.676 / 946 / 44;
  - 1.302 não monótonas.

## 6. Estudo B — benchmark controlado (cal, exploratório)

**Lote `cal-v1`** (`repro/analysis/cal_cal-v1/`, pontuado uma vez, depois de fechado).
- Cobre a partição cal inteira: 200 grupos e 4.254 contrastes. Foram 312.783 células executadas e 93.060 equivalentes, com 0 erros de execução, em cerca de 10 h com 8 processos.
- Código `90de134`, anterior ao γ4. Uma amostra reexecutada com o código congelado reproduz o lote (§10).
- O orçamento de U foi por relógio (2 s). Por isso os números ligados à identificação sobre U são exploratórios, e a linha `K = ∅` não existe neste lote (§11).
- Nenhum resultado de dev entra nesta fase (§11).

**Aceitação de M** (L2-M × R-A, b = 64; T13/T21): 346.971 consultas, 0 divergências do oráculo.

**Métodos em L2 × R-A, b = 16.** Valores sobre todas as famílias e origens: 17.695 consultas elegíveis em 189 grupos, com IC bootstrap de 95% por grupo. L2-R dá os mesmos números que L2-M nessas células.

| método | cobertura sustentada | cobertura bruta | risco comprometido | avaliações por contraste |
|---|---|---|---|---|
| M (`m`) | 0,864 (0,850–0,878) | 0,864 | 0 (0 de 15.297) | 3,53 |
| B3 | 0,810 (0,798–0,822) | 0,984 | 0,177 (0,165–0,188) | 3,45 |
| BugDoc | 0,668 (0,656–0,680) | 0,999 | 0,332 (0,319–0,343) | 1,24 |
| B2 | 0 | 0,970 | 1 | 0 |
| B1 | 0 | 0,959 | 1 | 0 |
| B0 | 0 | 0 | – | 0 |

- **B1 e B2** respondem quase tudo, mas sem lastro verificável. Por isso toda resposta categórica deles conta como risco (S§9).
- **Por origem.** M cobre 0,922 das consultas reais e 0,691 das semissintéticas, sempre com risco 0. O B3 cai de 0,914 (risco 0,078) para 0,497 (risco 0,483), e o BugDoc de 0,873 (risco 0,125) para 0,045 (risco 0,955). As edições semissintéticas criam as não monotonicidades e interações que separam os métodos.
- **Controle nulo (família N).** Nenhum método atribuiu mudança em nenhum dos 192 grupos.
- **Abstenções de M** (L2-M × R-A, b = 16). Foram 2.398, todas por orçamento: 1.348 desnecessárias pela necessidade de S§9.3 e 1.050 apropriadas. As desnecessárias vêm das regras dummy de M (D8.6).
- **O BugDoc nos contrastes com patch** usou a ordem antiga dos handles (D8.7).

**Sem replay (R-C), b = 16.**
- M estrito cobre 0,169 em L2-M e 0,188 em L2-R, com risco 0. M leniente cobre 0,769 e 0,714, com risco 0,008 e 0,062.
- Em L1 × R-C, M estrito se abstém de tudo. O leniente responde 0,685 das consultas, e todas essas respostas contam como risco comprometido.

**Estimandos** (exploratórios, `m`, b = 16; `estimands.csv` e `primary.csv`).
- **H1a.** Δ ≡ 0 em 12.306 pares de 187 grupos, ou seja, identidade por construção, e p = 1 (DP-8). O mesmo vale em b = 32 e b = 64.
- **H1b conjunto.** Razão 0,468 (IC 0,458–0,476), com a guarda de risco satisfeita (Δ de risco 0) e |Q_ind| de 458 com o código e 1.959 sem.
  - Estrato `divergencia`: 0,950 (IC 0,933–0,966).
  - Estrato `perda_de_replay`: identidade por construção.
  - Com `indeterminado` contado como não coberto: 0,481.
- **`K = ∅`:** indisponível neste lote, com 286.719 linhas identificadas sobre U sem o gêmeo.
- **H2:** p = 1.
- **Holm a 0,025:** H1b seria rejeitada, e H1a e H2 não. Isso é exploratório: em cal, os dados só informam as entradas congeladas.

**Calibração** (S§13.5; `repro/calibration.json`). O valor congelado é `m`. Na região de H1a, com 48.890 consultas em 187 grupos, `m` e `m_lenient` têm a mesma cobertura (0,889, IC 0,872–0,907) e risco comprometido 0. O botão só atua sem replay (acima), e o empate fica com o estrito.

**Simulação de precisão** (S§13.6; `repro/analysis/precision_sim.json`).
- `smallest_n` = 100, com poder 0,906, e `expected_test_n` = 561: H1a fica confirmatória.
- A correlação intragrupo é indefinida em cal, porque Δ ≡ 0, e a estimativa principal usa zero. Com ICC fixa de 0,05 ou 0,2, o poder com 600 grupos fica em 0,715 e 0,26, abaixo do alvo.
- O modo segue a regra pré-declarada (protocolo §6.2). Sob identidade por construção, H1a entra no Holm com p = 1 de qualquer forma.

## 7. Estudo C — campanha prospectiva

- **Situação.** O piloto continua bloqueado pela conta AWS (D6; `docs/campanha/execucoes.md`). O smoke do ACM rodou em 2026-10-01 (`smoke-02`, plano congelado):
  - 100/100 ok, US$0,4875;
  - repetibilidade na execução: corpo HTTP idêntico nas 5 repetições dos 20 textos;
  - contra a V2 armazenada: 0/20 respostas iguais no nível 2, `ModelVersion` de 3.2.0.20251001 para 3.3.0.20251001, entidades iguais em 12/20 textos e códigos principais iguais em 16/20;
  - chamar o serviço de novo não reproduz a V2, o que é exploratório e pesa a favor de guardar a resposta original.
  - Em 2026-10-01 o Comprehend Medical passou a responder: 1 chamada ok, `ModelVersion` 3.3.0.20251001.
  - O Bedrock continua recusando o Nova Lite on-demand pela cota diária de tokens, com o perfil AWS default: em us-east-2 (`probe-03`) e em us-east-1 (`probe-04`).
  - O padrão é o mesmo nas duas regiões e começa na primeira chamada. Isso indica uma restrição da conta.
  - O desvio para us-east-1, com o Llama pelo perfil geográfico `us.`, está em `docs/campanha/execucoes.md`. Foi superado pela volta a us-east-2.
  - O Service Quotas mostra o motivo: todas as cotas de inferência do Nova Lite e do Llama 3.3 70B estão aplicadas em 0, on-demand, entre regiões e globais, embora os padrões da AWS sejam positivos.
  - As cotas de requisições por minuto e a diária do Nova Lite não aceitam pedido pelo Service Quotas; só o suporte da AWS pode aumentá-las.
  - Pronto para rodar em us-east-2: o plano congelado, se a AWS liberar as cotas on-demand, e `repro/campaign_plan_us_east_2_geo.yaml`, com os três perfis pela rota geográfica `us.`, se liberar só as cotas entre regiões.
  - Pela instrução do usuário, a sessão parou na sonda: nenhum canário, smoke ou piloto.
  - Os preços do plano foram reconferidos na Price List pública da AWS e batem.
- **Infraestrutura pronta e testada sem rede:**
  - agendas semeadas: smoke de 20 × 5 e piloto de 60 textos × 3 perfis × 10;
  - papéis 6 + 4 e blocos temporais;
  - runner retomável com uma reserva por tentativa;
  - comparação nos níveis 1 e 2;
  - proveniência PROV-DM.
- **Estimativa do piloto:**
  - ACM isolado: US$2,72, exato;
  - pipeline completo: valor esperado de US$8,16 (proxy);
  - traduções: até US$3,46.
- **Para retomar** (ação do titular da conta): liberar a cota diária de tokens do Bedrock em us-east-2 para as chamadas on-demand dos modelos do plano.
  - Demanda do piloto: cerca de 0,6 M tokens no Nova Lite e 0,3 M no Llama 3.3 70B. Se a cota descontar `max_tokens` por requisição, cerca de 5,2 M e 2,6 M.
  - Depois: sonda, canário, smoke e piloto com os comandos e o watchdog de `docs/campanha/execucoes.md`.

## 8. Q3 — kit de anotação

O kit tem:
- guia (`repro/annotation_guide.md`);
- amostrador com probabilidades de inclusão (piloto de 20 em dev/cal, D7.6; 130 unidades de avaliação);
- planilhas cegas;
- concordância: percentual, kappa por categoria e alfa de Krippendorff;
- adjudicação.

Sem anotação humana nesta fase.

## 9. Auditorias e achados de fidelidade

**GATE 2:** "aprovar com correções" (3 bloqueantes, 13 importantes, 5 menores). Todas foram aplicadas no SPEC v0.2 (SPEC §16–17).

**Auditoria final** (`docs/auditorias/final.md`), com veredito "congelar com correções".
- **Conferido sem achado:**
  - o oráculo contra força bruta independente: 20.000 tabelas aleatórias e 2.611 consultas armazenadas, com 0 divergências;
  - a repontuação independente de 138.023 linhas, com 0 divergências;
  - a aceitação de M em dados reais: 2.026 + 1.553 consultas, com 0 divergências;
  - a selagem: nenhum grupo de teste em verdade, vistas, execuções ou análise;
  - o ledger: 111 reservas e 111 conciliações;
  - a varredura de segredos.
- **BugDoc:** o contraexemplo do Teorema 5 foi confirmado de forma independente.

Achados e resolução:

| achado | resolução |
|---|---|
| B1 — `pickle` no canal do broker executava código no processo pai | Canal em JSON. Regressão com o exploit da auditoria (γ4, `02b6d31`). |
| B2 — `os.open(dir_fd)` + `chdir` contornavam o hook | O hook nega `chdir`, caminhos relativos e `glob` com `dir_fd`. **Landlock** no processo do método, como defesa em profundidade (γ4, `28560aa`, `a448343`). |
| I1 — `scan_leaks` fora da produção | Toda vista real é varrida, e um acerto derruba o contraste (γ4, `250e6be`). Em 1.265 vistas reais: 0 acertos. |
| I2 — análise smoke5 obsoleta | Lotes finais pontuados só depois de fechados. Manifesto da análise com os hashes da verdade lida (I4). O smoke5 não entra no relatório (D8.4). |
| I3 — regras dummy de M ≠ referência | Teste diferencial: subconjunto correto, com 0 certificados indevidos (D8.6). |
| I4 — lacunas de reprodutibilidade | `repro/README.md`; manifesto da análise; hash de `hmac.key` no manifesto do congelamento. |
| I5 — `qid` sem chave | Ids de consulta com HMAC por vista. As saídas mantêm os `qid` do cenário (γ4, `c5e301a`). |
| m1, m5, m6 | Linha duplicada fundida; guarda de testes com DNS, UDP e `sendmsg`; handles com o id da vista. |
| m2 — equivalência L3 × R-B de dois saltos | O runner aponta direto para L2 × R-A, e a pontuação segue a cadeia nos lotes antigos. |
| m3, m4, m7 | Limitações declaradas (D8.2, D8.1, D8.3). |

**Achados da sessão principal e do lead ε antes do congelamento:**
- **Orçamento de U por relógio.** No `cal-v1` completo, 1.356 das 1.740 expansões calculadas (78%) foram cortadas por tempo; as outras 14.208 vieram do memo. Por isso o estado `ambiguo`/`indeterminado` das células de U dependia da carga da máquina. Ele passou a ser um orçamento de trabalho determinístico (DP-5, lead ζ). Os números de H1b de dev/cal continuam dependentes da carga e são exploratórios.
- **Caminho de teste inexistente.** O código não executava o confirmatório nem com o selo aberto. Entraram no código congelado (DP-2, DP-11, DP-12; leads η e θ):
  - geração com os níveis selados;
  - Holm;
  - id calibrado de M;
  - `K = ∅`;
  - portão de abertura.
- **X(i) dentro das regiões de H1a/H1b.** Contra D2, porque os filtros só excluíam X(iii). Foi corrigido em todas as regiões confirmatórias e na calibração.
- **Sensibilidade `K = ∅` com números de K.** Em lotes por relógio não há `ident_k0`, e a pontuação caía na entrada padrão, então a linha K0 de H1b repetiria K sob outro rótulo (pergunta do lead ζ).
  - A regra agora é por registro: célula identificada sobre U sem o gêmeo K0 torna a linha indisponível, com a contagem.
  - No teste, a pontuação recusa a verdade nesse caso, porque ela não foi construída com o orçamento congelado.
  - A primeira versão da regra também contava as células sem U (singletons, S§8.4) e teria esvaziado a linha em todo lote. A própria sessão principal achou o erro ao revisar a regra e corrigiu antes do congelamento. Em dados reais, um lote por trabalho tem zero faltas.
- **Parâmetros congelados fora do código.** O portão conferia só os caminhos de código. Ele passou a conferir também `calibration.json`, `precision_sim.json`, o catálogo de cenários, os splits e a chave HMAC contra o manifesto.
- **Ordem dos handles de patch (m6, D8.7).** O γ4 renomeou os handles, e com isso a ordem em que algumas vistas apresentam os fatores mudou. O BugDoc depende da ordem e seguiu outro caminho nesses contrastes. A checagem de equivalência passou a explicar cada diferença mecanicamente (§10).
- **Memória do runner.** O processo cresce com os contrastes processados: cerca de 3 GB por shard de 532 contrastes, com 24 GB de swap em uso no fim do `cal-v1`. O teste, com o triplo de grupos, roda em 24 shards, em ondas de 8 (protocolo §7.3). O resultado não depende dos shards.

## 10. Congelamento P4

Feito em 2026-10-01, na ordem do protocolo confirmatório (§1):
1. `cal-v1` completo e pontuado uma vez (§6).
2. **Equivalência formal.** Uma amostra pré-registrada de 108 contrastes de cal, reexecutada com o código congelado numa worktree e num `HAB_DATA_DIR` novos, reproduz o `cal-v1`.
   - As verdades são todas iguais.
   - Dos 10.689 registros, 20 diferem, todos do BugDoc em contrastes com patch e explicados pela ordem dos handles (D8.7).
   - O caminho `K = ∅` do código congelado roda sem nenhuma falta de gêmeo.
3. `CAL` = `m`, `PREC` = 100 e `N_H1A` = 561, com H1a confirmatória, escritos no protocolo (§6).
4. Texto final do protocolo comitado. B1 e B2 estão corrigidos, e os achados importantes estão corrigidos ou registrados (§9).
5. **Níveis de teste sorteados e selados fora do repositório.** Sobraram 35 candidatos depois de queimar os 16 valores citados nos documentos e os 4 de dev/cal. Os valores não foram lidos.
6. Manifesto `repro/freeze_manifest.json`, tag anotada local `freeze-v1.0` e `docs/freeze_record.md`.

**Hashes** (também na tag e em `docs/freeze_record.md`):
- `code_commit`: `720f606`;
- manifesto: `1c1b3228…`;
- lista selada: `6556c330…`.

**Verificações no código congelado:**
- suíte padrão: 1.054 passed, com os 3 `xfail` estritos;
- `-m dumps`: 49 passed;
- os caminhos congelados continuam limpos depois da suíte.

**Smoke das células só de teste.** As células B3 × N1/N2 × R-A/R-C (DP-6) não existem em dev/cal, então nem o `cal-v1` nem a equivalência as rodaram. O smoke usou o código congelado, um `HAB_DATA_DIR` descartável e um script externo que força `native_b3` na matriz, sem tocar no código congelado. Rodou em 10 contrastes cruzados de um grupo de cal:
- 40 execuções, 0 erros;
- 472 linhas pontuadas sem erro: só respostas corretas sustentadas e abstenções, e 8 linhas sem verdade;
- nenhuma linha sem o gêmeo `K = ∅`.

**Portão** (`uv run python -m habench.seal status`): `test: closed`, só por falta do registro de abertura. O código, os cinco parâmetros congelados, `hmac.key` e a lista selada conferem com o manifesto.

**Mudanças de código no próprio congelamento**, antes do `code_commit` (§9):
- regra de `K = ∅` por registro;
- portão conferindo parâmetros e `hmac.key`;
- checagem de equivalência mecânica e estrita;
- manifesto só com cal;
- teste em 24 shards.

## 11. Limitações

- **Estudo C sem dados** (D6). H2 fica sem evidência nesta fase e entra no Holm com p = 1.
- **Identificação relativa ao universo declarado U**, com simplificações declaradas e células não suportadas fora da verdade, contadas por motivo:
  - expansão sobre bundles e fatores de preparação;
  - histórias de contrastes com patch.

  Nenhuma célula sem a resposta completa chega a `identificado` (A15). O erro vai na direção conservadora.
- **Orçamento de U por relógio no `cal-v1`.** O lote foi executado antes do orçamento determinístico, então os números ligados à identificação sobre U dependem da carga, e a sensibilidade `K = ∅` não existe nele. A calibração (região de H1a, L2 × R-A) não depende disso.
- **BugDoc no `cal-v1` com a ordem antiga dos handles** (D8.7). Nos contrastes com patch, os números do BugDoc vêm da ordem de fatores anterior ao γ4.
- **Sem resultados de dev nesta fase.** O `dev-s60` foi retirado para liberar memória para a pontuação do `cal-v1` e o congelamento. Fica como passo opcional, com o código congelado.
- **Exposição do corpus inteiro no planejamento** (D2), mitigada:
  - o bundle `V1_TO_V2` fica fora do conjunto confirmatório;
  - os níveis citados estão queimados (D7.5).
- **Origem não cega para o método** (D8.1). Os resultados são estratificados por origem.
- **Metadados da verdade** (tamanho e existência) visíveis ao processo do método por `os.stat` (D8.2).
- **Ramos sem exercício em dados reais** (D8.3):
  - fator `prep`;
  - subconjunto inadmissível;
  - família incompleta.
- **Regras dummy de M são um subconjunto das de referência** (D8.6). Isso gera abstenções desnecessárias em b = 16.
- **Why-Diff indisponível** como comparador executável (D8.5).
- **Geração do teste só exercitada com dados de brinquedo.** A geração com os níveis selados (DP-2) só foi testada com uma lista selada falsa e o portão aberto por monkeypatch, porque rodá-la em dados reais exigiria abrir o teste. Uma falha nesse caminho só apareceria na execução confirmatória.

## 12. Próximos passos que dependem do usuário

1. **Conta AWS, para o Estudo C.** O Comprehend Medical já responde (2026-10-01). As cotas de inferência do Bedrock da conta estão aplicadas em 0.
   - Pedir ao suporte da AWS, nos casos já abertos, as cotas de us-east-2 listadas em `docs/campanha/execucoes.md` ("Plano em us-east-2 com perfis geográficos").
   - Sem desvio: `L-45E0AD92`, `L-22EF3256` e `L-372A660C`.
   - Pela rota geográfica: `L-45E0AD92`, `L-89F8391A` e `L-DEDE703C`, além dos pedidos de tokens por minuto já feitos.
   - Depois, sonda, smoke e piloto.
   - O teto de US$30 continua valendo, com US$0,50 já consumidos.
2. **Pré-registro e abertura do teste** (`docs/freeze_record.md`).
   - Pré-registrar `docs/protocolo_confirmatorio_v1_0.md` na versão da tag `freeze-v1.0`, com os hashes do registro.
   - Criar `truth/sealed/unseal.json` e conferir com `uv run python -m habench.seal status`.
   - Rodar os comandos do protocolo §7.3. Pela escala do `cal-v1` (cerca de 10 h para 4.254 contrastes em 8 processos), o teste, com o triplo de grupos, deve levar de 30 a 35 h de máquina em 3 ondas de 8 shards. A memória fica perto da do `cal-v1`: cerca de 3 GB por processo, com swap.
3. **Campanha de teste e Q3.** A campanha (150 × 5) e a anotação humana Q3 dependem de nova autorização. Sem elas, H2 entra no Holm com p = 1.
4. **Opcional: `dev-s60`** com o código congelado (`repro/README.md`), só exploratório.
5. **Remoto `origin` no repositório do benchmark.** O repositório tem um remoto `origin` no GitHub do usuário. O reflog registra um `git push -u origin main` de `6395cab` (merge do lead γ) em 2026-09-30 às 20:35. Nenhuma sessão desta orquestração criou o remoto nem fez push; os commits seguintes, inclusive o congelamento, estão só no repositório local. Confira se o push foi intencional e se a visibilidade do repositório é a desejada.

## 13. Consolidação de 2026-10-14

Os §§1–12 são de 2026-10-01 e ficam como registro. Esta seção dá o estado de cada estudo em 2026-10-14. Os detalhes e os hashes estão em `docs/campanha/execucoes.md`, "Fechamento de 2026-10-14".

### 13.1 Estado por estudo

| estudo | estado | classificação |
|---|---|---|
| A — reconstrução histórica | concluído (§5) | exploratório e descritivo |
| B — benchmark controlado, teste | **aberto e não executado.** A sessão fez a abertura por delegação explícita do usuário: registro externo num gist e `unseal.json`, com o portão em `test: OPEN`. As ondas foram lançadas às 09:10 e canceladas às 09:14 a pedido do usuário, sem nada gravado. Relançar depende de decisão dele, e a execução leva ~30–35 h | confirmatório quando executado conforme o protocolo v1.0; hoje sem resultado |
| H2 — fase de desenvolvimento (dev/cal) | **concluída e congelada como exploratória** (tag `h2-exploratory-freeze-v1`, commit `9ca2df1`) | exploratória |
| C — campanha de teste 150 × 5 | **coleta e análise pré-registrada concluídas** (`ctest-01`): 5.248 de 5.250 chamadas ok; 4 paradas por throttling, cada uma retomada pelo §3.7; análise do §5 rodada uma vez. O pré-registro v1.0 foi congelado (`study-c` @ `9a1f87e`) e registrado num gist; a liberação e a autorização foram delegadas pelo usuário | descritivo pré-registrado, sem hipótese confirmatória (H2 fora do C) |
| Q3 — anotação humana | não autorizado; só o kit (§8) | — |

### 13.2 Resultados

**H2 em dev, região primária** (MV3, L2-R × L3-R, R-A, b16, pipeline, 124 unidades, 43 grupos; registro da fase, §6.4). Os resultados são exploratórios.

| | procedimento (A) | procedimento (B), instável |
|---|---|---|
| (i) | p_i = 1, pelo ramo identidade (Δ_i = 0 em todas as unidades) | p_i = 0,186, IC [0; 0,0397] |
| (ii) | Δ_ii = −0,00952, IC [−0,02405; 0], p_ii = 0,06697 | IC [−0,0346; −0,0029], p_ii = 0,335 |
| p_H2 | 1 | 0,335 |

- **Por que fica exploratória.** Nas simulações, o erro tipo I dos nulos de (ii) com (A) vai de 0,091 a 0,256, contra a tolerância de 0,0281.
- **θ\* = 3.** É recuo operacional, não limiar certificado.
- **p_H2 = 1.** Não demonstra ausência de efeito.
- **Limitações preservadas:**
  - **P§9.2:** o ramo n_val < θ* mantém a saída de M (975 consultas);
  - **U2:** cobre só zero eventos.

**Piloto do Estudo C (`pilot-01`, dev/cal, 2026-10-12 e 13).** É exploratório e descritivo.
- **Execução:** 4.182 de 4.200 chamadas ok, US$11,57.
- **ACM:** determinístico na mesma entrada (0 de 60 textos isolados variaram; 0 de 258 grupos de entrada idêntica).
- **Tradução:** variou em 56, 37 e 50 de 60 textos, em `commercial`, `commercial_t0` e `open_weights`.
- **Conjunto de associações:** variou em 38, 21 e 29 de 60. Nenhum par com a mesma entrada teve decisão diferente: a variação da decisão vem da tradução.
- **Concordância por bloco** da decisão V2: 0,52–0,59, 0,77–0,82 e 0,66–0,74.
- **Concordância por bloco** pela definição primária do C, (f1), em V1: 0,716–0,777, 0,863–0,889 e 0,798–0,826.

**Estudo B no teste:** nenhum resultado, porque não foi executado.

**Estudo C no teste** (`ctest-01`, 150 textos × 5 execuções, us-west-2, 2026-10-14). Os resultados são descritivos pré-registrados; as tabelas completas estão em `execucoes.md`, "Estudo C — resultados da campanha de teste".
- **Execução:** 5.248 de 5.250 chamadas ok, US$8,98.
  - Houve 1 falha terminal (`ModelErrorException` numa tradução `commercial_t0`) e 1 `not_executed`, o pipeline que dependia dela.
  - Houve 4 paradas por throttling do Llama, todas no começo de um bloco, cada uma retomada depois de ≥3.600 s.
- **ACM:** determinístico. Nenhum dos 150 textos variou, em nenhum nível, isolado ou com entrada idêntica (limite Clopper–Pearson 97,5% de 0,0243). Houve um único `ModelVersion`.
- **Tradução:** variou em 144, 86 e 103 de 150 textos, em `commercial`, `commercial_t0` e `open_weights`.
  - Levenshtein normalizado médio: 0,061, 0,011 e 0,026.
  - Com t = 0, havia menos saídas distintas em 90% dos textos e mais em nenhum.
- **Conjunto de associações (V2):** proporção de pares diferentes de 0,288, 0,091 e 0,189.
- **Concordância por bloco, (f1) primária** (V1, conjunto de presentes): 0,883–0,915, 0,975–0,980 e 0,927–0,932; com os perfis juntos, 0,929–0,940; no ACM isolado, 1,000.
  - A tradução por bloco, (f3), fica em 0,393–0,412 com os perfis juntos.
  - (f2) e a sensibilidade do §3.7 não foram executadas.
- **Comparação com o piloto:** a variação do pipeline ficou menor no teste. Por exemplo, os pares diferentes em V2 foram 0,288 contra 0,437 em `commercial`. As partições diferem, e a comparação não é teste.

### 13.3 Custos

| item | US$ | situação |
|---|---|---|
| AWS: sondas, smoke e piloto (ledger) | 12,565904 | incorrido até 2026-10-13 |
| auditoria U4 da fase H2 | 10,3358 | incorrido |
| revisão independente do fechamento de H2 | 11,0315 | incorrido |
| AWS: campanha de teste do C (`ctest-01`, 2026-10-14) | 8,9807429 | incorrido sob a liberação `study-c-test-v1` (adicional autorizado de US$25, teto de 37,565904) |
| outros gastos de 2026-10-14 | 0 | nenhuma revisão; os gists não têm custo |

**Ledger AWS:** US$21,546647 no total.

**Saldos, nenhum deles autorização:**
- os US$16,019257 sob o teto da liberação do C valeram só para o `ctest-01`, que terminou;
- os US$3,97 sob o teto da revisão não autorizam outra revisão.

### 13.4 Conclusões sustentadas

- H2 não tem evidência confirmatória. A fase mostrou que, com 150 textos e o procedimento disponível, o teste de não inferioridade (ii) não controla o erro tipo I. Por isso H2 fica fora do teste do Estudo C.
- No piloto dev/cal, a variabilidade do pipeline vem da tradução. O ACM devolve a mesma resposta para a mesma entrada.
- O teste do C, em 150 textos de teste, é consistente com esse quadro, de forma só descritiva:
  - o ACM foi determinístico;
  - a variação da decisão acompanha a da tradução por perfil;
  - a concordância por bloco ficou acima de 0,88 em todos os perfis e blocos, sem padrão entre blocos.
  - Nada disso é teste de hipótese, e nada disso altera o B.
- As conclusões confirmatórias do B dependem da execução do lote `test-v1`. Ele foi aberto, mas não foi executado.

### 13.5 Bloqueios reais

1. **Execução do B.** O teste está aberto, mas as ondas foram canceladas a pedido do usuário. Relançar depende de pedido explícito dele.
   - A execução leva ~30–35 h, ~226 horas de processo, e não termina em 2026-10-14.
   - Um relançamento começa com `logs/` novo e fica registrado.
2. **C:** sem bloqueio. Uma campanha nova, ou mais chamadas, exigiria liberação e autorização novas do usuário.
   - O throttling do Llama no começo dos blocos se repetiria com o mesmo código.
   - Uma conferência ou aumento de cota é ato do usuário.
