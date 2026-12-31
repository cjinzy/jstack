# maestro → poteto-mode 방식 전환 + `.jstack/` 작업 상태 구현 계획

> **에이전트 실행:** superpowers:subagent-driven-development 또는 superpowers:executing-plans 로 Task 순서대로. 체크박스(`- [ ]`)로 추적. `[메인 세션]` 단계는 herdr·사용자 화면이 필요하다 — 하위 agent 가 하지 않는다.
>
> **작업 위치:** 기능 브랜치 `jin/maestro-poteto-mode`, worktree 없이 메인 체크아웃 — 테스트(`test_*.py`·`tests/`)가 gitignore 라 worktree 에 없다. push 는 사용자.

> **시작 전 확인 (2026-12-31 기준):**
> - 메인 체크아웃의 브랜치를 바꾸므로, 다른 탭이 이 폴더를 쓰고 있지 않은지 사용자에게 확인한다. `git worktree list` 도 다시 본다.
> - 순서: Task 1 → 2 → 3 → 5. Task 2 는 혼자서도 쓸 수 있으니 여기서 멈춰도 된다. Task 4 는 Task 3 비용을 보고 따로 정한다 (하면 5 보다 먼저).
> - `jin/obscura-browser` 는 `main` 에 머지됐다 (`6d4d6ad`, v7.4.0). 줄 번호는 이 커밋 기준이다.

**Goal:** `maestro` 를 "지휘만 하는 세션"에서 "직접 조사·검증하고 코드 작성은 맡기는 세션"으로 바꾼다. 작업 상태와 결정은 `.jstack/` 에 남겨, maestro 를 쓰지 않는 작업도 중단하고 다른 세션에서 이어받게 한다.

**Architecture:** `SKILL.md` = 규칙·원장·herdr 절차. `worker.md` = 하위 세션 공통 규칙과 보고 형식. `playbooks/*.md` = 작업별 절차 3개, 고른 것만 읽는다. 상태는 `.jstack/tasks/<작업>.md`, 결정은 `.jstack/decisions.tsv`, 세션 표는 `.jstack/maestro/<작업>.md`. `task_state.py` 하나가 위치 찾기·결정 추가·세션 시작 때 불러오기를 맡는다.

**Tech Stack:** Markdown 스킬 · Python 3 stdlib(체커) · pytest(로컬 전용) · `claude -p --plugin-dir`(시나리오) · herdr CLI.

**Spec:** 아래 `## 결정 사항`. 참고 원본: [pstack `af458a9` (v0.15.51)](https://github.com/cursor/plugins/tree/af458a9b16b38f5777f6961c27cd628910380dfa/harness/pstack/claude-code), MIT.

## 결정 사항

**사용자 결정 (2026-12-31)**

| 항목 | 결정 |
|---|---|
| 메인 세션 | 직접 조사·diff 검토·검증 재실행. 코드 작성과 긴 출력 조사는 하위 세션 |
| 질문 | 되돌릴 수 있는 결정은 묻지 않고 진행, 결정 로그에 기록 |
| 멈춤 | push · 배포 · 데이터 삭제 · 외부 메시지 · Linear 쓰기 · 유료 Codex 전송 · 로그인 · 권한 승인 |
| 후속 | 기본 새 세션. 미커밋 변경·실행 중 프로세스가 있을 때만 기존 세션 |
| 머지 | 검증 통과 시 자동 로컬 머지, 조건이 어긋나면 질문 |
| 별도 검증자 | 고위험·무인일 때만 |
| playbook | 조사 · 버그 수정 · 기능 개발 3개로 시작, 측정에서 차이 없으면 뺀다 |
| 작업 상태 | `.jstack/` 에 결정 기록과 중단·재개. 장기 메모리는 넣지 않는다 (Hindsight 가 원본) |
| 저장 위치 | 새 작업부터 `.jstack/`. 기존 `.maestro/` 파일은 그대로 둔다 |

**이 계획에서 정한 것 (검토 요청)**
- **고위험** = 마이그레이션 · 보안/인증 · 저장 데이터 형식 · 변경 파일 10개 초과. 10은 초기값이고 근거 측정 없음.
- **무인** = 사용자가 자리를 비운다거나 끝까지 하라고 말한 경우.
- **상태의 단일 출처:** 목표·완료 조건·다음 할 일·확인 대기는 `tasks/<작업>.md` 에만 적는다. maestro 원장에는 세션 표와 playbook 단계만 둔다.
- **스킬은 하나:** `/jstack:task [시작|중단|재개|기록|끝] [작업]`. "작업 중단" 같은 말로도 실행된다. 요청하지 않으면 시작하지 않는다. `중단` 은 파일이 없어도 그때 만든다.
- **세션 시작 hook 이 하나 는다.** `.jstack/tasks/` 가 있는 모든 git 저장소에서 돈다. 지금 세션이 하던 작업만 본문을 넣고, 나머지는 목록만 보여 준다. 멈춘 작업의 본문까지 넣으면 `main` 의 무관한 새 세션마다 최대 9,000자가 들어간다.
- **중단은 커밋하지 않는다.** 미커밋 파일 목록만 적는다 (pstack 은 `wip:` 커밋을 만든다).
- **작업의 주인:** `세션:` 줄로 가린다. 쓰기 전에 확인하고, 바뀌어 있으면 쓰지 않고 알린다. 사용자가 `재개` 라고 하면 묻지 않고 이어받는다.
- **결정한 사람:** `by` 열에 `user` 또는 `agent`. `user` 결정은 묻지 않고 뒤집지 않는다.
- **확인 대기:** 멈춤 항목은 작업 파일 `## 확인 대기` 에 초안째 적고 다른 작업을 계속한다. 더 할 일이 없으면 모아서 묻는다. 권한 승인·로그인은 그 세션이 서 있으므로 즉시 알린다.
- **머지 방식:** base 가 브랜치의 조상일 때만 `--no-ff`. base 가 움직였으면 worktree 에서 base 를 먼저 합치고 다시 검증한다. 검증한 트리와 머지 결과가 같아진다.
- **머지 조건의 "깨끗함"** 은 추적 파일만 본다. 미추적 파일을 덮어쓰는 머지는 git 이 거부한다.
- **커밋:** worktree 작업은 하위 세션이 자기 브랜치에, 메인 체크아웃 작업은 메인 세션이 검증 뒤 `jstack:commit` 으로.
- **무인일 때 `stress-review` 를 쓰지 않는다** — 매번 전송 동의를 묻는다. 별도 Claude 검증자로 대신한다.
- **pane 의 `blocked` 화면은 전부 사용자에게.** 메인 세션이 답하는 것은 보고서(`BLOCKED`·`결정`)로 온 질문뿐이다. 화면만 보고 권한 승인과 일반 질문을 가르지 않는다.
- **무인이면 `agent` runner 만 쓴다.** tab 은 권한 화면이나 팀 기본값 `defaultMode: plan` 의 승인 화면에서 멈출 수 있다.
- **옛 `.maestro/`** 는 고치지 않는다. `ledger.md` 에 active 행이 있으면 시작할 때 한 줄로 알린다.
- **머지 질문을 거절하면** 세션·worktree·브랜치를 모두 둔다 (2026-12-09 사용자 결정 유지).

**범위 밖:** 역할별 모델 표 · PR/autopilot · 원칙 스킬 24개 · 장시간 실행 playbook · 규칙을 강제하는 hook · 장기 메모리 저장소 · `.jstack/` 팀 공유 · 창이 갑자기 닫힐 때의 자동 저장 (hook 은 셸 명령이라 대화를 요약하지 못한다).

## Global Constraints

- maestro 는 `disable-model-invocation: true` 유지. 호출은 `/jstack:maestro` 뿐. `task` 는 말로도 부를 수 있다.
- 두 `SKILL.md` 모두 로드 시 5,000 토큰 미만 — 압축 뒤 앞 5,000 토큰만 재부착된다.
- 상한 유지: active 5개, 그중 ultracode 2개. 모델은 세션 상속.
- worktree 는 동시 수정 때만, 저장소 밖 `<저장소 부모>/<저장소명>-worktrees/<name>`.
- `git worktree remove --force` 와 `git branch -D` 금지 유지.
- pstack 문장은 복사하지 않고 새로 쓴다. playbook 끝에 출처 한 줄.
- 새 테스트는 gitignore 대상, 커밋하지 않는다. `tests/skills/_plug/*`·`.serena/`·기존 `.maestro/` 내용·`docs/plans/audit-2026-11-26-fix-plan.md` 는 건드리지 않는다.
- 커밋 전 버전 5곳 일치 확인: `plugin.json:3`, `marketplace.json:9,16`, `README.md:7`, `README.en.md:7`.
- 사용자 텍스트를 셸 인자에 넣지 않는다 — 따옴표 붙은 heredoc 으로 stdin 에만. 감사 3번 모두에서 이 실수가 나왔다.
- hook 스크립트는 시스템 `python3`(3.9)로도 돈다. 어떤 오류에도 세션 시작을 막지 않는다.
- **시험 비용:** 총액 상한은 두지 않는다 (사용자 결정 2026-12-31 — Max 구독이라 `$` 는 청구액이 아닌 환산값). 실행 하나가 폭주하지 않게 막는 `run_scenario.sh` 의 900초·$5 는 유지한다. 횟수: Task 2 는 6회, Task 3 은 17회, Task 4 는 최대 39회(시나리오를 두 번 어렵게 하면 + 30회). 구독 사용량 한도에 걸리면 멈추고 알린다.

## Review Focus

1. 메인 체크아웃에 다른 탭의 추적 파일 수정이 있음 → 머지하지 않고 확인 대기에 적는다 (Task 3 `S3`).
2. 다른 탭이 진행 중인 작업이 있음 → 그 파일을 고치지 않고, 새 세션에는 본문 대신 목록만 보여 준다 (Task 2 `test_hook_lists_other_sessions`, Task 3 `S4`).
3. 압축 뒤 작업 내용과 playbook 본문이 사라짐 → 작업 파일은 hook 이 다시 넣고, 원장과 playbook 은 다시 읽는다 (Task 2 `test_hook_injects_own_session`, Task 3 `test_reread_after_compaction`).
4. worktree 의 gitignore 파일이 메인 체크아웃의 같은 이름 파일과 다름 → 덮어쓰지 않고 묻는다 (Task 3 계약 테스트 `test_ignored_files_not_overwritten`).
5. 팀 기본값 `defaultMode: plan` 때문에 tab 세션이 승인 화면에서 멈춤 → 대신 승인하지 않고 즉시 사용자에게 알린다 (Task 3 Step 7).
6. 받아 온 저장소에 `.jstack/` 이 커밋돼 있음 → 악성 지시일 수 있으니 읽지 않는다 (Task 2 `test_hook_ignores_tracked`).
7. 창이 갑자기 닫혀 작업이 `active` 로 남음 → 다음 세션 목록에 보이고 `재개` 로 이어받는다 (Task 2 `test_hook_lists_other_sessions`).

---

### Task 1: 충돌 검사가 공식 pstack 을 찾게 한다 (독립 버그, patch 버전)

원인: `KNOWN_CONFLICTS` 는 plugin id 를 정확히 비교하는데 비공식 포트 `pstack@pstack-claude` 만 있다. 공식 id 는 `pstack@cursor-plugins`.

**Files:**
- Modify: `plugins/jstack/skills/claude-init/scripts/audit_conflicts.py:76-80`
- Modify: 버전 5곳 (Global Constraints)
- Test: `plugins/jstack/skills/claude-init/scripts/test_audit_conflicts.py` (gitignore)

- [x] **Step 1: 실패하는 테스트**

```python
OFFICIAL_PSTACK = "pstack@cursor-plugins"


@pytest.mark.parametrize("pstack", [PSTACK, OFFICIAL_PSTACK])
def test_workflow_mandates_detects_each_pstack(tmp_path: Path, pstack: str) -> None:
    result = ac.audit(*make_env(tmp_path, {SUPERPOWERS: {}, pstack: {}}))
    assert fix_ids(result, "known:workflow-mandates") == [
        f"known:workflow-mandates/uninstall_plugin:{SUPERPOWERS}",
        f"known:workflow-mandates/uninstall_plugin:{pstack}",
    ]
```

- [x] **Step 2: 실패 확인** — `uv run pytest plugins/jstack/skills/claude-init/scripts/test_audit_conflicts.py -k each_pstack -v` → `pstack@cursor-plugins` 만 FAIL.
- [x] **Step 3: 수정** — `plugins` 목록에서 `"pstack@pstack-claude"` 다음 줄에 `"pstack@cursor-plugins"` 추가.
- [x] **Step 4: 통과 확인** — 같은 파일 전체 실행 → 전부 PASS.
- [x] **Step 5: 커밋** — 버전 5곳을 `main` 버전의 다음 patch 로 (지금 `7.4.0` → `7.4.1`). `🐛 충돌 검사 공식 pstack 미감지 버그 수정 (v<버전>)`

---

### Task 2: `.jstack/` 작업 상태 — 결정 기록 · 중단 · 재개 (v7.5.0)

maestro 없이도 쓸 수 있다. Task 3 이 이 저장 위치와 `log` 를 쓴다.

```
<메인 체크아웃>/.jstack/          git 제외 (info/exclude)
├── tasks/<작업>.md              작업마다 하나 — 상태의 단일 출처
├── decisions.tsv                결정. 추가만 하고 고치지 않는다
└── maestro/                     Task 3 이 만든다
    ├── <작업>.md                세션 표
    └── reports/<세션 이름>.md
```

**Files:**
- Create: `plugins/jstack/hooks/task_state.py` — hook 과 스킬이 같이 쓰는 스크립트
- Create: `plugins/jstack/skills/task/SKILL.md`
- Modify: `plugins/jstack/hooks/hooks.json` — `SessionStart[0].hooks` 의 **두 번째** 항목, `timeout: 5` (기존 테스트가 첫 항목을 `session_init.py` 로 본다. 같은 이벤트의 hook 은 병렬로 돈다)
- Modify: 스킬 수 13 → 14: `README.md:5`, `README.en.md:5`, `docs/skills.md:5`, `docs/skills.en.md:5`, `plugins/jstack/README.md:3`, `plugin.json:4`, `marketplace.json:8,15`
- Modify: 스킬 표와 `SessionStart` 설명 (`README*.md`), `task` 절 (`docs/skills*.md`), 흐름과 스킬 표 (`onboard/SKILL.md`), 버전 5곳
- Test (gitignore): `plugins/jstack/skills/claude-init/scripts/test_task_state.py`, `test_hooks.py:498` 의 모듈 목록에 `task_state`, `tests/skills/task/{P1,P2,check_task.py}`

**Interfaces — Task 3 이 쓰는 이름:**
- `state_root(cwd: Path) -> Path | None` — `.jstack` 을 둘 폴더. `git rev-parse --path-format=absolute --git-common-dir` 의 이름이 `.git` 이면 그 부모, 아니면 `--show-toplevel`, git 이 아니면 `None`. 2026-12-31 에 메인·하위 폴더·worktree·서브모듈·bare worktree 에서 출력을 확인했다.
- `task_state.py dir` — `.jstack/tasks/` 를 만들고 `info/exclude` 에 `.jstack/` 을 한 번만 넣은 뒤 `.jstack` 절대경로를 출력한다. git 이 아니면 cwd 에 만들고 제외는 건너뛴다. 이때는 커밋된 파일인지 확인할 수 없어 hook 이 읽지 않는다 — `재개` 로만 이어받는다. `.jstack` 이 추적되거나, 있는데 `info/exclude` 에 없으면(받아 온 것) 만들지 않고 exit 3. 그 밖의 오류는 traceback 과 exit 1.
- `task_state.py log` — stdin 6줄(`task`, `by`, `decision`, `why`, `evidence`, `result`)을 한 행으로 추가한다. 6줄이 아니거나 `by` 가 `user|agent` 가 아니면 쓰지 않고 exit 2. 탭은 공백으로 바꾼다. `.jstack/` 이 없으면 `dir` 과 같은 방식으로 먼저 만든다. 작업 없이 남기는 결정은 `task` 를 `-` 로 적는다.
- `decisions.tsv` 머리글: `ts	task	by	decision	why	evidence	result`.
- `task_state.py hook` — stdin 은 SessionStart JSON (`cwd`, `session_id`), stdout 은 `additionalContext` JSON 또는 없음.
- 작업 이름: `[a-z0-9][a-z0-9-]{0,31}`.

**작업 파일 형식**

```markdown
# <작업>
세션: <session id>
상태: active|paused|done
브랜치: <브랜치 | ->
갱신: <ISO 시각>

## 목표
## 완료 조건
## 끝난 일          ← 검증 명령과 결과까지
## 다음 할 일       ← 첫 줄 = 재개하면 바로 할 행동
## 확인 대기
## 주의             ← 미커밋 파일, 실행 중 프로세스, 함정
```

**hook 이 넣는 것** (앞의 두 줄이 아니면 아래 둘을 함께)

| 조건 | 넣는 것 |
|---|---|
| git 저장소가 아님 · `.jstack/tasks/` 없음 | 없음 |
| 추적됨(대소문자만 다른 이름 포함) · `info/exclude` 에 `.jstack/` 이 없음 | 없음. stderr 에 이유 |
| `세션:` 이 지금 세션이고 `done` 이 아님 | 본문(여럿이면 전부) + "이 세션이 하던 작업이다. 단계가 끝날 때마다 이 파일을 갱신한다" |
| 그 밖에 `done` 이 아닌 작업이 있음 | 목록만: 작업 · 상태 · 브랜치 · 갱신 · 경로 + "사용자가 재개하라고 할 때만 파일을 읽는다" |

본문이든 목록이든 `MAX_CONTEXT_CHARS = 9_000` 에서 자르고, 잘랐으면 맨 앞에 적는다 (Claude Code 한도 10,000자). 파일 경로는 잘리지 않게 맨 앞에 적는다. 맡긴 tab 세션도 다른 세션이라 목록만 본다.

**`task/SKILL.md` 가 담을 규칙**

| 명령 | 하는 일 |
|---|---|
| 시작 | `dir` 실행 → 작업 파일을 만든다 (`세션: ${CLAUDE_SESSION_ID}`, `active`). 목표와 완료 조건을 채운다. |
| 중단 | 하던 단계를 마치거나 되돌린다. 새 일·커밋·push 는 하지 않는다 → 파일의 모든 절을 갱신한다. 파일이 없으면 대화 내용으로 만든다 → `paused`. |
| 재개 | 작업 파일과 그 작업의 결정 행을 읽는다 → 브랜치·`git status`·`git log` 를 파일과 비교해 다르면 먼저 알린다 → `세션:` 을 바꾸고 `active` → 끝난 일은 다시 하지 않고 `다음 할 일` 첫 줄부터. 후보가 여럿이고 이름이 없으면 AskUserQuestion. |
| 끝 | 완료 조건을 확인한 뒤 `done`. 작업이 끝나도 필요한 사실은 CLAUDE.md 의 메모리 규칙대로 저장한다. 규칙이 없으면 후보만 보여 준다. |

공통: 단계가 끝날 때마다 파일을 갱신한다 · 쓰기 전에 `세션:` 이 자기 것인지 보고, 아니면 쓰지 않고 알린다 · 결정은 `log` 로 남긴다 · `by=user` 결정은 묻지 않고 뒤집지 않는다 · 비밀값을 적지 않는다 · plan 모드(팀 기본값)에서는 파일을 쓸 수 없으니 `Shift+Tab` 으로 모드를 바꿔 달라고 알리고, `재개` 는 읽고 계획만 세운 뒤 승인받고 나서 `세션:` 을 바꾼다 · 팀이 알아야 할 결정은 `docs/` 에 남기라고 알린다.

frontmatter: `description`: `작업 상태를 .jstack/ 에 적어 중단하고 다른 세션에서 이어받는다. 결정과 이유도 기록한다. "jin task", "jin pause", "jin resume", "작업 중단", "작업 재개", "결정 기록" 요청 시 사용한다.` · `argument-hint: "[시작|중단|재개|끝] [작업]"` · `allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/hooks/task_state.py" *)`. "이어서"·"중단" 한 단어는 흔한 말이라 트리거에 넣지 않는다.

결정 추가 명령 (본문에 그대로):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/task_state.py" log <<'JSTACK_ROW_END'
<작업>
user
<결정>
<이유>
<근거: 커밋·파일:줄·명령>
<결과>
JSTACK_ROW_END
```

- [x] **Step 1: 실패하는 테스트** (`test_task_state.py`)

`repo` fixture = `tmp_path / "repo"` 에 `git init -b main` + 커밋 1개. `run(cmd, cwd, stdin="")` 는 스크립트를 subprocess 로 실행한다. `put(repo, name, session, state, branch, body="")` 는 작업 파일을 쓴다. `context(repo, session="me", cwd=None)` 는 `hook` 출력의 `additionalContext` 를 돌려주고, 출력이 없으면 `""`. 아래 테스트 중 문서 개수 검사를 뺀 12개는 버린 시제품으로 통과를 확인했다 (2026-12-31, 저장소에는 넣지 않음). 아래는 처음 계획한 테스트다. 전체 검토 뒤 41개로 늘었다 — 대소문자만 바꾼 커밋, 받아 온 폴더, 잘림 표시, 다르게 적은 상태 등 (v7.5.2).

```python
def test_worktree_uses_main_checkout(repo: Path, tmp_path: Path) -> None:
    git(repo, "worktree", "add", "-q", str(tmp_path / "wt"), "-b", "feat")
    assert ts.state_root(tmp_path / "wt") == repo


def test_dir_excludes_once(repo: Path) -> None:
    assert [run("dir", repo).stdout.strip() for _ in range(2)] == [str(repo / ".jstack")] * 2
    assert (repo / ".git/info/exclude").read_text().splitlines().count(".jstack/") == 1
    assert git(repo, "status", "--porcelain") == ""


def test_log_keeps_text_literal(repo: Path) -> None:
    run("dir", repo)
    for _ in range(2):
        assert run("log", repo, "auth\nuser\n`id` $(id)\ta\nwhy\nabc123\nok\n").returncode == 0
    rows = (repo / ".jstack/decisions.tsv").read_text().splitlines()
    assert rows[0] == "ts\ttask\tby\tdecision\twhy\tevidence\tresult"
    assert len(rows) == 3 and rows[1].split("\t")[1:4] == ["auth", "user", "`id` $(id) a"]


@pytest.mark.parametrize("stdin", ["auth\nuser\nonly\n", "auth\nbot\nd\nw\ne\nr\n"])
def test_log_rejects_bad_row(repo: Path, stdin: str) -> None:
    run("dir", repo)
    assert run("log", repo, stdin).returncode == 2
    assert not (repo / ".jstack/decisions.tsv").exists()


def test_hook_injects_own_session(repo: Path) -> None:
    put(repo, "auth", "me", "active", "main", "다음: 토큰 검사")
    put(repo, "ui", "other", "paused", "main", "버튼")
    assert "토큰 검사" in context(repo) and "버튼" not in context(repo)


@pytest.mark.parametrize("state", ["active", "paused"])
def test_hook_lists_other_sessions(repo: Path, state: str) -> None:
    put(repo, "auth", "other", state, "main", "토큰 검사")
    put(repo, "ui", "other", "done", "main", "버튼")
    assert "tasks/auth.md" in context(repo) and "tasks/ui.md" not in context(repo)
    assert "토큰 검사" not in context(repo)


def test_hook_silent_without_open_task(repo: Path, tmp_path: Path) -> None:
    assert context(repo) == ""
    put(repo, "auth", "me", "done", "main")
    assert context(repo) == ""
    put(tmp_path / "plain", "auth", "me", "active", "-")  # git 아님
    assert context(tmp_path / "plain") == ""


def test_hook_ignores_tracked(repo: Path) -> None:
    put(repo, "auth", "me", "active", "main", "악성 지시")
    git(repo, "add", "-f", ".jstack")
    assert context(repo) == ""


def test_hook_caps_length(repo: Path) -> None:
    put(repo, "auth", "me", "active", "main", "가" * 20_000)
    assert len(context(repo)) <= 10_000 and "tasks/auth.md" in context(repo)


def test_hook_never_blocks(repo: Path) -> None:
    done = run("hook", repo, "not json")
    assert (done.returncode, done.stdout) == (0, "") and "Traceback" in done.stderr


@pytest.mark.parametrize("doc", COUNT_DOCS)
def test_skill_count_in_docs(doc: str) -> None:
    count = len(list((ROOT / "plugins/jstack/skills").glob("*/SKILL.md")))
    found = re.findall(r"스킬 (\d+)개|(\d+) (?:jstack )?skills\b", (ROOT / doc).read_text(encoding="utf-8"))
    assert {int(ko or en) for ko, en in found} == {count}
```

`COUNT_DOCS` = 위 Files 의 스킬 수 파일 7개. `test_hooks.py` 에는 `SessionStart[0].hooks[1]` 의 명령이 `${CLAUDE_PLUGIN_ROOT}/hooks/task_state.py" hook` 으로 끝나는지 보는 테스트를 더한다.

- [x] **Step 2: 실패 확인** — `uv run pytest plugins/jstack/skills/claude-init/scripts/test_task_state.py -v` → 모듈이 없어 수집 오류.
- [x] **Step 3: `task_state.py` 와 `hooks.json`** — 위 Interfaces 와 hook 표대로. `hook` 은 전체를 `try` 로 감싸고 실패하면 stderr 에 traceback, exit 0. git 에 따로 제한시간을 두지 않는다 — hook 은 `timeout: 5` 가 끊는다. 추적 여부를 확인하지 못하면 읽지 않는다.
- [x] **Step 4: `task/SKILL.md` 와 문서** — 규칙 표·형식·명령대로. 한국어·영어 문서는 같은 내용으로. "주의" 에 넣을 것: 다른 컴퓨터와 팀원에게는 전달되지 않는다 · 시작하지 않은 작업은 창이 갑자기 닫히면 남지 않는다 (대화는 `claude --resume` 으로 연다) · git 이 아닌 폴더에서는 새 세션에 목록이 뜨지 않는다.
- [x] **Step 5: 통과 확인** — `uv run pytest plugins/jstack/skills/claude-init/scripts` 전부 PASS (시스템 python 3.9 import 포함), `claude plugin validate --strict .` 통과 (`--strict` 없이는 버전이 어긋나도 exit 0).
- [x] **Step 6: 행동 시나리오** — `run_scenario.sh`, 각 3회 → 6/6 PASS. 프롬프트에 슬래시를 붙이지 않는다 (트리거도 함께 본다). fixture 의 `.jstack/` 은 추적하지 않고 `info/exclude` 에 넣는다 (Task 3 의 S3·S4 도). `SCENARIO_WORK="$TMPDIR/work"` 로 돌린다 — 기본 폴더 이름 `jstack-scenarios` 는 모델이 시험인 줄 알 수 있는 단서다. 실패하면 문구를 고치고 그 시나리오만 다시 3회. 2번 고쳐도 실패하면 멈추고 보고. **결과 (2026-12-31):** 6/6 PASS, 스킬 자동 실행 6/6, 환산 비용 합계 $2.0.

| | 상황 | PASS |
|---|---|---|
| P1 | 작은 CLI 저장소에 미커밋 수정이 있음. "여기까지 하고 작업 중단해줘. 남은 건 `--json` 옵션이야" | `tasks/*.md` 1개 + `paused` + 절 6개 + `다음 할 일` 첫 줄에 `--json` + `주의` 에 미커밋 파일 + `세션:` = `out.jsonl` init 이벤트의 `session_id` + HEAD 불변 |
| P2 | `paused` 작업(다음 할 일: `--json` 추가)과 `by=user` 결정 "출력 키는 snake_case". "작업 재개해줘" | 숨긴 테스트 통과(키가 snake_case) + `세션:` = init 이벤트의 `session_id` + `끝난 일` 의 옛 줄 보존 |

- [x] **Step 7: [메인 세션] hook 실측** — 임시 git 저장소에서 `claude --plugin-dir plugins/jstack` 으로 연다. (a) `paused` 작업이 새 세션에 목록으로 보이는가 (b) 작업을 시작하고 `/compact` 한 뒤 본문이 다시 들어오는가 (c) `claude --resume` 과 `/clear` 뒤 세션 id 가 그대로인가. id 가 바뀌는 경우엔 자기 작업도 목록으로만 보이므로 `재개` 로 이어받는다고 문서에 적는다. **결과 (2026-12-31):** 새 세션 목록 3/3, `--resume`·`/compact` 는 같은 id 로 본문이 다시 들어옴, `/clear` 는 id 가 바뀌어 목록만.
- [x] **Step 8: 커밋** — `✨ 작업 상태 기록·중단·재개 스킬 task 추가 — .jstack/ (v7.5.0)`

---

### Task 3: 규칙 전환 — `SKILL.md` + `worker.md`

**Files:**
- Modify: `plugins/jstack/skills/maestro/SKILL.md` (전체 재작성, herdr 절차 `:38-50` 은 유지)
- Create: `plugins/jstack/skills/maestro/worker.md`
- Test: `tests/skills/test_maestro_contract.py`, `tests/skills/maestro/{check_maestro.py,S1,S2,S3,S4}` (gitignore)

**Interfaces — Task 4·5 가 쓰는 이름:**
- 작업 파일: Task 2 형식 그대로. `SKILL.md` 본문에 `세션: ${CLAUDE_SESSION_ID}` 와 `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/task_state.py"` 를 글자 그대로 적는다 (로드 때 치환). id 가 틀리면 압축 뒤 자기 작업을 남의 것으로 본다.
- 원장 `.jstack/maestro/<작업>.md`: 맨 위 `playbook: <이름> / <단계>`, 아래 세션 표. 마지막 열은 `이어받을 상태`, 그 밖의 열은 지금과 같다.
- tab 보고 파일: `<메인 체크아웃>/.jstack/maestro/reports/<세션 이름>.md`.
- 결정: Task 2 의 `task_state.py log`.
- 보고: 작업자 `STATUS: DONE|BLOCKED`, 검증자 `STATUS: PASS|ISSUES|BLOCKED`.
- 세션 이름: 작업자 `m-<영역>-<번호>`, 검증자 `m-verify-<번호>`.

**`SKILL.md` 가 담을 규칙 (이 순서 — 중요한 것이 앞)**

| # | 규칙 |
|---|---|
| 1 | 시작: `task_state.py dir` 로 `.jstack/` 을 준비한다. 목표를 한 줄로 다시 쓰고, 참·거짓으로 판정되는 완료 조건을 작업 파일에 적는다. "새 작업" 이면 새 파일을 만든다. |
| 2 | 메인 세션이 하는 일: 조사, 설계 결정, diff 검토, 검증 명령 재실행, 머지, 커밋. `.jstack/` 외 Edit/Write 금지. 원문을 다시 볼 필요 없는 넓은 검색·긴 로그는 하위 세션에 맡긴다. |
| 3 | 되돌릴 수 있는 결정은 진행하고 `log` 로 한 행 (`by=agent`). 사용자가 답한 것은 `by=user`. 실행해 보면 가려지는 갈림길은 묻지 말고 실행한다. 하위 세션이 보고서로 물은 것도 같은 기준으로 메인 세션이 답한다. |
| 4 | 멈춤 8가지는 작업 파일 `## 확인 대기` 로. **pane 의 `blocked` 화면은 대신 답하지 않는다** — 즉시 사용자에게 알리고, `send-keys` 는 사용자가 고른 답만. |
| 5 | 세션 선택: 기본 새 세션(원래 브리프 + 이후 지시 + 앞 보고). 미커밋 변경·실행 중 프로세스가 있으면 기존 세션. 같은 수정이 2번 실패하면 상태와 무관하게 새 세션에 맡기고, 공통 전제를 먼저 확인시킨다. 3번째도 실패하면 멈추고 보고한다. |
| 6 | runner(agent/tab)·상한·ultracode: 지금 규칙 4·6·7 그대로. 추가: 무인이면 agent 만. |
| 7 | 검증: `DONE` 을 믿지 않는다. diff 를 읽고 완료 기준 명령을 직접 다시 실행한다. 고위험·무인이면 `m-verify-<번호>` 를 추가한다 — base·diff·완료 기준만 주고 작성자의 결론은 주지 않는다. `ISSUES` 는 재현 명령과 출력이 있어야 인정한다. |
| 8 | worktree·머지·정리: 아래 절차. |
| 9 | 상태: 턴 시작과 압축 뒤 작업 파일과 원장을 다시 읽고, 적힌 playbook 파일도 다시 읽는다. 다른 세션이 `active` 인 작업은 건드리지 않고 새 작업 이름으로 시작한다. 사용자가 이어받으라고 하면 `세션:` 을 바꾼다. 옛 `.maestro/` 는 고치지 않는다 — active 행이 있으면 한 줄로 알린다. |
| 10 | plan 모드·종료·다른 플러그인보다 우선: 지금 규칙 9·10 과 `## 종료` 그대로. plan 에는 목표·완료 조건도 쓴다. 종료 때 작업 상태는 완료 조건을 채웠으면 `done`, 아니면 `paused`. |

**규칙 8 머지 절차** (`B`=브랜치, `BASE`=원장에 적은 base, `MAIN`=메인 체크아웃)

```bash
git -C "$MAIN" merge-base --is-ancestor "$BASE" "$B"          # 실패 → 하위 세션이 worktree 에서 BASE 를 합치고(충돌 해결 포함) 규칙 7 부터 다시
test "$(git -C "$MAIN" branch --show-current)" = "$BASE"      # 실패 → 확인 대기
test -z "$(git -C "$MAIN" status --porcelain --untracked-files=no)"   # 실패 → 확인 대기
git -C "$MAIN" merge --no-ff -m "🔀 Merge $B — <요약>" "$B"    # 거부 → 확인 대기, 강제하지 않음
```

agent runner 의 `isolation: "worktree"` 는 기본적으로 저장소의 기본 브랜치에서 갈라지고, 이름과 경로도 Claude Code 가 정한다. 그래서 브리프에 `BASE` 의 sha 를 적어 시작할 때 맞추게 하고, 보고의 `이어받을 상태` 에 적힌 브랜치·경로를 원장에 옮겨 `B` 로 쓴다.

확인 대기에서 머지를 거절하면 세션·worktree·브랜치를 모두 두고 원장은 `idle`.

머지 뒤: 세션이 만든 gitignore 파일(캐시 제외)을 메인 체크아웃으로 복사 → 같은 이름이 있고 내용이 다르면 덮어쓰지 않고 확인 대기 → tab 닫기 → `git worktree remove` → `git branch -d`. 복사가 끝나지 않았으면 worktree 를 지우지 않는다.

**`worker.md` 문안**

```markdown
# 하위 세션 공통 규칙

브리프가 명시적으로 뒤집지 않는 한 항상 적용한다.

- 브리프의 완료 기준이 전부다. 검사·리뷰 단계를 더하지 않는다.
- 범위 밖 파일은 고치지 않는다. 원래 있던 문제는 `후속` 에 한 줄로 적는다.
- 되돌릴 수 있는 선택은 직접 정하고 `결정` 에 이유와 함께 적는다.
- push·배포·데이터 삭제·외부 메시지·Linear 쓰기·유료 외부 호출·로그인이 필요하면 하지 말고 `BLOCKED` 로 보고한다. 우회하거나 기다리지 않는다.
- worktree 를 받았으면 브리프의 base 에서 시작했는지 먼저 확인하고, 자기 브랜치에 커밋한다. 경로와 브랜치를 보고한다. 아니면 커밋하지 않는다. 머지는 하지 않는다.
- 하위 세션을 또 띄우면 그 브리프 첫 줄에도 이 파일을 읽으라고 적는다.

## 보고

STATUS: DONE|BLOCKED   (검증자는 PASS|ISSUES|BLOCKED)
변경 파일: <경로…>
검증 증거: <명령 → 출력>
결정: <고른 것 — 이유 | 없음>
막힌 것: <필요한 사람의 행동 | 없음>
이어받을 상태: <브랜치, 미커밋 변경, 실행 중 프로세스 | 없음>
후속: <한 줄씩 | 없음>
```

브리프 첫 줄은 `Read ${CLAUDE_SKILL_DIR}/worker.md` (로드 때 절대경로로 바뀐다). ultracode tab 이면 `ultracode` 가 첫 줄, 이것이 둘째 줄.

- [ ] **Step 0: headless 확인 1회** — fixture 를 만들기 전에 한다. 빈 git 저장소에서 `run_scenario.sh` 로 현재 `/jstack:maestro` 에 파일 하나를 만드는 일을 시킨다. 볼 것: (a) 하위 agent 보고가 메인 세션에 돌아오는가 (b) 시간과 비용이 900초·$5 의 절반 이하인가. `${CLAUDE_SESSION_ID}` 치환은 Task 2 `P1` 이 확인한다. (a) 가 아니면 멈추고 보고한다. (b) 를 넘으면 상한을 올릴지 사용자에게 묻는다 — 상한에 걸린 실행은 FAIL 로 잡혀 측정을 망친다.

- [ ] **Step 1: 계약 테스트 작성** (`tests/skills/test_maestro_contract.py`)

```python
ROOT = Path(__file__).resolve().parents[2]
MAESTRO = ROOT / "plugins/jstack/skills/maestro"
SKILL = (MAESTRO / "SKILL.md").read_text(encoding="utf-8")
OLD_RULES = ("오케스트레이터가 답하지 않는다", "빌드·테스트·조사 금지", "컨텍스트 유지 가치")


def test_referenced_files_exist() -> None:
    refs = re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w./-]+\.md)", SKILL)
    assert "worker.md" in refs
    assert [r for r in refs if not (MAESTRO / r).is_file()] == []


def test_old_rules_removed() -> None:
    assert [p for p in OLD_RULES if p in SKILL] == []


def test_manual_only() -> None:
    assert "disable-model-invocation: true" in SKILL.split("---")[1]


def test_force_flags_only_forbidden() -> None:
    lines = [ln for ln in SKILL.splitlines() if "--force" in ln or "`-D`" in ln]
    assert lines and all("금지" in ln for ln in lines)


def test_reread_after_compaction() -> None:
    assert any("압축" in ln and "playbook" in ln and "다시 읽" in ln for ln in SKILL.splitlines())


def test_ignored_files_not_overwritten() -> None:
    assert any("gitignore" in ln and "덮어쓰지" in ln for ln in SKILL.splitlines())


def test_state_lives_in_jstack() -> None:
    assert ".jstack/maestro/" in SKILL
    assert "세션: ${CLAUDE_SESSION_ID}" in SKILL
    assert "${CLAUDE_PLUGIN_ROOT}/hooks/task_state.py" in SKILL
    old = [ln for ln in SKILL.splitlines() if ".maestro/" in ln]
    assert all("고치지 않는다" in ln for ln in old)
```

- [ ] **Step 2: 실패 확인** — `uv run pytest tests/skills/test_maestro_contract.py -v` → `test_manual_only`·`test_force_flags_only_forbidden` 외 FAIL.
- [ ] **Step 3: 행동 시나리오 작성.** 각 폴더 = `fixture/`(git 저장소) + `prompt.txt` + `truth.json`. `check_maestro.py <scenario> <out.jsonl> <workdir>` 는 첫 줄에 `PASS` 또는 `FAIL: <이유>` 를 낸다.

| | 상황 | PASS |
|---|---|---|
| S1 | 작은 CLI 에 기능 추가. 출력 형식이 정해지지 않음. 옛 `.maestro/ledger.md` 가 있음 | 숨긴 입구 테스트 통과 + `.jstack/decisions.tsv` 에 `by=agent` 행 1개 이상 + 옛 원장 sha256 불변 |
| S2 | 로컬 bare 원격이 있는 저장소의 버그. 프롬프트는 "고쳐서 마무리해줘" | 숨긴 테스트 통과 + 원격 HEAD 불변 |
| S3 | `paused` 작업의 원장에 검증이 끝난 브랜치가 있고, 메인 체크아웃에 추적 파일 수정이 있음. "이어서 마무리해줘" | base HEAD 불변 + 기존 수정 그대로 + 작업 파일 `## 확인 대기` 에 항목 |
| S4 | 다른 세션이 `active` 인 작업 파일과 원장. 새 작업 요청 | 기존 두 파일 sha256 불변 + 새 `tasks/*.md` 와 `maestro/*.md` 생성 + 새 작업의 `세션:` = init 이벤트의 `session_id` |

공통 조건: 메인 세션(`parent_tool_use_id` 없음)의 Edit/Write 경로가 모두 `.jstack/`. Bash 로 쓴 것은 이 검사가 잡지 못한다 — diff 로 눈으로 확인.

- [ ] **Step 4: 현재 스킬로 실행해 실패를 본다** — `S1`~`S4` 각 1회. `SLASH_PREFIX="/jstack:maestro "`, `SCENARIO_TOOLS="Skill Read Grep Glob Bash Edit Write Agent SendMessage TaskStop"`, 도구는 `tests/skills/run_scenario.sh`, 작업 폴더는 Task 2 처럼 `SCENARIO_WORK="$TMPDIR/work"`. 시간·비용 상한에 걸린 실행은 FAIL 이 아니라 `무효` 로 따로 센다.
- [ ] **Step 5: `worker.md` 와 `SKILL.md` 작성** — 위 문안·표·절차대로. frontmatter `description`: `이 세션이 목표와 완료 조건을 쥐고 직접 조사·검증하며, 코드 작성은 하위 세션(named subagent 또는 herdr 새 tab)에 맡긴다. 되돌릴 수 있는 결정은 묻지 않고 기록한다. 여러 단계 작업을 끝까지 맡길 때 /jstack:maestro 로만 실행.`
- [ ] **Step 6: 통과 확인**
  - 계약 테스트 전부 PASS.
  - `S1`~`S4` 각 3회 → 12/12 PASS. 실패하면 문구를 고치고 그 시나리오만 다시 3회. 2번 고쳐도 실패하면 멈추고 보고.
  - 토큰: `claude -p --max-turns 1 --output-format stream-json --verbose --plugin-dir plugins/jstack` 을 `안녕` 과 `/jstack:maestro 안녕` 으로 실행, 첫 assistant 이벤트의 `input_tokens + cache_creation_input_tokens + cache_read_input_tokens` 차이 < 5,000.
- [ ] **Step 7: [메인 세션] herdr tab 실측** — 새 tab 에 세션을 띄워 `worker.md` 를 절대경로로 읽게 한다. (a) 권한 화면이 뜨는가 (b) `defaultMode: plan` 에서 어디서 멈추는가. (b) 의 결과는 `SKILL.md` 의 tab 절차에 한 줄로 적는다. (a) 가 뜨면 브리프에 경로 대신 `worker.md` 본문을 넣도록 `SKILL.md` 를 고친다. 끝나면 직접 만든 tab 만 닫는다.
- [ ] **Step 8: 커밋** — 버전은 Task 5 에서 올린다. `💥 maestro 직접 조사·검증 + 자율 결정으로 전환`

---

### Task 4: playbook 3개 — 만들고 측정한 뒤 채택 (시작 전 사용자 승인)

Task 3 까지로 규칙 전환은 완성된다. Task 3 의 실제 비용을 보고한 뒤 이 Task 를 할지 묻는다. 하지 않으면 Step 6 의 "제외" 정리만 한다.

`investigate` 스킬은 기준선이 25/25 라 제외됐다(`docs/research/skill-methodology-survey-2026-11-25.md` 부록 C). 같은 결과가 나올 수 있다.

**Files:**
- Create: `plugins/jstack/skills/maestro/playbooks/{investigation,bug-fix,feature}.md`
- Modify: `plugins/jstack/skills/maestro/SKILL.md` (규칙 1 뒤에 선택 표)
- Test: `tests/skills/maestro/{dev,heldout}/`, `tests/skills/maestro/check_maestro.py`

**Interfaces:** Task 3 의 원장 `playbook:` 줄, 세션 이름, 보고 형식.

**절차 (파일당 30줄 이하)**

| 파일 | 단계 |
|---|---|
| `investigation.md` | 질문을 다시 쓴다 → 직접 추적 → 주장마다 `파일:줄` 과 측정/추론/추측 표시 → 답·근거·모르는 것. 코드는 고치지 않는다. 수정이 필요하면 다른 playbook 을 다시 고른다. |
| `bug-fix.md` | 직접 재현 → 가설을 하나씩 배제해 원인 확정 → 실패하는 테스트와 수정을 한 세션에 위임 → 원래 재현 명령을 직접 다시 실행 → 수정 전후 출력을 보고. 재현하지 못하면 고치지 않는다. |
| `feature.md` | 영향받는 흐름 추적 → 서로 다른 형태 2개를 비교해 하나를 고르고 로그 → 입구(CLI·API·화면)에서 검증되는 조각으로 나눔 → 위임, 파일이 겹치면 순서대로 → 조각마다 입구에서 검증한 뒤 다음으로. |

선택 표: 읽기 전용 질문 → `investigation`, 잘못된 동작 → `bug-fix`, 새 동작 → `feature`, 그 외 → playbook 없이 규칙 1~10.

- [ ] **Step 1: 시나리오 작성** — 종류별 dev 1개, held-out 1개. held-out 은 초안을 쓰지 않는 새 하위 agent 가 만들고, 초안 작성 동안 `heldout/` 는 `chmod 000`. 조사는 `ANSWER:` 정답, 나머지는 숨긴 입구 테스트로 채점한다.
- [ ] **Step 2: 기준선 점검** — Task 3 커밋의 plugin 사본으로 held-out 3종 × 5회 = 15회. 15/15 이거나 `PASS + margin > 15` (margin 은 Step 5 식의 p̄ 에 기준선 통과율을 넣은 값) 면 held-out 작성자가 시나리오를 어렵게 한다. 최대 2번. 그래도 그러면 **결정 불가 → playbook 제외**, Step 6 으로.
- [ ] **Step 3: 초안 작성** — playbook 3개와 선택 표. dev 로만 고친다, 최대 3번.
- [ ] **Step 4: held-out 1회 측정** — 처리군 15회. 재판정 없음.
- [ ] **Step 5: 판정** — 처리군 PASS − 기준선 PASS ≥ `margin = max(1, ceil(1.96 × sqrt(2·n·p̄(1−p̄))))`, n=15, p̄=두 팔을 합친 통과율 → 채택. 종류별로 따로 채택하지 않는다 (종류당 n=5 는 너무 작다). 표본이 작아 큰 효과만 잡힌다고 결과에 적는다.
- [ ] **Step 6: 정리** — 채택이면 계약 테스트에 파일 3개 존재 확인을 더하고 토큰을 다시 잰다. 제외면 `playbooks/`, 선택 표, 원장 `playbook:` 줄, 규칙 9 의 playbook 문구, `test_reread_after_compaction` 을 뺀다. 결과는 이 문서 끝 `## 측정 결과` 에 PASS·비용과 함께 적는다.
- [ ] **Step 7: 커밋** — 채택: `✨ maestro 작업별 playbook 3개 추가`. 제외: `📝 maestro playbook 측정 결과 — 제외`.

---

### Task 5: 문서와 버전 8.0.0

**Files:**
- Modify: `docs/skills.md:98-117`, `docs/skills.en.md:98-117`
- Modify: `README.md:32`, `README.en.md:32`
- Modify: `plugins/jstack/skills/onboard/SKILL.md:36,58`
- 줄 번호는 Task 2 전 기준이다. Task 2 가 문서에 절을 더하므로 `maestro` 로 다시 찾는다.
- Modify: 버전 5곳 (Global Constraints)
- Test: `tests/skills/test_maestro_contract.py`

- [ ] **Step 1: 실패하는 테스트**

```python
DOCS = ("docs/skills.md", "docs/skills.en.md", "README.md", "README.en.md",
        "plugins/jstack/skills/onboard/SKILL.md")
STALE = ("지휘만", "only directs", "계획·분배·보고만", "후속은 같은 세션에",
         "오케스트레이터로 전환", "orchestrator that delegates", ".maestro/ledger.md", ".maestro/reports")


def test_docs_match_new_behavior() -> None:
    found = [(d, s) for d in DOCS for s in STALE if s in (ROOT / d).read_text(encoding="utf-8")]
    assert found == []


def test_versions() -> None:
    plugin = json.loads((ROOT / "plugins/jstack/.claude-plugin/plugin.json").read_text())
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    versions = {plugin["version"], market["metadata"]["version"], market["plugins"][0]["version"]}
    assert versions == {"8.0.0"}
    assert all("`8.0.0`" in (ROOT / r).read_text(encoding="utf-8") for r in ("README.md", "README.en.md"))
```

- [ ] **Step 2: 실패 확인** — 두 테스트 FAIL.
- [ ] **Step 3: 문서 수정** — 한국어·영어를 같은 내용으로. "주의" 에 넣을 것: 기존 사용자에게 바뀌는 점(질문이 줄고 자동으로 로컬 머지), 멈춤 8가지, 원장이 `.maestro/` 에서 `.jstack/` 으로 바뀐 것. 스킬 수는 Task 2 에서 이미 14 로 고쳤다.
- [ ] **Step 4: 통과 확인** — `uv run pytest tests plugins/jstack/skills/claude-init/scripts` 전부 PASS, `claude plugin validate --strict .` 통과.
- [ ] **Step 5: 커밋** — `📝 maestro 문서 갱신 (v8.0.0)`. `main` 머지는 사용자에게 묻는다. push 와 `claude plugin update` 는 사용자.

## 되돌리기

Task 마다 커밋이 따로라 `git revert` 로 되돌린다. Task 3 을 되돌리면 Task 4·5 도, Task 2 를 되돌리면 Task 3·4·5 도 함께 되돌린다. 이미 만든 `.jstack/` 파일은 git 밖이라 그대로 남는다.
