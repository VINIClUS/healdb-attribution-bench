# Lead η — unseal gate and the test path (before the P4 freeze)

Read `docs/tasks/00_common.md` first. Status file `docs/status/lead-eta.md`. Branch `lead-eta`, from `integ`;
worktree `/home/vinicius/code/hab-wt/eta`.

**Off-limits:**
- the main working tree and `hab-wt/batch`;
- anything under `/home/vinicius/hab-data/{truth,runs,views,analysis}`. Use temporary data dirs for tests.

**Testing:** keep runs light. Run the default suite as plain `uv run pytest -q`; never pass `-m`.

## Why

The frozen code must run the confirmatory protocol on the test partition once the user opens it, with no code
change after the pre-registration (P§14). Read:
- `docs/decisoes.md`, entry "Protocolo confirmatório v1.0: decisões pendentes DP-1 a DP-15";
- `docs/status/lead-epsilon.md`: the inventory of every seal point, the missing test path and the unseal proposal;
- the protocol draft `docs/protocolo_confirmatorio_v1_0.md` (branch `lead-epsilon`), §2, §3 and §7.

## Owned files

You may edit only these:
- `src/habench/seal.py` (the closed gate is already on `integ`);
- `src/habench/data/splits.py` and `src/habench/scenarios/**`;
- in `src/habench/oracle/contrast.py` and `src/habench/oracle/truth.py`, only the seal-check lines;
- `src/habench/views/layout.py` and `src/habench/views/build.py`, only the seal-check lines;
- `src/habench/runner/batch.py`, only the seal checks and method handling;
- `src/habench/runner/matrix.py` and `src/habench/runner/check.py`;
- `tests/test_seal*.py`, `tests/test_scenarios_*.py`, and the seal or matrix parts of `tests/test_runner_*.py`,
  `tests/test_views_*.py` and `tests/test_data_*.py`;
- `docs/status/lead-eta.md`.

Do not touch `src/habench/eval/**` (lead θ) or the identification code (lead ζ). `src/habench/campaign/**` and
the annotation kit stay sealed for test.

## Tasks

### 1. Gate (DP-12)

`habench.seal.is_open("test")` is true only if all of the following hold:
- `<HAB_DATA_DIR>/truth/sealed/unseal.json` exists. The user creates it with:
  - `preregistration` (an id or URL);
  - `date`;
  - `freeze_manifest_sha256`;
  - `sealed_levels_sha256`.
- `freeze_manifest_sha256` equals the sha256 of `repro/freeze_manifest.json`.
- `sealed_levels_sha256` equals the sha256 of the sealed list (`scenarios.levels.sealed_levels_path()`).
- The code is the frozen code:
  - `git diff --quiet <code_commit> HEAD -- src tests scripts third_party pyproject.toml uv.lock`, where `code_commit` is the manifest's;
  - no uncommitted change to those paths.

  Commits that only touch docs after the freeze stay allowed.

Any failure keeps the gate closed, with a precise reason in the `SealedError` message. dev and cal are always
open. Write a helper that prints the gate state and its reasons:

`uv run python -m habench.seal status`

### 2. Wiring

Every seal point in ε's inventory calls the gate instead of a literal `partition == "test"`. This includes
`data.splits.check_not_sealed`, which refuses test medications only while the gate is closed. Exceptions that stay
sealed for test no matter what:
- the campaign (`campaign/schedule.py`), since the test campaign is not authorized;
- the annotation kit;
- `oracle/identify.py:66`, which stays as it is.

### 3. Test generation path (DP-2)

When the partition is `test`:
- Every threshold draw that today uses `DEV_CAL_THRESHOLDS` draws from the sealed list of the same factor
  (`scenarios.levels.test_levels()`) and keeps each family's constraints:
  - empty band in N(b);
  - t1 > t0 in X(ii);
  - edge patch at t1 in F and I.
- A candidate without an admissible sealed level is dropped, and the reason is counted in the generation report.
- `config._check` accepts the sealed levels for test.
- X(iii), the public §7.2 example, is never generated for test (D7.10).
- X(i), the `V1_TO_V2` bundle, is marked `"confirmatory": false` in its scenario metadata, so the evaluation can
  exclude it (D2). Report the exact key you write, because lead θ or the main session consumes it.

Tests use a temporary `HAB_DATA_DIR` with a fake sealed list and the gate monkeypatched open. Never read or create
the real sealed list.

### 4. Methods (DP-7 and `matrix.cells:95`)

The matrix cells bound to the id `m` must also apply to the calibrated M variant: either `m` or `m_lenient`, read
from `repro/calibration.json` (`value`), with `m` as the fallback. The confirmatory run uses
`--methods b0,b1,b2,b3,bugdoc,<calibrated id>`.

### 5. B3 on N1/N2 (DP-6)

Add B3 × N1/N2 × R-A/R-C, b = 16, to the matrix if B3 runs on those views with no new semantics. Otherwise record
why in your status file and add nothing; the main session will then record a deviation.

### 6. Tests

- Without `unseal.json`, every existing `SealedError` test stays green.
- With a toy `unseal.json` whose hashes do not match, the gate stays closed and says why.
- With matching hashes in a temporary setup, the gate opens for test only, and the campaign stays sealed.
- Test generation uses only sealed levels, has no X(iii), and flags X(i).

## Finish

- The default suite is green.
- Commit in small checkpoints.
- Write `DONE: η` at the top of your status file, with what changed and the exact test result lines, then stop.
