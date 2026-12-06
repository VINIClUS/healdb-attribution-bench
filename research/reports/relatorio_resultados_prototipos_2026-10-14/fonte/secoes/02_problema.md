
## 2. Problema, perguntas e escopo

### 2.1 O HealDB e o papel dele neste trabalho

- **O que é.** O HealDB é uma base aberta, em português, de associações medicamento–doença extraídas das indicações de bulas brasileiras. É de terceiros e está descrito em artigos do SBBD 2023 e de um workshop do ADBIS 2024 [1, 2]. As versões estão publicadas no REDU [3]; as datas vêm dos levantamentos F1 e F2 (§2.6):
  - **V1** = v1.0, de 2025-07-18;
  - **V2** = v2.0, de 2026-09-08.
- **Como funciona, segundo o `readme.md` do HealDB (`8ea0479`) e os levantamentos F1 e F2.**
  - Os textos de indicação em português são traduzidos para o inglês (historicamente por modelos GPT da OpenAI e pelo SeamlessM4T).
  - O texto traduzido vai ao `InferICD10CM` do Amazon Comprehend Medical (ACM) [4].
  - As respostas JSON ficam armazenadas.
  - Delas saem tabelas MySQL: `entity`, `trait`, `hd_medication_disease` e `hd_medication_disease_extend` na V1, e `entity_icd`, `entity_trait`, `cutoff_audit` e `hd_medication_disease` na V2.
- **O que este trabalho fez com ele.**
  - Não modificou o HealDB. O clone local está em `8ea0479` e tem só arquivos novos não rastreados, entre eles o protocolo v0.2 e os levantamentos F1 e F2 (§2.6).
  - Tratou o HealDB como sistema-objeto: as reimplementações e as medições estão no `habench` (§3).
  - Nada nas fontes atribui a este trabalho a autoria do HealDB original, nem vínculo acadêmico ou publicação.

### 2.2 Formulação inicial: protocolo experimental v0.2

O protocolo v0.2 (`<main>/docs/protocolo/Protocolo_Experimental_HealDB_Revisado_v0_2.md`) se declara "proposta para discussão e posterior pré-registro". Ele "{{pr02_estado}}". Os levantamentos F1 e F2 entram nele como premissas, descritos como evidência preliminar fornecida pela pessoa responsável pela pesquisa (linha 25).

- **Objetivo.** Desenvolver e avaliar um método que determine, para cada mudança de uma associação, três coisas: quais explicações a evidência disponível sustenta, quais dependem de reexecução e quando a evidência é insuficiente. A avaliação mede correção, cobertura, abstenção e custo.
- **Perguntas:**
  - **Q1**: quais mudanças existem e o que delas se recupera (descritiva);
  - **Q2**: atribuição, informação e custo;
  - **Q3**: qualidade das associações tendo a bula como referência, não a eficácia terapêutica.
- **Hipóteses:**
  - **H1a**: um perfil reduzido e rederivável de evidência dá a mesma cobertura que a materialização completa, com replay verificável;
  - **H1b**: a evidência de execução efetiva tem valor;
  - **H2**: reexecuções de referência reduzem as atribuições falsas sem perder cobertura além de uma margem de 2 pontos percentuais.
- **Estudos:**
  - **A**: reconstrução histórica;
  - **B**: benchmark controlado;
  - **C**: execução prospectiva.

  Cada estudo traz no protocolo o que *não* demonstra.
- **Unidade e níveis de igualdade.** A unidade é a tripla (grupo documental, contraste, associação), e a inferência é feita por grupo. A igualdade entre execuções tem três níveis:
  - **1**: bytes brutos;
  - **2**: conteúdo da extração;
  - **3**: decisão.

### 2.3 Operacionalização e revisões exploratórias

| documento | papel | estado na data de corte |
|---|---|---|
| `docs/SPEC.md` v0.2.1 | operacionaliza o v0.2: saídas, pontuação e métricas (§4.3), em `<main>` | congelado com o código em `freeze-v1.0` |
| `docs/deviations.md`, D1–D8 | desvios e decisões, entre eles as partições (D4), a exposição do corpus inteiro no planejamento (D2) e limitações de auditoria (D8) | congelado; D6 desatualizado quanto ao Estudo C (§10.4) |
| `docs/campanha/spec_h2.md`, v0.3-H2 | adendo exploratório da fase H2: política MV_θ e vista L3 | só em `h2-close` @ `9ca2df1` |
| `docs/campanha/preregistro_estudo_c_teste.md`, v1.0 | pré-registro descritivo do teste do C | `study-c` @ `4767701` (texto); congelamento formal em `9a1f87e` |

### 2.4 Protocolo congelado: confirmatório v1.0

O arquivo é `<main>/docs/protocolo_confirmatorio_v1_0.md`, congelado em 2026-10-01 na tag `freeze-v1.0`, que aponta para `b49c6e7`. O código congelado é o `720f606`. O título já declara o limite: "{{pr10_titulo}}".

- **Entradas fixadas em cal:**
  - `CAL` = M estrito;
  - `PREC` = {{pr10_prec}};
  - `N_H1A` = {{pr10_nh1a}};
  - `N_WORK` = 42552.
- **População do teste:** "{{pr10_pop}}", com semente 20260930.
- **Família de hipóteses:** "{{pr10_holm}}". Uma hipótese não executada entra com p = 1.
- **H1a:** declarada confirmatória ("{{pr10_modo}}"), mas com identidade por construção. Por isso entra no Holm com p = 1 (§5.2).
- **Seções desatualizadas.** O §9 do v1.0 diz que o piloto do C não rodou e que a campanha de teste não foi executada. As duas coisas aconteceram depois (§5.5–5.6). O registro delas está em `execucoes.md` e no §13 de `relatorio_avaliacao.md`, não no protocolo, que é congelado.

### 2.5 Fora do escopo

- **Q3, a qualidade das associações frente à bula.** O kit de anotação existe, mas a anotação humana não foi autorizada.
- **Correção clínica.** Nenhum resultado aqui compara associações a uma verdade clínica.
- **Why-Diff.** Não foi reimplementado (D8.5).
- **ThesisBench.** É uma ferramenta separada (§3.1). O README a define como "{{tb_o_que}}…" (versão {{tb_versao}}, licença {{tb_lic}}). Não compartilha código com o `habench` e não entra nos resultados.
- **Outros produtos** que não tratam da atribuição de mudanças no HealDB.

### 2.6 Glossário e desambiguação

| termo | sentido neste relatório | não confundir com |
|---|---|---|
| Estudo A, B, C | os três estudos do protocolo v0.2 §3 | os procedimentos de reamostragem (A) e (B) da fase H2 (§5.4); "A = US$25", o adicional autorizado ao C (§5.6). **"Proposta A/B" não foi localizada em nenhuma fonte** |
| V1, V2 | versões publicadas do HealDB (REDU v1.0 e v2.0) | — |
| L0, L1, L2-R, L2-M, L3-R, L3-M, N1, N2 | vistas de evidência: o que o método enxerga da proveniência | versões de protótipo; níveis de igualdade |
| níveis 1, 2, 3 | níveis de igualdade entre execuções: bytes, extração, decisão | vistas L; os níveis de cenário da lista selada do teste, que este relatório não leu |
| R-A, R-B, R-C | capacidade de replay disponível ao método | — |
| M | método proposto | a família M de cenários |
| famílias N, F, M, O, P, X, I | famílias de cenários: N é o controle nulo; X(i) é o contraste real V1→V2 | — |
| MV_θ, θ, θ* | M mais a política de variabilidade; θ é o mínimo de referências que reproduzem o estado | — |
| FA | atribuição falsa: explicação verificada (V) ou alternativas (A) numa consulta sem mudança causal (Q_u) | risco seletivo, que é calculado sobre Q_c |
| (a)–(f3) | rótulos das análises do pré-registro C §5. f1, f2 e f3 **não** são métricas padronizadas (§4.3) | F1 e F2, os levantamentos prévios do HealDB (`PROVENIENCIA_NLP_V1.md` e `RECONSTRUCAO_V1_MATRIZ.md`) |
| "38" | dois conjuntos diferentes com o mesmo tamanho: as {{f_runs}} execuções Alloy/TLC do `research-tr` (§6.3) e as "{{tb_38}}" do ThesisBench, que ficam fora do escopo | — |
| perfis `commercial`, `commercial_t0`, `open_weights` | configurações de tradução do C (§4.4) | — |
