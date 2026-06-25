---
name: run-loop
description: Run a prompt on repeat in the current session with progress-file discipline, for open-ended tending that has no single finish line. Use when the user wants to "keep checking", "babysit the PR", "watch the deploy", "loop on this", or run incremental work session-after-session. Wraps Claude Code's /loop with the one-feature-at-a-time + handoff conventions so iterations don't drift or one-shot.
---

# run-loop — disciplined repetition

`/loop` re-runs a prompt on an interval (or self-paced when you omit the interval). On its own it can drift: the agent tries to one-shot, runs out of context, and the next iteration guesses. This skill adds the handoff discipline that keeps a loop productive across many iterations.

## How to run it

1. **Pick the cadence:**
   - `/loop 10m <prompt>` — fixed interval (polling a build, CI, a deploy).
   - `/loop <prompt>` — let Claude self-pace: short waits while something is active, long when idle.
   - `/loop 20m /pursue-goal ...` — re-run another skill/command each iteration.

2. **One item per iteration.** Each loop pass works exactly one item from `PROGRESS.md ## Next` to completion (verified), then checks it off and moves it to `## Done`. Never start a second item in the same pass.

3. **Read first, write last.** Begin every iteration by reading `PROGRESS.md` and `git log --oneline -10`; end every iteration by updating `PROGRESS.md` and committing. The next iteration starts cold and trusts only those artifacts.

4. **Respect the control surface.** The `steer` hook surfaces `STEER.md` as `OPERATOR STEERING:` — treat it as higher priority than the current plan. `touch AGENT_STOP` halts every tool call until removed.

5. **Know the limits:** a `/loop` is session-scoped and expires after 7 days. For work that must survive the session closing or the machine sleeping, use `schedule-routine` instead.

## Tip
For pure status-watching, prefer the Monitor tool over re-prompting — it streams a background script's output and is more token-efficient than polling.
