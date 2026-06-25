#!/usr/bin/env python3
"""Clyde Code — stream a headless `claude -p` run to Telegram with live progress.

All progress updates are edited into ONE message in place (no message-per-tool spam).
Sends one status message immediately, appends each tool as a line, then replaces the
whole thing with the final answer when done.

Invoked by telegram-bridge.sh as: agent-relay.py "<prompt>" "<chat_id>"
"""
import json, os, subprocess, sys, urllib.parse, urllib.request

PROMPT = sys.argv[1] if len(sys.argv) > 1 else ""
CHAT   = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("TELEGRAM_ALLOWED_CHAT_ID", "")

TOKEN       = os.environ["TELEGRAM_BOT_TOKEN"]
CLAUDE_BIN  = os.environ.get("CLAUDE_BIN", "claude")
PROJECT_DIR = os.environ.get("PROJECT_DIR", os.path.expanduser("~"))
SID         = os.environ.get("SID", "")
SESSION_NEW = os.environ.get("SESSION_NEW", "0") == "1"
PERM        = os.environ.get("PERMISSION_MODE", "plan")
MODEL       = os.environ.get("CLAUDE_MODEL", "").strip()
MCP_CONFIG  = os.environ.get("BRIDGE_MCP_CONFIG", '{"mcpServers":{}}')
MAX_TURNS   = os.environ.get("MAX_TURNS", "").strip()
SHOW_PROGRESS = os.environ.get("SHOW_PROGRESS", "1") == "1"
SHOW_THINKING = os.environ.get("SHOW_THINKING", "0") == "1"
CLEAR_KEY   = os.environ.get("CLEAR_ANTHROPIC_KEY", "1") == "1"
STYLE = os.environ.get("STYLE_PROMPT",
    "You are replying to the user over Telegram on their phone. Format for a small "
    "screen: plain text only. No markdown headings, no tables, no ** bold ** or asterisks, "
    "no backtick fences unless it is actual code. Lead with the answer. Keep it to a few "
    "short lines; use simple '- ' bullets only if you must list. Be direct and concise.")

API = "https://api.telegram.org/bot" + TOKEN

def tg(method, **params):
    data = urllib.parse.urlencode(params).encode()
    try:
        raw = urllib.request.urlopen(API + "/" + method, data=data, timeout=20).read()
        return json.loads(raw)
    except Exception as e:
        print("tg %s failed: %s" % (method, e), file=sys.stderr)
        return {}

def send(text):
    """Send a new message; returns message_id or None."""
    text = text or "done"
    resp = tg("sendMessage", chat_id=CHAT, text=text[:4096])
    return (resp.get("result") or {}).get("message_id")

def edit(message_id, text):
    """Edit an existing message in place. Silently ignores 'message not modified' errors."""
    if not message_id:
        return
    text = text[:4096] or "…"
    tg("editMessageText", chat_id=CHAT, message_id=message_id, text=text)

def send_final(message_id, text):
    """Replace the live status message with the final answer; chunk if >4096 chars."""
    text = text or "done"
    edit(message_id, text[:4096])
    for i in range(4096, len(text), 4096):
        tg("sendMessage", chat_id=CHAT, text=text[i:i+4096])

def typing():
    tg("sendChatAction", chat_id=CHAT, action="typing")

def tool_line(b):
    name = b.get("name", "tool")
    inp  = b.get("input", {}) or {}
    hint = inp.get("command") or inp.get("file_path") or inp.get("pattern") or inp.get("description") or ""
    hint = str(hint).replace("\n", " ")[:60]
    icon = {"Bash": "🖥", "Read": "📖", "Edit": "✏️", "Write": "📝",
            "Grep": "🔎", "Glob": "🗂", "WebFetch": "🌐", "WebSearch": "🌐",
            "Agent": "🤖", "Task": "📋"}.get(name, "🔧")
    return "%s %s%s" % (icon, name, (": " + hint) if hint else "")

# --- build the claude command ---
cmd = [CLAUDE_BIN, "-p", PROMPT,
       "--output-format", "stream-json", "--verbose",
       "--permission-mode", PERM,
       "--strict-mcp-config", "--mcp-config", MCP_CONFIG,
       "--append-system-prompt", STYLE]
cmd += (["--session-id", SID] if SESSION_NEW else ["--resume", SID]) if SID else []
if MODEL:     cmd += ["--model", MODEL]
if MAX_TURNS: cmd += ["--max-turns", MAX_TURNS]
for d in os.environ.get("ADD_DIRS", os.path.expanduser("~")).split():
    if d:
        cmd += ["--add-dir", os.path.expanduser(d)]

env = dict(os.environ)
if CLEAR_KEY:
    env.pop("ANTHROPIC_API_KEY", None)

typing()

# One live message — all progress edits happen in place, no new messages per tool.
live_id = send("⏳ working…") if SHOW_PROGRESS else None
tool_lines = []

final = ""
err_tail = []
try:
    p = subprocess.Popen(cmd, cwd=PROJECT_DIR, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for line in p.stdout:
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except Exception:
            continue
        t = e.get("type")
        if t == "assistant":
            for b in e.get("message", {}).get("content", []):
                bt = b.get("type")
                if bt == "tool_use" and SHOW_PROGRESS and live_id:
                    tool_lines.append(tool_line(b))
                    status = "⏳ working…\n" + "\n".join(tool_lines[-12:])  # keep last 12
                    edit(live_id, status)
                elif bt == "thinking" and SHOW_THINKING and live_id:
                    th = (b.get("thinking", "") or "").strip().replace("\n", " ")
                    if th:
                        tool_lines.append("💭 " + th[:120])
                        edit(live_id, "⏳ working…\n" + "\n".join(tool_lines[-12:]))
        elif t == "result":
            final = e.get("result", "") or final
    rc = p.wait()
    err_tail = (p.stderr.read() or "").strip().splitlines()[-3:]
    if rc != 0 and not final:
        final = "⚠️ Run failed (exit %s). %s" % (rc, " ".join(err_tail)[:300])
except Exception as ex:
    final = "⚠️ Bridge error: %s" % ex

answer = final or "⚠️ No response. " + " ".join(err_tail)[:200]
if live_id:
    send_final(live_id, answer)
else:
    send(answer)
