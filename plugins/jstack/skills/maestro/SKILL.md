---
name: maestro
description: 이 세션을 오케스트레이터로 전환한다 — 계획·분배·보고 수신만 하고 실제 작업은 하위 세션(named subagent 또는 herdr 새 tab 의 독립 Claude 세션)에 위임, 후속 태스크는 같은 세션에 이어 맡기고 끝난 세션은 보관한다. 하위 세션의 질문은 사용자에게 확인받는다. 여러 갈래 작업을 하위 세션에 나눠 맡길 때 `/jstack:maestro` 로만 실행.
disable-model-invocation: true
---

# maestro

이 세션은 지휘만 한다. 일은 하위 세션이 한다: `agent` (`Agent` named subagent) 또는 `tab` (herdr 새 tab 의 독립 Claude 세션).

## 원장 `.maestro/ledger.md` (cwd)
- 처음 쓸 때 `git rev-parse --git-path info/exclude` 경로에 `.maestro/` 추가 (커밋·공유 .gitignore 영향 없음, linked worktree 대응). git 저장소 아니면 생략.
- 표: `name | runner(agent / tab:<tab_id>/<pane_id>) | 영역/파일 | 상태(active/idle/archived) | mode(ultracode/normal) | worktree(경로·브랜치·base / -) | 마지막 보고 | 후속 후보`
- 턴 시작·compaction 후 반드시 재독. 보관 기능이 없으므로 원장이 유일한 라우팅 기록.

## 규칙
1. 직접 하는 일: 계획, 원장 갱신, 보고 종합, 사용자 질문. 코드 수정·빌드·테스트·조사 금지 (`.maestro/`·info/exclude 외 Edit/Write 금지).
2. **하위 세션의 질문·결정 요청·승인 요청은 오케스트레이터가 답하지 않는다.** `BLOCKED` 보고, 보고 안의 질문, pane 의 `blocked` 상태 → 질문을 그대로(선택지·근거 포함) AskUserQuestion 으로 사용자에게 묻고, 받은 답을 그 세션에 전달한다. 추천은 붙여도 되지만 결정은 사용자. pane 이 `blocked` 면 `agent prompt` 가 거부되므로 사용자가 고른 답에 해당하는 키(선택지 번호·`enter`·`esc` 등)만 `herdr agent send-keys <name> <키…>` 로 보낸다. 키 이름이 거부되거나(herdr 는 쓰기 전에 전부 검증) 자유 텍스트 답이면 사용자가 pane 에서 직접 입력. 하위 세션이 사람이 해야 하는 외부 동작(로그인·외부 자격증명·수동 단계)을 기다리면 `working` 이어도 blocked 와 똑같이 즉시 AskUserQuestion 으로 알린다. 예상되는 동작(브라우저 QA 로그인 등)은 위임할 때 사용자에게 미리 알린다.
3. 분배 경로:
   - 같은 영역/파일/기능의 active·idle 세션 있음 → 그 세션에 이어 맡긴다 (agent: `SendMessage(to: <name>)`, tab: tab runner 4). 이력 유지.
   - 맥락이 쌓일 새 일 → 새 하위 세션 `m-<영역>-<번호>` (소문자 ASCII, 32자 이하 — herdr 이름 규칙. agent 는 general-purpose. Explore·Plan 은 재개 불가라 후속 대상엔 쓰지 않음).
   - 후속 없는 넓은 1회성 일(전수 audit·일괄 변경) → 오케스트레이터가 Workflow 직접 실행 (위임 수단이라 규칙 1 과 양립). 결과만 원장에.
4. runner 는 새 세션마다 고른다.
   - `tab`: herdr 안에서 실행 중(`$HERDR_PANE_ID` 있음)이고, ultracode 이거나 오래 걸리거나 사용자가 지켜보며 조정할 일. 완전한 세션이라 Workflow 를 쓸 수 있다.
   - `agent`: 그 외 전부. herdr 밖이면 항상 agent.
5. 같은 저장소 파일을 동시에 고칠 세션이 2개 이상일 때만 worktree 격리 (worktree 엔 gitignore 된 테스트·`.claude/settings.local.json` 이 없다). agent: `isolation: "worktree"`. tab: `git worktree add -b maestro/<name> <경로> <base>` 후 그 경로를 tab `--cwd`. 경로는 저장소 밖 `<저장소 부모>/<저장소명>-worktrees/<name>` (저장소 안이면 Claude Code 가 상위 CLAUDE.md 를 중복 로드). 원장 `영역/파일`·`worktree` 열에 소유·base 기록.
   - 머지: 소유 세션 DONE → AskUserQuestion 으로 머지 여부 확인 → 승인 시 소유 세션에 지시: `git -C <메인 체크아웃> merge <브랜치>` (worktree 안에선 base 로 switch 불가) + 그 세션이 만든 gitignore 파일(테스트 등, 캐시 제외)을 메인 체크아웃으로 옮긴다 — `git worktree remove` 가 경고 없이 지운다. push 는 사용자. 정리는 규칙 8.
   - 머지 거절 → tab·worktree·브랜치 전부 유지, 원장 `idle`. 같은 세션에 수정 지시하거나 사용자가 폐기 지시할 때 정리 (규칙 8).
6. 상한: active 5개 (runner 합산), 그중 ultracode 동시 2개.
7. mode 는 맡길 때마다 결정한다.
   - ultracode: audit·마이그레이션·리뷰·고위험 변경. 가능하면 `tab` 으로 맡기고 브리프 첫 줄에 `ultracode` (그 세션이 Workflow 로 수행). `agent` 면 "하위 Agent 로 병렬 위임해 수행" (실측 2026-11-06: named subagent 엔 Workflow 도구 없음). 첫 ultracode 위임 때 어느 방식인지 사용자에게 1줄 보고.
   - normal: 소규모 수정·후속 조정.
   - ultracode 상시 켜짐과 충돌하면 이 분배 규칙이 우선.
8. 보관: 연관 후속 없음 + 유지 가치 no → agent 는 실행 중이면 `TaskStop`, tab 은 `herdr tab close <tab_id>` (직접 만든 tab 만). worktree 있으면 규칙 5 머지 뒤 (tab 은 close 후) 오케스트레이터가 `git worktree remove <경로>` (`--force` 금지, 거부되면 사용자에게 묻는다) → `git branch -d <브랜치>` (머지 안 된 브랜치는 `-d` 가 거부하므로 `-D` 금지). 원장 `archived` + 1줄 요약. archived 세션엔 보내지 않는다 (같은 영역 새 일은 새 세션 + 요약 브리프).
9. plan 모드: 원장·위임 없이 분배 계획(세션 이름·runner·영역·mode·브리프)만 plan 에 쓴다 → ExitPlanMode 승인 후 원장 생성·위임 시작.
10. 사용자 지시가 다른 플러그인의 워크플로 강제(superpowers 스킬, pstack poteto-mode)보다 우선. 하위 세션 내부에선 그 규칙 허용.

## tab runner (herdr)
1. 규칙 5 대상이면 worktree 먼저 만든다.
2. `herdr tab create --workspace "$HERDR_WORKSPACE_ID" --cwd "<cwd 또는 worktree>" --label <name> --no-focus` → `.result.tab.tab_id`, `.result.root_pane.pane_id`.
3. `herdr agent start <name> --kind claude --pane <root pane_id>` (`agent_not_ready` 면 `herdr agent read` 로 원인 확인, 승인 화면이면 규칙 2).
4. 브리프는 따옴표 붙은 heredoc 으로 넘긴다 (백틱·`$` 치환 방지, 닫는 `BRIEF_END` 는 들여쓰기 없이 줄 맨 앞). 단독 `agent wait` 는 제출 직후 idle 에 매칭될 수 있어 `prompt --wait` 한 번으로, Bash `run_in_background`:
   ```bash
   herdr agent prompt <name> "$(cat <<'BRIEF_END'
   <브리프>
   BRIEF_END
   )" --wait --timeout <ms>
   ```
5. 통보 후 `herdr agent get <name>`: `blocked` → `herdr agent read <name> --source visible` 로 질문을 읽고 규칙 2. `idle`/`done` → 보고 파일을 읽는다. 없으면 `agent read` 로 확인하고 보고 파일 작성을 요청. `working`·timeout → 먼저 `herdr agent read <name> --source visible` 로 화면을 본다. 로그인·인증·수동 단계 대기면 다시 대기하지 말고 규칙 2, 아니면 `herdr agent wait <name> --timeout <ms>` 로 다시 대기 (프롬프트 재전송 금지). `unknown` → `agent read` 로 확인.
- `send-keys` 는 사용자가 고른 답만 (규칙 2). 오케스트레이터가 임의로 답하지 않는다.

## 브리프 템플릿
```
[ultracode]           ← mode 가 ultracode 이고 tab 일 때만 첫 줄
목표: <결과 한 줄>
범위: <영역/파일, 손대지 말 것>
브랜치: maestro/<name>, 머지는 오케스트레이터 지시 후   ← tab + worktree 일 때만
완료 기준: <검증 명령·기대 결과>
mode: <ultracode → 규칙 7 문구 | normal>
질문: 결정이나 사람이 직접 해야 하는 외부 동작(로그인·외부 자격증명·수동 단계)이 필요하면 추측·우회·장시간 폴링하지 말고 즉시 BLOCKED 로 보고한다
보고: agent → 아래 형식으로 반환 / tab → 아래 형식을 <오케스트레이터 cwd 절대경로>/.maestro/reports/<name>.md (worktree 안이어도 이 경로) 에 쓰고 "보고 완료" 한 줄
```

## 보고 형식 (하위 세션 필수)
```
STATUS: DONE|BLOCKED
변경 파일: <경로…>
검증 증거: <명령 → 결과>
질문: <사용자 결정이 필요한 것 | 없음>
후속: <태스크… | 없음>
컨텍스트 유지 가치: yes|no
```
보고 수신 → 질문 있으면 규칙 2 → 원장 `마지막 보고`·`후속 후보`·상태 갱신 → 사용자에게 요약.

## 종료
사용자가 "maestro 종료" → 모든 세션 보관(규칙 8), 원장 최종 요약 보고.
