"""v1.1.3: the return dash, passive mana outside fights, mana from physical hits, the revival text, EXP"""
from types import SimpleNamespace

from combat.combat import Combat
from game.pyrpg import PYRPG
from players.player_data import PlayerData

STATS = {'Strength': 5, 'Agility': 5, 'Intelligence': 10, 'Charisma': 0, 'Defense': 5, 'Magic': 5, 'Luck': 5}


def make_game(**overrides):
    game = PYRPG.__new__(PYRPG)
    defaults = dict(name="T", role="warrior", level=1, hp=20, stats=dict(STATS), max_hp=30, gold=100,
                    mana=0, in_town=False, distance=10)
    defaults.update(overrides)
    game.player_data = PlayerData(**defaults)
    game.saving_enabled = False
    return game


def no_input(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda *_: "")


# --- returning to town ---------------------------------------------------------------------------

def test_return_chance_is_better_close_to_town_and_grows_8_per_fail():
    assert make_game(distance=1).calculate_return_chance() == 69
    assert make_game(distance=30).calculate_return_chance() == 40
    assert make_game(distance=200).calculate_return_chance() == 5
    assert make_game(distance=200, failed_attempts=3).calculate_return_chance() == 29
    assert make_game(distance=10, failed_attempts=20).calculate_return_chance() == 100


def test_a_failed_dash_still_gets_you_closer_and_something_blocks_the_way(monkeypatch, capsys):
    game = make_game(distance=20)
    rolls = iter([100, 3])                                  # the odds roll fails, then 3 steps back
    monkeypatch.setattr("game.pyrpg.random.randint", lambda a, b: next(rolls))
    fights = []
    monkeypatch.setattr(PYRPG, "enter_combat", lambda self, **kw: fights.append(kw))
    game.return_to_town()
    assert game.player_data.distance == 17 and game.player_data.failed_attempts == 1
    assert not game.player_data.in_town
    assert fights[0]["intro"] == "You run back 3 steps, yet get blocked by {enemy}!"
    assert "You make a dash towards town" in capsys.readouterr().out


def test_a_failed_dash_that_reaches_depth_0_makes_it_home(monkeypatch, capsys):
    game = make_game(distance=2)
    rolls = iter([100, 5])
    monkeypatch.setattr("game.pyrpg.random.randint", lambda a, b: next(rolls))
    monkeypatch.setattr(PYRPG, "enter_combat", lambda self, **kw: (_ for _ in ()).throw(AssertionError("no fight")))
    monkeypatch.setattr(PYRPG, "town_encounter", lambda self: False)
    no_input(monkeypatch)
    game.return_to_town()
    assert game.player_data.in_town and game.player_data.distance == 0
    assert "You make it safely into town." in capsys.readouterr().out


def test_every_return_attempt_gives_8_percent_mana(monkeypatch):
    game = make_game(distance=1, mana=0)                    # Intelligence 10: 45 max mana
    monkeypatch.setattr("game.pyrpg.random.randint", lambda a, b: 1)
    monkeypatch.setattr(PYRPG, "town_encounter", lambda self: False)
    no_input(monkeypatch)
    game.return_to_town()
    assert game.player_data.mana == 3                       # int(45 * 0.08)


def test_the_blocked_line_names_the_enemy(monkeypatch, capsys):
    game = make_game(distance=5)
    monkeypatch.setattr("game.pyrpg.get_encounter_enemy", lambda power, depth: "Orc")
    monkeypatch.setattr("game.pyrpg.roll_group_size", lambda depth: 1)
    monkeypatch.setattr(PYRPG, "fight", lambda self, *a, **kw: "victory")
    game.enter_combat(intro="You run back 2 steps, yet get blocked by {enemy}!")
    assert "yet get blocked by an Orc!" in capsys.readouterr().out


# --- passive mana ----------------------------------------------------------------------------------

def test_a_non_fight_encounter_gives_10_percent_mana(monkeypatch):
    game = make_game(mana=0)
    monkeypatch.setattr("adventures.encounters.roll_wild_encounter", lambda g: {"Type": "Chest"})
    monkeypatch.setattr("adventures.encounters.run_encounter", lambda g, row: None)
    assert game.passive_encounter()
    assert game.player_data.mana == 4                       # int(45 * 0.10)


def test_an_encounter_that_turns_into_a_fight_gives_no_extra_mana(monkeypatch):
    game = make_game(mana=0)

    def mimic(g, row):
        g.fights_started = getattr(g, "fights_started", 0) + 1
    monkeypatch.setattr("adventures.encounters.roll_wild_encounter", lambda g: {"Type": "Chest"})
    monkeypatch.setattr("adventures.encounters.run_encounter", mimic)
    game.passive_encounter()
    assert game.player_data.mana == 0


def test_passive_mana_never_goes_over_max(monkeypatch):
    game = make_game(mana=44)
    game._regain_mana(0.10)
    assert game.player_data.mana == 45


# --- mana from physical hits ---------------------------------------------------------------------

def test_a_physical_hit_gives_back_12_percent_of_missing_mana(capsys):
    combat = Combat.__new__(Combat)
    combat.player = SimpleNamespace(max_mana=90, current_mana=30)
    combat._mana_from_hit()
    assert combat.player.current_mana == 37                 # int(60 * 0.12)
    combat.player.current_mana = 90
    combat._mana_from_hit()
    assert combat.player.current_mana == 90


# --- death -----------------------------------------------------------------------------------------

def test_dying_no_longer_says_game_over(monkeypatch, capsys):
    game = make_game(distance=10)
    rolls = iter([100, 4])                                  # no town revival, 4 steps back
    monkeypatch.setattr("game.pyrpg.random.randint", lambda a, b: next(rolls))
    game._handle_defeat_respawn()
    out = capsys.readouterr().out
    assert "Game Over" not in out
    assert "it found a place after going back 4 steps" in out and game.player_data.distance == 6


def test_reviving_in_town(monkeypatch, capsys):
    game = make_game(distance=10)
    monkeypatch.setattr("game.pyrpg.random.randint", lambda a, b: 1)
    game._handle_defeat_respawn()
    assert "so it landed back in town" in capsys.readouterr().out and game.player_data.in_town


# --- EXP -------------------------------------------------------------------------------------------

def test_tough_enemies_pay_more_and_the_head_start_fades_with_level():
    game = make_game(distance=34, level=5)
    assert game.calculate_exp_reward("Dragon") > 3 * game.calculate_exp_reward("Witch")
    early = make_game(distance=1, level=1).calculate_exp_reward("Wolf")
    late = make_game(distance=1, level=10).calculate_exp_reward("Wolf")
    assert early > late
