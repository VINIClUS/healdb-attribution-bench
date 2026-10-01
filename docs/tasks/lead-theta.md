# Lead θ: confirmatory evaluation path (before the P4 freeze)

Read `docs/tasks/00_common.md` first.
- Status file: `docs/status/lead-theta.md`.
- Branch: `lead-theta`, from `integ`.
- Worktree: `/home/vinicius/code/hab-wt/theta`.

The main working tree and `hab-wt/batch` are off-limits. Never write under `/home/vinicius/hab-data/{truth,runs,views,analysis}`. Keep test runs light, because the CPUs are busy with the `cal-v1` batch. Run the default suite with plain `uv run pytest -q`: the project `addopts` already exclude `dumps`, `docker` and `paid`. Never pass your own `-m`.

## Why

The frozen code must execute the confirmatory protocol on the test partition once the user opens it. Writing code after the pre-registration would make the analysis exploratory (P§14). Read:
- `docs/decisoes.md`, the entry "Protocolo confirmatório v1.0: decisões pendentes DP-1 a DP-15";
- the draft `docs/protocolo_confirmatorio_v1_0.md` (branch `lead-epsilon`; read it with `git show lead-epsilon:docs/protocolo_confirmatorio_v1_0.md`), especially §4 to §6;
- `docs/status/lead-epsilon.md`, which lists the gaps you close.

## Owned files

You own the following, and nothing else:
- `src/habench/eval/**`;
- `tests/test_eval_*.py`;
- `docs/status/lead-theta.md`.

**Shared base already on `integ`:**
- `habench.seal`: `require_open(partition)` raises `SealedError` for a closed partition, and `is_open(partition)` says whether it is open. Lead η will add the unseal-record check there; you only call these.
- `QueryTruth.ident_k0`.

## Tasks

1. **Test partition behind the gate.**
   - `eval` accepts `--partition test` for `score` only, guarded by `habench.seal.require_open`, never by a literal comparison. `calibrate` and `precision` stay on cal (`precision`: dev/cal).
   - Results on test carry the label `confirmatório (teste)`; dev/cal keep `exploratório (dev/cal)`.
   - Tests monkeypatch `habench.seal.is_open` to open the gate on toy data.
2. **Primary decision (Holm).** Assemble the three primary p-values and apply Holm at α = 0.025, one-sided (SPEC §13; D7.3; DP-8; DP-10; DP-15):
   - `p_H1a` is the non-inferiority p of H1a. It is 1 under identity by construction (DP-8).
   - `p_H1b` is H1b's p. It is 1 when the risk guard fails (DP-10).
   - `p_H2` = 1, because the test campaign is not authorized.
   - Write a small table: hypotheses, p, the adjusted decision, and the reason for any forced p = 1.
   - On dev/cal it is computed too and labelled exploratory. `stats.holm` exists; use it.
3. **The calibrated method id.** `h1a_rows`, `h1b_rows`, `precision.inputs` and every hard-coded `"m"` in `eval` read M's id from `repro/calibration.json` (field `value`). The fallback is `"m"`, the strict M (DP-7); it applies when the file is missing or `value` is null.
4. **H1b sensitivity `K = ∅` (D7.7, DP-11).**
   - Scoring takes `universe="K0"`, which reads `q.ident_k0` for a cell and falls back to `q.ident` when there is no K0 entry.
   - `h1b_rows` reports H1b also under `K0`, as a pre-declared sensitivity, not in Holm. It replaces the current empty "requires runs with K = ∅" row.
   - Lead ζ fills `ident_k0` in real truths. Your tests build it directly.
5. **Analysis manifest.** Keep the manifest and digests of `score` (I4) and the equivalence-chain handling (m2). Both are already on `integ`.
6. **Finish.**
   - The default suite is green.
   - Commit in small checkpoints.
   - Write `DONE: θ` at the top of the status file, with what changed and the exact test lines, then stop.
