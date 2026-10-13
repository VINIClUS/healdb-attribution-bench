# Adendo H2 ao SPEC (v0.3-H2): L3 com referências e o teste composto H2 na campanha

**Status:** especificação da fase H2 (lead ι), escrita **antes** de qualquer número de H2. Branch `lead-iota`.
Revista por um subagente de contexto novo em 2026-10-13. Os achados entraram nesta versão, ainda antes de qualquer
número de H2: §§2, 3, 5, 7, 8, 10, 12, 13 e 14 e D-H2.19–21. Os que dependem do usuário estão em §19.
Proposta para revisão da sessão principal e auditoria independente. Não altera `docs/SPEC.md`,
`docs/decisoes.md`, `docs/deviations.md` nem os protocolos, que estão congelados no manifesto P4. Toda diferença
em relação a eles está listada em §17 (D-H2.x), para a sessão principal decidir se entra em `deviations.md`.

**Acréscimos depois da auditoria** (`docs/auditorias/h2_iota.md`, 2026-10-13). Só registram o que já estava
implementado e executado; nenhuma regra, número ou classificação muda:
- a errata da base em §4 (achado A-6);
- D-H2.22 em §14.3 (A-1);
- D-H2.23 e D-H2.24 em §7 (A-3, A-4).

Cada acréscimo está marcado no texto.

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

**Orientação do par no teste (Estudo C).** O mesmo procedimento (`campaign.realizations.emulate`, a mesma semente)
se aplica às unidades do teste: as 3 referências entram todas, e o par ordenado (E_a, E_b) é o sorteio semeado das 2
avaliações, gravado do lado da verdade. A orientação nunca segue a ordem de repetição ou de bloco: x0 seria sempre a
realização mais antiga, o que acrescentaria uma deriva temporal que a emulação não tem.

## 3. O patch de realização ρ (U1)

- **Igualdade.** E_a e E_b são iguais se `level2_canonical(E_a) == level2_canonical(E_b)`. A mesma regra vale nos
  três lugares em que a igualdade importa:
  1. ρ entra em D;
  2. os bytes de `acm_response` nas vistas;
  3. os `hashes` das vistas.
- **ρ.** Se E_a ≠ E_b no nível 2, ρ é um `Patch` com um `JsonEdit(med, (k,), E_b[k])` (valor congelado) para cada
  chave de topo k ≠ `ResponseMetadata` cujo valor canônico difere. Na prática k é `Entities`.
  - **Conjuntos de chaves diferentes.** O par fica **não formado** (contado). Uma chave presente em E_a e ausente em
    E_b não é representável, porque `apply_edits` só atribui valores. A situação inversa seria representável, mas é
    recusada também, pela simetria da regra.
  - **`ModelVersion` nunca é editada.** As chaves CM embutem a versão do modelo (`acm:<ModelVersion>`), então uma
    troca de versão tornaria alterada toda consulta CM. P§9.3 manda tratar uma versão nova como outro estrato, não
    misturado ao nulo da mesma versão. Por isso, se alguma realização disponível do sorteio (o par ou uma referência)
    tem `ModelVersion` diferente da de E_a, a unidade fica **não formada** (`mixed_model_version`, contada; D-H2.20).
    O piloto tem uma só versão (3.3.0.20251001), então a regra não muda nada em dev/cal.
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

**Errata (depois da auditoria, A-6).** A redação acima é estreita demais. A base é V1, mas as famílias M e
`I/declared_trait` partem do nível de origem do gerador do Estudo B: `map` em M e `trait` em `I/declared_trait`. É o
comportamento dos geradores do Estudo B, e foi o implementado e executado: 379 dos 2.903 contrastes de cal e dev. As
finais das referências usam o h_∅ de cada contraste. Nada mudou no código.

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
  - partição, grupo, medicamento, condição e perfil;
  - os `call_id` de E_a e E_b;
  - os `call_id` das referências sorteadas, ordenados.
- Sem a marca, o mesmo candidato sem ρ teria o mesmo `cid` em perfis, pares ou controles diferentes, e o runner
  reaproveitaria verdade, vistas e saídas de outra unidade.
- A meta de verdade guarda os SHA-256 do nível 2 de E_a, E_b e das referências, e o runner recusa reaproveitar uma
  verdade cuja marca não confere.
- Teste: nenhum `cid` repetido no lote, e o mesmo candidato em dois perfis dá `cid`s distintos.

## 5. Consultas

- **Chaves candidatas.** A união das chaves candidatas de E_a e de E_b, sob os níveis de `map` de h_∅ e h_D
  (D-H2.15). A regra do Estudo B (`scenarios.queries.candidate_keys`) já inclui as chaves presentes nas finais de h_∅
  e de h_D (portanto as presentes sob E_b) e as chaves candidatas, presentes ou não, da evidência base E_a. A união
  acrescenta as chaves candidatas de E_b que não estão presentes em nenhuma das duas finais: códigos que só E_b
  propõe e que nenhuma configuração aprova.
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
- Os rótulos de execução são opacos, `r1 … rk`, na ordem do HMAC dos `call_id` (chave por vista). Não carregam
  bloco, repetição, papel nem horário.
- Os artefatos de x0 e x1 são **byte-idênticos** entre L2 e L3 da mesma família (testado).

**O que as vistas não carregam:** papéis, `call_id`, uuids, `request_id`, blocos, repetições, perfis, ids de patch,
`cid`, grupo, nomes de família, semente e as palavras `realization`, `realizacao` e `variabilidade`.

**Varredura de vazamento:**
- **Termos sempre varridos:**
  - os termos do Estudo B (`runner.batch.leak_terms`);
  - uuids, `call_id` e `request_id` de todas as realizações da unidade;
  - o vocabulário da campanha: `pilot-01`, `realization`, `realizacao`, `variabilidade`, `campaign_origin`,
    `realization_swap`, `null_qualified` e `reference_states`;
  - os nomes estruturais de perfil e de condição, que nenhum texto natural contém: `commercial_t0`, `open_weights`,
    `acm_isolated`, `full_pipeline` e `translation_isolated`.
- **Termos varridos só se ausentes dos textos públicos da unidade:** as palavras de língua natural `reference`,
  `evaluation` e `commercial`, que podem ocorrer legitimamente numa tradução.
- **Teste estrutural com textos-canário:** o construtor não escreve nenhum desses campos.

**Broker.** `BrokerEnv` não muda.
- As referências são só artefatos, lidos por `read`, que mede bytes.
- `ContrastInfo.runs` continua ("x0", "x1"); `config`, `final` e `evaluate` só conhecem x0/x1.
- O protocolo do método (§8) diz que `r1 … rk` são re-execuções da configuração de x0.

**Limitação** (tipo D8.1). Na campanha não há patch deliberado, então todo `ev:` numa vista de campanha é ρ. Um
método poderia inferir isso; M não usa. Fica declarada (D-H2.16).

**Limitações declaradas depois da auditoria** (A-3 e A-4). O código e os números não mudam.
- **Canais laterais do isolamento** (D-H2.23).
  - O hook do núcleo congelado (`views/isolation.py`) não nega `os.stat`. No processo do método dá para testar a
    existência e o tamanho de arquivos da verdade, como `truth/<p>/campaign_views/<vid>.json`.
  - Toda entrada de `sys.path` é legível. Se o runner é lançado da raiz do repositório, isso inclui `docs/` e
    `repro/`, com `repro/corpus_groups.csv` (medicamento → grupo).
  - Nenhum desses canais entrega papel, bloco, repetição, `call_id` ou rótulo, e M e MV não os usam.
  - Os lotes da campanha de teste rodam com o cwd fora do repositório ou com `python -P`. Negar `os.stat` sob a raiz
    da verdade muda o núcleo congelado e cabe à sessão principal (§19).
- **Condição inferível** (D-H2.24).
  - No controle ACM isolado, `translation_en` = `submitted_text` (D-H2.12). No pipeline, `submitted_text` =
    `pipeline_acm_text(translation_en)`. Um método distingue as condições pela igualdade dos dois artefatos.
  - O perfil pode transparecer no estilo da tradução. O rótulo não aparece nos bytes.
  - O controle fica fora das primárias, e M e MV não usam essa informação.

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

**Leitura de P§9.2.** P§9.2 pede não criar "rótulos categóricos a partir de poucas chamadas" e ampliar a região de
inconclusão quando as chamadas são insuficientes. A política é lida assim:
- **Ao disparar**, MV troca uma atribuição causal (V/A de M) por `compativel_com_variabilidade`. Essa saída afirma só
  que a configuração de x0 já produziu o estado de x1 em ≥ θ realizações independentes, e não aponta causa. Uma única
  testemunha basta para essa afirmação de existência, que não é uma estimativa de probabilidade de presença.
- **Ao não disparar**, a saída de M fica, inclusive quando `n_val < θ` (só a nota `referencias_insuficientes`
  marca). Esse é o desenho aprovado no plano (EX-H2-14, EX-H2-17).
- **Tensão registrada.** Pelo SPEC, `compativel_com_variabilidade` é estado categórico (S§10.2), e θ = 1 cria esse
  rótulo a partir de uma chamada. A alternativa de abster (`informacao_insuficiente`) quando `n_val < θ` segue a
  letra de P§9.2, mas troca coberturas de Q_c por abstenções. As duas leituras ficam para o usuário (§19).
- **Prazo.** Qualquer restrição dos candidatos de θ só pode ser fixada **antes** do lote de cal, nunca depois de ver a
  varredura.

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
  - **Falha nunca é "sem FA"** (D-H2.21). Se alguma consulta de Q_u ∪ Q_v de um N qualificado da unidade tem
    resultado `falha` (execução com erro, saída ausente ou inválida) em qualquer dos dois braços, a unidade sai de
    (i) e é contada. Contá-la como `FA_u(L3) = 0` inflaria `Δ_i`. Abstenções legítimas (orçamento, informação
    insuficiente) não são falha e ficam.
  - Estimando: `FA(braço)` = média de `FA_u` sobre as unidades da região. `Δ_i = FA(L2) − FA(L3)`.
- **(ii)** `cob(braço) = #correto_sustentado(Q_c) / |Q_c|`: o estimador de razão de S§10.2, agregado por consulta,
  com `falha` no denominador. `Δ_ii = cob(L3) − cob(L2)`.

**Unidade do indicador de (i)** (D-H2.7). O indicador vai por (grupo, perfil), com os 3 N da unidade: é o análogo dos
3 N por grupo do Estudo B. Um indicador único com os 9 N do grupo (3 perfis × 3) saturaria em 1 nos dois braços, com
até 25 consultas alteradas por contraste, e daria `Δ_i ≈ 0` mesmo com a política funcionando. As taxas de FA por
consulta e por contraste N ficam como secundárias.
- **Atenuação possível, a medir.** O mesmo argumento vale, em menor grau, para `FA_u`: é um OU sobre até 3 × 25
  consultas, e `FA_u(L3)` só cai a 0 se a política dispara em **todas** as consultas da unidade com FA. Com várias
  associações instáveis por texto, `Δ_i` por unidade pode ser pequeno mesmo com a política acertando a maioria das
  consultas. Os lotes de dev/cal medem isso.
- **Indicador literal do pedido**, relatado ao lado (secundário): a fração de grupos com ≥ 1 FA entre todos os seus
  N qualificados, nos dois braços, com o limite superior exato de Clopper–Pearson por grupo (S§13.4) para L3.

**Secundárias.** Todas relatadas com IC bootstrap por grupo e rotuladas como secundárias ou exploratórias, sem ajuste:
- **cobertura:**
  - cobertura bruta (`#categóricas(Q_c) / |Q_c|`);
  - cobertura sobre Q_u e Q_v (sob ruído, Q_u deixa de ser trivial, S§10.1);
- **riscos:** risco literal e comprometido na versão S§10.2 (Q_c ∪ Q_inc) e na de campanha (Q_c ∪ Q_inc ∪ Q_v, U3);
- **taxas de FA:** por contraste N e em todo Q_u ∪ Q_v; o indicador literal por grupo (acima);
- **eventos raros ou zero** (S§13.4; v1.0 §4.5): limite superior exato de Clopper–Pearson por grupo, α = 0,025, para
  a fração de grupos com FA em L3 e para a do controle ACM isolado;
- **abstenção e alternativas:**
  - abstenção por estado, motivo e adequação;
  - taxa de `alternativas`;
  - |Q_v|, |Q_misto|, |Q_ind| e contagens de inelegíveis;
- **custo:**
  - custo bruto e amortizado (avaliações, bytes lidos, contando os das referências, CPU e RSS);
  - custo monetário das referências às taxas do `pilot-01` (US$ reais por chamada no resumo de execução de
    `analysis.json`, que vem do ledger): tradução + ACM por realização de pipeline e ACM por realização isolada, por
    perfil, no lote e no desenho de teste (150 textos × 3 referências);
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
- **O nulo de (i) é validado estruturalmente.** Sob H0 de (i) (`Δ_i = 0` na população), a monotonicidade por unidade
  obriga `FA_u(L3) = FA_u(L2)` em toda unidade, então `Δ*_i ≡ 0`, o ramo é "identidade" e `p_i = 1`: o erro tipo I
  de (i) é 0 por construção, e a simulação só o confere como sanidade. Os dois braços partilham as saídas de M (o
  mesmo par, M determinístico), sem ruído de execução independente entre eles.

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
- Os dois ramos testam estimandos diferentes: o de zero eventos limita a **fração de grupos com evento** (< 2%); o
  bootstrap compara a **diferença de cobertura por consulta** com −0,02.
- O v1.0 §4.5 aplica limites exatos a toda taxa de erro "com 0 ou poucos eventos"; U2 cobre só o caso de zero
  eventos. Estender U2 a poucos eventos é decisão do usuário (§19).
- A regra U2 foi decidida pelo usuário e **não** é trocada aqui. A simulação (§14) a avalia **inteira**, nos dois
  ramos, e relata a probabilidade do ramo de zero eventos.
- **Alternativa monótona** (sensibilidade não decisória, definida aqui): o limite exato por grupo de S§13.4 aplicado
  a todo número de eventos, `p_ii^mono = P(Bin(n, 0,02) ≤ e)`, com e = grupos com evento de perda entre os n grupos
  com Q_c. É monótona em e (mais eventos, p maior) e coincide com U2 em e = 0. Com n = 150 nunca rejeita a 0,025.

**Escolha da reamostragem.** É pré-declarada e decidida pela simulação (§14). Os candidatos:
- **(A)** grupos;
- **(B)** grupos e, dentro de cada unidade (grupo, perfil) reamostrada, as suas `k_eff` referências reamostradas com
  reposição.
  - **Contagem por multiplicidade:** a referência sorteada duas vezes conta duas vezes em `m*`.
  - A política é recalculada offline a partir das saídas de M e dos estados das referências guardados na verdade. O
    par não é reamostrado, porque define o contraste.

Relação com S§13.2: "na campanha real, a reamostragem também preserva os blocos temporais: os blocos são
reamostrados dentro dos grupos". Cada referência está num bloco próprio, então (B) é a forma implementável dessa
regra para as referências. Nem (A) nem (B) reamostra os blocos do par.

**Efeito de (B) sobre o disparo.** Com contagem por multiplicidade, `E[m*] = m`, mas o disparo `[m* ≥ θ]` muda nos
dois sentidos:
- m = 1 e θ = 1: dispara com probabilidade 19/27, contra 1 na amostra;
- m = 2 e θ = 3: dispara com probabilidade 8/27, contra 0.

A distribuição bootstrap de (B) pode, portanto, se deslocar em relação à estimativa. O critério de deslocamento abaixo
existe para isso e não é afrouxado depois da simulação.

O critério:
- **Aceitável**, as três condições juntas:
  - cobertura do IC de 95% ≥ 0,94 para `Δ_i` e para `Δ_ii`;
  - sem deslocamento sistemático: |média das réplicas de (mediana(Δ*) − Δ̂)| ≤ ¼ da média das réplicas de dp(Δ*),
    para `Δ_i` e `Δ_ii`;
  - erro tipo I dentro da tolerância MC em todo nulo (§14).
- **Desempate:** se as duas forem aceitáveis, vale (B), que é a forma implementável de S§13.2.
- **Falha:** se (B) falhar, vale (A).
- As coberturas, as larguras e os deslocamentos de (A) e de (B) são relatados nos dois casos.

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
  5. Sem admissível: o θ **mais estrito**, θ = 3, relatando o seu risco. É o análogo de DP-7, em que o Estudo B
     recai sobre M estrito, e segue a "regra global conservadora" do pedido: exige mais referências antes de afirmar
     variabilidade e é o mais próximo de M congelado. A regra não escolhe o θ de menor risco, que com Q_v no risco
     pode ser o mais permissivo.
- **Saída:** `repro/calibration_h2.json`, novo; `repro/calibration.json` fica intacto.
- **Dev:** recebe θ* congelado como conferência fora da amostra.
- **Sensibilidade a novo sorteio** (relatada, não decisória). θ* vem de um único sorteio de referências. A varredura
  é refeita offline com as referências re-sorteadas entre as 6 do piloto (par fixo, as saídas de M fixas, estados sob
  c0 das 6 referências calculados offline). Relata-se a distribuição de θ* sobre os re-sorteios. O mesmo cálculo dos
  estados das 6 referências alimenta a simulação (§14).
- **Limitação:** 17 grupos de cal.

## 14. Simulação de precisão e regra de recomendação

A simulação (`eval/h2_sim.py`) usa só dev/cal e dados sintéticos. Tudo o que segue é fixado **antes** de rodá-la e
não muda depois de ver os resultados. Se um nulo falhar a tolerância, a regra dá "exploratória": esse é um desfecho
legítimo, não um defeito a corrigir.

### 14.1 Gerador (nível consulta × referência)

**Moldes.** Os grupos de dev ∪ cal na condição pipeline, região primária (§11), com o θ* calibrado. Cada grupo-molde
traz as suas unidades (grupo, perfil) e, por unidade:
- as consultas nulas de (i), com: M atribui (V/A) ou não; diverge ou não; `π_q`;
- as consultas de Q_c, com: M cobre (`correto_sustentado`) ou não; `π_q` (toda consulta de Q_c diverge);
- se a unidade sai de (i) por `falha` (D-H2.21).

**`π_q`** é a probabilidade de uma referência reproduzir, sob c0, o estado de x1 da consulta. Estima-se pelas 6
referências do piloto da unidade (não só as 3 sorteadas), com estados sob c0 calculados offline e suavização de
Jeffreys: `π_q = (c_q + ½) / (n_q + 1)`, com c_q referências com o estado de x1 entre as n_q disponíveis.

**Uma réplica** com n grupos:
1. sorteia n grupos-moldes de dev ∪ cal com reposição. Os três perfis de um molde vão juntos, o que preserva a
   dependência entre perfis e a heterogeneidade entre grupos observadas;
2. por unidade:
   - o par não se forma com a probabilidade observada em dev/cal (a unidade sai);
   - cada uma das 3 referências fica indisponível com a probabilidade observada em dev/cal;
3. por unidade, distribui os 5 blocos do desenho de teste: uma permutação semeada dos blocos 1–5 entre as 3
   referências e as 2 avaliações;
4. por referência r e consulta q, sorteia o estado: reproduz x1 com probabilidade
   `σ(logit π'_q + u_g + v_b(r))`, em que:
   - `π'_q` é `π_q` depois do ajuste do cenário (§14.2);
   - `u_g ~ N(0, σ_u²)` é um efeito de grupo comum às consultas e aos perfis do grupo;
   - `v_b ~ N(0, σ_v²)` é um efeito de bloco, comum a todos os grupos da réplica;
5. aplica a política θ* (contagem com multiplicidade em (B)), recalcula `FA_u(L3)` e as coberturas, e roda o teste
   H2 completo (`eval.h2.h2_test`) com (A) e com (B). As tabelas de sorteio de (B) saem dos estados sorteados.

As saídas de M (atribui, cobre, falha) vêm dos moldes, então a taxa com que M-L2 atribui mudanças de ruído a ρ é a
medida em dev/cal.

**Parâmetros de base:**
- `σ_u = 0`: a heterogeneidade entre grupos é a dos moldes;
- `σ_v` estimado em dev/cal pelo método dos momentos: desvio-padrão, entre os 10 blocos do piloto, do logit da fração
  de referências com o estado de x1 (consultas de Q_c e nulas), menos a variância binomial esperada, com piso 0.

### 14.2 Cenários e mapeamento dos efeitos

O efeito de um cenário é imposto por um deslocamento comum `s` no logit de `π_q` de um conjunto de consultas,
resolvido por bissecção sobre a esperança exata, com `u_g = v_b = 0`:
- `P(dispara) = P(Bin(k, π) ≥ θ*)`;
- `E[Δ_i]` = média, sobre as unidades nulas dos moldes, de `[FA_u(L2) = 1] · Π_{q atribuída e divergente}
  P(dispara_q)`; uma unidade com uma consulta atribuída sem divergência nunca é corrigida;
- `E[Δ_ii]` = −Σ_{q ∈ Q_c coberta} P(dispara_q) / |Q_c|.

Os cenários:
- **(i), redução de FA:** `s_i` aplicado às consultas nulas atribuídas e divergentes. Os alvos são `E[Δ_i]` = 0,05
  (planejamento) e 0,03 e 0,02 (sensibilidades).
  - Se o alvo não é atingível com `s → +∞`, o cenário é **inviável**. É relatado assim, e o poder de (i) fica 0 nesse
    cenário.
- **(ii), perda de cobertura:** `s_ii` aplicado às consultas de Q_c cobertas.
  - Os alvos são `E[Δ_ii]` = −0,005 (planejamento) e −0,010, −0,015 e a perda estimada em dev/cal (sensibilidades).
  - O deslocamento comum preserva a dispersão de `π_q` entre grupos e consultas observada em dev/cal.
- **Perda 0:** `π'_q = 0` nas consultas de Q_c cobertas. Nesse cenário a política nunca dispara em Q_c, não há evento
  de perda e `p_ii = 0,98^n`. Com n = 150 isso dá 0,048, então **poder(ii) = 0 por construção**. O valor é relatado
  analiticamente e conferido na simulação (D-H2.19).

### 14.3 Nulos para o erro tipo I

Cada nulo tem R ≥ 10.000 réplicas, com B = 2000 e n = 150. A tolerância é `0,025 + 1,96·√(0,025·0,975/R)`, ou 0,0281
com R = 10.000.

- **(ii) difuso.** Toda consulta coberta de Q_c dispara com a mesma probabilidade `λ = 0,02 / ĉ`, em que ĉ é a
  cobertura média de L2 nos moldes. O π comum é resolvido por `P(Bin(3, π) ≥ θ*) = λ`. Assim `E[Δ_ii]` = −0,02.
- **(ii) concentrado** (o que manda em (ii)):
  - Em cada réplica, cada grupo é **vulnerável** independentemente, com probabilidade K/n. O conjunto vulnerável
    muda a cada réplica.
  - Nos grupos vulneráveis, toda consulta coberta de Q_c dispara com probabilidade `λ_K = 0,02 · n / (K · ĉ)`; nos
    demais, nunca. Assim `E[Δ_ii]` = −0,02.
  - **Grade:** K ∈ {K_min, 6, 12, 25, 50}, com `K_min = ⌈0,02 · n / ĉ⌉`, o menor K em que `λ_K ≤ 1`, ou seja, em
    que a perda de 2 pp é atingível. Com ĉ ≈ 0,89 e n = 150, K_min = 4.
  - "Todo nulo" quer dizer **cada** K da grade.
- **(i) com Δ = 0.** `π'_q = 0` nas consultas nulas atribuídas. É validado estruturalmente (§10): `p_i = 1` em toda
  réplica. A simulação só confere.

Nos nulos de (ii), (i) fica no cenário de planejamento, e o erro tipo I medido é o do componente (ii): a fração de
réplicas com `p_ii ≤ 0,025`. Pela interseção-união, o erro tipo I de H2 não passa do de cada componente.

**Implementação dos nulos de (ii)** (D-H2.22, acréscimo depois da auditoria, A-1).
- A execução decisória usou a forma marginal da decisão 1 de `simulacao_h2.md` §1. O π comum é resolvido sobre a
  mistura de disponibilidade Bin(3, 1 − q), e o logit é corrigido pelo efeito de bloco para que E[σ(l + v_b)] = π.
  Assim a perda realizada fica em 0,02.
- A forma literal acima rodou depois, com os mesmos tamanhos e sementes
  (`repro/analysis/h2_precision_sim_literal.json`). Dá a mesma classificação (`simulacao_h2.md` §10).

### 14.4 Tamanhos, sensibilidades e relatos

**Tamanhos:**
- n = 150 grupos × 3 perfis;
- a grade n ∈ {100, 200, 300, 400, 600} como contexto, só de poder (R = 1.000);
- cenários de poder com R ≥ 1.000 e B = 2000.

**Sensibilidades** (relatadas, não decisórias):
- as reduções de FA de 3 e 2 pp e as perdas de 0, 1,0, 1,5 pp e a de dev/cal (§14.2);
- ICC maior: `σ_u` ∈ {0,5, 1,0};
- blocos: `σ_v` × 2 e `σ_v` + 0,5;
- a alternativa monótona para (ii) (§12): poder e erro tipo I de `p_ii^mono`, com os mesmos nulos.

**Relatos obrigatórios:**
- poder de (i), de (ii) e de H2, com (A) e com (B);
- P(ramo de zero eventos de (ii));
- para (A) e para (B): cobertura e largura dos IC de `Δ_i` e de `Δ_ii` em torno do valor verdadeiro do cenário (a
  esperança exata do §14.2) e o deslocamento (§12);
- o erro tipo I MC de cada nulo, com IC de Clopper–Pearson;
- os parâmetros estimados (`π_q`, ĉ, `σ_v`, as taxas de falha e de par não formado) e os deslocamentos `s` resolvidos.

### 14.5 Regra de recomendação

Escrita antes de rodar:
- **H2 confirmatória** no Estudo C, com α = 0,025 unilateral e pré-registrada antes da abertura do teste, se e só se:
  - poder(i) ≥ 0,80 **e** poder(ii) ≥ 0,80, no cenário de planejamento, com n = 150, a regra U2 completa e o
    procedimento de reamostragem escolhido pelo critério do §12;
  - **e** o erro tipo I MC ≤ 0,025 + 1,96·√(0,025·0,975/R) em **todo** nulo do §14.3.
- **Senão**, recomendar H2 como **estimativa exploratória** antes do teste, sem alegação confirmatória.
- O cenário de planejamento decisivo é o aprovado no plano (perda de 0,5 pp; D-H2.19). O cenário literal do pedido
  ("sem perda de cobertura esperada") dá poder(ii) = 0 com n = 150 (§14.2) e é relatado ao lado, com a classificação
  que implicaria.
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
| D-H2.9 | Regra de eventos zero de (ii) (U2) e sua não monotonicidade (pendente, §19). U2 cobre zero eventos; v1.0 §4.5 aplica limites exatos a "0 ou poucos eventos". | §12 |
| D-H2.10 | Reamostragem (A) ou (B) escolhida pela simulação; (B) é a forma implementável, para as referências, da reamostragem de blocos dentro dos grupos de S§13.2; o par não é reamostrado; blocos do par como diagnóstico. | §12 |
| D-H2.11 | L3 ≠ L2 na campanha. D7.4 / `views/profiles.py` (L3 = L2) seguem valendo no núcleo determinístico. | §7 |
| D-H2.12 | `translation_en` e `submitted_text` por execução nas vistas de campanha; no controle ACM isolado, `translation_en` = texto enviado. | §7, §16 |
| D-H2.13 | Base x0 = V1 (configuração do Estudo B), não a configuração V2 de produção. As famílias M e `I/declared_trait` partem do nível de origem do gerador do Estudo B (errata depois da auditoria, A-6). | §4 |
| D-H2.14 | Grupo de campanha com um medicamento (o representativo), com efeito sobre as famílias sensíveis ao tamanho. | §1, §4 |
| D-H2.15 | Chaves candidatas sobre E_a ∪ E_b: acrescenta as chaves candidatas de E_b ausentes das duas finais. | §5 |
| D-H2.16 | Limitação: todo `ev:` de campanha é ρ (inferível). | §7 |
| D-H2.17 | R-C fora da campanha (sem U para contrastes com patch); I_H2 só em R-A. | §11 |
| D-H2.18 | Emulação 3 + 2 a partir do piloto 6 + 4 por um sorteio semeado; no teste, o par é orientado pelo mesmo sorteio. | §2 |
| D-H2.19 | Cenário de planejamento de (ii) com perda de 0,5 pp, aprovado com o plano (2026-10-13). O pedido diz literalmente "sem perda de cobertura esperada"; nesse cenário poder(ii) = 0 com n = 150 por construção (U2), relatado ao lado. | §14 |
| D-H2.20 | Unidade com `ModelVersion` misto (par ou referência) não formada e contada; ρ nunca edita `ModelVersion` (P§9.3). | §3 |
| D-H2.21 | Em (i), unidade com `falha` numa consulta nula, em qualquer braço, sai e é contada (nunca lida como "sem FA"). | §10 |
| D-H2.22 | Depois da auditoria (A-1): os nulos de (ii) da execução decisória usam a forma marginal (`--null-marginal`, `simulacao_h2.md` §1, decisão 1), não a literal; a literal roda ao lado. | §14.3 |
| D-H2.23 | Depois da auditoria (A-3): canais laterais do isolamento (`os.stat`, `sys.path`) sem rótulo, declarados; campanha de teste com cwd fora do repositório. | §7 |
| D-H2.24 | Depois da auditoria (A-4): a condição (controle ou pipeline) é inferível dos bytes da vista. | §7 |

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

1. **Cenário de planejamento de (ii)** (D-H2.19).
   - O decisivo é o aprovado no plano: perda de 0,5 pp.
   - O pedido diz "sem perda de cobertura esperada". Nesse cenário a regra U2 nunca rejeita com n = 150 (`p_ii` =
     0,048 sempre), e H2 seria exploratória por construção.
   - Os dois resultados são relatados lado a lado. A escolha final é do usuário, antes da abertura do teste.
2. **Regra (ii) de U2.**
   - A regra não é monótona (§12).
   - Com n = 150 nenhuma regra que proteja contra perda concentrada em poucos grupos rejeita com zero eventos: são
     precisos n ≥ 183.
   - O v1.0 §4.5 aplica limites exatos a "0 ou poucos eventos"; U2 só a zero. Estender a poucos eventos cabe ao
     usuário.
   - A simulação mede o impacto, inclusive o da alternativa monótona (§12). A troca da regra é decisão do usuário.
3. **Leitura de P§9.2 na política** (§8).
   - θ ∈ {1, 2} cria o rótulo `compativel_com_variabilidade` a partir de 1 ou 2 chamadas.
   - Com `n_val < θ`, a saída de M fica, em vez de uma abstenção.
   - Ambos foram aprovados no plano. Uma restrição de θ só vale se fixada antes do lote de cal.
4. **Atenuação do indicador de (i)** (§10). O indicador por unidade e o literal por grupo podem ficar perto de
   saturar. Os lotes de dev/cal medem isso, e os dois são relatados.
5. **Inclusão no manifesto.** A inclusão dos arquivos de H2 em `release.MANIFEST_FILES` e da §6 no pré-registro do
   Estudo C cabe à sessão principal.
6. **Contrastes de teste.** A geração dos contrastes de teste com níveis selados só pode ocorrer depois da abertura do
   Estudo B, pela sessão principal.
7. **Canais laterais** (D-H2.23, depois da auditoria). Na campanha de teste, a sessão principal lança os lotes com o
   cwd fora do repositório ou com `python -P`. Negar `os.stat` sob a raiz da verdade no hook muda o núcleo congelado
   e cabe à sessão principal.
