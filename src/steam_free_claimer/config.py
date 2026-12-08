"""환경 변수(.env) 기반 설정."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _list(value: str | None) -> list[str]:
    if not value:
        return []
    return [v.strip().lower() for v in value.split(",") if v.strip()]


@dataclass
class Config:
    steam_api_key: str
    steam_id: str

    # ASF IPC (라이브러리 추가용)
    asf_ipc_url: str = "http://127.0.0.1:1242"
    asf_ipc_password: str = ""
    asf_bot_name: str = "ASF"

    # 추천 기준
    min_score: float = 0.35
    top_games: int = 40
    use_steamspy_tags: bool = True
    blocked_tags: list[str] = field(default_factory=list)

    # 동작
    dry_run: bool = True
    discord_webhook_url: str = ""
    data_dir: Path = Path("data")

    @classmethod
    def from_env(cls, env_file: str | None = None) -> "Config":
        load_dotenv(env_file)
        api_key = os.getenv("STEAM_API_KEY", "")
        steam_id = os.getenv("STEAM_ID", "")
        if not api_key or not steam_id:
            raise SystemExit("STEAM_API_KEY 와 STEAM_ID 를 .env 에 설정하세요. (.env.example 참고)")

        return cls(
            steam_api_key=api_key,
            steam_id=steam_id,
            asf_ipc_url=os.getenv("ASF_IPC_URL", cls.asf_ipc_url).rstrip("/"),
            asf_ipc_password=os.getenv("ASF_IPC_PASSWORD", ""),
            asf_bot_name=os.getenv("ASF_BOT_NAME", cls.asf_bot_name),
            min_score=float(os.getenv("MIN_SCORE", cls.min_score)),
            top_games=int(os.getenv("TOP_GAMES", cls.top_games)),
            use_steamspy_tags=_bool(os.getenv("USE_STEAMSPY_TAGS"), True),
            blocked_tags=_list(os.getenv("BLOCKED_TAGS")),
            dry_run=_bool(os.getenv("DRY_RUN"), True),
            discord_webhook_url=os.getenv("DISCORD_WEBHOOK_URL", ""),
            data_dir=Path(os.getenv("DATA_DIR", "data")),
        )
