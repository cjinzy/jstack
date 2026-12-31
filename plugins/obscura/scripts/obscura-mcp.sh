#!/bin/bash
# Obscura MCP(stdio) 실행기.  사용: obscura-mcp.sh <폰트 폴더>
#   바이너리 없음 → stderr 안내 + 127 (Claude 는 mcp-servers.md 규칙대로 browser-use 사용)
#   macOS        → 한글 폰트만 담은 폴더를 --font-dir 로 전달
# stdout 은 MCP 프로토콜 전용 — 아무것도 출력하지 않는다.
# 사설망 허용·stealth·쿠키 저장 옵션은 의도적으로 켜지 않는다.
set -euo pipefail

readonly EXIT_NOT_FOUND=127
# Obscura 는 시스템 폰트를 읽지 않아 한글이 □ 로 나온다. 시스템 폴더 전체(약 560MB) 대신
# 이 파일(55MB)만 복사한다. 링크는 Obscura 0.3.0 이 무시한다 (실측).
readonly KO_FONT="/System/Library/Fonts/AppleSDGothicNeo.ttc"

if ! command -v obscura >/dev/null; then
  echo "obscura 바이너리 없음 → 'jin init' 재실행 또는 'brew install obscura'. 그동안 browser-use 사용." >&2
  exit "$EXIT_NOT_FOUND"
fi

args=(mcp)
# ponytail: macOS 만 실측. Linux 는 한글이 필요해지면 배포판 폰트 경로 추가.
if [[ -f "$KO_FONT" && -n "${1:-}" ]]; then
  font="$1/${KO_FONT##*/}"
  if [[ ! -f "$font" || "$KO_FONT" -nt "$font" ]]; then
    # 임시 폴더에 복사 후 mv — 여러 세션이 동시에 떠도 반쪽 파일을 읽지 않는다. 실패하면 폰트 없이 실행.
    { mkdir -p "$1" && tmp="$(mktemp -d "$1.XXXXXX")" && cp "$KO_FONT" "$tmp/" \
      && mv -f "$tmp/${KO_FONT##*/}" "$font"; } >&2 || echo "한글 폰트 복사 실패 — 한글이 □ 로 보일 수 있음" >&2
    [[ -z "${tmp:-}" ]] || rm -rf "$tmp"
  fi
  [[ ! -f "$font" ]] || args+=(--font-dir "$1")
fi
exec obscura "${args[@]}"
