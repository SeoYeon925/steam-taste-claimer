"""(선택) 디스코드 웹훅 알림."""
from __future__ import annotations

import logging

import requests

log = logging.getLogger(__name__)


def discord(webhook_url: str, lines: list[str]) -> None:
    if not webhook_url or not lines:
        return
    content = "\n".join(["**Steam 무료 게임 알림**", *lines])[:1900]
    try:
        requests.post(webhook_url, json={"content": content}, timeout=15).raise_for_status()
    except requests.RequestException as e:
        log.warning("디스코드 알림 실패: %s", e)
