"""Potions and food (v1.1.2): what eating or drinking something does.

eat() works the same in and out of combat: it returns what the bite restores and writes anything
that lasts (sausages eaten, stat gains still owed, being confused or "high") into `item_state`,
the one thing both the game and a fight carry. The caller applies the HP/mana to whoever ate.

Stat changes from food are plain math and can be fractions (Soup +0.5, Rotten food -0.3), so they
add up in item_state until a whole point is owed: settle() hands those out.
"""
import random

from items.items_data import STAT_COLUMNS
from util.charisma import CHARISMA

# --- potions ------------------------------------------------------------------------------------
POTION_MIN = 15
POTION_MISSING_SHARE = 0.45


def potion_amount(current, maximum):
    """max(15, missing * 0.45): a potion is worth more the more you're missing"""
    return max(POTION_MIN, round((maximum - current) * POTION_MISSING_SHARE))


# --- food ---------------------------------------------------------------------------------------
FOOD_STATE = "food"           # item_state key: {"sausages": 2, "owed": {"Strength": 0.5}, "confused": True, "high": 3}
SAUSAGES_PER_STRENGTH = 3
SOUP_MAX_HP = 2
MAX_HP = "max_hp"             # an "owed" key next to the stats: permanent max HP (PlayerData.bonus_hp)
HIGH_EXPLORES = 3             # being "high": your next 3 explores may take you a step back
HIGH_STEP_BACK_CHANCE = 50    # % each
EGG_EXPLORES = 3              # Giant egg: Strength x1.5, Agility x0.5 for the next 3 depths

# name -> what one restores. hp/mana are flat, hp_share is a share of max HP, `becomes` is what's
# left in your loot afterwards, `stats` are permanent changes (owed until they add up to a whole).
FOODS = {
    "sausage": {"hp": 7},
    "sandwich": {"hp": 5, "mana": 5, "becomes": "Half sandwich"},
    "half sandwich": {"hp": 5, "mana": 5, "becomes": "Quarter sandwich"},
    "quarter sandwich": {"hp": 5, "mana": 5},
    "banana": {"mana": 6},
    "mushroom": {},
    "cook's mushroom": {},
    "coffee beans": {},
    "giant egg": {"hp_share": 0.5},
    "soup": {"stats": {**{stat: 0.5 for stat in STAT_COLUMNS}, MAX_HP: SOUP_MAX_HP}},
    "rotten food": {"stats": {"Strength": -0.3, CHARISMA: -0.3}},
}
COMBAT_ONLY = {"coffee beans"}
# Not in a fight: they change who you are, which a fight would undo (or need the road, like the egg)
OUTSIDE_ONLY = {"giant egg", "soup", "rotten food"}
COMBAT_FOODS = [name for name in FOODS if name not in OUTSIDE_ONLY]
COFFEE_AGILITY = 2

# Mushroom effects -> weights. A cook's mushroom only ever rolls the good ones.
MUSHROOM_EFFECTS = {"heal": 30, "feast": 10, "mana": 25, "confused": 20, "high": 15}
COOKS_MUSHROOM_EFFECTS = {"heal": 40, "feast": 20, "mana": 40}
MUSHROOM_HEAL = 4
MUSHROOM_MANA = 7

# Confused (a bad mushroom): what a physical attack does instead, as % of attacks, for one fight
CONFUSED_HIT_SELF = 15
CONFUSED_MISS = 20
CONFUSED_WRONG_TARGET = 25    # only with another enemy standing
CONFUSED_SELF_DAMAGE = 0.5    # of the hit, searing

# Banana peels
PEEL_DAMAGE_CAP = 20
PEEL_DAMAGE_SHARE = 0.30
# ghosts, flyers and Death: nothing to slip with
NO_FEET = {"banshee", "wraith", "wisp", "bat", "bee swarm", "fairy", "harpy", "dragon", "death"}


# What "check this item" says about something you use instead of wear (lowercase names)
DESCRIPTIONS = {
    "health potion": "Restores max(15, 45% of your missing HP).",
    "mana potion": "Restores max(15, 45% of your missing mana).",
    "nuts": "Heals 5 HP.",
    "sausage": "Heals 7 HP. Every third one you eat: +1 Strength for good.",
    "sandwich": "Heals 5 HP and 5 mana. Leaves a Half sandwich.",
    "half sandwich": "Heals 5 HP and 5 mana. Leaves a Quarter sandwich.",
    "quarter sandwich": "Heals 5 HP and 5 mana.",
    "banana": "Restores 6 mana. Eaten in a fight it leaves a peel an enemy may slip on.",
    "mushroom": "Who knows? Might heal 4 HP, heal you fully, restore 7 mana... or leave you confused, or high.",
    "cook's mushroom": "Picked by someone who knows: heals 4 HP, heals you fully, or restores 7 mana.",
    "coffee beans": "In a fight only: +2 Agility until it ends.",
    "giant egg": "Heals half your max HP, then Strength x1.5 and Agility x0.5 for 3 steps deeper. "
                 "Or hand it to a cook for 40% off.",
    "soup": "+0.5 to every stat but Charisma (two soups make a full +1) and +2 max HP, for good. Not in a fight.",
    "rotten food": "-0.3 Strength and -0.3 Charisma, for good. Not in a fight.",
    "bomb": "In a fight: 35 damage to every enemy.",
    "small bomb": "In a fight: max(7, your level x 1.8) searing damage to one enemy.",
    "timer": "In a fight: act again right away. 6 turns before it works again.",
    "dice machine": "In a fight: rolls 1 to 6 damage onto every enemy, up to 6 times a fight.",
    "voucher": "15% off your next purchase at the town shop.",
    "prayer card": "A random boon... or a curse.",
}


def describe(item_name):
    return DESCRIPTIONS.get(item_name.lower())


def is_food(item_name):
    return item_name.lower() in FOODS


def food_state(item_state):
    return item_state.setdefault(FOOD_STATE, {})


def eat(item_name, item_state, rng=random):
    """Eat one. Returns {"hp", "mana", "hp_share", "becomes", "effect", "lines"}: `effect` is a
    mushroom's roll ("heal", "feast", "mana", "confused", "high") or None, `lines` what to say."""
    key = item_name.lower()
    food = FOODS[key]
    state = food_state(item_state)
    outcome = {"hp": food.get("hp", 0), "mana": food.get("mana", 0), "hp_share": food.get("hp_share", 0),
               "becomes": food.get("becomes"), "effect": None, "lines": []}

    if key == "sausage":
        state["sausages"] = state.get("sausages", 0) + 1
        if state["sausages"] >= SAUSAGES_PER_STRENGTH:
            state["sausages"] = 0
            _owe(state, "Strength", 1)
            outcome["lines"].append("That's three sausages. You feel beefier.")
    if key in ("mushroom", "cook's mushroom"):
        table = COOKS_MUSHROOM_EFFECTS if key == "cook's mushroom" else MUSHROOM_EFFECTS
        effect = rng.choices(list(table), weights=list(table.values()), k=1)[0]
        outcome["effect"] = effect
        if effect == "heal":
            outcome["hp"] = MUSHROOM_HEAL
        elif effect == "feast":
            outcome["hp_share"] = 1
            outcome["lines"].append("Whatever that was, it was the good stuff. You feel brand new!")
        elif effect == "mana":
            outcome["mana"] = MUSHROOM_MANA
        elif effect == "confused":
            state["confused"] = True
            outcome["lines"].append("The world tilts. You're confused: your attacks may go anywhere this fight.")
        elif effect == "high":
            state["high"] = HIGH_EXPLORES
            outcome["lines"].append(f"Whoa. The colors. You're high: your next {HIGH_EXPLORES} steps deeper may go backwards.")
    for stat, amount in food.get("stats", {}).items():
        _owe(state, stat, amount)
    return outcome


def _owe(state, stat, amount):
    owed = state.setdefault("owed", {})
    owed[stat] = round(owed.get(stat, 0) + amount, 2)


def settle(item_state):
    """Hand out every whole point food has added up to: {stat: +1, "max_hp": +2, ...}. Fractions stay owed."""
    owed = item_state.get(FOOD_STATE, {}).get("owed", {})  # read-only: no food eaten, nothing added
    gains = {}
    for stat, amount in list(owed.items()):
        whole = int(amount)  # toward zero: -0.9 owes nothing yet, -1.2 owes -1
        if whole:
            gains[stat] = whole
            owed[stat] = round(amount - whole, 2)
        if not owed[stat]:
            del owed[stat]
    return gains


def egg_effects():
    """A Giant egg's kick: Strength x1.5 and Agility x0.5 for the next 3 depths (util/effects.py dicts)"""
    return [{"name": f"Giant egg ({stat})", "kind": "Food", "target": stat, "op": "*", "value": value,
             "left": EGG_EXPLORES, "ticks_on": ["explore"]}
            for stat, value in (("Strength", 1.5), ("Agility", 0.5))]


def can_slip(enemy_name):
    return enemy_name.lower() not in NO_FEET


def slip_chance(luck):
    """max(5, min(60, 30 - luck))% each time an enemy acts with a peel on the ground: the unlucky slip more"""
    return max(5, min(60, 30 - luck))


def peel_damage(max_hp):
    """min(20, max HP * 0.30) searing"""
    return min(PEEL_DAMAGE_CAP, max_hp * PEEL_DAMAGE_SHARE)


# --- loot numbers ----------------------------------------------------------------------------------

POTION_SLOTS = {"health potion": 5, "mana potion": 6}


def numbered(names):
    """{number: name} for a list of your items, in menu order, counting up without gaps. With enough
    other items the Health potion is 5 and the Mana potion 6, like in the shop; with fewer they
    come last."""
    ordered = [name for name in names if name.lower() not in POTION_SLOTS]
    potions = [name for name in names if name.lower() in POTION_SLOTS]
    for name in sorted(potions, key=lambda name: POTION_SLOTS[name.lower()]):
        ordered.insert(POTION_SLOTS[name.lower()] - 1, name)  # past the end = last
    return dict(enumerate(ordered, 1))
