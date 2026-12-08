# 🎮 steam-taste-claimer

> Steam에 무료 배포가 뜰 때마다 확인하기 귀찮아서, **내가 쓰려고 만든** 도구입니다.

내 Steam 플레이 기록으로 취향을 분석하고, 지금 기간 한정 무료로 풀린 게임 중 **취향에 맞는 것만** 골라 라이브러리에 자동으로 추가합니다. 하루 1~2번 실행하면 충분해요.

```
09:00:01 INFO    [steam_store] 무료 배포 3개 발견
09:00:04 INFO    [gamerpower] 무료 배포 2개 발견
09:00:31 INFO    보유 214개 중 플레이 상위 40개로 취향 분석
09:00:35 INFO    건너뜀 Some Farming Sim                     score=0.118
09:00:38 INFO    CLAIMED Some Roguelike Dungeon               score=0.612  <ASF> Done!
```

## 동작 방식

```
┌────────────────┐   ┌──────────────────┐   ┌──────────────┐   ┌───────────────┐
│ 1. 취향 분석    │   │ 2. 무료 게임 찾기 │   │ 3. 점수 계산  │   │ 4. 수령        │
│ Steam Web API  │──▶│ Steam 스토어 검색 │──▶│ 코사인 유사도 │──▶│ ASF IPC        │
│ + 장르/태그    │   │ + GamerPower     │   │ ≥ MIN_SCORE  │   │ addlicense    │
└────────────────┘   └──────────────────┘   └──────────────┘   └───────────────┘
```

1. **취향 분석**: `GetOwnedGames`로 보유 게임과 플레이 시간을 가져옵니다. 플레이 시간 상위 N개 게임의 장르(Store API)와 유저 태그(SteamSpy)를 `log(1 + 플레이시간)`으로 가중합해 취향 벡터를 만듭니다.
2. **무료 게임 찾기**: Steam 스토어의 '무료 + 특가' 검색 결과와 [GamerPower API](https://www.gamerpower.com/api-read)를 합칩니다.
3. **점수 계산**: 후보 게임의 장르와 태그 벡터를 취향 벡터와 코사인 유사도로 비교합니다(0~1). 이미 가진 게임, 이전에 처리한 게임, `BLOCKED_TAGS`에 걸리는 게임은 제외합니다.
4. **수령**: Steam Web API는 조회 전용이라 게임을 추가할 수 없습니다. 그래서 로그인 세션을 유지하는 [ArchiSteamFarm](https://github.com/JustArchiNET/ArchiSteamFarm)의 IPC로 `addlicense` 명령을 보냅니다.

## 설치

```powershell
git clone https://github.com/SeoYeon925/steam-taste-claimer.git
cd steam-taste-claimer
python -m venv .venv
.venv\Scripts\pip install -e .
copy .env.example .env   # 값 채우기
```

| 준비물 | 설명 |
|---|---|
| Steam Web API 키 | [발급](https://steamcommunity.com/dev/apikey) (무료, $5 이상 결제 이력 필요) |
| SteamID64 | 17자리 숫자. 프로필의 '게임 세부 정보'가 **공개**여야 함 |
| ArchiSteamFarm | 실제 수령할 때만 필요. `ASF.json`에 `"IPC": true`, `"IPCPassword"` 설정 |

## 사용법

```powershell
python -m steam_free_claimer profile       # 내 취향 상위 특징 보기
python -m steam_free_claimer score 1145360 # 특정 게임이 내 취향과 얼마나 맞는지
python -m steam_free_claimer run           # 무료 게임 확인 후 수령 (기본: dry-run)
python -m steam_free_claimer --live run    # 실제로 수령
```

기본값은 **dry-run**이라 실제로는 아무것도 받지 않고, 어떤 명령을 보낼지만 로그에 남깁니다. 실제로 받으려면 `.env`에서 `DRY_RUN=false`로 바꾸거나 `--live`를 붙이세요.

### 자동 실행 (하루 2회)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\register_task.ps1
```

Windows 작업 스케줄러에 09:00, 21:00 실행 작업을 등록합니다. 로그는 `logs/claimer.log`에 쌓입니다.

## 설정 (`.env`)

| 키 | 기본값 | 설명 |
|---|---|---|
| `MIN_SCORE` | `0.35` | 이 점수 이상만 수령 (0~1) |
| `TOP_GAMES` | `40` | 플레이 시간 상위 몇 개 게임으로 취향을 분석할지 |
| `USE_STEAMSPY_TAGS` | `true` | 유저 태그 사용 여부 (끄면 장르만 비교) |
| `BLOCKED_TAGS` | | 이 태그나 장르가 붙은 게임은 무조건 제외 |
| `DRY_RUN` | `true` | 실제 수령 여부 |
| `DISCORD_WEBHOOK_URL` | | 수령 결과를 디스코드로 알림 |

## 프로젝트 구조

```
src/steam_free_claimer/
├── __main__.py   # CLI (run / profile / score)
├── config.py     # .env 설정
├── steam_api.py  # Steam Web API, Store API, SteamSpy + 캐시
├── taste.py      # 취향 프로필과 유사도 점수
├── sources.py    # 무료 배포 게임 수집
├── claimer.py    # ASF IPC addlicense
├── state.py      # 처리 이력 (중복 방지)
└── notify.py     # 디스코드 웹훅
```

## 주의

- 자동으로 라이선스를 받는 것은 Steam 약관상 회색 지대입니다. 하루 1~2회 정도로만 실행하세요. `addlicense`를 너무 자주 호출하면 Steam이 요청을 제한합니다.
- Store API와 SteamSpy는 비공식 API입니다. 그래서 호출 사이에 간격을 두고, 조회 결과는 `data/app_cache.json`에 캐시합니다.
- API 키와 IPC 비밀번호가 담긴 `.env`는 절대 커밋하지 마세요. 이미 `.gitignore`에 포함되어 있습니다.

## License

MIT
