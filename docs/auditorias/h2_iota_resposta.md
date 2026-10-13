# Resposta do lead ι à auditoria da fase H2

Auditoria: `docs/auditorias/h2_iota.md`, de um Opus headless separado (U4) sobre o candidato `ebb94e0`. Veredito:
**candidato com correções**, com 0 bloqueantes, 0 importantes e 6 menores. O relatório veio do branch `audit-iota`
(`00ba5d7`) por `git checkout`, sem merge. A execução custou US$ 10,34 em 152 turnos e 40 min.

Cada achado tem abaixo a correção e a evidência. Nenhuma correção muda um número, uma regra ou a classificação.

## A-1 (menor): nulo "marginal" da simulação fora do §17

**Correção:**
- D-H2.22 no spec (§14.3 e §17), marcada como acréscimo depois da auditoria;
- citação na §6.2 do pré-registro;
- a execução opcional pedida: a simulação inteira de novo, com os nulos literais do §14.3, mesmos tamanhos e
  sementes (`repro/analysis/h2_precision_sim_literal.json`, `simulacao_h2.md` §10).

**Resultado.** A classificação é a mesma: **exploratória**, com (A).
- **Erro tipo I com (A) nos nulos literais:** de 0,091 a 0,256 (difuso 0,234; K = 4: 0,256), contra a tolerância de
  0,0281. Nos marginais era de 0,091 a 0,254.
- **Perda realizada nos nulos literais:** de 0,0196 a 0,0202.
- **Fora dos nulos, a saída é idêntica à decisória:** só `nulls`, `settings.null_marginal` e `timing` diferem.
- SHA-256 da saída: `23bc921e…f9ca`.

**Anterioridade da decisão 1.** O git não prova quando o texto foi escrito, mas mostra a ordem do código e da
execução:
- `25e04b4` (16:47:55) traz `null_marginal` e o teste `test_the_marginal_nulls_also_account_for_unavailable_references`;
- o pid da execução decisória é de 16:48:07, 12 s depois;
- `logs/h2_sim.log` traz o comando com `--null-marginal` e termina às 17:02:03;
- é a única execução completa da simulação antes da auditoria.

## A-2 (menor): teste offline sem o fecho transitivo

**Correção.**
- `campaign/realizations.py` não importa mais `habench.campaign.runner`. As quatro constantes `KIND_*` foram copiadas,
  como `_TERMINAL_STATES` já era copiada de `campaign.cli`.
- `tests/test_h2_offline.py` ganhou dois testes, e `CALL_MODULES` passou a incluir `runner`, `acm`, `translate` e
  `money`. O script de diagnóstico entrou nas varreduras.
  - `test_the_import_closure_reaches_no_collection_or_aws_module_and_no_network_library` percorre o fecho dos
    imports (AST, inclusive dentro de funções) a partir dos 13 módulos e do script de diagnóstico. Nenhum módulo de
    coleta ou da AWS pode aparecer, e nenhum módulo no caminho pode importar biblioteca de rede.
  - `test_the_record_kinds_copied_in_realizations_are_those_of_the_collection_runner` confere as cópias.

**Evidência.**
- Com o import de `runner` reposto num mutante temporário, 2 testes falham: a varredura direta e o fecho. O arquivo
  voltou byte a byte (SHA-256 `4c4029ef…d216`).
- O fecho atual alcança, de `habench.campaign`, só `calls`, `compare`, `contrasts`, `h2_guard`, `h2_matrix`, `plan`,
  `realizations` e `texts`.

## A-3 e A-4 (menores): canais laterais do isolamento e condição inferível

**Correção.** D-H2.23 e D-H2.24 foram declaradas no spec §7 e no §17, e o §19, item 7, ganhou o pedido à sessão
principal:
- lançar os lotes da campanha de teste com o cwd fora do repositório ou com `python -P`;
- se quiser, negar `os.stat` sob a raiz da verdade no hook, o que muda o núcleo congelado e é decisão dela.

O código não mudou: `views/isolation.py` é núcleo congelado.

## A-5 (menor): manifesto sem digests por árvore

**Correção.**
- `eval/h2_manifest.py` grava, para cada árvore de verdade (`truth/<p>`, com as vistas e os manifestos de vista) e de
  execuções (`runs/<p>/<lote>`), uma listagem `caminho<TAB>SHA-256`:
  - sem os tempos (`meter`, `truth_seconds`);
  - sem os manifestos de shard, que têm hash próprio;
  - em `/home/vinicius/hab-data/h2/digests/`.
- O manifesto registra, por árvore, o número de arquivos e o SHA-256 da listagem, igual ao `sha256sum` do arquivo.
  Assim um replay parcial pode ser conferido arquivo a arquivo.
- O campo `head_is` diz que `head` é o commit anterior ao que grava o manifesto.
- Teste: `test_tree_digests_ignore_timings_and_shard_manifests_and_name_their_listing`.
- **Conferência.** O replay de 2 grupos que o auditor fez (`/tmp/audit-iota/rerun`) foi comparado, arquivo a arquivo,
  com as listagens gravadas: verdade 758/758 e execuções 375/375 idênticas. Nenhum arquivo do replay falta nas
  listagens.
- **Replay com o código final.** Os mesmos 2 grupos foram refeitos com o código final (`d342778`, depois da mudança em
  `realizations.py`) em `/tmp/iota_replay`, com o mesmo resultado: 758/758 e 375/375. Guarda `08-post-replay`
  idêntica à base.

## A-6 (menor): "x0 = V1" mais estreito que o implementado

**Correção.** Errata em §4 e na linha D-H2.13 do §17, marcadas como acréscimo depois da auditoria. As famílias M e
`I/declared_trait` partem do nível de origem do gerador do Estudo B: 379 dos 2.903 contrastes. O código não mudou.

## Itens que a auditoria não verificou

Ficam como **não verificados pela auditoria independente**. Abaixo, o que o lead tem para cada um, sem o valor de uma
conferência independente:
- **D-H2.15 sobre os dados.** Coberta só pelo teste de unidade
  `tests/test_campaign_contrasts.py::test_campaign_keys_include_codes_only_in_e_b` e pela leitura de código do
  auditor.
- **Concordância por bloco.** O LOBO foi recalculado pelo auditor; a concordância, não.
- **Paridade `h2_test_fast` ≡ `eval.h2.h2_test`.** Teste bit a bit
  `tests/test_eval_h2_sim.py::test_the_fast_engine_equals_h2_test_bit_for_bit`, mais o teste de propriedade
  `test_property_summary_and_fast_engine_agree_with_the_reference_implementations`.
- **Anterioridade da decisão 1.** Ver A-1. A execução literal tira a dependência da classificação em relação à
  decisão.

## Permissões negadas ao auditor

Nove comandos de shell foram negados: `mkdir`/`cp`, `rtk proxy`, `git -C` e um heredoc. Segundo o auditor, nenhuma
negação bloqueou uma conferência: ele refez o trabalho por scripts em `/tmp/audit-iota/` ou pelo `git log` simples.
Os quatro itens não verificados acima não vêm de negações.
