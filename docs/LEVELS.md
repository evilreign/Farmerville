# Levels, XP and rebirth

Speed and Strength are each one number: a level that XP raises. The player sees it, and
the chase compares it with the animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 30 XP |
| Each level after | 70% more than the one before up to level 10 (30, 51, 87, 147, 251, 426, 724, 1,231, 2,093), then 25% more (3,558, 4,447, ...) |
| Level limit | 10, plus 7 for each rebirth |
| Rebirth needs | both stats at the limit; no coin price |
| Rebirth resets | coins (back to `Progression.STARTING_COINS`), both levels and their XP |
| Rebirth keeps | everything else: farm, barn, items, animals, tickets, gear, minigame upgrades |
| Each rebirth gives | 1.5x XP and 1.2x coins earned, multiplied together with earlier ones |
| Running speed | 16 at Speed 1, 26 at 10, 30 at 17, never past 36 (`Levels.runSpeed`) |

XP stops at the limit; none is stored for later.

## How the numbers fit together

The two minigames have nine tiers each, one free and eight bought with coins
(`race` and `bull` in `src/shared/Config/Upgrades.luau`). A tier's value is the
XP of a flawless round, and it doubles every time. An average round earns 70 to
75% of it. Six rounds at 75% on each tier, without boots or lassos:

| Tier | Coins | XP, flawless | Level after six rounds |
|---|---|---|---|
| 1 | free | 20 | 3 |
| 2 | 500 | 40 | 4 |
| 3 | 1,000 | 80 | 6 |
| 4 | 2,000 | 160 | 7 |
| 5 | 3,500 | 320 | 8 |
| 6 | 5,500 | 640 | 10, the limit before a rebirth |
| 7 | 20,000 | 1,280 | |
| 8 | 60,000 | 2,560 | |
| 9 | 180,000 | 5,120 | |

The first five upgrades of both games cost 25,000, which is what a new player
starts with. The last three are for after a rebirth, when they make the higher
limits reachable: about 25 rounds a stat for the first rebirth, 40 for the second and
120 for the third, or a third of that with the best boots and lasso.

Coins come from orders and selling ([ORDERS.md](ORDERS.md)). Prices are set so that one
animal earns back its ticket in about one hour of plain selling in Zone 1 and two in
Zone 3, and faster with orders.

The animals' stats (`Animals.SPECIES`) are levels too:

| Rebirths | Level limit | What a player at the limit matches |
|---|---|---|
| 0 | 10 | All of Zone 2. The Emu and Cow in Zone 3 can be tried but are close to impossible |
| 1 | 17 | The Emu and the Cow |
| 2 | 24 | The Horse |
| 3 | 31 | The Ostrich and the Buffalo |

Older saves are converted the first time they load (`Levels.clean`): the level and how full
its bar is stay the same, and one from when the limit was 8 moves to the same share of 10.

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
