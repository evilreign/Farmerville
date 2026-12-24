# Training grounds: the strength and speed minigames

Both are in the farm world (`src/shared/Config/TrainingLayout.luau`). Walk up to a sign-up spot
and press E. The card shows the course you own, what a full round pays, the next upgrade and its
price, and the Auto button (red is off, green is on). Speed or strength is paid a little at a time,
as each step of a round is passed.

- **Strength**: the mechanical bull, `src/shared/Training/BullRide.luau`. Its card opens once that
  file and `BullGame.luau` and `BullLook.luau` in `src/client/Training` exist.
- **Speed**: the rooster race, below.

## Rooster race (speed)

Two laps of an oval against a rooster on the inside. A and D (arrows, D-pad, buttons) change lane.
Space (W, up, A on a gamepad, JUMP) clears hurdles and mud. Tall things have to be dodged, and from
the third course on something rolls across the track. Golden pickups are a burst of speed, and so is
a last-moment jump over a hurdle. The obstacles are only on the racer's own screen, so everyone can
race at once.

## Upgrades

Six courses. The first is free, the other five cost coins and are kept by a rebirth. Prices and XP
are the `race` and `bull` lines in `src/shared/Config/Upgrades.luau`.

| Course | Coins | XP for a full round | Rooster | The course |
|---|---|---|---|---|
| Clucky's Farm Run | free | 12 | Clucky, white | the farm's own dirt, white rails, hay bales |
| Mossbeak's Wild Wood | 500 | 15 | Mossbeak, mossy with a toadstool hat | giant toadstools, a fence of vines |
| Frostfeather's Glacier | 1,000 | 20 | Frostfeather, ice crystals | snowmen, icicle rails, rolling snowballs |
| Magmaclaw's Volcano | 2,000 | 26 | Magmaclaw, molten | small volcanoes, chains, lava boulders |
| Hydracluck's Castle | 3,500 | 34 | Hydracluck, three heads | turrets, battlements, rolling barrels |
| Cosmocluck's Galaxy | 5,500 | 44 | Cosmocluck, made of stars | crashed rockets, laser fence, rolling planets |

Each player sees the course they own, and nobody else's: `RaceLook.luau` hides the farm look (tagged
`FV_RaceLook`, built by the server) on that player's screen and puts the theme's models there. When
you upgrade, the change runs round the track from the start line while the camera flies over. Names,
colours and ground are in `src/shared/Training/RaceThemes.luau`.

Course level also makes the rooster faster and the rows harder (`RoosterRace.TIERS`).

## Auto play

With Auto on the game presses the buttons, badly enough that playing yourself pays more, and starts
the next round by itself. Walking away between two rounds, or Leave, stops it. It can be switched on
and off in the middle of a round.

## How a round is checked

The rules are in `src/shared/Training` (`Games.luau` lists them), in fixed steps of 1/30 s from a seed
the server picks. The client sends which step each button was pressed on, a few times a second
(`TrainStep`, sent by `Link.luau`). The server plays the same round from that and pays for the part
of it (`share`, 0 to 1) that has been passed since the last time. It refuses steps that arrive sooner
than they could be played. This stops made-up scores. It can't tell a person from a program that
presses the buttons well.

While a round is on, the Player attribute `InMinigame` is true. The level-up animation waits for
it, and chases and flying are off. `LevelService` owns levels, limits and multipliers
(docs/LEVELS.md).

## Files

| what | where |
|---|---|
| grounds, arches, prompts | `src/server/World/Training.luau` |
| rounds and XP | `src/server/Services/TrainingService.luau` |
| sign-up, round, result | `src/client/Training/Controller.luau` |
| what you see while playing | `RaceGame.luau`, `TrainingUI.luau` beside it |
| the course you own | `RaceLook.luau` beside it, `src/shared/Training/RaceThemes.luau` |
| player clips | `assets/animation/training_r15.py` writes `src/shared/Clips/Training.luau` |
| models | `assets/blender/training.py` writes `assets/World1/W1Pack_Training.glb` |
| the five other courses | `assets/blender/race_courses.py` writes `W1Pack_RaceA.glb` and `W1Pack_RaceB.glb` |
| the five fantasy chickens | `assets/blender/race_chickens.py` writes `assets/Animals/RaceChicken_*.glb` |

The clips are standard KeyframeSequences like the chase ones: edit and publish them the same way
(docs/CHASE.md). Until they are published, a live game plays without them. Until the model pack is
imported, plain shapes of the same size stand in.

## Adding a cinematic

`src/client/Training/Cutscenes.luau` is called before the countdown ("intro") and after the round
("outro") for each game. Both are empty. Set `Cutscenes.handlers.strength.intro` (or `speed`,
`outro`) to a function that moves the camera and yields until it is done. A long one also needs a
higher `Config.LATE_SLACK`.
