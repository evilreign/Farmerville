# Levels, XP and rebirth

Speed and Strength are each one number: a level that XP raises. The player sees it, and
the chase compares it with the animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 15 XP |
| Each level after | 25.5% more than the one before up to level 15 (15, 19, 24, 30, ...), then 15.8% more up to 30, 11.8% up to 50, 9.2% up to 100, 8.3% up to 175, 5% up to 250, 3.5% up to 350, 1% up to 1,300 and 0.6% after that, without end |
| Level limit | 50, then 100, 175, 250, 350, 450, 575, 700 and so on, one for each rebirth. The step grows by 25 every two rebirths (owner's request). Rebirthing puts both stats back to level 1 |
| Rebirth needs | both stats at the limit; no coin price |
| Rebirth resets | both levels and their XP |
| Rebirth keeps | everything else: coins, farm, barn, items, animals, tickets, gear, minigame upgrades |
| Each rebirth gives | 1.8x XP and 1.4x coins earned, multiplied together with earlier ones, and up to the seventh more land and a bigger barn ([UPGRADES.md](UPGRADES.md)) |
| Running speed | 16 at Speed 1, 26 at 30, 31 at 60, never past 36 (`Levels.runSpeed`) |

XP stops at the limit; none is stored for later. A player who trains at the limit is told so: on the level bar and the
minigame cards all the time, and in a message at most every five minutes for each stat (`tellMaxed` in LevelService). The limits were lower
once. Players who rebirthed then keep their rebirths, levels and bonuses.

No limit is lower than it ever was, so nobody loses a level, and their next rebirth is at the new limit.
Check: `lune run tests/rebirth_levels/check.luau`.

## How the numbers fit together

The two minigames have 18 tiers each, two for every zone of World 1: one free and 17 bought with coins
(`race` and `bull` in `src/shared/Config/Upgrades.luau`). A tier's value is the
XP of a flawless round. An average race earns about 83% of it and an average ride 82%. Dusty's boots and lassos
([UPGRADES.md](UPGRADES.md)) multiply that by up to 240,000, in ten big steps: up to 1,000 in World 1, and five more after it. The minigame tiers
are 17 smaller ones that come in between:

| Tier | Zone | Coins | Race XP, flawless | Bull XP, flawless | Bought around level, before the pace of World 1 was raised |
|---|---|---|---|---|---|
| 1 | 1 | free | 100 | 110 |  |
| 2 | 1 | 100 | 250 | 280 | 5 |
| 3 | 2 | 600 | 625 | 715 | 10 to 15 |
| 4 | 2 | 2,500 | 1,600 | 1,800 | 15 to 20 |
| 5 | 3 | 7,500 | 3,900 | 4,500 | 30 to 35 |
| 6 | 3 | 20,000 | 9,800 | 11,000 | 40, or just after the first rebirth |
| 7 | 4 | 50,000 | 24,000 | 28,000 | 50, after the first rebirth |
| 8 | 4 | 120,000 | 61,000 | 73,000 | 70 to 80 |
| 9 | 5 | 250,000 | 150,000 | 180,000 | 85 to 90 |
| 10 | 5 | 500,000 | 380,000 | 450,000 | 95 to 120, before or after the second rebirth |
| 11 | 6 | 1,000,000 | 950,000 | 1,200,000 | 90 to 110 |
| 12 | 6 | 2,000,000 | 2,400,000 | 3,000,000 | 120 to 130 |
| 13 | 7 | 4,000,000 | 6,000,000 | 7,500,000 | 140 |
| 14 | 7 | 8,000,000 | 15,000,000 | 19,000,000 | around the third rebirth |
| 15 | 8 | 12,000,000 | 37,000,000 | 47,000,000 | 120, after the third rebirth |
| 16 | 8 | 20,000,000 | 93,000,000 | 120,000,000 | around the fourth rebirth |
| 17 | 9 | 35,000,000 | 230,000,000 | 290,000,000 | 140 to 220 |
| 18 | 9 | 60,000,000 | 580,000,000 | 740,000,000 | 220 to 250 |

Every tier of the minigames gives 2.5 times the XP of the one before, and boots and lassos about 4 times, then 3 from tier 7, so a
player feels each one. The message after buying says how much (`Upgrades.xpStep`).

The XP a level needs grows just as fast. So a player with the upgrades they can pay for levels as fast as they should, and one
with old upgrades is as good as stuck until they earn coins (owner's request: a larger requirement, never less XP for a
round). Three tiers and one pair of boots behind takes about 65 times as long. It was 6 to 9 times when tiers gave 1.5 and boots 1.8 times. Change
one of the two (`value` in Upgrades, `Levels.GROWTH`) and the other has to follow, or the game takes longer to beat. Minutes of racing without a break for 25 levels:

| From level | With tier, boots | Minutes | Next tier missing | Those boots missing | Three tiers and those boots missing |
|---|---|---|---|---|---|
| 25 | 4, 3 | 6 | 16 | 25 | 415 |
| 50 | 6, 3 | 11 | 27 | 43 | 706 |
| 100 | 9, 5 | 2 | 4 | 6 | 106 |
| 140 | 11, 5 | 3 | 9 | 13 | 221 |
| 175 | 12, 6 | 3 | 9 | 14 | 230 |
| 200 | 13, 6 | 2 | 6 | 10 | 167 |
| 200 | 14, 6 | 1 | 2 | 4 | 66 |
| 250 | 16, 6 | 1 | 4 | 6 | 93 |
| 350 | 18, 6 | 3 | 7 | 11 | 177 |

A race takes less time than a ride, so it gives less: 87 to 91% of the bull of the same tier up to the seventh, 84 to 85% up to the tenth and about 80% on the rest. For the same skill Speed and Strength then come in about equally fast, and a tier up in one beats the other.
A race takes about 31 seconds against 37 on the first tier, and 22 against 28 on the last.

A new player starts with no coins and one Zone 1 ticket, so all of these are earned with
animals.

World 1 should take four to five hours: the owner found 8 hours too slow and 3 hours too much XP. In the simulation a
normal player first catches a Zone 9 animal after about 4.2 hours (a casual one 5.1, one who trains whenever they can 4.1), during the fourth rebirth's levels. If the limits or the XP growth
change, check the simulation again.

Simulated hours since the rebirth before, average of three runs with every tier of boots and lassos there is (up to 240,000x). These haven't been checked by playing:

| Rebirth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Level needed | 50 | 100 | 175 | 250 | 350 | 450 | 575 | 700 |
| Casual player | 1.5 | 1.5 | 1.9 | 0.9 | 1.1 | 1.0 | 1.2 | 1.2 |
| Normal player | 1.2 | 1.0 | 1.6 | 0.8 | 0.8 | 0.8 | 0.9 | 0.9 |
| Trains whenever they can | 1.2 | 0.9 | 1.7 | 0.8 | 0.7 | 1.0 | 0.8 | 0.7 |

### Pace, by the minute

Compare XP a minute, not a round (owner's request): a race takes 31 seconds on the first tier and 22 on the last, a
ride 37 and 28. With Auto on and the same skill in both, the same tier of race and bull give about the same XP a minute: within
6% for a good player, and the bull up to 15% ahead for an average one from tier 12 on. A bull one tier above the race gives
about 1.35 to 1.5 times the XP a minute, even to somebody who races without a mistake and rides a little late.

Past 350 a level costs 1% more than the one before. A rebirth raises the limit by 100 and more, which makes its
top levels cost at least 2.6 times as much, for 1.8 times the XP. The boots and lassos of tiers 7 to 11 make up for that.

Coins come from orders and selling ([ORDERS.md](ORDERS.md)). Prices are set so that one
animal earns back the tickets to its zone in half a minute of plain selling in Zone 1, 8 minutes
in Zone 2 and about 20 minutes from Zone 3 on, and in about half that with orders.

The target for a normal new player is a trip to Zone 2, and the levels to catch a Sheep, after
about 15 minutes.

The animals' stats (`Animals.SPECIES`) are levels too:

| Rebirths | Level limit | What a player at the limit matches |
|---|---|---|
| 0 | 50 | All of Zone 2, and the Emu, the Cow and the Horse. The Ostrich is hard, the Buffalo close to impossible |
| 1 | 100 | All of Zone 3 and Zone 4, where the Lemur is hard. The Flamingo and Macaque of Zone 5 are very hard |
| 2 | 175 | All of Zone 5 and Zone 6. Most of Zone 7 is hard |
| 3 | 250 | All of Zone 7, Zone 8 and Zone 9, where the Lion and Elephant are hard |
| 4 and up | 350 and up | Everything in World 1 |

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
