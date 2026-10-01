# Lead ζ — deterministic identification budget (before the P4 freeze)

Read `docs/tasks/00_common.md` first.
- Status file: `docs/status/lead-zeta.md`.
- Branch: `lead-zeta`, created from `integ` (main plus γ4 plus the eval fixes). Worktree: `/home/vinicius/code/hab-wt/zeta`.
- Off limits: the main working tree and `/home/vinicius/code/hab-wt/batch`. Batch `cal-v1` runs from main; `dev-s60` will run from `hab-wt/batch`.
- Never write under `/home/vinicius/hab-data/{truth,runs,views}`. For anything that writes truth or views, use a separate `HAB_DATA_DIR` under `/home/vinicius/hab-data/tmp_zeta/`.

## Problem

`oracle.universe.expand` cuts the expansion of U by wall clock. The check is `time.perf_counter() - t0 > time_budget`, run before each hypothesis. The runner passes 2 s per expansion (`IdentConfig.time_budget`).

The stats come from `truth/cal/scenarios/*.json`, under `ident.expansions`. Of the 362 expansions `cal-v1` had computed so far (plus 770 memo hits), the outcomes were:

| outcome | expansions |
|---|---|
| cut by time at L=2 | 279 |
| cut by time at L=1 | 5 |
| reached L=2 with new classes | 76 |
| saturated | 2 |

Expansions cut by time ran for 2.4 s at the median and 3.4 s at p90, up to 64.9 s. The overrun is that large because the check only runs between hypotheses.

**Why it matters.** Where the time cut falls decides which classes are found. That decides `W_lo`, and so whether a cell of L1, R-C or the family-I sample is `ambiguo` or `indeterminado`. The memo by symbolic signature then spreads whichever result came first. The truth therefore depends on machine load.

The confirmatory analysis needs a truth that is a deterministic function of code, data, seed and declared parameters. H1b in particular depends on these cells.

## Task

### 1. Deterministic work budget
- `BatchEval` counts work in *bundle-runs*. Each `core.run` over n bundles adds n.
- Give `expand` a `work_budget`.
  - With `work_budget` set, `time_budget` must be `None`: no wall-clock dependence remains.
  - The cut must be fine-grained. A single hypothesis over a large level must not overrun by minutes, so evaluate a level's candidates in chunks inside a hypothesis and stop at the budget.
  - The result must stay well defined. A partially evaluated level contributes the classes of the evaluated chunks, and it is never saturated.
  - The rule must be exact and documented, with cut reason `work budget at L=k`.
  - `L`, `max_bundles` and the frontier semantics stay unchanged.
- Thread it through `UniverseCache`, `IdentConfig` and the runner CLI.
  - Add `--ident-work N`, in bundle-runs per expansion.
  - Keep `--ident-budget` (seconds) so `cal-v1`/`dev-s60` can be re-run, and label it non-deterministic.
  - The batch manifest records which budget was used.
- Record `work` in the per-expansion stats.

### 2. Calibrate N on cal, never test
- **Data and setting.** Use a seeded sample of family-I contrasts from `cal-v1`; their cids are in `truth/cal/scenarios/*.json` where `ident.sampled` is true. Recompute their expansions with the instrumented code under the `cal-v1` setting:
  - `L` = 2, `max_dev` = 1, `reps_per_class` = 1, `max_bundles` = 50 000, `lift_attempts` = 5;
  - time budget 2 s;
  - record the work reached at each cut.
- **Reuse.** `oracle/a15_measure.py` already does a similar measurement and can be reused.
- **Choosing N.** Default rule: N = the median work reached in 2 s. You may choose another rule if you justify it.
- **Report:**
  - the throughput (bundle-runs per CPU-second);
  - the outcome distribution under N for the sample: cut, saturated, L reached;
  - the time per expansion under N;
  - for the sampled cells, how many `ambiguo`/`indeterminado` states would differ from the `cal-v1` truth.
- **Load.** At most 2 processes, because the CPUs are busy.

### 3. Tests
- Determinism: the same result when `time.perf_counter` is monkeypatched to jump.
- Budget edge cases: budget 0, a cut in the middle of a level, a budget exactly at a level boundary.
- The CLI and the manifest record.

### 4. Finish
- The default suite (`uv run pytest -q`) is green.
- Commit in small checkpoints.
- The status file gives the rule, N with its derivation, and the numbers.
- Write `DONE: ζ` at the top and stop.

## Owned files

- `src/habench/oracle/universe.py` and `src/habench/oracle/reference.py`.
- `src/habench/oracle/a15_measure.py`, or a new measurement script under `scripts/`.
- `src/habench/runner/batch.py`: `IdentConfig` and the ident setting, stats and manifest lines only.
- `src/habench/runner/__main__.py`.
- `tests/test_oracle_universe.py` and the ident parts of `tests/test_runner_batch.py`.
- `docs/status/lead-zeta.md`.
