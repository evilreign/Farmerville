# Levels, XP and rebirth

Speed and Strength level up separately. The level **is** the stat the chase
compares with an animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 30 XP |
| Each level after | 15% more than the one before (30, 35, 40, 46, 52, 60, 69, ...) |
| Level limit | 8, plus 6 for each rebirth |
| Rebirth needs | both stats at the limit; no coin price |
| Rebirth resets | coins (back to `Progression.STARTING_COINS`), both levels and their XP |
| Rebirth keeps | everything else: farm, barn, items, animals, tickets, gear |
| Each rebirth gives | 1.5x XP and 1.2x coins earned, multiplied together with earlier ones |

XP stops at the limit; none is stored for later.

## Why the limit is 8

The chase refuses an animal with more than 2.5 times your Speed or Strength.

| Rebirths | Limit | What it means |
|---|---|---|
| 0 | 8 | Zone 2 is an even match. In Zone 3 only the Donkey (9 presses a second at the end) and the Llama (a third of a second per key) can be tried, both close to impossible. The Cow and Emu refuse. |
| 1 | 14 | All of Zone 3 opens, as hard chases |
| 2 | 20 | Zone 3 is fair. The Horse can just be tried |
| 3 | 26 | The Ostrich can be tried |
| 4 | 32 | All of Zone 4 opens |

XP for one stat from level 1 to the limit, before shop boosts: 332 the first
time, then about 690, 1,180, 1,890 and 2,970 of a minigame's own XP.

## For other code

- Server: `src/server/Services/LevelService.luau` (`award`, `info`,
  `addTrainingBoost`, `earnCoins`). Anything that pays a player for playing goes
  through `earnCoins`, or it misses the rebirth bonus. Nothing does yet.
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
