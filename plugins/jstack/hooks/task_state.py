#!/usr/bin/env python3
"""`.jstack/` 작업 상태 — 위치 찾기, 결정 추가, 세션 시작 때 불러오기.

    <메인 체크아웃>/.jstack/      git 제외 (info/exclude)
    ├── tasks/<작업>.md          상태의 단일 출처 (`task` 스킬이 쓴다)
    └── decisions.tsv            결정, 추가만

    task_state.py dir    폴더를 준비하고 절대경로를 출력
    task_state.py log    stdin 6줄을 결정 한 행으로 추가
    task_state.py hook   SessionStart: 이 세션의 작업은 본문까지, 나머지는 목록만

남이 쓴 `.jstack/` 은 악성 지시일 수 있어 읽지 않는다. 직접 만든 것은 `dir` 이
`info/exclude` 에 적은 줄로 알아본다 — clone 이나 ZIP 으로는 따라오지 않는 파일이다.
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
DONE_STATE = "done"
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
# Claude Code 는 additionalContext 를 10,000자에서 파일로 돌린다
MAX_CONTEXT_CHARS = 9_000

EXIT_USAGE = 2
EXIT_FOREIGN = 3  # 1 은 파이썬이 예외로 끝날 때 쓴다

OWN_NOTE = "이 세션이 하던 작업이다. 단계가 끝날 때마다 이 파일을 갱신한다."
LIST_NOTE = "끝나지 않은 작업 목록이다. 사용자가 재개하라고 할 때만 파일을 읽는다."
CUT_NOTE = "길어서 뒷부분을 잘랐다. 파일을 직접 읽는다."
FOREIGN_NOTE = (
    "[jstack] 커밋됐거나 이 컴퓨터에서 만들지 않은 .jstack — 읽지 않음. "
    "직접 만든 것이면 커밋에서 빼고 .git/info/exclude 에 .jstack/ 을 넣는다."
)


def git(cwd: Path, *args: str) -> str | None:
    """git 출력. 실패(저장소 아님 등)면 None."""
    done = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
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
    """`.jstack` 이 커밋 대상인가. 확인하지 못하면 추적되는 것으로 본다.

    macOS 는 대소문자를 가리지 않아 커밋된 `.JSTACK/` 도 `.jstack` 으로 열린다 —
    이름이 아니라 같은 폴더인지로 비교한다.
    """
    listed = git(root, "ls-files", "-z", "--", ".*")
    if listed is None:
        return True
    names = {path.split("/")[0] for path in listed.split("\0") if path}
    state = root / STATE_DIR
    if STATE_DIR in names or not state.exists():
        return STATE_DIR in names
    return any(state.samefile(root / n) for n in names if (root / n).exists())


def exclude_file(root: Path) -> Path:
    """이 저장소의 info/exclude."""
    path = git(root, "rev-parse", "--path-format=absolute", "--git-path", "info/exclude")
    if path is None:
        raise RuntimeError(f"info/exclude 를 찾지 못함: {root}")
    return Path(path)


def is_excluded(exclude: Path) -> bool:
    return exclude.exists() and EXCLUDE_LINE.encode() in exclude.read_bytes().splitlines()


def is_foreign(root: Path) -> bool:
    """`.jstack` 이 남이 쓴 것일 수 있는가."""
    if is_tracked(root):
        return True
    return (root / STATE_DIR).exists() and not is_excluded(exclude_file(root))


def prepare(cwd: Path) -> Path | None:
    """`.jstack/tasks/` 를 만들고 git 에서 제외한다. 남이 쓴 것이면 None."""
    root = state_root(cwd)
    if root and is_foreign(root):
        return None
    if root and not is_excluded(exclude := exclude_file(root)):
        text = exclude.read_bytes() if exclude.exists() else b""
        gap = b"" if not text or text.endswith(b"\n") else b"\n"
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_bytes(text + gap + EXCLUDE_LINE.encode() + b"\n")
    state = (root or cwd) / STATE_DIR
    (state / "tasks").mkdir(parents=True, exist_ok=True)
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


def is_open(text: str) -> bool:
    """끝난 작업만 숨긴다. 상태를 다르게 적었어도 작업이 조용히 사라지지 않는다."""
    return not field(text, "상태").strip("*` ").lower().startswith(DONE_STATE)


def context_for(cwd: Path, session: str) -> str | None:
    """새 세션에 넣을 글. 열린 작업이 없으면 None."""
    root = state_root(cwd)
    if root is None or not (root / STATE_DIR / "tasks").is_dir():
        return None
    if is_foreign(root):
        print(FOREIGN_NOTE, file=sys.stderr)
        return None
    files = [p for p in sorted((root / STATE_DIR / "tasks").glob("*.md")) if p.is_file()]
    tasks = [(p, p.read_text(encoding="utf-8", errors="replace")) for p in files]
    tasks = [(p, t) for p, t in tasks if is_open(t)]
    own = [(p, t) for p, t in tasks if field(t, "세션") == session]
    others = [(p, t) for p, t in tasks if field(t, "세션") != session]
    lines = [OWN_NOTE, *(str(p) for p, _ in own)] if own else []
    if others:
        keys = ("상태", "브랜치", "갱신")
        lines.append(LIST_NOTE)
        lines += [" · ".join([str(p), *(field(t, k) for k in keys)]) for p, t in others]
    if not lines:
        return None
    text = "\n".join([*lines, *("\n" + t for _, t in own)])
    if len(text) > MAX_CONTEXT_CHARS:
        text = f"{CUT_NOTE}\n{text}"[:MAX_CONTEXT_CHARS]
    return f"[jstack] {text}"


def run_dir() -> int:
    state = prepare(Path.cwd())
    if state is None:
        print(FOREIGN_NOTE, file=sys.stderr)
        return EXIT_FOREIGN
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
        print(FOREIGN_NOTE, file=sys.stderr)
        return EXIT_FOREIGN
    add_decision(state, cells)
    return 0


def run_hook() -> int:
    """어떤 오류에도 세션 시작을 막지 않는다."""
    try:
        data = json.loads(sys.stdin.read())
        context = context_for(Path(data["cwd"]), data["session_id"])
        if context:
            output = {"hookEventName": "SessionStart", "additionalContext": context}
            print(json.dumps({"hookSpecificOutput": output}))
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    return 0


COMMANDS = {"dir": run_dir, "log": run_log, "hook": run_hook}


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(f"usage: task_state.py {'|'.join(COMMANDS)}", file=sys.stderr)
        return EXIT_USAGE
    return COMMANDS[sys.argv[1]]()


if __name__ == "__main__":
    sys.exit(main())
