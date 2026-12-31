#!/usr/bin/env python3
"""`.jstack/` 작업 상태 — 위치 찾기, 결정 추가, 세션 시작 때 불러오기.

    <메인 체크아웃>/.jstack/      git 제외 (info/exclude)
    ├── tasks/<작업>.md          상태의 단일 출처 (`task` 스킬이 쓴다)
    └── decisions.tsv            결정, 추가만

    task_state.py dir    폴더를 준비하고 절대경로를 출력
    task_state.py log    stdin 6줄을 결정 한 행으로 추가
    task_state.py hook   SessionStart: 이 세션의 작업은 본문, 나머지는 목록

받아 온 저장소에 커밋된 `.jstack/` 은 남이 쓴 지시일 수 있어 읽지 않는다.
"""

from __future__ import annotations  # hook 은 시스템 python3(3.9)로도 돈다

import json
import re
import subprocess
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

STATE_DIR = ".jstack"
EXCLUDE_LINE = STATE_DIR + "/"
COLUMNS = ("ts", "task", "by", "decision", "why", "evidence", "result")
DECIDERS = ("user", "agent")
OPEN_STATES = ("active", "paused")
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
# hook 한 번에 git 을 최대 3번 부른다 — 합쳐서 hooks.json timeout(5s) 안이어야 한다
GIT_TIMEOUT_SEC = 1.5
# Claude Code 는 additionalContext 를 10,000자에서 파일로 돌린다
MAX_CONTEXT_CHARS = 9_000

EXIT_TRACKED = 1
EXIT_USAGE = 2

OWN_NOTE = "이 세션이 하던 작업이다. 단계가 끝날 때마다 이 파일을 갱신한다."
LIST_NOTE = "끝나지 않은 작업 목록이다. 사용자가 재개하라고 할 때만 파일을 읽는다."
TRACKED_NOTE = "[jstack] 추적되는 .jstack — 읽지 않음"


def git(cwd: Path, *args: str) -> str | None:
    """git 출력. 실패(저장소 아님 등)면 None."""
    done = subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=GIT_TIMEOUT_SEC
    )
    return done.stdout.strip() if done.returncode == 0 else None


def state_root(cwd: Path) -> Path | None:
    """`.jstack` 을 둘 폴더. worktree 에서도 메인 체크아웃을 가리킨다."""
    common = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if common is None:
        return None
    if Path(common).name == ".git":
        return Path(common).parent
    top = git(cwd, "rev-parse", "--show-toplevel")  # 서브모듈·bare worktree
    return Path(top) if top else None


def is_tracked(root: Path) -> bool:
    """`.jstack` 이 커밋 대상인가. 확인하지 못하면 추적되는 것으로 본다."""
    return git(root, "ls-files", "--", STATE_DIR) != ""


def prepare(cwd: Path) -> Path | None:
    """`.jstack/tasks/` 를 만들고 git 에서 제외한다. 추적되는 중이면 None."""
    root = state_root(cwd)
    if root and is_tracked(root):
        return None
    state = (root or cwd) / STATE_DIR
    (state / "tasks").mkdir(parents=True, exist_ok=True)
    git_path = ("rev-parse", "--path-format=absolute", "--git-path", "info/exclude")
    exclude = root and git(root, *git_path)
    if exclude:
        path = Path(exclude)
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        if EXCLUDE_LINE not in text.splitlines():
            path.parent.mkdir(exist_ok=True)
            gap = "" if not text or text.endswith("\n") else "\n"
            path.write_text(f"{text}{gap}{EXCLUDE_LINE}\n", encoding="utf-8")
    return state


def add_decision(state: Path, cells: list[str]) -> None:
    """결정 한 행을 덧붙인다. 머리글은 파일을 처음 만든 쪽만 쓴다."""
    path = state / "decisions.tsv"
    try:
        with path.open("x", encoding="utf-8") as f:
            f.write("\t".join(COLUMNS) + "\n")
    except FileExistsError:
        pass
    now = datetime.now(timezone.utc).strftime(TIME_FORMAT)
    with path.open("a", encoding="utf-8") as f:
        f.write("\t".join([now, *cells]) + "\n")


def field(text: str, name: str) -> str:
    """작업 파일 머리의 `이름: 값`."""
    found = re.search(rf"^{name}:[ \t]*(.*)$", text, re.MULTILINE)
    return found[1].strip() if found else ""


def context_for(cwd: Path, session: str) -> str | None:
    """새 세션에 넣을 글. 열린 작업이 없으면 None."""
    root = state_root(cwd)
    if root is None or not (root / STATE_DIR / "tasks").is_dir():
        return None
    if is_tracked(root):
        print(TRACKED_NOTE, file=sys.stderr)
        return None
    files = sorted((root / STATE_DIR / "tasks").glob("*.md"))
    tasks = [(p, p.read_text(encoding="utf-8", errors="replace")) for p in files]
    tasks = [(p, t) for p, t in tasks if field(t, "상태") in OPEN_STATES]
    if not tasks:
        return None
    own = [(p, t) for p, t in tasks if field(t, "세션") == session]
    if own:
        parts = [OWN_NOTE, *(str(p) for p, _ in own), *("\n" + t for _, t in own)]
    else:
        keys = ("상태", "브랜치", "갱신")
        parts = [LIST_NOTE, *(" · ".join([str(p), *(field(t, k) for k in keys)]) for p, t in tasks)]
    return ("[jstack] " + "\n".join(parts))[:MAX_CONTEXT_CHARS]


def run_dir() -> int:
    state = prepare(Path.cwd())
    if state is None:
        print(TRACKED_NOTE, file=sys.stderr)
        return EXIT_TRACKED
    print(state)
    return 0


def run_log() -> int:
    text = sys.stdin.read()
    cells = [c.replace("\t", " ") for c in (text[:-1] if text.endswith("\n") else text).split("\n")]
    if len(cells) != len(COLUMNS) - 1 or cells[1] not in DECIDERS:
        print(f"[jstack] stdin 은 6줄: {', '.join(COLUMNS[1:])} (by = user|agent)", file=sys.stderr)
        return EXIT_USAGE
    state = prepare(Path.cwd())
    if state is None:
        print(TRACKED_NOTE, file=sys.stderr)
        return EXIT_TRACKED
    add_decision(state, cells)
    return 0


def run_hook() -> int:
    """어떤 오류에도 세션 시작을 막지 않는다."""
    try:
        data = json.loads(sys.stdin.read())
        context = context_for(Path(data["cwd"]), data["session_id"])
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        return 0
    if context:
        output = {"hookEventName": "SessionStart", "additionalContext": context}
        print(json.dumps({"hookSpecificOutput": output}, ensure_ascii=False))
    return 0


COMMANDS = {"dir": run_dir, "log": run_log, "hook": run_hook}


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(f"usage: task_state.py {'|'.join(COMMANDS)}", file=sys.stderr)
        return EXIT_USAGE
    return COMMANDS[sys.argv[1]]()


if __name__ == "__main__":
    sys.exit(main())
