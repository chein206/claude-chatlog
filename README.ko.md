<div align="center">

<img src="assets/logo.svg" width="120" alt="claude-chatlog 로고"/>

# claude-chatlog

**Claude Code용 카톡 스타일 채팅 뷰어 + 실시간 `[HH:MM]` 타임스탬프 모드.**

지난 세션을 메신저 대화처럼 보고 — 실시간 응답에도 카톡처럼 현재 시각이 찍힙니다.
hook 강제라 긴 세션에서도 모델이 까먹지 않습니다.

![Version](https://img.shields.io/badge/version-0.1.0-4c9aff)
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
| `/chatlog on` | 타임스탬프 모드 ON — 매 응답 첫 줄에 `[HH:MM]` |
| `/chatlog off` | 타임스탬프 모드 OFF |

뷰어 옵션: `--tools`(도구 호출 표시), `--seconds`(초까지), `--short`(메시지당
100자 미리보기), `--full`(슬래시커맨드·스킬 주입문 접지 않음), `--limit N`(목록 개수).

뷰어는 플러그인 없이 단독 실행도 됩니다:

```bash
python scripts/chatlog.py            # 세션 목록
python scripts/chatlog.py 7d3d8e73   # 세션 하나 출력
```

## 동작 원리

- `/chatlog on|off`는 상태파일 `~/.claude/chatlog.on`을 생성/삭제.
- 파일이 있는 동안 `UserPromptSubmit` hook이 매 프롬프트마다 현재 로컬 시각을
  주입하고 응답 첫 줄에 붙이라고 지시. hook 강제라 세션이 길어져도 안 까먹음.
- 로그의 타임스탬프는 UTC ISO — 뷰어가 로컬 시간으로 자동 변환.
- 도구 호출/결과, thinking, 서브에이전트 메시지는 기본 숨김 — 순수 대화만.
  슬래시커맨드 확장문은 `/명령 인자` 한 줄로 접어서 표시.

## 라이선스

[MIT](LICENSE)
