<div align="center">

<img src="assets/logo.svg" width="120" alt="claude-chatlog 로고"/>

# claude-chatlog

**Claude Code용 카톡 스타일 채팅 뷰어 + 실시간 `[HH:MM]` 타임스탬프 모드.**

지난 세션을 메신저 대화처럼 보고 — 실시간 응답에도 카톡처럼 현재 시각이 찍힙니다.
hook 강제라 긴 세션에서도 모델이 까먹지 않습니다.

![Version](https://img.shields.io/badge/version-0.2.1-4c9aff)
![License](https://img.shields.io/badge/license-MIT-yellow)
![Python](https://img.shields.io/badge/python-3.x-3776ab?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-lightgrey)

**Languages:** [English](README.md) | 한국어

<img src="assets/demo.svg" width="720" alt="chatlog 데모"/>

</div>

---

Claude Code 세션은 전부 `~/.claude/projects/` 밑에 JSONL로 저장되고 메시지마다
타임스탬프가 있는데, 채팅앱처럼 보여주는 건 없습니다. 이 플러그인은 두 가지를 합니다:

- **세션 뷰어** — 지난 세션을 메신저 대화처럼 출력. 메시지마다 `[HH:MM]`,
  날짜 바뀌면 카톡식 날짜 구분선.
- **실시간 타임스탬프 모드** — `/chatlog on` 하면 Claude의 모든 응답 첫 줄에
  현재 시각 `[HH:MM]`이 붙습니다. `UserPromptSubmit` hook이 매번 시각을
  주입해서 긴 세션에서도 안 까먹습니다. `/chatlog off`로 끄면 hook이 아무것도
  출력하지 않아 오버헤드 제로.

기존 공개 도구([claude-code-log](https://github.com/daaain/claude-code-log),
[claude-code-transcripts](https://github.com/simonw/claude-code-transcripts) 등)는
전부 뷰어만 있습니다. 실시간 타임스탬프 모드가 이 플러그인의 차별점입니다.

## 빠른 시작

```
/plugin marketplace add chein206/claude-chatlog
/plugin install chatlog@chatlog
```

Python 3 필요 (`python3` 또는 `python`이 PATH에 있어야 함).

> **트러블슈팅:** 재시작 후에도 `/chatlog`가 "Unknown command"면 플러그인
> cache 다운로드가 실패한 경우 — 터미널에서 `claude plugin install
> chatlog@chatlog` 실행 후 Claude Code 재시작.

## 사용법

| 명령 | 동작 |
|------|------|
| `/chatlog` | 최근 세션 목록 (ID, 수정 시각, 메시지 수, 첫 프롬프트) |
| `/chatlog <ID 앞자리>` | 해당 세션을 카톡 스타일로 출력 |
| `/chatlog --grep 낱말` | 모든 세션에서 검색 (최근 세션부터) |
| `/chatlog <ID 앞자리> --grep 낱말` | 세션 하나 안에서 검색 |
| `/chatlog on` | 타임스탬프 모드 ON — 답 첫 줄에 `[HH:MM]`, 끝날 때 정확한 완료 시각 표시 |
| `/chatlog off` | 타임스탬프 모드 OFF |

뷰어 옵션: `--tools`(도구 호출 표시), `--seconds`(초까지), `--short`(메시지당
100자 미리보기), `--full`(시스템이 끼워 넣은 문구도 표시), `--gap N`(N분 이상
쉰 곳 표시, 기본 30, `0`은 끔), `--limit N`(목록 개수). 검색 옵션: `--max N`
(N건 찾으면 멈춤, 기본 30), `--days N`(최근 N일 안에 쓴 세션만).

뷰어는 플러그인 없이 단독 실행도 됩니다:

```bash
python scripts/chatlog.py                 # 세션 목록
python scripts/chatlog.py 7d3d8e73        # 세션 하나 출력
python scripts/chatlog.py --grep 배포     # 전체 세션 검색
```

## 동작 원리

- `/chatlog on|off`는 상태파일 `~/.claude/chatlog.on`을 생성/삭제. 모든 세션에
  한꺼번에 적용됨.
- hook 세 개. 모드가 꺼져 있으면 셋 다 파이썬을 띄우기 전에 셸에서 바로 끝남:
  - `UserPromptSubmit` — 현재 시각과 찍는 규칙을 주입.
  - `PostToolUse` — 도구 실행이 끝날 때 분이 바뀌었으면 시각을 다시 주입. 그래서
    답 첫 줄 시각이 질문 보낸 시각이 아니라 답을 쓴 시각이 됨. 도구를 오래
    돌려도 밀리지 않음.
  - `Stop` — 답이 끝나는 순간 `[chatlog] 완료 HH:MM:SS · 소요 2분 3초` 를 실제
    시계로 표시. 모델을 거치지 않아서 초 단위까지 정확함.
- 뷰어는 Claude Code가 원래 남기는 로그를 읽기만 함. 세션 목록은
  `~/.claude/chatlog-cache.json`(몇 KB)에 캐시하고, 로그는 뒤에 덧붙기만 하므로
  다음 실행 때는 새로 붙은 부분만 읽음.
- 로그의 타임스탬프는 UTC ISO — 뷰어가 로컬 시간으로 자동 변환.
- 기본으로 숨김: 도구 호출/결과, thinking, 서브에이전트 메시지, `<system-reminder>`
  등 시스템이 끼워 넣은 문구. 슬래시커맨드는 `/명령 인자`, 예약 작업은 `⏰`,
  이어진 세션은 `↻` 한 줄로 접어서 표시.

## 라이선스

[MIT](LICENSE)
