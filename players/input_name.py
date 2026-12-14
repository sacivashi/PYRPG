"""The start of the game (v1.1.5): the title screen, then who's playing and which adventurer.

    [1] New Player   a player name and a passcode (typed twice), then your first adventurer
    [2] Continue     pick your player from a list, give the passcode (three tries), then one line:
                     L <name> loads, D <name> deletes, N makes a new adventurer
    [3] Exit
    ?                what's new (data/whats_new.md), scrolled in

Players from before passcodes set one the first time they're chosen. The banner is drawn by a sweep
at startup only. Player and adventurer names aren't case sensitive. Empty answers go back a step.
Whatever is chosen ends with input_name() returning (PlayerData, saving_enabled), with the player
set active (players/profiles.py) so saves and unlocks go to them.
"""
import os
import sys

from combat.combat_player import Player
from players import profiles
from players.extract import NewPlayer
from players.save import put_new_player
from util.display import banner, draw_banner, scroll, table
from util.file_io import delete_player, get_adventurers, get_data, get_player
from util.keys import read_secret
from version import VERSION

YES = ("y", "yes")
TITLE_OPTIONS = "[1] New Player  [2] Continue  [3] Exit"
TITLE_HINT = "(respond ? to check what is new)"
PASSCODE_TRIES = 3


class InputName:
	@staticmethod
	def input_name():
		moved = profiles.archive_old_saves()
		draw_banner(VERSION)
		if moved:
			print("\n(Your old saves were moved to " + " and ".join(path.replace("\\", "/").split("/")[-1] for path in moved)
			      + ". A new journey starts here.)")

		first = True
		while True:
			if not first:
				print("\n" + banner(VERSION))
			first = False
			print("\n" + TITLE_OPTIONS + "\n\n" + TITLE_HINT)
			choice = input("\n> ").strip()
			if choice == "1":
				chosen = new_player()
			elif choice == "2":
				chosen = continue_game()
			elif choice == "3":
				print("Farewell, adventurer!")
				sys.exit(0)
			elif choice == "?":
				show_updates()
				continue
			else:
				print("Invalid choice. Please enter 1, 2, 3 or ?.")
				continue
			if chosen:
				return chosen


# --- what's new ----------------------------------------------------------------------------------------

def whats_new_lines():
	"""data/whats_new.md as display lines: '# 1.1.5' headings become 'What's new in 1.1.5:'"""
	path = get_data("whats_new_md")
	if not path or not os.path.exists(path):
		return ["Nothing to report yet."]
	lines = []
	with open(path, encoding="utf-8") as file:
		for line in file.read().splitlines():
			if line.startswith("# "):
				lines += ([""] if lines else []) + [f"What's new in {line[2:].strip()}:"]
			elif line.strip():
				lines.append("  " + line.strip())
	return lines or ["Nothing to report yet."]


def show_updates():
	print()
	scroll(whats_new_lines())
	input("\nPress Enter to go back...")


# --- passcodes -------------------------------------------------------------------------------------------

def make_passcode(player, first_prompt):
	"""Ask for a passcode twice until both match, then store it. Empty goes back (returns False)."""
	prompt = first_prompt
	while True:
		print(prompt)
		code = read_secret("> ")
		if not code:
			return False
		print("and again, for approval:")
		again = read_secret("> ")
		if code == again:
			profiles.set_passcode(player, code)
			print("Seems okay.")
			return True
		prompt = "These don't match.. let's try that again, make a passcode you'll remember:"


def approve(player):
	"""It's them if they know the passcode: three tries, then back to the title. A player from before
	passcodes makes one now. Empty goes back."""
	if not profiles.has_passcode(player):
		return make_passcode(player, "Your user has no passcode it seems, let's make one.")
	print(f"\nWelcome back {player}, let's approve it is you, what is your passcode?")
	for left in range(PASSCODE_TRIES - 1, -1, -1):
		code = read_secret("> ")
		if not code:
			return False
		if profiles.check_passcode(player, code):
			print("Seems okay.")
			return True
		if left == 2:
			print("That's not it, you have two more attempts:")
		elif left == 1:
			print("That's not it, one more attempt:")
	print(f"Seems like you are not {player}.\nReturning to title screen.")
	return False


# --- [1] New Player ----------------------------------------------------------------------------------------

def new_player():
	"""A new player name and passcode, straight into their first adventurer"""
	print("\nYou chose to create a new user.")
	while True:
		print("To start you off, please input a name to save your adventures behind")
		name = input("Your name? (leave empty to go back): ").strip()
		if not name:
			return None
		existing = profiles.find_player(name)
		if existing:
			answer = input("Apparently, this user name is in existence, would you like to load your data instead? "
			               "(y/n/leave empty to go back to main) ").strip().lower()
			if not answer:
				return None
			if answer in YES:
				return enter_player(existing)
			print("Then we continue....\n")
			continue
		if not make_passcode(name, f"\nWelcome {name}, let's make a passcode you'll remember:"):
			return None
		player = profiles.create_player(name)  # set_passcode already made it; this gives the stored name
		print("\nNow for your adventurer.")
		return create_adventurer(player)


# --- [2] Continue --------------------------------------------------------------------------------------------

def continue_game():
	"""Pick a player by number, prove it's them, then the adventurer line"""
	players = profiles.player_list()
	if not players:
		print("\nThere are no players yet. Make one with New Player!")
		return None
	while True:
		print("\nWhich is your player then? (empty to return)")
		for i, (name, count) in enumerate(players, 1):
			print(f"  [{i}] {name} ({count} adventurer{'' if count == 1 else 's'})")
		choice = input("\n> ").strip()
		if not choice:
			return None
		if not choice.isdigit() or not 1 <= int(choice) <= len(players):
			print("Invalid choice.")
			continue
		return enter_player(players[int(choice) - 1][0])


def enter_player(player):
	if not approve(player):
		return None
	return adventurer_menu(player)


def create_adventurer(player):
	"""Name, then role, then saved. A name this player already uses asks again."""
	profiles.set_active(player)
	while True:
		name = input(f"A new adventure rises in the dawn for {player}, what shall the adventurer name be? "
		             "(leave empty to go back) ").strip()
		if not name:
			return None
		if get_player(name):
			print("This character exists, please use a different name or load it")
			continue
		adventurer = NewPlayer(name)
		put_new_player(adventurer, quiet=True)
		print(f"{adventurer.name} has been saved. Off you go!")
		return adventurer.player_data(), True


def _row(pd):
	live = Player(pd)
	where = "in town" if pd.in_town else f"depth {pd.distance}"
	return [pd.name, pd.role.capitalize(), pd.level,
	        f"{int(live.current_hp)}/{int(live.max_hp)}", f"{int(live.current_mana)}/{int(live.max_mana)}", where]


def adventurer_menu(player):
	"""One line does it all: L <name> loads, D <name> deletes (y/n first), N makes a new one"""
	profiles.set_active(player)
	while True:
		adventurers = get_adventurers(player)
		if not adventurers:
			print("\nIt seems like your adventurers all got swallowed.. *burps*.")
			if input("Shall we create a new? (y/n) ").strip().lower() in YES:
				chosen = create_adventurer(player)
				if chosen:
					return chosen
				continue
			print("Returning to title screen.")
			return None

		print("\nWhich adventurer shall we touch? Type the action, then space & adventurer name to make it "
		      "(L = Load, D = Delete, N = create a new adventurer, empty to return)\n")
		print(table(["Name", "Class", "Level", "HP", "MP", "Where"], [_row(pd) for pd in adventurers]))
		answer = input("\n> ").strip()
		if not answer:
			return None
		action, _, name = answer.partition(" ")
		action, name = action.lower(), name.strip()
		if action == "n":
			chosen = create_adventurer(player)
			if chosen:
				return chosen
			continue
		if action not in ("l", "d") or not name:
			print("Invalid choice. Example: L Flood or D Flood, or N for a new adventurer.")
			continue
		pd = next((a for a in adventurers if a.name.lower() == name.lower()), None)
		if pd is None:
			print(f'There is no adventurer called "{name}".')
			continue
		if action == "l":
			print(f"\nWelcome back, {pd.name}! Level {pd.level} {pd.role.capitalize()}.")
			return pd, True
		if input("are you sure? (y/n) ").strip().lower() in YES:
			delete_player(pd.name)
			print(f"{pd.name} was swallowed for eternity")
