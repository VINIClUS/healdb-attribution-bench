# Lead ι: H2 development phase for the Study C test campaign (dev/cal only, before any test collection)

Read `docs/tasks/00_common.md` first.
- Status file: `docs/status/lead-iota.md`.
- Branch: `lead-iota`, from `study-c`.
- Worktree: `/home/vinicius/code/hab-wt/iota`.

**Not started.** The main session launches this phase. It is the first prerequisite of the Study C test campaign (user decision D-A, 2026-10-13). Record: `docs/campanha/execucoes.md` on `main`, section "Campanha de teste (150 × 5) — preparação (2026-10-13)".

## Why

The frozen method cannot evaluate H2:
- `methods/m.py` never emits `compativel_com_variabilidade`;
- `views/profiles.py` defines L3 = L2.

Running M on L3 would give identity, not a test. H2 (SPEC §13.1, R18) is composite:
- (i) the fraction of null groups with a false attribution is lower in L3 than in L2;
- (ii) `cob(L3) − cob(L2) > −0.02`;
- they combine by intersection-union, `p_H2 = max(p_i, p_ii)`.

The campaign collection is ready but provisional (branch `study-c`; draft pre-registration `docs/campanha/preregistro_estudo_c_teste.md`). It waits for this phase, which may add conditions or calls to it.

## Hard constraints

- **dev/cal only.** The test partition stays sealed.
  - Never read `<HAB_DATA_DIR>/truth/sealed/`, `<HAB_DATA_DIR>/campaign/release/`, `<HAB_DATA_DIR>/campaign/schedules/study-c-test*` or `<HAB_DATA_DIR>/campaign/ctest-*`.
  - The forbidden paths of `CLAUDE.md` apply.
- **No paid calls and no new collection.** If calibration needs more cal data, write `BLOCKED:` (question 4 below).
- **Code stays on the branch.** Merging any of it into `main`'s frozen paths (`src`, `tests`, `scripts`, `third_party`, `pyproject.toml`, `uv.lock`) closes the Study B gate (`habench.seal.code_reasons`).
- **Do not edit the frozen documents.** `docs/SPEC.md`, `docs/decisoes.md`, `docs/deviations.md` and the protocols are hashed in the P4 freeze manifest. Write the H2 specification as a new document.
- **Method isolation** (`CLAUDE.md`).
  - Method code sees only its view and the evaluation broker.
  - It never imports `habench.pipeline`, `habench.oracle` or `habench.scenarios`.
  - Campaign view artifacts leak no family names, labels, seeds or roles beyond what the level allows: in L2 the references are invisible; in L3 only the additional references are visible (P§9.2).
- **Calibration uses cal only** (S§13.5), and dev is for development.
  - `pilot-01` has 60 dev/cal texts × 10 executions (6 references + 4 evaluations) and only 17 cal groups.
  - Every edit of an ACM JSON response is a semisynthetic intervention and is flagged in the truth package.
- **Algorithm comparisons use the same view; information comparisons use the same algorithm.**
- **Never treat a failed or `not_executed` call as absence of an association.**

## Owned files (the main session confirms them when launching)

Proposed:
- `src/habench/methods/**` (θ in M);
- `src/habench/views/**` (the L3 campaign view);
- `src/habench/eval/**` (the `variabilidade` cell, H2 rows, the block bootstrap);
- a new `src/habench/campaign/contrasts.py` (campaign contrasts and truth);
- `tests/test_methods_*.py`, `tests/test_views_*.py`, `tests/test_eval_*.py` and `tests/test_campaign_contrasts*.py`;
- `docs/campanha/spec_h2.md`, `docs/status/lead-iota.md`.

The collection code belongs to the main session: `src/habench/campaign/{plan,schedule,cli,release,runner,money}.py`, `repro/campaign_plan_test_usw2geo.yaml` and `scripts/campaign_watchdog.py`. Ask for changes there with `BLOCKED:`.

## Blocking questions (answer before implementing; do not invent semantics)

Write them at the top of the status file as `BLOCKED: <question>` until the user or the main session decides:
1. **Interventions.**
   - Which deliberate interventions count in the campaign?
     - only core factors applied offline to the collected responses;
     - or also upstream factors with new paid calls, for example a translation profile as the intervention.
   - What is the target pair of an intervention under noise?
2. **Coverage under noise.** How to score coverage on intervention pairs when the reference executions vary. SPEC §9.3 sends this to mean effects (P§9.4): define the estimand and the truth that scores it.
3. **θ with 3 references.**
   - The statistic, for example the presence frequency of each association across references.
   - Global or stratified thresholds (P§9.2), and how the 6 + 4 pilot design maps onto the 3 + 2 test design.
4. **More cal data.** Is a new paid cal collection needed for calibration or precision? It would need a separate authorization.
5. **Mode.** Confirmatory or estimation-only, H2's own α (DP-15), and the decision rule.

## Tasks (after the questions are answered)

1. **Campaign contrasts and truth** from campaign runs (dev/cal: `pilot-01`). References define the null; evaluation realizations form the target pairs, identical in L2 and L3.
2. **θ in M for L3.** M emits `compativel_com_variabilidade` when the observed change is within the variability that the references visible in L3 estimate. In L2, M stays as frozen.
3. **Scoring of the `variabilidade` cell** (SPEC §9.3), with coverage, committed risk and literal risk.
4. **θ calibrated on cal** (S§13.5). Sweep, then freeze the value with the highest coverage at committed risk ≤ 5% on cal.
5. **Block-preserving bootstrap within groups** (S§13.2).
6. **Precision simulation** for H2 with 150 texts × 5 (S§13.6).
7. **Isolation tests** extended to campaign views, including leak tests for roles and references.
8. **The H2 analysis scripts**, frozen with the campaign manifest.
9. **If the phase adds conditions or calls:** a request to the main session to update the plan, schedule and budget.

## Deliverables and gate

- `docs/campanha/spec_h2.md`, the SPEC v0.3 addendum for H2. Gate: main session review and an independent audit.
- Code and tests on the branch, with the default suite green.
- The H2 part of the pre-registration (§6 of the draft), for the main session to merge into it.
- **Finish:** commit in small checkpoints, then write `DONE: ι` at the top of the status file with what changed and the exact test lines, and stop.
