# Relatório de avaliação — Protocolo HealDB v0.2 (análise, implementação e avaliação)

**Estado:** rascunho de 2026-10-01. As seções marcadas *[pendente]* são preenchidas quando terminarem as execuções dev/cal e a auditoria final.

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

  São 949 testes padrão verdes. Os 3 `xfail` estritos registram achados de fidelidade do BugDoc. Os testes `dumps` de fidelidade também estão verdes.
- **Estudo A.** O núcleo rederiva V1 e V2 sem diferenças. O replay SQL do código `405a10c` reproduz `entity`, `trait` e md, com o 1 ULP já descrito em F1. A validação cruzada SQL concorda em 100/100 configurações híbridas.
- **Estudo B (dev/cal).** *[pendente: cal-v1 e dev-s120]*. No smoke de 5 grupos dev, M coincide com o oráculo em 2.026/2.026 consultas (L2-M × R-A).
- **Estudo C.** Não executado. A conta AWS recusou todas as chamadas: o Comprehend Medical exige assinatura, e o Bedrock aplica uma cota diária efetivamente zero (D6). O harness está pronto e validado em simulação. O ledger soma US$0,50, todo de recusas contabilizadas pelo pior caso.
- **Congelamento P4.** *[pendente]*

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
| Ambiente e métodos | `src/habench/{env,methods}/` | M = oráculo (L2-M × R-A) em contrastes de brinquedo e em 2.026 consultas reais |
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

## 6. Estudo B — benchmark controlado (dev/cal, exploratório) *[pendente]*

*[A preencher com `repro/analysis/cal_cal-v1/` e `repro/analysis/dev_dev-s120/`:*
- *cobertura, cobertura bruta, risco literal e comprometido, controle nulo, abstenções e custos por método × vista × capacidade × orçamento, estratificados por origem e família, com IC bootstrap por grupo;*
- *estimandos H1a/H1b exploratórios;*
- *calibração §13.5 (`repro/calibration.json`);*
- *simulação de precisão §13.6.]*

**Smoke de 5 grupos dev** (`repro/analysis/dev_smoke5/`, exploratório). Em `b = 16` com R-A:

| método | cobertura | risco comprometido |
|---|---|---|
| M | 0,852 (IC 0,790–0,885) | 0 |
| B3 | 0,783 | 0,203 |
| BugDoc | 0,670 | 0,329 |
| B0 | 0 | – |

H1a: Δ ≡ 0 em 734 pares, identidade por construção.

## 7. Estudo C — campanha prospectiva

- **Situação.** Bloqueado pela conta AWS (D6; `docs/campanha/execucoes.md`). Nenhuma chamada foi aceita pelo serviço.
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
- **Para retomar** (ação do titular da conta): ativar o Comprehend Medical e liberar a cota diária de tokens do Bedrock. Depois, repetir o smoke e rodar o piloto com os comandos de `docs/campanha/execucoes.md`.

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
- **Orçamento de U por relógio.** Em `cal-v1`, 78% das expansões calculadas foram cortadas por tempo. Por isso o estado `ambiguo`/`indeterminado` das células de U dependia da carga da máquina. Ele passou a ser um orçamento de trabalho determinístico (DP-5, lead ζ). Os números de H1b de dev/cal continuam dependentes da carga e são exploratórios.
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
  - A primeira versão da regra também contava as células sem U (singletons, S§8.4) e teria esvaziado a linha em todo lote. A auditoria da sessão apontou o problema, que foi conferido em dados reais: zero faltas num lote por trabalho.
- **Parâmetros congelados fora do código.** O portão conferia só os caminhos de código. Ele passou a conferir também `calibration.json`, `precision_sim.json`, o catálogo de cenários, os splits e a chave HMAC contra o manifesto.
- **Ordem dos handles de patch (m6, D8.7).** O γ4 renomeou os handles, e com isso a ordem em que algumas vistas apresentam os fatores mudou. O BugDoc depende da ordem e seguiu outro caminho nesses contrastes. A checagem de equivalência passou a explicar cada diferença mecanicamente (§10).
- **Memória do runner.** O processo cresce com os contrastes processados: cerca de 3 GB por shard de 532 contrastes, com 24 GB de swap em uso no fim do `cal-v1`. O teste, com o triplo de grupos, roda em 24 shards, em ondas de 8 (protocolo §7.3). O resultado não depende dos shards.

## 10. Congelamento P4 *[pendente]*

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

## 12. Próximos passos que dependem do usuário

1. **Conta AWS, para o Estudo C.** Ativar a assinatura do Comprehend Medical e liberar a cota diária de tokens do Bedrock. Depois, repetir o smoke e rodar o piloto (`docs/campanha/execucoes.md`). O teto de US$30 continua valendo e já tem US$0,50 consumidos em recusas.
2. **Pré-registro e abertura do teste** (`docs/freeze_record.md`).
   - Pré-registrar `docs/protocolo_confirmatorio_v1_0.md` na versão da tag `freeze-v1.0`, com os hashes do registro.
   - Criar `truth/sealed/unseal.json` e conferir com `uv run python -m habench.seal status`.
   - Rodar os comandos do protocolo §7.3. «TEMPO_TESTE»
3. **Campanha de teste e Q3.** A campanha (150 × 5) e a anotação humana Q3 dependem de nova autorização. Sem elas, H2 entra no Holm com p = 1.
4. **Opcional: `dev-s60`** com o código congelado (`repro/README.md`), só exploratório.
5. **Remoto `origin` no repositório do benchmark.** O repositório tem um remoto `origin` no GitHub do usuário. O reflog registra um `git push -u origin main` de `6395cab` (merge do lead γ) em 2026-09-30 às 20:35. Nenhuma sessão desta orquestração criou o remoto nem fez push; os commits seguintes, inclusive o congelamento, estão só no repositório local. Confira se o push foi intencional e se a visibilidade do repositório é a desejada.
