"""v1.1.2: food and its passives, Bound, cooks' wares, nut pairs, potion slots, the new events and enemies"""
import pytest

from adventures import adventures, encounters
from adventures.adventures import distant_enemy, giant_nest, quiet_clearing, race, trap_door
from adventures.encounters import ask_nuts, cook, cook_price, eligible, merchant
from combat.combat import Combat
from enemies.enemies_data import get_encounter_weights, get_enemy_stats
from game.pyrpg import PYRPG
from items import consumables
from items.items_data import get_buyable_items, get_droppable_items, get_item_price, is_bound
from players.player_data import PlayerData
from unlocks.unlocks import is_unlocked

STATS = {'Strength': 5, 'Agility': 5, 'Intelligence': 4, 'Charisma': 0, 'Defense': 5, 'Magic': 5, 'Luck': 5}
COOK = {"Type": "Healer", "Description": "Cook", "Depth": "5", "Odds": "22", "Cost": "v*1.5~2.3",
        "Charisma_effect": "no"}
MERCHANT = {"Type": "Merchant", "Description": "Merchant", "Depth": "11", "Odds": "25", "Cost": "*=1"}
NEST = {"Type": "Adventure", "Description": "Giant nest", "Depth": "12", "Odds": "5", "Enemy_spawn": "Cockatrice"}
TRAP_DOOR = {"Type": "Adventure", "Description": "Hidden trap door", "Depth": "8", "Odds": "6", "Enemy_spawn": "Bear"}


def make_game(**overrides):
    game = PYRPG.__new__(PYRPG)
    defaults = dict(name="T", role="warrior", level=1, hp=20, stats=dict(STATS), max_hp=30, gold=100,
                    mana=5, in_town=False, distance=10)
    defaults.update(overrides)
    game.player_data = PlayerData(**defaults)
    game.saving_enabled = False
    return game


def replies(monkeypatch, *answers):
    it = iter(answers)
    monkeypatch.setattr("builtins.input", lambda *_: next(it, ""))


def rolls(monkeypatch, module, value):
    """Every randint in `module` comes up `value`"""
    monkeypatch.setattr(module.random, "randint", lambda a, b: value)


def record_fights(monkeypatch, result="victory"):
    fights = []

    def fake_fight(self, enemy, size=1, on_victory=None, **options):
        fights.append(dict(options, enemy=enemy, size=size))
        if result == "victory" and on_victory:
            on_victory()
        return result
    monkeypatch.setattr(PYRPG, "fight", fake_fight)
    return fights


# --- prices and Bound ----------------------------------------------------------------------------

def test_food_has_its_own_prices_and_soup_is_always_200():
    assert get_item_price("Nuts") == 3 and get_item_price("Sausage") == 10
    assert get_item_price("Soup") == 200
    assert get_item_price("Dagger") == 22            # everything else is still priced by Rarity


def test_what_is_left_of_a_sandwich_is_bound():
    for name in ("Half sandwich", "Quarter sandwich", "Small bomb"):
        assert is_bound(name) and get_item_price(name) == 0
    assert not is_bound("Sandwich")
    sold_or_dropped = {name for name, _ in get_buyable_items() + get_droppable_items()}
    assert not sold_or_dropped & {"Half sandwich", "Quarter sandwich"}


def test_bound_items_say_so_in_your_loot(capsys):
    game = make_game(loot=["Half sandwich"])
    assert game._stack_label("Half sandwich", 1) == "Half sandwich [bound]"
    game._print_item_stats("Half sandwich")
    assert "Bound: can't be dropped, bought or sold." in capsys.readouterr().out


def test_coffee_beans_are_a_shop_item_and_food_drops():
    assert "Coffee beans" in [name for name, _ in get_buyable_items()]
    dropped = [name for name, _ in get_droppable_items()]
    assert {"Mushroom", "Rotten food", "Banana"} <= set(dropped)
    assert "Sausage" not in dropped and "Soup" not in dropped


# --- eating --------------------------------------------------------------------------------------

def test_every_third_sausage_is_a_point_of_strength(capsys):
    game = make_game(loot=["Sausage"] * 3)
    for _ in range(2):
        assert game.use_item_outside_combat("Sausage")
    assert game.player_data.hp == 20 + 14 - 4           # 7 HP each, capped at max HP 30
    assert game.player_data.stats["Strength"] == 5
    game.use_item_outside_combat("Sausage")
    assert game.player_data.stats["Strength"] == 6
    assert game.player_data.loot == []
    assert "Strength +1!" in capsys.readouterr().out


def test_a_sandwich_is_three_meals():
    game = make_game(loot=["Sandwich"], hp=1, mana=0)
    game.use_item_outside_combat("Sandwich")
    assert game.player_data.loot == ["Half sandwich"]
    game.use_item_outside_combat("Half sandwich")
    assert game.player_data.loot == ["Quarter sandwich"]
    game.use_item_outside_combat("Quarter sandwich")
    assert game.player_data.loot == []
    assert game.player_data.hp == 16 and game.player_data.mana == 15


def test_two_soups_make_a_point_in_everything_but_charisma():
    game = make_game(loot=["Soup", "Soup"], hp=30, max_hp=30)
    game.use_item_outside_combat("Soup")
    assert game.player_data.stats == STATS              # a half each: nothing whole yet
    assert game.player_data.bonus_hp == 2
    game.use_item_outside_combat("Soup")
    stats = game.player_data.stats
    assert all(stats[stat] == STATS[stat] + 1 for stat in STATS if stat != "Charisma")
    assert stats["Charisma"] == 0
    assert game.player_data.bonus_hp == 4
    # Str 6, Def 6 at level 1: 3 + 5.7 + 15 + 10 = 33, + 4 from the soups; the cap moves, no free heal
    assert game.player_data.max_hp == 37 and game.player_data.hp == 30


def test_food_is_plain_math_on_negative_stats_too():
    game = make_game(loot=["Soup", "Soup"], stats=dict(STATS, Strength=-5))
    game.use_item_outside_combat("Soup")
    game.use_item_outside_combat("Soup")
    assert game.player_data.stats["Strength"] == -4


def test_rotten_food_adds_up_to_whole_points():
    game = make_game(loot=["Rotten food"] * 4)
    for _ in range(3):
        game.use_item_outside_combat("Rotten food")
    assert game.player_data.stats["Strength"] == 5      # -0.9: not a whole point yet
    game.use_item_outside_combat("Rotten food")
    assert game.player_data.stats["Strength"] == 4 and game.player_data.stats["Charisma"] == -1


def test_a_giant_egg_heals_half_and_makes_you_big_and_slow_for_3_depths(monkeypatch):
    game = make_game(loot=["Giant egg"], hp=1, max_hp=30, stats=dict(STATS, Strength=10, Agility=10))
    game.use_item_outside_combat("Giant egg")
    assert game.player_data.hp == 16
    stats = game._effective_stats()
    assert stats["Strength"] == 15 and stats["Agility"] == 5
    monkeypatch.setattr(game, "passive_encounter", lambda: True)
    for _ in range(3):
        game.explore()
    assert game._effective_stats()["Strength"] == 10 and game.player_data.effects == []


def test_coffee_beans_and_combat_only(capsys):
    game = make_game(loot=["Coffee beans"])
    assert not game.use_item_outside_combat("Coffee beans")
    assert game.player_data.loot == ["Coffee beans"]
    assert "only be used in combat" in capsys.readouterr().out


def test_mushrooms_roll_an_effect_and_a_cooks_mushroom_only_good_ones():
    assert set(consumables.COOKS_MUSHROOM_EFFECTS) == {"heal", "feast", "mana"}
    assert {"confused", "high"} <= set(consumables.MUSHROOM_EFFECTS)

    class Rigged:
        def __init__(self, effect):
            self.effect = effect

        def choices(self, population, weights, k):
            assert self.effect in population
            return [self.effect]

    state = {}
    assert consumables.eat("Mushroom", state, Rigged("heal"))["hp"] == 4
    assert consumables.eat("Mushroom", state, Rigged("mana"))["mana"] == 7
    assert consumables.eat("Mushroom", state, Rigged("feast"))["hp_share"] == 1
    consumables.eat("Mushroom", state, Rigged("confused"))
    consumables.eat("Mushroom", state, Rigged("high"))
    assert state["food"] == {"confused": True, "high": 3}


def test_being_high_can_walk_you_backwards_three_times(monkeypatch, capsys):
    game = make_game(distance=10, item_state={"food": {"high": 3}})
    monkeypatch.setattr(game, "passive_encounter", lambda: True)
    rolls(monkeypatch, __import__("game.pyrpg").pyrpg, 1)        # the 50% always hits
    for _ in range(3):
        game.explore()
    assert game.player_data.distance == 7
    assert "high" not in game.player_data.item_state["food"]
    game.explore()
    assert game.player_data.distance == 8                         # sober again


def test_eating_bananas_unlocks_the_monkey():
    game = make_game(loot=["Banana"] * 4, mana=0)
    assert not is_unlocked("enemy:Monkey")
    for _ in range(4):
        game.use_item_outside_combat("Banana")
    assert game.player_data.mana == 20                            # 6 each, capped at max mana
    assert is_unlocked("enemy:Monkey")


def test_untouched_saves_get_no_food_state():
    game = make_game()
    game._settle_food()
    assert game.player_data.item_state == {}


# --- food in a fight -----------------------------------------------------------------------------

def fighter(**overrides):
    defaults = dict(name="T", role="warrior", level=1, hp=30, stats=dict(STATS), max_hp=30)
    defaults.update(overrides)
    return PlayerData(**defaults)


def test_a_banana_in_a_fight_leaves_one_peel(monkeypatch, capsys):
    combat = Combat(fighter(loot=["Banana", "Banana"], mana=0), "Bandit")
    replies(monkeypatch, "1")
    assert combat.use_item() == "end_turn"
    assert combat.player.current_mana == 6 and combat.banana_peel
    replies(monkeypatch, "1")
    combat.use_item()
    assert capsys.readouterr().out.count("toss the peel") == 1    # only one at a time
    assert combat.consumed == {"Banana": 2}


def test_an_enemy_slips_on_the_peel_by_its_luck(monkeypatch, capsys):
    assert consumables.slip_chance(0) == 30 and consumables.slip_chance(-40) == 60
    assert consumables.slip_chance(50) == 5
    assert consumables.peel_damage(20) == 6 and consumables.peel_damage(200) == 20

    combat = Combat(fighter(), "Bandit")                          # 20 HP
    combat.banana_peel = True
    monkeypatch.setattr("combat.combat.random.uniform", lambda a, b: 0)
    combat._slips_on_peel(combat.enemies[0])
    assert combat.enemies[0].hp == 14 and not combat.banana_peel
    assert "slips on the banana peel" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["Wraith", "Bat", "Harpy", "Death"])
def test_no_feet_no_slipping(monkeypatch, name):
    assert not consumables.can_slip(name)
    combat = Combat(fighter(), "Bat")
    combat.banana_peel = True
    monkeypatch.setattr("combat.combat.random.uniform", lambda a, b: 0)
    combat._slips_on_peel(combat.enemies[0])
    assert combat.banana_peel and combat.enemies[0].hp == combat.enemies[0].max_hp


def test_the_cockatrice_has_feet():
    assert consumables.can_slip("Cockatrice")


def test_coffee_beans_give_agility_for_the_fight_only(monkeypatch):
    pd = fighter(loot=["Coffee beans"])
    combat = Combat(pd, "Bandit")
    replies(monkeypatch, "1")
    assert combat.use_item() == "end_turn"
    assert combat.player.stats["Agility"] == 7
    combat.combat_ongoing = False
    combat.run_combat()
    assert combat.player.stats["Agility"] == 5 and combat.player.base_stats["Agility"] == 5


def test_a_sausage_in_a_fight_pays_its_strength_afterwards(monkeypatch):
    game = make_game(loot=["Sausage"], item_state={"food": {"sausages": 2}})

    def fake_combat(pd, enemy, size, **_):
        combat = Combat(pd, enemy)
        replies(monkeypatch, "1")
        combat.use_item()
        pd.loot, pd.item_state = combat.player.loot, combat.player.item_state
        return "fled", pd.hp, pd.mana
    monkeypatch.setattr("game.pyrpg.start_combat", fake_combat)
    game.fight("Bandit")
    assert game.player_data.stats["Strength"] == 6 and game.player_data.loot == []


def test_confused_attacks_go_anywhere_and_it_wears_off_with_the_fight(monkeypatch, capsys):
    pd = fighter(item_state={"food": {"confused": True}})
    combat = Combat(pd, "Bandit", group_size=2)
    monkeypatch.setattr("combat.combat.random.randint", lambda a, b: 1)       # hit yourself
    assert combat._confused_swing(0, 10) == "done"
    assert combat.player.current_hp == 25
    monkeypatch.setattr("combat.combat.random.randint", lambda a, b: 20)      # miss
    assert combat._confused_swing(0, 10) == "done"
    monkeypatch.setattr("combat.combat.random.randint", lambda a, b: 50)      # the other one
    assert combat._confused_swing(0, 10) == 1
    monkeypatch.setattr("combat.combat.random.randint", lambda a, b: 90)      # a normal swing
    assert combat._confused_swing(0, 10) is None
    combat.combat_ongoing = False
    combat.run_combat()
    assert "confused" not in combat.player.item_state["food"]


def test_a_clear_head_swings_normally():
    assert Combat(fighter(), "Bandit")._confused_swing(0, 10) is None


def test_an_ambush_puts_you_first_whatever_their_speed():
    combat = Combat(fighter(), "Goblin", group_size=2, ambush=True)           # Speed 60
    assert combat.turn_order[0] == ("player", None)
    assert Combat(fighter(), "Goblin", surprise=True).turn_order[0][0] == "enemy"


def test_punching_a_cactus_hurts(capsys):
    combat = Combat(fighter(), "Cactuseer")
    combat._hit_enemy(combat.enemies[0], 20, "physical")
    assert combat.player.current_hp == 30 - 6                                 # 30% of the flat 20
    combat._hit_enemy(combat.enemies[0], 20, "spell")
    assert combat.player.current_hp == 24                                     # spells aren't reflected


# --- the cook --------------------------------------------------------------------------------------

@pytest.fixture
def plain_cook(monkeypatch):
    monkeypatch.setattr(encounters, "cook_wares", lambda: list(encounters.COOK_WARES))


def test_a_cook_sells_food_even_at_full_hp(monkeypatch, plain_cook):
    game = make_game(hp=30, max_hp=30, gold=100)
    replies(monkeypatch, "2", "0", "")                            # a Sausage, leave
    assert cook(game, COOK) == 0
    assert game.player_data.loot == ["Sausage"] and game.player_data.gold == 90


def test_nuts_only_come_in_pairs(monkeypatch, plain_cook, capsys):
    game = make_game(gold=100)
    nuts = str(encounters.COOK_WARES.index("Nuts") + 2)
    replies(monkeypatch, nuts, "3", nuts, "4", "0", "")           # 3 is refused, 4 is fine
    cook(game, COOK)
    assert game.player_data.loot == ["Nuts"] * 4 and game.player_data.gold == 88
    assert "Nuts only come in pairs." in capsys.readouterr().out


def test_ask_nuts_limits(monkeypatch):
    replies(monkeypatch, "10")
    assert ask_nuts(100, 3, 10) == 10
    replies(monkeypatch, "8")
    assert ask_nuts(20, 3, 10) == 0                               # 20 gold buys 6 at most
    assert ask_nuts(5, 3, 10) == 0                                # can't afford a pair
    assert ask_nuts(100, 3, 1) == 0                               # one lonely nut left: not for sale


def test_a_giant_egg_takes_40_percent_off_everything_but_the_soup(monkeypatch, plain_cook):
    game = make_game(hp=10, max_hp=30, gold=300, loot=["Giant egg"])
    soup = str(encounters.COOK_WARES.index("Soup") + 2)
    replies(monkeypatch, "e", "2", soup, "1", "10", "0", "")      # egg, Sausage, Soup, a 10 HP meal
    assert cook(game, COOK) == 10
    assert "Giant egg" not in game.player_data.loot
    # Sausage 10 -> 6, Soup stays 200, the meal 1.9 -> 1.14 gold per HP
    assert game.player_data.gold == 300 - 6 - 200 - int(10 * 1.9 * 0.6)
    assert cook_price(game, COOK, "Soup", discounted=True) == 200


def test_charisma_moves_cook_prices_but_never_the_soup():
    game = make_game(stats=dict(STATS, Charisma=100))
    pretty = dict(COOK, Charisma_effect="yes")
    assert cook_price(game, pretty, "Sandwich") < 18
    assert cook_price(game, pretty, "Soup") == 200


def test_rotten_food_is_only_sometimes_on_the_counter(monkeypatch):
    rolls(monkeypatch, encounters, 1)
    assert "Rotten food" in encounters.cook_wares()
    rolls(monkeypatch, encounters, 100)
    assert "Rotten food" not in encounters.cook_wares()


# --- merchants and the shop: potions in 5 and 6 -----------------------------------------------------

def test_merchants_keep_potions_in_slots_5_and_6_and_never_run_out(monkeypatch):
    stock = [("Dagger", 22), ("Bomb", 15), ("Timer", 32), ("Scroll", 26), ("Iron sword", 22), ("Nuts", 3)]
    monkeypatch.setattr(encounters, "merchant_stock", lambda: list(stock))
    game = make_game(gold=200)
    replies(monkeypatch, "5", "5", "6", "7", "0")
    merchant(game, MERCHANT)
    assert game.player_data.loot == ["Health potion", "Health potion", "Mana potion", "Iron sword"]


def test_merchants_sell_nuts_from_a_stock_of_10_in_pairs(monkeypatch, capsys):
    monkeypatch.setattr(encounters, "merchant_stock", lambda: [("Nuts", 3)])
    game = make_game(gold=200)
    replies(monkeypatch, "1", "10", "1", "0")                     # all ten, then it's sold out
    merchant(game, MERCHANT)
    assert game.player_data.loot == ["Nuts"] * 10 and game.player_data.gold == 170
    assert "already sold" in capsys.readouterr().out


def test_the_shop_has_potions_in_5_and_6_and_rerolls_on_7(monkeypatch, capsys):
    game = make_game(gold=100, in_town=True)
    monkeypatch.setattr(game, "_roll_shop_stock", lambda: [("Dagger", 22)] * 4)
    replies(monkeypatch, "5", "", "6", "", "7", "", "0")
    game.shop()
    assert game.player_data.loot == ["Health potion", "Mana potion"]
    assert game.player_data.gold == 100 - 15 - 15 - 5
    assert "You reroll the shop's stock." in capsys.readouterr().out


# --- events ----------------------------------------------------------------------------------------

def test_every_new_event_is_in_the_csv_with_a_handler():
    rows = {row["Description"]: row for row in encounters.get_encounters()}
    for name in ("A race", "A quiet clearing", "An enemy in the distance", "Hidden trap door", "Giant nest"):
        assert encounters.handler(rows[name]) is not None


def test_winning_the_race_pays_and_losing_it_costs_charisma(monkeypatch):
    assert adventures.stat_chance(5) == 55 and adventures.stat_chance(100) == 85
    assert adventures.stat_chance(-50) == 15

    game = make_game()
    rolls(monkeypatch, adventures, 1)
    monkeypatch.setattr(adventures.random, "random", lambda: 0.9)
    replies(monkeypatch, "y")
    assert race(game, {}) == "won" and game.player_data.loot == ["Sandwich"]

    rolls(monkeypatch, adventures, 100)
    replies(monkeypatch, "y")
    assert race(game, {}) == "lost"
    assert game.player_data.stats["Charisma"] == -1

    replies(monkeypatch, "n")
    assert race(game, {}) is None and game.player_data.stats["Charisma"] == -1


@pytest.mark.parametrize("share, hp", [(0.15, 4), (0.30, 9), (1.0, 30)])
def test_the_clearing_always_lets_you_rest_but_how_well_is_a_gamble(monkeypatch, share, hp):
    game = make_game(hp=1, max_hp=30, mana=0)
    monkeypatch.setattr(adventures.random, "choices", lambda *a, **k: [share])
    rested = []
    game.events.on("rested", lambda: rested.append(1))
    replies(monkeypatch, "y")
    assert quiet_clearing(game, {}) == share
    assert game.player_data.hp == min(30, 1 + hp) and rested == [1]


def test_a_trap_door_is_a_shortcut_or_a_basement(monkeypatch):
    game = make_game(distance=10, depth_reached=10)
    monkeypatch.setattr(adventures.random, "choices", lambda *a, **k: ["shortcut"])
    rolls(monkeypatch, adventures, 3)
    replies(monkeypatch, "y")
    assert trap_door(game, TRAP_DOOR) == "shortcut"
    assert game.player_data.distance == 13 and game.player_data.depth_reached == 13

    fights = record_fights(monkeypatch)
    monkeypatch.setattr(adventures.random, "choices", lambda *a, **k: ["basement"])
    monkeypatch.setattr(PYRPG, "open_chest", lambda self: game.player_data.loot.append("chest"))
    replies(monkeypatch, "y")
    assert trap_door(game, TRAP_DOOR) == "victory"
    assert fights[0]["enemy"] == "Bear" and game.player_data.loot == ["chest"]


def test_the_nest_gives_eggs_once(monkeypatch):
    game = make_game(distance=12)
    assert eligible(game, NEST)
    replies(monkeypatch, "n")
    assert giant_nest(game, NEST) is None and eligible(game, NEST)      # not trying doesn't use it up

    rolls(monkeypatch, adventures, 1)
    replies(monkeypatch, "y")
    assert giant_nest(game, NEST) == "eggs"
    assert game.player_data.loot == ["Giant egg", "Giant egg"]
    assert not eligible(game, NEST)                                     # one time, climbed or failed


def test_a_failed_climb_brings_the_mother_home(monkeypatch):
    game = make_game(distance=12)
    fights = record_fights(monkeypatch)
    answers = iter([100, 1])                                            # the climb fails, she comes
    monkeypatch.setattr(adventures.random, "randint", lambda a, b: next(answers))
    replies(monkeypatch, "y")
    assert giant_nest(game, NEST) == "victory"
    assert fights == [{"enemy": "Cockatrice", "size": 1, "surprise": True}]
    assert game.player_data.loot == ["Giant egg", "Giant egg"]          # beating her still gets the eggs
    assert not eligible(game, NEST)


def test_spotting_an_enemy_first(monkeypatch):
    game = make_game(distance=5)
    fights = record_fights(monkeypatch)
    monkeypatch.setattr(adventures, "get_encounter_enemy", lambda power, depth: "Wolf")
    monkeypatch.setattr("combat.combat.roll_group_size", lambda depth=0: 1)

    rolls(monkeypatch, adventures, 1)                                   # every check passes
    replies(monkeypatch, "1")
    distant_enemy(game, {})
    replies(monkeypatch, "2")
    assert distant_enemy(game, {}) == "sneaked"
    rolls(monkeypatch, adventures, 100)                                 # every check fails
    replies(monkeypatch, "1")
    distant_enemy(game, {})
    replies(monkeypatch, "2")
    distant_enemy(game, {})
    assert [(f.get("ambush", False), f.get("surprise", False)) for f in fights] == [
        (True, False), (False, False), (False, True)]


# --- enemies ---------------------------------------------------------------------------------------

def test_the_nerfs_and_the_new_enemies_are_in():
    assert get_enemy_stats("Troll")["HP"] == 115 and get_enemy_stats("Wolf")["Attack"] == 15
    assert get_enemy_stats("Cactuseer")["Defense"] == -20
    assert get_enemy_stats("Shroomling")["Corruption"] == 1


def test_the_cockatrice_only_comes_from_her_nest_and_the_monkey_once_unlocked():
    names = [name for name, _ in get_encounter_weights(60, 20)]
    assert "Cockatrice" not in names and "Monkey" not in names
    assert "Cactuseer" in names and "Shroomling" in names


def test_monkeys_and_shroomlings_carry_their_snack(monkeypatch):
    game = make_game()
    rolls(monkeypatch, __import__("game.pyrpg").pyrpg, 1)
    game._roll_enemy_drop("Monkey")
    game._roll_enemy_drop("Shroomling")
    game._roll_enemy_drop("Wolf")
    assert game.player_data.loot == ["Banana", "Mushroom"]


def test_checking_food_says_what_it_does(capsys):
    make_game()._print_item_stats("Sausage")
    assert "Heals 7 HP. Every third one you eat: +1 Strength for good." in capsys.readouterr().out
    for name in consumables.FOODS:
        assert consumables.describe(name), name


# --- your own lists: potions are 5 and 6 there too ---------------------------------------------------

def test_potions_are_5_and_6_in_your_loot_when_there_is_enough_else():
    names = ["Mana potion", "Bomb", "Health potion", "Nuts", "Dagger", "Timer", "Scroll"]
    assert list(consumables.numbered(names).values()) == ["Bomb", "Nuts", "Dagger", "Timer", "Health potion",
                                                          "Mana potion", "Scroll"]
    assert consumables.numbered(["Mana potion", *"abcdef"])[6] == "Mana potion"


def test_with_fewer_items_potions_come_last_without_gaps():
    assert consumables.numbered(["Mana potion", "Health potion", "Bomb"]) == {
        1: "Bomb", 2: "Health potion", 3: "Mana potion"}
    assert consumables.numbered(["Mana potion"]) == {1: "Mana potion"}
    assert list(consumables.numbered(list("abcdef"))) == [1, 2, 3, 4, 5, 6]


def test_the_loot_menu_uses_the_potion_numbers(monkeypatch, capsys):
    game = make_game(loot=["Health potion", "Bomb", "Nuts", "Timer", "Dagger", "Scroll"])
    replies(monkeypatch, "c5", "", "5", "", "0")
    game.manage_loot()
    assert "[5] Health potion" in capsys.readouterr().out
    assert "Health potion" not in game.player_data.loot


def test_fights_use_the_potion_numbers(monkeypatch):
    combat = Combat(make_game(loot=["Mana potion", "Nuts"]).player_data, "Slime")
    replies(monkeypatch, "3", "2")
    assert combat.use_item() is None
    assert combat.use_item() == "end_turn" and combat.player.loot == ["Nuts"]


def test_selling_uses_the_potion_numbers(monkeypatch):
    game = make_game(loot=["Mana potion", "Dagger"])
    replies(monkeypatch, "3", "2")
    assert encounters._sell_to_merchant(game) is None
    assert encounters._sell_to_merchant(game) == ("Mana potion", 1)
