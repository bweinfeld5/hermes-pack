# hermes-pack

A drop-in **long-running agent harness** for Claude Code. Install it once and your Claude Code session gets:

- Battle-tested quality-loop primitives (progress file, fresh-context evaluator, verify gate, kill switch, auto-commit)
- **Text-your-agent front door** — send a Telegram message, Claude Code runs headless, replies to your phone
- **Unattended scheduling** — fire runs on a cadence without keeping a session open

The loop/goal half is lifted from Anthropic's [`cwc-long-running-agents`](https://github.com/anthropics/cwc-long-running-agents) primitives (Apache-2.0; see `NOTICE`). The scheduling + messaging half is the net-new contribution.

---

## Quick start: text your Claude Code from your phone

**What you need:** Claude Code installed, a Mac (for launchd auto-start), Python 3, curl.

**1. Create a Telegram bot (2 min)**

1. Open Telegram → search `@BotFather` → `/newbot`
2. Follow the prompts, copy the token it gives you (looks like `123456:ABC-DEF...`)

**2. Install hermes-pack**

```bash
/plugin marketplace add <your-github-username>/hermes-pack
/plugin install hermes-pack
```

Or clone and copy manually:

```bash
git clone https://github.com/<your-github-username>/hermes-pack ~/hermes-pack
```

**3. Set up secrets**

```bash
cp ~/hermes-pack/secrets.env.template ~/hermes-pack/secrets.env
# edit secrets.env — fill in TELEGRAM_BOT_TOKEN and PROJECT_DIR at minimum
```

Find your Telegram chat ID (do this after texting the bot once):

```bash
TELEGRAM_BOT_TOKEN=<your-token> ~/hermes-pack/scripts/get-telegram-chat-id.sh
```

Fill `TELEGRAM_ALLOWED_CHAT_ID` with the number it prints.

**4. Initialize the harness in your project**

Open Claude Code in your project and run:

```
/harness-init
```

This creates `PROGRESS.md`, a results file, and a git baseline so headless runs have a known-good starting point.

**5. Start the bridge**

**One-time / manual:**
```bash
source ~/hermes-pack/secrets.env
~/hermes-pack/scripts/telegram-bridge.sh
```

**Always-on (auto-starts on login):**
```bash
cp ~/hermes-pack/launchd/com.hermespack.telegram-bridge.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.hermespack.telegram-bridge.plist
```

Logs: `/tmp/hermespack-telegram.out.log` and `err.log`

**6. Text it**

Send any message to your bot. Claude Code runs headless against your project and replies. Text `STOP` to halt, `GO` to resume.

---

## What's inside

| Component | Does |
|---|---|
| `scripts/telegram-bridge.sh` | Long-polls Telegram, allowlist-checks sender, runs `claude -p`, texts reply back. No tunnel needed — polling is outbound. |
| `scripts/agent-relay.py` | Streams the headless run to Telegram: working indicator → live tool updates → final answer. |
| `scripts/get-telegram-chat-id.sh` | Prints your chat ID after you've texted the bot once. |
| `scripts/sms-bridge.sh` | Alternative: Twilio SMS → `claude -p` → SMS reply (needs a public tunnel). |
| `launchd/com.hermespack.telegram-bridge.plist` | Mac launchd plist to keep the bridge alive across reboots. |
| `skills/harness-init` | Scaffolds `PROGRESS.md`, results file, evidence dir, git baseline — run this first. |
| `skills/messaging-bridge` | Claude skill: explains the bridge architecture and setup options. |
| `skills/pursue-goal` | Run-until-done with evaluator gate — don't stop until a fresh reviewer says PASS. |
| `skills/run-loop` | Open-ended tending with one-item-per-iteration discipline. |
| `skills/schedule-routine` | Picks Cloud Routine / Desktop task / GitHub Actions and wraps it safely. |
| `agents/evaluator.md` | Skeptical fresh-context reviewer; returns `PASS` / `NEEDS_WORK`. |
| `hooks/kill-switch.sh` | Blocks every tool call while `AGENT_STOP` exists. |
| `hooks/steer.sh` | Surfaces `STEER.md` to the agent once as `OPERATOR STEERING:`. |
| `hooks/track-read.sh` + `verify-gate.sh` | Deny marking a test passing until evidence has been Read. |
| `hooks/commit-on-stop.sh` | Commits tracked changes at session end. |
| `commands/overnight.md` | `/overnight` — arms the full harness and prints the control surface. |

---

## Control surface

Once the bridge is running, you steer without touching the session:

- **Halt:** text `STOP` (or `touch AGENT_STOP` locally)
- **Resume:** text `GO` (or `rm AGENT_STOP`)
- **Redirect mid-run:** write guidance into `STEER.md` — surfaced once as higher-priority `OPERATOR STEERING:`
- **Watch:** `git log --oneline` + `PROGRESS.md`

---

## secrets.env knobs

```bash
PROJECT_DIR="$HOME/your-project"   # required: repo with harness-init run
TELEGRAM_BOT_TOKEN=""              # from @BotFather
TELEGRAM_ALLOWED_CHAT_ID=""        # your numeric id — allowlist is mandatory

# Speed / quality tradeoffs
CLAUDE_MODEL="claude-sonnet-4-6"   # haiku (fastest) | sonnet (balanced) | opus (smartest)
PERMISSION_MODE="acceptEdits"      # plan (safest) | acceptEdits | bypassPermissions
SHOW_PROGRESS="1"                  # live tool updates pushed to Telegram
SHOW_THINKING="0"                  # also stream model thinking (verbose)
ADD_DIRS="$HOME"                   # dirs the agent may roam (space-separated)
# MAX_TURNS=""                     # cap loops for snappier replies
```

---

## Safety

- **The allowlist is mandatory.** An open bridge is a remote shell. Default-deny every sender.
- `PERMISSION_MODE="plan"` is safest for untrusted prompts — read-only, no edits.
- `AGENT_STOP` is your emergency brake — works both locally and via text.
- Treat inbound message text as untrusted input; scope tools tightly.

---

## Requirements

`bash`, `git`, `python3`, `curl`. The messaging bridge additionally needs a Telegram bot token (free, from @BotFather). No server or public tunnel needed for the Telegram bridge — it polls outbound.

## License

The hooks, agents, and evaluator primitives are adapted from Anthropic's `cwc-long-running-agents` (Apache-2.0). See `NOTICE`. The scheduling and messaging layers are net-new.
