DONE: γ4

# Status — lead γ

## γ4 — correções da auditoria final (`audit-final:docs/auditorias/final.md`)

Branch `lead-gamma`, `main` mesclado antes (fast-forward dos commits da avaliação). Suíte padrão:
`uv run pytest -q` → **959 passed, 0 failed, 3 xfailed** (os 3 xfail estritos de sempre: Teorema 5 do BugDoc ×2 e
zmq). Nada foi escrito sob `runs/{cal,dev}/cal-v1|dev-s60` nem na árvore principal.

- **B1 (bloqueante), 02b6d31.** O canal do broker não usa mais `pickle`. Os dois lados trocam JSON por
  `send_bytes`/`recv_bytes` (`env/child.py`: `send_msg`/`recv_msg`, `bytes` em base64, limite de 256 MiB).
  O pai valida a forma de cada mensagem e do resultado final. Mensagem que não é JSON, ou malformada, vira
  `falha_de_execucao` ("malformed message from the method"). Regressão: `PickleExploit` (`env/testing_methods.py`)
  reproduz o exploit da auditoria (`__reduce__ → exec` e o pedido `leak` em seguida), e
  `test_pickle_from_the_method_never_runs_in_the_parent` exige que nada rode no pai. Conferi que o teste pega a
  regressão: com o `recv()` antigo restaurado por monkeypatch, o payload roda no pai (`PWNED` = True).
- **B2 (bloqueante), 28560aa + a448343.**
  - Hook: `os.chdir` é negado (o evento também cobre `os.fchdir`).
  - Hook: todo caminho de `open`, `os.listdir`/`os.scandir` e dos eventos mutantes precisa ser absoluto; com caminho
    absoluto o kernel ignora o `dir_fd`. `os.listdir()` sem argumento é negado.
  - Hook: `glob` com `dir_fd` é negado, e o padrão é checado já juntado ao `root_dir` (antes o evento `glob.glob/2`
    nem era tratado).
  - Regressão `test_dir_fd_and_chdir_exploit_is_denied`: o exploit da auditoria e variantes (`dir_fd` curto, glob
    com `dir_fd`, glob escapando do `root_dir`). Os usos legítimos continuam passando.
  - Defesa em profundidade: **Landlock** (`views/isolation.landlock`, ctypes + syscalls 444–446) é aplicado no
    filho antes do hook. Libera só leitura/execução na vista, nos prefixos de código, em `/usr`, `/lib*` e `/etc`;
    nenhuma escrita (salvo scratch); nenhum TCP (ABI ≥ 4); escopo de sinais e sockets abstratos (ABI ≥ 6). Recusa
    rodar se a verdade estiver sob um caminho liberado. Em kernel sem Landlock devolve 0 e fica só o hook.
  - `test_landlock_denies_truth_even_without_the_hook`: **sem** o hook, o kernel recusa a verdade, inclusive pelo
    caminho `dir_fd` + `chdir`, além do symlink, do home, de escrita na vista e de TCP. Kernel 7.0 desta máquina:
    ativo.
  - **Limitação (m3):** o Landlock não cobre metadados, então `os.stat` sobre arquivos da verdade continua
    funcionando (existência e tamanho). Fechar isso exige namespace de montagem (`bwrap`), que não combina barato
    com o `spawn` do multiprocessing e a passagem de descritores. Fica registrado como limitação.
- **I5, c5e301a.** O método recebe `"q" + hid(key, "query", vid, qid)`: id HMAC por vista, não reproduzível sem
  `truth/hmac.key` e não ligável entre vistas. A ordem embaralhada (SPEC 11.1) é a mesma de antes. O runner traduz
  de volta, então as saídas continuam com os `qid` do cenário. O mapa id do método → qid fica no lado da verdade
  (`truth/<partição>/query_ids/<vid>.json`).
  - Pontuação: o `eval.driver` junta por `record["explanations"][qid]` com os qid do cenário, então lotes antigos e
    novos são pontuados igual.
  - Conferido explicitamente: `test_eval_scores_a_batch_run_with_keyed_query_ids` roda o runner com ids mascarados e
    `driver.score_batch` pontua `q1` como `scored`/`explicacao_verificada`. `test_methods_see_keyed_query_ids...`
    checa o id que o filho viu, a chave e o mapa gravado.
  - Nenhum método ordena por `qid`, então o mascaramento não muda a busca de M.
- **I1, 250e6be.** `Batch.view` roda `scan_leaks` em toda vista construída. Termos: `cid`, grupo, membros
  `patch:*`, `patch:`, `semisynthetic`, `scenario_family`, `subfamily`, a seed do lote e o nome da vista. Termos com
  menos de 4 caracteres ficam de fora (L1/N1/N2, letras de família, ids toy), porque aparecem em texto comum.
  - Todas as vistas do contraste são construídas e varridas antes de qualquer célula rodar. Um acerto apaga as
    vistas, não roda nada (não há saída, logo nada é lido como ausência) e conta em
    `contrasts_failed_view_leak`/`view_leaks` no manifesto do lote.
  - Teste: um texto com o `cid` derruba o contraste. Em dados reais (2 grupos dev, todas as 21 vistas por contraste,
    `info_fraction` 1): 59 contrastes, 1 265 vistas, **0 acertos**.
- **I3, 3adbc85.** Teste diferencial `tests/test_methods_dummy_differential.py` (`-m dumps`), consulta a consulta e
  fator a fator. Percorre o caminho real de M: vista L2-M construída, `inventory` e `M._dummies` via `BrokerEnv`,
  handles traduzidos, comparados com `oracle.dummies.certificate`. Nos 5 grupos do smoke: 138 contrastes,
  3 716 pares (consulta, fator), em 33 s.
  - **M certifica algo que a referência rejeita: 0.** As regras de M são um subconjunto correto, e **não foram
    alteradas** (cal-v1 continua válido).
  - **Certificações M ⊂ ref, diferença de 728 pares** (19,6% dos pares; dos 1 669 que a referência certifica, M
    certifica 941, 56%). Causas, contadas pelo teste:
    - `map` 412, `trait` 217, `sel` 45, `occ` 43: M não tem regra dummy para esses fatores. A referência usa as regras
      2/3 de `pipeline.semantics` (traços, ordem de seleção, ocupação, gate de mapeamento), que dependem do núcleo e de
      uma leitura completa dos registros, e o método não importa o núcleo. M trata esses fatores pela irrelevância de
      par (`pair_irrelevant`) só quando o nível executado está oculto, não como dummy.
    - `icd_thr` 9, `ent_thr` 2: a regra 1 de M usa a faixa **fechada** `[lo, hi]` sobre um superconjunto dos
      candidatos relevantes (prefixo do código), para cobrir a variante `>` que a vista não distingue. A referência
      decide pelo operador realizado, então um score exatamente num extremo, ou um candidato que só o superconjunto
      inclui, é dummy para a referência e não para M.
    - patches: M = ref em todos os 394 pares (regra 0).
  - Leitura: a necessidade (§9.3) usa as regras de referência e M um subconjunto. É isso que faz M gastar mais
    avaliações que a necessidade em parte dos contrastes (o `M > ref` da auditoria) e abster por orçamento em b = 16.
    A sessão principal registra o desvio.
  - **Os 15 contrastes `M < ref` da auditoria** (avaliações de M abaixo da necessidade, L2-M × R-A b64, medido
    somente leitura em `runs/dev/smoke5`) **não são poda extra de M.** Os 15 são contrastes nulos, sem nenhuma
    consulta alterada: 5 com `D = ∅` (necessidade 1) e 10 com `|D| = 1` (`map` ou `ent_thr`, necessidade 2). Em
    todos, M decide `ausencia_de_mudanca` pelos finais, que são grátis (`env.final`), e faz 0 avaliações. A
    necessidade conta ∅ e D porque `truth._necessity` roda a BFS sobre todas as consultas elegíveis, inclusive as
    inalteradas. É diferença de contabilidade/definição, não de corretude. **Proposta para β/main:** necessidade 0
    quando nenhuma consulta elegível muda (os finais bastam). Não muda a pontuação de `ausencia_de_mudanca`.
- **m6 + m2, 6566073.**
  - m6: `patch_handle(key, vid, factor)`. O handle passa a depender da vista, e duas vistas do mesmo contraste têm
    handles diferentes (teste em `test_views_build.py`). **Vale só para vids construídos pela primeira vez com o
    código novo.**
    - O `truth/<p>/views/<vid>.json` é compartilhado por todos os lotes da partição, e o vid só depende de (cid,
      vista). Por isso `build_view` nunca substitui um mapa já gravado: reusa os handles gravados, e recusa se o
      lado gravado for de outro contraste ou de outro conjunto de patches (b20185d,
      `test_rebuild_keeps_the_stored_handle_map`).
    - Sem isso, uma reconstrução trocaria o mapa e quebraria a pontuação de cal-v1/dev-s60: os registros antigos
      falam nos handles antigos, e `driver.translate` levanta `KeyError`.
  - m2: `_equivalent` aponta L3 × R-B sem prep direto para L2 × R-A, em um salto. O teste exige que toda célula
    equivalente aponte para uma célula executada. Os lotes **já produzidos** (smoke5, cal-v1, dev-s60) continuam com
    o stub de dois saltos: o driver de avaliação (β/main) precisa seguir a cadeia para recuperá-los.

- **I1, nota:** os valores de subfamília ficam fora dos termos. Vários são nomes de fator (`ent_thr`, `map`,
  `trait`) que aparecem legitimamente nas configs da vista. Os que não são (`ii_sampled`, `iii_ex07`,
  `alt_threshold_border`) poderiam entrar; ficou para depois, e a varredura real deu 0 acertos com o conjunto atual.
- **Verificação ponta a ponta em dados reais.** 1 grupo dev, métodos m e bugdoc isolados, `info_fraction` 0,
  identificação desligada, dir de dados scratch com chave própria, apagado depois. Exercita juntos o canal JSON, o
  Landlock, o hook novo, os qid mascarados e a varredura de vazamento.
  - Resultado: 28 contrastes, 652 execuções isoladas, 216 equivalentes, **0 erros**, M = oráculo em **181/181**
    consultas, 0 vazamentos, 0 vistas restantes.
  - Achado na 1ª tentativa: o script estava em `/home/vinicius/hab-data`, e o `sys.path[0]` do filho virou um
    prefixo de código liberado que contém a verdade e todas as vistas. O Landlock recusou (falha fechada: as 652
    células viraram `falha_de_execucao`). Só com o hook, as outras vistas teriam ficado legíveis.
  - Correção 2379e06: `default_policy` descarta prefixos que contêm a verdade ou a vista. A produção
    (`python -m habench.runner` a partir do repo) não era afetada.

**Aviso para a sessão principal:** não mesclar este branch na árvore que roda cal-v1/dev-s60, nem retomar esses
lotes com ele. Um filho criado com os arquivos novos envia JSON; o pai antigo chama `recv()` (pickle), e o
`UnpicklingError` não é capturado, então o lote cai. Mesclar só depois que eles terminarem.

## γ3 (interrompido, sem DONE)
- Runner com identificação sobre U na amostra da família I, n/a estrutural de patch, vistas sob demanda com
  manifesto de hashes, manifesto do lote (7cd6290, a213ec2). Está em `main` e é usado pelo cal-v1/dev-s60.
- O smoke5b foi cortado pelo fim da sessão em 85/138 contrastes. Não foi retomado: o lote está em uso pela
  auditoria, e os lotes grandes já rodam a partir de `main`.
- **REQUEST (lead β), ainda aberto:**
  - O ramo de resposta completa de `oracle.reference.identify_query` chama `hypotheses(...)` sem `max_dev`, ou seja,
    com o padrão 3: 64–607 hipóteses por contraste, contra 8–17 com `max_dev = 1`. Esse ramo foi ≈ 75% do custo de
    identificação no piloto e não tem orçamento.
  - `identify.History.contrast` reconstrói o contraste sem os patches, e `make_contrast` levanta "has no patch
    content" (repro: `ca915ffcbee90`, dev, seed 20260930). O runner conta essas células como não suportadas
    (`PATCHED_HISTORIES`), inclusive as de resposta completa.

## Estado
Concluído: T9–T15, T21, isolamento e smoke de 5 grupos dev. M = oráculo em 2026/2026 consultas reais
(L2-M × R-A, b = 64). A matriz completa de dev/cal **não** foi lançada (decisão da sessão principal).

## Feito
- `methods/base.py`: contrato `Env`/`Method` (SPEC §11.1), `Explanation`/`Certificate`/`Query`, `EvalResult` com
  traço em dados simples (`TraceRecord`), `PresenceMap` (UNAVAILABLE por medicamento, §1.4), `Unavailable(reason)`
  (`inadmissible`, `no_replay`, `not_expressible`, `not_visible`), `BudgetExhausted`, validação EX-23.
- `env/table.py`: `Ledger` (orçamento, cache, handles inertes, recusas de §7.3/§7.4 — o broker reusa) e `TableEnv`.
  `tests/test_env_contract.py`: contrato parametrizado por implementação.
- T12 `methods/search.py`: BFS de referência (§6.3), conjunta, poda por dummy, completude sobre inadmissíveis.
  Testes: EX-16, EX-28 (a/b), propriedade contra referência ingênua O(3^n), e **igualdade com
  `oracle.families.reference_bfs` do β** (avaliações, famílias, completude, esgotamento).
- B0, B1, B3 (`methods/b0.py`, `b1.py`, `b3.py`); B2 depende das vistas materializadas (próximo).
- T15 `methods/bugdoc_adapter.py`: Stacked Shortcut standalone vendorizado. Fidelidade: testes upstream passam
  (subprocesso); Exemplo 1 do artigo recupera `{LibraryVersion=2.0}` com **2** execuções (a linha que duplica CPg é
  memoizada pelo código); Teoremas 1 e 2 como propriedades; Teorema 5 **falha** no código vendorizado
  (`xfail(strict)` com contraexemplo: k=2, falha = (p0=0) ∨ (p0=1 ∧ p2=2), CPf=(0,0,2,0,0); o código nunca
  restaura `cf` entre instâncias boas). Diferença semântica documentada no módulo ("causa definitiva" do BugDoc ×
  "suficiente no contexto x0" do SPEC).
- Isolamento `views/isolation.py`: audit hook (arquivos fora da vista, verdade, código dos módulos proibidos,
  sockets, subprocessos, ctypes, escrita fora de scratch; imports de pipeline/oracle/scenarios) e `scan_leaks`
  (nomes e conteúdo descompactado gz/zip). Achados: import em cache não dispara o evento `import` (por isso
  `install` recusa se um módulo proibido já foi carregado); um `Pipe` criado antes do hook continua funcionando.
- T10 `views/layout.py` (ids HMAC, manifest, lado do broker na verdade), `views/profiles.py`, `views/build.py`,
  `repro/evidence_views.yaml`: cadeia byte a byte L1 ⊂ L2-R ⊂ L2-M, ablações A1–A6, C1–C4, mtimes constantes,
  ordem embaralhada, varredura de vazamento.
- T13 `methods/m.py` + `methods/evidence_rules.py` (escrito pelo lead): inventário; declarado × executado (com
  vínculo: comparação; sem vínculo: hipóteses testáveis de divergência de nível de §4.3, `on`/`off`, ≤ 3, filtradas
  pelos finais e pelos traços armazenados); BFS conjunta por hipótese; regras dummy corretas e incompletas do lado do
  método (regra 0 para patches, regra 1 em faixa fechada); regras de irrelevância de par/variante; saída consciente
  de identificação (`alternativas` quando hipóteses consistentes dão famílias distintas); sem replay, V só quando
  `final` + `dummy` cobrem o reticulado. Botão `rigor` (`strict`/`lenient`) para a calibração em cal (§13.5).
  Testes: EX-07, EX-11 (sem vínculo → `alternativas` com 2 famílias; com vínculo → V; L2-M−A3 → traço refuta a
  história declarada → V), EX-12 em R-C com dummy, faixa HYPOTHETICAL oculta, orçamento, replay inválido,
  inadmissível.

- T11 `env/broker.py`, `env/child.py`, `env/rpc.py`: `BrokerEnv` (réplica com níveis executados com vínculo e
  declarados sem ele; A2 sobre evidência top-1; handles opacos de patch; handles inertes; `Ledger`), N1/N2 via
  `oracle.truth.default_expressible` do β (a mesma regra da necessidade da verdade), RPC por processo filho `spawn`
  com o hook instalado antes de importar o método, `__main__` vazio no filho. Falha, travamento ou timeout do
  filho → `falha_de_execucao` em todas as consultas.
- B2 `methods/b2.py`: primeira divergência (resposta → registros do traço → estágio do núcleo), candidatos
  `noncausal`; sem traço, degenera em B1.
- M: guarda de hash (respostas diferem sem handle de evidência visível → nunca V, inclusive `lenient`);
  `MLenient` para a varredura de rigor em cal.
- T21 `runner/matrix.py`, `runner/batch.py`, `runner/__main__.py`: matriz eficiente (n/a L1 × R-A/R-B;
  equivalências R-B ≡ R-A sem prep e L3 ≡ L2), lote retomável (verdade, vistas, execuções; recusa verdade velha
  pelo `contrast_hash`), saídas em `runs/<partição>/<lote>/<cid>/<vista>__<cap>__b<orç>__<método>.json`.
- Aceitação (`tests/test_runner_acceptance.py`): M = oráculo em L2-M × R-A, orçamento ilimitado, em 9 contrastes
  de brinquedo (EX-07, 08, 09, 10, 11, 14 componentes e bundle, occ×sel no espaço CM, map), via construtor de vistas
  e broker reais; todo certificado verdadeiro na tabela-verdade, `eval` só do log, cobertura §9.2 passo 3 satisfeita.
  Os 6 métodos rodam isolados sem `falha_de_execucao`.

- T9 `scenarios/` + `repro/scenario_catalog.yaml`: famílias N (a, b), F (com patches de borda), M (com `EXTEND` no
  espaço CM), O, X (i, ii com cotas de forma, iii só dev/cal), I (divergência declarado × executado e execuções que
  realizam `alt`); P, N(c) e N(d) só catalogados. Validadores das invariantes de §4.5; amostragem ≤ 25/25 com
  probabilidades de inclusão; ids opacos; `test` → `SealedError`; `test_levels()` → `SealedError` até o
  congelamento. Smoke do worker (3 grupos dev, `-m dumps`): 94 cenários (N 9, F 21, M 14, O 15, X 18, I 17), 0 erros
  de geração.
  - Definições adotadas para X(ii) (SPEC linha 1146 não as fixa): "sem efeito verificado" = dummy verdadeiro em
    todas as consultas alteradas amostradas; "par oposto" = f, g com state({f}) ≠ state(∅) e state({f,g}) =
    state(∅) numa consulta amostrada. Todo X(ii) é semissintético (leva um patch de cancelamento).
  - I(c): x0 = x1 em nível, com `variants1` (o diff declarado fica vazio).

## Em andamento
(nada)

## Próximo (sessão principal)
- Decidir o lançamento da matriz completa de dev/cal (estimativa abaixo) e o armazenamento das vistas.
- β: pontuação (`eval`) sobre `runs/`; U/identificação (β3) para as células que precisam de U. Hoje o runner chama
  `build_truth` sem `ident`, então essas células ficam fora da verdade até a β3 entrar.

## Why-Diff (opcional): não implementado
- Não há código público (ver `docs/design/ambiente_e_comparadores.md` §3). O exemplo do artigo (Fig. 7a/8, Tabela 2)
  só existe como grafos renderizados: o texto dá os conjuntos resultantes (EQE, EQA, UEQ, UM2), não as arestas.
  Um teste de fidelidade exigiria reconstruir as arestas a partir das figuras, o que é inferência.
- Pelo §10.1 do protocolo, uma heurística própria não recebe o nome de Why-Diff. O comparador publicado executado
  é o BugDoc. As alegações de superioridade sobre Why-Diff ficam restritas (limitação registrada).

## Testes
- `uv run pytest -q` → **759 passed, 0 failed, 3 xfailed**. Os 3 xfail estritos são achados de fidelidade do
  BugDoc: o Teorema 5 falha duas vezes, e o `budget_test.py` upstream precisa de zmq.
- Smoke `-m dumps`: `uv run pytest -q -m dumps tests/test_runner_smoke.py` → **1 passed in 969.73s (0:16:09)**
  (5 grupos dev, em `tmp_path`, métodos m e b3, sem cruzamento de informação; 0 divergências de M;
  log em `/home/vinicius/hab-data/runs/dev/smoke_pytest.log`).

## Smoke de 5 grupos dev (execução registrada)
- Comando: `uv run python -m habench.runner --partition dev --seed 20260930 --max-groups 5 --name smoke5`
  (matriz padrão: b0, b1, b2, b3, bugdoc, m; `info_fraction` 0,2). Saída: `/home/vinicius/hab-data/runs/dev/smoke5.out`;
  progresso: `smoke5.part1.err` e `smoke5.err`.
- A sessão foi interrompida no contraste 66/138 e o lote foi **retomado** com o mesmo comando (retomada
  verificada: nenhuma saída recomputada).
- Resultado (JSON da 2ª parte): `contrasts` 138, `cells_run` 9172, `cells_equivalent` 2774, `errors` 0,
  `m_checked_queries` 2026, `m_mismatches` 0.
- Tempo de parede: 1ª parte ≈ 16 min (contrastes 1–66, pelos horários do log: 3/138 às 15:57:51 e 62/138 às
  16:12:01); 2ª parte 1287 s = 21,5 min (contrastes 67–138, mais a revisita rápida dos 66). **Total ≈ 37 min**,
  serial, 1 processo pai. O CPU da 2ª parte (pai + filhos) foi 1283 s, ≈ parede: o lote é limitado por CPU e serial.
- Pico de RSS: pai 558 MiB; cada filho de método é pequeno (processo `spawn` por célula, ≈ 0,1–0,2 s de parede
  por célula, medido em `tests/test_runner_acceptance.py`).
- Saídas: `/home/vinicius/hab-data/runs/dev/smoke5/<cid>/<vista>__<cap>__b<orç>__<método>.json` (11 946
  arquivos, 29 MiB); vistas em `/home/vinicius/hab-data/views/dev/` (20 710 arquivos, **388 MiB**); verdade em
  `/home/vinicius/hab-data/truth/dev/` (1 550 arquivos, 1,9 MiB).
- Cenários dos 5 grupos: 138 contrastes (≈ 27,6 por grupo).

## Estimativa da matriz completa (A15)
- Base: ≈ 2250 s de parede serial por 5 grupos → ≈ 450 s por grupo com a matriz padrão.
- Grupos (`repro/split_manifest.csv`): dev 461, cal 200.
- Serial: dev ≈ 461 × 450 s ≈ 58 h; cal ≈ 200 × 450 s ≈ 25 h. Com `m_lenient` em cal (varredura de rigor), cal
  sobe ≈ 10–15 %.
- Com 8 CPUs, `--shard i/8` (novo; um processo por CPU, os contrastes escrevem arquivos disjuntos; criar a chave
  HMAC antes, p. ex. rodando uma vez um shard pequeno): ideal ≈ 7,3 h (dev) + 3,2 h (cal) ≈ **10,5 h**; com ≈ 70 %
  de eficiência (carga desigual entre contrastes, E/S das vistas), ≈ **15 h**.
- Ressalvas:
  - os 5 grupos do smoke são pequenos. O custo do núcleo cresce com o número de medicamentos do grupo, então grupos
    maiores podem esticar a cauda;
  - a memória por shard fica ≈ 0,6 GiB (8 shards ≈ 5 GiB, dentro dos 15 GiB compartilhados).
- **Armazenamento é o gargalo.** As vistas extrapoladas ocupam ≈ 388 MiB / 5 grupos → ≈ 36 GiB em dev e ≈ 15,5 GiB
  em cal, dominados pelas vistas da família I, cruzadas com 23 perfis. Opções:
  - vistas por contraste sob demanda, apagadas após as execuções (a verdade guarda o `BrokerSide`, e a reconstrução
    é determinística, byte a byte);
  - ou reduzir `info_fraction`.

## Números re-derivados
- Exemplo 1 do BugDoc: 2 execuções novas (`uv run pytest -q tests/test_methods_bugdoc.py`).
- Custo de `run_isolated` por célula (EX-07, L2-M): b0 0,101 s; b1 0,088 s; b3 0,113 s; bugdoc 0,185 s; m 0,105 s;
  m_lenient 0,112 s (`rtk proxy uv run pytest -q -s tests/test_runner_acceptance.py -k isolated`).
- Aceitação de M em brinquedo: 9 contrastes (EX-07/08/09/10/11/14 componentes e bundle, occ×sel, map), todo
  certificado verdadeiro e cobertura §9.2 (`uv run pytest -q tests/test_runner_acceptance.py`).
- Aceitação de M em dados reais: 2026 consultas elegíveis, 0 divergências (`smoke5.out`, `runner/check.py`).
- Smoke do worker de cenários (3 grupos dev): 94 cenários, 0 erros de geração.

## Perguntas / BLOCKED
(nenhuma)

## Desvios propostos
- `Explanation.notes` (não pontuado) para inventário, hipóteses e motivos de invalidação.
- B3: quando nenhum singleton é suficiente e algum complemento leave-one-out é suficiente, B3 não procura os
  conjuntos intermediários e responde `informacao_insuficiente` (`ambiguidade`). O desenho §D não fixa esse caso.
- BFS: todo `Unavailable` (inclusive `no_replay`/`not_expressible`) conta como "desconhecido" para a completude
  (leitura conservadora). A poda por dummy nunca esconde um inadmissível no núcleo real, porque a admissibilidade só
  depende dos fatores de preparação e as regras dummy nunca certificam fatores de preparação (regra 0).
- N1/N2: `final` é o mapa de presença com `schema` `md_v1`/`md_v2`, não as linhas históricas de `md`.

## REQUEST
- **REQUEST (lead β):** `oracle.contrast._patch_from` devolve `JsonEdit.value` como `list`/`dict` simples. Os patches
  `add_trait`, `remove_trait` e `swap_entities` usam valores assim, e `Evidence.patched` faz hash do `Patch`, então um
  contraste relido por `Contrast.from_json`/`read_truth` quebra ao aplicar esses patches. Proposta: congelar os
  valores em `_patch_from` (tuplas/`frozendict` canônicos) ou fazer `Patch` ter hash pelas edições canônicas (JSON).
  Contorno atual: `scenarios.patches.freeze_patch`; o runner usa os contrastes em memória, nunca relidos.
- **REQUEST (lead β), confirmar:** em N1/N2 o broker usa agora `oracle.truth.default_expressible` (patches são
  expressáveis). Uma leitura literal da linha 622 do SPEC os excluiria; como a regra é compartilhada, a verdade e o
  broker concordam em qualquer caso.
