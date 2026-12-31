"""Step 2: 선택 플러그인이 쓰는 바이너리를 Homebrew core 에서 설치한다.

PLUGIN_BINARIES 중 PATH 에 없는 것
   ├─ brew 없음           → 안내만 (실패 아님 — browser-use 로 fallback)
   ├─ formula 출처 불일치 → 설치하지 않고 실패
   └─ 출처 일치           → brew install homebrew/core/<이름>
"""

from __future__ import annotations  # `X | None` 주석 — SKILL.md 가 시스템 python3(3.9)로도 실행

import json
import os
import shutil
import subprocess
import sys
import traceback

from preflight import missing_binaries

BREW_TIMEOUT_SEC = 600
BREW_TAP = "homebrew/core"
# 이름만 같은 다른 프로젝트를 설치하지 않도록 formula 의 소스 URL 을 대조한다.
FORMULA_SOURCES = {"obscura": "https://github.com/h4ckf0r0day/obscura/"}
# brew 가 다른 패키지를 갱신·정리하지 않게 한다.
BREW_ENV = {"HOMEBREW_NO_AUTO_UPDATE": "1", "HOMEBREW_NO_INSTALL_CLEANUP": "1"}


def _brew(brew: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [brew, *args],
        capture_output=True,
        text=True,
        timeout=BREW_TIMEOUT_SEC,
        env={**os.environ, **BREW_ENV},
    )


def _is_expected_project(brew: str, name: str) -> bool:
    """Homebrew core 의 formula 이고 소스가 FORMULA_SOURCES 저장소인지."""
    result = _brew(brew, "info", "--json=v2", "--formula", f"{BREW_TAP}/{name}")
    formula = json.loads(result.stdout)["formulae"][0]
    return formula["tap"] == BREW_TAP and formula["urls"]["stable"]["url"].startswith(
        FORMULA_SOURCES[name]
    )


def _guide(name: str, reason: str) -> None:
    print(
        f"[install_binaries] {name} 없음 ({reason}) — browser-use 로 fallback. "
        f"직접 설치: {FORMULA_SOURCES[name]}releases"
    )


def _install(brew: str, name: str) -> bool:
    try:
        if not _is_expected_project(brew, name):
            _guide(name, "Homebrew formula 출처 불일치")
            return False
        result = _brew(brew, "install", f"{BREW_TAP}/{name}")
    except (OSError, subprocess.TimeoutExpired, ValueError, LookupError, TypeError):
        traceback.print_exc()
        _guide(name, "brew 실행 실패")
        return False
    if result.returncode != 0 or shutil.which(name) is None:
        print(f"[install_binaries] 실패: {result.stderr.strip()}", file=sys.stderr)
        _guide(name, "brew install 실패")
        return False
    print(f"[install_binaries] 완료: brew install {BREW_TAP}/{name}")
    return True


def install_binaries(plugins: list[str]) -> int:
    """고른 플러그인의 빠진 바이너리만 설치하고 실패 개수를 반환한다."""
    missing = missing_binaries(plugins)
    brew = shutil.which("brew")
    if brew is None:
        for name in missing:
            _guide(name, "Homebrew 없음")
        return 0
    return sum(not _install(brew, name) for name in missing)
