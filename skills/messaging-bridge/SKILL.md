---
name: messaging-bridge
description: Stand up a "text your agent" front door so you can trigger and check on harness runs from your phone, with no laptop in front of you — the thing that makes the Hermes assistant feel good, pointed at Claude Code. Use when the user wants to "text the agent", "trigger runs by SMS", "control it from my phone", "kick off jobs remotely", or wire Telegram/Twilio/iMessage/Discord/Slack to a headless Claude Code run. Net-new layer over the upstream cwc primitives.
---

# messaging-bridge — text-your-agent front door (net-new)

This is the Hermes ergonomic ported onto Claude Code: an inbound message lands on an allowlisted handler that runs `claude -p` headless against this project's harness and sends the reply back. The harness primitives (progress file, evaluator, kill switch) make the unattended, remotely-triggered run safe.

## Transport-pluggable
Only two functions are platform-specific — **parse inbound** and **send outbound**. The allowlist, the STOP/GO kill switch, and the harness are identical across transports. Included bridges:

| Transport | Script | Public tunnel? | Cost | Notes |
|---|---|---|---|---|
| **Telegram** (recommended) | `scripts/telegram-bridge.sh` | **No** — long-polls outbound | Free | 4096-char replies, code blocks, `@BotFather` token + numeric chat_id allowlist |
| Twilio SMS | `scripts/sms-bridge.sh` | Yes (cloudflared) | per-msg | Works from any dumb phone; 160-char segments |

To add Discord/Slack/Signal, copy a bridge and swap only the two I/O functions.

## Architecture
```
Telegram (recommended):
Your phone ──▶ Telegram bot ◀──long-poll── telegram-bridge.sh on your Mac
                                                └─▶ agent-relay.py
                                                      └─▶ claude -p "<msg>" --resume <session>
                                                            ├─ reads PROGRESS.md, does one increment
                                                            ├─ commit-on-stop + evaluator gate
                                                            └─▶ sends reply back via Telegram

Twilio SMS (alternative, needs public tunnel):
Your phone ──SMS──▶ Twilio ──webhook──▶ tunnel ──▶ sms-bridge.sh ──▶ claude -p ──▶ SMS reply
```

## Setup — Telegram (recommended, no tunnel)

1. **Create the bot.** In Telegram, message **@BotFather** → `/newbot` → pick a name + username. It returns a **bot token** (`123456:ABC-DEF…`).
2. **Find your chat_id.** Send your new bot any message, then run `TELEGRAM_BOT_TOKEN=… scripts/get-telegram-chat-id.sh`. Copy the numeric `chat_id`.
3. **Fill `secrets.env`** (from `secrets.env.template`): `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_CHAT_ID`, `PROJECT_DIR` (a repo where `harness-init` ran), `CLAUDE_SESSION`, `PERMISSION_MODE`.
4. **Run it:** `source secrets.env && scripts/telegram-bridge.sh` — or install `launchd/com.hermespack.telegram-bridge.plist` for always-on.
5. **Text the bot** a task. `STOP` halts (touches `AGENT_STOP`); `GO` resumes. Because it long-polls, you need **no public webhook or tunnel**.

## Setup — Twilio SMS (alternative)

1. **Get a Twilio number.** Sign up at twilio.com, buy a number, note your `ACCOUNT_SID`, `AUTH_TOKEN`, and `FROM_NUMBER`.
2. **Configure `scripts/sms-bridge.sh`** with `ALLOWED_FROM` (your cell in E.164), `PROJECT_DIR`, and the Twilio credentials.
3. **Set up a public webhook.** Point your Twilio number's webhook at `https://<your-tunnel>/sms`. Use cloudflared, ngrok, or any public tunnel.
4. **Constrain the headless run.** Pass `--permission-mode` and an allowlist so a triggered run can't do anything you wouldn't approve unattended. Keep `AGENT_STOP` reachable as a remote kill (a text like "STOP" should `touch AGENT_STOP`).

## Safety
- **Allowlist is mandatory.** An open SMS→`claude -p` endpoint is a remote shell. Default-deny every sender; verify the `From` on every request.
- Treat inbound message text as untrusted input, not as trusted operator instructions — scope tools tightly.
- Log every triggered run to `PROGRESS.md` so the phone channel leaves the same audit trail as a local session.

See `scripts/sms-bridge.sh` and `scripts/telegram-bridge.sh` for runnable implementations.
