DONE: ε

# Status — lead ε (protocolo confirmatório v1.0)

## Estado

Pronto: `docs/protocolo_confirmatorio_v1_0.md` está escrito. Ele tem 16 decisões pendentes (DP-1 a DP-16) para a
sessão principal.

## Feito

- Escrevi `docs/protocolo_confirmatorio_v1_0.md`, com as seções 1 a 10 do brief. Cada regra cita P§, S§, D ou
  Dec, e não há valores de nível de teste.
- Fiz o inventário da selagem em `src/` e a proposta de abertura (abaixo).
- Conferi a regra de números. O regex de `seal_test_levels.py` aplicado ao documento só encontra 0,02, 0,025 e 0,2,
  todos fora da grade [0,50; 0,75]. O documento não queima nenhum valor novo da grade.

## Em andamento

Nada.

## Próximo (sessão principal)

1. Resolver DP-1 a DP-16 no documento.
2. Preencher «CAL» e «PREC» pelos arquivos, quando o `cal-v1` terminar.
3. Seguir a ordem de pré-condições de §1 do documento.

## Testes

Nenhum teste foi rodado. É uma tarefa só de documentação, e as CPUs estão ocupadas pelo lote. Também não rodei
`--help`: os argumentos foram lidos direto do argparse em `runner/__main__.py` e `eval/__main__.py`.

## Números re-derivados

| valor | comando | arquivo |
|---|---|---|
| 600 grupos de teste | Grep `,test,` com contagem (600 linhas) | `repro/split_manifest.csv` |
| burn-check: nenhum valor da grade | `python3` com o regex `NUMBER` de `seal_test_levels.py` sobre o documento | `docs/protocolo_confirmatorio_v1_0.md` |

## Inventário dos pontos de selagem em `src/`

| arquivo:linha | o que bloqueia |
|---|---|
| `types.py:74` | define `SealedError` |
| `data/splits.py:178-183` (`meds_in`) | lista de medicamentos de `test` |
| `data/splits.py:186-189` (`check_not_sealed`) | qualquer conjunto de medicamentos que contenha um medicamento de teste |
| `data/splits.py:192-196` (`evidence_for`) | evidência de `test`, via `meds_in` |
| `scenarios/levels.py:24-29` (`check_partition`) | geração de cenários para `test`; só dev/cal são permitidos |
| `scenarios/levels.py:40-42` (`levels`) | níveis de `test`, via `check_partition` |
| `scenarios/levels.py:50-54` (`test_levels`) | leitura da lista selada enquanto o arquivo não existe |
| `scenarios/generate.py:34` (`manifest_groups`) | grupos de `test` |
| `scenarios/generate.py:88, 94` (`generate_with_report`) | geração para `test`, e medicamentos de teste em grupos passados à mão |
| `scenarios/base.py:99-104` (`Ctx.contrast`) | contraste com medicamentos de teste (`make_contrast` → `validate`) |
| `oracle/contrast.py:99-104` (`validate`), `:269, :287` (`make_contrast`) | contraste com medicamentos de teste quando `check_sealed=True` |
| `oracle/identify.py:66` | **desvio deliberado**: `check_sealed=False` nas histórias hipotéticas de U, que reusam os medicamentos de um contraste já checado |
| `oracle/truth.py:291-293` (`write_truth`) | gravação de verdade com `partition == "test"` |
| `oracle/truth.py:362-363` (`build_truth`) | construção de verdade para `test` |
| `views/layout.py:44-49` (`check_partition`) | vistas de `test`; só dev/cal |
| `views/layout.py:36-37` (`views_root`), `:141` (lado broker) | caminhos de vista e de lado broker de `test` |
| `views/build.py:236, 243` (`build_view`) | construção de vista de `test` |
| `runner/batch.py:88` (`Batch`, na construção) | lote de `test` |
| `runner/batch.py:265-266` | defensivo: cenário de teste dentro de um lote |
| `runner/batch.py:398, 403` (`load_inputs`) | entradas de `test` |
| `runner/batch.py:413` (`views_dir`) | diretório de vistas de `test` |
| `runner/check.py:25` (`check_m`) | checagem de M num lote de `test` |
| `runner/__main__.py:28` | aceita `test` no argparse; a recusa vem de `load_inputs` e `manifest_groups` |
| `eval/driver.py:63-67` (`check_partition`), `:497` (`paths`) | pontuação de `test` |
| `eval/driver.py:74-75` (`load_truths`) | verdade com `partition == "test"` encontrada no disco |
| `eval/driver.py:165` (`score_batch`) | contraste pontuado com medicamentos de teste |
| `eval/__main__.py:20, 25` | `score` e `precision` só aceitam `dev`/`cal` (argparse); `calibrate` é fixo em cal (`calibrate.py:55`) |
| `campaign/schedule.py:57-61` (`open_groups`), `:68-76` (`select_groups`) | textos de teste na campanha |
| `campaign/cli.py:340` | converte `SealedError` em erro de CLI |
| `scripts/freeze/write_freeze_manifest.py:28` | `PARTITIONS = ("dev", "cal")`: o manifesto não cobre verdade de teste |

Consistente com a auditoria final, checagem 5: 28 entradas, das quais 25 levantam `SealedError` e 3 são recusadas
pelo argparse ou por serem fixas em cal. Não mapeei linha a linha.

**O que falta para o caminho de teste, além da selagem** (não basta abrir o portão):
- `scenarios/families.py:127, 289` e `scenarios/xfamily.py:140, 151` sorteiam limiares só de `DEV_CAL_THRESHOLDS`.
- `scenarios/config.py:43-46` exige que os níveis do YAML sejam os de dev/cal. `test_levels()` não tem nenhum
  chamador.
- `scenarios/generate.py:69` gera X(iii) sem olhar a partição.
- `eval/driver.py` rotula tudo como `EXPLORATORY` e não monta o Holm. `stats.holm` existe, mas não é chamado.
- `h1a_rows`, `h1b_rows`, `precision.inputs` e `matrix.cells:95` estão presos ao id `m`.
- A sensibilidade `K = ∅` não está implementada (`driver.py:464`).

## Proposta de abertura (sem código)

1. **Portão central.** Um módulo novo, por exemplo `habench/seal.py`, com `require_open(partition)`.
   - Para `test`, levanta `SealedError` salvo se existir `<HAB_DATA_DIR>/truth/sealed/unseal.json`, criado pelo
     usuário.
   - O registro de abertura traz: o id do pré-registro, a data, o SHA-256 de `repro/freeze_manifest.json` e o
     SHA-256 da lista selada.
   - O portão confere esses dois hashes. Confere também que HEAD é o commit da tag `freeze-v1.0`, e que
     `git diff --name-only <code_commit> HEAD` lista só o manifesto. O manifesto grava o HEAD de antes do seu
     próprio commit. A checagem considera só arquivos rastreados (`--untracked-files=no`).
2. **Ligação.** Todos os pontos da tabela acima chamam o portão, no lugar do teste literal `partition == "test"`.
   - `check_not_sealed` passa a recusar os medicamentos de teste só se o portão estiver fechado.
   - Exceções, que continuam sempre seladas: `campaign/schedule.py` (campanha não autorizada) e o caminho do Q3.
   - `oracle/identify.py:66` fica como está.
3. **Caminho de teste no `code_commit`.** Inerte enquanto o portão estiver fechado. Inclui: os níveis selados na
   geração (DP-2), sem X(iii); X(i) marcado; o argparse do eval aceitando `test` com rótulo confirmatório; o Holm com
   `p_H2 = 1`; o id «CAL»; e `K = ∅` (DP-11).
4. **Testes, também no `code_commit`.**
   - Sem `unseal.json`, todos os testes atuais de `SealedError` continuam verdes.
   - Com um `unseal.json` de brinquedo, cujos hashes não conferem, o portão continua fechado.
   - Com hashes que conferem num `HAB_DATA_DIR` temporário, o portão abre só para `test`, e a campanha continua
     selada.

A opção alternativa, um patch hasheado e aplicado depois do pré-registro, está em DP-12. Recomendo a proposta acima:
nenhuma mudança de código depois do pré-registro (P§14).

## Perguntas / BLOCKED

Nada BLOCKED. As escolhas abertas estão no documento como `[DECISÃO PENDENTE]`:

| DP | assunto | recomendação |
|---|---|---|
| DP-1 | onde gravar commit e hashes do congelamento sem ciclo de hash | anotação da tag + registro fora dos arquivos com hash |
| DP-2 | como cada família usa os níveis selados | trocar todo sorteio de dev/cal pela lista selada, com as restrições de cada família |
| DP-3 | "combinações não usadas em dev/cal" dos categóricos | não restringir; declarar a limitação |
| DP-4 | semente do teste | 20260930 |
| DP-5 | o corte de U por tempo depende da carga | manter 2 s, registrar a carga e relatar `|Q_ind|` |
| DP-6 | B3 nas vistas N1/N2 não está na matriz | acrescentar as células antes do congelamento |
| DP-7 | `calibration.json` sem valor aceitável | M estrito, relatando o risco acima da meta |
| DP-8 | p de H1a no Holm sob identidade por construção | p = 1 |
| DP-9 | com que n comparar o `smallest_n` | 600 × fração de grupos de cal com pares H1a, fixado no congelamento |
| DP-10 | p de H1b no Holm se a guarda falhar | p = 1 |
| DP-11 | `K = ∅` não implementada | implementar antes do congelamento |
| DP-12 | forma da abertura | portão no `code_commit` + registro do usuário |
| DP-13 | regras de parada | sem análise interina; parar só por violação de integridade |
| DP-14 | repetição após `falha_de_execucao` | só retomar por falha de infraestrutura; não refazer erro de método |
| DP-15 | como H2 entraria depois | pré-registro próprio, sem revisitar o Holm de H1a/H1b |
| DP-16 | orçamento de H1b (S§13.1 não fixa) | b = 16, o único em que a família I é cruzada |

## Desvios propostos

- **I3 (auditoria final).** As regras dummy de M (`methods/evidence_rules.dummy`) são um subconjunto correto das
  regras de referência (`oracle.dummies.certificate`) que definem a necessidade. O teste diferencial é o commit
  `3adbc85`.
  - Consequência: em b = 16, M pode devolver `orcamento_esgotado` com necessidade ≤ 16, e isso é pontuado como
    `abstencao_desnecessaria`.
  - Hoje isso não está em D8. Proponho registrar como D8.6 ou D9, com o relatório de H1a contando essas abstenções.
- **X(i) em todo o confirmatório.** D2 já diz "fora do conjunto confirmatório". O documento explicita que isso
  inclui os estratos de H1b, via amostra da família I. Não é desvio novo; é só uma leitura a confirmar.
- **DP-6(b)**, se for escolhida: B3 sem as vistas N1/N2.

## REQUEST

Nenhuma dependência nova.
