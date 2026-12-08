"""ArchiSteamFarm(ASF) IPC 로 라이브러리에 라이선스를 추가한다.

Steam Web API 는 조회 전용이라 '게임 받기'를 할 수 없다.
그래서 로그인 세션을 유지하는 ASF 의 `addlicense` 명령을 이용한다.
  - 기간 한정 무료(패키지): addlicense <bot> s/<subid>
  - 무료 앱:               addlicense <bot> a/<appid>
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import requests

from .steam_api import AppInfo

log = logging.getLogger(__name__)


@dataclass
class ClaimResult:
    appid: int
    success: bool
    message: str


class AsfClaimer:
    def __init__(self, ipc_url: str, password: str, bot_name: str, dry_run: bool = True):
        self.ipc_url = ipc_url
        self.bot_name = bot_name
        self.dry_run = dry_run
        self.session = requests.Session()
        if password:
            self.session.headers["Authentication"] = password

    @staticmethod
    def license_ids(info: AppInfo) -> list[str]:
        ids = [f"s/{sub}" for sub in info.packages]
        return ids or [f"a/{info.appid}"]

    def claim(self, info: AppInfo) -> ClaimResult:
        command = f"addlicense {self.bot_name} {','.join(self.license_ids(info))}"
        if self.dry_run:
            log.info("[DRY RUN] %s", command)
            return ClaimResult(info.appid, True, f"dry-run: {command}")

        try:
            resp = self.session.post(
                f"{self.ipc_url}/Api/Command", json={"Command": command}, timeout=60
            )
            resp.raise_for_status()
            body = resp.json()
        except (requests.RequestException, ValueError) as e:
            return ClaimResult(info.appid, False, f"ASF IPC 오류: {e}")

        result = body.get("Result") or body.get("Message") or ""
        ok = bool(body.get("Success")) and "Fail" not in result
        return ClaimResult(info.appid, ok, result.strip())
