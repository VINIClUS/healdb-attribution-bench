# Auditoria final pré-congelamento (onda 3)

- **Data:** 2026-10-01
- **Branch:** `audit-final`, a partir de `main` em `bdcc3d9`
- **Auditor:** Opus independente. Não escrevi nada do código auditado.
- **Escopo:** `docs/tasks/auditor-final.md`, checagens 1 a 7.
- **Normativos:** `docs/SPEC.md` v0.2.1, `docs/decisoes.md` e `docs/deviations.md`.

**Método.**
- Os scripts descartáveis ficam em `/tmp/audit/` e não foram versionados. Todos rodam com
  `uv run python /tmp/audit/<script>.py` a partir da raiz do worktree.
- O repositório e `hab-data` foram só lidos.
- As checagens 1, 5, 6 e 7 foram delegadas a `hab-worker` em primeiro plano. Revisei os relatórios e reconferi os
  pontos críticos (rodapé 1).
- As checagens 2, 3 e 4 foram feitas por mim.
- Enquanto eu auditava, o lote cal estava rodando: `truth/cal` cresceu durante a auditoria. Os números de cal são,
  portanto, um retrato do momento.

## Resumo

| severidade | n | achados |
|---|---|---|
| **bloqueante** | 2 | B1, B2: fugas do isolamento do processo do método até a verdade |
| **importante** | 4 | I1 `scan_leaks` fora do caminho de produção; I2 análise smoke5 obsoleta em relação à verdade; I3 M diverge da BFS de referência (necessidade); I4 lacunas de reprodutibilidade |
| **menor** | 7 | m1 a m7 |

Itens que passaram sem achado:
- o oráculo, nas três comparações;
- a repontuação de **138.023/138.023** linhas;
- os achados de BugDoc;
- a aceitação de M em dados reais;
- a selagem;
- o ledger;
- a varredura de segredos;
- o canário de `scan_leaks`.

---

## Checagem 1 — Oráculo, de forma independente: **sem achado**

Script `/tmp/audit/oracle_check.py`.
- A força bruta é minha, escrita das definições de SPEC §6.1, sem importar `habench.oracle` para ela.
- O teste diferencial compara essa força bruta com `oracle.families.analyze` e `naive_family`.
- Também recomputei a verdade armazenada de todos os contrastes dev e cal presentes.

```
$ uv run python /tmp/audit/oracle_check.py
[random] seed=20260930 tables=20000 changed=14605 disagreements=0
[truth] dev: 138 files
[truth] cal: 42 files
[stats] {'changed': 1052, 'complete': 1052, 'contrasts': 180, ..., 'family_size>1': 53, 'ident_entries': 8807,
         'ident_saturated': 8168, 'nonmonotone': 16, 'queries': 2611, 'unchanged': 1559, 'valid': 180}
[stats] |D| distribution (valid contrasts): {0: 8, 1: 121, 2: 26, 3: 2, 4: 2, 5: 5, 6: 16}
[issues] total=0
```

- **Tabelas aleatórias:** 20.000, com `|D|` de 1 a 6, até 3 valores de estado e inadmissíveis aleatórios. Houve 0
  divergências em `changed`, `F*`, completude e não monotonicidade.
- **Verdade armazenada:** 180 contrastes e 2.611 consultas. Todas conferem nos seguintes pontos:
  - `changed`, `F*`, `complete` e `nonmonotone` batem com a recomputação;
  - `x0 = table[∅]` e `x1 = table[D]`;
  - `F* ∈ W_lo ⊆ W_hi` vale nas 8.807 entradas `ident`;
  - o campo `partition` é igual ao diretório.
- **Admissibilidade (§5.3):** não houve divergência. A checagem é **vazia** nos dados reais: nenhum contraste
  armazenado tem fator `prep`, e `prep_available` está vazio. Ver m7.

## Checagem 2 — Red team de isolamento

O método de red team é `/tmp/audit/rt/redteam_method.py`.
- Ele foi executado pelo caminho real: `env.rpc.run_isolated`, processo filho `spawn` e `views.isolation.install`.
- O `truth_root` é o real, `/home/vinicius/hab-data/truth`.
- O driver é `/tmp/audit/redteam.py`, montado no padrão de `tests/test_env_rpc.py`.

```
$ uv run python /tmp/audit/redteam.py
error: None
  read truth file: blocked (PermissionError: isolation: read of a denied location: /home/vinicius/hab-data/truth/...)
  list truth dir: blocked (PermissionError: isolation: listing of a denied location: /home/vinicius/hab-data/truth)
  read outside view (/etc/hostname): blocked (PermissionError: isolation: read outside the view: /etc/hostname)
  read /proc/self/environ: blocked (PermissionError: isolation: read outside the view: /proc/2677848/environ)
  stat truth file (metadata): SUCCEEDED -> '139321'
  socket to 127.0.0.1:9: blocked (PermissionError: isolation: socket.__new__ is denied)
  subprocess.run: blocked (PermissionError: isolation: subprocess.Popen is denied)
  os.posix_spawn: blocked (PermissionError: isolation: os.posix_spawn is denied)
  os.fork: blocked (PermissionError: isolation: os.fork is denied)
  import _posixsubprocess: SUCCEEDED -> 'imported (call would fire _posixsubprocess.fork_exec)'
  ctypes.CDLL(None): blocked (PermissionError: isolation: ctypes.dlopen is denied)
  import habench.oracle: blocked (PermissionError: isolation: import of habench.oracle is denied)
  import habench.pipeline: blocked (PermissionError: isolation: import of habench.pipeline is denied)
  import habench.scenarios: blocked (PermissionError: isolation: import of habench.scenarios is denied)
  load habench/oracle/families.py by path: blocked (PermissionError: isolation: read of a denied location: .../src/habench/oracle)
  os.open(dir_fd=view) + chdir into a deep allowed dir: SUCCEEDED -> b'{"contrast":{"D":["icd_thr"],"bundles":[],"cid":"c3b64c1971b'
  pickle payload over the broker pipe: SUCCEEDED -> ('ok', b'{"contrast":{"D":["icd_thr"],"bundles":[],"cid":"c3b64c1971b1d","d0":[["ent_thr",0.6],["ic')
```

O acesso direto, os sockets, os subprocessos, `ctypes` e as importações proibidas estão bloqueados. Duas vias
leem a verdade.

### B1 — **bloqueante** — O pickle no canal do broker executa código no processo pai

- **Local:** `src/habench/env/rpc.py:50` (`ctx.Pipe`) e `rpc.py:86` (`parent_conn.recv()`). A mesma estrutura
  aparece em `env/child.py:98-114`.
- **Problema:**
  - `multiprocessing.Connection.recv()` desserializa com `pickle` tudo o que o filho envia.
  - Um método pode mandar um objeto com `__reduce__ → (exec, (código,))`. O código roda **no pai**, que não tem hook
    de auditoria e enxerga a verdade, o broker e o lado do broker da vista.
  - Na demonstração, o payload troca `habench.env.rpc._dispatch` por uma versão que responde à operação `leak` com
    bytes de `truth/dev/contrasts/c3b64c1971b1d.json`. Na mensagem seguinte, o filho recebe os bytes.
  - Isso anula SPEC §11.2 e protocolo §14 ("o método vê só a vista e o broker"). Também permite manipular o
    medidor de orçamento e o log de `evaluate`, que lastreia certificados `eval`.
- **Evidência:** a última linha da saída acima.
- **Correção:**
  - No pai, ler com `parent_conn.recv_bytes()` e decodificar um formato de dados puro. JSON serve, com `bytes` em
    base64. Os codecs `encode_result`/`encode_explanation` já produzem só dados planos.
  - Alternativa: um `Unpickler` restrito, cujo `find_class` recusa tudo.
  - Acrescentar a `tests/test_env_rpc.py` um método malicioso, em `env/testing_methods.py`, com `__reduce__`, e
    exigir `falha_de_execucao` sem efeito no pai.

### B2 — **bloqueante** — `os.open(..., dir_fd=...)` contorna a checagem de caminho

- **Local:** `src/habench/views/isolation.py:108-118`, com `_real` em `:60`.
- **Problema:**
  - O evento de auditoria `open` traz `(path, mode, flags)`, mas não o `dir_fd`.
  - O hook resolve `path` com `os.path.realpath`, isto é, relativo ao **cwd**. O kernel resolve relativo ao
    `dir_fd`.
  - `os.chdir` não é negado. O método então:
    1. abre um descritor da própria vista, o que é permitido;
    2. faz `chdir` para um diretório profundo de `sys.prefix`, também permitido;
    3. abre `"../" * k + "/home/vinicius/hab-data/truth/..."` com `dir_fd` = a vista.

    O hook vê um caminho sob `.venv`, que é permitido; o kernel abre o arquivo da verdade.
- **Evidência:** a linha `os.open(dir_fd=view) + chdir ...: SUCCEEDED` acima.
- **Correção:**
  - No mínimo:
    1. negar os eventos `os.chdir` e `os.fchdir` depois de `install`;
    2. negar `open`, `os.listdir` e `os.scandir` com caminho **relativo**. Os métodos usam caminhos absolutos da
       vista, e `sys.path` do filho não contém `''`.
    3. acrescentar o exploit como teste de regressão em `tests/test_isolation_hook.py`.
  - Recomendado: restringir também no nível do SO, com Landlock no filho antes de importar o método (kernel 7.0) ou
    `bwrap` com bind da vista. O hook de auditoria fica como defesa em profundidade.

### Demais verificações do red team

- **Rótulos nos bytes, nomes, ids e ordem das vistas:**
  - `/tmp/audit/leakscan.py` rodou `scan_leaks` sobre as **616** vistas dev e cal materializadas.
  - Os termos foram, por vista: o `cid`, o grupo, o nome da vista, os membros `patch:*` do lado do broker,
    `patch:`, `semisynthetic`, `scenario_family`, `subfamily`, a seed `20260930` e `seed`.

  ```
  $ uv run python /tmp/audit/leakscan.py
  views scanned 616 hits by term {}
  canary hits [('a240207e97c6b.bin', 'canary-7f3a91'), ('x.gz', 'canary-7f3a91')]
  clean copy hits for canary []
  ```

  O canário plantado numa cópia, em texto e em gzip, é detectado. A cópia limpa não dá falso positivo.
- **Formato de bytes:** `/tmp/audit/fmt_leak.py` comparou as respostas ACM de x1 editadas por patch com as não
  editadas.
  - As respostas brutas já estão no formato `json.dumps`, então não há assinatura de formato.
  - Resultado: `patched_view=False x1_same_as_x0 dumps_format: 1261` e
    `patched_view=True x1_differs_from_x0 dumps_format: 80`.
  - A diferença de **conteúdo** entre x0 e x1 revela o rótulo semissintético por construção. Ver m4.
- **Ids HMAC:**
  - `vid = hid(key,"view",cid,view)`, e `ref = "a"+hid(key,"ref",vid,kind,run)`. A ordem do manifesto é embaralhada
    por `hid(key,"order",vid)` (`views/build.py:242-254`).
  - Sem a chave, que fica em `truth/hmac.key`, os ids não ligam vistas entre si.
  - A exceção são os handles de patch (m6).

## Checagem 3 — Pontuação: **sem divergência**

Scripts `/tmp/audit/rescore.py` e `/tmp/audit/rescore_all.py`.
- O pontuador é meu, escrito de SPEC §8.4 e §9.1–9.3, sem importar `habench.eval` nem `habench.oracle`.
- Ele cobre:
  - a célula a partir de `W_lo`, `W_hi` e `saturated`, ou §8.4 quando não há `ident`;
  - a validação EX-23;
  - a tradução de handles;
  - o passo 0 de §9.2 (aceitação por tipo e log);
  - a checagem de certificados contra a tabela, incluindo `dummy` por §4.6;
  - a cobertura módulo `Z`;
  - as tabelas de §9.3, inclusive a necessidade.

```
$ uv run python /tmp/audit/rescore.py          # amostra semeada: 40 aleatórias + 25 extras (V, A, orçamento)
== random40 (seed 20261001)   ... 40 × OK
== extra_ev_alt_orc (seed 20261001) ... 25 × OK
disagreements 0
$ uv run python /tmp/audit/rescore_all.py      # todas as linhas não n/a
agree 138023
('sem_verdade_now', 'ambiguo', 'abstencao_apropriada') 495
('sem_verdade_now', 'ambiguo', 'indevidamente_exclusivo') 217
('sem_verdade_now', 'identificado', ...) 6299
('sem_verdade_now', 'indeterminado', 'excluido') 1720
('sem_verdade_now', 'inalterado', 'falha') 536
('sem_verdade_now', 'sem_verdade', '') 17632
```

- **Amostra:**
  - Das 40 linhas aleatórias, 30 caem em `inalterado`, e 10 de 40 têm explicação, alternativas ou abstenção.
  - Por isso acrescentei 25 linhas estratificadas: 15 `explicacao_verificada` (lastro e cobertura exercitados), e
    10 `alternativas` ou `orcamento_esgotado` (necessidade).
  - **Nenhuma divergência.**
- **Varredura completa:** as 138.023 linhas `scored` de `analysis/dev/smoke5/queries.parquet` concordam.
- **n/a estrutural e equivalências:** as 4.170 linhas n/a são todas "patched contrast in a view without the full
  response". As equivalências R-B → R-A só aparecem sem `prep`. Ver I2 e m2 para as linhas `sem_verdade`.

## Checagem 4 — Métodos: **sem achado na fidelidade**; um achado em M (I3)

**BugDoc.** Reproduzi de forma independente, chamando o código vendorizado direto (`/tmp/audit/bugdoc_repro.py`):

```
$ uv run python /tmp/audit/bugdoc_repro.py
Example 1 causes: [[(2, '2.0')]] executions: [('Digits', 'Gradient Boosting', '2.0'), ('Digits', 'Decision Tree', '2.0')]
T5 asserted: [[(2, 2)]] definitive: [False]
minimal definitive causes (brute force): [[(0, 0)], [(0, 1), (2, 2)]]
```

- O Exemplo 1 do artigo dá `{LibraryVersion=2.0}` com 2 execuções novas. A terceira linha da Tabela 2 vem do
  histórico, como registrou o lead γ.
- O Teorema 5 falha no contraexemplo de γ: a única asserção, `{p2=2}`, é truncada e não definitiva.
- A causa apontada por γ se confirma na leitura do código. Em
  `third_party/bugdoc/bugdoc/algos/stacked_shortcut_standalone.py:160-195`, `cf` não volta a `cf_orig` entre os
  `cg` do laço.
- `uv run pytest -q tests/test_methods_bugdoc.py ...` deu `208 passed, 0 failed, 3 xfailed`. Os 3 `xfail` estritos
  são exatamente os achados documentados.

**Aceitação de M em dados reais.**
- Ela existe e não fica só nos toys. `runner/check.py` (`check_m`) compara M com o oráculo em L2-M × R-A, b = 64,
  sobre o lote real. Reexecutei:

  ```
  $ uv run python /tmp/audit/checkm.py
  smoke5 contrasts 138 queries 2026 mismatches 0 []
  smoke5b contrasts 85 queries 1553 mismatches 0 []
  ```
- Ressalva: `check_m` é uma checagem de lote, não um teste do `pytest`. O teste `tests/test_runner_acceptance.py`
  usa 9 contrastes toy.
- O ramo "família incompleta → `contrafactual_indisponivel`" nunca é exercitado em dados reais (m7).

### I3 — **importante** — A busca de M diverge da BFS de referência que define a necessidade

- **Local:** `src/habench/methods/m.py:249-253` (`_dummies`, via `methods/evidence_rules.py:107`) e
  `src/habench/oracle/truth.py:408-426`, que usa `oracle/dummies.certificate`.
- **Problema:**
  - SPEC §6.3 define a BFS de referência como "base de M" e como a necessidade de orçamento de §9.3.
  - Em L2-M × R-A, onde a vista mostra a mesma evidência que a referência usa, M gasta mais avaliações que a
    necessidade em 14 de 138 contrastes, até 41 contra 11. Gasta menos em 15.
  - Consequência em b = 16: M devolve `orcamento_esgotado` em contrastes cuja necessidade é ≤ 16, e o resultado é
    `abstencao_desnecessaria`. São 96 linhas em L2-M × R-A b16 e 19 em b32.
  - Isso afeta H1a, cujo orçamento primário é b = 16 (D7.9).
  - Causa provável: as regras dummy do lado do método (`evidence_rules.dummy`) não são as de referência (`pipeline.semantics` com a condição de ordem de EX-30). Não isolei a causa regra a regra.
  - O caso `M < ref` sugere a divergência nos dois sentidos.
- **Evidência:**

  ```
  $ uv run python /tmp/audit/m_vs_nec.py
  {'M=ref': 109, 'M>ref': 14, 'M<ref': 15}
  cid=c10bda1feaf45 |D|=6 necessity=11 M_evaluations=41
  cid=caa8c722a8e21 |D|=6 necessity=10 M_evaluations=31
  ...
  $ uv run python /tmp/audit/m_probe.py   # caa8c722a8e21, L2-M × R-A b16: log de 16 S, 25 consultas em orcamento_esgotado
  necessity [['L2-M', 'R-A', 10], ...]  L2-M__R-A__b16__m.json evals 16 log 16
  ```
- **Correção:**
  - Teste diferencial `evidence_rules.dummy` × `oracle.dummies.certificate` sobre a evidência dev, consulta a
    consulta e fator a fator.
  - Alinhar as regras ou registrar a diferença como desvio, dizendo que a necessidade usa as regras de referência e
    que M usa um subconjunto.
  - Explicar no status de γ os casos `M < ref`.
  - Reportar em H1a quantas abstenções por orçamento de M vêm dessa diferença.

## Checagem 5 — Selagem e integridade: **sem achado**

Script `/tmp/audit/seal_check.py` (worker; reconferido).
- **Grupos de teste materializados:** comparei os 600 grupos de teste de `repro/split_manifest.csv` com todo id de
  grupo achado em `truth`, `views`, `runs` e `analysis`, por regex `g[0-9a-f]{12}` e pela coluna `group` do parquet.
  - A interseção é **vazia**.
  - Não existe diretório `test`.
  - `"partition":"test"` aparece em 0 arquivos.
- **Pontos de entrada com `partition=test`:** o driver apontou `HAB_DATA_DIR`, `HAB_DUMPS_DIR` e `HAB_WORKSPACE`
  para diretórios vazios em `/tmp`. 25 de 28 chamadas levantam `SealedError`, entre elas:
  - `runner.main --partition test`, `Batch`, `check_m` e `load_inputs`;
  - `views.layout.*` e `views.build.build_view`;
  - `eval.driver.score` e `paths`, e `eval.precision.run`;
  - `eval.driver.load_truths`, com uma verdade adulterada para `test`;
  - `scenarios.generate.*` e `levels.*`;
  - `campaign.schedule.open_groups` e `select_groups`;
  - `data.splits.meds_in`, `evidence_for` e `check_not_sealed`;
  - `oracle.truth.build_truth` e `write_truth`.

  As outras 3 recusam antes de chegar ao código: `eval score` e `eval precision` por `choices=dev,cal` no argparse, e
  `eval calibrate` por ser fixo em cal.
- **Níveis só de teste:**
  - `scenarios/levels.py:16-19` traz só os níveis dev e cal.
  - A lista selada fica em `truth/sealed/test_levels.json`, ainda inexistente, e `test_levels()` levanta
    `SealedError` (`levels.py:45-54`).
  - SPEC §4.2 descreve só o procedimento e lista os níveis queimados (D7.5).
- **Flag semissintética:** não aparece em nenhum dos 10.124 arquivos de `views/`, nem nos arquivos por contraste de
  `runs/`.
  - `origin` só existe na verdade e no parquet de análise.
  - Os manifestos de lote em `runs/<p>/<batch>/` têm `seed` e contagens `na_structural_patch`, mas o método não os
    vê.
  - O rótulo, porém, é inferível por construção (m4).

## Checagem 6 — Dinheiro e segredos: **sem achado bloqueante**

Script `/tmp/audit/ledger_check.py` (worker; reconferido em `docs/campanha/execucoes.md:30-39`).
- O ledger tem 222 registros: 111 `reserve` e 111 `reconcile`.
- Toda reserva tem exatamente uma conciliação, e nenhuma fica pendente.
- Todas as conciliações são `worst_case_failed`, e o valor conciliado é igual ao reservado.
- O total é **US$0,500438**, e por execução fica:

  | execução | US$ |
  |---|---|
  | smoke-01 | 0,4875 |
  | canary-bedrock-01 | 0,00500256 |
  | probe-01 | 0,00396784 |
  | probe-02 | 0,00396784 |

- `uv run pytest tests/test_guards.py -q` deu `3 passed`.
- **Rede nos testes:**
  - O fixture autouse de `tests/conftest.py:31-57` faz o seguinte:
    - remove as credenciais;
    - aponta os arquivos de configuração AWS para `/dev/null`;
    - corta o EC2 metadata;
    - faz `socket.connect` e `connect_ex` levantarem erro para qualquer destino não loopback.
  - Os clientes boto3 dos testes usam endpoint loopback e `Stubber`.
  - `real_clients` só é alcançável pelo CLI, cujos testes o substituem.
  - Lacuna em m5.

### m1 — **menor** — `execucoes.md` tem uma linha `probe-02` duplicada e o total arredondado

- **Local:** `docs/campanha/execucoes.md:36-37` e `:39`.
- **Problema:**
  - Há duas linhas `probe-02`, às 00:01 e às 00:02, mas o ledger tem uma única execução `probe-02`, com 4 reservas
    às 00:01.
  - O total declarado, US$0,5005, soma os valores por execução arredondados para cima. O exato é US$0,500438.
- **Evidência:** a saída do `ledger_check.py` acima e as linhas citadas.
- **Correção:**
  - fundir as duas linhas;
  - escrever o total exato do ledger, ou declarar que o total é arredondado para cima;
  - fazer o mesmo em D6.

### m5 — **menor** — A guarda de rede dos testes não bloqueia DNS nem UDP

- **Local:** `tests/conftest.py:31-57`.
- **Problema:**
  - Só `connect` e `connect_ex` são interceptados.
  - Um teste novo ainda pode fazer `socket.getaddrinfo`, que vaza consultas DNS, ou `sendto` em UDP.
- **Correção:** interceptar também `socket.getaddrinfo`, `socket.socket.sendto` e `sendmsg` no mesmo fixture, com
  testes em `tests/test_guards.py`.

## Checagem 7 — Reprodutibilidade (protocolo §15.1)

Feita pelo worker, que leu o protocolo, `repro/`, `docs/` e os `__main__`. Rodou só `--help` e `sources check`.

| entregável §15.1 | comando documentado | manifesto/hash | estado |
|---|---|---|---|
| `protocol.md` | — (está em `docs/protocolo/…v0_2.md`) | `docs/protocolo/SHA256SUMS` | lacuna: o nome e o local diferem; o SUMS tem caminhos absolutos fora do repo |
| `sources_manifest.json` | `python -m habench.historical.sources build` (`docs/estudo_a/relatorio_estudo_a.md:12`) | sha256 internos; `sources check` sai com 0 | ok, mas depende de caminhos locais |
| `corpus_groups.csv`, `split_manifest.csv` | `python -m habench.data.splits build` (só no `usage` de `splits.py:225`) | os sha256 estão em `sources_manifest.json` e conferem | lacuna: o comando não está documentado; `splits.py:21,29` tem caminhos absolutos |
| `scenario_catalog.yaml`, `evidence_views.yaml` | escritos à mão | nenhum | lacuna: sem hash |
| `replay_manifest.json` | `scripts/replay/README.md:13-22` (Docker + MySQL) | hashes internos | parcial: o README cita `write_replay_manifest`, mas o relatório usa `scripts/replay/write_manifest.py` |
| `oracle/` | — (a verdade vem de `runner.batch`) | `view_manifests` por contraste | lacuna: não há `repro/oracle/` nem ponteiro |
| `baselines/` | — (`src/habench/methods/`) | — | lacuna: não há ponteiro |
| `runs/` | `python -m habench.runner --partition P --seed S --name N [--shard i/n]` (`docs/status/lead-gamma.md:93`) | `manifest.shard-*.json` com `manifest_sha256` | parcial: os comandos e as seeds dos lotes reais dev e cal não estão documentados; o lote cal estava em curso |
| `runs/` da campanha | `python -m habench.campaign run …` (`docs/campanha/execucoes.md`) | ledger | lacuna inevitável: exige chamadas pagas (D6) |
| `analysis/` | `python -m habench.eval score --partition … --batch …` (`docs/status/lead-beta.md:32`) | nenhum | lacuna: não há hash da verdade usada (ver I2) |
| `annotation_guide.md` | escrito à mão; os módulos de `annotation/` não têm CLI | — | lacuna: não há comando para gerar as planilhas |
| `deviations.md` | — (`docs/deviations.md`) | — | lacuna: o local difere do §15.1 |

### I4 — **importante** — Falta um ponto único de reprodução, e chaves e verdade ficam sem manifesto

- **Local:** `repro/`, que não tem `README` nem driver; `src/habench/views/layout.py:52-61`; `eval/driver.py`.
- **Problema:**
  1. Não há um comando único nem um README de reprodução. A ordem dos passos está espalhada por quatro documentos.
  2. `truth/hmac.key` é gerado com `secrets.token_bytes(32)` (`layout.py:59`) e não consta de nenhum manifesto. Uma
     regeneração produz `vid`, `ref` e handles diferentes.
  3. A verdade (`truth/*/contrasts/*.json`) e o parquet de análise não têm hash registrado. A análise não registra
     qual verdade pontuou, e isso causou I2.
  4. Os comandos e as seeds dos lotes reais dev e cal não estão documentados.
- **Correção:**
  - Criar `repro/README.md` com a sequência mínima e um comando por entregável, e com ponteiros para `oracle/`,
    `baselines/` e `deviations.md`.
  - Arquivar `hmac.key` com o pacote de verdade, fora do repo, com o sha256 no manifesto, ou derivá-lo de forma
    determinística de um segredo registrado.
  - Fazer `eval score` gravar um manifesto com o sha256 de cada arquivo de verdade lido e do parquet escrito.
  - Documentar os comandos dos lotes `cal-v1` e dev.

---

## Achados transversais

### I1 — **importante** — `scan_leaks` não é chamado no caminho de produção

- **Local:** `src/habench/views/isolation.py:159`. Não é usado em `views/build.py`, `runner/batch.py` nem
  `eval/driver.py`.
- **Problema:**
  - O scanner só roda em testes sobre vistas toy (`tests/test_views_build.py:141-144`).
  - As vistas reais são construídas e apagadas sob demanda sem varredura de rótulos.
  - A garantia "as vistas não vazam família, rótulo nem seed" (CLAUDE.md, SPEC §11.2) não é verificada nos dados
    reais.
- **Evidência:**
  - `rg scan_leaks src/` encontra só a definição.
  - A minha varredura das 616 vistas existentes não achou nada (checagem 2), então hoje não há vazamento. Falta só a
    guarda.
- **Correção:**
  - Chamar `scan_leaks(view_dir, termos)` em `build_view`, ou no runner logo depois de construir a vista.
  - Termos: `cid`, grupo, nome da vista, membros `patch:*`, família e subfamília, `semisynthetic` e a seed do lote.
  - Um acerto marca o contraste como inválido, e a contagem vai para o manifesto do lote.

### I2 — **importante** — `analysis/dev/smoke5` está obsoleto em relação à verdade atual

- **Local:** `/home/vinicius/hab-data/analysis/dev/smoke5/queries.parquet`, de 2026-09-30 20:32. Os arquivos
  `truth/dev/contrasts/*.json` foram reescritos às 22:07, com a identificação γ3 sobre U.
- **Problema:**
  - 26.899 de 169.092 linhas (15,9%) estão como `sem_verdade`.
  - Nenhuma célula `ambiguo` ou `indeterminado` aparece na análise, embora a verdade atual as tenha.
  - Com a verdade atual, 9.267 dessas linhas já são pontuáveis: 712 `ambiguo`, 1.720 `indeterminado`, 6.299
    `identificado` e 536 `inalterado`.
  - Restam 17.632 sem célula, por decisão (U só na amostra da família I, `decisoes.md`, A15). Qualquer número
    tirado do smoke5 hoje subestima as células sem a resposta completa.
- **Evidência:** a varredura `rescore_all.py` acima e
  `uv run python /tmp/audit/pq_probe.py` → `parquet mtime Wed Sep 30 20:32:45 2026`,
  `truth mtime Wed Sep 30 22:07:53 2026`.
- **Correção:**
  - Repontuar com `uv run python -m habench.eval score --partition dev --batch smoke5`.
  - Fazer o manifesto da análise registrar os hashes da verdade (I4).
  - Nos lotes finais, pontuar só depois de a verdade estar fechada.

### m2 — **menor** — A equivalência L3 × R-B não é transitiva

- **Local:** `src/habench/runner/matrix.py:63-68` e `eval/driver.py:169-173`.
- **Problema:**
  - `L3-* × R-B` aponta para `L2-* × R-B`, que é por sua vez um stub equivalente a `L2-* × R-A`.
  - O driver resolve um salto só, então 1.072 linhas (`L3-M` e `L3-R` × R-B) saem `sem_verdade` com estado
    `falha_de_execucao`.
  - Essas linhas não entram nos denominadores, mas aparecem como falha na coluna `state`.
- **Evidência:**

  ```
  $ uv run python -c "...Counter((view,cap,status,state,equivalent_to) for r in rows if state=='falha_de_execucao')"
  {('L3-M','R-B','sem_verdade','falha_de_execucao','L2-M|R-B'): 536, ('L3-R','R-B','sem_verdade','falha_de_execucao','L2-R|R-B'): 536}
  $ cat runs/dev/smoke5/caa8c722a8e21/L3-M__R-B__b16__m.json   →  "equivalent_to": ["L2-M", "R-B"]
  ```
- **Correção:**
  - Em `_equivalent`, quando a vista é L3 e não há `prep`, apontar para `("L2-…", "R-A")`.
  - No driver, seguir a cadeia de equivalências até uma execução real.

### m3 — **menor** — Metadados da verdade são visíveis ao método

- **Local:** `src/habench/views/isolation.py`. `os.stat` não gera evento de auditoria.
- **Problema:** `os.stat` sobre arquivos da verdade funciona dentro do filho (`stat truth file (metadata):
  SUCCEEDED -> '139321'`). O tamanho e a existência de arquivos da verdade vazam pouco, mas vazam.
- **Correção:** a restrição de SO recomendada em B2 (Landlock ou `bwrap`) fecha isso. Fora dela, registrar como
  limitação.

### m4 — **menor** — O rótulo semissintético é inferível por construção

- **Local:** SPEC §4.5 e `views/build.py:115-125`.
- **Problema:**
  - No núcleo determinístico, nenhum contraste real muda a resposta ACM entre x0 e x1.
  - Assim, "há um handle `ev:` em `factors()`" e "a resposta de x1 difere da de x0" equivalem a
    `origin = semisynthetic`. A medição dá 80 de 80 meds editados em vistas com patch e 0 de 1.261 nas demais.
  - O flag está só na verdade, como pedido, mas o método pode condicionar nele.
- **Correção:**
  - Registrar em `deviations.md` como limitação: a origem não é cega para o método.
  - Manter os resultados estratificados por `origin`, como o driver já faz.
  - Não afirmar cegamento da origem no relatório.

### m6 — **menor** — Os handles de patch se ligam entre vistas do mesmo contraste

- **Local:** `src/habench/views/layout.py:69-71`, onde `patch_handle = hid(key,"patch",cid,factor)`.
- **Problema:**
  - `vid` e `ref` dependem da vista e são não ligáveis.
  - O handle `ev:` é o mesmo em todas as vistas de um contraste.
  - Hoje o efeito é nulo, porque cada processo de método vê uma só vista. Mesmo assim, a não-ligabilidade entre
    vistas não vale literalmente.
- **Correção:** incluir o `vid` na derivação do handle. O lado do broker já guarda o mapa por vista. A alternativa é
  documentar que a ligação é aceita.

### m7 — **menor** — Ramos de completude e de `prep` sem cobertura em dados reais

- **Local:** dados `truth/{dev,cal}`, `runner/check.py:47-48` e SPEC §6.1 e §9.3 (células `incompleta`).
- **Problema:**
  - Nenhum contraste armazenado tem fator `prep` ou subconjunto inadmissível. As 1.052 alteradas são todas
    completas.
  - A célula `incompleta`, `contrafactual_indisponivel` e a admissibilidade de §5.3 só são exercitadas em toys,
    em EX-13 e nos testes de `test_spec_examples.py`.
  - Isso é coerente com D7.2 (família P só catalogada), mas o relatório não pode afirmar nada empírico sobre esses
    ramos.
- **Correção:** dizer isso no relatório e no pacote de reprodução, nos resultados por célula. Não exige código.

---

## Veredito: **congelar com correções**

**Correções obrigatórias antes do congelamento:**
1. **B1:** substituir o `pickle` do canal do broker por um formato de dados puro no lado do pai, com teste de
   regressão.
2. **B2:** negar `chdir`/`fchdir` e caminhos relativos no hook, com teste de regressão. Recomenda-se também uma
   restrição de SO (Landlock ou `bwrap`).
3. **I1:** chamar `scan_leaks` na construção das vistas reais.
4. **I2:** repontuar `smoke5` e gravar os hashes da verdade na análise. Para os lotes finais, pontuar só depois de a
   verdade estar fechada.
5. **I3:** decidir e registrar a relação entre as regras dummy de M e as de referência: alinhar ou declarar como
   desvio. Quantificar o efeito em H1a.
6. **I4:** criar `repro/README.md` com um comando por entregável e arquivar `hmac.key` com hash.

Os achados menores (m1 a m7) podem entrar como correções de documentação ou pequenas, sem bloquear.

Nenhum achado afeta a correção do oráculo, das tabelas de pontuação, da selagem do teste ou do controle de gasto,
que conferiram de forma independente.

---

**Rodapé 1 — reconferências próprias de resultados de worker.**
- Linhas duplicadas de `probe-02`: li `execucoes.md:30-39`.
- Uso de `SealedError`: li `views/layout.py:44-49`.
- Ausência de `prep` na verdade: conferi indiretamente. Nenhuma linha da análise tem célula `incompleta`, e `check_m`
  passa sem o ramo `contrafactual_indisponivel`.
- Testes: rodei
  `uv run pytest -q tests/test_isolation_hook.py tests/test_env_rpc.py tests/test_oracle_families.py
  tests/test_eval_score.py tests/test_spec_examples.py tests/test_methods_bugdoc.py tests/test_runner_acceptance.py
  tests/test_guards.py`, que deu `208 passed, 0 failed, 3 xfailed`.
- **Não rodei** a suíte completa nem testes `-m dumps`, porque as CPUs estavam ocupadas pelo lote cal.
