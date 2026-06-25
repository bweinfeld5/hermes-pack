#!/usr/bin/env bash
# Prints the chat_id(s) that have messaged your bot, so you can fill TELEGRAM_ALLOWED_CHAT_ID.
# Usage: TELEGRAM_BOT_TOKEN=... ./get-telegram-chat-id.sh   (after you've texted the bot once)
set -uo pipefail
: "${TELEGRAM_BOT_TOKEN:?set TELEGRAM_BOT_TOKEN (from @BotFather)}"

echo "→ Make sure you've sent your bot a message in Telegram first." >&2
curl -fsS "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/getUpdates" \
  | python3 -c '
import json, sys
d = json.load(sys.stdin)
seen = {}
for u in d.get("result", []):
    c = (u.get("message") or u.get("edited_message") or {}).get("chat") or {}
    if c.get("id") and c["id"] not in seen:
        seen[c["id"]] = f'\''{c.get("first_name","")} {c.get("username","")}'\''.strip()
if not seen:
    print("No messages found. Text your bot, then re-run this.")
else:
    for cid, who in seen.items():
        print(f"chat_id={cid}    ({who})")
'
