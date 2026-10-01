DONE: η

DECISÃO PARA A SESSÃO PRINCIPAL (DP-6): B3 × N1/N2 × R-A/R-C, b = 16, entrou só nos **contrastes cruzados** (família I
e a amostra `info_fraction`), os únicos cuja verdade tem identificação sobre U, que N1/N2 exigem. Opções:
(a′) só cruzados, como implementado, alinhado com M em N1/N2; (a) todos os contrastes, construindo U em todos (custo
e escopo novos); (b) nenhuma célula, com desvio. A opção é um único parâmetro (`native_b3` em `Batch.cells_for`).

# Status — lead η (portão de abertura e caminho de teste)

## Estado

Pronto. O portão (DP-12), a ligação dos pontos de selagem, o caminho de geração de teste (DP-2), o id calibrado de M
(DP-7) e B3 × N1/N2 (DP-6) estão implementados e testados. A suíte padrão está verde. Nada BLOCKED; há uma leitura a
confirmar (B3 só nos contrastes cruzados, abaixo).

## Feito

### 1. Portão (`src/habench/seal.py`)
- `is_open("test")` só é verdadeiro se todas as condições valem:
  - `<HAB_DATA_DIR>/truth/sealed/unseal.json` existe e tem `preregistration`, `date`, `freeze_manifest_sha256` e
    `sealed_levels_sha256`;
  - `freeze_manifest_sha256` é o SHA-256 de `repro/freeze_manifest.json`;
  - `sealed_levels_sha256` é o SHA-256 da lista selada, e ela é a mesma de `sealed_test_levels_sha256` no manifesto
    (checagem extra, a favor do fechamento);
  - `git diff <code_commit> HEAD -- src tests scripts third_party pyproject.toml uv.lock` é vazio;
  - `git status --porcelain` nesses caminhos é vazio. Isso inclui arquivos não rastreados e não ignorados: um `.py`
    novo em `src/` ou `tests/` muda o código.
- Commits só de documentação depois do congelamento não fecham o portão. Testado num repositório temporário, com o
  commit do manifesto depois do `code_commit`.
- Sem `unseal.json`, o portão só faz `stat` desse arquivo. Ele não lê a lista selada, o manifesto nem o git.
- Cada falha entra na mensagem do `SealedError`, com o motivo exato. `gate_reasons()` devolve a lista.
- O resultado fica em cache por processo, com chave nos `stat` do registro, do manifesto e da lista. Cada candidato
  de teste passa por `check_not_sealed`. `seal.cache_clear()` limpa o cache.
- `require_open` passa por `is_open`. Assim, os testes de θ que fazem monkeypatch de `seal.is_open` continuam valendo.
- `uv run python -m habench.seal status` imprime o estado e os motivos. Hoje: `test: closed`, porque não há registro
  de abertura.
- `seal.py` não importa `pipeline`, `oracle` nem `scenarios`, porque `views.layout` é importado no processo do
  método. O caminho da lista selada mora em `seal.sealed_levels_path()`, e `levels.sealed_levels_path()` delega a ele.

### 2. Ligação
- Passam a perguntar ao portão: `splits.meds_in`, `splits.evidence_for`, `splits.check_not_sealed`,
  `levels.check_partition`, `layout.check_partition` (com `PARTITIONS` incluindo `test`), `truth.write_truth`,
  `truth.build_truth` e a checagem defensiva de `Batch.run`. `build_view`, `Batch`, `load_inputs`, `views_dir` e
  `check_m` herdam a checagem de `layout.check_partition`, e `Contrast.validate` a herda de `check_not_sealed`.
- `check_not_sealed(meds, partition=...)`: numa geração dev/cal, medicamento de teste é recusado mesmo com o portão
  aberto. Um lote dev/cal nunca mistura teste.
- Continuam sempre selados para teste:
  - a campanha (`campaign/schedule.py`), porque não consulta o portão (testado com o portão aberto);
  - o kit de anotação, que não lê partições;
  - `oracle/identify.py:66`, que ficou como estava.

### 3. Geração de teste (DP-2)
- `levels.thresholds(partition)` devolve a lista selada para `test` e a grade dev/cal para as outras.
  `levels.levels("test")` junta os categóricos do catálogo com os limiares selados.
- `config.load_config(partition="test")` troca os níveis de limiar e as mudanças de limiar da família F pela lista
  selada. `_check(cfg, partition)` aceita os níveis selados no teste e recusa lista selada que se sobreponha a dev/cal.
  O YAML continua sendo checado contra dev/cal.
- Por família, cada uma com a sua restrição:
  - **N(b):** faixa vazia;
  - **F:** simples e de borda, com patch de borda em t1;
  - **I declarada:** bases tiradas das mudanças de F;
  - **I `alt_threshold`:** sorteio da lista selada;
  - **X(ii):** `t1 > t0`, e o slot do outro limiar.
- **I `alt_threshold_border` no teste.** Em dev/cal, o patch de borda fica no limiar de V1. No teste, x0 = x1 = V1
  com `ent_thr` num nível selado t, e o patch leva um score exatamente a t, com `above = t`, como em `alt_threshold`.
  Isso segue a DP-2 ("I (variante alt e patches de borda)") e o §2.3, em que os níveis selados entram como nível x1.
  - O RNG tem rótulo próprio, `("I", "alt_border")`.
- Candidato sem nível selado admissível é descartado, com motivo `no_admissible_sealed_level:<fator ou subfamília>`
  no `GenerationReport`. Em dev/cal, os motivos de antes não mudam.
- X(iii) nunca é gerado no teste (D7.10).
- X(i) é marcado nas duas granularidades, `v1_to_v2_bundle` e `v1_to_v2_components` (§2.2).
  - `Scenario.confirmatory` e `scenarios.base.is_confirmatory(family, subfamily)`.
  - `Scenario.to_json` não mudou.
- **Dev/cal intactos.** A saída canônica e o relatório da geração toy (dev e cal) são byte a byte iguais aos de
  antes da mudança. Os hashes estão fixados em `tests/test_scenarios_test_partition.py`, e a equivalência com o
  `cal-v1` depende disso.

**Chave para a avaliação (θ / sessão principal):** `truth/<partição>/scenarios/<cid>.json` ganha
`"confirmatory": false` para X(i) e `true` para os outros cenários. Metas gravadas antes não têm a chave, e a leitura
deve tratar a ausência como `true`. Hoje `eval/driver.py` só exclui X(iii), pelo prefixo `iii`. Para tirar X(i) de
H1a, dos estratos de H1b e do controle nulo, ele precisa ler essa chave.

### 4. Métodos (DP-7)
- `matrix.calibrated_id(repo)` lê `repro/calibration.json` (`value`) no momento da chamada, com `m` como fallback.
  - Tem a mesma semântica de `eval.driver.calibrated_method`, e um teste confere as duas.
  - Não importa o driver, para não puxar numpy e pyarrow para o runner.
- O cruzamento de informação vale para todo id de `{"m", calibrado} ∩ methods`. Com o calibrado igual a `m`, nada
  muda. Com `--methods b0,b1,b2,b3,bugdoc,m_lenient` e o calibrado `m_lenient`, o cruzado é `m_lenient`.

### 5. B3 × N1/N2 (DP-6)
- **B3 roda em N1/N2 sem semântica nova.**
  - Em R-C, ele se abstém com `informacao_insuficiente`, "output diff only" (`methods/b3.py:53-54`).
  - Em R-A, ele faz replay pelo broker. Um `S` recusado pela expressibilidade volta `Unavailable`, que o B3 já trata
    (`b3.py:73-74`, `97-98`).
  - Rodei um lote toy de B3 em N1/N2 × R-A/R-C e pontuei com `driver.score_batch`: as quatro células saíram `scored`.
- Células acrescentadas: B3 × N1/N2 × R-A/R-C, b = 16, com `cells(..., native_b3=True)`. `Batch.cells_for` liga a
  opção só quando a partição é `test`, e dev/cal não ganham essas células.
- **Leitura a confirmar:** as células só entram nos **contrastes cruzados** (família I e a amostra `info_fraction`).
  - Motivo: N1/N2 sempre precisam de identificação sobre U (`CellSpec.u_needed`, `truth.py:87`), e a verdade só a
    constrói para os contrastes cruzados. Fora deles, a célula sairia `sem_verdade`.
  - Isso também alinha a comparação de algoritmo em N1/N2: B3 e M nas mesmas vistas e nos mesmos contrastes.
  - Estender a todos os contrastes exigiria U em todos, o que muda custo e escopo (S§8.4). Não fiz isso.

## Em andamento

Nada.

## Próximo (sessão principal)

1. Decidir B3 × N1/N2 (topo deste arquivo).
2. Fazer a avaliação ler `"confirmatory"` (acima).
3. Merge com ζ. Em `runner/batch.py` mexi em quatro pontos:
   - os imports `from habench import seal` e `from habench.scenarios.base import is_confirmatory` (saiu o import de
     `SealedError`);
   - a linha `"confirmatory"` no dict `meta` de `Batch.truth`, logo depois de `"notes"`;
   - `native_b3=` em `cells_for`;
   - a checagem defensiva em `run`, além da docstring do módulo.

## Testes

- `uv run pytest -q` → `1034 passed, 49 deselected, 3 xfailed, 3 warnings in 155.15s (0:02:35)`.
- Novos ou reescritos:
  - `tests/test_seal.py`, com 25 funções de teste: portão num repositório git temporário, cada motivo de fechamento,
    `status`, a ligação com o portão aberto e fechado, e a campanha selada com o portão aberto;
  - `tests/test_scenarios_test_partition.py`, com 15: regressão dev/cal, geração de teste só com níveis selados, sem
    X(iii), X(i) marcado, descartes por nível inadmissível, config e determinismo;
  - `tests/test_runner_matrix.py`: o id calibrado e B3 nativo, inclusive o lote toy pontuado.
- Todos usam um `HAB_DATA_DIR` temporário e uma lista selada falsa. Nada lê nem cria a lista selada real.

## Números re-derivados

Nenhum.

## Perguntas / BLOCKED

Nada BLOCKED. A decisão de B3 × N1/N2 está no topo.

## Desvios propostos

Nenhum. Se a sessão principal preferir B3 × N1/N2 fora dos contrastes cruzados sem construir U, isso seria desvio
(DP-6 b).

## REQUEST

- **`runner/__main__.py` (dono: ζ): pular `check_m` quando a partição for selada.**
  - Hoje `check_m` roda no fim de cada shard sempre que `"m"` está em `methods`. Isso vale também no teste, quando
    «CAL» = `m` (DP-7).
  - Ele lê toda a verdade de teste já pronta, inclusive a de outros shards. Imprime até 20 divergências de M contra o
    oráculo e grava `m_mismatches` no manifesto do shard.
  - Isso é métrica de teste vista antes de todos os shards terminarem, contra §8.2 e DP-13.
  - Sugestão: `if a.partition not in seal.SEALED` antes de `check_m`. Não levantar erro dentro de `check.py`: isso
    derrubaria o shard depois do lote, sem a atualização final do manifesto.
- Nenhuma dependência nova.
