"""현재 진행 중인 Steam 무료 배포(100% 할인) 게임 찾기.

두 소스를 합쳐서 appid 집합으로 돌려준다.
1. Steam 스토어 검색 (가격: 무료 + 특가)
2. GamerPower API (무료 배포 모아보기, 키 불필요)
"""
from __future__ import annotations

import logging
import re

import requests

from .steam_api import USER_AGENT

log = logging.getLogger(__name__)

STORE_SEARCH = "https://store.steampowered.com/search/results/"
GAMERPOWER = "https://www.gamerpower.com/api/giveaways"

_APPID_RE = re.compile(r"/apps?/(\d+)")


def _session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


def from_steam_store(session: requests.Session | None = None) -> set[int]:
    """스토어 검색에서 '무료 + 특가' = 기간 한정 무료 게임."""
    s = session or _session()
    resp = s.get(
        STORE_SEARCH,
        params={"maxprice": "free", "specials": 1, "category1": 998, "json": 1, "cc": "us"},
        timeout=20,
    )
    resp.raise_for_status()
    appids: set[int] = set()
    for item in resp.json().get("items", []):
        m = _APPID_RE.search(item.get("logo", ""))
        if m:
            appids.add(int(m.group(1)))
    return appids


def from_gamerpower(session: requests.Session | None = None) -> set[int]:
    """GamerPower 의 Steam 게임 배포 목록. 스토어 링크로 리다이렉트되는 URL에서 appid 추출."""
    s = session or _session()
    resp = s.get(GAMERPOWER, params={"platform": "steam", "type": "game"}, timeout=20)
    if resp.status_code == 201:  # 진행 중인 배포 없음
        return set()
    resp.raise_for_status()

    appids: set[int] = set()
    for g in resp.json():
        url = g.get("open_giveaway_url") or g.get("gamerpower_url", "")
        try:
            final = s.head(url, allow_redirects=True, timeout=20).url
        except requests.RequestException:
            continue
        if "store.steampowered.com" in final and (m := _APPID_RE.search(final)):
            appids.add(int(m.group(1)))
    return appids


def find_free_promotions() -> set[int]:
    s = _session()
    found: set[int] = set()
    for name, fn in (("steam_store", from_steam_store), ("gamerpower", from_gamerpower)):
        try:
            ids = fn(s)
            log.info("[%s] 무료 배포 %d개 발견", name, len(ids))
            found |= ids
        except (requests.RequestException, ValueError) as e:
            log.warning("[%s] 조회 실패: %s", name, e)
    return found
