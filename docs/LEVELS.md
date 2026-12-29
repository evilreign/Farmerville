# Levels, XP and rebirth

Speed and Strength are each one number: a level that XP raises. The player sees it, and
the chase compares it with the animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 15 XP |
| Each level after | 25.5% more than the one before up to level 15 (15, 19, 24, 30, ...), then 13% more up to 30, 9% up to 100, 7.9% up to 175, 7.5% up to 250, 2.6% up to 300, 9% up to 350, 6.3% up to 450, 4.8% up to 575, 4.5% up to 700, 3.6% up to 850, 0.9% up to 1,300 and 0.6% after that, without end |
| Level limit | 50, then 100, 175, 250, 350, 450, 575, 700 and so on, one for each rebirth. The step grows by 25 every two rebirths (owner's request). Rebirthing puts both stats back to level 1 |
| Rebirth needs | both stats at the limit; no coin price |
| Rebirth resets | both levels and their XP |
| Rebirth keeps | everything else: coins, farm, barn, items, animals, tickets, gear, minigame upgrades |
| Each rebirth gives | 1.8x XP and 1.4x coins earned, multiplied together with earlier ones, and up to the seventh more land and a bigger barn ([UPGRADES.md](UPGRADES.md)) |
| Running speed | 16 at Speed 1, 26 at 30, 31 at 60, never past 36 (`Levels.runSpeed`) |

XP stops at the limit; none is stored for later. A player who trains at the limit is told so: in red on the level bar,
on a plate at the top every 20 seconds, on a sign by the Rebirth button (`src/client/RebirthGuide.luau`), which says to
rebirth or to train the other stat first, on the
minigame cards all the time, and in a message at most every five minutes for each stat (`tellMaxed` in LevelService). The limits were lower
once. Players who rebirthed then keep their rebirths, levels and bonuses.

No limit is lower than it ever was, so nobody loses a level, and their next rebirth is at the new limit.
Check: `lune run tests/rebirth_levels/check.luau`.

## How the numbers fit together

The two minigames have 36 tiers each, two for every zone of World 1 and 18 for World 2: one free and 35 bought with coins
(`race` and `bull` in `src/shared/Config/Upgrades.luau`). A tier's value is the
XP of a flawless round. An average race earns about 83% of it and an average ride 82%. Dusty's boots and lassos
([UPGRADES.md](UPGRADES.md)) multiply that by up to 240,000, in ten big steps: up to 1,000 in World 1, and five more after it. The minigame tiers
are smaller ones that come in between (19 to 36 are in [TRAINING.md](TRAINING.md)):

| Tier | Zone | Coins | Race XP, flawless | Bull XP, flawless | Bought around level |
|---|---|---|---|---|---|
| 1 | 1 | free | 100 | 110 |  |
| 2 | 1 | 100 | 250 | 280 | 5 |
| 3 | 2 | 600 | 625 | 715 | 5 to 15 |
| 4 | 2 | 1,800 | 1,600 | 1,800 | 15 to 20 |
| 5 | 3 | 5,000 | 3,900 | 4,500 | 30 to 40 |
| 6 | 3 | 12,000 | 9,800 | 11,000 | just after the first rebirth |
| 7 | 4 | 30,000 | 24,000 | 28,000 | after the first rebirth, up to 85 |
| 8 | 4 | 80,000 | 61,000 | 73,000 | 100, around the second rebirth |
| 9 | 5 | 200,000 | 150,000 | 180,000 | 100 to 130 |
| 10 | 5 | 500,000 | 380,000 | 450,000 | 100 to 140 |
| 11 | 6 | 1,500,000 | 950,000 | 1,200,000 | 150, before the third rebirth |
| 12 | 6 | 3,000,000 | 2,400,000 | 3,000,000 | 150 to 165 |
| 13 | 7 | 7,000,000 | 6,000,000 | 7,500,000 | around the third rebirth |
| 14 | 7 | 14,000,000 | 14,000,000 | 18,000,000 | around the third rebirth |
| 15 | 8 | 30,000,000 | 31,000,000 | 40,000,000 | 220 to 240 |
| 16 | 8 | 70,000,000 | 68,000,000 | 87,000,000 | around the fourth rebirth |
| 17 | 9 | 200,000,000 | 150,000,000 | 190,000,000 | around the fourth rebirth |
| 18 | 9 | 500,000,000 | 330,000,000 | 420,000,000 | after the fifth rebirth |

Every tier of the minigames gives 2.5 times the XP of the one before (2.2 times from tier 14, because the last ones gave far too much), and boots and lassos about 4 times, then 3 from tier 7, so a
player feels each one. The message after buying says how much (`Upgrades.xpStep`).

The XP a level needs grows just as fast. So a player with the upgrades they can pay for levels as fast as they should, and one
with old upgrades is as good as stuck until they earn coins (owner's request: a larger requirement, never less XP for a
round). Three tiers and one pair of boots behind takes 50 to 200 times as long. It was 6 to 9 times when tiers gave 1.5 and boots 1.8 times. Change
one of the two (`value` in Upgrades, `Levels.GROWTH`) and the other has to follow, or the game takes longer to beat. Minutes of racing without a break for 25 levels:

| From level | With tier, boots | Minutes | Next tier missing | Those boots missing | Three tiers and those boots missing |
|---|---|---|---|---|---|
| 25 | 4, 3 | 3 | 8 | 13 | 213 |
| 50 | 6, 3 | 4 | 11 | 17 | 286 |
| 100 | 9, 5 | 1 | 2 | 2 | 38 |
| 140 | 11, 5 | 1 | 3 | 4 | 67 |
| 175 | 12, 6 | 1 | 4 | 6 | 92 |
| 200 | 13, 6 | 2 | 4 | 7 | 121 |
| 200 | 14, 6 | 1 | 2 | 3 | 47 |
| 250 | 16, 6 | 3 | 6 | 11 | 136 |

A race takes less time than a ride, so it gives less: 87 to 91% of the bull of the same tier up to the seventh, 84 to 85% up to the tenth and about 80% on the rest. For the same skill Speed and Strength then come in about equally fast, and a tier up in one beats the other.
A race takes about 31 seconds against 37 on the first tier, and 22 against 28 on the last.

A new player starts with no coins and one Zone 1 ticket, so all of these are earned with
animals.

World 1 should take four to five hours: the owner found 8 hours too slow and 3 hours too much XP. In the simulation a
normal player first catches a Zone 9 animal after about 3.3 hours and digs out the mine after 5 (a casual one 4.3 and 6.6), during the fourth rebirth's levels. If the limits or the XP growth
change, check the simulation again.

Simulated hours since the rebirth before, average of three runs with every tier of boots and lassos there is (up to 240,000x). These haven't been checked by playing:

| Rebirth | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Level needed | 50 | 100 | 175 | 250 | 350 |
| Casual player | 1.2 | 0.9 | 1.7 | 2.0 | 1.4 |
| Normal player | 1.0 | 0.7 | 1.3 | 1.5 | 1.3 |

The way from Zone 2 to Zone 5 is short on purpose (owner's request). Minutes to the first catch in each zone, average of eight runs:

| Zone | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|
| Casual player | 20 | 46 | 90 | 109 | 155 | 182 |
| Normal player | 19 | 41 | 75 | 89 | 126 | 149 |
| Normal player before that | 19 | 49 | 98 | 119 | 165 | 194 |

### Pace, by the minute

Compare XP a minute, not a round (owner's request): a race takes 31 seconds on the first tier and 22 on the last, a
ride 37 and 28. With Auto on and the same skill in both, the same tier of race and bull give about the same XP a minute: within
6% for a good player, and the bull up to 15% ahead for an average one from tier 12 on. A bull one tier above the race gives
about 1.35 to 1.5 times the XP a minute, even to somebody who races without a mistake and rides a little late.

That is without the bull's hot streak (docs/TRAINING.md), which came later and puts the bull ahead of the race. A streak pays up to 50% more
XP and also makes rides shorter. With Auto on, a simulated rider who hits 70% of the bucks gets 1.2 times the XP a minute
from before, one who hits 85% 1.5 times, 95% 1.9 times, and one who never misses 2.25 times.

`Levels.WORLD2_TIERS` switches the dearer levels past 300 on, now that runs and bulls 19 to 36 are in the game.

From 300 on, runs and bulls 19 to 36 and boots and lassos 7 to 11 make up for what the levels cost. Past 850 a level costs 0.9%
more than the one before. A rebirth raises the limit by 100 and more, which makes its top levels cost at least 2.5 times as much, for 1.8 times the XP.

Coins come from orders and selling ([ORDERS.md](ORDERS.md)). Prices are set so that one
animal earns back the tickets to its zone in half a minute of plain selling in Zone 1, 8 minutes
in Zone 2, 13 to 20 minutes from Zone 3 to 6 and 20 to 30 after that, and in about half that with orders.

The target for a normal new player is a trip to Zone 2, and the levels to catch a Sheep, after
about 15 minutes.

The animals' stats (`Animals.SPECIES`) are levels too:

| Rebirths | Level limit | What a player at the limit matches |
|---|---|---|
| 0 | 50 | All of Zone 2, and the Emu, the Cow and the Horse. The Ostrich is hard, the Buffalo close to impossible |
| 1 | 100 | All of Zone 3 and Zone 4, where the Lemur is hard. The Flamingo and Macaque of Zone 5 are very hard |
| 2 | 175 | All of Zone 5 and Zone 6. Most of Zone 7 is hard |
| 3 | 250 | All of Zone 7, Zone 8 and Zone 9, where the Lion and Elephant are hard |
| 4 | 350 | Everything in World 1. World 2 opens at 300 (`Worlds.MINE_NEEDS`): all of its zones 1 and 2, and the first two animals of zone 3 |
| 5 | 450 | World 2 zones 3 and 4 |
| 6 | 575 | World 2 zones 5 and 6 |
| 7 | 700 | World 2 zones 7 and 8 |
| 8 | 850 | World 2 zone 9, so everything there is |

World 2 should take twice as long as World 1 (owner's request). In the simulation a normal player digs out the mine after 5.1 hours, first
catches a Zone 9 animal of World 2 after 16.5 and has every animal of both worlds after 17.3 (casual: 6.4, 19.8 and 20.9). The last run and bull
come at about 17 hours, the last boots and lassos at 11.8, so none are missing for World 2.

Older saves had fewer, bigger levels. The first time they load they move to the same share
of a limit of 30, plus 30 for each rebirth (`Levels.clean`), so 10 of 10 becomes 30. If a level comes to need less XP
than a player has saved in it, the rest goes on to the next level. No level is ever taken away.

## For other code

- Server: `src/server/Services/LevelService.luau` (`award`, `info`,
  `addTrainingBoost`, `earnCoins`). Anything that pays a player for playing goes
  through `earnCoins`, or it misses the rebirth bonus. `OrderService` does.
- Client: `State.current.levels` and `State.current.rebirth`; the HUD bars are
  `src/client/UI/LevelBars.luau`.
- `src/client/LevelUp.luau` plays the celebration. It waits while the player's
  `InMinigame` attribute is true.
- `src/client/Training/LevelBar.luau` shows the bar and each level up live during training:
  "LEVEL UP!", light round the body you see (in a race that is your copy on the long course, not your
  real character on the oval), and `LevelUp_Run`, a clip of the arms and head only.
  Such a level is not shown again after the round: no clip, no burst, no banner. Only one that comes
  just as you leave, too late for the bar, gets its banner right then. Check: `lune run tests/level_once/check.luau`.

## The level-up animation

Three standard clips, `LevelUp_Strength`, `LevelUp_Speed` and `LevelUp_Run` (during a round), made by
`assets/animation/level_r15.py` into `src/shared/Clips/LevelUp.luau`. Edit and
publish them exactly like the chase clips (docs/CHASE.md, "Animations"); a live
game needs their ids in `src/shared/Chase/AnimationIds.luau`. A rebirth plays the
Strength clip with bigger golden effects.

To add player clips for another feature, put a module of the same format in
`src/shared/Clips` and load one with `AnimationLibrary.loadClip(humanoid, name)`.

## Trying it

Admins have **Level up both stats** in the Admin menu.
