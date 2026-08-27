#!/usr/bin/env python3
"""chatlog timestamp-mode hook (UserPromptSubmit).

If the state file ~/.claude/chatlog.on exists, inject the current local time
so Claude starts every visible reply with a [HH:MM] stamp — like a chat app.
Toggle with /chatlog on|off. No state file -> no output, zero overhead.
"""
import json
import os
from datetime import datetime

state = os.path.expanduser("~/.claude/chatlog.on")
if os.path.exists(state):
    now = datetime.now().strftime("%H:%M")
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": (
                f"[chatlog mode ON] current time {now}. "
                f"Start the very first line of your visible reply with `[{now}]` "
                "(plain text, before anything else). Keep doing this every reply "
                "while chatlog mode is on."
            ),
        },
        "suppressOutput": True,
    }, ensure_ascii=False))
