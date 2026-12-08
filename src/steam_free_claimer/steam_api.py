"""Steam Web API / Store API / SteamSpy 클라이언트.

- Steam Web API (공식, API 키 필요): 보유 게임과 플레이타임
- Store API (비공식, 키 불필요): 장르, 카테고리, 패키지(subid)
- SteamSpy (비공식, 키 불필요): 유저 태그
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests

log = logging.getLogger(__name__)

WEB_API = "https://api.steampowered.com"
STORE_API = "https://store.steampowered.com/api/appdetails"
STEAMSPY_API = "https://steamspy.com/api.php"

USER_AGENT = "steam-taste-claimer (personal project)"


@dataclass
class OwnedGame:
    appid: int
    name: str
    playtime_minutes: int


@dataclass
class AppInfo:
    appid: int
    name: str
    type: str = "game"
    genres: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    tags: dict[str, int] = field(default_factory=dict)  # tag -> votes
    packages: list[int] = field(default_factory=list)  # subid 목록
    is_free: bool = False

    def features(self) -> dict[str, float]:
        """취향 비교에 쓰는 특징 벡터 (소문자 키)."""
        feats: dict[str, float] = {}
        for g in self.genres:
            feats[f"genre:{g.lower()}"] = 1.0
        if self.tags:
            top = max(self.tags.values()) or 1
            for tag, votes in self.tags.items():
                # 투표 수 상위 태그일수록 가중치가 커짐 (0.2 ~ 1.0)
                feats[f"tag:{tag.lower()}"] = 0.2 + 0.8 * (votes / top)
        return feats

    def all_labels(self) -> set[str]:
        return {x.lower() for x in (*self.genres, *self.tags.keys())}


class SteamClient:
    def __init__(self, api_key: str, cache_dir: Path, use_steamspy: bool = True):
        self.api_key = api_key
        self.use_steamspy = use_steamspy
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.cache_path = cache_dir / "app_cache.json"
        self._cache: dict[str, dict] = self._load_cache()

    # ---------- cache ----------
    def _load_cache(self) -> dict[str, dict]:
        if self.cache_path.exists():
            try:
                return json.loads(self.cache_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                log.warning("캐시 파일이 손상되어 무시합니다: %s", self.cache_path)
        return {}

    def save_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self._cache, ensure_ascii=False), encoding="utf-8")

    # ---------- Web API ----------
    def get_owned_games(self, steam_id: str) -> list[OwnedGame]:
        resp = self.session.get(
            f"{WEB_API}/IPlayerService/GetOwnedGames/v1/",
            params={
                "key": self.api_key,
                "steamid": steam_id,
                "include_appinfo": 1,
                "include_played_free_games": 1,
            },
            timeout=20,
        )
        resp.raise_for_status()
        games = resp.json().get("response", {}).get("games", [])
        if not games:
            log.warning("보유 게임이 비어 있습니다. 프로필의 '게임 세부 정보'가 공개인지 확인하세요.")
        return [
            OwnedGame(g["appid"], g.get("name", str(g["appid"])), g.get("playtime_forever", 0))
            for g in games
        ]

    # ---------- Store / SteamSpy ----------
    def get_app_info(self, appid: int) -> AppInfo | None:
        key = str(appid)
        if key in self._cache:
            return AppInfo(**self._cache[key])

        info = self._fetch_store_details(appid)
        if info is None:
            return None
        if self.use_steamspy:
            info.tags = self._fetch_steamspy_tags(appid)

        self._cache[key] = info.__dict__
        return info

    def _fetch_store_details(self, appid: int) -> AppInfo | None:
        for attempt in range(3):
            resp = self.session.get(
                STORE_API, params={"appids": appid, "l": "english", "cc": "us"}, timeout=20
            )
            if resp.status_code == 429:  # Store API: 대략 5분당 200회 제한
                wait = 30 * (attempt + 1)
                log.info("Store API 요청 제한, %d초 대기", wait)
                time.sleep(wait)
                continue
            resp.raise_for_status()
            body = (resp.json() or {}).get(str(appid), {})
            if not body.get("success"):
                return None
            d = body["data"]
            time.sleep(1.5)  # 예의상 간격
            return AppInfo(
                appid=appid,
                name=d.get("name", str(appid)),
                type=d.get("type", "game"),
                genres=[g["description"] for g in d.get("genres", [])],
                categories=[c["description"] for c in d.get("categories", [])],
                packages=list(d.get("packages", [])),
                is_free=bool(d.get("is_free", False)),
            )
        return None

    def _fetch_steamspy_tags(self, appid: int) -> dict[str, int]:
        try:
            resp = self.session.get(
                STEAMSPY_API, params={"request": "appdetails", "appid": appid}, timeout=20
            )
            resp.raise_for_status()
            tags = resp.json().get("tags") or {}
            time.sleep(1.0)  # SteamSpy: 초당 1회 권장
            # 태그가 없으면 SteamSpy는 빈 리스트([])를 돌려줌
            return {k: int(v) for k, v in tags.items()} if isinstance(tags, dict) else {}
        except (requests.RequestException, ValueError) as e:
            log.debug("SteamSpy 태그 조회 실패 (%s): %s", appid, e)
            return {}
