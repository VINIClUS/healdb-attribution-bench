# Registro do congelamento P4 — `freeze-v1.0`

**Data:** 2026-10-01. **Tag:** `freeze-v1.0` (anotada), sobre o commit do manifesto.

O congelamento fixa tudo o que a execução confirmatória usa antes de qualquer contato com a partição de teste. O teste
continua selado: a abertura depende do pré-registro e do registro de abertura, ambos do usuário (§"Como abrir o
teste").

## O que está congelado

| item | onde | o que o portão confere |
|---|---|---|
| código | `src`, `tests`, `scripts`, `third_party`, `pyproject.toml`, `uv.lock` no `code_commit` | nenhuma diferença entre o `code_commit` e HEAD, nem mudança não comitada |
| parâmetros lidos fora do código | `repro/calibration.json`, `repro/analysis/precision_sim.json`, `repro/scenario_catalog.yaml`, `repro/split_manifest.csv`, `repro/corpus_groups.csv` | SHA-256 igual ao do manifesto (`habench.seal.FROZEN_INPUTS`) |
| níveis de teste | `<HAB_DATA_DIR>/truth/sealed/test_levels.json`, fora do repo; os valores não foram lidos nem impressos | SHA-256 igual ao do registro de abertura e ao do manifesto |
| chave dos ids de vista | `<HAB_DATA_DIR>/truth/hmac.key` | SHA-256 igual ao do manifesto |
| arquivos normativos e de reprodução | `repro/freeze_manifest.json`, campo `files` | (registro; o protocolo e o SPEC estão entre eles) |
| verdade de cal e lote `cal-v1` | `repro/freeze_manifest.json`, campos `truth` e `runs` | (registro da base da calibração) |

## Hashes

| item | valor |
|---|---|
| `code_commit` | `720f60675eb21366b82c36716ff69ea523dbf357` |
| SHA-256 de `repro/freeze_manifest.json` | `1c1b322801a03916d48d709af1b32b8e5c1c0b3e7c115a3a9f58137e53bd8c5d` |
| SHA-256 da lista selada (`truth/sealed/test_levels.json`) | `6556c330a688029efafb074454bea001c560d6414fe465b444f77ffa09fb66ba` |
| SHA-256 de `truth/hmac.key` | `fdd79fefc5faacb6bdd07ac1ae082ce349ed6402775615ce03a11b243a167c0a` |
| SHA-256 do protocolo confirmatório | `ec98d7ca693dd82d92a1104b5d4eab91e79ebf9e9775930183277f0edb0a34f9` |
| SHA-256 de `repro/calibration.json` | `e0e09f9b1bcbb825ff948b257af9af5342dfecc38ec2ce58ea1f4897ad5d8255` |
| SHA-256 de `repro/analysis/precision_sim.json` | `2b2b5b72e1e97a1becbf883a3cfc3d835009de9b67c9a50482e66bcd0658165b` |
| árvore da verdade de cal | `bfc2a00951f58c9a0a38be0043f4bbe00ff5e8498fd623fa55297d9c1127404c` (83298 arquivos) |

## Checagens feitas no congelamento

- **Suíte padrão** (`uv run pytest`) no código congelado: `1054 passed, 49 deselected, 3 xfailed` em `integ`
  (`920a3a6`) e na árvore principal. Os 3 `xfail` estritos são os achados de fidelidade do BugDoc. Depois da suíte,
  os caminhos congelados continuam limpos (`uv.lock` intacto, nada não rastreado).
- **Fidelidade** (`uv run pytest -m dumps`): `49 passed`.
- **Aceitação de M no `cal-v1`** (L2-M × R-A, b = 64): 346.971 consultas, 0 divergências do oráculo. Lote completo:
  4.254 contrastes, 0 erros.
- **Equivalência formal** (Dec(2026-10-01), "Amostra da equivalência formal", registrada antes de rodar).
  - Execução: shards 1–3 de 120 de cal, 108 contrastes, rodados com o código congelado na worktree `f30180e` (código
    idêntico ao `code_commit` nos caminhos congelados), sem `repro/calibration.json` e em `HAB_DATA_DIR` novo.
  - `scripts/freeze/check_equivalence.py --require-k0` saiu com 0. Verdades: 108 iguais. Registros: 10.669 iguais, e
    os outros 20 diferem com explicação (BugDoc em contrastes com patch, ordem dos handles, D8.7).
  - Não houve diferença sem explicação, nas explicações de M nem de um lado só.
  - Entradas de identificação diferentes: 169 em `ident`, entre o orçamento por relógio e o por trabalho, como
    esperado; 193 em `ident_k0`, que só o lote por trabalho tem.
  - `K = ∅`: 122.411 registros, 0 sem gêmeo. Aceitação de M na amostra: 0 divergências.
- **Calibração e precisão** no `cal-v1` completo: `CAL` = `m`, `PREC` = 100, `N_H1A` = 561, com H1a confirmatória
  (protocolo §4.2, §6).
- **Portão**, conferido antes da tag, sem registro de abertura:
  - `seal.code_reasons(REPO, code_commit)` vazio;
  - os cinco `FROZEN_INPUTS`, `hmac.key` e a lista selada conferem com o manifesto;
  - os 49 arquivos do manifesto conferem;
  - o único motivo de fechamento é a falta de `unseal.json`, e `is_open("test")` é falso.

## Como abrir o teste (ação do usuário)

1. Pré-registrar `docs/protocolo_confirmatorio_v1_0.md` na versão da tag `freeze-v1.0`, citando o SHA-256 do manifesto
   e o da lista selada acima.
2. Criar `<HAB_DATA_DIR>/truth/sealed/unseal.json`:

   ```json
   {
     "preregistration": "<id ou URL do pré-registro>",
     "date": "<AAAA-MM-DD>",
     "freeze_manifest_sha256": "1c1b322801a03916d48d709af1b32b8e5c1c0b3e7c115a3a9f58137e53bd8c5d",
     "sealed_levels_sha256": "6556c330a688029efafb074454bea001c560d6414fe465b444f77ffa09fb66ba"
   }
   ```

3. `uv run python -m habench.seal status` deve responder `test: open`. Se responder `closed`, cada motivo vem listado.
4. Rodar os comandos do protocolo, §7.3.

## Cuidados depois do congelamento

- Commits só de documentação mantêm o portão aberto. Qualquer mudança nos caminhos de código ou nos parâmetros
  congelados o fecha, com o motivo.
- `eval calibrate` e `eval precision` regravam `repro/calibration.json` e `repro/analysis/precision_sim.json`, que são
  parâmetros congelados. Rodá-los depois do congelamento fecha o portão. Para refazer a análise de cal, use
  `--repo` apontando para outro diretório.
- `eval score` em dev/cal escreve em `repro/analysis/<partição>_<lote>/`, fora dos parâmetros congelados. O
  manifesto registra os arquivos de `cal_cal-v1`, mas o portão não os confere.

## Errata (2026-10-01)

Correções a documentos registrados no manifesto. Por isso ficam aqui, sem editar esses arquivos.

- **`docs/decisoes.md`, entrada "Critério da equivalência".** A checagem prévia informal do `cal-eq` rodou com o código
  `688b0c1`, conforme `manifest.shard-0-of-120.json` do lote, e não com o `7dcdfa5` citado na entrada. Ela não entra em
  nenhuma conclusão: a equivalência formal rodou depois, numa worktree com o código do `code_commit`.
- **Campo `commit` de `repro/calibration.json`.** O campo vale `3e74555`, o HEAD quando o arquivo foi gravado, e não o
  `code_commit`. Entre os dois só mudou documentação: os caminhos congelados são idênticos
  (`git diff --quiet 3e74555 720f606 -- src tests scripts third_party pyproject.toml uv.lock`).
