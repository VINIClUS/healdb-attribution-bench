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
  - Os leads Opus α, β, γ e δ rodam em sessões headless, cada um na sua worktree e branch. Eles delegam a subagentes Sonnet (`hab-worker`) e escrevem pessoalmente as partes críticas: SPEC, identificação, M e estatística.
  - Duas auditorias Opus independentes:
    - GATE 2 (`docs/auditorias/gate2_spec.md`): 3 achados bloqueantes, todos corrigidos no SPEC v0.2;
    - final (`docs/auditorias/final.md`) *[pendente]*.
- **Gates.**
  - **GATE 1:** V1 exato antes de qualquer cenário, oráculo ou método.
  - **GATE 2:** SPEC aprovado (v0.2, depois v0.2.1) antes de identificação, M e pontuação.
- **Desvios e decisões:** `docs/deviations.md` (D1–D7) e `docs/decisoes.md`.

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

- **GATE 2:** "aprovar com correções" (3 bloqueantes, 13 importantes, 5 menores), todas aplicadas (SPEC §16–17).
- **BugDoc.**
  - O Exemplo 1 do artigo recupera `{LibraryVersion=2.0}`.
  - O Teorema 5 falha no código vendorizado. Há um contraexemplo registrado como `xfail` estrito em `tests/test_methods_bugdoc.py` *[confirmação independente pendente na auditoria final]*.
  - Why-Diff não foi reimplementado: não há código público, e o exemplo do artigo só existe em figuras. É uma limitação registrada.
- **Auditoria final.** *[pendente]*

## 10. Congelamento P4 *[pendente]*

## 11. Limitações

- **Estudo C sem dados** (D6). H2 fica sem evidência nesta fase.
- **Identificação relativa ao universo declarado U**, com simplificações declaradas e células não suportadas fora da verdade, contadas por motivo:
  - expansão sobre bundles e fatores de preparação;
  - histórias de contrastes com patch.

  Nenhuma célula sem a resposta completa chega a `identificado` (A15), e o erro vai na direção conservadora.
- **Exposição do corpus inteiro no planejamento** (D2), mitigada:
  - o bundle `V1_TO_V2` fica fora do conjunto confirmatório;
  - os níveis citados estão queimados (D7.5).
- **Why-Diff indisponível** como comparador executável.

## 12. Próximos passos que dependem do usuário

1. Ação na conta AWS para o Estudo C: assinatura do Comprehend Medical e cota de tokens do Bedrock.
2. Pré-registro do protocolo confirmatório (`docs/protocolo_confirmatorio_v1_0.md`, *[pendente]*), depois a abertura do teste.
3. Autorização da campanha de teste (150 × 5) e da anotação humana Q3, se desejadas.
