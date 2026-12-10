```
 ____   __   __  ____    ____     ____ 
|  _ \  \ \ / / |  _ \  |  _ \   / ___|
| |_) |  \ V /  | |_) | | |_) | | |  _ 
|  __/    | |   |  _ <  |  __/  | |_| |
|_|       |_|   |_| \_\ |_|      \____|
                           patch v1.1.4
```

# Continuing to settle things

## A little reminder of what we need to do (stuff done are stroke through):

- ~~Choosing to return to town and failing keeps you at the same depth you are at. While the game literally says you have lost the way... And get attacked.. going a step or two back make sense.~~
- ~~Returning to town at earlier stages and still getting lost, is like... what, bro, it's right there! so I think a little return to town bump up is in place.~~
- ~~Cooks give no benefits when you are full HP while it was a little intended it's quite a waste of output lines, I think them selling healing food(s) as well (an option to heal or buy) can make sense too since being able to get outside healing except from town shop and at times wandering merchants will be nice.~~
- Fast travel, that is quite a big one, first off, you might come to fast travel's....steed? With lacking amount of gold from the maximum depth you reached (let's say you reached 20~ and it costs 40, you have 25 gold, it only tells you depth 1 costs 2, 20 costs 40). the problem is... Okay with my gold which depth can I go to? I am no mathematician!
- More fast travel shenanigans, Okay let's say you travel the depth you reached, you can instantly go deeper... Feels like a cheat really, and in the first place how does the steed even know what depth you reached??? Lol. Might bump down to max(1,depth_reached - 5), or make it go to a jump of depth fives (5,10,15,....) and your dungeon scouting gives them knowledge(?), or fast travel becomes a two way thing somehow? I will need to think about that
- ~~Dying prints out game over, but obviously you revive, I guess that was from the first step where dying eradicated the adventurer (yeah very hardcore). So it will be replaced~~
- ~~Dragged back n steps will now be "Your spirit wandered back N steps and found a safe revival space there" (Still with flavor comments to poke fun at you).~~
- ~~Mana passive return only in fights... will make it so continuing deeper and passive encounters makes the passive mana return work too.~~
- ~~Gold and EXP: these two are a pretty big deal, gold is easy to come by while EXP is barely earned. Also, exp shows what's left by showing what number of exp% you are at now... needs to be 100 - current exp :v. Also probably lose less exp on death.~~
- Adventurer damage... I think it needs another tackling or thought.
- ~~Enemy damage, some enemies are very...VERY tough and can feel unfair to go against, I think some enemy damage adjustment is needed. or give adventurers more passive % defense next to a block semi nerf... or a whole adventurer HP formula change (might be HP changes really)~~
- Trainers... should I say more?
- The starting screen: loading still makes no sense. You pick "My Adventurers", type your player name from memory, pick a number and then answer "Load or delete?" every single time. The second option becomes "Choose Player": "which is your player then?" shows the players, you pick a number, "and your passcode?" (a new thing: set when making a player, players from before set one on their first visit), then "welcome [player]", which obviously shows your adventurers' info (as before), with one line that does it all: L-oad or D-elete an adventurer (example: L Flood / D Flood), or make a new one.
- Give +magic some more benefits.
- Give +Strength some more benefits.
- Re-evaluate some + stats benefits.
- ~~Adjust exp a little more (it give a little too much since 1.1.2).~~
- Give some over tuned stats a split into characteristics (like intelligence noticing value, into a character perception for example).


## done in 1.1.3:
- Dying no longer says game over, rejoice.
- Early town returns have better odds (up to 70% at low depths).
- Failed town returns move you closer to town, up to 5 steps backwards from where you were. And if that reaches town, you made it after all.
- Passive mana regeneration is now actually passive without waiting for a fight, and active as well (hitting enemies physically gives mana back as well).
- EXP formula is now better than before, less exp, still more early, lowers late, and gives less for groups. I will keep an eye on it still.

## in this patch:
- Fast travel forwards: Okay so I got the idea for fast travel, fast travel now goes to jumps of fives, you open the fast travel point each time you go at least 5 steps above it (x+5, example: depth 10 fast travel comes after you reach at least depth 15). No scouting needed, an eagle-man follows your journey and delivers the town the info needed.
- Fast travel back: I think every 30 depth(s) should be a nice point of "we set up a small camp and have another stable here!". I guess you could say it's another encounter of sort. But 100% to happen *shrugs*, costs money to the value as well ofc. Gets you back per 5 depth jumps, up to 0 (town) of course, you can choose not to go back. "You reached a steed point, you can pay to travel back"
- New fast travel costs, since it goes by 5 jumps: max(5, 8 + depth * 1.2 + depth**2 / 200 + level × 0.5 − charisma × 0.8)
- Now for the moment you all been waiting for......
- Are you ready?
- Are you sure?
- You better be.
- Okay, okay, fast travel steed now shows you what depth you can afford with your gold! example: let's say depth 15 at level 5 with 0 charisma costs 29 gold, you have 14 gold. "You can afford going depth 5 with 14 gold." :D so yeah in case you can afford a depth that isn't the deepest, you get a "You can afford going depth [x] with [y] gold."