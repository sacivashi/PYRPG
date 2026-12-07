from util.file_io import get_data, read_csv
import random

# Encounter weighting. Each enemy has a "threat" score — HP and Attack in full, other stats
# scaled down, so a fast/lucky-but-fragile enemy (e.g. Goblin: 60 Speed, 50 Luck, only 10 HP)
# doesn't read as more dangerous than its HP/Attack actually make it. This is deliberately
# separate from get_enemy_difficulty(), which EXP uses and counts every stat equally.
# Threat is compared to a target scaled from the player's power: enemies near the target are
# the most likely, tougher ones fall off fast (but never to zero, so a rare out-of-depth fight
# can still happen), and weaker ones fade more gently.
THREAT_WEIGHTS = {'HP': 1.0, 'Attack': 1.0, 'Defense': 0.5, 'Speed': 0.3, 'Luck': 0.3, 'Corruption': 0.5}
ENCOUNTER_TARGET_RATIO = 2.5   # target threat = player power * this (no depth given)
ENCOUNTER_SHARPNESS = 4        # how quickly odds drop for enemies tougher than the target
MIN_WEAK_WEIGHT = 0.2          # floor for enemies far below the target
MIN_ENCOUNTER_WEIGHT = 0.001   # floor for everything, so weights never all collapse to 0

# v1.0: depth shifts the target too — shallow trips lean easy, deep ones lean hard.
# (first depth, last depth, ratio at first, ratio at last): the ratio ramps linearly across the
# tier. Past the last tier's end it stays at that tier's final ratio.
DEPTH_TARGET_RATIOS = [
    (1, 5, 0.25, 0.75),    # 1-5: easier for you to defeat
    (6, 10, 0.75, 1.2),    # 6-10: a mix of easy and somewhat tougher
    (11, 15, 1.2, 2.0),    # 11-15: tougher to medium
    (16, 20, 2.0, 2.5),    # 16-20: medium to hard
    (21, 50, 2.5, 3.5),    # 21+: hard to insane (the depth 50+ stat buff takes over from there)
]

DEATH = "Death"
DEATH_START_DEPTH = 100        # min(100, depth - 99)% chance any encounter at 100+ is Death
# Never in the weighted pool: Death only comes through the depth roll, and quest enemies only
# through the quest that spawns them (quests.csv `spawn`)
NEVER_RANDOM_ENEMIES = {"death", "priest", "townfolk", "mimic", "guard", "cockatrice"}  # quest, encounter and event only
DEPTH_BUFF_START = 50          # past this, every positive enemy stat gets +(depth - 50)


def encounter_target_ratio(depth):
    for first, last, start_ratio, end_ratio in DEPTH_TARGET_RATIOS:
        if depth <= last:
            if last == first:
                return start_ratio
            progress = max(0, depth - first) / (last - first)
            return start_ratio + (end_ratio - start_ratio) * progress
    return DEPTH_TARGET_RATIOS[-1][3]


def death_chance(depth):
    """% chance an encounter is Death: min(100, depth - 99) from depth 100 on"""
    return min(100, depth - (DEATH_START_DEPTH - 1)) if depth >= DEATH_START_DEPTH else 0


def apply_depth_buff(enemy_stats, depth):
    """Past depth 50, every stat above 0 grows by depth - 50. Negative and zero stats are left
    alone, so negative-stat mechanics and corruption-free enemies stay as designed."""
    if depth <= DEPTH_BUFF_START or enemy_stats["Name"].lower() in NEVER_RANDOM_ENEMIES:
        return enemy_stats
    bonus = depth - DEPTH_BUFF_START
    return {k: (v + bonus if k != "Name" and isinstance(v, int) and v > 0 else v) for k, v in enemy_stats.items()}


def get_enemy_names():
    return random.choice([row["Name"] for row in read_csv(get_data("enemies_csv"))])


def _parse_enemy_row(row):
    """Name stays a string; every other column becomes an int where it is one"""
    return {column: value.strip() if column == "Name" or not value.strip().lstrip('-').isdigit()
            else int(value.strip())
            for column, value in row.items()}


def get_enemy_stats(name):
    for row in read_csv(get_data("enemies_csv")):
        if row["Name"].lower() == name.lower():
            return _parse_enemy_row(row)
    return None


def get_enemy_difficulty(enemy_stats):
    """Sum of the enemy's absolute stats (Name excluded). Drives EXP — every stat counts equally."""
    return sum(abs(int(v)) for k, v in enemy_stats.items() if k != 'Name')


def effective_attack(attack):
    """What an Attack value is really worth per turn. -Attack enemies deal max(0, 15 + atk) and
    always leech max(5, abs(atk) * 0.46) on top (DamageCalculator.calculate_enemy_damage) — and the
    leech heals them by the same amount, so it counts twice. A Bat's -5 Attack is worth 20, not 5."""
    if attack >= 0:
        return attack
    return max(0, 15 + attack) + 2 * max(5, abs(attack) * 0.46)


def get_enemy_threat(enemy_stats):
    """Weighted danger score (see THREAT_WEIGHTS above). Drives encounter matching only."""
    return sum((effective_attack(int(v)) if k == 'Attack' else abs(int(v))) * THREAT_WEIGHTS.get(k, 1.0)
               for k, v in enemy_stats.items() if k != 'Name')


def get_encounter_weight(threat, player_power, target_ratio=ENCOUNTER_TARGET_RATIO):
    """Relative chance of meeting an enemy of this threat level, given the player's power."""
    target = max(1, player_power * target_ratio)
    ratio = threat / target
    if ratio <= 1:
        weight = max(MIN_WEAK_WEIGHT, ratio)
    else:
        weight = 1 / (1 + ((ratio - 1) * ENCOUNTER_SHARPNESS) ** 2)
    return max(MIN_ENCOUNTER_WEIGHT, weight)


def get_encounter_weights(player_power, depth=None):
    """[(name, weight), ...] for every randomly-encounterable (and unlocked) enemy, reading the CSV once.
    With a depth, the target ratio comes from DEPTH_TARGET_RATIOS instead of the flat default."""
    from unlocks.unlocks import locked_names
    target_ratio = ENCOUNTER_TARGET_RATIO if depth is None else encounter_target_ratio(depth)
    locked = locked_names("enemy")  # v1.0.7: enemies you haven't unlocked yet never show up
    weights = []
    for row in read_csv(get_data("enemies_csv")):
        if row["Name"].lower() in NEVER_RANDOM_ENEMIES or row["Name"].lower() in locked:
            continue
        stats = _parse_enemy_row(row)
        weights.append((stats["Name"], get_encounter_weight(get_enemy_threat(stats), player_power, target_ratio)))
    return weights


def get_encounter_enemy(player_power, depth=None):
    """Pick a random enemy, weighted toward ones that suit the player's power (and depth, if given).
    From depth 100 on, Death can claim the encounter before the weighted pick happens."""
    if depth is not None and random.randint(1, 100) <= death_chance(depth):
        return DEATH
    names, weights = zip(*get_encounter_weights(player_power, depth))
    return random.choices(names, weights=weights, k=1)[0]
