# Levels, XP and rebirth

Speed and Strength level up separately. Each level is worth 11 points of the
stat, and the points climb with every bit of XP on the way. The stat, not the
level, is what the chase compares with an animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 30 XP |
| Each level after | 70% more than the one before up to level 10 (30, 51, 87, 147, 251, 426, 724, 1,231, 2,093), then 25% more (3,558, 4,447, ...) |
| Speed or Strength | 1 at level 1, 11 more per level, so 100 at level 10 |
| Level limit | 10, plus 7 for each rebirth |
| Rebirth needs | both stats at the limit; no coin price |
| Rebirth resets | coins (back to `Progression.STARTING_COINS`), both levels and their XP |
| Rebirth keeps | everything else: farm, barn, items, animals, tickets, gear, minigame upgrades |
| Each rebirth gives | 1.5x XP and 1.2x coins earned, multiplied together with earlier ones |
| Running speed | 16 at Speed 1, 26 at 100, 30 at 177, never past 36 (`Levels.runSpeed`) |

XP stops at the limit; none is stored for later.

## How the numbers fit together

The two minigames have nine tiers each, one free and eight bought with coins
(`race` and `bull` in `src/shared/Config/Upgrades.luau`). A tier's value is the
XP of a flawless round, and it doubles every time. An average round earns 70 to
75% of it. Six average rounds on each tier, without boots or lassos:

| Tier | Coins | XP, flawless | Stat after six average rounds |
|---|---|---|---|
| 1 | free | 20 | 24 |
| 2 | 500 | 40 | 41 |
| 3 | 1,000 | 80 | 57 |
| 4 | 2,000 | 160 | 72 |
| 5 | 3,500 | 320 | 87 |
| 6 | 5,500 | 640 | 100, the limit before a rebirth |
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
