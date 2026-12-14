from game.pyrpg import PYRPG
from players.player_data import PlayerData
from combat.combat_player import Player

STATS = {'Strength': 5, 'Agility': 5, 'Intelligence': 5, 'Defense': 5, 'Magic': 5, 'Luck': 5}


def make_game(**overrides):
    game = PYRPG.__new__(PYRPG)
    defaults = dict(name="T", role="warrior", level=1, hp=30, stats=dict(STATS), max_hp=30, gold=100)
    defaults.update(overrides)
    game.player_data = PlayerData(**defaults)
    return game


def answer(monkeypatch, *responses):
    replies = iter(responses)
    monkeypatch.setattr("builtins.input", lambda *_: next(replies, ""))


def test_exploring_deeper_raises_depth_reached(monkeypatch):
    game = make_game(in_town=False, distance=4, depth_reached=4)
    monkeypatch.setattr(game, "enter_combat", lambda: None)
    monkeypatch.setattr(game, "passive_encounter", lambda: False)
    game.explore()
    assert game.player_data.depth_reached == 5


def test_depth_reached_never_goes_down(monkeypatch):
    game = make_game(in_town=False, distance=2, depth_reached=10)
    monkeypatch.setattr(game, "enter_combat", lambda: None)
    monkeypatch.setattr(game, "passive_encounter", lambda: False)
    game.explore()
    assert game.player_data.depth_reached == 10


def test_fast_travel_cost_formula():
    game = make_game(level=1)                     # Charisma 0 (not in these stats)
    assert game.fast_travel_cost(5) == 14         # 8 + 6 + 0.125 + 0.5, rounded down
    assert game.fast_travel_cost(30) == 49        # 8 + 36 + 4.5 + 0.5
    assert game.fast_travel_cost(100) == 178      # 8 + 120 + 50 + 0.5
    assert make_game(level=20).fast_travel_cost(5) == 24


def test_charisma_haggles_the_fare_but_never_below_5():
    game = make_game(level=5, stats=dict(STATS, Charisma=10))
    assert game.fast_travel_cost(15) == 21        # 29.6 - 8
    assert game.fast_travel_cost(5) == 8
    assert make_game(stats=dict(STATS, Charisma=30)).fast_travel_cost(5) == 5
    assert make_game(level=5, stats=dict(STATS, Charisma=-7)).fast_travel_cost(15) == 35


def test_checkpoints_open_every_5_once_you_are_5_past_them():
    assert make_game(depth_reached=9).open_checkpoints() == []
    assert make_game(depth_reached=10).open_checkpoints() == [5]
    assert make_game(depth_reached=23).open_checkpoints() == [5, 10, 15]
    assert make_game(depth_reached=25).open_checkpoints() == [5, 10, 15, 20]


def test_fast_travel_moves_you_and_charges_gold(monkeypatch):
    game = make_game(depth_reached=15, gold=100)
    answer(monkeypatch, "10")
    game.fast_travel()
    assert game.player_data.in_town is False
    assert game.player_data.distance == 10
    assert game.player_data.gold == 100 - game.fast_travel_cost(10)


def test_only_open_checkpoints_can_be_picked(monkeypatch):
    game = make_game(depth_reached=14, gold=100)
    for pick in ("10", "7"):                      # 10 isn't open until depth 15; 7 isn't a checkpoint
        answer(monkeypatch, pick)
        game.fast_travel()
        assert game.player_data.in_town is True and game.player_data.gold == 100


def test_cannot_fast_travel_without_enough_gold(monkeypatch):
    game = make_game(depth_reached=15, gold=10)
    answer(monkeypatch, "10")
    game.fast_travel()
    assert game.player_data.in_town is True
    assert game.player_data.gold == 10


def test_the_steed_tells_you_how_far_your_gold_reaches(monkeypatch, capsys):
    game = make_game(level=5, depth_reached=20, gold=22)          # depth 15 costs 29, depth 5 costs 16
    answer(monkeypatch, "")
    game.fast_travel()
    assert "You can afford going depth 5 with 16 gold." in capsys.readouterr().out


def test_the_steed_says_so_when_you_cannot_afford_anything(monkeypatch, capsys):
    game = make_game(depth_reached=10, gold=3)
    answer(monkeypatch, "")
    game.fast_travel()
    assert "You can't afford any ride yet (depth 5 costs 14 gold)." in capsys.readouterr().out


def test_no_afford_line_when_the_furthest_checkpoint_is_affordable(monkeypatch, capsys):
    game = make_game(depth_reached=20, gold=500)
    answer(monkeypatch, "")
    game.fast_travel()
    assert "You can afford" not in capsys.readouterr().out


def test_nothing_to_fast_travel_to_on_a_new_character(monkeypatch):
    game = make_game(depth_reached=0)
    answer(monkeypatch)
    game.fast_travel()
    assert game.player_data.in_town is True


# --- camps ---------------------------------------------------------------------------------------

def test_exploring_onto_depth_30_finds_a_camp_instead_of_a_fight(monkeypatch):
    game = make_game(in_town=False, distance=29, depth_reached=29)
    camps = []
    monkeypatch.setattr(game, "camp", lambda: camps.append(game.player_data.distance))
    monkeypatch.setattr(game, "passive_encounter", lambda: (_ for _ in ()).throw(AssertionError))
    game.explore()
    assert camps == [30]


def test_a_camp_rides_you_back_and_charges_for_the_distance(monkeypatch):
    game = make_game(in_town=False, distance=30, depth_reached=30, gold=200, mana=0)
    answer(monkeypatch, "20")
    game.camp()
    assert game.player_data.distance == 20 and not game.player_data.in_town
    assert game.player_data.gold == 200 - game.fast_travel_cost(10)


def test_a_camp_can_ride_you_all_the_way_home(monkeypatch):
    game = make_game(in_town=False, distance=60, depth_reached=60, gold=500, mana=0)
    answer(monkeypatch, "0")
    game.camp()
    assert game.player_data.in_town and game.player_data.distance == 0
    assert game.player_data.gold == 500 - game.fast_travel_cost(60)


def test_you_can_turn_the_camp_down(monkeypatch):
    game = make_game(in_town=False, distance=30, depth_reached=30, gold=200, mana=0)
    answer(monkeypatch, "")
    game.camp()
    assert game.player_data.distance == 30 and game.player_data.gold == 200


def test_depth_reached_survives_the_combat_player_round_trip():
    pd = make_game(depth_reached=17).player_data
    assert Player(pd).player_data().depth_reached == 17
