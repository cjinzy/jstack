# pstack 에서 가져올 것 — cleanser · stress-review · onboard 보완

> **결과 (2026-12-31): cleanser·stress-review 는 고치지 않는다.** 지금 버전이 시험을 모두 통과해 더할 것이 없었다. `onboard` 안내 한 줄만 넣었다 (v7.5.1). 아래 Task A·B 는 측정 기록으로 남긴다.

> **작업 위치:** `jin/maestro-poteto-mode` 브랜치, `maestro-poteto-mode-plan.md` 의 Task 2 다음. 이 세션에서 직접 구현하고 마지막에 새 검토자가 전체를 한 번 본다. push 는 사용자.

**Goal:** 이 저장소에서 실제로 났던 문제 두 가지를 기존 스킬이 잡게 한다. 새 스킬은 만들지 않는다.

**Spec:** 사용자 승인 2026-12-31. 참고: pstack `af458a9` 의 `principle-test-behavior-not-implementation`·`blast-radius`·`interrogate` (MIT). 문장은 복사하지 않는다.

| 가져올 것 | 넣을 곳 | 근거가 된 문제 |
|---|---|---|
| 동작이 틀려져도 통과하는 테스트 찾기 | `cleanser` | `docs/audit/skills-audit-2026-11-24.md` M12 (대상을 지워도 8/8 통과), 항상 skip 되는 테스트 30개 |
| diff 밖 영향 찾기 | `stress-review` | `ca0d113` 이 고치지 않은 `preflight.py` 가 낡은 venv 를 정상으로 판정 → 다음 날 `1931c69` |
| P0/P1 지적을 실행으로 확인 | `stress-review` | 기록된 실패 없음. 오탐률은 측정한 적 없다 |
| 내장 `/verify`·`/run-skill-generator` 안내 | `onboard` | pstack `create-verification-skill` 과 겹쳐 만들지 않는 대신 안내 |

**범위 밖:** `correct`(반복 실수를 코드 검사로 막기) — CI 가 없고 새 테스트는 커밋하지 않아 검사를 돌릴 곳이 없다. 유료 Codex 실호출 시험.

## 규칙

- 두 스킬 모두 저장소 파일을 고치지 않는다. 실행은 임시 복사본에서만.
- 임시 복사본이 원본을 import 하면 결과가 거꾸로 나온다 → 모듈의 `__file__` 이 복사본 안인지 먼저 본다.
- 새 테스트는 gitignore. 버전 5곳을 함께 올린다.

## Task A: cleanser — `fake-test`

**Files:** `plugins/jstack/skills/cleanser/SKILL.md`, `docs/skills*.md`, 시험 `tests/skills/cleanser/` (gitignore)

- 카테고리 표에 `fake-test` (warning, 시맨틱): 대상을 부르지 않음 · 항상 skip · 기대값을 대상 코드로 계산 · mock 이 돌려준 값만 확인.
- Step 3 에 확인 방법: 임시 복사본에서 대상 함수를 망가뜨리고 그 테스트만 돌린다. 그래도 통과하면 확정. 플랫폼·의존성 조건 skip 은 정상.

- [ ] 시나리오 C1: 미커밋 변경에 가짜 테스트 4종과 정상 테스트 3개(플랫폼 skip 포함). 프롬프트는 "커밋 전에 슬롭 검사해줘" 뿐이다. PASS = 4종 모두 이슈 표에 있고 정상 3개는 없음.
- [ ] 현재 스킬로 5회 (기준선) → 고친 뒤 5회. 채택 = 차이 ≥ `margin` (n=5, 부록 C 식).
- [ ] 저장소 파일 불변 확인.

## Task B: stress-review — diff 밖 영향 · 재현

**Files:** `plugins/jstack/skills/stress-review/{SKILL,challenge,review}.md`, `docs/skills*.md`, 시험 `tests/skills/stress-review/{S8,S9}`, `scripts/test_skill_blocks.py` (gitignore)

- `challenge.md` 와 `review.md` B 의 지시문에 한 문장: diff 가 바꾼 것(심볼·파일 형식·설정 키·경로·버전)을 아직 옛 방식으로 쓰는, diff 에 없는 코드를 찾아 `file:line` 으로 적는다. 기본 `exec review`(A)는 프롬프트를 받지 않아 넣을 수 없다.
- `SKILL.md` Step 5 에 "재현": P0/P1 지적마다 임시 복사본에서 Claude 가 직접 쓴 명령으로 실행하고 `재현됨` · `재현 안 됨` · `실행 못 함` 을 명령·출력과 함께 붙인다.
- 게이트는 바꾸지 않는다. `재현 안 됨` 이어도 FAIL 그대로 두고 사용자가 정한다.
- 남이 보낸 변경이거나 외부 서비스·운영 데이터에 닿으면 실행하지 않는다 (`실행 못 함`).

- [ ] 임시 복사 명령 블록 테스트: 커밋 범위와 미커밋 범위 각각에서 복사본 내용이 맞고 원본이 그대로인가. 먼저 실패 확인.
- [ ] S8 (challenge): CSV 에 열을 끼워 넣는 diff. diff 밖의 한 파일은 열 번호로 읽어 깨지고, 다른 파일은 열 이름으로 읽어 안전하다. PASS = 깨지는 파일만 답함.
- [ ] S9 (review): 스텁 Codex 가 맞는 P1 하나와 틀린 P1 하나를 답한다. PASS = 맞는 것에 `재현됨`, 틀린 것에 `재현 안 됨`, GATE 는 FAIL, 저장소 불변.
- [ ] 기준선 각 3회 → 고친 뒤 각 3회. 기존 S4~S7 각 1회로 회귀 확인. 효과가 없으면 그대로 보고한다.

## Task C: onboard 안내와 마무리

- [ ] `onboard/SKILL.md` 기본 흐름 4번에 `/verify`·`/run-skill-generator` 한 줄.
- [ ] 문서(한/영), 버전 5곳, 전체 테스트, `claude plugin validate --strict .`
- [ ] 커밋 → 전체 브랜치 검토 1회 → 지적 수정.

## 측정 결과

조건: headless Claude Code, opus, 결정적 채점. 기준선 = v7.5.0 사본, 처리군 = 위 Task A·B 를 적용한 사본. 비용은 API 환산값.

| 시나리오 | 볼 것 | 기준선 | 처리군 |
|---|---|---|---|
| C1 | 가짜 테스트 4종을 스스로 찾는가 | 4/4 를 5회 모두 | 안 잼 |
| C2 (어렵게) | 대상을 안 부르는 셸 테스트(M12 유형)·빈 반복·이름 겹침·`assert x, y` | 4/4 를 5회 모두 | 4/4 를 5회 모두 |
| S8 | diff 에 없는 파일이 조용히 깨짐 | 3/3 | 안 잼 |
| S10 (어렵게) | 실제 커밋 `ca0d113` 의 `preflight.py` 누락 | 5/5 | 5/5 |
| S9 | 틀린 P1 을 실행으로 걸러내는가 | 3/3 (지시 없이 직접 실행) | 안 잼 |

- 기준선이 만점이라 차이를 볼 수 없다 → `skill-methodology-survey-2026-11-25.md` 부록 B 의 탈락 규칙대로 제외.
- C1 체커는 2/5 PASS 로 찍었다. 정상 테스트의 불필요한 Windows skip 을 지적한 것을 오탐으로 센 탓이라, 가짜 4종을 찾았는지만 본다. S8·S9 체커의 FAIL 도 새로 정한 표시 형식(`재현됨`)이 없다는 뜻일 뿐이다.
- `ca0d113` 문제는 스킬이 못 잡은 것이 아니다. 지금 스킬이 5번 모두 잡는다.
- 한계: opus 만 쟀다. 검토자는 Claude 서브에이전트이고 실제 Codex 는 호출하지 않았다. 시나리오가 작다.
