"""플레이 기록으로 취향 프로필을 만들고 후보 게임에 점수를 매긴다.

프로필 = Σ (게임 가중치 × 게임 특징 벡터)
게임 가중치 = log(1 + 플레이 시간[시간])  → 오래 한 게임일수록 크지만 한 게임이 독식하지 않게
점수 = 프로필과 후보 특징 벡터의 코사인 유사도 (0 ~ 1)
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from .steam_api import AppInfo, OwnedGame


@dataclass
class TasteProfile:
    weights: dict[str, float]

    @classmethod
    def build(cls, played: list[tuple[OwnedGame, AppInfo]]) -> "TasteProfile":
        acc: dict[str, float] = defaultdict(float)
        for game, info in played:
            w = math.log1p(game.playtime_minutes / 60)
            if w <= 0:
                continue
            for feat, value in info.features().items():
                acc[feat] += w * value
        return cls(dict(acc))

    def top(self, n: int = 15) -> list[tuple[str, float]]:
        total = sum(self.weights.values()) or 1
        ranked = sorted(self.weights.items(), key=lambda kv: kv[1], reverse=True)[:n]
        return [(k, v / total) for k, v in ranked]

    def score(self, candidate: AppInfo) -> float:
        return cosine(self.weights, candidate.features())


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b[k] for k, v in a.items() if k in b)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def select_played(games: list[OwnedGame], top_n: int) -> list[OwnedGame]:
    """플레이 시간 상위 N개 (플레이 기록 없는 게임 제외)."""
    played = [g for g in games if g.playtime_minutes > 0]
    played.sort(key=lambda g: g.playtime_minutes, reverse=True)
    return played[:top_n]
