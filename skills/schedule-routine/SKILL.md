---
name: schedule-routine
description: Set up UNATTENDED recurring or one-off runs of the harness — work that fires on a cadence without an open session, and in some cases without your machine on. Use when the user says "run this every morning", "schedule it", "do this nightly", "run without me", "while I'm asleep", or wants a cron-like cadence. Net-new layer (not in the upstream cwc primitives): picks the right scheduling backend and pairs it with the progress/evaluator harness so unattended runs stay safe.
---

# schedule-routine — unattended cadence (net-new)

The upstream long-running primitives keep a *single, attended* run from falling apart. This skill is the Hermes-flavored addition: make the harness fire **on its own**. Choose the backend by what the job needs, then wrap it in the same progress + verify discipline so an unwatched run can't silently go wrong.

## Pick the backend

| Need | Use | Notes |
|---|---|---|
| Runs reliably even with your laptop closed | **Cloud Routine** (`/schedule`) | Anthropic-hosted, no open session, **no local files** (fresh clone), min interval **1 hour** |
| Needs local files / local MCP servers | **Desktop scheduled task** | Your machine must be on; min interval **1 min** |
| Triggered by a repo event or CI | **GitHub Actions** | event- or cron-driven; runs in CI |
| Quick poll during a session you're watching | `run-loop` (`/loop`) | session-scoped, 7-day expiry |

## How to set one up

1. **Make the job idempotent and resumable first.** Run `harness-init` so `PROGRESS.md` exists. An unattended run MUST be able to start cold: read `PROGRESS.md`, do one increment, commit, exit. Never assume state from a previous fire beyond what's in git + the progress file.

2. **Write the recurring prompt** to point at the harness, e.g.:
   > "Read PROGRESS.md. Do the next single item. Verify it with the evaluator subagent and proof-before-passing. Commit. Update PROGRESS.md. Stop."

3. **Create the schedule** via `/schedule` (cloud) for machine-off reliability, or a Desktop scheduled task when the job needs this repo's files. State the cadence explicitly and capture the job/routine ID it returns.

4. **Safety rails for unwatched runs** (these matter more when nobody is watching):
   - Keep `AGENT_STOP` as a kill switch the cadence respects on its next fire.
   - Cloud Routines run autonomously with no permission prompts — scope their tools tightly and prefer read/PR-only over direct pushes.
   - Have the run report out (commit message, a status line, or the `messaging-bridge` so it texts you a summary).

5. **Log what you scheduled** into `PROGRESS.md ## Notes` (backend, cadence, job ID, what it does) so the next human or session knows a robot is also touching this repo.

## Cleanup
List/cancel cloud routines and desktop tasks the same way you'd manage any scheduled task. If the job has a written end-condition or ramp date, note it so it gets torn down rather than running forever.
