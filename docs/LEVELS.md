# Levels, XP and rebirth

Speed and Strength are each one number: a level that XP raises. The player sees it, and
the chase compares it with the animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 15 XP |
| Each level after | 14.5% more than the one before up to level 30 (15, 17, 20, 23, ... 761), then 7.5% more up to 60, 4.5% up to 120 and 2.1% after that |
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
XP of a flawless round, and it goes up by about half to double every time. An average round earns 70 to
75% of it. Six rounds at 75% on each tier, without boots or lassos:

| Tier | Coins | XP, flawless | Level after six rounds |
|---|---|---|---|
| 1 | free | 50 | 9 |
| 2 | 100 | 100 | 15 |
| 3 | 500 | 150 | 20 |
| 4 | 2,000 | 220 | 24 |
| 5 | 5,000 | 340 | 27 |
| 6 | 12,000 | 640 | 30, the limit before a rebirth |
| 7 | 30,000 | 1,280 | |
| 8 | 150,000 | 2,560 | |
| 9 | 750,000 | 5,120 | |

A new player starts with no coins and one Zone 1 ticket, so all of these are earned with
animals. The last three are for after a rebirth, when they make the higher limits reachable.
Average rounds a stat to get back to the limit, on the seventh tier after the first rebirth,
the eighth after the second and the ninth from then on:

| After rebirth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Rounds | 49 | 79 | 90 | 146 | 180 | 203 | 219 | 232 |
| With the best boots or lasso | 17 | 27 | 30 | 49 | 60 | 68 | 73 | 78 |

Rebirths should get slower as they go. Simulated hours since the one before. The fast player
trains without breaks, like the test player in Studio, whose first two rebirths the simulation
was set to. The rest hasn't been checked by playing:

| Rebirth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Fast player | 1.6 | 1.6 | 2.2 | 2.6 | 2.5 | 3.0 | 2.9 | 3.0 |
| Normal player | 2.1 | 2.8 | 2.4 | 2.8 | 4.1 | 4.7 | 5.2 | 5.5 |

Coins come from orders and selling ([ORDERS.md](ORDERS.md)). Prices are set so that one
animal earns back the tickets to its zone in about 3 minutes of plain selling in Zone 1, half an hour in Zone 2
and one hour in Zone 3, and in about half that with orders.

The target for a normal new player is a trip to Zone 2, and the levels to catch a Sheep, after
15 to 20 minutes. Everything after that takes longer than the step before it.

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
