```
 ____   __   __  ____    ____     ____ 
|  _ \  \ \ / / |  _ \  |  _ \   / ___|
| |_) |  \ V /  | |_) | | |_) | | |  _ 
|  __/    | |   |  _ <  |  __/  | |_| |
|_|       |_|   |_| \_\ |_|      \____|
                           patch v1.1.5
```

# Continuing to settle things

## A little reminder of what we need to do (stuff done are stroke through):

- ~~Choosing to return to town and failing keeps you at the same depth you are at. While the game literally says you have lost the way... And get attacked.. going a step or two back make sense.~~
- ~~Returning to town at earlier stages and still getting lost, is like... what, bro, it's right there! so I think a little return to town bump up is in place.~~
- ~~Cooks give no benefits when you are full HP while it was a little intended it's quite a waste of output lines, I think them selling healing food(s) as well (an option to heal or buy) can make sense too since being able to get outside healing except from town shop and at times wandering merchants will be nice.~~
- ~~Fast travel, that is quite a big one, first off, you might come to fast travel's....steed? With lacking amount of gold from the maximum depth you reached (let's say you reached 20~ and it costs 40, you have 25 gold, it only tells you depth 1 costs 2, 20 costs 40). the problem is... Okay with my gold which depth can I go to? I am no mathematician!~~
- ~~More fast travel shenanigans, Okay let's say you travel the depth you reached, you can instantly go deeper... Feels like a cheat really, and in the first place how does the steed even know what depth you reached??? Lol. Might bump down to max(1,depth_reached - 5), or make it go to a jump of depth fives (5,10,15,....) and your dungeon scouting gives them knowledge(?), or fast travel becomes a two way thing somehow? I will need to think about that~~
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

## done in 1.1.4:
- Fast travel by jumps of 5, and unlock the jump after reaching the depth + 5.
- You now have a hidden eagle-man companion following you like a creep. Just to report to town.
- You can now travel backwards at depths that are multiple of 30 (30,60,90,120(if one can actually reach that) and so on)
- Fast travel costs are pricier early and work with the modern charisma system. But no worries if you can afford a certain depth, you are told which.


## in this patch:

I am about sure we can hit what is left from the list. Lets go!

- The starting screen: Yes I know the whole json wiping was done not long ago. But I have to add more to it for next starting screen remake to work, but the good news is... wiping is not needed this time c;.

> json levels, hopefully for the last time lol. Adding passcode system example:

```
{
"Players" : {
    "Player's name" : {
        "Passcode" : "doing your mom"
        "Adventurers" : [{
        
            "name": "",
            "role": "",
            "level": 0,
            "hp": 0,
            "max_hp": 0,
            "stats": {
                "Strength": 0,
                "Agility": 0,
                "Intelligence": 0,
                "Defense": 0,
                "Magic": 0,
                "Luck": 0
            },
            "gold": 0,
            "loot": [
                ""
            ],
            "equipped": null
        }]
        "Unlocks":
        {
            1
            2
            3
        }
    }
}
}
```
# New start, fresh as a rotten tomato...wait:

    - Starting options will now be: 1. New Player, 2. Continue, 3. Exit , ? - Updates.

```
 ____   __   __  ____    ____     ____ 
|  _ \  \ \ / / |  _ \  |  _ \   / ___|
| |_) |  \ V /  | |_) | | |_) | | |  _ 
|  __/    | |   |  _ <  |  __/  | |_| |
|_|       |_|   |_| \_\ |_|      \____|
                           patch v1.1.5

[1] New Player  [2] Continue    [3] Exit

(respond ? to check what is new)
```
    
- What more? I make things a bit more animated, like transitions and small little fun things.

> Choices, gotta love em, like mcdonald's.. is it obvious I am hungry?

### New Player:

    - Stays about the same, only change is:
```
You chose to create a new user.
To start you off, please input a name to save your adventures behind
your name?:

abc

Welcome abc, let's make a passcode you'll remember:

doingyourmom (will be hidden like ********)

and again, for approval:

************

Seems okay.

Now for your adventurer.
A new adventure rises in the dawn for abc, what shall the adventurer name be?

poopypants
```
- What if it is not okay (aka doesn't match)?
- New player:

    - Stays about the same, only change is:
```
You chose to create a new user.
To start you off, please input a name to save your adventures behind
your name?:

abc

Welcome abc, let's make a passcode you'll remember:

doingyourmom (will be hidden like ********)

and again, for approval:

************

These don't match.. let's try that again, make a passcode you'll remember:

********

and again, for approval:

********

Seems okay.

Now for your adventurer.
A new adventure rises in the dawn for abc, what shall the adventurer name be?

poopypants
```

### Continue:

This is where things change the most!

```
which is your player then (empty to return)?
[numbered list of existing players to choose]

1

Welcome back [player], let's approve it is you, what is your passcode?

doingyourmom (shown as ************)

which adventurer shall we touch? type the action, then space & adventurer name to make it (L = Load, D = Delete, N = create a new adventurer)
[list of adventurer names and states]

L poopypants
```

### Player with no passcode from last patches:

```
which is your player then (empty to return)?
1: playerplayerlastpatchnopass

1

Your user has no passcode it seems, let's make one.

(from here it's the same flow as New player passcode).

```

### Player with passcode but their brain stinky :
```
which is your player then (empty to return)?
[numbered list of existing players to choose]

1

Welcome back [player], let's approve it is you, what is your passcode?

let's say it's buffalo_wings, but I don't remember:

****

That's not it, you have two more attempts:

*****

That's not it, one more attempt:
******

Seems like you are not [player].
returning to title

OR
That's not it, you have two more attempts:
*************

Seems okay

(rest of flow)
```

### Deletion:
```
D poopypants

are you sure? (y/n)

n

which adventurer....

OR

y

poopypants was swallowed for eternity

which adventurer....

OR, no adventurers cases:

It seems like your adventurers all got swallowed.. *burps*.
Shall we create a new? (y/n)

y

A new adventure rises in the dawn for player's name, what shall the adventurer name be?

OR

n

Returning to title screen.
```

### N:

```
(same as creating adventurer before, just moved to reacting with N.)
```

