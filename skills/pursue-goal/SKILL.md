---
name: pursue-goal
description: Run the project toward a completion condition with a fresh-context evaluator judging "done", instead of trusting the builder's self-assessment. Use when the user wants to "run until X is true", "keep going until tests pass", "don't stop until it works", or asks for run-until-done autonomy. Wraps Claude Code's /goal with the generator/evaluator quality loop and proof-before-passing gate.
---

# pursue-goal — generator/evaluator loop

Claude Code's built-in `/goal <condition>` already runs a generator/evaluator loop: a separate fast model checks your condition after each turn until it holds. This skill makes that loop *trustworthy* for long runs by enforcing the three quality-loop primitives so "done" means verified-done, not plausibly-done.

## How to run it

1. **Phrase the condition as a checkable acceptance criterion**, not a vibe. Good: "every feature in `test-results.json` has `passes: true`, each backed by a screenshot under `screenshots/`." Bad: "the app works."

2. **Set the goal:** `/goal <that condition>`. The Stop hook will block stopping until it holds.

3. **Default-FAIL contract.** Every criterion in the results file starts `false`. You may not flip one to `true` until you have (a) run it against the live app, (b) opened the screenshot/console log with the Read tool, (c) confirmed it shows what it should. The `verify-gate` hook enforces this — do not work around it with `sed`/`jq`.

4. **Delegate the verdict to the `evaluator` subagent**, not yourself. Before declaring the goal met, spawn `evaluator`: it reads the spec, runs `git diff`, opens every evidence file, and returns `PASS` or `NEEDS_WORK` from a context that never saw the build. Plausibility is not correctness. If it returns `NEEDS_WORK`, address the findings and re-run it.

5. **Leave a clean handoff** even mid-goal: update `PROGRESS.md`, commit at checkpoints. If you run out of context before the condition holds, the next session resumes from `PROGRESS.md` + git log and the goal persists.

## When to prefer this over run-loop
Use `pursue-goal` when there is a crisp finish line (a condition that can be true/false). Use `run-loop` for open-ended, recurring tending (watch CI, babysit a PR) where there is no single done.
