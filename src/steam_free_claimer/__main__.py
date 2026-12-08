"""CLI 진입점.

    python -m steam_free_claimer run        # 무료 게임 확인 → 취향 맞으면 수령
    python -m steam_free_claimer profile    # 내 취향 프로필 보기
    python -m steam_free_claimer score 730  # 특정 게임이 내 취향과 얼마나 맞는지
"""
from __future__ import annotations

import argparse
import logging

from .claimer import AsfClaimer
from .config import Config
from .notify import discord
from .sources import find_free_promotions
from .state import State
from .steam_api import SteamClient
from .taste import TasteProfile, select_played

log = logging.getLogger("steam_free_claimer")


def build_profile(cfg: Config, client: SteamClient) -> tuple[TasteProfile, set[int]]:
    owned = client.get_owned_games(cfg.steam_id)
    owned_ids = {g.appid for g in owned}
    played = []
    for game in select_played(owned, cfg.top_games):
        info = client.get_app_info(game.appid)
        if info:
            played.append((game, info))
    client.save_cache()
    log.info("보유 %d개 중 플레이 상위 %d개로 취향 분석", len(owned), len(played))
    return TasteProfile.build(played), owned_ids


def cmd_profile(cfg: Config) -> None:
    client = SteamClient(cfg.steam_api_key, cfg.data_dir, cfg.use_steamspy_tags)
    profile, _ = build_profile(cfg, client)
    print("\n내 취향 상위 특징")
    for feat, share in profile.top(20):
        print(f"  {feat:<35} {share:6.1%}  {'#' * int(share * 200)}")


def cmd_score(cfg: Config, appid: int) -> None:
    client = SteamClient(cfg.steam_api_key, cfg.data_dir, cfg.use_steamspy_tags)
    profile, _ = build_profile(cfg, client)
    info = client.get_app_info(appid)
    client.save_cache()
    if not info:
        raise SystemExit(f"{appid} 정보를 가져오지 못했습니다.")
    print(f"{info.name} ({appid}) → 취향 점수 {profile.score(info):.3f} (기준 {cfg.min_score})")


def cmd_run(cfg: Config) -> None:
    client = SteamClient(cfg.steam_api_key, cfg.data_dir, cfg.use_steamspy_tags)
    state = State(cfg.data_dir / "state.json")
    claimer = AsfClaimer(cfg.asf_ipc_url, cfg.asf_ipc_password, cfg.asf_bot_name, cfg.dry_run)

    candidates = find_free_promotions()
    if not candidates:
        log.info("현재 진행 중인 무료 배포가 없습니다.")
        return

    profile, owned_ids = build_profile(cfg, client)
    report: list[str] = []

    for appid in sorted(candidates):
        if appid in owned_ids or state.seen(appid):
            continue
        info = client.get_app_info(appid)
        if not info or info.type != "game":
            continue

        blocked = info.all_labels() & set(cfg.blocked_tags)
        score = profile.score(info)

        if blocked:
            state.record(appid, info.name, score, "skipped", f"차단 태그: {', '.join(blocked)}")
            log.info("건너뜀 %-40s (차단 태그 %s)", info.name, blocked)
            continue
        if score < cfg.min_score:
            state.record(appid, info.name, score, "skipped", "취향 점수 미달")
            log.info("건너뜀 %-40s score=%.3f", info.name, score)
            continue

        result = claimer.claim(info)
        action = "claimed" if result.success else "failed"
        log.info("%s %-40s score=%.3f  %s", action.upper(), info.name, score, result.message)
        report.append(f"{'✅' if result.success else '❌'} {info.name} (점수 {score:.2f})")

        # dry-run 결과는 기록하지 않아서 실제 실행 때 다시 시도되게 함
        if not cfg.dry_run:
            state.record(appid, info.name, score, action, result.message)

    client.save_cache()
    state.save()
    discord(cfg.discord_webhook_url, report)


def main() -> None:
    parser = argparse.ArgumentParser(prog="steam_free_claimer", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--env", help=".env 파일 경로")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--dry-run", action="store_true", default=None, help="실제로 수령하지 않음")
    parser.add_argument("--live", action="store_true", help="DRY_RUN 설정을 무시하고 실제로 수령")
    parser.add_argument("--min-score", type=float)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run")
    sub.add_parser("profile")
    p_score = sub.add_parser("score")
    p_score.add_argument("appid", type=int)
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    cfg = Config.from_env(args.env)
    if args.dry_run:
        cfg.dry_run = True
    if args.live:
        cfg.dry_run = False
    if args.min_score is not None:
        cfg.min_score = args.min_score

    if args.cmd == "run":
        cmd_run(cfg)
    elif args.cmd == "profile":
        cmd_profile(cfg)
    elif args.cmd == "score":
        cmd_score(cfg, args.appid)


if __name__ == "__main__":
    main()
