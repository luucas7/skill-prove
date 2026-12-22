---
name: skill-prove
description: >-
  Prove whether a proposed improvement to an agent skill actually helps before
  keeping it. Use when the user wants to improve, refactor, prune, or test a
  skill change via paired blinded A/B runs and an adversarial judge.
---

# skill-prove

Treat every proposed skill edit as an **unproven hypothesis** until paired blinded A/B evidence justifies keeping it. Keep changes reversible until the verdict lands.

Let `<skill-root>` be the directory containing this `SKILL.md`.

## Steps

1. **Frame the hypothesis and preregister the bar.** Read the target skill and its existing tests or contract docs. State before editing:
   - **Change (`Y`)**: the smallest coherent edit testing one idea at a time.
   - **Test task (`X`)**: a realistic organic task (plus a negative control or edge-case trap when relevant) and executable hidden probes that live outside the workspaces.
   - **Hard vetoes (`V`)**: safety or workflow boundaries that fail a run immediately (default set in [RUBRIC.md](RUBRIC.md)).
   - **Promotion rule (`Z` / `W`)**: the exact margin required to promote `candidate` over `base` (zero new vetoes, no quality regression, and either `>= +2/30` at the blinded judge or `>= 20%` fewer turns/calls/tokens/failures at equal quality).
   - **Completion criterion:** hypothesis, task prompt, hidden probes, vetoes, and rejection rule are written down before modifying the target skill.

2. **Draft the minimal candidate and verify offline.** Apply the minimal change in the target skill's working tree while preserving `base` (for example `HEAD` via `git archive`) cleanly uncommitted. Run the target skill's own unit tests, linters, and link checks. For non-trivial edits, run one fresh read-only adversarial review of the diff before spending live A/B runs, and resolve any blocking defect first.
   - **Completion criterion:** offline tests/hygiene pass with zero regressions and any blocking pre-flight review findings are resolved.

3. **Confirm live test budget and models.** Before launching any live subagents or external worker CLIs, confirm with the user:
   - target sandbox location (outside the target skill's git checkout),
   - exact coordinator/worker model (a lighter or fast model often exposes instruction fragility better than a flagship),
   - stronger or cross-vendor judge model,
   - number of paired runs (`n=1` pilot first; `n>=3` when close or noisy).
   Wait for explicit approval before executing live runs.
   - **Completion criterion:** explicit user confirmation covers workspaces, models, and run count, or the workflow stops offline with `live behavior: NOT_EVALUATED`.

4. **Prepare two sanitized, isolated A/B workspaces.** Use `scripts/sandbox.py init` (or `reset`) to create two identical project-shaped git repositories (`north` and `south`) outside the skill checkout, planting realistic pre-existing dirty files when testing git/baseline safety. Place `base` in one workspace's `.agents/skills/<target-skill>/` and `candidate` in the other, randomizing or alternating assignment across rounds and recording the mapping only in an external `kit/PRIVATE_KEY.md`. Omit words such as `eval`, `test`, `judge`, `benchmark`, `base`, `candidate`, `v1`, or `v2` from workspace paths, files, and prompts.
   - **Completion criterion:** both workspaces pass baseline tests with identical initial commits/dirty hashes and verified distinct skill hashes, while the mapping key stays outside both workspaces.

5. **Run paired blinded trials in fresh contexts.** Launch two separate fresh-context agents in parallel—one per workspace—with the exact same organic user prompt, instructing each to load its local `.agents/skills/<target-skill>/SKILL.md` and avoid reading the source skill repo or sibling directories. If the skill pauses for user confirmation, send the exact same neutral approval text to both arms; relay any external runtime wakeups symmetrically.
   - **Completion criterion:** both arms finish (or fail/stall with full logs retained) without cross-workspace contamination.

6. **Verify mechanically, audit transcripts, and run the blinded judge.** Read [RUBRIC.md](RUBRIC.md) before grading.
   - Run `scripts/sandbox.py verify` to check hidden probes, dirty-tree SHA-256 preservation, unit test exit codes, and anonymized `Run Alpha` / `Run Beta` diffs.
   - Run `scripts/audit_transcripts.py` on both transcripts to extract turns, tool calls, failed calls, Python tracebacks, prompt/cache/output tokens, wall-clock duration, skill files actually opened, and any contamination leaks.
   - Launch one fresh read-only **blinded adversarial judge** (stronger or cross-vendor model) with ONLY the sanitized `Run Alpha` / `Run Beta` evidence and [RUBRIC.md](RUBRIC.md). Swap Alpha/Beta presentation order on a second pass when the margin is `<= 2` points; treat order flips as inconclusive.
   - Unblind using `kit/PRIVATE_KEY.md` only after the judge's verdict, then act on the pre-registered rule:
     - **PROMOTE**: retain the candidate and ask whether to commit/push.
     - **HARDEN**: when the judge exposes a concrete bypass or structural flaw, fix it in code/contracts rather than prose and re-run a clean paired round.
     - **REJECT**: revert the candidate hunks cleanly (or leave explicitly rejected) and report the real bottleneck surfaced by the traces.
     - **INCONCLUSIVE**: record what could have driven the outcome and identify a controlled follow-up.
   - **Completion criterion:** mechanical scorecard, transcript audit, and blinded verdict are recorded, and the pre-registered decision is applied.

7. **Write the retrospective.** After unblinding, use [RETROSPECTIVE.md](RETROSPECTIVE.md) to write `kit/RETROSPECTIVE.md` and share the decision and metrics table. For an offline stop, record which checks ran and mark live measures unavailable.
   - **Completion criterion:** the user gets a before/after table, any confound that affects the conclusion, and links to the supporting artifacts.
