<div align="center">

<img src="assets/logo.svg" width="120" alt="claude-chatlog logo"/>

# claude-chatlog

**KakaoTalk-style chat viewer + live `[HH:MM]` timestamp mode for Claude Code.**

Browse any past session like a messenger chat log — and stamp every live reply
with the current time, enforced by a hook so the model never forgets.

![Version](https://img.shields.io/badge/version-0.2.1-4c9aff)
![License](https://img.shields.io/badge/license-MIT-yellow)
![Python](https://img.shields.io/badge/python-3.x-3776ab?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-lightgrey)

**Languages:** English | [한국어](README.ko.md)

<img src="assets/demo.svg" width="720" alt="chatlog demo"/>

</div>

---

Every Claude Code session is stored as JSONL under `~/.claude/projects/`, with a
timestamp on every message — but nothing shows it to you like a chat app does.
This plugin does two things:

- **Session viewer** — print any past session like a messenger chat log, with
  `[HH:MM]` per message and date dividers.
- **Live timestamp mode** — `/chatlog on` and every Claude reply starts with the
  current `[HH:MM]`, enforced by a `UserPromptSubmit` hook so it survives long
  sessions. `/chatlog off` turns it back off — the hook then prints nothing,
  zero overhead.

Most existing tools ([claude-code-log](https://github.com/daaain/claude-code-log),
[claude-code-transcripts](https://github.com/simonw/claude-code-transcripts), ...)
are viewers only. The live timestamp mode is the point of this one.

## Quick Start

```
/plugin marketplace add chein206/claude-chatlog
/plugin install chatlog@chatlog
```

Requires Python 3 (`python3` or `python` on PATH).

> **Troubleshooting:** if `/chatlog` shows "Unknown command" after a restart, the
> plugin cache may have failed to download — run `claude plugin install
> chatlog@chatlog` in your terminal, then restart Claude Code.

## Usage

| Command | What it does |
|---------|--------------|
| `/chatlog` | list recent sessions (id, modified, message count, first prompt) |
| `/chatlog <id-prefix>` | print that session, chat style |
| `/chatlog --grep WORD` | search every session, newest first |
| `/chatlog <id-prefix> --grep WORD` | search inside one session |
| `/chatlog on` | timestamp mode ON — every answer starts with `[HH:MM]`, exact finish time shown at the end |
| `/chatlog off` | timestamp mode OFF |

Viewer options: `--tools` (show tool calls), `--seconds`, `--short` (100-char
preview), `--full` (show harness-injected text), `--gap N` (mark pauses of N+
minutes, default 30, `0` = off), `--limit N`. Search options: `--max N` (stop
after N hits, default 30), `--days N` (only sessions touched in the last N days).

The viewer can also run standalone, no plugin needed:

```bash
python scripts/chatlog.py                 # list sessions
python scripts/chatlog.py 7d3d8e73        # print one
python scripts/chatlog.py --grep deploy   # search all sessions
```

## How it works

- `/chatlog on|off` creates/deletes the state file `~/.claude/chatlog.on`. It
  applies to every session.
- Three hooks, all of which exit in the shell before starting Python when the
  mode is off:
  - `UserPromptSubmit` injects the current time and the stamping rule.
  - `PostToolUse` re-injects the time after a tool call, only when the minute
    changed. The stamp then shows when the answer was written, not when the
    question was sent — long tool runs no longer make it drift.
  - `Stop` shows `[chatlog] 완료 HH:MM:SS · 소요 2분 3초` straight from the
    clock. No model involved, so it is exact to the second.
- The viewer only reads Claude Code's own logs. The session list is cached in
  `~/.claude/chatlog-cache.json` (a few KB); logs are append-only, so the next
  run reads only the new bytes.
- Timestamps in the logs are UTC ISO; the viewer converts to your local time.
- Hidden by default: tool calls/results, thinking blocks, subagent chatter,
  `<system-reminder>` and other harness-injected blocks. Slash commands are
  collapsed to `/command args`, scheduled tasks to `⏰`, resumed sessions to `↻`.

## License

[MIT](LICENSE)
