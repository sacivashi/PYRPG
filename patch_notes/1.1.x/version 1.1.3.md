```
 ____   __   __  ____    ____     ____ 
|  _ \  \ \ / / |  _ \  |  _ \   / ___|
| |_) |  \ V /  | |_) | | |_) | | |  _ 
|  __/    | |   |  _ <  |  __/  | |_| |
|_|       |_|   |_| \_\ |_|      \____|
                           patch v1.1.3
```

# Continuing to settle things

## Some more I things to do:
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
- EXP tone down: ~~((35 × intel bonus + depth) // level + min(35, enemy difficulty × 0.75)) × (1 − min(0.15, max(0, −magic) × 0.05))~~ > ((sqrt(30 × depth + 100) + max(0.3, intel × 0.8)) // level + min(35, difficulty)) * (1 − min(0.15, |negative Magic| × 0.05))