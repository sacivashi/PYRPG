"""Passive encounters (data/encounters.csv): everything you can run into out there that isn't just
a fight. explore() rolls one 25% of the time, return_to_town() rolls the town ones (Halt!).

What's eligible depends on the row's Depth (a number = that depth or deeper, `town` = only on the
way back to town), Charisma_req and HP_req (`<0`, `<=50%` of max HP, ...). Odds are weights among
whatever is eligible, except town rows, whose Odds are a straight % chance. Charisma sways the
odds of bad encounters (curses, thief merchants, Mimics): rarer the prettier you are."""
import random
import re

from adventures.adventures import ADVENTURES, parse_spawn, spawn_name
from items.consumables import numbered
from util.charisma import CHARISMA, charisma_range, odds_sway_percent
from util.file_io import get_data, read_csv

PASSIVE_ENCOUNTER_CHANCE = 25  # % of explores that bring a passive encounter instead of a fight
TOWN = "town"

# A hidden bad one: the row looks like its good sibling (a chest, a merchant) but has an enemy in it
DISGUISED_TYPES = {"Chest", "Merchant"}
BAD_TYPES = {"Curse"}

NOTICE_CAP = 45            # % — reached at 27 Intelligence
FINE_FLAVOR_CHANCE = 25    # % chance of a "seems fine" line when nothing was noticed


def get_encounters():
    return read_csv(get_data("encounters_csv"))


def is_bad(row):
    return row["Type"] in BAD_TYPES or (row["Type"] in DISGUISED_TYPES and bool(parse_spawn(row.get("Enemy_spawn"))))


_REQUIREMENT = re.compile(r"^(<=|>=|<|>|=)?\s*(-?\d+(?:\.\d+)?)\s*(%)?$")


def meets(requirement, value, whole=None):
    """'<0', '>=5', '<=50%' (of `whole`), '' (no requirement) -> does `value` pass?"""
    requirement = (requirement or "").strip()
    if not requirement:
        return True
    match = _REQUIREMENT.match(requirement)
    if not match:
        raise ValueError(f"Can't read the requirement {requirement!r}")
    op, number, percent = match.groups()
    limit = float(number) * (whole or 0) / 100 if percent else float(number)
    return {"<": value < limit, "<=": value <= limit, ">": value > limit,
            ">=": value >= limit, "=": value == limit, None: value == limit}[op]


def handler(row):
    """The function that runs this row, or None if that kind of encounter isn't built yet"""
    if row["Type"] in ("Adventure", "Event"):
        return ADVENTURES.get(row["Description"])
    return ENCOUNTER_TYPES.get(row["Type"])


def eligible(game, row, in_town=False):
    depth = (row.get("Depth") or "").strip().lower()
    if (depth == TOWN) != in_town:
        return False
    if not in_town and game.player_data.distance < int(depth or 0):
        return False
    pd = game.player_data
    from unlocks.unlocks import is_unlocked
    return (handler(row) is not None
            and row.get("Description") not in pd.seen_events  # one-time events (the Giant nest)
            and is_unlocked(f"event:{row.get('Description', '')}")
            and meets(row.get("Charisma_req"), game._charisma())
            and meets(row.get("HP_req"), pd.hp, pd.max_hp))


def weight(row, charisma):
    """The row's Odds, with bad encounters swayed by Charisma: up to 20% rarer, or likelier"""
    odds = float(row.get("Odds") or 0)
    if not is_bad(row):
        return odds
    sway = odds_sway_percent(charisma) / 100
    return odds * (1 - sway if charisma > 0 else 1 + sway)


def roll_wild_encounter(game):
    """25% of the time, one eligible wild encounter (weighted by Odds), otherwise None"""
    if random.randint(1, 100) > PASSIVE_ENCOUNTER_CHANCE:
        return None
    rows = [row for row in get_encounters() if eligible(game, row)]
    weights = [weight(row, game._charisma()) for row in rows]
    if not rows or sum(weights) <= 0:
        return None
    return random.choices(rows, weights=weights, k=1)[0]


def roll_town_encounter(game):
    """Each eligible town row gets its own Odds% roll, first hit wins"""
    for row in get_encounters():
        if eligible(game, row, in_town=True) and random.uniform(0, 100) < weight(row, game._charisma()):
            return row
    return None


def run_encounter(game, row):
    return handler(row)(game, row)


# --- first impressions: Intelligence can tell a bad encounter -------------------------------------

NOTICE_FLAVOR = {
    "Merchant": [
        "This merchant seems cheeky to me..",
        "I got that gut feeling I shouldn't trust this one.",
        "This merchant's eyes seem to glint towards my pockets...",
        "I feel malicious intent..",
        "I don't like this one's face.",
        "Maybe, better not.",
        "With a squint of an eye, looks suspicious",
    ],
    "Chest": [
        "I think I just seen it lick its lid.",
        "I can hear a heartbeat.",
        "This chest has a soul to it, I know it.",
        "I know a Mimic when I see it!",
        "This one, don't open it.",
        "Oh believe me this chest has no gold or items...",
    ],
}
FINE_FLAVOR = [
    "Seems fine to me.",
    "Let's have a gander.",
    "Looks okay.",
    "Please be fine.",
    "Something with the script tells me, this one is good.",
]


def notice_chance(intelligence):
    """int(max(0, min(45, int * 1.7)))% to see through a disguised bad encounter"""
    return int(max(0, min(NOTICE_CAP, intelligence * 1.7)))


def first_impression(game, row):
    """Print what your gut says. Returns True if you saw through it (it's bad and you noticed)."""
    intelligence = game._effective_stats().get("Intelligence", 0)
    if is_bad(row) and random.randint(1, 100) <= notice_chance(intelligence):
        print(f'"{random.choice(NOTICE_FLAVOR[row["Type"]])}"')
        return True
    if random.randint(1, 100) <= FINE_FLAVOR_CHANCE:
        print(f'"{random.choice(FINE_FLAVOR)}"')
    return False


# --- chests and Mimics ----------------------------------------------------------------------------

MIMIC_BONUS_GOLD = (3, 11)


def chest(game, row):
    """A treasure chest, or a Mimic dressed as one (the row's Enemy_spawn). Opening a Mimic gets you
    surprise-attacked; beating it pays 3 ~ 11 bonus gold on top of the usual rewards. Mimics grow
    with depth (+depth - 1 to every stat above 0). Returns "chest", the fight's result, or None."""
    print("\nAs you walk by, there seems to be a treasure chest.")
    first_impression(game, row)
    if input("Do you open it? (y/n) ").strip().lower() != "y":
        print("You leave it be.")
        return None

    spawn = parse_spawn(row.get("Enemy_spawn"))
    if not spawn:
        game.open_chest()
        return "chest"

    name = spawn_name(spawn[0])
    print(f"\nThe lid creaks open... onto a row of teeth. It's a {name}!")

    def bonus_gold():
        gold = random.randint(*MIMIC_BONUS_GOLD)
        game.player_data.gold += gold
        print(f"Its belly held {gold} more gold!")

    return game.fight(name, 1, surprise=True, scaling=game.player_data.distance - 1, on_victory=bonus_gold)


# --- the Cook ----------------------------------------------------------------------------------

def parse_range(cell):
    """'v*1.5~2.3' -> (1.5, 2.3), '0/15~40' -> (15.0, 40.0): the last `low~high` in the cell"""
    match = re.findall(r"(-?\d+(?:\.\d+)?)\s*~\s*(-?\d+(?:\.\d+)?)", cell or "")
    if not match:
        raise ValueError(f"No low~high range in {cell!r}")
    low, high = match[-1]
    return float(low), float(high)


def swayed(row, low, high, game, ugly_only=False):
    """Where in low~high this row's price lands: by Charisma if the row's Charisma_effect says so"""
    if (row.get("Charisma_effect") or "").strip().lower() == "yes":
        return charisma_range(low, high, game._charisma(), ugly_only)
    return (low + high) / 2


# What a cook sells besides a warm meal (v1.1.2), at items_data.FIXED_PRICES
COOK_WARES = ["Sausage", "Sandwich", "Cook's mushroom", "Banana", "Nuts", "Soup"]
COOK_SOMETIMES = {"Rotten food": 30}   # % chance it's on the counter too, going cheap
NEVER_DISCOUNTED = {"soup"}            # always 200 gold: no Charisma, no egg discount
NUTS = "Nuts"
NUTS_STOCK = 10                        # per cook or merchant, sold in pairs only
GIANT_EGG = "Giant egg"
EGG_DISCOUNT = 0.40                    # hand a cook a Giant egg: 40% off everything at that cook


def ask_nuts(gold, price_each, left):
    """How many nuts? Pairs only, out of what's left and what you can pay for. Returns the count (0 = none)."""
    most = min(left, gold // price_each if price_each > 0 else left) // 2 * 2
    if most < 2:
        print("Nuts only come in pairs, and you can't afford a pair." if left >= 2 else "The nuts are all gone.")
        return 0
    answer = input(f"How many nuts? (2-{most}, pairs only, 0 to cancel): ").strip()
    amount = int(answer) if answer.isdigit() else 0
    if amount == 0:
        return 0
    if amount % 2 or amount > most:
        print("Nuts only come in pairs." if amount % 2 else f"There's only enough for {most}.")
        return 0
    return amount


def cook_price(game, row, name, discounted=False):
    """A ware's price at this cook: its fixed price, swayed by Charisma if the row says so, then
    40% off once you've handed over a Giant egg. Soup is always 200."""
    from items.items_data import get_item_price
    from util.charisma import charisma_price
    price = get_item_price(name)
    if name.lower() in NEVER_DISCOUNTED:
        return price
    if (row.get("Charisma_effect") or "").strip().lower() == "yes":
        price = charisma_price(price, game._charisma())
    if discounted:
        price = int(price * (1 - EGG_DISCOUNT))
    return max(1, price)


def cook_wares():
    wares = list(COOK_WARES)
    wares += [name for name, chance in COOK_SOMETIMES.items() if random.randint(1, 100) <= chance]
    return wares


def cook(game, row):
    """A warm meal (as much of your missing HP as you like, at 1.5 ~ 2.3 gold per HP: the prettier
    you are, the cheaper), or food for the road (COOK_WARES). Handing over a Giant egg takes 40%
    off everything at this cook, the meal included. Returns the HP healed here (0 if none)."""
    pd = game.player_data
    rate = swayed(row, *parse_range(row.get("Cost")), game)
    wares = cook_wares()
    nuts_left = NUTS_STOCK
    discounted = False
    healed = 0
    print("\nAs you walk by, a cook waves you over to a bubbling pot.")
    print('"Something warm for the road? Or something to take with you?"')

    while True:
        meal_rate = rate * (1 - EGG_DISCOUNT) if discounted else rate
        print("\n=== The Cook ===")
        print(f"HP: {pd.hp}/{pd.max_hp}  Gold: {pd.gold}")
        if discounted:
            print(f"(Giant egg: {round(EGG_DISCOUNT * 100)}% off everything but the Soup)")
        print(f"  [1] A warm meal - {meal_rate:.2f} gold a bowl-full of HP")
        for i, name in enumerate(wares, 2):
            price = cook_price(game, row, name, discounted)
            if name == NUTS:
                print(f"  [{i}] {name} - {price} gold each, pairs only ({nuts_left} left)")
            else:
                print(f"  [{i}] {name} - {price} gold")
        if GIANT_EGG in pd.loot and not discounted:
            print(f"  [e] Hand over a {GIANT_EGG} ({round(EGG_DISCOUNT * 100)}% off everything here)")
        print("  [0] Leave")
        choice = input("\nChoose, 'c' + number to check an item (e.g. c2), or 0 to leave: ").strip().lower()

        if choice in ("0", ""):
            print("You thank the cook and move on.")
            input("\nPress Enter to continue...")
            return healed
        if choice == "e" and GIANT_EGG in pd.loot and not discounted:
            pd.loot.remove(GIANT_EGG)
            discounted = True
            print("The cook's eyes go wide. \"Is that... do you know what I can MAKE with this?!\"")
            print(f"\"Anything you want, friend. {round(EGG_DISCOUNT * 100)}% off. The soup stays the soup, though.\"")
            continue
        if choice == "1":
            healed += _cook_meal(game, meal_rate)
            continue
        if choice.startswith("c"):
            index = _pick(choice[1:], len(wares) + 1)
            if index is not None and index >= 1:
                game._print_item_stats(wares[index - 1])
                input("\nPress Enter to continue...")
            continue
        index = _pick(choice, len(wares) + 1)
        if index is None:
            print("Invalid choice.")
            continue

        name = wares[index - 1]
        price = cook_price(game, row, name, discounted)
        amount = 1
        if name == NUTS:
            amount = ask_nuts(pd.gold, price, nuts_left)
            if not amount:
                continue
            nuts_left -= amount
        if pd.gold < price * amount:
            print("You don't have enough gold.")
            continue
        pd.gold -= price * amount
        pd.loot.extend([name] * amount)
        print(f"Bought {name}{f' x{amount}' if amount > 1 else ''} for {price * amount} gold.")
        if name == NUTS:
            from util.flavor import say
            say("nuts")


def _cook_meal(game, rate):
    """Eat at the pot: as much of the missing HP as you ask for and can pay. Returns the HP healed."""
    pd = game.player_data
    missing = pd.max_hp - pd.hp
    if missing <= 0:
        print("You're full of life already. Maybe something for the road instead?")
        return 0

    affordable = min(missing, int(pd.gold / rate) if rate > 0 else missing)
    if affordable <= 0:
        print("You can't afford even a spoonful.")
        return 0

    choice = input(f"How much HP? (1-{affordable}, 0 to cancel): ").strip()
    amount = int(choice) if choice.isdigit() else 0
    if not 1 <= amount <= affordable:
        return 0

    cost = int(amount * rate)
    pd.gold -= cost
    pd.hp += amount
    print(f"You pay {cost} gold and eat. Delicious! HP: {pd.hp}/{pd.max_hp}")
    return amount


# --- wandering merchants (and thieves dressed as one) ------------------------------------------

MERCHANT_SHOP_ITEMS = 5        # items the town shop sells too
MERCHANT_EXCLUSIVES = (0, 3)   # and 0 ~ 3 the town shop never sells
SELL_RATE = 0.35            # merchants buy your loot for int(35% of its price)


def parse_multiplier(cell):
    """'*=1.3' -> 1.3, '' -> 1"""
    match = re.search(r"\*=?\s*(\d+(?:\.\d+)?)", cell or "")
    return float(match.group(1)) if match else 1.0


def base_price(game, item_name):
    """What the shop would ask for it: the always-stocked price for potions, otherwise by rarity"""
    from items.items_data import get_item_price
    return dict(game.ALWAYS_STOCKED).get(item_name, get_item_price(item_name))


def sell_price(game, item_name):
    return int(base_price(game, item_name) * SELL_RATE)


def merchant_stock():
    """2 shop items, plus always 1 ~ 2 exclusives the town shop never sells (droppable but not
    buyable: Golden ring, Big Bonk...). Both picked by Rarity. [(name, base price), ...]"""
    from items.items_data import get_buyable_items, get_droppable_items, is_item_buyable, get_item_price, rarity_sample
    exclusives = [(name, get_item_price(name)) for name, _ in get_droppable_items() if not is_item_buyable(name)]
    return (rarity_sample(get_buyable_items(), MERCHANT_SHOP_ITEMS)
            + rarity_sample(exclusives, random.randint(*MERCHANT_EXCLUSIVES)))


def merchant_price(game, row, base):
    """base * the row's Cost markup (*=1.3), swayed by Charisma if the row's Charisma_effect says so"""
    price = int(base * parse_multiplier(row.get("Cost")))
    if (row.get("Charisma_effect") or "").strip().lower() == "yes":
        from util.charisma import charisma_price
        price = charisma_price(price, game._charisma())
    return price


def merchant(game, row):
    """Buy from a small stock at the row's markup, or sell your loot for 35% of its price.
    A thief merchant (the row's Enemy_spawn) looks exactly the same until you trade: it pockets
    your gold (or your item) and surprise-attacks. Beat it and you get back what you gave it
    (the gold, not the item you paid for). Thieves grow with depth like Mimics.
    Returns "left", or the thief fight's result."""
    pd = game.player_data
    thief = parse_spawn(row.get("Enemy_spawn"))
    stock = [(name, merchant_price(game, row, base)) for name, base in merchant_stock()]
    # v1.1.2: Health and Mana potions sit in slots 5 and 6, like in the town shop, and never sell out
    first = game.POTION_SLOT - 1
    potions = [(name, merchant_price(game, row, base)) for name, base in game.ALWAYS_STOCKED]
    stock = stock[:first] + potions + stock[first:]
    endless = {name for name, _ in potions}
    nuts_left = NUTS_STOCK  # nuts come as a stock of 10, sold in pairs
    sold_out = set()

    print("\nAs you walk by, there seems to be a wandering merchant.")
    first_impression(game, row)

    while True:
        print("\n=== Wandering Merchant ===")
        print(f"Gold: {pd.gold}")
        for i, (name, price) in enumerate(stock, 1):
            if i - 1 in sold_out:
                print(f"  [{i}] {name} - SOLD OUT")
            elif name == NUTS:
                print(f"  [{i}] {name} - {price} gold each, pairs only ({nuts_left} left)")
            else:
                print(f"  [{i}] {name} - {price} gold")
        print("  [s] Sell loot")
        print("  [0] Leave")
        choice = input("\nBuy a number, 'c' + number to check its stats (e.g. c1), s to sell, or 0 to leave: ").strip().lower()

        if choice in ("0", ""):
            print("You nod to the merchant and move on.")
            return "left"
        if choice == "s":
            while True:  # keep selling until you say stop (or run out of loot)
                sold = _sell_to_merchant(game)
                if not sold:
                    break
                name, amount = sold
                if thief:
                    return _thief_strikes(game, thief, items=[name] * amount)
                earned = sell_price(game, name) * amount
                pd.gold += earned
                print(f"Sold {name}{f' x{amount}' if amount > 1 else ''} for {earned} gold. (Gold: {pd.gold})")
            continue
        if choice.startswith("c"):
            index = _pick(choice[1:], len(stock))
            if index is not None:
                game._print_item_stats(stock[index][0])
                input("\nPress Enter to continue...")
            continue

        index = _pick(choice, len(stock))
        if index is None:
            print("Invalid choice.")
            continue
        if index in sold_out:
            print("That one's already sold.")
            continue
        name, price = stock[index]
        amount = 1
        if name == NUTS:
            amount = ask_nuts(pd.gold, price, nuts_left)
            if not amount:
                continue
        cost = price * amount
        if pd.gold < cost:
            print("You don't have enough gold.")
            continue
        pd.gold -= cost
        if thief:
            return _thief_strikes(game, thief, gold=cost)
        pd.loot.extend([name] * amount)
        if name == NUTS:
            nuts_left -= amount
            if nuts_left < 2:
                sold_out.add(index)
            from util.flavor import say
            say("nuts")
        elif name not in endless:
            sold_out.add(index)
        print(f"Bought {name}{f' x{amount}' if amount > 1 else ''} for {cost} gold.")


def _pick(text, count):
    """'2' -> 1 if there are at least 2 entries, otherwise None"""
    text = text.strip()
    if not text.isdigit() or not 1 <= int(text) <= count:
        return None
    return int(text) - 1


def _sell_to_merchant(game):
    """Pick a stack from your loot and how many of it to hand over (Enter = 1, 'a' = the whole
    stack), unequipping it if the last worn copy goes. Returns (name, count), or None to stop
    selling. Paying for it is the merchant's business."""
    pd = game.player_data
    stacks = {name: count for name, count in game._stacked_loot() if sell_price(game, name) > 0}
    if not stacks:
        print("You have nothing (left) to sell.")
        return None
    print("\nWhat do you want to sell?")
    slots = numbered(stacks)
    for i, name in slots.items():
        print(f"  [{i}] {game._stack_label(name, stacks[name])} - {sell_price(game, name)} gold each")
    answer = input("Sell which? (0 to stop selling): ").strip()
    name = slots.get(int(answer)) if answer.isdigit() else None
    if name is None:
        return None

    owned = stacks[name]
    amount = 1
    if owned > 1:
        answer = input(f"How many? (1-{owned}, a = all {owned}, Enter = 1): ").strip().lower()
        amount = owned if answer == "a" else int(answer) if answer.isdigit() else 1
        amount = max(1, min(owned, amount))
    for _ in range(amount):
        pd.loot.remove(name)
    if name == pd.equipped and name not in pd.loot:
        pd.equipped = None
        game._apply_equipment_hp_change()
    return name, amount


def _thief_strikes(game, thief, gold=0, items=()):
    """The merchant was a thief: it keeps what you handed over and surprise-attacks. Win and you
    get it back."""
    pd = game.player_data
    name, size = spawn_name(thief[0]), thief[1]
    print(f"\nThe merchant's smile turns sharp. \"Pleasure doing business!\" It was a {name} all along!")

    def give_back():
        if gold:
            pd.gold += gold
            print(f"You take back your {gold} gold.")
        if items:
            pd.loot.extend(items)
            print(f"You take back your {items[0]}{f' (x{len(items)})' if len(items) > 1 else ''}.")

    return game.fight(name, size, surprise=True, scaling=pd.distance - 1, on_victory=give_back)


# Encounter Type -> the function that runs it (Adventures and Events are looked up in ADVENTURES)
ENCOUNTER_TYPES = {"Chest": chest, "Healer": cook, "Merchant": merchant}


# --- prayer sculptures: boons & curses ----------------------------------------------------------

SCULPTURE_TYPES = {"Boon", "Curse"}
SCULPTURE_FAIL_CHANCE = 10  # % — the gods have their own reasons


def sculpture_fail_chance(charisma):
    """10%, minus the Charisma odds sway for +Charisma (down to 0), plus it for -Charisma (up to 30)"""
    sway = odds_sway_percent(charisma)
    return max(0, SCULPTURE_FAIL_CHANCE - sway) if charisma > 0 else SCULPTURE_FAIL_CHANCE + sway


def receive(game, row):
    """Start the row's boon or curse and say what it was. Of growth also heals you to its new max."""
    from util.effects import add_effect, announce_text, make_effect
    effect = make_effect(row)
    add_effect(game.player_data.effects, effect)
    game._refresh_max_hp()
    if effect["target"] == "max_hp":
        game.player_data.hp = game.player_data.max_hp
    if effect["kind"] == "Curse":
        print(f"A chill runs down your spine... {announce_text(effect)}")
    else:
        print(f"Warmth fills you. {announce_text(effect)}")
    return effect


def sculpture(game, row):
    """A prayer sculpture. Which god it belongs to (the row: a boon or a curse) you only find out
    after praying, and 10% of the time nothing answers. Returns the effect, or None."""
    print("\nA prayer sculpture stands tall in front of you, yet its effects are unknown.")
    if input("Pray? (y/n) ").strip().lower() != "y":
        print("You leave the gods to themselves.")
        return None
    game.events.emit("prayed")  # answered or not, you prayed (Test of Faith, the monk unlock)
    if random.randint(1, 100) <= sculpture_fail_chance(game._charisma()):
        print("You pray... and nothing answers. The gods have their own reasons.")
        input("\nPress Enter to continue...")
        return None
    effect = receive(game, row)
    input("\nPress Enter to continue...")
    return effect


def prayer_card(game):
    """The Prayer card: a random boon or curse, drawn the way sculptures are (Odds, with Charisma
    swaying the curses), no matter how deep you are. It never fails."""
    rows = [row for row in get_encounters() if row["Type"] in SCULPTURE_TYPES]
    weights = [weight(row, game._charisma()) for row in rows]
    print("You read the Prayer card out loud...")
    return receive(game, random.choices(rows, weights=weights, k=1)[0])


ENCOUNTER_TYPES.update({kind: sculpture for kind in SCULPTURE_TYPES})
