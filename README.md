# claude-chatlog

[한국어](README.ko.md)

KakaoTalk-style chat viewer + live `[HH:MM]` timestamp mode for Claude Code.

Every Claude Code session is stored as JSONL under `~/.claude/projects/`, with a
timestamp on every message — but nothing shows it to you like a chat app does.
This plugin does two things:

**1. Session viewer** — print any past session like a messenger chat log:

```
────────── 2026년 8월 27일 목요일 ──────────
[13:57] 나: make me a script that reads the JSONL logs...
[13:57] Claude: Checking the JSONL structure first.
[13:58] Claude: Done. Structure confirmed...
```

**2. Live timestamp mode** — toggle `/chatlog on` and every Claude reply starts
with the current `[HH:MM]`, enforced by a `UserPromptSubmit` hook so it survives
long sessions. `/chatlog off` turns it back off. While off, the hook prints
nothing — zero overhead.

Most existing tools ([claude-code-log](https://github.com/daaain/claude-code-log),
[claude-code-transcripts](https://github.com/simonw/claude-code-transcripts), ...)
are viewers only. The live timestamp mode is the point of this one.

## Install

```
/plugin marketplace add chein206/claude-chatlog
/plugin install chatlog@chatlog
```

Requires Python 3 (`python3` or `python` on PATH).

## Use

| Command | What it does |
|---------|--------------|
| `/chatlog` | list recent sessions (id, modified, message count, first prompt) |
| `/chatlog <id-prefix>` | print that session, chat style |
| `/chatlog on` | timestamp mode ON — every reply starts with `[HH:MM]` |
| `/chatlog off` | timestamp mode OFF |

Viewer options: `--tools` (show tool calls), `--seconds`, `--short` (100-char
preview), `--full` (don't collapse slash-command/skill injected text),
`--limit N`.

The viewer can also run standalone, no plugin needed:

```bash
python scripts/chatlog.py            # list sessions
python scripts/chatlog.py 7d3d8e73   # print one
```

## How it works

- `/chatlog on|off` creates/deletes the state file `~/.claude/chatlog.on`.
- While it exists, a `UserPromptSubmit` hook injects the current local time on
  every prompt and instructs the model to prefix its reply with it. Hook-driven,
  so the model can't forget mid-session.
- Timestamps in the logs are UTC ISO; the viewer converts to your local time.
- Tool calls/results, thinking blocks, and subagent chatter are hidden by
  default — pure conversation only. Slash-command expansions are collapsed to
  `/command args`.

## License

MIT
