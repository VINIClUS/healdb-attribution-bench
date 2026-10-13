# Adendo H2 ao SPEC (v0.3-H2): L3 com referências e o teste composto H2 na campanha

**Status:** especificação da fase H2 (lead ι), escrita **antes** de qualquer número de H2. Branch `lead-iota`.
Proposta para revisão da sessão principal e auditoria independente. Não altera `docs/SPEC.md`,
`docs/decisoes.md`, `docs/deviations.md` nem os protocolos, que estão congelados no manifesto P4. Toda diferença
em relação a eles está listada em §17 (D-H2.x), para a sessão principal decidir se entra em `deviations.md`.

**Fontes:**
- o pedido "HAB — Execução autorizada da fase H2 (lead ι)" (2026-10-13), decisões 1–7;
- as respostas U1–U4 do usuário (`docs/status/lead-iota.md`);
- SPEC §§9.3, 10.2, 13.1–13.6;
- protocolo v0.2 §§9.2–9.4;
- o piloto `pilot-01` (`docs/campanha/execucoes.md`, "Resultado do piloto").

Referências: "S§x" é o SPEC; "P§x" é o protocolo v0.2.

## 0. Escopo e restrições

- **Só dev/cal.**
  - Usa as realizações de `pilot-01` dos 43 grupos de dev e dos 17 de cal.
  - A partição de teste segue selada. Nenhum código desta fase gera verdade, vistas ou execuções de teste
    (`SealedError`).
  - Nenhum arquivo `truth/sealed/`, `campaign/release/`, `schedules/study-c-test*` ou `ctest-*` é lido.
- **Sem chamadas pagas e sem coleta nova.** Toda intervenção deliberada é aplicada offline ao núcleo determinístico,
  sobre respostas já coletadas.
- **Núcleo preservado.**
  - M, os comparadores, o broker, o oráculo, as vistas do Estudo B e a avaliação do Estudo B ficam byte a byte como
    em `720f606`; isso é conferido por `tests/test_h2_frozen_core.py`.
  - A extensão é código novo: `campaign/{realizations,contrasts}.py`, `views/campaign.py`, `methods/mv.py`,
    `runner/campaign.py` e `eval/h2*.py`.
- **Estudo B intacto.**
  - H2 continua no Holm do Estudo B com p = 1 (S§13.1).
  - Nada desta fase muda os dados do Estudo B: toda entrada exige `--data-dir` sob `/home/vinicius/hab-data/h2/` e
    recusa o padrão.
  - Uma listagem das árvores do Estudo B é conferida antes e depois de cada lote (`campaign/h2_guard.py`).

## 1. Dados e unidades

- **Texto e grupo.** Cada texto do piloto é o medicamento representativo de um grupo documental: o menor medicamento
  elegível do grupo (`campaign.schedule._representative`). O grupo de campanha tem **um** medicamento (D-H2.14). A
  partição vem de `repro/split_manifest.csv`.
- **Realização de pipeline** de (medicamento, perfil, repetição): a chamada de tradução (`translation_isolated`) e a
  chamada ACM filha (`full_pipeline`, com `parent` = a tradução). Seu conteúdo:
  - `translation_en`: a saída da tradução;
  - `submitted_text`: a entrada enviada ao ACM, `calls.pipeline_acm_text(tradução)`;
  - `acm_response`: o corpo da resposta ACM reduzido ao **nível 2**, `compare.level2_canonical`: sem
    `ResponseMetadata`, JSON canônico, ordem dos arrays preservada;
  - o papel (referência ou avaliação, fixado pela agenda antes da coleta) e o bloco temporal (no piloto, bloco =
    repetição).
- **Realização ACM isolada** de (medicamento, repetição): a mesma entrada (texto V2 enviado) a cada repetição. Serve
  só de controle negativo (§16).
- **Falhas.**
  - Uma realização é válida se a chamada ACM terminou `ok`. Uma chamada com falha ou não executada
    (`campaign.call_not_executed`) é uma realização **indisponível**: nunca vira conteúdo nem ausência de associação.
  - Os casos são contados por unidade (perfil e papel).
- **Unidade de campanha** u = (grupo, perfil) na condição pipeline, ou (grupo, `acm_isolated`) no controle.
- **Unidade de inferência:** o grupo, com os três perfis juntos (§12).

## 2. Emulação do desenho de teste 3 + 2 a partir do piloto 6 + 4

Por unidade u, um único sorteio semeado escolhe (`scenarios.ids.rng_for(20260930, "h2-emulation", grupo, perfil)`,
o mesmo gerador semeado por SHA-256 dos sorteios de cenário; perfil = `acm_isolated` no controle):
- 3 das 6 referências, uniformemente, sem reposição;
- um par **ordenado** (E_a, E_b) de 2 das 4 avaliações, uniformemente, sem reposição.

Os papéis são os da agenda (`schedule._roles`, fixados antes da coleta). Nenhuma informação das avaliações entra na
escolha das referências.

Falhas:
- Se E_a ou E_b sorteada estiver indisponível, o par **não se forma**: a unidade sai e é contada. Não há novo sorteio
  nem imputação, como no teste, em que a unidade tem só 2 avaliações.
- Uma referência sorteada e indisponível sai. A unidade fica com `k_eff < 3`, registrado; também não há novo
  sorteio.

O sorteio é feito uma vez, gravado no lado da verdade e reproduzível a partir da semente.

## 3. O patch de realização ρ (U1)

- **Igualdade.** E_a e E_b são iguais se `level2_canonical(E_a) == level2_canonical(E_b)`. A mesma regra vale nos
  três lugares em que a igualdade importa:
  1. ρ entra em D;
  2. os bytes de `acm_response` nas vistas;
  3. os `hashes` das vistas.
- **ρ.** Se E_a ≠ E_b no nível 2, ρ é um `Patch` com um `JsonEdit(med, (k,), E_b[k])` (valor congelado) para cada
  chave de topo k ≠ `ResponseMetadata` cujo valor canônico difere. Na prática k é `Entities` e, se for o caso,
  `ModelVersion`.
  - Uma chave presente numa resposta e ausente na outra não é representável por `JsonEdit`. O par fica **não
    formado** (contado).
  - O id do patch é opaco (`p` + hash), como os demais.
- **Membro de D.** ρ entra em D como o fator `patch:<id>`, falso em x0 e verdadeiro em x1. Isso é o mecanismo dos
  patches do Estudo B: o broker o expõe como `ev:<hmac8>` nas vistas com respostas. Se E_a = E_b, não há ρ.
- **Evidência do contraste.** A resposta de E_a no nível 2, como texto canônico
  (`Evidence.from_responses([(med, level2_canonical(E_a))])`). Por construção, `apply_edits(E_a, ρ)` reproduz E_b
  no nível 2, o que é testado.
- **Marcações** (D-H2.2).
  - ρ edita o JSON de uma resposta ACM. Pela regra do `CLAUDE.md`, o pacote de verdade a marca como **semissintética**:
    `ContrastTruth.origin` = `semisynthetic`, que o oráculo calcula e esta fase não muda.
  - A camada de campanha acrescenta uma segunda marca, `realization_swap = true`, com o id de ρ: o conteúdo editado é
    a resposta real de outra execução, não uma edição deliberada.
  - Os relatórios trazem as duas marcas. A avaliação nunca apresenta `origin` como a origem de campanha, que é um campo
    à parte (`campaign_origin = "campanha"`).
  - Nenhuma marca aparece nas vistas.

## 4. Contrastes de campanha

**Base.** x0 = V1 (`pipeline.catalog.V1`), como no Estudo B. Os níveis vêm das listas de dev/cal
(`scenarios.levels`), e a hierarquia é a do Estudo B (`load_hierarchy("v1")`). A configuração de base não é a
configuração V2 de produção (D-H2.13).

**Candidatos deliberados.** Os geradores do Estudo B rodam com `Ctx` sobre a evidência de E_a (um medicamento),
com a semente do Estudo B (20260930) e `repro/scenario_catalog.yaml`, e aceitam pela regra `scenarios.base.take` do
Estudo B. Isso inclui exigir uma consulta alterada nos não nulos e nenhuma nos nulos, avaliado só sobre E_a. As
famílias e as metas por unidade:

| família | geradores | meta | excluídos por desenho (não gerados) |
|---|---|---|---|
| N | `n_candidates` | 3 | – |
| F | `f_plain` | 7 | `f_border` (patch deliberado) |
| M | `m_candidates` | 5 | – |
| O | `o_candidates` | 5 | – |
| X | X(ii)-campanha (abaixo) | 3 | X(i) (não confirmatória, D2); X(ii) do Estudo B e X(iii) (patch deliberado) |
| I | `i_declared` (trait, map, occ), `i_alt` (threshold, trait, occ, map) | 1 por tipo | – |
| P | – | – | só catalogada (S§12) |

Notas:
- **Por que fora.** Um patch deliberado edita a resposta de E_a, e ρ troca `Entities` por E_b; os dois não se compõem
  sobre o mesmo alvo (D-H2.6). Há dois tratamentos:
  - **excluídos por desenho:** os geradores da última coluna nunca são chamados, então não há o que contar;
  - **descartados e contados:** os geradores chamados podem emitir candidatos com patch deliberado (o `swap` de O e a
    borda de `i_alt` threshold). Esses candidatos são descartados antes da aceitação e contados no relatório de
    geração da unidade (`deliberate_patch_not_in_campaign`, por família), e o gerador segue para o próximo
    candidato.
- **Meta de F.** Sem `f_border`, F toma as 7 com `f_plain`.
- **X(ii)-campanha** (D-H2.6), um sorteador novo sem patches, com no máximo 30 tentativas por unidade.
  - Cada tentativa sorteia k ∈ {3, 4, 5} fatores deliberados de {`ent_thr`, `icd_thr`, `trait`, `occ`, `sel`, `map`},
    com os níveis sorteados como no X(ii) do Estudo B (map dummy `who_exact_fb` com probabilidade 0,6).
  - Aceita se o contraste tem uma consulta alterada e **≥ 1 fator dummy verificado** em toda consulta alterada
    amostrada, como no Estudo B, avaliado sobre E_a.
  - O par oposto e as formas (unitária, várias, interação, não monótona) são **registrados**, não exigidos. Não há
    cota de formas: com um medicamento por grupo a cota do Estudo B não se aplica.
  - |D_deliberado| ≤ 5, para que |D| ≤ 6 com ρ.
- **Dependência do tamanho do grupo** (D-H2.14). Com um medicamento, a multiplicidade de O, as faixas vazias de N(b)
  e os dummies de X são calculados sobre um só documento. As descartas por motivo são contadas por família e
  relatadas.

**Contraste de campanha.** Cada candidato aceito vira o contraste c = candidato + ρ (quando há ρ):
- D = D_deliberado ∪ {ρ};
- x1 = x1 do candidato com `patch:ρ = True`;
- d0/d1 são os do candidato; patches nunca entram no declarado (S§4.5).

Todos os contrastes da unidade usam o mesmo (E_a, E_b) e as mesmas referências.

**N de campanha** (D-H2.5).
- N(c) campanha é o N(a) do Estudo B (V1 → V1) mais ρ: uma repetição real sob ruído.
- N(b) é mapa ou limiar dummy mais ρ.
- Um N só conta como nulo se nenhum fator deliberado aparece em F* de alguma consulta alterada amostrada. Senão sai,
  contado, como no análogo de S§10.2/A21 (o fator "dummy" deixou de ser dummy sobre E_b).

**Id do contraste** (cid).
- O `cid` de campanha é `opaque_id("c", 20260930, marca_da_unidade, c.canonical())`. A marca da unidade junta:
  - partição, grupo, condição e perfil;
  - os uuids de E_a e E_b;
  - os uuids das referências sorteadas, ordenados.
- Sem a marca, o mesmo candidato sem ρ teria o mesmo `cid` em perfis, pares ou controles diferentes, e o runner
  reaproveitaria verdade, vistas e saídas de outra unidade.
- A meta de verdade guarda os SHA-256 do nível 2 de E_a, E_b e das referências, e o runner recusa reaproveitar uma
  verdade cuja marca não confere.
- Teste: nenhum `cid` repetido no lote, e o mesmo candidato em dois perfis dá `cid`s distintos.

## 5. Consultas

- **Chaves candidatas.** A união das chaves candidatas de E_a e de E_b, sob os níveis de `map` de h_∅ e h_D. Com ρ, a
  regra do Estudo B (`scenarios.queries.candidate_keys`) veria só E_a, e códigos presentes só em E_b ficariam de fora
  (D-H2.15).
- **Estratos.** Alterada ou inalterada por h_∅ contra h_D, como no Estudo B. Chaves UNAVAILABLE são inelegíveis e
  contadas.
- **Amostragem**, semeada por `cid`:
  - **não N**: a regra do Estudo B, ≤ 25 alteradas e inalteradas = mín(#inalteradas, máx(k_c, 1), 25);
  - **N**: ≤ 25 alteradas (todas por ruído) e ≤ 25 inalteradas.
  - As probabilidades de inclusão são gravadas como no Estudo B.
- **Aceitação de não N.** Basta uma consulta alterada sob D. A existência de efeito deliberado já foi exigida sobre E_a
  na geração.

## 6. Verdade

**Oráculo.** `oracle.truth.build_truth` com `Hybrids` sobre a evidência de E_a e D completo. As células avaliadas são
(L2-R, R-A), (L3-R, R-A), (L2-M, R-A) e (L3-M, R-A). Em todas U não é necessário (S§8.4), então a identificação é a
unitária {F*} e não há `ident`.

**Camada de campanha** (D-H2.3), por consulta elegível:

| condição | célula de campanha |
|---|---|
| inalterada | `inalterado` |
| alterada, F* = {{ρ}} | `variabilidade` |
| alterada, ρ ∉ ⋃F* | a célula do oráculo (`identificado`; `ambiguo`, `indeterminado` e `incompleta` não ocorrem nestas células sem fatores de preparo, mas são tratadas se ocorrerem) |
| alterada, ρ ∈ ⋃F* e F* ≠ {{ρ}} | `misto` |

Notas:
- `misto` fica fora de (ii) e dos riscos, e é contado. Uma sensibilidade pré-declarada pontua `misto` pela célula
  do oráculo.
- **Lado da verdade.** A verdade de campanha também guarda, só do lado da verdade:
  - o sorteio da unidade;
  - as marcas;
  - os SHA-256 de nível 2;
  - o estado de cada consulta nos finais das referências sob c0 (h_∅ sobre a evidência de cada referência), para a
    reamostragem (B) e as conferências.
- As finais das referências nunca entram na verdade que pontua.

**Testes.**
- Respostas com bytes diferentes e nível 2 igual não geram ρ e não fazem M se abster (`m.py:232`).
- Brinquedos com ruído conhecido dão a célula certa.
- A regra de nulo de N funciona.
- O teste continua selado (`SealedError`).
- |D| ≤ 6.

## 7. Vistas de campanha

As vistas usam o leiaute de `views.layout`: ids HMAC, manifesto embaralhado, mtime constante e o `BrokerSide` do
lado da verdade. A chave HMAC fica em `/home/vinicius/hab-data/h2/truth/hmac.key`, separada da do Estudo B.

**L2-R e L2-M** mostram os tipos de `views.profiles` para x0 e x1:
- `translation_en` e `submitted_text` **por realização**: x0 = E_a, x1 = E_b. Nas vistas do Estudo B esses tipos não
  dependem da execução (D-H2.12).
- `acm_response` é o texto canônico de nível 2 de cada execução: x0 = E_a, x1 = `apply_edits(E_a, ρ)`, que é igual
  a E_b no nível 2.
- `hashes` é calculado sobre esses mesmos bytes.

**L3-R e L3-M** são L2-R/L2-M mais, por referência válida, os tipos `final`, `translation_en`, `submitted_text`,
`acm_response`, `hashes` e, em L3-M, `trace`:
- `final` é a execução de h_∅ (a configuração de x0) sobre a evidência da referência.
- Os rótulos de execução são opacos, `r1 … rk`, na ordem do HMAC dos uuids. Não carregam bloco, repetição, papel
  nem horário.
- Os artefatos de x0 e x1 são **byte-idênticos** entre L2 e L3 da mesma família (testado).

**O que as vistas não carregam:** papéis, `call_id`, uuids, `request_id`, blocos, repetições, perfis, ids de patch,
`cid`, grupo, nomes de família, semente e as palavras `realization`, `realizacao` e `variabilidade`.

**Varredura de vazamento:**
- **Termos sempre varridos:** os termos do Estudo B (`runner.batch.leak_terms`) mais uuids, `call_id` e `request_id`
  de todas as realizações da unidade, `pilot-01`, `realization`, `realizacao` e `variabilidade`.
- **Termos varridos só se ausentes dos textos públicos da unidade:** os papéis e os nomes de perfil. Nos textos
  públicos, uma palavra como "evaluation" pode ocorrer legitimamente.
- **Teste estrutural com textos-canário:** o construtor não escreve nenhum desses campos.

**Broker.** `BrokerEnv` não muda.
- As referências são só artefatos, lidos por `read`, que mede bytes.
- `ContrastInfo.runs` continua ("x0", "x1"); `config`, `final` e `evaluate` só conhecem x0/x1.
- O protocolo do método (§8) diz que `r1 … rk` são re-execuções da configuração de x0.

**Limitação** (tipo D8.1). Na campanha não há patch deliberado, então todo `ev:` numa vista de campanha é ρ. Um
método poderia inferir isso; M não usa. Fica declarada (D-H2.16).

## 8. Método MV: M com a política de variabilidade θ

`methods/mv.py` define as classes `MV1`, `MV2` e `MV3` (θ = 1, 2, 3), endereçáveis como `habench.methods.mv:MV2`.
O módulo só importa `habench.methods.base`, `habench.methods.m`, `habench.types` e a biblioteca padrão.

Por contraste:
1. **M congelado.** Roda `M()` (`rigor="strict"`, o valor de `repro/calibration.json`) sobre `L2Projection(env)`, uma
   vista de `env` que esconde todo artefato cuja execução não está em {x0, x1, ""}. M nunca vê as referências.
2. **Referências.** Lê os artefatos `final` de execução ∉ {x0, x1, ""}: são as referências, com k = quantas há.
3. **Política.** Para cada consulta com estados de x0 e x1 disponíveis e diferentes (divergência observada no par):
   - `n_val` = referências com estado disponível para a consulta. Referência UNAVAILABLE não conta e nunca vira
     ausência.
   - `m` = referências válidas com o estado de x1.
   - Se `m ≥ θ`, a saída é **`compativel_com_variabilidade`**. A configuração de x0 já produz, em realizações
     independentes, o estado observado em x1.
   - Senão a saída é a de M: atribuição sustentada, alternativas ou abstenção.
4. **Sem divergência ou indisponível.** Nas consultas sem divergência observada (estados iguais) ou com estado
   indisponível, a saída é a de M (`ausencia_de_mudanca` ou `informacao_insuficiente`). Nada é declarado
   determinístico, e a unanimidade das referências não é usada como prova de determinismo.
5. **Notas** (rastreabilidade), só quando há referências:
   - `refs=<n_val>`, `reproduz_x1=<m>`, `theta=<θ>`, `m_estado=<estado de M>`;
   - `referencias_insuficientes` quando `n_val < θ`: com menos referências que θ a política não pode disparar, e a
     saída de M fica, marcada como tal.

Propriedades testadas:
- Sem nenhum artefato de referência (vistas L2), MV ≡ M **byte a byte**.
- M sobre `L2Projection(L3)` ≡ M sobre L2 (saídas iguais depois de traduzir os handles `ev:` para membros de D).
- MV não importa pipeline, oráculo nem cenários.

**Estados distinguidos** (decisão 4 do pedido):

| estado | saída |
|---|---|
| divergência observada | `compativel_com_variabilidade` |
| sem divergência observada | `ausencia_de_mudanca`, de M |
| informação insuficiente | as abstenções de M; mais a nota `referencias_insuficientes` |
| atribuição sustentada | `explicacao_verificada`, de M |
| alternativas não identificáveis | `alternativas`, de M |

## 9. Pontuação

Os handles `ev:` são traduzidos para membros de D pelo `BrokerSide` (`eval.driver.translate`).

| célula de campanha | regra |
|---|---|
| `identificado`, `ambiguo`, `indeterminado`, `incompleta`, `inalterado` | `eval.score.score_query`, sem mudança (S§9.3) |
| `variabilidade` | tabela abaixo |
| `misto` | `excluido` (contado); sensibilidade: `score_query` com a célula do oráculo |

**Célula `variabilidade`.** S§9.3 fixa as três primeiras linhas; as demais são D-H2.4.

| estado | resultado |
|---|---|
| `compativel_com_variabilidade` | `correto_sustentado` |
| `ausencia_de_mudanca` | `errado` |
| `explicacao_verificada` | `errado` (falsa atribuição) |
| `alternativas` | `errado` (falsa atribuição: um conjunto de explicações) |
| `informacao_insuficiente` | `abstencao_apropriada` |
| `orcamento_esgotado`, `contrafactual_indisponivel` | `abstencao_desnecessaria` |
| `falha_de_execucao` | `falha` |

**Pares de intervenção sob ruído.** S§9.3 os manda para os efeitos médios de P§9.4 e não os pontua por consulta.
H2(ii) exige cobertura por consulta, então aqui eles são pontuados por consulta pela camada acima (D-H2.1). O efeito
médio de P§9.4 é relatado como secundário (§10).

Os exemplos EX-H2 de §18 ficam em `tests/data/h2_examples.json`.

## 10. Conjuntos de consultas e métricas

Na região de uma comparação, por braço:
- **Q_c:** alteradas com célula `identificado` ou `ambiguo` em contrastes F/M/O/X confirmatórios. X(i) e X(iii)
  não são gerados.
- **Q_inc / Q_ind:** alteradas em `incompleta` / `indeterminado` (esperado vazio, contado).
- **Q_v:** alteradas em `variabilidade`, em qualquer família.
- **Q_u:** inalteradas.
- **Q_misto:** alteradas em `misto`.

**Falsa atribuição (FA).** Saída `explicacao_verificada` ou `alternativas` numa consulta de Q_u ∪ Q_v.

**Primárias de H2:**
- **(i)** Para a unidade (grupo, perfil), `FA_u = 1` se algum dos seus contrastes N qualificados (§4) tem uma FA;
  senão 0.
  - Unidades sem N qualificado saem de (i) e são contadas.
  - Estimando: `FA(braço)` = média de `FA_u` sobre as unidades da região. `Δ_i = FA(L2) − FA(L3)`.
- **(ii)** `cob(braço) = #correto_sustentado(Q_c) / |Q_c|`: o estimador de razão de S§10.2, agregado por consulta,
  com `falha` no denominador. `Δ_ii = cob(L3) − cob(L2)`.

**Unidade do indicador de (i)** (D-H2.7). O indicador vai por (grupo, perfil), com os 3 N da unidade: é o análogo dos
3 N por grupo do Estudo B. Um indicador único com os 9 N do grupo (3 perfis × 3) saturaria em 1 nos dois braços, com
até 25 consultas alteradas por contraste, e daria `Δ_i ≈ 0` mesmo com a política funcionando. As taxas de FA por
consulta e por contraste N ficam como secundárias.

**Secundárias.** Todas relatadas com IC bootstrap por grupo e rotuladas como secundárias ou exploratórias, sem ajuste:
- **cobertura:**
  - cobertura bruta (`#categóricas(Q_c) / |Q_c|`);
  - cobertura sobre Q_u e Q_v (sob ruído, Q_u deixa de ser trivial, S§10.1);
- **riscos:** risco literal e comprometido na versão S§10.2 (Q_c ∪ Q_inc) e na de campanha (Q_c ∪ Q_inc ∪ Q_v, U3);
- **taxas de FA:** por contraste N e em todo Q_u ∪ Q_v;
- **abstenção e alternativas:**
  - abstenção por estado, motivo e adequação;
  - taxa de `alternativas`;
  - |Q_v|, |Q_misto|, |Q_ind| e contagens de inelegíveis;
- **custo:**
  - custo bruto e amortizado (avaliações, bytes lidos, contando os das referências, CPU e RSS);
  - custo monetário das referências às taxas do `pilot-01`: tradução + ACM por realização e perfil, a partir do
    ledger;
- **outros:**
  - efeito médio de P§9.4, descritivo: por consulta de Q_c, a fração das referências sob c0 com o estado de x1;
  - por perfil e por família;
  - o controle ACM isolado (§16);
  - a curva de perda de referências (§15).

**Monotonicidade (nota pré-declarada).** A política só troca saídas de M por `compativel_com_variabilidade` quando
dispara. Por consulta, então, FA(L3) ≤ FA(L2) e `correto_sustentado`(L3) ≤ `correto_sustentado`(L2) em Q_c. Logo:
- `Δ_i ≥ 0` e `Δ_ii ≤ 0` em toda amostra.
- A superioridade de (i) equivale a haver unidades discordantes suficientes: com n = 150 grupos, cerca de 4 grupos
  discordantes já rejeitam.
- A informação de (i) está no **tamanho** de `Δ_i`, e o risco de H2 está em (ii).

## 11. Região primária

Fixada aqui, antes de qualquer número de H2:
- **método:** MV_θ*, com θ* da calibração (§13), nos dois braços. MV_θ* em L2 é idêntico a M (§8), o que é verificado
  em todo contraste de cal e dev;
- **braços:** L2-R contra L3-R;
- **capacidade e orçamento:** R-A, b = 16;
- **condição:** pipeline, com os três perfis num mesmo teste e as unidades (grupo, perfil) de cada grupo juntas;
- **inferência:** por grupo.

Isso corresponde ao desenho de teste preparado (`repro/campaign_plan_test_usw2geo.yaml` e o ensaio
`schedules/rehearsal-150x5.json`): 150 textos, 3 perfis na condição pipeline, 3 referências + 2 avaliações, 5 blocos.

As demais regiões são secundárias e nunca entram na recomendação: por perfil, L2-M × L3-M, b = 64 e perda de
referências.

**Mudança em relação ao plano** (D-H2.17). R-C sai da campanha:
- As células R-C precisam de identificação sobre U (S§8.4).
- `oracle.identify` não constrói U para contrastes com patch, e todo contraste com ρ tem um (`runner.batch`,
  `PATCHED_HISTORIES`).
- As células R-C ficariam fora da verdade, então não são executadas. I_H2 fica só em R-A.

## 12. Inferência

**Elementos de S§13 usados sem mudança:**
- bootstrap pareado por grupo, `B = 2000`, PCG64(20260930), IC percentil de 95%;
- estabilidade com as sementes 20260930/31/32: se algum limite mover mais de 0,005, B = 10.000;
- valores-p R16 (`stats.sup_pvalue`, `stats.ni_pvalue`);
- `p_H2 = max(p_i, p_ii)`;
- Clopper–Pearson por grupo para eventos zero (S§13.4).

**Teste de (i):** `p_i = sup_pvalue(Δ*_i)`.

**Teste de (ii)** (U2):
- Um **evento de perda** é um grupo com alguma consulta de Q_c `correto_sustentado` em L2 e não em L3.
- Com **zero** eventos em n grupos com Q_c, `p_ii = (1 − 0,02)^n`: o bootstrap degenerado não prova perda zero
  (S§13.4). Com n = 150, `p_ii = 0,048`, que não rejeita a 0,025; seriam precisos n ≥ 183.
- Com ≥ 1 evento, `p_ii = ni_pvalue(Δ*_ii, −0,02)`.

**Não monotonicidade da regra (ii)** (pendência para o usuário, §19).
- Zero perdas não rejeitam com n = 150, enquanto poucas perdas pequenas podem rejeitar pelo bootstrap. Um resultado
  melhor pode falhar onde um pior passa.
- A regra U2 foi decidida pelo usuário e **não** é trocada aqui. A simulação (§14) a avalia **inteira**, nos dois
  ramos, e relata a probabilidade do ramo de zero eventos no cenário de planejamento.
- Também avalia, como sensibilidade não decisória, uma alternativa monótona para o usuário decidir.

**Escolha da reamostragem.** É pré-declarada e decidida pela simulação (§14). Os candidatos:
- **(A)** grupos;
- **(B)** grupos e, dentro de cada unidade reamostrada, as `k_eff` referências reamostradas com reposição. A política
  é recalculada offline a partir das saídas de M e dos estados das referências guardados na verdade.

O critério:
- **Aceitável:** cobertura do IC de 95% ≥ 0,94 para `Δ_i` e `Δ_ii`, sem deslocamento sistemático da distribuição
  bootstrap (diferença de mediana ≤ ¼ do desvio-padrão bootstrap) e erro tipo I dentro da tolerância MC.
- **Desempate:** se as duas forem aceitáveis, vale (B), que reamostra também as repetições (S§13.2).
- **Falha:** se (B) falhar, vale (A).
- **Viés esperado de (B):** reamostrar 3 referências com reposição perde referências distintas, e `m` tende a cair, o
  que dá menos disparos. O critério de deslocamento existe para pegar isso.

**Blocos temporais** (diagnóstico, não inferencial).
- Por bloco, a concordância da decisão de nível 3 com as demais realizações da unidade.
- Sensibilidade "deixa um bloco de fora": as realizações daquele bloco saem, com referências a menos ou par não
  formado, e `Δ_i` e `Δ_ii` são recalculados. Relata-se a faixa.
- Os blocos cruzam os grupos (cada bloco tem uma repetição de cada texto), então a dependência por bloco não é
  absorvida pelo bootstrap por grupo; a sensibilidade mostra o quanto pesa.

## 13. Calibração de θ (S§13.5, U3)

- **Candidatos:** θ ∈ {1, 2, 3}.
  - θ = 1 dispara mais (basta uma referência com o estado de x1); θ = 3 dispara menos.
  - "off" (sem política) é o braço L2 e **não** é candidato: L3 é, por definição do pedido, L2 + referências +
    política, e calibrar para "off" faria L3 ≡ L2 por construção.
  - "off" é relatado na tabela da varredura, como contexto.
- **Dados:** só cal (17 grupos × 3 perfis), região primária, L3-R, R-A, b = 16. Contrastes F/M/O/X/N; I fica fora,
  como nas primárias do Estudo B.
- **Critérios:**
  - **cobertura:** `cob` em Q_c (§10);
  - **risco:** o comprometido de campanha sobre Q_c ∪ Q_inc ∪ Q_v (U3). O literal de S§10.2 também é relatado.
- **Regra:**
  1. Admissíveis: os θ com risco comprometido de campanha ≤ 0,05 em cal.
  2. Entre eles, maior cobertura.
  3. Empate de cobertura: menor risco.
  4. Empate restante: **maior θ**. É o mais estrito para afirmar variabilidade (exige mais referências) e o mais
     próximo de M congelado.
  5. Sem admissível: o θ de **menor** risco comprometido de campanha (empate → maior θ), relatando o risco (análogo de
     DP-7). Como o risco com Q_v não precisa ser monótono em θ, a regra não presume que θ = 1 seja o de menor risco.
- **Saída:** `repro/calibration_h2.json`, novo; `repro/calibration.json` fica intacto.
- **Dev:** recebe θ* congelado como conferência fora da amostra.
- **Limitação:** 17 grupos de cal.

## 14. Simulação de precisão e regra de recomendação

A simulação (`eval/h2_sim.py`) usa só dev/cal e dados sintéticos.

**Modelo**, no nível consulta × referência, por (grupo, perfil):
- associações com probabilidade de presença por realização tirada das frequências nas 6 referências de dev/cal;
- consultas Q_c com efeito deliberado;
- o par de avaliação e 3 referências;
- a taxa com que M-L2 atribui mudanças de ruído a ρ, medida em dev/cal;
- a política θ*;
- efeitos de grupo (ICC) e 5 blocos temporais compartilhados entre os grupos.

O modelo permite avaliar os dois procedimentos de reamostragem (§12).

**Tamanhos.** n = 150 grupos × 3 perfis, mais a grade 100–600 como contexto. Pelo menos 1.000 réplicas nos cenários
de poder, B interno = 2000.

**Cenário de planejamento** (fixado aqui):
- redução absoluta de **5 pp** em `FA(braço)` por unidade nula;
- perda de **0,5 pp** em `cob` de Q_c, com a dispersão entre grupos estimada em dev/cal.

**Sensibilidades** (relatadas, não decisórias):
- redução de FA de 3 e 2 pp;
- perda de 0, 1,0 e 1,5 pp, e a perda estimada em dev/cal;
- ICC e variância de bloco maiores;
- a alternativa monótona para (ii) (§19).

**Nulos** para o erro tipo I, cada um com R ≥ 10.000 réplicas (tolerância MC ≈ 0,028):
- (ii) com perda = 0,02 difusa, igual entre grupos;
- (ii) com perda = 0,02 concentrada em poucos grupos, com eventos observados e bootstrap não degenerado. Este é o
  caso que manda em (ii);
- (i) com Δ = 0.

**Relatos obrigatórios:**
- poder de (i), de (ii) e de H2;
- P(ramo de zero eventos de (ii));
- cobertura dos IC de (A) e (B) e o deslocamento;
- erro tipo I MC com IC.

**Regra de recomendação**, escrita antes de rodar:
- **H2 confirmatória** no Estudo C, com α = 0,025 unilateral e pré-registrada antes da abertura do teste, se e só se:
  - poder(i) ≥ 0,80 **e** poder(ii) ≥ 0,80, no cenário de planejamento, com n = 150 e a regra U2 completa;
  - **e** o erro tipo I MC ≤ 0,025 + 1,96·√(0,025·0,975/R) em **todo** nulo.
- **Senão**, recomendar H2 como **estimativa exploratória** antes do teste, sem alegação confirmatória.
- A classificação não é escolhida depois de observar resultados confirmatórios.

## 15. Matriz de execução

Todas as execuções são isoladas (`env.rpc.run_isolated`, com o hook de auditoria), uma por (contraste, vista,
capacidade, orçamento, método), em `/home/vinicius/hab-data/h2/runs/<partição>/<lote>/<cid>/`.

| lote | contrastes | células |
|---|---|---|
| cal (`h2-cal-v1`) | pipeline e controle ACM isolado | M@L2-R b16; MV1@L2-R b16 (identidade); MV1, MV2, MV3@L3-R b16 |
| dev (`h2-dev-v1`) | pipeline e controle | M@L2-R b16; MV_θ*@L2-R b16 (identidade); MV_θ*@L3-R b16; M@L2-M e MV_θ*@L3-M b16; M@L2-R e MV_θ*@L3-R b64 |
| dev, I_H2 (perda de referências) | amostra semeada de 20% das unidades de pipeline, todos os seus contrastes | MV_θ*@L3-R b16 com k ∈ {2, 1, 0} referências (subconjunto semeado das k_eff) |

**Conferências em lote:**
- MV@L2 ≡ M@L2 byte a byte;
- a parte de M dentro de MV@L3 ≡ M@L2, depois de traduzir handles;
- a política recalculada offline é igual às saídas reais de MV;
- zero vazamentos;
- nenhuma vista de teste;
- listagem do Estudo B idêntica antes e depois.

## 16. Controles e diagnósticos

- **ACM isolado (controle negativo).**
  - A entrada é a mesma em todas as realizações. O piloto não teve nenhuma variação de nível 2 (0/60 unidades), então
    o esperado é não haver ρ e ter FA = 0 e `Δ = 0`.
  - É relatado à parte e não entra nas primárias.
  - Nesta condição não há tradução: `translation_en` = o texto enviado (D-H2.12).
- **Determinismo.** O replay offline das realizações é determinístico (testado). O mesmo lote rodado duas vezes dá os
  mesmos hashes de verdade, vistas e saídas (smoke de 2 grupos).
- **Reprodução.** Verdade, vistas e execuções de 2 grupos são reconstruídas e tudo é reanalisado; os hashes batem com
  os do manifesto `repro/h2_manifest.json`.

## 17. Diferenças em relação ao SPEC e aos protocolos (D-H2.x)

| id | diferença | onde |
|---|---|---|
| D-H2.1 | Pares de intervenção sob ruído pontuados por consulta (S§9.3 os manda a P§9.4). Necessário para H2(ii); P§9.4 fica como secundário. | §9 |
| D-H2.2 | ρ: patch que troca o conteúdo de E_a pelo de E_b, marcado semissintético (regra do `CLAUDE.md`) e também `realization_swap`. | §3 |
| D-H2.3 | Células `variabilidade` (pela regra F* = {{ρ}}) e `misto`. | §6 |
| D-H2.4 | Linhas de `variabilidade` que S§9.3 não fixa (alternativas, abstenções, falha). | §9 |
| D-H2.5 | N de campanha: N(c) real como N(a) + ρ; regra de qualificação do nulo sob ruído. | §4 |
| D-H2.6 | Famílias sem patch deliberado; X(ii)-campanha sem patch nem cota de formas. | §4 |
| D-H2.7 | FA em Q_u ∪ Q_v; indicador de (i) por (grupo, perfil). | §10 |
| D-H2.8 | Risco da calibração de θ com Q_v (U3). | §13 |
| D-H2.9 | Regra de eventos zero de (ii) (U2) e sua não monotonicidade (pendente, §19). | §12 |
| D-H2.10 | Reamostragem (A) ou (B) escolhida pela simulação; blocos como diagnóstico. | §12 |
| D-H2.11 | L3 ≠ L2 na campanha. D7.4 / `views/profiles.py` (L3 = L2) seguem valendo no núcleo determinístico. | §7 |
| D-H2.12 | `translation_en` e `submitted_text` por execução nas vistas de campanha; no controle ACM isolado, `translation_en` = texto enviado. | §7, §16 |
| D-H2.13 | Base x0 = V1 (configuração do Estudo B), não a configuração V2 de produção. | §4 |
| D-H2.14 | Grupo de campanha com um medicamento (o representativo), com efeito sobre as famílias sensíveis ao tamanho. | §1, §4 |
| D-H2.15 | Chaves candidatas sobre E_a ∪ E_b. | §5 |
| D-H2.16 | Limitação: todo `ev:` de campanha é ρ (inferível). | §7 |
| D-H2.17 | R-C fora da campanha (sem U para contrastes com patch); I_H2 só em R-A. | §11 |
| D-H2.18 | Emulação 3 + 2 a partir do piloto 6 + 4 por um sorteio semeado. | §2 |

## 18. Exemplos EX-H2 (`tests/data/h2_examples.json`)

**Pontuação:**

| id | célula | saída | resultado |
|---|---|---|---|
| EX-H2-01 | `variabilidade` | `compativel_com_variabilidade` | `correto_sustentado` |
| EX-H2-02 | `variabilidade` | `ausencia_de_mudanca` | `errado` |
| EX-H2-03 | `variabilidade` | `explicacao_verificada` {{ρ}} | `errado` |
| EX-H2-04 | `variabilidade` | `alternativas` {{ρ}}, {{ent_thr}} | `errado` |
| EX-H2-05 | `variabilidade` | `informacao_insuficiente` | `abstencao_apropriada` |
| EX-H2-06 | `variabilidade` | `orcamento_esgotado` | `abstencao_desnecessaria` |
| EX-H2-07 | `variabilidade` | `contrafactual_indisponivel` | `abstencao_desnecessaria` |
| EX-H2-08 | `variabilidade` | `falha_de_execucao` | `falha` |
| EX-H2-09 | `misto` | qualquer | `excluido` |
| EX-H2-10 | `identificado` (deliberado) | `compativel_com_variabilidade` | `errado` (S§9.3) |
| EX-H2-11 | `inalterado` | `compativel_com_variabilidade` | `nao_comprometido` (S§9.3) |

**Política de MV:**

| id | situação | saída |
|---|---|---|
| EX-H2-12 | alterada, `m = 2`, θ = 2 | `compativel_com_variabilidade`, notas `refs=3`, `reproduz_x1=2`, `theta=2` |
| EX-H2-13 | alterada, `m = 1`, θ = 2 | a saída de M, com notas |
| EX-H2-14 | alterada, `n_val = 1 < θ = 2` | a saída de M, com nota `referencias_insuficientes` |
| EX-H2-15 | referência UNAVAILABLE para a consulta | não conta em `n_val` nem em `m` |
| EX-H2-16 | inalterada | `ausencia_de_mudanca` de M; a política não dispara |
| EX-H2-17 | vista sem referências | saídas byte-idênticas às de M |

## 19. Pendências para o usuário (não resolvidas aqui)

1. **Regra (ii) de U2.**
   - A regra não é monótona (§12).
   - Com n = 150 nenhuma regra que proteja contra perda concentrada em poucos grupos rejeita com zero eventos: são
     precisos n ≥ 183.
   - A simulação mede o impacto. A troca da regra é decisão do usuário.
2. **Inclusão no manifesto.** A inclusão dos arquivos de H2 em `release.MANIFEST_FILES` e da §6 no pré-registro do
   Estudo C cabe à sessão principal.
3. **Contrastes de teste.** A geração dos contrastes de teste com níveis selados só pode ocorrer depois da abertura do
   Estudo B, pela sessão principal.
