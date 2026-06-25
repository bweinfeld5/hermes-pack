#!/usr/bin/env bash
# hermes-pack — Telegram → headless Claude Code bridge (polling; no public tunnel needed).
#
# Long-polls Telegram getUpdates, checks an allowlist, runs `claude -p` against a
# harness-initialized project, and sends the reply back via sendMessage. Because it
# polls outbound, your Mac needs no inbound webhook / cloudflared tunnel.
#
# Reference implementation. The allowlist is mandatory — an open bridge is a remote shell.
set -uo pipefail

# Auto-load secrets.env next to the plugin root, if present, so you can run this script
# directly — no `export` or sourcing dance, and launchd/cron just exec it. (set -a exports
# everything the file assigns; without it, plain VAR=... wouldn't reach this subprocess.)
__SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
for __env in "$__SELF_DIR/../secrets.env" "$__SELF_DIR/secrets.env"; do
  [ -f "$__env" ] && { set -a; . "$__env"; set +a; break; }
done

# --- config (auto-loaded from secrets.env above, or export before running) ---
: "${TELEGRAM_BOT_TOKEN:?set TELEGRAM_BOT_TOKEN (from @BotFather)}"
: "${TELEGRAM_ALLOWED_CHAT_ID:?set TELEGRAM_ALLOWED_CHAT_ID (run get-telegram-chat-id.sh)}"
PROJECT_DIR="${PROJECT_DIR:-$HOME/your-project}"     # repo with harness-init already run
PERMISSION_MODE="${PERMISSION_MODE:-acceptEdits}"     # scope tools tightly for unattended runs
POLL_TIMEOUT="${POLL_TIMEOUT:-30}"                    # long-poll seconds

# launchd / cron have no shell alias, so default to the local install path.
CLAUDE_BIN="${CLAUDE_BIN:-$HOME/.claude/local/claude}"; [ -x "$CLAUDE_BIN" ] || CLAUDE_BIN="claude"
# A shell-exported ANTHROPIC_API_KEY overrides (and may be staler than) your claude.ai
# login — an invalid one makes every headless run fail "Invalid API key". Unset it for
# the call so the bridge uses your logged-in session. Set to 0 to keep the env key.
CLEAR_ANTHROPIC_KEY="${CLEAR_ANTHROPIC_KEY:-1}"
# Durable named conversation: one session UUID per project so texts share context across
# bridge restarts. First use creates it (--session-id); later uses --resume it.
SESSION_FILE="${SESSION_FILE:-$PROJECT_DIR/.claude-session-id}"
SID="$(cat "$SESSION_FILE" 2>/dev/null || true)"
if [ -z "$SID" ]; then
  SID="$(python3 -c 'import uuid;print(uuid.uuid4())')"; printf '%s' "$SID" > "$SESSION_FILE"; SESSION_NEW=1
else
  SESSION_NEW=0
fi

# Export config the streaming relay (agent-relay.py) reads from the environment.
export CLAUDE_BIN PROJECT_DIR PERMISSION_MODE CLEAR_ANTHROPIC_KEY SID
OFFSET_FILE="${OFFSET_FILE:-$PROJECT_DIR/.telegram-offset}"
API="https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}"

send() { # chat_id, text  — chunks to Telegram's 4096-char limit
  local chat="$1" text="$2" chunk
  python3 - "$chat" "$API" <<'PY' "$text"
import sys, urllib.parse, urllib.request
chat, api = sys.argv[1], sys.argv[2]
text = sys.argv[3] or "done"
for i in range(0, len(text), 4000):
    data = urllib.parse.urlencode({"chat_id": chat, "text": text[i:i+4000]}).encode()
    try:
        urllib.request.urlopen(api + "/sendMessage", data=data, timeout=20).read()
    except Exception as e:
        print("send failed:", e, file=sys.stderr)
PY
}

echo "hermes-pack telegram bridge up. project=$PROJECT_DIR allow=$TELEGRAM_ALLOWED_CHAT_ID" >&2
offset=$(cat "$OFFSET_FILE" 2>/dev/null || echo 0)

while true; do
  resp=$(curl -fsS --max-time $((POLL_TIMEOUT + 10)) \
        "$API/getUpdates?timeout=${POLL_TIMEOUT}&offset=${offset}&allowed_updates=%5B%22message%22%5D" 2>/dev/null) \
    || { sleep 3; continue; }

  # emit one TAB-separated line per update: update_id <TAB> chat_id <TAB> text(newlines->spaces)
  while IFS=$'\t' read -r uid chat text; do
    [ -z "${uid:-}" ] && continue
    offset=$((uid + 1)); printf '%s' "$offset" > "$OFFSET_FILE"

    # default-deny: ignore everyone not on the allowlist
    [ "$chat" != "$TELEGRAM_ALLOWED_CHAT_ID" ] && continue

    cmd=$(printf '%s' "$text" | tr '[:upper:]' '[:lower:]' | xargs 2>/dev/null || true)
    case "$cmd" in
      stop) touch "$PROJECT_DIR/AGENT_STOP"; send "$chat" "🛑 Kill switch engaged. Agent halted — text GO to resume."; continue ;;
      go)   rm -f "$PROJECT_DIR/AGENT_STOP"; send "$chat" "▶️ Resumed."; continue ;;
      ""|/start) send "$chat" "hermes-pack bridge online. Text a task, 'STOP' to halt, 'GO' to resume."; continue ;;
    esac

    # stream the run to Telegram: working indicator + live tool/thinking progress + final answer
    SESSION_NEW="$SESSION_NEW" python3 "$__SELF_DIR/agent-relay.py" "$text" "$chat" \
      || send "$chat" "⚠️ Relay failed; check /tmp/hermespack-telegram.out.log"
    SESSION_NEW=0   # after the first call, subsequent texts --resume the same session
  done < <(printf '%s' "$resp" | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for u in d.get("result", []):
    m = u.get("message") or u.get("edited_message") or {}
    chat = str((m.get("chat") or {}).get("id", ""))
    text = (m.get("text") or "").replace("\t", " ").replace("\r", " ").replace("\n", " ")
    print(str(u.get("update_id")) + "\t" + chat + "\t" + text)
')
done
