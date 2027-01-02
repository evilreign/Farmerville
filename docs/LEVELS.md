# Levels, XP and rebirth

Speed and Strength are each one number: a level that XP raises. The player sees it, and
the chase compares it with the animal's (docs/CHASE.md). All the numbers are in
`src/shared/Config/Levels.luau`.

| Rule | Number |
|---|---|
| Level 1 to 2 | 15 XP |
| Each level after | 25.5% more than the one before up to level 15 (15, 19, 24, 30, ...), then 13% more up to 30, 9% up to 100, 7.9% up to 175, 7.5% up to 250, 2.6% up to 300, 6.5% up to 350, 4.5% up to 510, 4% up to 700, 3% up to 850, 0.9% up to 1,300 and 0.6% after that, without end |
| Level limit | 50, then 100, 175, 250, 350, 450, 575, 700 and so on, one for each rebirth. The step grows by 25 every two rebirths (owner's request). Rebirthing puts both stats back to level 1 |
| Rebirth needs | both stats at the limit; no coin price |
| Rebirth resets | both levels and their XP |
| Rebirth keeps | everything else: coins, farm, barn, items, animals, tickets, gear, minigame upgrades |
| Each rebirth gives | 1.8x XP and 1.4x coins earned, multiplied together with earlier ones, and up to the seventh more land and a bigger barn ([UPGRADES.md](UPGRADES.md)) |
| Running speed | 16 at Speed 1, 29 at 30, 35 at 50, 43 at 100, never past 50 (`Levels.runSpeed`). Not in chases, which go by the animal's own speed |

XP stops at the limit; none is stored for later. A player who trains at the limit is told so: in red on the level bar,
on a plate at the top every 20 seconds, on a sign by the Rebirth button (`src/client/RebirthGuide.luau`), which says to
rebirth or to train the other stat first, on the
minigame cards all the time, and in a message at most every five minutes for each stat (`tellMaxed` in LevelService). The limits were lower
once. Players who rebirthed then keep their rebirths, levels and bonuses.

No limit is lower than it ever was, so nobody loses a level, and their next rebirth is at the new limit.
Check: `lune run tests/rebirth_levels/check.luau`.

## How the numbers fit together

The two minigames have 36 tiers each, two for every zone of World 1 and 18 for World 2: one free and 35 bought with coins
(`race` and `bull` in `src/shared/Config/Upgrades.luau`). A tier's value is the
XP of a flawless round without a streak. An average race earns about 80% of it, and its hot streak can bring one to 108%. The bull's ([TRAINING.md](TRAINING.md)) can bring a ride to 150%. Dusty's boots and lassos
([UPGRADES.md](UPGRADES.md)) multiply that by up to 240,000, in ten big steps: up to 1,000 in World 1, and five more after it. The minigame tiers
are smaller ones that come in between (19 to 36 are in [TRAINING.md](TRAINING.md)):

| Tier | Zone | Coins | Race XP, flawless | Bull XP, flawless | Bought around level |
|---|---|---|---|---|---|
| 1 | 1 | free | 100 | 65 |  |
| 2 | 1 | 100 | 250 | 165 | 5 |
| 3 | 2 | 600 | 625 | 405 | 5 to 15 |
| 4 | 2 | 1,800 | 1,600 | 1,050 | 15 to 20 |
| 5 | 3 | 5,000 | 3,900 | 2,550 | 30 to 40 |
| 6 | 3 | 12,000 | 9,800 | 6,400 | just after the first rebirth |
| 7 | 4 | 30,000 | 24,000 | 15,500 | after the first rebirth, up to 85 |
| 8 | 4 | 80,000 | 61,000 | 40,000 | 100, around the second rebirth |
| 9 | 5 | 200,000 | 150,000 | 98,000 | 100 to 130 |
| 10 | 5 | 500,000 | 380,000 | 250,000 | 100 to 140 |
| 11 | 6 | 1,500,000 | 950,000 | 620,000 | 150, before the third rebirth |
| 12 | 6 | 3,000,000 | 2,400,000 | 1,550,000 | 150 to 165 |
| 13 | 7 | 7,000,000 | 6,000,000 | 3,900,000 | around the third rebirth |
| 14 | 7 | 14,000,000 | 14,000,000 | 9,100,000 | around the third rebirth |
| 15 | 8 | 30,000,000 | 31,000,000 | 20,000,000 | 220 to 240 |
| 16 | 8 | 70,000,000 | 68,000,000 | 44,000,000 | around the fourth rebirth |
| 17 | 9 | 200,000,000 | 150,000,000 | 98,000,000 | around the fourth rebirth |
| 18 | 9 | 500,000,000 | 330,000,000 | 215,000,000 | after the fifth rebirth |

Every tier of the minigames gives 2.5 times the XP of the one before (2.2 times from tier 14, because the last ones gave far too much), and boots and lassos about 4 times, then 3 from tier 7, so a
player feels each one. The message after buying says how much (`Upgrades.xpStep`).

The XP a level needs grows just as fast. So a player with the upgrades they can pay for levels as fast as they should, and one
with old upgrades is as good as stuck until they earn coins (owner's request: a larger requirement, never less XP for a
round). Three tiers and one pair of boots behind takes 50 to 200 times as long. It was 6 to 9 times when tiers gave 1.5 and boots 1.8 times. Change
one of the two (`value` in Upgrades, `Levels.GROWTH`) and the other has to follow, or the game takes longer to beat. Minutes of racing without a break for 25 levels:

| From level | With tier, boots | Minutes | Next tier missing | Those boots missing | Three tiers and those boots missing |
|---|---|---|---|---|---|
| 25 | 4, 3 | 3 | 8 | 13 | 213 |
| 50 | 6, 3 | 4 | 11 | 17 | 286 |
| 100 | 9, 5 | 1 | 2 | 2 | 38 |
| 140 | 11, 5 | 1 | 3 | 4 | 67 |
| 175 | 12, 6 | 1 | 4 | 6 | 92 |
| 200 | 13, 6 | 2 | 4 | 7 | 121 |
| 200 | 14, 6 | 1 | 2 | 3 | 47 |
| 250 | 16, 6 | 3 | 6 | 11 | 136 |

A bull gives 65% of the race of the same tier, because its hot streak pays up to 50% more and makes rides shorter. Speed and Strength then come in about equally fast for a good player, and a tier up in one beats the other.
A race takes about 31 seconds against 37 on the first tier, and 22 against 28 on the last.

A new player starts with no coins and one Zone 1 ticket, so all of these are earned with
animals.

World 1 should take four to five hours: the owner found 8 hours too slow and 3 hours too much XP. In the simulation a
normal player first catches a Zone 9 animal after about 3.3 hours and digs out the mine after 5 (a casual one 4.3 and 6.6), during the fourth rebirth's levels. If the limits or the XP growth
change, check the simulation again. All hours and minutes in this file are from before the chase went by levels instead of a percentage
([CHASE.md](CHASE.md), 29 Dec). Since then the same animal takes a higher level, about 6% higher in Zone 3 and 12% in Zone 9 and
World 2, so the later zones come later than these tables say.

Simulated hours since the rebirth before, average of three runs with every tier of boots and lassos there is (up to 240,000x). These haven't been checked by playing:

| Rebirth | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Level needed | 50 | 100 | 175 | 250 | 350 |
| Casual player | 1.2 | 0.9 | 1.7 | 2.0 | 1.4 |
| Normal player | 1.0 | 0.7 | 1.3 | 1.5 | 1.3 |

The way from Zone 2 to Zone 5 is short on purpose (owner's request). Minutes to the first catch in each zone, average of eight runs:

| Zone | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|
| Casual player | 20 | 46 | 90 | 109 | 155 | 182 |
| Normal player | 19 | 41 | 75 | 89 | 126 | 149 |
| Normal player before that | 19 | 49 | 98 | 119 | 165 | 194 |

### Pace, by the minute

Compare XP a minute, not a round (owner's request): a race takes about 32 seconds on the first tier and 22 on the last. A ride takes 36 and 26
without a streak, and 24 and 17 at the height of one. A bull gives 65% of the race of its tier, and the hot streak (TRAINING.md) makes up for that. This is what
the bull gives a minute against the race of the same tier, with Auto on and the same share of bucks and rows right:

| Right | 70% | 85% | 90% | 95% | All |
|---|---|---|---|---|---|
| Bull against race | 0.87 to 0.92 | 0.99 to 1.07 | 1.05 to 1.12 | 1.14 to 1.20 | 1.26 to 1.35 |
| The same without the bull's streak | 0.73 to 0.78 | 0.67 to 0.72 | 0.65 to 0.69 | 0.60 to 0.63 | 0.56 to 0.60 |

`lune run tests/bull_ride/balance.luau` plays them and checks this. Its racer doesn't go after the boosts between two rows; one who gets them all earns a few percent more in the race. Run it when the rules or `value`s of either change. Before the streak a bull gave 110 to 128% of the race,
so a rider who misses often now gets about a third less Strength XP a minute than then. The hours in this file were simulated before that and have not been worked out again.

`Levels.WORLD2_TIERS` switches the dearer levels past 300 on, now that runs and bulls 19 to 36 are in the game.

From 300 on, runs and bulls 19 to 36 and boots and lassos 7 to 11 make up for what the levels cost. Past 850 a level costs 0.9%
more than the one before. A rebirth raises the limit by 100 and more, which makes its top levels cost at least 2.5 times as much, for 1.8 times the XP.

Coins come from orders and selling ([ORDERS.md](ORDERS.md)). Prices are set so that one
animal earns back the tickets to its zone in half a minute of plain selling in Zone 1, 8 minutes
in Zone 2, 13 to 20 minutes from Zone 3 to 6 and 20 to 30 after that, and in about half that with orders.

The target for a normal new player is a trip to Zone 2, and the levels to catch a Sheep, after
about 15 minutes.

The animals' stats (`Animals.SPECIES`) are levels too:

| Rebirths | Level limit | What a player at the limit matches |
|---|---|---|
| 0 | 50 | All of Zone 2, and the Emu and the Cow. The Horse, the Ostrich and the Buffalo are out of reach |
| 1 | 100 | All of Zone 3, and the Tree Frog, Toucan and Koala of Zone 4. The Sloth is hard, the Lemur nearly impossible and Zone 5 out of reach |
| 2 | 175 | All of Zone 5 and Zone 6, and the Iguana. The Armadillo is nearly impossible, the rest of Zone 7 out of reach |
| 3 | 250 | All of Zone 7 and Zone 8, and all of Zone 9, where only the Giraffe is a fair match and the others are hard |
| 4 | 350 | Everything in World 1. World 2 opens at 300 (`Worlds.MINE_NEEDS`): all of its zone 1 and the Dodo. The Procoptodon is hard, the other three are nearly impossible |
| 5 | 450 | World 2 zone 3, and the Psittacosaurus. The Microraptor is hard, the Iguanodon nearly impossible, the rest of zone 4 out of reach |
| 6 | 575 | World 2 zones 4 and 5. The Woolly Rhino and Leaellynasaura are hard, the Yeti and Dire Wolf nearly impossible, the Woolly Mammoth out of reach |
| 7 | 700 | World 2 zones 6 and 7. The Fire Salamander is hard, the Concavenator nearly impossible, the rest of zone 8 out of reach |
| 8 | 850 | World 2 zones 8 and 9, where the Griffin and Brachiosaurus are hard |

World 2 should take twice as long as World 1 (owner's request, who later found its XP too slow when it had crept up to about 18 to 20 hours, with
harder chases and dearer fences and runs). In the simulation a normal player digs out the mine after 5.1 hours, first catches a Zone 9 animal of
World 2 after 14.5 and has every animal of both worlds after 15.5, so World 2 takes 10.4 (casual: 6.7, 18.4 and 19.7). The last runs and
bulls come after that, the last boots and lassos at 11.1 to 11.4, so none are missing for World 2.

Minutes from the first catch in the zone before to the first catch in World 2's zones, average of twelve runs (four for the row before). The level
costs from 300 up (`Levels.GROWTH`) are set to keep these even:

| Zone | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|
| Normal player | 83 | 62 | 81 | 68 | 76 | 81 | 79 |
| Normal player before that | 111 | 132 | 146 | 112 | 179 | 148 | 158 |
| Casual player | 94 | 82 | 102 | 85 | 90 | 111 | 98 |

Zones 1 and 2 come almost together: a player who can dig out the mine can also catch the first animals of Zone 2.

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

Admins have the **Levels** page in the Admin menu. It sets Speed and Strength to any level up to the limit of the player's
rebirths: your own, those of anybody in the server, and by username those of somebody in another server or offline
(`src/server/Services/AdminLevels.luau`). **One level up for me** raises both of yours. In another server the change waits in the
save until that server saves (`levelEdit`, PlayerData). Servers from before this feature would drop it, so restart them
after the publish. Check: `lune run tests/admin_levels/check.luau`.
