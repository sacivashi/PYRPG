import random
from enemies.enemies_data import get_encounter_enemy, get_enemy_stats, DEATH


def parse_spawn(cell):
    """'Bear *2' -> ('Bear', 2), 'Mimic' -> ('Mimic', 1), '?x2' -> ('?x2', 1), '' -> None"""
    if not cell or not cell.strip():
        return None
    name, _, count = cell.partition("*")
    return name.strip(), int(count) if count.strip() else 1


def spawn_name(name):
    """The enemy's name as enemies.csv spells it ('slime' -> 'Slime')"""
    stats = get_enemy_stats(name)
    return stats["Name"] if stats else name


def roll_spawn(game, cell):
    """Turn an Enemy_spawn cell into (enemy, size). A named enemy is used as-is; '?xN' rolls one
    the normal way, but against N times the usual target for this depth — N times stronger than
    what you'd normally meet here, wherever "here" is."""
    spawn = parse_spawn(cell)
    if spawn is None:
        return None
    name, size = spawn
    if name.startswith("?x"):
        name = get_encounter_enemy(game._player_power() * float(name[2:]), game.player_data.distance)
    return name, 1 if name == DEATH else size


# What's waiting inside — weights, same as encounter Odds
CAVE_OUTCOMES = {"bears": 60, "chest": 40}


def cave_entrance(game, row):
    """Enter or walk past. Inside it's either the Enemy_spawn group or a chest — and a chest found
    on an adventure is always a real one, never a Mimic. Returns the fight's result, "chest", or
    None if the player walked on."""
    print("\nYou come across a dark cave entrance. You can't see what's inside.")
    if input("Enter the cave? (y/n) ").strip().lower() != "y":
        print("You keep walking. Probably for the best.")
        return None

    outcome = random.choices(list(CAVE_OUTCOMES), weights=list(CAVE_OUTCOMES.values()))[0]
    spawn = parse_spawn(row.get("Enemy_spawn", ""))

    if outcome == "bears" and spawn:       # a cave row with no Enemy_spawn only ever holds chests
        enemy, size = spawn
        print(f"\n{size} {enemy}s wake up, and they're not happy!" if size > 1
              else f"\nA {enemy} wakes up, and it's not happy!")
        return game.fight(enemy, size)

    print("\nThe cave is quiet. In the back, a chest sits against the wall.")
    game.open_chest()
    return "chest"


OBELISK_OUTCOMES = {"exp": 50, "enemy": 50}
OBELISK_EXP = 100                          # % EXP — always exactly one level


def strange_obelisk(game, row):
    """Touch it or walk on. Touching it either grants a full level's worth of EXP or wakes up
    something far stronger than usual (the row's Enemy_spawn, e.g. '?x2'). Returns "exp", the
    fight's result, or None if the player walked on."""
    print("\nYou come across a strange obelisk. It hums with energy.")
    if input("Touch the obelisk? (y/n) ").strip().lower() != "y":
        print("You keep walking. Probably for the best.")
        return None

    outcome = random.choices(list(OBELISK_OUTCOMES), weights=list(OBELISK_OUTCOMES.values()))[0]
    spawn = roll_spawn(game, row.get("Enemy_spawn", "")) if outcome == "enemy" else None

    if spawn:                              # an obelisk row with no Enemy_spawn only ever grants EXP
        enemy, size = spawn
        print(f"\nThe obelisk goes dark... and {size} {enemy}s step out of its shadow!" if size > 1
              else f"\nThe obelisk goes dark... and a {enemy} steps out of its shadow!")
        return game.fight(enemy, size)

    game.player_data.exp += OBELISK_EXP
    print(f"\nKnowledge floods your mind! You gain {OBELISK_EXP}% EXP.")
    game._process_level_ups()
    return "exp"


def graveyard(game, row):
    """Look around or walk on. Looking around always wakes the dead (the row's Enemy_spawn); put
    them back down and one of the graves turns out to be a chest. Returns the fight's result or None."""
    print("\nYou come across an old graveyard. Some of the graves look... freshly dug.")
    if input("Look around the graves? (y/n) ").strip().lower() != "y":
        print("You keep walking. Probably for the best.")
        return None

    spawn = parse_spawn(row.get("Enemy_spawn", ""))
    if not spawn:
        print("\nNothing stirs. In an open grave, a chest sits half-buried.")
        game.open_chest()
        return "chest"
    name, size = spawn_name(spawn[0]), spawn[1]
    print(f"\nThe ground shifts... {size} {name}s claw their way up!" if size > 1
          else f"\nThe ground shifts... a {name} claws its way up!")

    def grave_chest():
        print("In the grave they crawled out of, a chest sits half-buried.")
        game.open_chest()

    return game.fight(name, size, on_victory=grave_chest)


def sudden_hunger(game, row):
    """Only at half HP or less (the row's HP_req). You're so hungry that the snack is the row's
    Enemy_spawn (a Slime): take a bite and heal the row's Value... and it fights back.
    Returns the fight's result, or None."""
    heal = int(float((row.get("Value") or "0").lstrip("+=")))
    spawn = parse_spawn(row.get("Enemy_spawn", ""))
    name, size = (spawn_name(spawn[0]), spawn[1]) if spawn else (None, 0)
    if name:
        print(f"\nYour stomach growls. A {name} wobbles by, all glistening and jiggly. "
              f"It looks... kind of delicious?")
        prompt = f"Take a bite out of the {name}? (y/n) "
    else:
        print("\nYour stomach growls. On a rock nearby sits something that looks... edible. Mostly.")
        prompt = "Eat it? (y/n) "
    if input(prompt).strip().lower() != "y":
        print("You're not that hungry. Yet.")
        return None

    pd = game.player_data
    healed = max(0, min(heal, pd.max_hp - pd.hp))
    pd.hp += healed
    if not name:
        print(f"Not bad! You recover {healed} HP. HP: {pd.hp}/{pd.max_hp}")
        input("\nPress Enter to continue...")
        return "ate"
    print(f"*CHOMP* Tastes like... lime? You recover {healed} HP. HP: {pd.hp}/{pd.max_hp}")
    print(f"\nThe {name} did NOT enjoy that. It fights back!" if size == 1
          else f"\nTurns out it wasn't alone. {size} angry {name}s fight back!")
    return game.fight(name, size)


def halt(game, row):
    """Town event, -Charisma only: a guard stops you on the way back in. Pay a fine (15 ~ 40 gold,
    the closer to 0 your Charisma the cheaper) or refuse and fight. Lose and the guard takes the
    full top fine anyway, or everything you've got. Returns "paid" or the fight's result."""
    from adventures.encounters import parse_range, swayed
    low, high = parse_range(row.get("Cost"))
    fine = round(swayed(row, low, high, game, ugly_only=True))
    top_fine = round(high)
    pd = game.player_data

    print("\n\"Halt!\" A town guard steps into your path. \"You've been causing trouble, haven't you?\"")
    print(f"\"Pay a fine of {fine} gold, or we do this the hard way.\"")
    print(f"Gold: {pd.gold}")
    choice = input(f"[1] Pay the fine ({fine} gold)  [2] Refuse and fight: ").strip()
    if choice == "1":
        if pd.gold >= fine:
            pd.gold -= fine
            print("You pay up. \"Stay out of trouble.\" The guard steps aside.")
            input("\nPress Enter to continue...")
            return "paid"
        print("\"You don't even have that?\" The guard draws a sword.")
    else:
        print("\"The hard way it is.\"")

    spawn = parse_spawn(row.get("Enemy_spawn", "")) or ("Guard", 1)
    result = game.fight(spawn_name(spawn[0]), spawn[1])
    if result == "defeat":
        taken = min(pd.gold, top_fine)
        pd.gold -= taken
        print(f"While you're out cold, the guard helps themself to {taken} gold.")
        input("\nPress Enter to continue...")
    return result


# --- v1.1.2 events ---------------------------------------------------------------------------------

def stat_chance(value, base=45, per_point=2, low=15, high=85):
    """A stat check as a % chance: base + value * per_point, kept within low ~ high"""
    return int(max(low, min(high, base + value * per_point)))


RACE_GOLD = (8, 20)
RACE_SNACK = "Sandwich"
RACE_FAILS = [
    "You take the lead, look back to gloat... and a low branch takes you clean off your feet. Face first.",
    "You trip over your own boots three steps in. The traveler is still laughing somewhere up ahead.",
    "You run your heart out and still lose to someone half your size. They pat your shoulder. It hurts more.",
]


def race(game, row):
    """A young traveler wants a race: free to enter, an Agility check to win. Winning gets you a
    little something; losing in front of a kid costs 1 Charisma. Returns "won", "lost" or None."""
    from util.charisma import CHARISMA
    pd = game.player_data
    chance = stat_chance(game._effective_stats().get("Agility", 0))
    print("\nA young traveler jogs up beside you. \"Race you to that big oak! Bet you can't keep up!\"")
    if input(f"Race them? ({chance}% to win) (y/n) ").strip().lower() != "y":
        print("\"Aww, scared?\" The traveler jogs off. You tell yourself you'd have won.")
        return None

    if random.randint(1, 100) <= chance:
        print("You fly past the oak a full stride ahead. The traveler wheezes, grins and pays up.")
        if random.random() < 0.5:
            gold = random.randint(*RACE_GOLD)
            pd.gold += gold
            print(f"\"Fair's fair.\" You get {gold} gold.")
        else:
            pd.loot.append(RACE_SNACK)
            print(f"\"Take my lunch, you earned it.\" You get a {RACE_SNACK}.")
        input("\nPress Enter to continue...")
        return "won"

    print(random.choice(RACE_FAILS))
    pd.stats[CHARISMA] = pd.stats.get(CHARISMA, 0) - 1
    print(f"Word of this will get around. Charisma -1 (now {pd.stats[CHARISMA]}).")
    input("\nPress Enter to continue...")
    return "lost"


# How good the nap is -> weights. Always works; how much it restores is the gamble.
CLEARING_REST = {0.15: 45, 0.30: 40, 1.0: 15}
CLEARING_LINES = {0.15: "A root digs into your back the whole time. Barely a nap.",
                  0.30: "A decent rest, for once without anything trying to eat you.",
                  1.0: "The best sleep of your life. Yippee!"}


def quiet_clearing(game, row):
    """A spot that looks perfectly safe: resting here never fails, but restores 15%, 30% or a
    whopping 100% of max HP and mana. Returns the share restored, or None if you walked on."""
    pd = game.player_data
    print("\nYou come across a quiet clearing: soft moss, no tracks, not a sound. It looks... safe?")
    if input("Rest here? (y/n) ").strip().lower() != "y":
        print("Too quiet. You keep walking.")
        return None

    share = random.choices(list(CLEARING_REST), weights=list(CLEARING_REST.values()), k=1)[0]
    max_mana = game._max_mana()
    heal, mana = round(pd.max_hp * share), round(max_mana * share)
    pd.hp = min(pd.max_hp, pd.hp + heal)
    pd.mana = min(max_mana, game._current_mana() + mana)
    print(CLEARING_LINES[share])
    print(f"You recover {heal} HP and {mana} mana. HP: {pd.hp}/{pd.max_hp}  Mana: {pd.mana}/{max_mana}")
    game.events.emit("rested")
    input("\nPress Enter to continue...")
    return share


def distant_enemy(game, row):
    """You see it before it sees you: jump it (Agility check: you act first; fail and it's a
    normal fight), sneak past (Luck check: no fight; fail and it gets the jump on you), or just
    walk up to it. Returns "sneaked" or the fight's result."""
    from combat.combat import roll_group_size
    pd = game.player_data
    enemy = get_encounter_enemy(game._player_power(), pd.distance)
    if enemy == DEATH:
        print("\nSomething waits up ahead, far too still. It was never going to miss you.")
        return game.fight(enemy, 1)
    size = roll_group_size(pd.distance)
    what = f"a group of {size} {enemy}s" if size > 1 else f"a {enemy}"
    stats = game._effective_stats()
    jump, sneak = stat_chance(stats.get("Agility", 0)), stat_chance(stats.get("Luck", 0))

    print(f"\nUp ahead you spot {what}. It hasn't noticed you yet.")
    choice = input(f"[1] Surprise attack ({jump}%)  [2] Sneak past ({sneak}%)  [3] Walk right up: ").strip()
    if choice == "1":
        if random.randint(1, 100) <= jump:
            return game.fight(enemy, size, ambush=True, special=False)
        print("You step on the one dry twig in the whole place. So much for surprise.")
        return game.fight(enemy, size, special=False)
    if choice == "2":
        if random.randint(1, 100) <= sneak:
            print("You hold your breath and slip past. It never knew you were there.")
            input("\nPress Enter to continue...")
            return "sneaked"
        print("You're almost past when it turns its head. It saw you first after all.")
        return game.fight(enemy, size, surprise=True, special=False)
    print("No tricks. You walk right up to it.")
    return game.fight(enemy, size, special=False)


TRAP_DOOR_OUTCOMES = {"shortcut": 60, "basement": 40}
TRAP_DOOR_STEPS = (2, 4)


def trap_door(game, row):
    """Stairs into the unknown: a tunnel that comes out 2 ~ 4 steps deeper, or a basement with
    something evil in it (the row's Enemy_spawn, e.g. '?x1.5') guarding a chest. Returns "shortcut",
    the fight's result, or None if you left it shut."""
    pd = game.player_data
    print("\nUnder a pile of leaves you find a hidden trap door. Stairs lead down into the dark.")
    if input("Go down? (y/n) ").strip().lower() != "y":
        print("You put the leaves back. Some doors are fine closed.")
        return None

    outcome = random.choices(list(TRAP_DOOR_OUTCOMES), weights=list(TRAP_DOOR_OUTCOMES.values()), k=1)[0]
    spawn = roll_spawn(game, row.get("Enemy_spawn", "")) if outcome == "basement" else None
    if spawn:                              # a trap door row with no Enemy_spawn is always a shortcut
        enemy, size = spawn
        print(f"\nThe stairs end in a damp basement. Something evil lives down here: "
              f"{f'{size} {enemy}s' if size > 1 else f'a {enemy}'}!")

        def basement_chest():
            print("Whatever it was guarding sits in the corner: a chest.")
            game.open_chest()

        return game.fight(enemy, size, on_victory=basement_chest)

    steps = random.randint(*TRAP_DOOR_STEPS)
    pd.distance += steps
    pd.depth_reached = max(pd.depth_reached, pd.distance)
    print(f"\nThe tunnel runs on and on... and you climb out {steps} steps deeper, at depth {pd.distance}.")
    input("\nPress Enter to continue...")
    return "shortcut"


NEST_EGGS = 2
NEST_MOTHER_CHANCE = 75  # % a failed climb brings the mother home


def giant_nest(game, row):
    """One time per adventurer, climbed or failed: a nest of giant eggs up a hill. A Strength check
    (by its size, like damage) gets you up in time for 2 Giant eggs. Fail and the mother (the row's
    Enemy_spawn, a Cockatrice) probably comes home: beat her and the eggs are yours anyway.
    Returns "eggs", "fell", the fight's result, or None if you didn't try (it'll still be there)."""
    pd = game.player_data
    chance = stat_chance(abs(game._effective_stats().get("Strength", 0)), base=35, per_point=3)
    print("\nHigh up a steep hill sits a nest the size of a cart, with giant eggs in it. Nobody seems to be home.")
    if input(f"Climb up for the eggs? ({chance}% to make it in time) (y/n) ").strip().lower() != "y":
        print("You're not that hungry. Yet.")
        return None
    pd.seen_events.append(row["Description"])

    def take_eggs():
        pd.loot.extend(["Giant egg"] * NEST_EGGS)
        print(f"You carry off {NEST_EGGS} Giant eggs. A cook would love to see these...")

    if random.randint(1, 100) <= chance:
        print("You haul yourself up, grab what you can carry and slide back down before anyone notices.")
        take_eggs()
        input("\nPress Enter to continue...")
        return "eggs"

    spawn = parse_spawn(row.get("Enemy_spawn", ""))
    if not spawn or random.randint(1, 100) > NEST_MOTHER_CHANCE:
        print("You lose your grip halfway and tumble all the way down. By the time you look up, "
              "something big is circling the nest. No eggs today.")
        input("\nPress Enter to continue...")
        return "fell"
    name, size = spawn_name(spawn[0]), spawn[1]
    print(f"You're halfway up when a shadow falls over you. The mother is home, and she is furious: a {name}!")
    return game.fight(name, size, surprise=True, on_victory=take_eggs)


# Encounter Description -> the function that runs it
ADVENTURES = {"Cave entrance": cave_entrance, "A strange obelisk": strange_obelisk,
              "Graveyard": graveyard, "Sudden Hunger": sudden_hunger, "Halt!": halt,
              "A race": race, "A quiet clearing": quiet_clearing, "An enemy in the distance": distant_enemy,
              "Hidden trap door": trap_door, "Giant nest": giant_nest}
