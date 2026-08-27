---
name: chatlog
description: KakaoTalk-style session log viewer + live [HH:MM] timestamp mode toggle. /chatlog lists recent sessions, /chatlog <session-id> prints one session chat-style, /chatlog on|off toggles a mode where every Claude reply starts with a [HH:MM] timestamp.
---

# chatlog

Branch on the arguments (`$ARGUMENTS`):

## `/chatlog on`
1. Create the state file with Bash: `touch ~/.claude/chatlog.on`
   (PowerShell: `New-Item -ItemType File -Force "$env:USERPROFILE\.claude\chatlog.on" | Out-Null`)
2. Confirm to the user: timestamp mode ON — from the next reply, every visible reply starts with `[HH:MM]`.
3. Starting with THIS reply, prefix the first line with the current time `[HH:MM]`.

## `/chatlog off`
1. Delete the state file: `rm -f ~/.claude/chatlog.on`
   (PowerShell: `Remove-Item -Force -ErrorAction SilentlyContinue "$env:USERPROFILE\.claude\chatlog.on"`)
2. Confirm: timestamp mode OFF.

## `/chatlog` (no args) or `/chatlog <session-id / options>`
Run the viewer (use `python3` if `python` is missing):

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/chatlog.py" $ARGUMENTS
```

Show the output verbatim in a code block. Do not summarize.
Pass options through: `--tools` (show tool calls), `--seconds`, `--short` (100-char preview), `--full` (don't collapse injected skill text), `--limit N`.
If the output is very large, suggest `--short`.

## How it works (if asked)
- on/off = existence of the `~/.claude/chatlog.on` state file.
- A UserPromptSubmit hook (`scripts/chatlog-stamp.py`) injects the current time on every prompt while the state file exists — so the model never forgets, even in long sessions. No state file, no output, zero overhead.
