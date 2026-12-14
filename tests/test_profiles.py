"""v1.1.1 players: who's playing owns adventurers and unlocks, the start menu, and old saves moved aside"""
import json

import pytest

from players import profiles
from players.input_name import InputName
from unlocks.unlocks import grant, is_unlocked
from util import display
from util.file_io import get_adventurers, get_player


def replies(monkeypatch, *answers):
    """Answer input() in order; prompts are printed so capsys sees them too"""
    it = iter(answers)

    def answer(prompt=""):
        print(prompt)
        return next(it)
    monkeypatch.setattr("builtins.input", answer)


def saved(tmp_path):
    return json.loads((tmp_path / "players.json").read_text())["Players"]


# --- the new-player flow ----------------------------------------------------------------------------

def test_a_new_player_sets_a_passcode_and_makes_their_first_adventurer(monkeypatch, tmp_path, capsys):
    replies(monkeypatch, "1", "Raz", "wings", "wings", "Bee", "warrior", "y")
    pd, saving = InputName.input_name()
    assert (pd.name, pd.role, saving) == ("Bee", "warrior", True)
    assert profiles.ACTIVE == "Raz"
    assert [a["name"] for a in saved(tmp_path)["Raz"]["Adventurers"]] == ["Bee"]
    assert "Seems okay." in capsys.readouterr().out


def test_the_passcode_is_stored_scrambled():
    profiles.set_passcode("Raz", "buffalo_wings")
    stored = profiles.load_all()["Raz"]["Passcode"]
    assert stored != "buffalo_wings" and "buffalo" not in stored
    assert profiles.check_passcode("raz", "buffalo_wings") and not profiles.check_passcode("Raz", "wings")


def test_passcodes_that_dont_match_ask_again(monkeypatch, capsys):
    replies(monkeypatch, "1", "Raz", "wings", "wigns", "wings", "wings", "Bee", "warrior", "y")
    InputName.input_name()
    assert "These don't match.. let's try that again" in capsys.readouterr().out
    assert profiles.check_passcode("Raz", "wings")


def test_a_taken_player_name_offers_to_load_instead(monkeypatch, tmp_path, capsys):
    player_with_passcode("Flood")
    replies(monkeypatch, "1", "flood", "n", "Other", "pw", "pw", "Bee", "warrior", "y")
    InputName.input_name()
    assert "this user name is in existence" in capsys.readouterr().out
    assert set(saved(tmp_path)) == {"Flood", "Other"} and profiles.ACTIVE == "Other"


def test_empty_answers_go_back_and_exit_quits(monkeypatch):
    replies(monkeypatch, "1", "", "2", "3")
    with pytest.raises(SystemExit):
        InputName.input_name()


def test_question_mark_shows_whats_new(monkeypatch, capsys):
    replies(monkeypatch, "?", "", "3")
    with pytest.raises(SystemExit):
        InputName.input_name()
    out = capsys.readouterr().out
    assert "What's new in 1.1.5:" in out and "(respond ? to check what is new)" in out


# --- continue ------------------------------------------------------------------------------------------

def player_with_passcode(player, code="wings"):
    profiles.create_player(player)
    profiles.set_passcode(player, code)


def make_adventurer(monkeypatch, player, name, code="wings"):
    if not profiles.find_player(player):
        player_with_passcode(player, code)
    profiles.set_active(player)
    replies(monkeypatch, name, "warrior", "y")
    from players.input_name import create_adventurer
    return create_adventurer(player)


def test_continue_lists_players_and_loads_by_name_in_any_case(monkeypatch, capsys):
    make_adventurer(monkeypatch, "unaffiliated", "Bee")
    replies(monkeypatch, "2", "1", "wings", "L bee")
    pd, saving = InputName.input_name()
    out = capsys.readouterr().out
    assert "[1] unaffiliated (1 adventurer)" in out
    assert "Welcome back unaffiliated, let's approve it is you" in out and "in town" in out
    assert pd.name == "Bee" and saving


def test_three_wrong_passcodes_send_you_back_to_the_title(monkeypatch, capsys):
    make_adventurer(monkeypatch, "Raz", "Bee")
    replies(monkeypatch, "2", "1", "a", "b", "c", "3")
    with pytest.raises(SystemExit):
        InputName.input_name()
    out = capsys.readouterr().out
    assert "That's not it, you have two more attempts:" in out
    assert "That's not it, one more attempt:" in out
    assert "Seems like you are not Raz." in out


def test_the_right_passcode_on_a_later_try_still_works(monkeypatch):
    make_adventurer(monkeypatch, "Raz", "Bee")
    replies(monkeypatch, "2", "1", "nope", "wings", "L Bee")
    pd, _ = InputName.input_name()
    assert pd.name == "Bee"


def test_a_player_from_before_passcodes_makes_one(monkeypatch, capsys):
    profiles.create_player("Old")                                   # no Passcode key, like a 1.1.4 save
    profiles.set_active("Old")
    replies(monkeypatch, "Bee", "warrior", "y")
    from players.input_name import create_adventurer
    create_adventurer("Old")
    replies(monkeypatch, "2", "1", "new", "new", "L Bee")
    pd, _ = InputName.input_name()
    assert "Your user has no passcode it seems, let's make one." in capsys.readouterr().out
    assert pd.name == "Bee" and profiles.check_passcode("Old", "new")


def test_n_makes_a_new_adventurer_and_names_stay_per_player(monkeypatch, capsys):
    make_adventurer(monkeypatch, "Raz", "Bee")
    replies(monkeypatch, "2", "1", "wings", "N", "bee", "Gruk", "warrior", "y")
    pd, _ = InputName.input_name()
    assert "This character exists, please use a different name or load it" in capsys.readouterr().out
    assert pd.name == "Gruk"
    make_adventurer(monkeypatch, "Mira", "Bee")                   # another player's Bee is fine
    assert [a.name for a in get_adventurers("Raz")] == ["Bee", "Gruk"]
    assert [a.name for a in get_adventurers("Mira")] == ["Bee"]


def test_deleting_asks_first_and_an_empty_list_offers_a_new_one(monkeypatch, capsys):
    make_adventurer(monkeypatch, "Raz", "Bee")
    replies(monkeypatch, "2", "1", "wings", "D Bee", "n", "D bee", "y", "n", "3")
    with pytest.raises(SystemExit):
        InputName.input_name()
    out = capsys.readouterr().out
    assert "Bee was swallowed for eternity" in out
    assert "It seems like your adventurers all got swallowed.. *burps*." in out
    assert get_adventurers("Raz") == []


def test_a_bad_adventurer_line_explains_itself(monkeypatch, capsys):
    make_adventurer(monkeypatch, "Raz", "Bee")
    replies(monkeypatch, "2", "1", "wings", "load", "L Nobody", "L Bee")
    InputName.input_name()
    out = capsys.readouterr().out
    assert "Example: L Flood or D Flood" in out and 'There is no adventurer called "Nobody".' in out


# --- unlocks belong to the player -------------------------------------------------------------------

def test_unlocks_belong_to_the_player(monkeypatch):
    profiles.set_active("Raz")
    grant("class:knight")
    assert is_unlocked("class:knight")
    profiles.set_active("Mira")
    assert not is_unlocked("class:knight")


def test_nobody_playing_keeps_unlocks_in_memory(monkeypatch, tmp_path):
    monkeypatch.setattr(profiles, "_memory_unlocks", {})
    profiles.set_active(None)
    grant("class:knight")
    assert is_unlocked("class:knight") and not (tmp_path / "players.json").exists()


# --- saves from before players ------------------------------------------------------------------------

def test_old_saves_are_moved_aside_not_read(tmp_path):
    (tmp_path / "players.json").write_text(json.dumps({"players": [{"name": "Old", "role": "warrior"}]}))
    (tmp_path / "unlocks.json").write_text('{"progress": {}, "unlocked": ["class:knight"]}')
    moved = profiles.archive_old_saves()
    assert sorted(p.split("\\")[-1].split("/")[-1] for p in moved) == ["players_old.json", "unlocks_old.json"]
    assert not (tmp_path / "players.json").exists() and get_player("Old") is None
    assert "Old" in (tmp_path / "players_old.json").read_text()


def test_new_saves_and_an_existing_backup_are_left_alone(tmp_path):
    profiles.create_player("Raz")
    (tmp_path / "players_old.json").write_text("keep me")
    assert profiles.archive_old_saves() == []
    assert "Raz" in saved(tmp_path)
    (tmp_path / "players.json").write_text(json.dumps({"players": [{"name": "Old"}]}))
    profiles.archive_old_saves()
    assert (tmp_path / "players_old.json").read_text() == "keep me"
    assert "Old" in (tmp_path / "players_old (2).json").read_text()


# --- display without color ----------------------------------------------------------------------------

def test_without_color_everything_stays_plain_text():
    assert not display.ENABLED
    assert "\x1b" not in display.table(["#", "Name"], [["[1]", "Bee"]]) + display.banner("1.1.1")
    assert display.banner("1.1.1").endswith("patch v1.1.1")
    assert display.highlight("You deal 11 damage!") == "You deal 11 damage!"
    assert display.banner("1.1.1").endswith("v1.1.1")


def test_option_grids_number_down_each_column_and_center_the_leftover():
    lines = display.options([(str(n), f"Opt{n}") for n in range(1, 8)], columns=2).splitlines()
    assert [line.split() for line in lines] == [["[1]", "Opt1", "[4]", "Opt4"], ["[2]", "Opt2", "[5]", "Opt5"],
                                                ["[3]", "Opt3", "[6]", "Opt6"], ["[7]", "Opt7"]]
    assert lines[3].index("[7]") > lines[0].index("[1]") + 4      # centered, not on the left
