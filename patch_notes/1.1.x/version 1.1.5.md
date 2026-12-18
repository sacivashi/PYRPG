```
 ____   __   __  ____    ____     ____ 
|  _ \  \ \ / / |  _ \  |  _ \   / ___|
| |_) |  \ V /  | |_) | | |_) | | |  _ 
|  __/    | |   |  _ <  |  __/  | |_| |
|_|       |_|   |_| \_\ |_|      \____|
                           patch v1.1.5
```

# Continuing to settle things

## done in 1.1.4:
- Fast travel by jumps of 5, and unlock the jump after reaching the depth + 5.
- You now have a hidden eagle-man companion following you like a creep. Just to report to town.
- You can now travel backwards at depths that are multiple of 30 (30,60,90,120(if one can actually reach that) and so on)
- Fast travel costs are pricier early and work with the modern charisma system. But no worries if you can afford a certain depth, you are told which.


## in this patch:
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
    
- What more? I will make things a bit more animated, like transitions and small little fun things.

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

## Bug fixes:
- Both Health & mana potions now correctly pin to your 5th & 6th inventory slots when possible.