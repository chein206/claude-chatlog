#!/usr/bin/env python3
"""KakaoTalk-style viewer for Claude Code session logs (~/.claude/projects/*.jsonl).

Usage:
  python chatlog.py                      # list recent sessions (cached, fast)
  python chatlog.py <session-id>         # print one session, chat style (prefix ok)
  python chatlog.py <path.jsonl>         # or pass a file directly
  python chatlog.py --grep WORD          # search every session, newest first
  python chatlog.py <session-id> --grep WORD   # search inside one session
  Options: --tools --seconds --short --full --gap MIN --limit N --max N --days N
"""
import argparse
import glob
import json
import os
import re
import sys
import tempfile
from datetime import datetime

ROOT = os.path.expanduser("~/.claude/projects")
CACHE_PATH = os.path.expanduser("~/.claude/chatlog-cache.json")
CACHE_VERSION = 3  # bump whenever summary rules change, forces a rescan
WEEKDAYS_KO = ["월", "화", "수", "목", "금", "토", "일"]
INJECT_TRUNC = 120  # old-format skill bodies are cut to this many chars

COMMAND_RE = re.compile(r"<command-name>(.*?)</command-name>", re.S)
COMMAND_ARGS_RE = re.compile(r"<command-args>(.*?)</command-args>", re.S)
STDOUT_RE = re.compile(r"<local-command-stdout>(.*?)</local-command-stdout>", re.S)
TASK_RE = re.compile(r'^\s*<scheduled-task name="([^"]+)"')
CONTINUED_PREFIX = "This session is being continued from a previous conversation"
# Blocks the harness injects into user turns; never something the user typed.
STRIP_RES = [
    re.compile(r"<system-reminder>.*?</system-reminder>", re.S),
    re.compile(r"<local-command-caveat>.*?</local-command-caveat>", re.S),
    re.compile(r"<command-message>.*?</command-message>", re.S),
]

# Byte-level prefilters: skip huge non-message lines without JSON-parsing them.
SKIP_MARKERS = (b'"type":"api-request-blob"', b'"type":"attachment"',
                b'"type":"queue-operation"')
KEEP_MARKERS = (b'"type":"user"', b'"type":"assistant"')


def parse_ts(ts: str) -> datetime:
    """ISO UTC timestamp -> local time"""
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()


def worth_parsing(line: bytes) -> bool:
    if any(m in line for m in SKIP_MARKERS):
        return False
    return any(m in line for m in KEEP_MARKERS)


def iter_records(path: str):
    with open(path, "rb") as f:
        for line in f:
            if not worth_parsing(line):
                continue
            try:
                yield json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError):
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
    """Drop harness-injected blocks; collapse slash commands to one line.

    Returns "" when nothing the user actually typed is left.
    """
    if full:
        return text
    m = COMMAND_RE.search(text)
    if m:
        cmd = m.group(1).strip()
        am = COMMAND_ARGS_RE.search(text)
        args = am.group(1).strip() if am else ""
        return f"{cmd} {args}".strip()
    sm = STDOUT_RE.search(text)
    if sm:
        out = sm.group(1).strip()
        return f"↳ {out[:INJECT_TRUNC]}" if out else ""
    tm = TASK_RE.match(text)
    if tm:
        return f"⏰ 예약 작업: {tm.group(1)}"
    if text.lstrip().startswith(CONTINUED_PREFIX):
        return "↻ (이전 대화 요약으로 이어짐)"
    for rx in STRIP_RES:
        text = rx.sub("", text)
    text = text.strip()
    if len(text) > 1500 and (text.startswith("#")
                             or "Base directory for this skill" in text):
        return text[:INJECT_TRUNC].replace("\n", " ") + " …[스킬 본문 생략]"
    return text


def display_text(rec: dict, full: bool):
    """record -> (who, text, tools, is_tool_result) or None if not shown."""
    rtype = rec.get("type")
    if rtype not in ("user", "assistant") or rec.get("isSidechain"):
        return None
    if rtype == "user" and rec.get("isMeta") and not full:
        return None
    text, tools, is_result = extract_parts(rec)
    if rtype == "user" and text:
        text = clean_user_text(text, full)
    who = "나" if rtype == "user" else "Claude"
    return who, text, tools, is_result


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


# ---------------------------------------------------------------- cache ---

def load_cache():
    try:
        with open(CACHE_PATH, encoding="utf-8") as f:
            data = json.load(f)
        if data.get("version") == CACHE_VERSION:
            return data.get("files", {})
    except (OSError, ValueError):
        pass
    return {}


def save_cache(files: dict):
    data = {"version": CACHE_VERSION, "files": files}
    d = os.path.dirname(CACHE_PATH)
    try:
        fd, tmp = tempfile.mkstemp(dir=d, prefix=".chatlog-cache-")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, CACHE_PATH)
    except OSError:
        pass


def summarize(path: str, entry: dict) -> dict:
    """Bring one file's summary up to date, reading only appended bytes.

    Session logs are append-only, so we remember the byte offset of the last
    complete line and resume there. A file that shrank is rescanned.
    """
    size = os.path.getsize(path)
    if entry.get("size", -1) > size:
        entry = {}
    if entry and entry.get("size") == size:
        return entry
    off = entry.get("offset", 0)
    count = entry.get("count", 0)
    first = entry.get("first", "")
    with open(path, "rb") as f:
        f.seek(off)
        while True:
            line = f.readline()
            if not line or not line.endswith(b"\n"):
                break  # EOF or a line still being written
            off += len(line)
            if not worth_parsing(line):
                continue
            try:
                rec = json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            shown = display_text(rec, full=False)
            if not shown:
                continue
            who, text, _, is_result = shown
            if is_result or not text:
                continue
            count += 1
            if not first and who == "나":
                first = text.replace("\n", " ")[:50]
    return {"size": size, "offset": off, "count": count, "first": first}


def list_sessions(limit: int):
    files = find_session_files()
    files.sort(key=os.path.getmtime, reverse=True)
    cache = load_cache()
    print(f"{'session id':<18} {'modified':<17} {'msgs':>5}  first prompt")
    print("-" * 90)
    for p in files[:limit]:
        entry = summarize(p, cache.get(p, {}))
        cache[p] = entry
        sid = os.path.basename(p)[:8]
        mtime = datetime.fromtimestamp(os.path.getmtime(p)).strftime("%m-%d %H:%M")
        proj = os.path.basename(os.path.dirname(p))
        print(f"{sid:<18} {mtime:<17} {entry['count']:>5}  {entry['first']}")
        print(f"{'':18} └ {proj}")
    alive = set(find_session_files())
    save_cache({k: v for k, v in cache.items() if k in alive})


# --------------------------------------------------------------- viewer ---

def fmt_gap(minutes: float) -> str:
    m = int(minutes)
    h, m = divmod(m, 60)
    if h and m:
        return f"{h}시간 {m}분"
    if h:
        return f"{h}시간"
    return f"{m}분"


def print_session(path: str, show_tools: bool, seconds: bool,
                  short: bool, full: bool, gap_min: int):
    fmt = "%H:%M:%S" if seconds else "%H:%M"
    last_date = None
    last_dt = None
    for rec in iter_records(path):
        shown = display_text(rec, full)
        if not shown:
            continue
        who, text, tools, is_result = shown
        ts = rec.get("timestamp")
        if not ts:
            continue
        if is_result and not show_tools:
            continue
        if not text and not (tools and show_tools):
            continue

        dt = parse_ts(ts)
        if dt.date() != last_date:
            last_date = dt.date()
            label = (f"{dt.year}년 {dt.month}월 {dt.day}일 "
                     f"{WEEKDAYS_KO[dt.weekday()]}요일")
            print(f"\n────────── {label} ──────────")
        elif gap_min and last_dt:
            gap = (dt - last_dt).total_seconds() / 60
            if gap >= gap_min:
                print(f"\n        ··· {fmt_gap(gap)} 지남 ···\n")
        last_dt = dt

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


# ----------------------------------------------------------------- grep ---

def snippet(text: str, m: re.Match, width: int = 45) -> str:
    s = max(0, m.start() - width)
    e = min(len(text), m.end() + width)
    out = text[s:e].replace("\n", " ")
    return ("…" if s > 0 else "") + out + ("…" if e < len(text) else "")


def grep_sessions(pattern: str, files, max_hits: int, days: int):
    raw_rx = re.compile(re.escape(pattern.encode("utf-8")), re.I)
    txt_rx = re.compile(re.escape(pattern), re.I)
    files = sorted(files, key=os.path.getmtime, reverse=True)
    if days:
        cutoff = datetime.now().timestamp() - days * 86400
        files = [p for p in files if os.path.getmtime(p) >= cutoff]

    hits = scanned = sessions_hit = 0
    for p in files:
        if hits >= max_hits:
            break
        scanned += 1
        header_done = False
        with open(p, "rb") as f:
            for line in f:
                if not raw_rx.search(line) or not worth_parsing(line):
                    continue
                try:
                    rec = json.loads(line)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue
                shown = display_text(rec, full=False)
                if not shown:
                    continue
                who, text, _, is_result = shown
                if is_result or not text:
                    continue
                m = txt_rx.search(text)
                if not m:
                    continue
                if not header_done:
                    sid = os.path.basename(p)[:8]
                    proj = os.path.basename(os.path.dirname(p))
                    print(f"\n■ {sid}  {proj}")
                    header_done = True
                    sessions_hit += 1
                dt = parse_ts(rec["timestamp"]) if rec.get("timestamp") else None
                stamp = dt.strftime("%m-%d %H:%M") if dt else "--:--"
                print(f"  [{stamp}] {who}: {snippet(text, m)}")
                hits += 1
                if hits >= max_hits:
                    break
    more = " (더 있을 수 있음: --max 로 늘리기)" if hits >= max_hits else ""
    print(f"\n{hits}건 · 세션 {sessions_hit}개 · {scanned}/{len(files)}개 훑음{more}")


def main():
    ap = argparse.ArgumentParser(
        description="KakaoTalk-style viewer for Claude Code session logs")
    ap.add_argument("session", nargs="?",
                    help="session id prefix or jsonl path (omit to list)")
    ap.add_argument("--grep", metavar="WORD",
                    help="search messages (all sessions, or the one given)")
    ap.add_argument("--max", type=int, default=30,
                    help="stop --grep after this many hits (default 30)")
    ap.add_argument("--days", type=int, default=0,
                    help="--grep only sessions touched in the last N days")
    ap.add_argument("--tools", action="store_true",
                    help="also show tool calls/results")
    ap.add_argument("--seconds", action="store_true", help="show seconds")
    ap.add_argument("--short", action="store_true",
                    help="truncate every message to 100 chars")
    ap.add_argument("--full", action="store_true",
                    help="show harness-injected text instead of hiding it")
    ap.add_argument("--gap", type=int, default=30,
                    help="mark pauses of at least N minutes (0 = off, default 30)")
    ap.add_argument("--limit", type=int, default=20,
                    help="how many sessions to list (default 20)")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.grep:
        files = [resolve_target(args.session)] if args.session else find_session_files()
        grep_sessions(args.grep, files, args.max, args.days)
    elif not args.session:
        list_sessions(args.limit)
    else:
        print_session(resolve_target(args.session), args.tools, args.seconds,
                      args.short, args.full, args.gap)


if __name__ == "__main__":
    main()
