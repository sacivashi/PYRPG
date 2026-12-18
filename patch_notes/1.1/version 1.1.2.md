```
 ____   __   __  ____    ____     ____ 
|  _ \  \ \ / / |  _ \  |  _ \   / ___|
| |_) |  \ V /  | |_) | | |_) | | |  _ 
|  __/    | |   |  _ <  |  __/  | |_| |
|_|       |_|   |_| \_\ |_|      \____|
                           patch v1.1.2
```

# version 1.1.2, settling things slowly.

Let's make a hasty start and mess things up a little.

## Last changes:
- Game shell/terminal more colorful and game-like.
- One more role has been added as an unlock next to an item.
- Saves, loads, deletions, unlocks are now personal per player rather than just character. Which also brought better json levels.
- Introduced new game mechanic passive "create" where the character creates a useable item in combat if it doesn't have that item.
- Made some flavors replace the normal text (the ones who fit that).

## Incoming:

Let's have a real chat, a lot of mechanics in the game still don't like to make sense or need a change for the better. So examples and the brain storming is initiated!

### Brain mashing stuff to do: 

- Choosing to return to town and failing keeps you at the same depth you are at. While the game literally says you have lost the way... And get attacked.. going a step or two back make sense more towards "You make a dash back to the town's safety, as you do an enemy blocks your path back, it's a(n) x!"
- Returning to town at earlier stages and still getting lost, is like... what, bro, it's right there! so I think a little return to town bump up is in place: min(75,max(5,75 - depth))% + 8% on each fail
- Cooks give no benefits when you are full HP while it was a little intended it's quite a waste of output lines, I think them selling healing food(s) as well (an option to heal or buy) can make sense too since being able to get outside healing except from town shop and at times wandering merchants will be nice.
- Fast travel, that is quite a big one, first off, you might come to fast travel's....steed? With lacking amount of gold from the maximum depth you reached (let's say you reached 20~ and it costs 40, you have 25 gold, it only tells you depth 1 costs 2, 20 costs 40). the problem is... Okay with my gold which depth can I go to? I am no mathematician!
- More fast travel shenanigans, Okay let's say you travel the depth you reached, you can instantly go deeper... Feels like a cheat really, and in the first place how does the steed even know what depth you reached??? Lol. Might bump down to max(1,depth_reached - 5), or make it go to a jump of depth fives (5,10,15,....) and your dungeon scouting gives them knowledge(?), or fast travel becomes a two way thing somehow? I will need to think about that
- Dying prints out game over, but obviously you revive, I guess that was from the first step where dying eradicated the adventurer (yeah very hardcore). So it will be replaced
- Dragged back n steps will now be "Your spirit wandered back N steps and found a safe revival space there" (Still with flavor comments to poke fun at you).
- Mana passive return only in fights... will make it so continuing deeper and passive encounters makes the passive mana return work too.
- Gold and EXP: these two are a pretty big deal, gold is easy to come by while EXP is barely earned. Also, exp shows what's left by showing what number of exp% you are at now... needs to be 100 - current exp :v. Also probably lose less exp on death.
- Adventurer damage... I think it needs another tackling or thought.
- Enemy damage, some enemies are very...VERY tough and can feel unfair to go against, I think some enemy damage adjustment is needed. or give adventurers more passive % defense next to a block semi nerf... or a whole adventurer HP formula change (might be HP changes really)
- Trainers... should I say more?
- The starting screen: loading still makes no sense. You pick "My Adventurers", type your player name from memory, pick a number and then answer "Load or delete?" every single time. For 1.1.3: the second option becomes "Choose Player": "which is your player then?" shows the players, you pick a number, "and your passcode?" (a new thing: set when making a player, players from before set one on their first visit), then "welcome [player]", which obviously shows your adventurers' info (as before), with one line that does it all: L-oad or D-elete an adventurer (example: L Flood / D Flood), or make a new one.

## doing this patch:
- Enemy nerfs.
- EXP formula.
- EXP lost formula.
- HP formula.
- gold formula.
- Healing and other consumables with special passives.
- Un-droppable & un-purchaseable & unsellable things now have one keyword: Bound.
- I thought about some more fun events to tackle.
- Some more enemies!
- exp x% to next level
## more events:

- A random young traveler challenges you to a race... and things happen! (stat check at most)
- A random area that seems super safe to be resting at, 100% resting chance but restoration value can be between 15% of max hp, 30% of max HP or a whopping.... 100% HP (same to mana)! yippee!
- You foresee an enemy from afar, and get a chance to surprise attack or sneak past! (stat checks as well).
- You find a hidden trap door with stairs leading to the unknown, could skip a couple of steps... or be a basement to something evil!
- probably a one time event: You find a nest with giant eggs, but it's up a hill you need the power to climb, failing to reach in time may trigger an enemy to approach! (stat checks)' getting the eggs to a cook triggers a special sequence. succeed or fail; still one time probably.

## consumable items:
> I will write them plainly because obviously consumable.

- Sausage(s): cook stock, on consumption, heal for 7 HP. Special consumable passive: When 3 are consumed, get +1 strength
- Mushroom(s) or cook's mushroom: mushrooms drop in combat, cook's mushrooms found at cooks; on consumption, may trigger different effects as like; heal 4 HP or full HP heal or regain 7 mana, or (somewhat new mechanic) be confused; choosing to do physical damage may hurt yourself, or miss the enemy, or target a different enemy (if there is another enemy). or be "high" (new mechanic); choosing to continue deeper **may** actually go a step back, this happens 3 times on choosing to go deeper. Cooks' mushrooms always give one positive effect.
- Giant eggs (name may change): Bring those to a cook for a one time special cook wares 40% discounts! consumed if chosen when you find a cook. Or on consumption: heal 50% of max HP, and for the next 3 depths, have *=1.5 strength and *=0.5 agi.
- Soup: cook stock, on consumption, +=0.5 (you need two soups for a full +1) to all stats... except for charisma, also gain +=2 to max HP. Good soup, but pricey ;) always costs 200 gold... better save up champion.
- Sandwich: on consumption heal 5 HP, and regain 5 mana, unique passive: on consumption, become a bound "Half sandwich"
- Half sandwich: on consumption heal 5 HP, and regain 5 mana, unique passive: on consumption, become a bound "Quarter sandwich".
- Quarter sandwich: on consumption heal 5 HP, and regain 5 mana
- Coffee bean(s): Sold at shops other than cooks'. can only be consumed in combat. on consumption, gain +=2 agi for the combat.
- Rotten food(s): can be dropped and sometimes found at cooks' wares sold for low prices. on consumption, lower your strength by 0.3 and lower your charisma by 0.3. may make them a common drop from certain enemies but who knows lol.
- Banana(s): Potassium! +=6 mana. unique passive; consuming a banana in combat leaves a peel. An enemy may slip on it and takes min(20,max_HP * 0.30) damage (as searing damage), slip rates depend on enemy's luck. enemies who are ghosts (or ghost like), can fly, or are death (cough) cannot slip... no feet there baka! Only one peel can exist at a time (till slipped on).

## consumable fixes:
- Nuts: When deez are sold by merchants, they have a stock of 10 nuts instead of 1 nut... nuts can be bought only in pairs... kek. also will add them to cooks' wares. no more 1 nut at shops!
- HP & MANA potions: like in store, I feel like they should be bound to the 5th and 6th slot... so close to 6 7. also a little late game buff, heal/regain ~~20~~ > max(flat 15,missing HP/MANA * 0.45). I know the early heal is lower but it matches up with HP & EXP current changes, also either way early game depth(s) adventurers take less damage than on depth 15 and above.

## Transitional difficulty enemies nerfs:

> Additionally I am still nerfing the enemies that may come around 10+ depth and prove to be hard hitters or one shot probable:

|Name|Corruption|HP|Attack|Defense|Speed|Luck|
|----|----------|--|------|-------|-----|----|
|Orc|0|~~52~~ > 50|~~20~~ > 11|~~10~~ > 13|~~-5~~ > -8|0|
|Panda|0|~~43~~ > 39|~~25~~ > 13|~~13~~ > 8|~~20~~ > 12|7|
|Troll|0|~~150~~ > 115|~~35~~ > 28|~~40~~ > 30|~~1~~ > 3|~~3~~ > 1|
|Wolf|0|~~17~~ > 15|~~20~~ > 15|~~6~~ > 3|~~20~~ > 10|~~17~~ > 9|
|Wraith|0|~~16~~ > 15|~~-4~~ > -5|~~3~~ > 0|~~-18~~ > -10|~~16~~ > 4|

> And changing logic:

- enemy -def reflect: ~~min(11, |Defense| × 0.4)%~~ > min(65, |Defense| × 1.5)% (of flat physical damage received, without bonuses). get your spells, searing abilities & bombs out!

## HP & EXP & dying:
- EXP formula: ~~(enemy difficulty / 10) × INT bonus × max(0.2, 1 − (level − 1) × 0.05) × −Magic penalty~~ > `((35 × intel bonus + depth) // level + min(35, enemy difficulty × 0.75)) × (1 − min(0.15, max(0, −magic) × 0.05))`. Intelligence adds +1% per point to the base 35 (so it matters most early on), and -Magic takes 5% per point, up to -15%, off the total. This way early on leveling up comes quicker in fewer fights. yes I know, quite the math lol but it works.
- EXP lost at death: ~~current EXP × 0.20~~ > `max(2,sqrt(level + enemy difficulty + your EXP % as a number (50% = 50) * 2 + depth) * 0.8) points off your EXP bar` (say you're at 80% EXP and the formula comes out to 11: 80 − 11 = 69% EXP... nice).
- HP formula: give both more & less, connects to exp changes: ~~max(22, |Strength| × 0.95 + |Defense| × 2.3)~~ > `level * 3 + (abs(strength) * 0.95 + abs(defense) * 2.5) + 10`.
- EXP to next level: ~~EXP x% to next level~~ > Earn (100 - current exp)% to level.
- Gold formula: ~~random(max(5, luck × 0.42), max(low + 5, luck × 1.8))~~ > `int(min(60 + max(0, luck * 0.6), (5 + enemy difficulty + depth) * 0.5) + max(0, luck * 0.4))`.

## Enemies:
> closing this patch up with the enemies add up:

|Name|Corruption|HP|Attack|Defense|Speed|Luck|info|
|----|----------|--|------|-------|-----|----|----|
|Cactuseer|0|143|8|-20|0|0||
|Cockatrice|0|66|17|7|17|-8|Event enemy|
|???|0|24|6|9|12|1|unlock-able|
|Shroomling|1|20|2|5|0|-5||