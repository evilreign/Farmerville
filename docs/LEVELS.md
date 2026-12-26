# Levels, XP and rebirth

Speed and Strength are each one number: a level that XP raises. The player sees it, and
the chase compares it with the animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 15 XP |
| Each level after | 14.5% more than the one before up to level 30 (15, 17, 20, 23, ... 761), then 7.5% more up to 60, 4.5% up to 120 and 2.3% after that |
| Level bonus | the same round gives 8% more XP for each level from 15 to 30: 1.5x at 20, 2.2x at 25, 3.2x from 30 on (`Levels.xpBonus`) |
| Level limit | 30, plus 30 for each rebirth |
| Rebirth needs | both stats at the limit; no coin price |
| Rebirth resets | coins (to `Progression.REBIRTH_COINS`, 10,000), both levels and their XP |
| Rebirth keeps | everything else: farm, barn, items, animals, tickets, gear, minigame upgrades |
| Each rebirth gives | 1.8x XP and 1.4x coins earned, multiplied together with earlier ones |
| Running speed | 16 at Speed 1, 26 at 30, 31 at 60, never past 36 (`Levels.runSpeed`) |

XP stops at the limit; none is stored for later.

## How the numbers fit together

The two minigames have nine tiers each, one free and eight bought with coins
(`race` and `bull` in `src/shared/Config/Upgrades.luau`). A tier's value is the
XP of a flawless round. An average round earns 70 to 75% of it. Dusty's boots and lassos
([UPGRADES.md](UPGRADES.md)) multiply that by up to 13 (the level bonus goes on top), so they are the bigger half of the
progress and the minigame tiers the smaller one:

| Tier | Coins | XP, flawless | Bought around level |
|---|---|---|---|
| 1 | free | 50 | |
| 2 | 100 | 100 | 5 |
| 3 | 3,000 | 175 | 20 to 25 |
| 4 | 25,000 | 275 | 30 to 40, after the first rebirth |
| 5 | 150,000 | 400 | 50 to 60 |
| 6 | 350,000 | 550 | 60 to 90 |
| 7 | 1,000,000 | 725 | 90 to 120 |
| 8 | 3,000,000 | 950 | 150 to 180 |
| 9 | 8,000,000 | 1,200 | 180 to 240 |

A new player starts with no coins and one Zone 1 ticket, so all of these are earned with
animals. Average rounds a stat to get from level 1 to the limit, on the tiers a player usually
has by the end of that stretch:

| After rebirth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Minigame tier, boots or lasso tier | 4, 4 | 6, 5 | 7, 5 | 8, 6 | 9, 6 | 9, 6 | 9, 6 | 9, 6 |
| Rounds | 13 | 13 | 23 | 20 | 21 | 24 | 28 | 31 |

The level bonus is there because levels 20 to 30 dragged without it. A level at 25 takes about half as
long as it did, and levels past 30 about a third.

Later rebirths take a little longer than the early ones. Simulated hours since the one before. The fast player
trains without breaks. The simulation was set to a test player in Studio on older numbers, and
these haven't been checked by playing:

| Rebirth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Fast player | 1.1 | 1.0 | 1.8 | 1.5 | 1.5 | 1.4 | 1.8 | 1.6 |
| Normal player | 1.4 | 1.9 | 2.1 | 1.7 | 1.8 | 1.9 | 2.4 | 2.5 |

Coins come from orders and selling ([ORDERS.md](ORDERS.md)). Prices are set so that one
animal earns back the tickets to its zone in about 1 minute of plain selling in Zone 1, a quarter of an hour
in Zone 2 and 40 minutes in Zone 3, and in about half that with orders.

The target for a normal new player is a trip to Zone 2, and the levels to catch a Sheep, after
15 to 20 minutes. After that the steps get longer.

The animals' stats (`Animals.SPECIES`) are levels too:

| Rebirths | Level limit | What a player at the limit matches |
|---|---|---|
| 0 | 30 | Most of Zone 2. The Llama takes a good player; the Donkey and Emu are close to impossible, and the Cow can't be won |
| 1 | 60 | The Donkey, the Emu, the Cow and the Horse. The Ostrich is hard |
| 2 | 90 | All of Zone 3, and the Tree Frog and Toucan of Zone 4 |
| 3 | 120 | All of Zone 4, and the Flamingo and Macaque of Zone 5 |
| 4 | 150 | All of Zone 5, and the Komodo Dragon of Zone 6 |
| 5 | 180 | All of Zone 6, and the Iguana of Zone 7 |
| 6 | 210 | All of Zone 7, and the Meerkat of Zone 8 |
| 7 | 240 | All of Zone 8, and the Giraffe of Zone 9 |
| 8 | 270 | All of Zone 9 |

Older saves had fewer, bigger levels. The first time they load they move to the same share
of the new limit (`Levels.clean`), so 10 of 10 becomes 30 of 30.

## For other code

- Server: `src/server/Services/LevelService.luau` (`award`, `info`,
  `addTrainingBoost`, `earnCoins`). Anything that pays a player for playing goes
  through `earnCoins`, or it misses the rebirth bonus. `OrderService` does.
- Client: `State.current.levels` and `State.current.rebirth`; the HUD bars are
  `src/client/UI/LevelBars.luau`.
- `src/client/LevelUp.luau` plays the celebration. It waits while the player's
  `InMinigame` attribute is true.
- `src/client/Training/LevelBar.luau` shows the bar and each level up live during training.
  A level seen there is celebrated afterwards without the banner (`LevelUp.seen`).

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
