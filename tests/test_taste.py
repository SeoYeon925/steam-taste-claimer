from steam_free_claimer.claimer import AsfClaimer
from steam_free_claimer.steam_api import AppInfo, OwnedGame
from steam_free_claimer.taste import TasteProfile, cosine, select_played


def app(appid, genres=(), tags=None, packages=()):
    return AppInfo(appid=appid, name=f"app{appid}", genres=list(genres),
                   tags=tags or {}, packages=list(packages))


def test_cosine_identical_and_disjoint():
    assert cosine({"a": 1.0}, {"a": 2.0}) == 1.0
    assert cosine({"a": 1.0}, {"b": 1.0}) == 0.0
    assert cosine({}, {"a": 1.0}) == 0.0


def test_select_played_orders_by_playtime_and_drops_unplayed():
    games = [OwnedGame(1, "a", 10), OwnedGame(2, "b", 0), OwnedGame(3, "c", 500)]
    assert [g.appid for g in select_played(games, 5)] == [3, 1]
    assert [g.appid for g in select_played(games, 1)] == [3]


def test_profile_prefers_heavily_played_genres():
    played = [
        (OwnedGame(1, "rpg", 60 * 300), app(1, ["RPG"], {"Souls-like": 100, "Dark Fantasy": 50})),
        (OwnedGame(2, "sports", 60 * 1), app(2, ["Sports"], {"Football": 100})),
    ]
    profile = TasteProfile.build(played)

    rpg_like = app(10, ["RPG"], {"Souls-like": 80})
    sports_like = app(11, ["Sports"], {"Football": 80})
    assert profile.score(rpg_like) > profile.score(sports_like)
    assert profile.top(1)[0][0] in {"genre:rpg", "tag:souls-like"}


def test_license_ids_prefers_packages():
    assert AsfClaimer.license_ids(app(1, packages=[111, 222])) == ["s/111", "s/222"]
    assert AsfClaimer.license_ids(app(5)) == ["a/5"]


def test_dry_run_does_not_call_network():
    claimer = AsfClaimer("http://invalid.localhost", "", "bot", dry_run=True)
    result = claimer.claim(app(7, packages=[70]))
    assert result.success and "addlicense bot s/70" in result.message
