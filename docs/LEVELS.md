# Levels, XP and rebirth

Speed and Strength are each one number: a level that XP raises. The player sees it, and
the chase compares it with the animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 15 XP |
| Each level after | 15% more than the one before up to level 30 (15, 17, 20, 23, ... ), then 11.2% more up to 50, 9.7% up to 60, 7.3% up to 120, 5.5% up to 200, 3.7% up to 300, 0.9% up to 1,000 and 0.6% after that, without end |
| Past what the upgrades train to | XP counts half, a quarter, an eighth and so on for each level, down to a hundredth |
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
([UPGRADES.md](UPGRADES.md)) multiply that by up to 7,600, in ten big steps: up to 240 in World 1, and five more after it. The minigame tiers
are 17 smaller ones that come in between:

| Tier | Zone | Coins | Race XP, flawless | Bull XP, flawless | Trains to level |
|---|---|---|---|---|---|
| 1 | 1 | free | 100 | 110 | 8 |
| 2 | 1 | 100 | 200 | 226 | 14 |
| 3 | 2 | 600 | 400 | 458 | 19 |
| 4 | 2 | 2,500 | 800 | 919 | 25 |
| 5 | 3 | 7,500 | 1,600 | 1,840 | 32 |
| 6 | 3 | 20,000 | 3,200 | 3,680 | 39 |
| 7 | 4 | 50,000 | 6,400 | 7,370 | 50 |
| 8 | 4 | 120,000 | 12,800 | 15,200 | 61 |
| 9 | 5 | 250,000 | 25,600 | 29,900 | 74 |
| 10 | 5 | 500,000 | 51,200 | 60,100 | 87 |
| 11 | 6 | 1,000,000 | 102,000 | 128,000 | 101 |
| 12 | 6 | 2,000,000 | 205,000 | 257,000 | 116 |
| 13 | 7 | 4,000,000 | 410,000 | 515,000 | 133 |
| 14 | 7 | 8,000,000 | 819,000 | 1,030,000 | 151 |
| 15 | 8 | 12,000,000 | 1,640,000 | 2,080,000 | 171 |
| 16 | 8 | 20,000,000 | 3,280,000 | 4,150,000 | 192 |
| 17 | 9 | 35,000,000 | 6,550,000 | 8,330,000 | 215 |
| 18 | 9 | 60,000,000 | 13,100,000 | 16,700,000 | 240 |

Every tier of the minigames gives twice the XP of the one before, and boots and lassos three times, then twice from tier 7, so a
player feels each one (owner's request). The message after buying says how much (`Upgrades.xpStep`).

### Where an upgrade stops

An upgrade only carries a player so far, so they have to earn coins for the next (owner's request). The level XP drops off from
is what the race or bull trains to, in the table above, plus what the boots or lasso add: 5 (tier 2), 11 (tier 3), 18 (tier 4), 39 (tier 5), 62 (tier 6), 210 (tier 7), 460 (tier 8), 760 (tier 9), 1110 (tier 10); with tier 11 it
never does (`Upgrades.reach`). At that level XP counts half, then half as much again with every level, down to a hundredth
(`Levels.counts`). It isn't a hard stop, but training on takes over 40 minutes of flawless rounds for each stat where the
coins for the next upgrade take less to earn. After World 1 the prices are about 1 to 2.5 hours of earning, and training on takes days. Check: `lune run tests/training_wall/check.luau`.

The sign-up card, the bar during training, the result and a message at most every five minutes tell the player they have
outgrown the run or bull, and which upgrade to buy: the cheapest that gets them further (`Upgrades.slowAdvice`). The XP on the card is
what would count at their level. Nobody loses a level: a player who was already past it keeps theirs and needs the next upgrade to go on.

What simulated players need, in the order a normal one buys, with what they earned a minute in the 25 minutes before buying:

| Upgrade, for both stats | Level where XP drops off without it | Coins for both | Minutes of earning, casual | normal | grinder |
|---|---|---|---|---|---|
| Race and bull 2 | 8 | 200 | 1 | 1 | 1 |
| Race and bull 3 | 14 | 1,200 | 5 | 2 | 3 |
| Boots and lasso 2 | 19 | 2,000 | 5 | 4 | 5 |
| Race and bull 4 | 24 | 5,000 | 9 | 9 | 9 |
| Boots and lasso 3 | 30 | 12,000 | 7 | 11 | 16 |
| Race and bull 5 | 36 | 15,000 | 7 | 7 | 10 |
| Race and bull 6 | 43 | 40,000 | 14 | 13 | 18 |
| Boots and lasso 4 | 50 | 60,000 | 10 | 10 | 9 |
| Race and bull 7 | 57 | 100,000 | 14 | 14 | 13 |
| Race and bull 8 | 68 | 240,000 | 16 | 13 | 16 |
| Race and bull 9 | 79 | 500,000 | 20 | 17 | 16 |
| Boots and lasso 5 | 92 | 800,000 | 21 | 20 | 14 |
| Race and bull 10 | 113 | 1,000,000 | 9 | 6 | 7 |
| Race and bull 11 | 126 | 2,000,000 | 17 | 13 | 13 |
| Race and bull 12 | 140 | 4,000,000 | 22 | 22 | 14 |
| Boots and lasso 6 | 155 | 10,000,000 | 10 | 17 | 9 |
| Race and bull 13 | 178 | 8,000,000 | 3 | 5 | 3 |
| Race and bull 14 | 195 | 16,000,000 | 5 | 5 | 6 |
| Race and bull 15 | 213 | 24,000,000 | 8 | 7 | 9 |
| Race and bull 16 | 233 | 40,000,000 | 11 | 10 | 13 |
| Race and bull 17 | 254 | 70,000,000 | 4 | 4 | 5 |
| Race and bull 18 | 277 | 120,000,000 | 7 | 7 | 9 |
| Boots and lasso 7 | 302 | 2,000,000,000 | 71 | 70 | 73 |
| Boots and lasso 8 | 450 | 8,000,000,000 | 141 | 92 | 90 |
| Boots and lasso 9 | 700 | 24,000,000,000 | 160 | 127 | 120 |

A race takes less time than a ride, so it gives less: 87 to 91% of the bull of the same tier up to the seventh, 84 to 85% up to the tenth and about 80% on the rest. For the same skill Speed and Strength then come in about equally fast, and a tier up in one beats the other.
A race takes about 31 seconds against 37 on the first tier, and 22 against 28 on the last.

A new player starts with no coins and one Zone 1 ticket, so all of these are earned with
animals.

World 1 should take four to five hours: the owner found 8 hours too slow and 3 hours too much XP. In the simulation a
normal player first catches a Zone 9 animal after about 4.7 hours (a casual one 5.5, a grinder 4.6, who took 3.6 before upgrades stopped carrying players), during the fourth rebirth's levels. If the limits or the XP growth
change, check the simulation again.

Simulated hours since the rebirth before, average of three runs with every tier of boots and lassos there is. The grinder
trains whenever XP comes in and earns only when it doesn't. These haven't been checked by playing:

| Rebirth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Level needed | 50 | 100 | 175 | 250 | 350 | 450 | 575 | 700 |
| Casual player | 1.5 | 1.9 | 1.8 | 1.1 | 1.6 | 1.2 | 1.3 | 1.7 |
| Normal player | 1.2 | 1.8 | 1.5 | 1.0 | 1.3 | 0.8 | 1.0 | 1.2 |
| Grinder | 1.5 | 1.6 | 1.2 | 0.9 | 1.8 | 0.3 | 1.6 | 0.8 |

### Pace, by the minute

Compare XP a minute, not a round (owner's request): a race takes 31 seconds on the first tier and 22 on the last, a
ride 37 and 28. With Auto on and the same skill in both, the same tier of race and bull give about the same XP a minute: within
6% for a good player, and the bull up to 15% ahead for an average one from tier 12 on. A bull one tier above the race gives
about 1.35 to 1.5 times the XP a minute, even to somebody who races without a mistake and rides a little late.

Past 300 a level costs 0.9% more than the one before. A rebirth raises the limit by 100 and more, which makes its
top levels cost 2.4 times as much and more, for 1.8 times the XP. The boots and lassos of tiers 7 to 11 come in between, each for
about two rebirths.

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
