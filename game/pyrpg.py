import math
import random
import sys
import os

# Add the project root to Python path so we can import top-level modules
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from players.input_name import InputName
from combat.combat import start_combat, roll_group_size
from enemies.enemies_data import get_encounter_enemy, get_enemy_difficulty, get_enemy_stats, DEATH
from players.save import put_new_player
from combat.combat_player import Player
from items.items_data import (rarity_sample, get_item_stats, get_buyable_items, get_droppable_items,
                              is_item_consumable, is_bound, STAT_COLUMNS)
from items import consumables
from spells.spells_data import learning_item_spell, can_learn, level_up_spells
from quests.quests_data import get_quests, quest_progress, quest_unlocked, describe_reward, grant_reward, QUEST_TYPES, FAST_TRAVEL
from util.charisma import CHARISMA, charisma_price, price_sway_percent
from util.effects import add_effect, apply_effects, bonus, describe, tick, title
from util.events import EventBus
from util.flavor import say, win_moment
from util.display import framed, menu, table
from unlocks import unlocks


class PYRPG:
    TOWN_MENU = [("1", "Travel Outside"), ("2", "Fast Travel"), ("3", "Rest"), ("4", "Shop"),
                 ("5", "Quest Board"), ("6", "View Stats"), ("7", "Manage Loot"), ("8", "Journal"),
                 ("9", "Save Game"), ("10", "Exit Game")]
    WILD_MENU = [("1", "Explore"), ("2", "Rest"), ("3", "Return to Town"), ("4", "View Stats"),
                 ("5", "Manage Loot"), ("6", "Save Game"), ("7", "Exit Game")]

    def __init__(self):
        # Initialize player and this session's save consent (asked once, inside InputName.input_name())
        self.player_data, self.saving_enabled = InputName.input_name()

        # Older saves may have an item equipped that's now a consumable (the Dice machine)
        self._unequip_consumable()
        # Characters already past a level-up spell's level (saves from before it existed) still get it
        self._learn_level_up_spells()

        # Main game loop
        self.main_menu()

    @property
    def events(self):
        """This game's event bus (util/events.py), built on first use with the game's own listeners:
        quests count kills, depth and fast travel from it, and boons & curses wear off on it."""
        if getattr(self, "_events", None) is None:
            self._events = EventBus()
            self._events.on("victory", lambda enemy, size: self.quest_event("defeat", enemy, size))
            self._events.on("explore", lambda distance: self.quest_event("reach", distance))
            self._events.on("fast_travel", lambda depth: self.quest_event("use", FAST_TRAVEL))
            self._events.on("prayed", lambda: self.quest_event("use", "sculpture"))
            # unlocks (v1.0.7): progress shared by every character
            self._events.on("victory", lambda enemy, size: unlocks.record("defeat", enemy, size, self.player_data.role))
            self._events.on("defeated", lambda enemy: unlocks.record("defeated", enemy, role=self.player_data.role))
            self._events.on("prayed", lambda: unlocks.record("use", "Sculpture", role=self.player_data.role))
            for event in ("explore", "rest", "rested", "town_rest", "victory"):
                self._events.on(event, lambda event=event, **_: self._tick_effects(event))
        return self._events

    def _tick_effects(self, event):
        """Count one `event` against the active boons & curses, and say which ones just wore off"""
        ended = tick(self.player_data.effects, event)
        for effect in ended:
            print(f"{title(effect)} wears off.")
        if ended:
            self._refresh_max_hp()

    def main_menu(self):
        """Main game loop — dispatches to the town or wild menu depending on location"""
        while True:
            self._check_unlocks()
            action = self.town_menu() if self.player_data.in_town else self.wild_menu()
            if action == "exit":
                print("Thanks for playing PyRPG!")
                break

    def town_menu(self):
        """Menu shown while in town"""
        print(menu("Town", self.TOWN_MENU, subtitle=f"Welcome, {self.player_data.name}!"))

        choice = input("\nChoose an option: ").strip()

        if choice == "1":
            self.travel_outside()
        elif choice == "2":
            self.fast_travel()
        elif choice == "3":
            self.full_rest()
        elif choice == "4":
            self.shop()
        elif choice == "5":
            self.quest_board()
        elif choice == "6":
            self.view_stats()
        elif choice == "7":
            self.manage_loot()
        elif choice == "8":
            self.journal()
        elif choice == "9":
            self.save_game()
        elif choice == "10":
            return "exit"
        else:
            print("Invalid choice. Please enter a number between 1 and 10.")

    def wild_menu(self):
        """Menu shown while out in the wild"""
        print(menu("Out in the Wild", self.WILD_MENU,
                   subtitle=f"Distance from town: {self.player_data.distance} "
                            f"(deepest reached: {self.player_data.depth_reached})"))

        choice = input("\nChoose an option: ").strip()

        if choice == "1":
            self.explore()
        elif choice == "2":
            self.rest()
        elif choice == "3":
            self.return_to_town()
        elif choice == "4":
            self.view_stats()
        elif choice == "5":
            self.manage_loot()
        elif choice == "6":
            self.save_game()
        elif choice == "7":
            return "exit"
        else:
            print("Invalid choice. Please enter a number between 1 and 7.")

    def travel_outside(self):
        """Leave town and start a new trip into the wild"""
        print("\nYou leave the safety of town...")
        self.player_data.in_town = False
        self.player_data.distance = 0
        self.player_data.failed_attempts = 0

    def explore(self):
        """Venture further out, increasing distance from town, and risk a combat encounter"""
        stepped_forward = not self._high_step_back()
        if stepped_forward:
            self.player_data.distance += 1
        self.player_data.depth_reached = max(self.player_data.depth_reached, self.player_data.distance)
        self.events.emit("explore", distance=self.player_data.distance)
        if stepped_forward and self.player_data.distance % self.CAMP_EVERY == 0:
            self.camp()  # v1.1.4: the camp is this step's encounter
            return
        if not self.passive_encounter():
            self.enter_combat()

    def _high_step_back(self):
        """High on a bad mushroom: each of your next 3 explores is 50% to take you a step back
        instead of deeper. Returns True if this one did."""
        state = self.player_data.item_state.get(consumables.FOOD_STATE, {})
        if state.get("high", 0) <= 0:
            return False
        state["high"] -= 1
        if not state["high"]:
            del state["high"]
            print("The colors settle down. Your head is clear again.")
        if self.player_data.distance <= 1 or random.randint(1, 100) > consumables.HIGH_STEP_BACK_CHANCE:
            return False
        self.player_data.distance -= 1
        print("\nYou march deeper, very sure of yourself... wait, you've been here. You went a step back.")
        return True

    def passive_encounter(self):
        """25% of explores: something from encounters.csv instead of a fight (a chest, the Cook, an
        adventure...). Returns True if one happened."""
        from adventures.encounters import roll_wild_encounter, run_encounter
        row = roll_wild_encounter(self)
        if row is None:
            return False
        fights_before = getattr(self, "fights_started", 0)
        run_encounter(self, row)
        # v1.1.3: passive mana outside fights. An encounter that turned into a fight (a Mimic, the
        # trap door's basement...) already had the fight's own per-turn regen.
        if getattr(self, "fights_started", 0) == fights_before and not self.player_data.in_town:
            self._regain_mana(self.ENCOUNTER_MANA)
        return True

    ENCOUNTER_MANA = 0.10  # of max mana, after every non-fight encounter out there

    def town_encounter(self):
        """On the way back into town: the town rows of encounters.csv (Halt!). Returns True if one happened."""
        from adventures.encounters import roll_town_encounter, run_encounter
        row = roll_town_encounter(self)
        if row is None:
            return False
        run_encounter(self, row)
        return True

    FREE_FAST_TRAVEL = "free_fast_travel"

    CHECKPOINT_STEP = 5  # v1.1.4: fast travel stops every 5 depths...
    CHECKPOINT_LEAD = 5  # ...and one opens once you've been at least 5 past it
    CAMP_EVERY = 30      # a camp with a stable back, every 30 depths
    MIN_RIDE_COST = 5

    def fast_travel_cost(self, depth):
        """v1.1.4: max(5, 8 + depth * 1.2 + depth² / 200 + level * 0.5 - Charisma * 0.8) gold. `depth` is how
        far the ride goes: the checkpoint going out, the distance covered riding back from a camp."""
        charisma = self._effective_stats().get(CHARISMA, 0)
        cost = 8 + depth * 1.2 + depth ** 2 / 200 + self.player_data.level * 0.5 - charisma * 0.8
        return int(max(self.MIN_RIDE_COST, cost))

    def open_checkpoints(self):
        """Every multiple of 5 you've been at least 5 past: depth reached 23 opens 5, 10 and 15.
        The eagle-man who follows your journey tells the stable."""
        last = self.player_data.depth_reached - self.CHECKPOINT_LEAD
        return list(range(self.CHECKPOINT_STEP, last + 1, self.CHECKPOINT_STEP))

    def _ride_menu(self, destinations, ride_length):
        """Print each destination with its price, plus what your gold reaches if it isn't the furthest.
        Returns {destination: cost}."""
        free = self.FREE_FAST_TRAVEL in self.player_data.perks
        prices = {d: (0 if free else self.fast_travel_cost(ride_length(d))) for d in destinations}
        print(f"Gold: {self.player_data.gold}" + ("  (your next trip is free!)" if free else ""))
        for d in destinations:
            print(f"  [{d}] {'Town' if d == 0 else f'Depth {d}'}: {prices[d]} gold")
        affordable = [d for d in destinations if prices[d] <= self.player_data.gold]
        furthest = max(destinations, key=ride_length)
        if not affordable:
            cheapest = min(destinations, key=prices.get)
            print(f"You can't afford any ride yet ({'town' if cheapest == 0 else f'depth {cheapest}'} "
                  f"costs {prices[cheapest]} gold).")
        elif furthest not in affordable:
            best = max(affordable, key=ride_length)
            print(f"You can afford going {'to town' if best == 0 else f'depth {best}'} with {prices[best]} gold.")
        return prices

    def _pick_ride(self, prices, prompt):
        """Ask for a destination from `prices`. Returns (destination, cost) or None for cancel/invalid/too poor."""
        choice = input(prompt).strip()
        if choice == "":
            return None
        try:
            destination = int(choice)
        except ValueError:
            destination = None
        if destination not in prices:
            print("Invalid choice.")
            input("\nPress Enter to continue...")
            return None
        cost = prices[destination]
        if self.player_data.gold < cost:
            print(f"That ride costs {cost} gold, but you only have {self.player_data.gold}.")
            input("\nPress Enter to continue...")
            return None
        return destination, cost

    def _pay_for_ride(self, cost):
        """Take the fare, or the free-trip perk if you have one. Returns the line to say about paying."""
        if self.FREE_FAST_TRAVEL in self.player_data.perks:
            self.player_data.perks.remove(self.FREE_FAST_TRAVEL)
            return "Your free trip pass covers the ride"
        self.player_data.gold -= cost
        return f"You pay {cost} gold"

    def fast_travel(self):
        """Ride out to a checkpoint (every 5 depths, opened once you've been 5 past it)"""
        checkpoints = self.open_checkpoints()
        if not checkpoints:
            print(f"\nThe stable has nowhere to take you yet. Reach depth "
                  f"{self.CHECKPOINT_STEP + self.CHECKPOINT_LEAD} and the eagle-man will tell them about depth "
                  f"{self.CHECKPOINT_STEP}.")
            input("\nPress Enter to continue...")
            return

        print(f"\n=== Fast Travel ===")
        print(f"Deepest depth reached: {self.player_data.depth_reached}")
        prices = self._ride_menu(checkpoints, ride_length=lambda d: d)
        picked = self._pick_ride(prices, "Travel to which depth? (Enter to cancel): ")
        if picked is None:
            return
        depth, cost = picked

        paid = self._pay_for_ride(cost)
        self.player_data.in_town = False
        self.player_data.distance = depth
        self.player_data.failed_attempts = 0
        print(f"{paid} and arrive at depth {depth}.")
        self.events.emit("fast_travel", depth=depth)
        input("\nPress Enter to continue...")

    def camp(self):
        """Every 30 depths: a small camp with a stable that rides you back, by checkpoints, as far as
        town. You pay for the distance ridden; you can always say no and keep going."""
        here = self.player_data.distance
        print(f"\nYou reach a small camp at depth {here}. Someone has set up a stable here!")
        print("You reached a steed point, you can pay to travel back.")
        self._regain_mana(self.ENCOUNTER_MANA)
        destinations = list(range(here - self.CHECKPOINT_STEP, -1, -self.CHECKPOINT_STEP))
        prices = self._ride_menu(destinations, ride_length=lambda d: here - d)
        picked = self._pick_ride(prices, "Ride back to where? (Enter to stay): ")
        if picked is None:
            print("You thank the stable hands and press on.")
            input("\nPress Enter to continue...")
            return
        destination, cost = picked

        paid = self._pay_for_ride(cost)
        self.player_data.distance = destination
        self.player_data.failed_attempts = 0
        if destination == 0:
            self.player_data.in_town = True
            print(f"{paid} and ride all the way back to town.")
        else:
            print(f"{paid} and ride back to depth {destination}.")
        input("\nPress Enter to continue...")

    RETURN_BASE = 70           # v1.1.3: min(70, max(5, 70 - depth))% + 8% per failed attempt
    RETURN_FLOOR = 5
    RETURN_PER_FAIL = 8
    RETURN_STEPS_BACK = (1, 5)  # a failed dash still gets you this many steps closer
    RETURN_MANA = 0.08          # of max mana, every attempt, made it or not

    def calculate_return_chance(self):
        """min(70, max(5, 70 - depth))% + 8% per failed attempt this trip, up to 100"""
        base = min(self.RETURN_BASE, max(self.RETURN_FLOOR, self.RETURN_BASE - self.player_data.distance))
        return min(100, base + self.player_data.failed_attempts * self.RETURN_PER_FAIL)

    def return_to_town(self):
        """Dash back towards town. Failing still gets you 1 ~ 5 steps closer (reaching depth 0 is
        making it after all), but something blocks the way; the next attempt's odds go up."""
        return_chance = self.calculate_return_chance()
        roll = random.randint(1, 100)

        print(f"\nYou make a dash towards town... ({return_chance}% chance of success)")
        self._regain_mana(self.RETURN_MANA)

        if roll > return_chance:
            steps = min(self.player_data.distance, random.randint(*self.RETURN_STEPS_BACK))
            self.player_data.distance -= steps
            if self.player_data.distance > 0:
                self.player_data.failed_attempts += 1
                self.enter_combat(intro=f"You run back {steps} step{'s' if steps != 1 else ''}, "
                                        f"yet get blocked by {{enemy}}!")
                return

        print("You make it safely into town.")
        self.player_data.in_town = True
        self.player_data.distance = 0
        self.player_data.failed_attempts = 0
        if not self.town_encounter():
            input("\nPress Enter to continue...")

    def _regain_mana(self, fraction):
        """Passive mana outside fights: int(max mana * fraction), capped at max. Returns the amount."""
        max_mana = self._max_mana()
        current = self._current_mana()
        amount = min(max_mana - current, int(max_mana * fraction))
        if amount > 0:
            self.player_data.mana = current + amount
            print(f"+{amount} mana ({self.player_data.mana}/{max_mana} MP)")
        return max(0, amount)

    TOWN_RESPAWN_CHANCE = 55
    DEATH_GOLD_LOSS = 0.15
    DEATH_ITEM_LOSS_CHANCE = 25  # % chance one random owned item (equipped or not) is lost
    DEATH_EXP_LOSS_MIN = 2      # EXP points (of the 100 in a level) — never drops a level
    DEATH_EXP_LOSS_SCALE = 0.8
    DEATH_HP_RESTORE = 0.50
    DEATH_MANA_RESTORE = 0.30

    def death_exp_loss(self, enemy_name=None):
        """v1.1.2: max(2, sqrt(level + enemy difficulty + EXP % * 2 + depth) * 0.8) points off the EXP
        bar, never more than you have (was a flat 20% of your progress)"""
        pd = self.player_data
        points = math.sqrt(pd.level + self._enemy_difficulty(enemy_name) + pd.exp * 2 + pd.distance)
        return min(pd.exp, max(self.DEATH_EXP_LOSS_MIN, points * self.DEATH_EXP_LOSS_SCALE))

    def _apply_death_penalties(self, enemy_name=None):
        """Gold, item and EXP losses, then resurrect at partial HP/mana. The item goes first so
        HP and mana are restored against the post-loss max — losing gear can lower both.
        `enemy_name`: what killed you (the EXP loss grows with how tough it was)."""
        gold_lost = int(self.player_data.gold * self.DEATH_GOLD_LOSS)
        self.player_data.gold -= gold_lost
        lost = f"You lost {gold_lost} gold."
        if gold_lost > 0:
            say("lost_gold", instead=lost, gold=gold_lost)
        else:
            say("broke", instead=lost)

        if self.player_data.loot and random.randint(1, 100) <= self.DEATH_ITEM_LOSS_CHANCE:
            lost_item = random.choice(self.player_data.loot)
            self.player_data.loot.remove(lost_item)
            say("lost_item", instead=f"Your {lost_item} was lost!", item=lost_item)
            if lost_item == self.player_data.equipped and lost_item not in self.player_data.loot:
                self.player_data.equipped = None
                self._apply_equipment_hp_change()

        exp_lost = self.death_exp_loss(enemy_name)
        self.player_data.exp -= exp_lost
        print(f"You lost {exp_lost:.1f}% EXP progress.")

        self.player_data.hp = max(1, int(self.player_data.max_hp * self.DEATH_HP_RESTORE))
        self.player_data.mana = int(self._max_mana() * self.DEATH_MANA_RESTORE)

    def _handle_defeat_respawn(self):
        """On defeat, either wake up back in town (as before) or get knocked backward along
        the current trip and stay in the wild — failed_attempts resets either way, since
        it's a fresh start from wherever you land."""
        self.player_data.failed_attempts = 0

        if self.player_data.distance <= 0 or random.randint(1, 100) <= self.TOWN_RESPAWN_CHANCE:
            self.player_data.in_town = True
            self.player_data.distance = 0
            print("Your soul leaves your body to wander where the safest place to revive is. After a search, "
                  "it couldn't find anywhere safe, so it landed back in town.")
            print(f"You wake up with {self.player_data.hp}/{self.player_data.max_hp} HP.")
            say("town_revival", name=self.player_data.name)
        else:
            knockback = random.randint(1, self.player_data.distance)
            self.player_data.distance -= knockback
            print(f"Your soul leaves your body to wander where the safest place to revive is. After a search, "
                  f"it found a place after going back {knockback} step{'s' if knockback != 1 else ''}.")
            print(f"You wake up at distance {self.player_data.distance} with "
                  f"{self.player_data.hp}/{self.player_data.max_hp} HP.")

    REST_COST = 10

    def full_rest(self):
        """Town rest: guaranteed full heal, costs gold"""
        if self.player_data.gold < self.REST_COST:
            print(f"\nYou need {self.REST_COST} gold to rest here, but you only have {self.player_data.gold}.")
            input("\nPress Enter to continue...")
            return

        self.player_data.gold -= self.REST_COST
        self.events.emit("town_rest")  # lifts curses first, so the heal is to the uncursed max
        self.player_data.hp = self.player_data.max_hp
        self.player_data.mana = self._max_mana()
        print(f"\nYou pay {self.REST_COST} gold and rest fully, recovering all your HP and mana.")
        print(framed([("  ", "HP", self.player_data.hp, self.player_data.max_hp),
                      ("  ", "MP", self.player_data.mana, self._max_mana())]))
        input("\nPress Enter to continue...")

    SHOP_STOCK_SIZE = 4
    REROLL_BASE_COST = 5
    REROLL_COST_STEP = 5
    VOUCHER_DISCOUNT = 0.15
    # Always on the shelf, never sold out, outside the rotating stock: slots 5 and 6 here and at
    # wandering merchants (v1.1.2), so 5 is always HP and 6 is always Mana. Reroll moved to 7.
    POTION_SLOT = 5
    REROLL_SLOT = "7"
    ALWAYS_STOCKED = [("Health potion", 15), ("Mana potion", 15)]

    def shop(self):
        """Buy from a rotating stock of random items; reroll the stock for a growing gold cost.
        Bought slots go sold-out until the next reroll. A Voucher in loot gives 15% off and is
        consumed the moment any purchase completes."""
        stock = self._roll_shop_stock()
        reroll_cost = self.REROLL_BASE_COST
        sold_out = set()

        while True:
            has_voucher = "Voucher" in self.player_data.loot
            print(f"\n=== Shop ===")
            print(f"Gold: {self.player_data.gold}")
            if has_voucher:
                print("(Voucher active: 15% off your next purchase)")
            sway = price_sway_percent(self._charisma())
            if sway:
                print(f"(Charisma: prices {sway}% {'lower' if self._charisma() > 0 else 'higher'} for you)")
            for i, (name, price) in enumerate(stock, 1):
                if (i - 1) in sold_out:
                    print(f"  [{i}] {name} - SOLD OUT")
                else:
                    print(f"  [{i}] {name} - {self._shop_price(price, has_voucher)} gold")
            for slot, (name, price) in enumerate(self.ALWAYS_STOCKED, self.POTION_SLOT):
                print(f"  [{slot}] {name} - {self._shop_price(price, has_voucher)} gold (always in stock)")
            print(f"  [{self.REROLL_SLOT}] Reroll stock - {reroll_cost} gold")
            print("  [0] Leave shop")

            choice = input("\nChoose an item to buy, 'c' + number to check its stats (e.g. c1), 5/6 for potions, 7 to reroll, or 0 to leave: ").strip()

            if choice == "0":
                return

            if choice.lower().startswith("c"):
                self._check_shop_item_stats(stock, choice[1:].strip())
                continue

            if choice == self.REROLL_SLOT:
                if self.player_data.gold < reroll_cost:
                    print("You don't have enough gold to reroll.")
                    input("\nPress Enter to continue...")
                    continue

                self.player_data.gold -= reroll_cost
                stock = self._roll_shop_stock()
                sold_out = set()
                reroll_cost += self.REROLL_COST_STEP
                print(f"You reroll the shop's stock. Next reroll will cost {reroll_cost} gold.")
                input("\nPress Enter to continue...")
                continue

            always_slots = {str(slot): entry for slot, entry in enumerate(self.ALWAYS_STOCKED, self.POTION_SLOT)}
            if choice in always_slots:
                self._buy(*always_slots[choice], has_voucher)
                continue

            try:
                index = int(choice) - 1
                if index < 0 or index >= len(stock):
                    raise ValueError
            except ValueError:
                print("Invalid choice.")
                input("\nPress Enter to continue...")
                continue

            if index in sold_out:
                print("That item is sold out this visit.")
                input("\nPress Enter to continue...")
                continue

            if self._buy(*stock[index], has_voucher):
                sold_out.add(index)

    def _buy(self, item_name, price, has_voucher):
        """Charge for one item (Charisma sway, then the Voucher discount, which gets used up).
        Returns True if bought."""
        final_price = self._shop_price(price, has_voucher)
        if self.player_data.gold < final_price:
            print("You don't have enough gold.")
            input("\nPress Enter to continue...")
            return False

        self.player_data.gold -= final_price
        self.player_data.loot.append(item_name)
        print(f"Bought {item_name} for {final_price} gold.")
        if has_voucher:
            self.player_data.loot.remove("Voucher")
            print("Your Voucher is used up.")
        input("\nPress Enter to continue...")
        return True

    def _apply_voucher_discount(self, price, has_voucher):
        return round(price * (1 - self.VOUCHER_DISCOUNT)) if has_voucher else price

    def _shop_price(self, price, has_voucher=False):
        """What the shop actually charges: swayed by your Charisma, then the Voucher on top"""
        return self._apply_voucher_discount(charisma_price(price, self._charisma()), has_voucher)

    def _charisma(self):
        return self._effective_stats().get(CHARISMA, 0)

    def _roll_shop_stock(self):
        """Pick the shop's stock from the buyable items, weighted by Rarity (rarer = shows up less)"""
        return rarity_sample(get_buyable_items(), self.SHOP_STOCK_SIZE)

    def _check_shop_item_stats(self, items, index_str):
        """Show an item's stat deltas and price without buying it"""
        try:
            index = int(index_str) - 1
            if index < 0 or index >= len(items):
                raise ValueError
        except ValueError:
            print("Invalid item number.")
            input("\nPress Enter to continue...")
            return

        item_name, price = items[index]
        self._print_item_stats(item_name)
        print(f"  Price: {self._shop_price(price)} gold")
        input("\nPress Enter to continue...")

    def enter_combat(self, flavor=None, instead=None, intro=None):
        """Start a combat encounter. `flavor`: a util/flavor.py moment to (maybe) say first, with the
        enemy's name; `instead`: the plain line to print when the flavor line doesn't come up.
        `intro`: a line with an {enemy} slot ("...blocked by {enemy}!") said in place of "A wild X appears!"."""
        depth = self.player_data.distance
        enemy_name = get_encounter_enemy(self._player_power(), depth)
        group_size = 1 if enemy_name == DEATH else roll_group_size(depth)
        if flavor:
            say(flavor, instead=instead, enemy=enemy_name, name=self.player_data.name)
        if enemy_name == DEATH:
            print("\nThe air goes cold. Death has come for you...")
        elif intro:
            who = (f"a group of {group_size} {enemy_name}s" if group_size > 1
                   else f"{'an' if enemy_name[0].lower() in 'aeiou' else 'a'} {enemy_name}")
            print("\n" + intro.format(enemy=who))
        elif group_size > 1:
            print(f"\nA group of {group_size} {enemy_name}s appears!")
        else:
            print(f"\nA wild {enemy_name} appears!")
        return self.fight(enemy_name, group_size, special=enemy_name == DEATH)

    def fight(self, enemy_name, group_size=1, surprise=False, scaling=0, on_victory=None, special=True,
              ambush=False):
        """Run one fight and settle it: rewards on a win, death penalties on a loss. Shared by
        random encounters and adventures, so a fight pays out the same wherever it happens.
        `surprise`: every enemy acts first. `scaling`: flat bonus to the enemy's positive stats
        (Mimics, thief merchants). `on_victory`: extra payout, run after the usual rewards.
        `ambush`: the other way round from `surprise` — you act before every enemy."""
        self.fights_started = getattr(self, "fights_started", 0) + 1
        # Auto-save before risky combat
        self.auto_save_player_state()

        extras = {k: v for k, v in (("surprise", surprise), ("scaling", scaling), ("special", special),
                                    ("ambush", ambush)) if v}
        outcome = start_combat(self.player_data, enemy_name, group_size, **extras)
        result, current_hp, current_mana = outcome
        self.player_data.hp = current_hp
        self.player_data.mana = current_mana
        self._settle_food()  # stat gains from anything eaten mid-fight (the third sausage)
        # v1.1: enemies that fled give no gold, EXP or loot rolls, and don't count as defeated
        group_size -= getattr(outcome, "fled", 0)

        if result == "victory":
            say(win_moment(current_hp, self.player_data.max_hp))
            # Rewards are per-enemy, summed independently rather than one roll * group_size,
            # so a group's payout has the same variance as fighting each member separately.
            gold_reward = sum(self.calculate_gold_reward(enemy_name) for _ in range(group_size))
            gold_reward = int(bonus(self.player_data.effects, "gold", gold_reward))
            self.player_data.gold += gold_reward
            print(f"You gained {gold_reward} gold!")

            exp_reward = sum(self.calculate_exp_reward(enemy_name) for _ in range(group_size))
            exp_reward = bonus(self.player_data.effects, "EXP", exp_reward)
            self.player_data.exp += exp_reward
            print(f"You gained {exp_reward:.1f}% EXP!")
            self._process_level_ups()

            for _ in range(group_size):
                self._roll_for_loot()
                self._roll_enemy_drop(enemy_name)

            self.events.emit("victory", enemy=enemy_name, size=group_size)
            self._sleight_of_stats_progress()
            if on_victory:
                on_victory()
        elif result == "defeat":
            say("slain", enemy=enemy_name, name=self.player_data.name)
            self.events.emit("defeated", enemy=enemy_name)
            self._apply_death_penalties(enemy_name)
            self._handle_defeat_respawn()
        # "fled": no rewards, no penalty — nothing to do beyond the HP sync already above

        input("\nPress Enter to continue...")
        return result

    SLEIGHT_OF_STATS = "sleight of stats"
    SLEIGHT_WINS_PER_POINT = 3
    SLEIGHT_MAX_PER_STAT = 10

    def _sleight_of_stats_progress(self):
        """Sleight of stats: every 3 wins while it's worn, one random stat permanently gains +1,
        up to +10 per stat over the item's lifetime. Progress lives in item_state."""
        if (self.player_data.equipped or "").lower() != self.SLEIGHT_OF_STATS:
            return
        state = self.player_data.item_state.setdefault(self.SLEIGHT_OF_STATS, {"wins": 0, "gains": {}})
        state["wins"] += 1
        if state["wins"] < self.SLEIGHT_WINS_PER_POINT:
            return
        state["wins"] = 0
        open_stats = [s for s in STAT_COLUMNS if state["gains"].get(s, 0) < self.SLEIGHT_MAX_PER_STAT]
        if not open_stats:
            return
        stat = random.choice(open_stats)
        state["gains"][stat] = state["gains"].get(stat, 0) + 1
        self.player_data.stats[stat] = self.player_data.stats.get(stat, 0) + 1
        print(f"Sleight of stats shuffles fate in your favour: {stat} +1!")
        self._sync_max_hp_after_growth()

    NUTS_HEAL = 5

    def use_item_outside_combat(self, item_name):
        """Potions and spell-learning items work outside combat. Returns True if the item was used up."""
        key = item_name.lower()
        if key == "health potion":
            amount = consumables.potion_amount(self.player_data.hp, self.player_data.max_hp)
            self.player_data.hp = min(self.player_data.max_hp, self.player_data.hp + amount)
            print(f"You drink a Health potion. HP: {self.player_data.hp}/{self.player_data.max_hp}")
        elif key == "mana potion":
            amount = consumables.potion_amount(self._current_mana(), self._max_mana())
            self.player_data.mana = min(self._max_mana(), self._current_mana() + amount)
            print(f"You drink a Mana potion. Mana: {self.player_data.mana}/{self._max_mana()}")
        elif key == "nuts":
            self.player_data.hp = min(self.player_data.max_hp, self.player_data.hp + self.NUTS_HEAL)
            print(f"You munch some Nuts. HP: {self.player_data.hp}/{self.player_data.max_hp}")
        elif key == "prayer card":
            from adventures.encounters import prayer_card
            prayer_card(self)
        elif consumables.is_food(item_name):
            return self._eat(item_name)  # takes it out of your loot itself (a Sandwich leaves a half)
        elif learning_item_spell(item_name):
            spell = learning_item_spell(item_name)
            if spell in self.player_data.known_spells:
                print(f"You already know {spell}.")
                return False
            if not can_learn(spell, self._effective_stats().get('Magic', 0)):
                print(f"{spell} is a cursed spell — only those with negative Magic can learn it.")
                return False
            self.player_data.known_spells.append(spell)
            print(f"You study the {item_name} and learn {spell}!")
            say("learn_item", item=item_name)
        else:
            print(f"{item_name} can only be used in combat.")
            return False
        self.player_data.loot.remove(item_name)
        return True

    def _eat(self, item_name):
        """Eat one piece of food from your loot, out of combat (items/consumables.py). Returns True if eaten."""
        pd = self.player_data
        key = item_name.lower()
        if key in consumables.COMBAT_ONLY:
            print(f"{item_name} can only be used in combat.")
            return False
        outcome = consumables.eat(item_name, pd.item_state)
        index = pd.loot.index(item_name)
        if outcome["becomes"]:
            pd.loot[index] = outcome["becomes"]
        else:
            pd.loot.pop(index)

        pd.hp = min(pd.max_hp, pd.hp + outcome["hp"] + round(pd.max_hp * outcome["hp_share"]))
        max_mana = self._max_mana()
        pd.mana = min(max_mana, self._current_mana() + outcome["mana"])
        print(f"You eat the {item_name}. HP: {pd.hp}/{pd.max_hp}  Mana: {pd.mana}/{max_mana}")
        for line in outcome["lines"]:
            print(line)
        if outcome["becomes"]:
            print(f"What's left is a {outcome['becomes']}.")
        if key == "giant egg":
            for effect in consumables.egg_effects():
                add_effect(pd.effects, effect)
            self._refresh_max_hp()
            print(f"You feel huge, and slow: Strength x1.5 and Agility x0.5 for your next "
                  f"{consumables.EGG_EXPLORES} steps deeper.")
        self._settle_food()
        unlocks.record("consume", item_name, role=pd.role)
        return True

    def _settle_food(self):
        """Hand out the whole stat points food has added up to (Soup's halves, every third Sausage,
        Rotten food's -0.3s): plain math on your base stats, and Soup's permanent max HP"""
        pd = self.player_data
        gains = consumables.settle(pd.item_state)
        for stat, amount in gains.items():
            if stat == consumables.MAX_HP:
                pd.bonus_hp += amount
                print(f"Max HP {amount:+d}!")
            else:
                pd.stats[stat] = pd.stats.get(stat, 0) + amount
                print(f"{stat} {amount:+d}! (now {pd.stats[stat]})")
        if gains:
            self._sync_max_hp_after_growth()

    def quest_event(self, quest_type, value, amount=1):
        """Report something that happened — a won fight ("defeat", enemy name, group size), an action
        ("use", FAST_TRAVEL), a depth ("reach", distance) — and count it toward every accepted,
        unfinished quest of that type whose target it matches (QUEST_TYPES in quests/quests_data.py).
        Quests you haven't accepted yet don't count anything."""
        matches = QUEST_TYPES[quest_type]
        flags = self.player_data.quest_flags
        for quest_id, quest in get_quests().items():
            if (quest["type"] == quest_type and quest_id in self.player_data.accepted_quests
                    and quest_id not in self.player_data.completed_quests
                    and matches(quest["target"], value)):
                flags[quest_id] = min(quest["amount"], quest_progress(quest_id, quest, flags) + amount)

    def _quest_status(self, quest_id, quest):
        """"completed", "new" (not accepted yet), "in progress" or "ready" (to claim). Spend quests
        have nothing to do out in the world, so you make their choice the moment you open them."""
        if quest_id in self.player_data.completed_quests:
            return "completed"
        if quest["type"] == "spend":
            return "choose"
        if quest_id not in self.player_data.accepted_quests:
            return "new"
        if quest_progress(quest_id, quest, self.player_data.quest_flags) >= quest["amount"]:
            return "ready"
        return "in progress"

    def _quest_status_label(self, quest_id, quest):
        status = self._quest_status(quest_id, quest)
        if status == "in progress":
            return f"In progress ({quest_progress(quest_id, quest, self.player_data.quest_flags)}/{quest['amount']})"
        return {"completed": "Completed", "choose": "New", "new": "New", "ready": "Ready to claim!"}[status]

    def _visible_quests(self):
        """The board's quests, minus quest-chain ones whose earlier quest isn't done yet"""
        return [(quest_id, quest) for quest_id, quest in get_quests().items()
                if quest_unlocked(quest_id, self.player_data.completed_quests)]

    def quest_board(self):
        """Town quest board: pick a quest to read it, accept it, fight for it or claim it"""
        while True:
            quests = self._visible_quests()
            print("\n=== Quest Board ===")
            print(f"Gold: {self.player_data.gold}")
            for i, (quest_id, quest) in enumerate(quests, 1):
                print(f"  [{i}] {quest['title']} - {self._quest_status_label(quest_id, quest)}")
            print("  [0] Leave")

            choice = input("\nChoose a quest (0 or Enter to leave): ").strip()
            if choice in ("0", ""):
                return
            try:
                index = int(choice) - 1
                if index < 0 or index >= len(quests):
                    raise ValueError
            except ValueError:
                print("Invalid choice.")
                continue
            self._open_quest(*quests[index])

    def _open_quest(self, quest_id, quest):
        """One quest's page: what it says and whatever you can do with it right now"""
        print(f"\n--- {quest['title']} ---")
        print(quest["description"] or "...")
        status = self._quest_status(quest_id, quest)

        if status == "completed":
            made = self.player_data.quest_choices.get(quest_id)
            print(f"Completed{f' (you chose: {made})' if made else ''}.")
            input("\nPress Enter to continue...")
        elif status == "new":
            self._offer_quest(quest_id, quest)
        elif status == "in progress":
            print(f"{self._quest_status_label(quest_id, quest)}.")
            if quest["spawn"]:
                name, count = quest["spawn"]
                if input(f"[1] Fight ({count} {name})  [0] Back: ").strip() == "1":
                    self._quest_fight(quest)
            else:
                input("\nPress Enter to continue...")
        else:
            self._complete_quest(quest_id, quest)

    def _offer_quest(self, quest_id, quest):
        """Accept a quest, or leave it for later. Quests with a spawn start their fight right away."""
        options = quest["options"]
        if len(options) > 1:
            print("Reward: depends on what you choose...")
        elif describe_reward(options[0]["reward"]):
            print(f"Reward: {describe_reward(options[0]['reward'])}")
        if input("[1] Accept  [0] Not now: ").strip() != "1":
            return
        self.player_data.accepted_quests.append(quest_id)
        print("Quest accepted!")
        if quest["spawn"]:
            self._quest_fight(quest)
        else:
            input("\nPress Enter to continue...")

    def _quest_fight(self, quest):
        """Fight a quest's own enemies, right here in town"""
        name, count = quest["spawn"]
        stats = get_enemy_stats(name)
        name = stats["Name"] if stats else name
        if count > 1:
            print(f"\n{count} {name}s step up. Fight!")
        else:
            print(f"\nA {name} steps up. Fight!")
        self.fight(name, count)

    def _option_label(self, option):
        """'Give (20 gold)', 'Accept (costs 55 gold, Dice machine)', 'Claim (30 gold)', 'Decline'"""
        details = [f"costs {option['cost']} gold" if option["cost"] else None, describe_reward(option["reward"])]
        details = ", ".join(d for d in details if d)
        return f"{option['label'] or 'Claim'}{f' ({details})' if details else ''}"

    def _complete_quest(self, quest_id, quest):
        """Claim a finished quest, or make a choice quest's choice. Every choice completes the quest:
        pay its cost (spend quests), get its reward, and take its Charisma change."""
        options = quest["options"]
        menu = "  ".join(f"[{i}] {self._option_label(option)}" for i, option in enumerate(options, 1))
        choice = input(f"{menu}  [0] Not now: ").strip()
        if not choice.isdigit() or not 1 <= int(choice) <= len(options):
            return
        option = options[int(choice) - 1]
        if option["cost"] > self.player_data.gold:
            print(f"You need {option['cost']} gold for that (you have {self.player_data.gold}).")
            input("\nPress Enter to continue...")
            return

        self.player_data.gold -= option["cost"]
        grant_reward(self.player_data, option["reward"])
        if option["charisma"]:
            stats = self.player_data.stats
            stats[CHARISMA] = stats.get(CHARISMA, 0) + option["charisma"]
            if option["charisma"] > 0:
                unlocks.record("charisma_quest", quest_id, role=self.player_data.role)
        if quest_id not in self.player_data.accepted_quests:
            self.player_data.accepted_quests.append(quest_id)
        if option["label"]:
            self.player_data.quest_choices[quest_id] = option["label"]
        self.player_data.completed_quests.append(quest_id)

        reward = describe_reward(option["reward"])
        print(f"Quest complete!{f' Reward: {reward}.' if reward else ''}")
        if option["charisma"]:
            print(f"Charisma {option['charisma']:+d} (now {self.player_data.stats[CHARISMA]}).")
        self._check_unlocks()
        input("\nPress Enter to continue...")

    def calculate_rest_chance(self):
        """min(60, max(30, Luck + 15))% for Luck >= 0; max(15, 25 - abs(Luck) * 0.48)% for -Luck"""
        luck = self._effective_stats().get('Luck', 0)
        if luck < 0:
            chance = round(max(15, 25 - abs(luck) * 0.48), 1)
        else:
            chance = min(60, max(30, luck + 15))
        return bonus(self.player_data.effects, "rest_chance", chance)  # Of resting: +15

    def _effective_stats(self):
        """Base stats with the equipped item's deltas applied — what the character actually has
        right now. Everything outside combat that reads a stat (rest odds, rewards, encounters,
        max HP) goes through this so gear counts everywhere, not just in fights."""
        return apply_effects(self._gear_stats(), self.player_data.effects)

    def _gear_stats(self):
        """Base stats + gear, without boons & curses"""
        return Player.apply_equipment(self.player_data.stats, self.player_data.equipped)

    def _max_hp(self):
        pd = self.player_data
        return Player.max_hp_with_effects(self._effective_stats(), pd.effects, pd.level, pd.bonus_hp)

    def _unequip_consumable(self):
        """Consumables can't be worn — a save from before the Dice machine became one gets it unequipped"""
        if self.player_data.equipped and is_item_consumable(self.player_data.equipped):
            print(f"Your {self.player_data.equipped} is a usable item now, so it has been unequipped.")
            self.player_data.equipped = None
            self._apply_equipment_hp_change()

    def _player_power(self):
        """Sum of the player's absolute stats with gear applied — the yardstick encounters are matched
        against. Charisma doesn't count: it never makes you stronger in a fight. Neither do boons &
        curses: a crippled character still meets what their gear says they can handle."""
        return sum(abs(int(v)) for k, v in self._gear_stats().items() if k != CHARISMA)

    def _max_mana(self):
        """Max mana from gear-adjusted stats — never stored, always derived, like max HP in combat"""
        return Player.calculate_mana(self._effective_stats())

    def _current_mana(self):
        """Saved mana capped at the current max; None (new character / pre-mana save) means full"""
        max_mana = self._max_mana()
        return max_mana if self.player_data.mana is None else min(self.player_data.mana, max_mana)

    def _sync_max_hp_after_growth(self):
        """Recompute max HP (gear included) after a permanent stat gain. Raises the cap only — no free
        heal, same as mana; clamps in case the stat change lowered max HP."""
        new_max_hp = self._max_hp()
        self.player_data.hp = min(self.player_data.hp, new_max_hp)
        self.player_data.max_hp = new_max_hp

    REST_RESTORATION = 0.30  # of max HP & mana per successful rest out there

    def rest(self):
        """Attempt to rest: Luck-based odds to succeed and recover 30% max HP and mana, otherwise ambushed into combat"""
        success_chance = self.calculate_rest_chance()
        restoration = bonus(self.player_data.effects, "rest_restoration", self.REST_RESTORATION)
        roll = random.randint(1, 100)
        self.events.emit("rest")

        print(f"\nYou attempt to rest... ({success_chance:g}% chance of success)")

        if roll <= success_chance:
            heal_amount = round(self.player_data.max_hp * restoration)
            self.player_data.hp = min(self.player_data.max_hp, self.player_data.hp + heal_amount)
            max_mana = self._max_mana()
            mana_amount = round(max_mana * restoration)
            self.player_data.mana = min(max_mana, self._current_mana() + mana_amount)
            print(f"You rest peacefully and recover {heal_amount} HP and {mana_amount} mana.")
            print(framed([("  ", "HP", self.player_data.hp, self.player_data.max_hp),
                          ("  ", "MP", self.player_data.mana, max_mana)]))
            say("rested")
            self.events.emit("rested")
            input("\nPress Enter to continue...")
        else:
            self.enter_combat(flavor="rest_fail", instead="Your rest is interrupted!")

    GOLD_CAP = 60

    def _enemy_difficulty(self, enemy_name):
        """Sum of the enemy's absolute stats / 10: the "enemy difficulty" of the reward formulas. 0 for nobody."""
        stats = get_enemy_stats(enemy_name) if enemy_name else None
        return get_enemy_difficulty(stats) / 10 if stats else 0

    def calculate_gold_reward(self, enemy_name=None):
        """v1.1.2, per enemy beaten: int(min(60 + luck * 0.6, (5 + enemy difficulty + depth) * 0.5) + luck * 0.4).
        Tougher enemies and deeper trips pay more; +Luck adds on top and lifts the cap; -Luck counts as 0."""
        luck = max(0, self._effective_stats().get('Luck', 0))
        base = (5 + self._enemy_difficulty(enemy_name) + self.player_data.distance) * 0.5
        return int(min(self.GOLD_CAP + luck * 0.6, base) + luck * 0.4)

    LEVEL_UP_POINTS = 5
    EXP_DEPTH_WEIGHT = 30
    EXP_DEPTH_START = 100
    EXP_INT_WEIGHT = 0.8
    EXP_INT_FLOOR = 0.3
    EXP_ENEMY_CAP = 35

    def calculate_exp_reward(self, enemy_name):
        """v1.1.3, EXP (as % toward next level) per enemy beaten:
        ((sqrt(30 * depth + 100) + max(0.3, intel * 0.8)) // level + min(35, enemy difficulty))
        * (1 - min(0.15, |-Magic| * 0.05)).
        Depth and Intelligence are a head start that shrinks as you level; the enemy part doesn't,
        so tough fights stay worth more. -Magic takes 5% per point, up to 15%, off the total."""
        stats = self._effective_stats()
        intel = max(self.EXP_INT_FLOOR, stats.get('Intelligence', 0) * self.EXP_INT_WEIGHT)
        depth_part = math.sqrt(self.EXP_DEPTH_WEIGHT * max(0, self.player_data.distance) + self.EXP_DEPTH_START)
        base = (depth_part + intel) // max(1, self.player_data.level)
        enemy_part = min(self.EXP_ENEMY_CAP, self._enemy_difficulty(enemy_name))
        magic_cut = min(0.15, max(0, -stats.get('Magic', 0)) * 0.05)
        return (base + enemy_part) * (1 - magic_cut)

    def _process_level_ups(self):
        """Roll over 100%+ EXP into level(s), granting ability points to allocate each time"""
        while self.player_data.exp >= 100:
            self.player_data.exp -= 100
            self.player_data.level += 1
            print(f"\n*** LEVEL UP! You are now level {self.player_data.level}! ***")
            say("level_up")
            self._allocate_level_up_points(self.LEVEL_UP_POINTS)
            self._learn_level_up_spells()

    def _learn_level_up_spells(self):
        """Learn every LEVEL_UP_SPELLS entry the role has reached and can learn. Safe to call any
        time — it's also run on load, so characters already past the level still get theirs."""
        magic = self._effective_stats().get('Magic', 0)
        for spell in level_up_spells(self.player_data.role, self.player_data.level):
            if spell not in self.player_data.known_spells and can_learn(spell, magic):
                self.player_data.known_spells.append(spell)
                print(f"You learned {spell}!")
                say("learn_level")

    def _allocate_level_up_points(self, points):
        """Let the player spend ability points one at a time, raising or lowering any of the
        six stats — lowering costs a point too, same as raising, since going negative opts
        into that stat's debuff/benefit pair rather than being a free do-over."""
        remaining = points
        while remaining > 0:
            print(f"\nAbility points remaining: {remaining}")
            for i, stat in enumerate(STAT_COLUMNS, 1):
                print(f"  [{i}] {stat}: {self.player_data.stats.get(stat, 0)}")

            choice = input("Choose a stat number to raise by 1, or 'l' + number to lower it by 1 (e.g. l3): ").strip()

            lowering = choice.lower().startswith("l")
            index_str = choice[1:].strip() if lowering else choice
            try:
                index = int(index_str) - 1
                if index < 0 or index >= len(STAT_COLUMNS):
                    raise ValueError
            except ValueError:
                print("Invalid choice.")
                continue

            stat = STAT_COLUMNS[index]
            delta = -1 if lowering else 1
            self.player_data.stats[stat] = self.player_data.stats.get(stat, 0) + delta
            remaining -= 1

        self._sync_max_hp_after_growth()
        print(f"New stats applied. HP: {self.player_data.hp}/{self.player_data.max_hp}")

    def calculate_loot_drop_chance(self):
        """Drop chance scales with Luck, independent of enemy difficulty: 20% baseline,
        +1.5% per Luck point, floored at 5% and capped at 60%."""
        luck = self._effective_stats().get('Luck', 0)
        return max(5, min(60, 20 + luck * 1.5))

    DROP_STACK_SIZES = {"nuts": 4}  # items that drop as a stack instead of one copy

    CHEST_GOLD = (5, 13)

    def open_chest(self):
        """A real treasure chest: 5 ~ 13 gold and a loot roll. Whether a chest is a Mimic is
        decided before this — by the encounter roll — so anything that calls this is safe."""
        gold = random.randint(*self.CHEST_GOLD)
        self.player_data.gold += gold
        print(f"You open the chest and find {gold} gold!")
        self._roll_for_loot(source="The chest held")

    def _roll_for_loot(self, source="The enemy dropped"):
        """On a successful roll, award one item drawn from the droppable pool, weighted by Rarity"""
        droppable = get_droppable_items()
        if not droppable:
            return

        drop_chance = self.calculate_loot_drop_chance()
        if random.randint(1, 100) > drop_chance:
            return

        names, weights = zip(*droppable)
        item_name = random.choices(names, weights=weights, k=1)[0]
        amount = self.DROP_STACK_SIZES.get(item_name.lower(), 1)
        self.player_data.loot.extend([item_name] * amount)
        print(f"{source} {item_name}{f' (x{amount})' if amount > 1 else ''}!")

    # Some enemies carry their own snack: enemy -> (item, % chance per one beaten), on top of the usual loot roll
    ENEMY_DROPS = {"monkey": ("Banana", 60), "shroomling": ("Mushroom", 50)}

    def _roll_enemy_drop(self, enemy_name):
        drop = self.ENEMY_DROPS.get(enemy_name.lower())
        if drop and random.randint(1, 100) <= drop[1]:
            self.player_data.loot.append(drop[0])
            print(f"The {enemy_name} dropped a {drop[0]}!")

    def _check_unlocks(self):
        """The unlocks that depend on where your character stands (gear, stats, max HP, quests done)"""
        pd = self.player_data
        unlocks.check_state(pd.role, pd.equipped, self._gear_stats(), pd.max_hp, pd.completed_quests)

    def journal(self):
        """The Journal: everything you've unlocked, and everything you haven't (yet). Your quest
        choices close it off."""
        print()
        print("\n".join(unlocks.journal_lines()))
        choices = self.player_data.quest_choices
        if choices:
            quests = get_quests()
            print("\n[Your choices]")
            for quest_id, label in choices.items():
                title = quests.get(quest_id, {}).get("title", quest_id)
                print(f"  {title:<20}{label}")
        input("\nPress Enter to continue...")

    def view_stats(self):
        """Display player stats"""
        effective_stats = self._effective_stats()
        pd = self.player_data
        print(f"\n=== {pd.name}, level {pd.level} {pd.role.capitalize()} ===")
        print(framed([("  ", "HP", pd.hp, pd.max_hp), ("  ", "MP", self._current_mana(), self._max_mana())]))
        print(f"  Earn {100 - pd.exp:.1f}% EXP to level")  # what's left, not what you have
        print(f"  Gold {pd.gold}")
        print()
        base = pd.stats
        if any(base.get(stat, value) != value for stat, value in effective_stats.items()):
            # gear or a boon/curse is changing something: show what it was without them
            print(table(["Stat", "Value", "Base"],
                        [[stat, value, "" if base.get(stat, value) == value else base.get(stat, value)]
                         for stat, value in effective_stats.items()]))
        else:
            print(table(["Stat", "Value"], [[stat, value] for stat, value in effective_stats.items()]))
        print(f"\n  Equipped: {pd.equipped or 'Nothing'}")
        print(f"  Spells & Abilities: {', '.join(pd.known_spells) or 'None'}")
        print(f"  Loot: {', '.join(self._stack_label(n, c) for n, c in self._stacked_loot()) or 'None'}")
        if pd.effects:
            print("\n  Boons & curses:")
            for effect in pd.effects:
                print(f"    {describe(effect)}")

        input("\nPress Enter to continue...")

    def manage_loot(self):
        """Equip or unequip an item from loot, or use a consumable that works outside combat"""
        while True:
            print(f"\n=== Loot ===")
            print(f"Gold: {self.player_data.gold}")
            print(f"Equipped: {self.player_data.equipped or 'Nothing'}")

            if not self.player_data.loot:
                print("You have no loot.")
                input("\nPress Enter to continue...")
                return

            stacks = self._stacked_loot()
            print("Inventory:")
            for i, (item_name, count) in enumerate(stacks, 1):
                print(f"  [{i}] {self._stack_label(item_name, count)}")
            if self.player_data.equipped:
                print(f"  [u] Unequip {self.player_data.equipped}")
            print("  [0] Back")

            choice = input("\nChoose an item to equip or use, 'c' + number to check its stats (e.g. c1), "
                           f"{'u to unequip, ' if self.player_data.equipped else ''}or 0 to go back: ").strip()

            if choice == "0":
                return

            if choice.lower() == "u" and self.player_data.equipped:
                print(f"Unequipped {self.player_data.equipped}.")
                self.player_data.equipped = None
                self._apply_equipment_hp_change()
                input("\nPress Enter to continue...")
                return

            if choice.lower().startswith("c"):
                self._check_loot_stats(choice[1:].strip())
                continue

            try:
                index = int(choice) - 1
                if index < 0 or index >= len(stacks):
                    raise ValueError
            except ValueError:
                print("Invalid choice.")
                input("\nPress Enter to continue...")
                continue

            item_name = stacks[index][0]
            if is_item_consumable(item_name):
                self.use_item_outside_combat(item_name)
                input("\nPress Enter to continue...")
                continue

            self.player_data.equipped = item_name
            print(f"Equipped {self.player_data.equipped}.")
            self._apply_equipment_hp_change()
            input("\nPress Enter to continue...")
            return

    def _stacked_loot(self):
        """[(item_name, count), ...] — duplicates grouped, in first-picked-up order. Loot itself stays
        a flat list (one entry per copy), so saves and everything that adds/removes items are unchanged."""
        counts = {}
        for item_name in self.player_data.loot:
            counts[item_name] = counts.get(item_name, 0) + 1
        return list(counts.items())

    def _stack_label(self, item_name, count):
        label = f"{item_name} (x{count})" if count > 1 else item_name
        if is_bound(item_name):
            label += " [bound]"
        return f"{label} [equipped]" if item_name == self.player_data.equipped else label

    def _check_loot_stats(self, index_str):
        """Show the stat deltas for one item in loot, without equipping it"""
        stacks = self._stacked_loot()
        try:
            index = int(index_str) - 1
            if index < 0 or index >= len(stacks):
                raise ValueError
        except ValueError:
            print("Invalid item number.")
            input("\nPress Enter to continue...")
            return

        self._print_item_stats(stacks[index][0])
        input("\nPress Enter to continue...")

    def _print_item_stats(self, item_name):
        """Print an item's non-zero stat deltas"""
        stats = get_item_stats(item_name)
        print(f"\n{item_name}:")
        if stats:
            for stat, value in stats.items():
                if value != 0:
                    sign = "+" if value > 0 else ""
                    print(f"  {stat}: {sign}{value}")
        else:
            print("  No stat data found.")
        if consumables.describe(item_name):
            print(f"  {consumables.describe(item_name)}")
        if is_bound(item_name):
            print("  Bound: can't be dropped, bought or sold.")

    def _apply_equipment_hp_change(self):
        """Recompute max HP and mana after equipping/unequipping. Clamp only — no free heal or refill from gear."""
        new_max_hp = self._max_hp()
        self.player_data.hp = min(self.player_data.hp, new_max_hp)
        self.player_data.max_hp = new_max_hp
        self.player_data.mana = self._current_mana()

    def _refresh_max_hp(self):
        """A boon or curse started or ended: same as a gear change (the cap moves, current only clamps)"""
        self._apply_equipment_hp_change()

    def _do_save(self, quiet=False):
        """Shared save logic used by save_game and auto_save"""
        player = Player(self.player_data)
        put_new_player(player, quiet=quiet)

    def save_game(self):
        """Save the current game state"""
        self._do_save(quiet=True)
        print("\nGame saved.")
        input("\nPress Enter to continue...")

    def auto_save_player_state(self):
        """Auto-save before risky actions like combat, unless the player opted out this session.
        Quiet: one small "(auto-saved)" line, nothing at all when saving is off."""
        if not self.saving_enabled:
            return
        self._do_save(quiet=True)
        print("  (auto-saved)")


if __name__ == "__main__":
    PYRPG()
