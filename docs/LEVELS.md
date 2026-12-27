# Levels, XP and rebirth

Speed and Strength are each one number: a level that XP raises. The player sees it, and
the chase compares it with the animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 15 XP |
| Each level after | 13% more than the one before up to level 30 (15, 17, 19, 22, ... 519), then 6.8% more up to 50, 7.5% up to 60, 5% up to 120, 2.4% up to 200, 4% up to 250 and 1.2% after that |
| Level limit | 50, plus 50 for each rebirth: 100, 150, 200 and so on. Rebirthing puts both stats back to level 1 |
| Rebirth needs | both stats at the limit; no coin price |
| Rebirth resets | both levels and their XP |
| Rebirth keeps | everything else: coins, farm, barn, items, animals, tickets, gear, minigame upgrades |
| Each rebirth gives | 1.8x XP and 1.4x coins earned, multiplied together with earlier ones, and up to the seventh more land and a bigger barn ([UPGRADES.md](UPGRADES.md)) |
| Running speed | 16 at Speed 1, 26 at 30, 31 at 60, never past 36 (`Levels.runSpeed`) |

XP stops at the limit; none is stored for later. A player who trains at the limit is told so: on the level bar and the
minigame cards all the time, and in a message at most every five minutes for each stat (`tellMaxed` in LevelService). The limits were lower
once. Players who rebirthed then keep their rebirths, levels and bonuses, and their next rebirth is at the new limit.

## How the numbers fit together

The two minigames have 18 tiers each, two for every zone of World 1: one free and 17 bought with coins
(`race` and `bull` in `src/shared/Config/Upgrades.luau`). A tier's value is the
XP of a flawless round. An average race earns about 83% of it and an average ride 73%. Dusty's boots and lassos
([UPGRADES.md](UPGRADES.md)) multiply that by up to 32, in five big steps. The minigame tiers
are 17 smaller ones that come in between:

| Tier | Zone | Coins | Race XP, flawless | Bull XP, flawless | Bought around level |
|---|---|---|---|---|---|
| 1 | 1 | free | 50 | 100 |  |
| 2 | 1 | 100 | 75 | 150 | 5 |
| 3 | 2 | 600 | 115 | 230 | 10 to 15 |
| 4 | 2 | 2,500 | 175 | 350 | 15 to 20 |
| 5 | 3 | 7,500 | 265 | 530 | 30 to 35 |
| 6 | 3 | 20,000 | 400 | 800 | 40, or just after the first rebirth |
| 7 | 4 | 50,000 | 600 | 1,200 | 50, after the first rebirth |
| 8 | 4 | 120,000 | 900 | 1,800 | 70 to 80 |
| 9 | 5 | 250,000 | 1,350 | 2,700 | 85 to 90 |
| 10 | 5 | 500,000 | 2,050 | 4,100 | 95 to 120, before or after the second rebirth |
| 11 | 6 | 1,000,000 | 3,100 | 6,200 | 90 to 110 |
| 12 | 6 | 2,000,000 | 4,700 | 9,400 | 120 to 130 |
| 13 | 7 | 4,000,000 | 7,100 | 14,200 | 140 |
| 14 | 7 | 8,000,000 | 10,700 | 21,400 | around the third rebirth |
| 15 | 8 | 12,000,000 | 16,100 | 32,200 | 120, after the third rebirth |
| 16 | 8 | 20,000,000 | 24,200 | 48,400 | around the fourth rebirth |
| 17 | 9 | 35,000,000 | 36,500 | 73,000 | 140 to 220 |
| 18 | 9 | 60,000,000 | 55,000 | 110,000 | 220 to 250 |

Every tier of the minigames, boots and lassos gives at least 1.5 times the XP of the one before, so a player
feels each one. The message after buying says how much (`Upgrades.xpStep`).

A bull gives about twice what the race does because a ride takes about twice as long (36 seconds against
21 on the first tier, 28 against 15 on the last). On Auto both come to the same XP a minute, for the
same skill.

A new player starts with no coins and one Zone 1 ticket, so all of these are earned with
animals.

The first rebirth is meant to be a goal of its own, and the second and third are long because each opens
several zones. The fifth and sixth are the quickest, with all the best
upgrades just bought. After that the pace is steady: over 50 levels the XP grows about 1.8 times, the same as what a
rebirth gives. If the limit or the XP growth changes, check that again, or later rebirths soon take days.

Simulated hours since the rebirth before. The fast player trains without breaks. The simulation was set to a
test player in Studio on older numbers, and these haven't been checked by playing:

| Rebirth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Level | 50 | 100 | 150 | 200 | 250 | 300 | 350 | 400 |
| Fast player | 1.6 | 2.5 | 1.8 | 1.3 | 0.7 | 0.5 | 0.6 | 0.7 |
| Normal player | 2.3 | 2.7 | 1.7 | 1.3 | 0.6 | 0.6 | 0.7 | 0.8 |
| Rounds, both minigames together, normal player | 49 | 58 | 42 | 26 | 18 | 24 | 30 | 33 |

Coins come from orders and selling ([ORDERS.md](ORDERS.md)). Prices are set so that one
animal earns back the tickets to its zone in about 1 minute of plain selling in Zone 1, a quarter of an hour
in Zone 2 and 40 minutes in Zone 3, and in about half that with orders.

The target for a normal new player is a trip to Zone 2, and the levels to catch a Sheep, after
15 to 20 minutes. After that the steps get longer.

The animals' stats (`Animals.SPECIES`) are levels too:

| Rebirths | Level limit | What a player at the limit matches |
|---|---|---|
| 0 | 50 | All of Zone 2, and the Emu, the Cow and the Horse. The Ostrich is hard, the Buffalo close to impossible |
| 1 | 100 | All of Zone 3 and Zone 4, where the Lemur is hard. The Flamingo and Macaque of Zone 5 are hard |
| 2 | 150 | All of Zone 5 and Zone 6, where only the Tiger is close to impossible, and the Iguana of Zone 7 |
| 3 | 200 | All of Zone 7 and Zone 8, where most are hard |
| 4 | 250 | All of Zone 9, where the Lion and Elephant are hard |
| 5 and up | 300 and up | Everything in World 1 |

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
