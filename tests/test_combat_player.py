from combat.combat_player import Player
from players.player_data import PlayerData


def test_calculate_hp_normal_stats():
    # v1.1.2: level * 3 + abs(Str) * 0.95 + abs(Def) * 2.5 + 10 -> 3 + 9.5 + 25 + 10 = 47.5 -> 47
    stats = {'Strength': 10, 'Defense': 10}
    assert Player.calculate_hp(stats) == 47


def test_calculate_hp_at_zero_stats_is_the_base_plus_the_level():
    # no more 22 floor: 10 base + 3 per level
    stats = {'Strength': 0, 'Defense': 0}
    assert Player.calculate_hp(stats) == 13
    assert Player.calculate_hp(stats, level=5) == 25


def test_calculate_hp_uses_absolute_value_for_negative_stats():
    # Negative stats should contribute the same HP as their positive counterparts
    stats = {'Strength': -10, 'Defense': -10}
    assert Player.calculate_hp(stats) == 47


def test_max_hp_grows_with_level_and_soup():
    stats = {'Strength': 10, 'Defense': 10, 'Intelligence': 0}
    player = Player(PlayerData("T", "warrior", 4, None, stats, bonus_hp=4))
    assert player.max_hp == 47 + 3 * 3 + 4      # three more levels, two Soups


def test_player_data_round_trip_preserves_exp():
    # _do_save() wraps PlayerData into a Player then calls .player_data() again before
    # writing to disk. Any field Player doesn't explicitly carry through both steps
    # silently resets to its dataclass default on every save — this caught exactly
    # that bug for `exp` when it was first added.
    original = PlayerData(
        name='RoundTrip', role='mage', level=3, hp=20, max_hp=25,
        stats={'Strength': 4, 'Agility': 4, 'Intelligence': 12, 'Defense': 4, 'Magic': 6, 'Luck': 3},
        gold=50, loot=['Iron Sword'], equipped=None, exp=42.5,
    )

    round_tripped = Player(original).player_data()

    assert round_tripped.exp == 42.5
    assert round_tripped.gold == 50
    assert round_tripped.loot == ['Iron Sword']
