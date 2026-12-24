# Levels, XP and rebirth

Speed and Strength are each one number: a level that XP raises. The player sees it, and
the chase compares it with the animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 30 XP |
| Each level after | 10.7% more than the one before up to level 30 (30, 33, 37, 41, ... 572), then 3.5% more |
| Level limit | 30, plus 23 for each rebirth |
| Rebirth needs | both stats at the limit; no coin price |
| Rebirth resets | coins (back to `Progression.STARTING_COINS`), both levels and their XP |
| Rebirth keeps | everything else: farm, barn, items, animals, tickets, gear, minigame upgrades |
| Each rebirth gives | 1.5x XP and 1.2x coins earned, multiplied together with earlier ones |
| Running speed | 16 at Speed 1, 26 at 30, 30 at 53, never past 36 (`Levels.runSpeed`) |

XP stops at the limit; none is stored for later.

## How the numbers fit together

The two minigames have nine tiers each, one free and eight bought with coins
(`race` and `bull` in `src/shared/Config/Upgrades.luau`). A tier's value is the
XP of a flawless round, and it doubles every time. An average round earns 70 to
75% of it. Six rounds at 75% on each tier, without boots or lassos:

| Tier | Coins | XP, flawless | Level after six rounds |
|---|---|---|---|
| 1 | free | 20 | 3 |
| 2 | 500 | 40 | 7 |
| 3 | 1,000 | 80 | 12 |
| 4 | 2,000 | 160 | 18 |
| 5 | 3,500 | 320 | 24 |
| 6 | 5,500 | 640 | 30, the limit before a rebirth |
| 7 | 20,000 | 1,280 | |
| 8 | 60,000 | 2,560 | |
| 9 | 180,000 | 5,120 | |

The first five upgrades of both games cost 25,000, which is what a new player
starts with. The last three are for after a rebirth, when they make the higher
limits reachable. Average rounds a stat to get back to the limit, starting on the
sixth tier after the first rebirth and with the ninth from then on:

| After rebirth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| Rounds | 17 | 8 | 13 | 20 | 29 | 43 | 64 | 94 | 137 |
| With the best boots or lasso | 9 | 3 | 5 | 7 | 10 | 15 | 22 | 32 | 46 |

Coins come from orders and selling ([ORDERS.md](ORDERS.md)). Prices are set so that one
animal earns back its ticket in about one hour of plain selling in Zone 1 and two in
Zone 3, and faster with orders.

The animals' stats (`Animals.SPECIES`) are levels too:

| Rebirths | Level limit | What a player at the limit matches |
|---|---|---|
| 0 | 30 | Most of Zone 2. The Llama takes a good player; the Donkey, Emu and Cow are close to impossible |
| 1 | 53 | The Donkey, the Emu and the Cow |
| 2 | 76 | The Horse |
| 3 | 99 | The Ostrich and the Buffalo, and the weakest of Zone 4 |
| 4 | 122 | All of Zone 4, and the weakest of Zone 5 |
| 5 | 145 | All of Zone 5, and the weakest of Zone 6 |
| 6 | 168 | All of Zone 6, and the weakest of Zone 7 |
| 7 | 191 | All of Zone 7, and the weakest of Zone 8 |
| 8 | 214 | All of Zone 8, and the weakest of Zone 9 |
| 9 | 237 | All of Zone 9 |

Older saves had fewer, bigger levels. The first time they load they move to the same share
of the new limit (`Levels.clean`), so 10 of 10 becomes 30 of 30.

## For other code

- Server: `src/server/Services/LevelService.luau` (`award`, `info`,
  `addTrainingBoost`, `earnCoins`). Anything that pays a player for playing goes
  through `earnCoins`, or it misses the rebirth bonus. `OrderService` does.
- Client: `State.current.levels` and `State.current.rebirth`; the HUD pills are
  `src/client/UI/LevelBars.luau`.
- `src/client/LevelUp.luau` plays the celebration. It waits while the player's
  `InMinigame` attribute is true.

## The level-up animation

Two standard clips, `LevelUp_Strength` and `LevelUp_Speed`, made by
`assets/animation/level_r15.py` into `src/shared/Clips/LevelUp.luau`. Edit and
publish them exactly like the chase clips (docs/CHASE.md, "Animations"); a live
game needs their ids in `src/shared/Chase/AnimationIds.luau`. A rebirth plays the
Strength clip with bigger golden effects.

To add player clips for another feature, put a module of the same format in
`src/shared/Clips` and load one with `AnimationLibrary.loadClip(humanoid, name)`.

## Trying it

Admins have **Level up both stats** in the Admin menu.
