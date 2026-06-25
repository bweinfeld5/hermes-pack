#!/usr/bin/env python3
"""hermes-pack — stream a headless `claude -p` run to Telegram with live progress.

Reads config from env, runs Claude Code in stream-json mode, and pushes:
  • a "working" indicator immediately,
  • optional live tool/thinking updates as the agent works (SHOW_PROGRESS / SHOW_THINKING),
  • the final answer, formatted plain-text for a phone screen.

Invoked by telegram-bridge.sh as: agent-relay.py "<prompt>" "<chat_id>"
Latency levers it applies: MCP servers off by default (BRIDGE_MCP_CONFIG), optional
smaller model (CLAUDE_MODEL), optional turn cap (MAX_TURNS).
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
        urllib.request.urlopen(API + "/" + method, data=data, timeout=20).read()
    except Exception as e:
        print("tg %s failed: %s" % (method, e), file=sys.stderr)

def send(text):
    text = text or "done"
    for i in range(0, len(text), 4000):          # Telegram 4096-char cap
        tg("sendMessage", chat_id=CHAT, text=text[i:i+4000])

def typing():
    tg("sendChatAction", chat_id=CHAT, action="typing")

def tool_summary(b):
    name = b.get("name", "tool")
    inp = b.get("input", {}) or {}
    hint = inp.get("command") or inp.get("file_path") or inp.get("pattern") or inp.get("description") or ""
    hint = str(hint).replace("\n", " ")[:80]
    icon = {"Bash": "🖥", "Read": "📖", "Edit": "✏️", "Write": "📝",
            "Grep": "🔎", "Glob": "🗂", "WebFetch": "🌐", "WebSearch": "🌐"}.get(name, "🔧")
    return ("%s %s%s" % (icon, name, (": " + hint) if hint else "")).strip()

# --- build the claude command ---
cmd = [CLAUDE_BIN, "-p", PROMPT,
       "--output-format", "stream-json", "--verbose",
       "--permission-mode", PERM,
       "--strict-mcp-config", "--mcp-config", MCP_CONFIG,
       "--append-system-prompt", STYLE]
cmd += (["--session-id", SID] if SESSION_NEW else ["--resume", SID]) if SID else []
if MODEL:     cmd += ["--model", MODEL]
if MAX_TURNS: cmd += ["--max-turns", MAX_TURNS]
# Free navigation: every dir in ADD_DIRS becomes reachable beyond PROJECT_DIR, so the
# texted agent doesn't wall on "X is outside the working directory". Default = $HOME.
for d in os.environ.get("ADD_DIRS", os.path.expanduser("~")).split():
    if d:
        cmd += ["--add-dir", os.path.expanduser(d)]

env = dict(os.environ)
if CLEAR_KEY:
    env.pop("ANTHROPIC_API_KEY", None)

typing()
if SHOW_PROGRESS:
    send("⏳ working…")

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
                if bt == "tool_use" and SHOW_PROGRESS:
                    typing(); send(tool_summary(b))
                elif bt == "thinking" and SHOW_THINKING:
                    th = (b.get("thinking", "") or "").strip().replace("\n", " ")
                    if th:
                        send("💭 " + th[:300])
        elif t == "result":
            final = e.get("result", "") or final
    rc = p.wait()
    err_tail = (p.stderr.read() or "").strip().splitlines()[-3:]
    if rc != 0 and not final:
        final = "⚠️ Run failed (exit %s). %s" % (rc, " ".join(err_tail)[:300])
except Exception as ex:
    final = "⚠️ Bridge error: %s" % ex

send(final or "⚠️ No response. " + " ".join(err_tail)[:200])
