#!/usr/bin/env python3
"""chatlog timestamp-mode hooks.

One script, three hook events (pass the event as the first argument):

  prompt  UserPromptSubmit  inject the current time + the stamping rule,
                            and remember when this turn started
  tool    PostToolUse       re-inject the current time, but only when the
                            minute changed since the last injection, so the
                            stamp on the final answer is the real answer time
                            and not the time the question was sent
  stop    Stop              show the exact finish time and how long the turn
                            took, straight from the clock (no model involved)

Everything is a no-op unless ~/.claude/chatlog.on exists (/chatlog on|off).
State lives in ~/.claude/chatlog-state.json (a few hundred bytes).
"""
import json
import os
import sys
import tempfile
import time
from datetime import datetime

HOME = os.path.expanduser("~/.claude")
ON_FLAG = os.path.join(HOME, "chatlog.on")
STATE = os.path.join(HOME, "chatlog-state.json")
KEEP_SECONDS = 3 * 86400  # forget sessions idle for 3 days


def read_stdin() -> dict:
    try:
        return json.load(sys.stdin)
    except (ValueError, OSError):
        return {}


def load_state() -> dict:
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(state: dict):
    now = time.time()
    state = {k: v for k, v in state.items()
             if now - v.get("seen", 0) < KEEP_SECONDS}
    try:
        fd, tmp = tempfile.mkstemp(dir=HOME, prefix=".chatlog-state-")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f)
        os.replace(tmp, STATE)
    except OSError:
        pass


def emit(obj: dict):
    # ASCII-only JSON (Korean becomes \uXXXX). Windows Python writes hook
    # stdout in the ANSI code page (cp949) while Claude Code reads UTF-8,
    # so raw Korean arrived as mojibake. Escaped JSON decodes the same anywhere.
    sys.stdout.write(json.dumps(obj, ensure_ascii=True))
    sys.stdout.flush()


def context(event: str, text: str):
    emit({"hookSpecificOutput": {"hookEventName": event,
                                 "additionalContext": text},
          "suppressOutput": True})


def fmt_elapsed(sec: float) -> str:
    sec = int(round(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}시간 {m}분"
    if m:
        return f"{m}분 {s}초"
    return f"{s}초"


def main():
    if not os.path.exists(ON_FLAG):
        return
    mode = sys.argv[1] if len(sys.argv) > 1 else "prompt"
    data = read_stdin()
    sid = data.get("session_id") or "unknown"
    now = datetime.now()
    hhmm = now.strftime("%H:%M")
    state = load_state()
    s = state.get(sid, {})

    if mode == "prompt":
        state[sid] = {"start": time.time(), "last": hhmm, "seen": time.time()}
        save_state(state)
        context("UserPromptSubmit", (
            f"[chatlog mode ON] current time {hhmm}. Start your final answer "
            f"(the text after your last tool call) with `[HH:MM]`, taken from "
            f"the most recent `[chatlog]` time you received in this turn. "
            f"Never estimate or advance the time yourself."))

    elif mode == "tool":
        if s.get("last") == hhmm:
            return  # same minute: nothing new to say, keep the log small
        s.update({"last": hhmm, "seen": time.time()})
        state[sid] = s
        save_state(state)
        context("PostToolUse", f"[chatlog] now {hhmm}")

    elif mode == "stop":
        start = s.get("start")
        if not start:
            return
        elapsed = time.time() - start
        s.pop("start", None)  # report each turn once
        s["seen"] = time.time()
        state[sid] = s
        save_state(state)
        emit({"systemMessage":
              f"[chatlog] 완료 {now.strftime('%H:%M:%S')} · 소요 {fmt_elapsed(elapsed)}"})


if __name__ == "__main__":
    main()
