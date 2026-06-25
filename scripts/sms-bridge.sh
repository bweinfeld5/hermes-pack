#!/usr/bin/env bash
# hermes-pack — SMS → headless Claude Code bridge (net-new; starting point, harden before exposing).
#
# Inbound Twilio SMS webhook (POST /sms) -> allowlist check -> `claude -p` against a
# harness-initialized project -> texts the reply back. Reuses the Hermes Twilio +
# cloudflared plumbing; swaps the brain to Claude Code.
#
# This is a reference implementation. An open SMS->claude endpoint is a remote shell:
# the allowlist is mandatory, and you should add a real signature check
# (X-Twilio-Signature) before running this anywhere reachable.
set -euo pipefail

# --- config (fill these / source from secrets.env) ---
ALLOWED_FROM="${ALLOWED_FROM:-+10000000000}"      # your E.164 cell; deny all others
PROJECT_DIR="${PROJECT_DIR:-$HOME/your-project}"   # repo with harness-init already run
CLAUDE_SESSION="${CLAUDE_SESSION:-hermes-pack}"     # persistent session id for continuity
TWILIO_ACCOUNT_SID="${TWILIO_ACCOUNT_SID:?set TWILIO_ACCOUNT_SID}"
TWILIO_AUTH_TOKEN="${TWILIO_AUTH_TOKEN:?set TWILIO_AUTH_TOKEN}"
TWILIO_FROM_NUMBER="${TWILIO_FROM_NUMBER:?set TWILIO_FROM_NUMBER}"
PERMISSION_MODE="${PERMISSION_MODE:-acceptEdits}"   # scope tools tightly for unattended runs

# --- inputs (Twilio form-encodes From and Body; pass them in however your webhook layer does) ---
FROM="${1:-${FROM:-}}"
BODY="${2:-${BODY:-}}"

send_sms() {
  curl -fsS -X POST \
    "https://api.twilio.com/2010-04-01/Accounts/${TWILIO_ACCOUNT_SID}/Messages.json" \
    --data-urlencode "To=${FROM}" \
    --data-urlencode "From=${TWILIO_FROM_NUMBER}" \
    --data-urlencode "Body=${1}" \
    -u "${TWILIO_ACCOUNT_SID}:${TWILIO_AUTH_TOKEN}" >/dev/null
}

# --- allowlist: default-deny ---
if [ "$FROM" != "$ALLOWED_FROM" ]; then
  echo "denied: $FROM not on allowlist" >&2
  exit 0   # silent drop; do not reply to unknown senders
fi

# --- remote kill switch: a plain "STOP" halts the harness on its next tool call ---
if printf '%s' "$BODY" | grep -qiE '^\s*stop\s*$'; then
  touch "$PROJECT_DIR/AGENT_STOP"
  send_sms "Kill switch engaged. Agent halted until you text GO."
  exit 0
fi
if printf '%s' "$BODY" | grep -qiE '^\s*go\s*$'; then
  rm -f "$PROJECT_DIR/AGENT_STOP"
  send_sms "Kill switch cleared. Agent resumed."
  exit 0
fi

# --- run headless Claude Code against the harness, continue the same session ---
cd "$PROJECT_DIR"
REPLY=$(claude -p "$BODY" \
          --session-id "$CLAUDE_SESSION" \
          --permission-mode "$PERMISSION_MODE" 2>&1 | tail -c 1400) || REPLY="Run failed; check logs on the host."

# SMS segments are short; send a trimmed summary.
send_sms "${REPLY:-done}"
