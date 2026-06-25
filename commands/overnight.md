---
description: Arm the full long-running harness for an unattended overnight run and report how to watch/steer/stop it.
---

Set this project up for an unattended overnight run using the hermes-pack harness:

1. Run the `harness-init` skill to ensure `PROGRESS.md`, the results file, the evidence dir, and a clean git baseline exist.
2. Confirm the hooks are active (kill-switch, steer, track-read, verify-gate, commit-on-stop). If this is running as an installed plugin they load automatically; if copied into a project, confirm `.claude/settings.json` references them.
3. Ask the user for the finish condition. If there is a crisp done-state, use the `pursue-goal` skill with the evaluator gate. If it is open-ended tending, use `run-loop`. If it must survive the machine sleeping, use `schedule-routine`.
4. Print the control surface back to the user in one block:
   - **Halt:** `touch AGENT_STOP` (or text "STOP" if the messaging bridge is up)
   - **Steer:** write guidance into `STEER.md`
   - **Watch:** `git log --oneline` and `PROGRESS.md`
5. Start the run.
