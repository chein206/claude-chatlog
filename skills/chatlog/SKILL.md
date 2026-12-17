---
name: chatlog
description: KakaoTalk-style session log viewer + live [HH:MM] timestamp mode toggle. /chatlog lists recent sessions, /chatlog <session-id> prints one session chat-style, /chatlog --grep WORD searches every session, /chatlog on|off toggles a mode where every Claude reply starts with a [HH:MM] timestamp and ends with the exact finish time.
---

# chatlog

Branch on the arguments (`$ARGUMENTS`):

## `/chatlog on`
1. Create the state file with Bash: `touch ~/.claude/chatlog.on`
   (PowerShell: `New-Item -ItemType File -Force "$env:USERPROFILE\.claude\chatlog.on" | Out-Null`)
2. Confirm to the user: timestamp mode ON — every final answer starts with `[HH:MM]`, and the exact finish time + elapsed time is shown when each turn ends.
3. Starting with THIS reply, prefix the first line of your final answer with the time from the most recent `[chatlog]` line you were given. If you have none yet in this turn, run `date +%H:%M` and use its output. Never guess.

## `/chatlog off`
1. Delete the state file: `rm -f ~/.claude/chatlog.on`
   (PowerShell: `Remove-Item -Force -ErrorAction SilentlyContinue "$env:USERPROFILE\.claude\chatlog.on"`)
2. Confirm: timestamp mode OFF.

## `/chatlog` (no args), `/chatlog <session-id / options>`, `/chatlog --grep WORD`
Run the viewer (use `python3` if `python` is missing):

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/chatlog.py" $ARGUMENTS
```

Show the output verbatim in a code block. Do not summarize.
Pass options through:
- `--grep WORD` search messages in every session (newest first); with a session id, only that session. `--max N` hits (default 30), `--days N` only recently touched sessions.
- `--tools` show tool calls, `--seconds` show seconds, `--short` 100-char preview, `--full` show harness-injected text, `--gap N` mark pauses of N+ minutes (default 30, 0 = off), `--limit N` sessions to list.

If the output is very large, suggest `--short`.

## How it works (if asked)
- on/off = existence of the `~/.claude/chatlog.on` state file. Applies to every session.
- `UserPromptSubmit` hook: injects the current time and the stamping rule.
- `PostToolUse` hook: re-injects the time after a tool call, only when the minute changed — so the stamp shows when the answer was written, not when the question was sent.
- `Stop` hook: shows `[chatlog] 완료 HH:MM:SS · 소요 …` straight from the clock, no model involved.
- Hooks exit in the shell before starting Python when the mode is off — no cost.
- The viewer only reads Claude Code's own logs. The session list is cached in `~/.claude/chatlog-cache.json` (a few KB) and only appended bytes are read on the next run.
