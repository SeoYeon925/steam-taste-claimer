"""이미 처리한 appid 기록 (같은 게임을 매번 다시 시도하지 않도록)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


class State:
    def __init__(self, path: Path):
        self.path = path
        self.data: dict[str, dict] = {}
        if path.exists():
            self.data = json.loads(path.read_text(encoding="utf-8"))

    def seen(self, appid: int) -> bool:
        return str(appid) in self.data

    def record(self, appid: int, name: str, score: float, action: str, message: str = "") -> None:
        self.data[str(appid)] = {
            "name": name,
            "score": round(score, 3),
            "action": action,  # claimed | skipped | failed
            "message": message,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
