---
name: harness-init
description: Initialize the long-running-agent harness in the current project. Use at the START of any multi-session or unattended run, or when the user says "set up the harness", "init the loop", "scaffold long-running", or asks to prepare a project for overnight/autonomous work. Creates PROGRESS.md, a results file, an evidence dir, and a clean git baseline so future sessions resume cold without guessing.
---

# harness-init — the initializer agent

This is the "first context window" prompt from Anthropic's long-running-agent harness: set up the environment once so every later session (loop iteration, schedule fire, or text-triggered run) starts from a known-good state instead of re-deriving it.

Run these steps in order. Skip any that already exist — never clobber an existing `PROGRESS.md`.

1. **Confirm a git baseline.** If `git rev-parse --git-dir` fails, run `git init` and make an initial commit. The `commit-on-stop` hook and the evaluator both depend on git being the source of truth.

2. **Create `PROGRESS.md`** at the project root if absent, with exactly these four empty sections — they are the handoff contract every session reads first:
   ```markdown
   # PROGRESS

   ## Done

   ## In progress

   ## Next

   ## Notes
   ```

3. **Create the results file** (default `test-results.json`, or honor `RESULTS_FILE`). Seed it with each acceptance criterion defaulting to false — the verify gate refuses to flip any of these to passing until evidence has been Read:
   ```json
   { "feature-1": { "passes": false } }
   ```

4. **Create `screenshots/`** (or whatever evidence dir the project uses). The `track-read` hook watches for evidence opened from here; `verify-gate` consumes it.

5. **Drop control files into `.gitignore`:** `AGENT_STOP`, `STEER.md`, `.claude/.evidence-reads`. These are operator/ephemeral, not history.

6. **Smoke test once** (`npm run build` / `npm test` / the project's check) so you know you inherited a working tree, then write a one-line baseline note into `PROGRESS.md ## Notes`.

After init, hand off: tell the user the harness is armed and point them at `run-loop`, `pursue-goal`, or `schedule-routine` depending on whether they want to babysit, run-until-done, or run unattended. The control surface is: `touch AGENT_STOP` to halt, write `STEER.md` to redirect.
