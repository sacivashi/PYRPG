```
 ____   __   __  ____    ____     ____ 
|  _ \  \ \ / / |  _ \  |  _ \   / ___|
| |_) |  \ V /  | |_) | | |_) | | |  _ 
|  __/    | |   |  _ <  |  __/  | |_| |
|_|       |_|   |_| \_\ |_|      \____|
                           patch v1.1.3
```

# Continuing to settle things

## A little reminder of what we need to do (stuff done are stroke through):

- Choosing to return to town and failing keeps you at the same depth you are at. While the game literally says you have lost the way... And get attacked.. going a step or two back make sense.
- Returning to town at earlier stages and still getting lost, is like... what, bro, it's right there! so I think a little return to town bump up is in place.
- ~~Cooks give no benefits when you are full HP while it was a little intended it's quite a waste of output lines, I think them selling healing food(s) as well (an option to heal or buy) can make sense too since being able to get outside healing except from town shop and at times wandering merchants will be nice.~~
- Fast travel, that is quite a big one, first off, you might come to fast travel's....steed? With lacking amount of gold from the maximum depth you reached (let's say you reached 20~ and it costs 40, you have 25 gold, it only tells you depth 1 costs 2, 20 costs 40). the problem is... Okay with my gold which depth can I go to? I am no mathematician!
- More fast travel shenanigans, Okay let's say you travel the depth you reached, you can instantly go deeper... Feels like a cheat really, and in the first place how does the steed even know what depth you reached??? Lol. Might bump down to max(1,depth_reached - 5), or make it go to a jump of depth fives (5,10,15,....) and your dungeon scouting gives them knowledge(?), or fast travel becomes a two way thing somehow? I will need to think about that
- Dying prints out game over, but obviously you revive, I guess that was from the first step where dying eradicated the adventurer (yeah very hardcore). So it will be replaced
- Dragged back n steps will now be "Your spirit wandered back N steps and found a safe revival space there" (Still with flavor comments to poke fun at you).
- Mana passive return only in fights... will make it so continuing deeper and passive encounters makes the passive mana return work too.
- ~~Gold and EXP: these two are a pretty big deal, gold is easy to come by while EXP is barely earned. Also, exp shows what's left by showing what number of exp% you are at now... needs to be 100 - current exp :v. Also probably lose less exp on death.~~
- Adventurer damage... I think it needs another tackling or thought.
- ~~Enemy damage, some enemies are very...VERY tough and can feel unfair to go against, I think some enemy damage adjustment is needed. or give adventurers more passive % defense next to a block semi nerf... or a whole adventurer HP formula change (might be HP changes really)~~
- Trainers... should I say more?
- The starting screen: loading still makes no sense. You pick "My Adventurers", type your player name from memory, pick a number and then answer "Load or delete?" every single time. For 1.1.3: the second option becomes "Choose Player": "which is your player then?" shows the players, you pick a number, "and your passcode?" (a new thing: set when making a player, players from before set one on their first visit), then "welcome [player]", which obviously shows your adventurers' info (as before), with one line that does it all: L-oad or D-elete an adventurer (example: L Flood / D Flood), or make a new one.

## Some more I thought of:
- Give +magic some more benefits.
- Give +Strength some more benefits.
- Re-evaluate some + stats benefits.
- Adjust exp a little more (it give a little too much since 1.1.2).
- Give some over tuned stats a split into characteristics (like intelligence noticing value, into a character perception for example).

## done in 1.1.2:
- Gold EXP & dying formulas were changed with haste, leveling up never felt better! But numbers can still be skewed.
- HP is way more relevant to all adventurers, yes even the ones starting lower than before.
- Early depth enemies were weakened.
- Healing and other consumables with special passives were added.
- Cooks now also sell you things.
- A small bit of events were added.

## in this patch:
- returning to town earlier has better %: `min(70,max(5,70 - depth))% + 8% on each fail`.
- Passive mana is now actually passive, in fights or not. Every non-fight encounter gives you mana back (int(max mana × 0.10)), and so does every attempt to return to town, succeed or fail, but a little less (int(max mana × 0.08)). And a little more: Hitting an enemy with physical damage grants you int(missing mana * 0.12) mana back per successful hit.
- Choosing to return to town and failing moves back to depth `max(0,your_depth - randint(1,5))` and now says "You make a dash towards town"
- - Success return or depth 0: "You make it safely into town."
- - Fail return: "You run back (randint value) steps backwards, yet get blocked by [enemy]!"
- Dying no longer tells you that your character is permanently dead.
- - Dying return on x steps back: "Your soul leaves your body to wonder where is the safest place to revive, after a search, it found a place after going back [x] steps."
- - Dying return on town: "Your soul leaves your body to wonder where is the safest place to revive, after a search, it could't find anywhere safe, so it landed back in town."
- EXP tone down: ~~((35 × intel bonus + depth) // level + min(35, enemy difficulty × 0.75)) × (1 − min(0.15, max(0, −magic) × 0.05))~~ > (sqrt((30 * depth )) // level + 11) + min(35, max(0.3,intel * 0.1) + enemy difficulty) * (1 - min(0.15,max(0,-magic) * 0.05))