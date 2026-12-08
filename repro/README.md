# Pacote de reprodução (protocolo v0.2, §15.1)

Todos os comandos rodam na raiz do repositório.

## Ambiente

**Pré-requisitos.** uv ≥ 0.12.4 e Python 3.12. Instale com `uv sync`; o extra `--extra campaign` só é necessário para o Estudo C.

**Variáveis de ambiente.**
- `HAB_DATA_DIR` (padrão `/home/vinicius/hab-data`) guarda os dados derivados, a verdade, as vistas, as execuções e a campanha. Fica fora do repositório.
- `HAB_DUMPS_DIR` (padrão `/home/vinicius/healdb-reconstrucao/x`) aponta para os dumps históricos, que são somente leitura.

**Caminhos absolutos ainda fixos no código.**
- `/home/vinicius/healdb-reconstrucao/out/extend_amostra.csv` (`data/splits.py`).
- `<HAB_DATA_DIR>/corpus/strata.csv`.

**Testes.**
- Suíte padrão: `uv run pytest` (o `addopts` do projeto exclui `docker`, `paid` e `dumps`; não passe outro `-m`).
- Fidelidade aos dumps: `uv run pytest -m dumps`.
- O `tests/conftest.py` bloqueia rede, DNS e credenciais AWS em todos os testes.

## Sequência e entregáveis

| # | entregável §15.1 | onde está | comando | conferência |
|---|---|---|---|---|
| 1 | `protocol.md` | `docs/protocolo/Protocolo_Experimental_HealDB_Revisado_v0_2.md` | — | `cd docs/protocolo && sha256sum -c SHA256SUMS`¹ |
| 2 | snapshots | `<HAB_DATA_DIR>/snapshots/{v1,v2,g0327}/` | `uv run python -m habench.data.store build all` | sha256 em `sources_manifest.json` |
| 3 | `sources_manifest.json` | `repro/` | `uv run python -m habench.historical.sources build` | `... sources check` sai com 0 |
| 4 | `corpus_groups.csv`, `split_manifest.csv` | `repro/` | `uv run python -m habench.data.splits build` | sha256 em `sources_manifest.json` |
| 5 | Estudo A | `docs/estudo_a/relatorio_estudo_a.md`, `repro/claims_study_a.yaml` | os comandos listados no início do relatório | `uv run pytest -m dumps tests/test_pipeline_*.py tests/test_historical_*.py` |
| 6 | `replay_manifest.json` | `repro/` | `scripts/replay/README.md`: Docker, MySQL 8.0.33 e `HAB_MYSQL_PASSWORD`; depois `uv run python -m habench.historical.xval compare` e `uv run python scripts/replay/write_manifest.py` | hashes internos |
| 7 | `scenario_catalog.yaml`, `evidence_views.yaml` | `repro/` | escritos à mão, versionados | sha256 em `freeze_manifest.json` |
| 8 | `oracle/` (verdade) | `<HAB_DATA_DIR>/truth/<partição>/contrasts/*.json`, fora do repo, porque o método não pode lê-la | gerada pelo runner (linha 10) | sha256 da árvore de cal em `freeze_manifest.json` (dev fica fora: o `dev-s60` roda depois do congelamento e continua escrevendo `truth/dev`) |
| 9 | `baselines/` | `src/habench/methods/`: `b0`, `b1`, `b2`, `b3`, `bugdoc_adapter` (vendorizado em `third_party/bugdoc/`) e `m` | — | testes `tests/test_methods_*.py` |
| 10 | `runs/` | `<HAB_DATA_DIR>/runs/<partição>/<lote>/` | ver "Lotes dev/cal" | `manifest.shard-*.json` com `manifest_sha256` |
| 11 | `analysis/` | `repro/analysis/<partição>_<lote>/` e `<HAB_DATA_DIR>/analysis/` | `uv run python -m habench.eval score --partition P --batch N` | ver "Análise" |
| 12 | campanha (Estudo C) | `<HAB_DATA_DIR>/campaign/`, com ledger cumulativo | ver "Campanha" | `campaign status` e o ledger |
| 13 | `annotation_guide.md` | `repro/` | o kit `habench.annotation` é só uma API Python, sem CLI. A amostragem real só ocorre depois da abertura do teste | `tests/test_annotation_*.py` |
| 14 | `deviations.md` | `docs/deviations.md`, com as decisões em `docs/decisoes.md` | — | — |
| 15 | `freeze_manifest.json` | `repro/` | ver "Congelamento" | tag `freeze-v1.0` |

¹ A linha do protocolo usa caminho relativo. As fontes F1, F2 e F3 ficam fora do repositório, com caminhos absolutos.

## Lotes dev/cal (Estudo B, não confirmatórios)

Os lotes rodaram em 8 shards, um processo por CPU. Os parâmetros exatos de cada lote ficam no seu manifesto.

```
# cal completo (calibração §13.5)
for i in 0 1 2 3 4 5 6 7; do
  uv run python -u -m habench.runner --partition cal --seed 20260930 --name cal-v1 --ident-budget 2 \
    --methods b0,b1,b2,b3,bugdoc,m,m_lenient --shard "$i/8" &
done; wait

# opcional, depois do congelamento: amostra semeada de 60 grupos de dev, com o código congelado
# (orçamento de trabalho padrão, com K = ∅). Não foi executado nesta fase.
for i in 0 1 2 3 4 5 6 7; do
  uv run python -u -m habench.runner --partition dev --seed 20260930 --name dev-s60 \
    --sample-groups 60 --shard "$i/8" &
done; wait
```

- O runner é retomável: um contraste já completo não é refeito.
- `--partition test` levanta `SealedError`.
- `smoke5` e `smoke5b` são lotes de desenvolvimento, substituídos pelos lotes acima.

## Análise

```
uv run python -m habench.eval score --partition cal --batch cal-v1
uv run python -m habench.eval score --partition dev --batch dev-s60   # só se o dev-s60 opcional rodar
uv run python -m habench.eval calibrate --batch cal-v1        # -> repro/calibration.json
uv run python -m habench.eval precision --partition cal --batch cal-v1
```

- O bootstrap usa B = 2000 e semente 20260930, por grupo documental.
- A pontuação só roda depois que o lote termina, para que a verdade lida esteja fechada (auditoria final, I2).

## Campanha (Estudo C)

```
S=/home/vinicius/hab-data/campaign/schedules
uv run --extra campaign python -m habench.campaign plan-smoke --plan repro/campaign_plan.yaml --out $S/smoke.json
uv run --extra campaign python -m habench.campaign plan-pilot --plan repro/campaign_plan.yaml --out $S/pilot.json
uv run --extra campaign python -m habench.campaign estimate --plan repro/campaign_plan.yaml --schedule $S/pilot.json
HAB_PAID_CALLS=1 uv run --extra campaign python -m habench.campaign run --plan repro/campaign_plan.yaml \
  --schedule $S/pilot.json --run-id <id> --paid --budget-usd <x>
uv run --extra campaign python -m habench.campaign status --run-id <id> --schedule $S/pilot.json
uv run --extra campaign python -m habench.campaign compare --run-id <id>
```

- Sem `HAB_PAID_CALLS=1`, `--paid` e `--budget-usd`, nada é cobrado (dry-run).
- O teto cumulativo autorizado é US$30.
- Execuções, custos e bloqueios da conta AWS estão em `docs/campanha/execucoes.md` e no desvio D6.

## Chaves e segredos

- **`<HAB_DATA_DIR>/truth/hmac.key`** (32 bytes, gerado uma vez) define os ids das vistas, as referências e os handles.
  - Regenerá-lo muda todos os ids. Ele deve ser arquivado junto com a verdade.
  - O sha256 está em `freeze_manifest.json`; nunca versione a chave.
- **A lista selada dos níveis exclusivos do teste** fica em `<HAB_DATA_DIR>/truth/sealed/test_levels.json`, com modo 0600.
  - Só o sha256 dela é publicado.
- **MySQL do replay.** A senha descartável vem só de `HAB_MYSQL_PASSWORD`.

## Congelamento (P4)

```
# equivalência: amostra de cal reexecutada com o código congelado, numa worktree e num HAB_DATA_DIR novos
uv run python scripts/freeze/check_equivalence.py --ref <runs/cal/cal-v1> --ref-truth <truth/cal> \
    --new <runs/cal/cal-eqf> --new-truth <truth/cal da reexecução> --require-k0
uv run python scripts/freeze/seal_test_levels.py      # sorteia e sela os níveis só de teste; imprime só o sha256
uv run python scripts/freeze/write_freeze_manifest.py # árvore limpa; grava repro/freeze_manifest.json
uv run python -m habench.seal status                  # sem registro de abertura: test fechado
```

`repro/freeze_manifest.json` registra:
- o commit do código;
- os hashes do SPEC, do protocolo, dos manifestos de split, catálogo e vistas, da calibração e da simulação de precisão;
- a árvore da verdade de cal e os manifestos do `cal-v1`;
- o sha256 da lista selada e o de `hmac.key`.

O protocolo confirmatório é `docs/protocolo_confirmatorio_v1_0.md`. A tag local é `freeze-v1.0`, e
`docs/freeze_record.md` traz os hashes e o passo a passo da abertura.
