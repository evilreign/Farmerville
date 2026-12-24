# Levels, XP and rebirth

Speed and Strength level up separately. Each level is worth 11 points of the
stat, and the points climb with every bit of XP on the way. The stat, not the
level, is what the chase compares with an animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 30 XP |
| Each level after | 20% more than the one before (30, 36, 43, 52, 62, 75, 90, 107, 129, ...) |
| Speed or Strength | 1 at level 1, 11 more per level, so 100 at level 10 |
| Level limit | 10, plus 7 for each rebirth |
| Rebirth needs | both stats at the limit; no coin price |
| Rebirth resets | coins (back to `Progression.STARTING_COINS`), both levels and their XP |
| Rebirth keeps | everything else: farm, barn, items, animals, tickets, gear, minigame upgrades |
| Each rebirth gives | 1.5x XP and 1.2x coins earned, multiplied together with earlier ones |
| Running speed | 16 at Speed 1, 26 at 100, 30 at 177, never past 36 (`Levels.runSpeed`) |

XP stops at the limit; none is stored for later.

## How the numbers fit together

The two minigames have six tiers each, one free and five bought with coins
(`race` and `bull` in `src/shared/Config/Upgrades.luau`). A tier's value is the
XP of a flawless round. An average round earns about 75% of it, and auto play 60%.
Six average rounds on each tier go from 1 to 100, without boots or lassos:

| Tier | Coins | XP, flawless | Stat after six average rounds |
|---|---|---|---|
| 1 | free | 12 | 19 |
| 2 | 500 | 15 | 36 |
| 3 | 1,000 | 20 | 53 |
| 4 | 2,000 | 26 | 70 |
| 5 | 3,500 | 34 | 87 |
| 6 | 5,500 | 44 | 100 |

All ten upgrades cost 25,000, which is what a new player starts with. Coins come
from orders and selling ([ORDERS.md](ORDERS.md)).

The animals' stats (`Animals.SPECIES`) use the same scale:

| Rebirths | Level limit | Stat | What a player at the limit matches |
|---|---|---|---|
| 0 | 10 | 100 | All of Zone 2. The Emu and Cow in Zone 3 can be tried but are close to impossible |
| 1 | 17 | 177 | The Emu and the Cow |
| 2 | 24 | 254 | The Horse |
| 3 | 31 | 331 | The Ostrich and the Buffalo |

Saves from when the limit was 8 are moved to the same share of the new limit the
first time they load (`Levels.clean`).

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
