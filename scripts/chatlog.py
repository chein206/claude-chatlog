#!/usr/bin/env python3
"""KakaoTalk-style viewer for Claude Code session logs (~/.claude/projects/*.jsonl).

Usage:
  python chatlog.py                 # list recent sessions
  python chatlog.py <session-id>    # print one session, chat style (prefix ok)
  python chatlog.py <path.jsonl>    # or pass a file directly
  Options: --tools --seconds --short --full --limit N
"""
import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime

ROOT = os.path.expanduser("~/.claude/projects")
WEEKDAYS_KO = ["월", "화", "수", "목", "금", "토", "일"]
INJECT_TRUNC = 120  # skill/command injected text is cut to this many chars

COMMAND_RE = re.compile(r"<command-name>(.*?)</command-name>", re.S)
COMMAND_ARGS_RE = re.compile(r"<command-args>(.*?)</command-args>", re.S)


def parse_ts(ts: str) -> datetime:
    """ISO UTC timestamp -> local time"""
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()


def iter_records(path: str):
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def extract_parts(rec: dict):
    """record -> (text, tool-call names, has tool_result)"""
    msg = rec.get("message") or {}
    content = msg.get("content")
    texts, tools, has_tool_result = [], [], False

    if isinstance(content, str):
        texts.append(content.strip())
    elif isinstance(content, list):
        for block in content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "text":
                t = block.get("text", "").strip()
                if t:
                    texts.append(t)
            elif btype == "tool_use":
                tools.append(block.get("name", "?"))
            elif btype == "tool_result":
                has_tool_result = True
    return "\n".join(texts), tools, has_tool_result


def clean_user_text(text: str, full: bool) -> str:
    """Collapse slash-command / skill-injection noise into readable one-liners."""
    if full:
        return text
    m = COMMAND_RE.search(text)
    if m:
        cmd = m.group(1).strip()
        am = COMMAND_ARGS_RE.search(text)
        args = am.group(1).strip() if am else ""
        return f"{cmd} {args}".strip()
    if len(text) > 1500 and (text.lstrip().startswith("#")
                             or "Base directory for this skill" in text):
        return text[:INJECT_TRUNC].replace("\n", " ") + " …[스킬 본문 생략]"
    return text


def find_session_files():
    return glob.glob(os.path.join(ROOT, "*", "*.jsonl"))


def resolve_target(arg: str):
    if os.path.isfile(arg):
        return arg
    matches = [p for p in find_session_files()
               if os.path.basename(p).startswith(arg)]
    if not matches:
        sys.exit(f"session not found: {arg}")
    if len(matches) > 1:
        print("multiple sessions match:", file=sys.stderr)
        for m in matches:
            print(f"  {os.path.basename(m)}", file=sys.stderr)
        sys.exit(1)
    return matches[0]


def list_sessions(limit: int):
    files = find_session_files()
    files.sort(key=os.path.getmtime, reverse=True)
    print(f"{'session id':<18} {'modified':<17} {'msgs':>5}  first prompt")
    print("-" * 90)
    for p in files[:limit]:
        sid = os.path.basename(p)[:8]
        mtime = datetime.fromtimestamp(os.path.getmtime(p)).strftime("%m-%d %H:%M")
        first, count = "", 0
        for rec in iter_records(p):
            if rec.get("type") not in ("user", "assistant"):
                continue
            text, _, is_result = extract_parts(rec)
            if is_result:
                continue
            count += 1
            if not first and rec.get("type") == "user" and text:
                first = clean_user_text(text, False).replace("\n", " ")[:50]
        proj = os.path.basename(os.path.dirname(p))
        print(f"{sid:<18} {mtime:<17} {count:>5}  {first}")
        print(f"{'':18} └ {proj}")


def print_session(path: str, show_tools: bool, seconds: bool,
                  short: bool, full: bool):
    fmt = "%H:%M:%S" if seconds else "%H:%M"
    last_date = None
    for rec in iter_records(path):
        rtype = rec.get("type")
        if rtype not in ("user", "assistant"):
            continue
        if rec.get("isSidechain"):
            continue
        ts = rec.get("timestamp")
        if not ts:
            continue

        text, tools, is_result = extract_parts(rec)
        if is_result and not show_tools:
            continue
        if not text and not (tools and show_tools):
            continue
        if rtype == "user" and text:
            text = clean_user_text(text, full)

        dt = parse_ts(ts)
        if dt.date() != last_date:
            last_date = dt.date()
            label = (f"{dt.year}년 {dt.month}월 {dt.day}일 "
                     f"{WEEKDAYS_KO[dt.weekday()]}요일")
            print(f"\n────────── {label} ──────────")

        who = "나" if rtype == "user" else "Claude"
        stamp = dt.strftime(fmt)
        if short and len(text) > 100:
            text = text[:100] + "…"

        if text:
            lines = text.split("\n")
            print(f"[{stamp}] {who}: {lines[0]}")
            pad = " " * (len(stamp) + 3)
            for extra in lines[1:]:
                print(f"{pad}{extra}")
        if tools and show_tools:
            for name in tools:
                print(f"[{stamp}] {who}: ⚙ {name}")


def main():
    ap = argparse.ArgumentParser(
        description="KakaoTalk-style viewer for Claude Code session logs")
    ap.add_argument("session", nargs="?",
                    help="session id prefix or jsonl path (omit to list)")
    ap.add_argument("--tools", action="store_true",
                    help="also show tool calls/results")
    ap.add_argument("--seconds", action="store_true", help="show seconds")
    ap.add_argument("--short", action="store_true",
                    help="truncate every message to 100 chars")
    ap.add_argument("--full", action="store_true",
                    help="do not collapse slash-command/skill injected text")
    ap.add_argument("--limit", type=int, default=20,
                    help="how many sessions to list (default 20)")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if not args.session:
        list_sessions(args.limit)
    else:
        print_session(resolve_target(args.session),
                      args.tools, args.seconds, args.short, args.full)


if __name__ == "__main__":
    main()
