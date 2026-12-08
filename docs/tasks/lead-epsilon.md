# Lead ε: confirmatory protocol v1.0 (P4 freeze document)

Read `docs/tasks/00_common.md` first.
- Status file: `docs/status/lead-epsilon.md`.
- Branch: `lead-epsilon`.

## Owned files

You own `docs/protocolo_confirmatorio_v1_0.md` and `docs/status/lead-epsilon.md`. Everything else is read-only, and there are no code changes in this phase.

Do not touch the main working tree (`/home/vinicius/code/healdb-attribution-bench`): batch `cal-v1` runs from it. Keep commands light, because the CPUs are busy.

## Inputs

**Normative sources:**
- Protocol v0.2: `docs/protocolo/Protocolo_Experimental_HealDB_Revisado_v0_2.md`. Read all of it, especially §2, §6, §8, §10, §11, §13, §14 and §15.
- `docs/SPEC.md` v0.2.1, including the changelog §16–17.

**Decisions, deviations and audits:**
- `docs/decisoes.md`. User decisions:
  - the test stays sealed until the user pre-registers and opens it;
  - the test campaign (150 × 5) is not authorized;
  - there is no human Q3 annotation.
- `docs/deviations.md` (D1–D8).
- `docs/auditorias/gate2_spec.md`.
- The final audit: `git show audit-final:docs/auditorias/final.md`.

**Reproduction and code:**
- `repro/README.md` and `scripts/freeze/*.py`.
- `src/habench/scenarios/levels.py`: the sealed-levels procedure.
- `src/habench/eval/` (score, calibrate, precision) and `src/habench/runner/` (matrix).

**Pending inputs.** The dev/cal batches are still running, so their results are not available. The calibration (SPEC §13.5) and the precision simulation (§13.6) will come from `cal-v1`; the main session fills those values in.

## Task: `docs/protocolo_confirmatorio_v1_0.md` (Portuguese)

Write a self-contained confirmatory protocol. A third party must be able to execute it after the user pre-registers it, without reading this project's history.
- Every rule must trace to protocol v0.2, SPEC v0.2.1, a decision or a deviation. Cite the section or id.
- Do not invent semantics. Where those sources leave a choice open, write `[DECISÃO PENDENTE: options; recommendation]` for the main session.

Sections:
1. **Status and provenance.** What this document freezes, and its relation to protocol v0.2 and SPEC v0.2.1. Freeze-record placeholders, filled by the main session: `«commit»`, `«freeze_manifest sha256»`, `«sealed list sha256»`.
2. **Confirmatory population.**
   - The test partition (600 groups, from `repro/split_manifest.csv`).
   - Exclusions:
     - the `V1_TO_V2` bundle is reported separately and is not counted as novelty;
     - the public §7.2 example never enters the test (D7.10);
     - family P is catalogued only (D7.2);
     - structural n/a cells;
     - `ident_indeterminate` exclusions.
   - Test scenario generation with the sealed test-only levels: the procedure and the hash only, never values.
3. **Matrix.**
   - Views and capabilities.
   - Budgets: b = 16 primary, 32 and 64 secondary.
   - Methods: B0–B3, BugDoc, and M with the calibrated knob.
   - Information comparisons use the same algorithm; algorithm comparisons use the same view.
4. **Hypotheses and estimands.** H1a, H1b and H2 exactly as in the SPEC, with the D7 decisions. For each give the estimand, statistic, margin and direction. Also cover:
   - α = 0.025 one-sided;
   - Holm over the three primary contrasts;
   - `p_H2 = 1` while the test campaign is not authorized (D7.3);
   - zero-event bounds;
   - identity by construction (D7.9);
   - the `K = ∅` sensitivity of H1b (D7.7);
   - committed-risk calibration (D7.8).
5. **Secondary and descriptive analyses.** Include stratification by origin; the origin is not blind to the method (D8.1). Also cover costs.
6. **Inputs fixed from cal.** These are the placeholders `«CAL»` (M's rigor knob, `repro/calibration.json`) and `«PREC»` (precision simulation). State exactly how each is used.
7. **Execution after pre-registration.**
   - The user registers the pre-registration.
   - The unseal step: a pre-declared minimal code change, hashed in the freeze manifest. Describe it as a requirement.
   - Exact commands for test scenarios, runs and scoring, citing `repro/README.md`.
   - What is recorded.
8. **After the freeze.**
   - What counts as a deviation and how it is recorded.
   - Stopping rules.
   - Handling of `falha_de_execucao`.
   - What invalidates the confirmatory claim.
9. **Not executed in this session.** The confirmatory test campaign (Study C) and the human Q3 annotation, and how each would enter if authorized later (H2, Q3).
10. **Checklist for whoever opens the test.**

**Status file input for the unseal step.** List every place in `src/` that enforces the test seal: file:line, and what it blocks. Then propose the minimal unseal change, for example one central gate that requires an unseal record created by the user. Do not write code.

## Rules for the document

- **No test-only levels.**
- **Do not add new threshold-like numbers.** `scripts/freeze/seal_test_levels.py` burns every number of the form `0,xxx`/`0.xxx` cited in `docs/**/*.md`. Refer to SPEC sections instead of restating factor levels.
- **Placeholders.** Only the ones listed above, plus explicit `[DECISÃO PENDENTE]` items.
- **Length.** At most about 600 lines.

## Finish

Commit on `lead-epsilon`. Put `DONE: ε` at the top of your status file. Your final message is at most 300 words.
