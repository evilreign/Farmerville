# Training grounds: the strength and speed minigames

Both are in the farm world (`src/shared/Config/TrainingLayout.luau`). Walk up to a sign-up spot
and press E. The card shows the course you own, what a full round pays, the next upgrade and its
price, and the Auto button (red is off, green is on). XP is paid a little at a time,
as each step of a round is passed.

## Mechanical bull (strength)

A yard with three mechanical bulls. One hand holds the saddle, the other your cowboy hat. A ride is
five steps of four bucks. Press the opposite way to each buck (WASD, arrows, D-pad, buttons on touch)
as the ring closes: it bucks left, you press right; it rears up, you press down. Left and right are as
you see them on the screen, where the bull faces you, and the arrow shows the button to press. Miss, and you slide further down the side
of the bull; ride a buck well and you pull yourself back up. Slide all the way and you are bucked off.
Each step pays its XP as you finish it, and holding on to the end pays a bit more.

Every upgrade is a new bull. The first five are plain ranch and rodeo ones (Barrel, Rusty, Ranch, Saloon,
Rodeo), then they get stranger (Iron, Outlaw, Diablo, Titan). The bulls are built on each player's own screen, so you see the look you own. When somebody else rides, your screen plays
the same ride from the seed and start time on the station part.

Each buck knocks the camera, which also drifts slowly round the bull; both are much weaker for players
who turned on Reduced Motion. The bull gives a small moo on every buck, a long one when it throws you,
and snorts with its steam. The moos are a real cow with a little robot in it, made by
`assets/audio/make_bull_audio.py` from CC0 recordings (`assets/audio/recordings/SOURCES.md`). Sounds play
once they have ids in `src/shared/Chase/SoundIds.luau`.

**If the bull stands still in the Roblox app** but bucks in Studio, its clips aren't uploaded yet: run
`tools/upload_clips_and_sounds.ps1` (docs/CHASE.md, "Publishing").

## Rooster race (speed)

Two laps of an oval against a rooster on the inside. A and D (arrows, D-pad, buttons) change lane.
Space (W, up, A on a gamepad, JUMP) clears hurdles and mud. Tall things have to be dodged: on the
farm course these are stacks of hay with a red and white cross, well above the height of a jump. Jump into
one and the game says to go around. From the third course on something rolls across the track. Golden pickups are a burst of speed, and so is
a last-moment jump over a hurdle. The obstacles are only on the racer's own screen, so everyone can
race at once.

A pistol shot starts the race and a goofy chase tune plays until the finish, faster on the last lap. On
auto it plays on from race to race. Only the racer hears them. The tune, "Cluck and Run", is our own: the
notes are written out in `assets/audio/make_race_music.py`.

## Upgrades

Nine bulls and nine courses. The first is free, the other eight cost coins and are kept by a rebirth.
Each one pays 1.5 to 2 times the XP of the one before. Dusty's boots and lassos multiply it, and matter more (docs/LEVELS.md).
A bull gives about twice what the course of the same tier does, because a ride takes about twice as long. Prices and XP of both are the `race` and `bull` lines in `src/shared/Config/Upgrades.luau`.

| Course | Coins | XP for a full race | Rooster | The course |
|---|---|---|---|---|
| Clucky's Farm Run | free | 50 | Clucky, white | the farm's own dirt, white rails, hay bales |
| Dusty's Cattle Trail | 100 | 100 | Dusty, cowboy hat and red bandana | cacti, red rocks, a longhorn gate |
| Sheriff Strut's Main Street | 3,000 | 200 | Sheriff Strut, moustache and tin star | shopfronts, barrels, rolling wagon wheels |
| Nugget's Gold Mine | 25,000 | 350 | Nugget, miner's helmet, beard and pickaxe | mine carts, lanterns, rolling boulders |
| Mossbeak's Wild Wood | 150,000 | 550 | Mossbeak, mossy with a toadstool hat | giant toadstools, a fence of vines, rolling logs |
| Frostfeather's Glacier | 500,000 | 850 | Frostfeather, ice crystals | snowmen, icicle rails, rolling snowballs |
| Magmaclaw's Volcano | 2,000,000 | 1,300 | Magmaclaw, molten | small volcanoes, chains, lava boulders |
| Hydracluck's Castle | 10,000,000 | 2,000 | Hydracluck, three heads | turrets, battlements, rolling barrels |
| Cosmocluck's Galaxy | 50,000,000 | 3,000 | Cosmocluck, made of stars | crashed rockets, laser fence, rolling planets |

Each player sees the course they own, and nobody else's: `RaceLook.luau` hides the farm look (tagged
`FV_RaceLook`, built by the server) on that player's screen and puts the theme's models there. When
you upgrade, the change runs round the track from the start line while the camera flies over. Names,
colours and ground are in `src/shared/Training/RaceThemes.luau`.

## The ring round the bulls

One fence goes round all three bulls, and the arch is the only way in. At the back are two bucking
chutes with a deck you can climb, and an announcer's booth; a small stand is on each side. The ride
camera stays inside the fence, so nothing comes between it and the rider. `TrainingLayout.ring()`
says where each piece goes and `src/server/World/BullRing.luau` builds it. A world baked
before the ring gets it at server start, and `Training.clearBlades` paints its dirt floor then too.
Players bump into invisible boxes, not the models; if you change a model's size, change `SOLID` in `BullRing.luau`.

No grass blades grow under the race course or the bull yard, because they would stick up through an
upgraded course's ground and the bulls' mats. `Training.clearBlades` turns the Grass there into
LeafyGrass (same colour, no blades) at every server start, so an older bake doesn't need redoing.

Course level also makes the rooster faster and the rows harder (`RoosterRace.TIERS`).

Admins get two arrows on the sign-up card that switch to any course or bull for free (`TrainSetTier`).

## Auto and Leave

**Go again** on the result card starts the next round at once.

Auto and Leave are big buttons at the bottom of the screen for the whole visit. Auto never plays: you still have
to press the buttons. When a round ends it runs straight into the next one, with no countdown, card or
pause, until you turn it off or press Leave.

There is no wait because the server hands out the seed of the following round (`next`) when a round
begins. The game calls `Link.again`, which swaps `link.sim` for the next round at once and sends the
result of the last one behind the player's back. The server starts its copy from the moment the last
round ended. Rules can have a `carryOn(old, seed, tier)` that starts the next round from how the last
one ended: the racer keeps their lane and speed. The race also puts up the next race's obstacles early.
The bull keeps bucking, a rider who was thrown off is back in the saddle in half a second, and the first
arrow comes within a second. Other players' screens know such a ride by the station's `RideAgain`.

## Watching a race

Obstacles exist only on the racer's own screen. Their rooster is also shown to everyone who isn't racing
(`src/client/Training/RaceWatch.luau`); a racer sees only their own. The server puts the race's number,
course and start time on the racer as Player attributes (`Race`, `RaceTier`, `RaceRolling`, `RaceBegan`), and
each screen works out how far the rooster is with `RoosterRace.roosterAt`. The start time is
corrected when the racer's steps come in late, so the rooster keeps its real distance to them.

## How a round is checked

The rules are in `src/shared/Training` (`Games.luau` lists them), in fixed steps of 1/30 s from a seed
the server picks. The client sends which step each button was pressed on, a few times a second
(`TrainStep`, sent by `Link.luau`). The server plays the same round from that and pays for the part
of it (`share`, 0 to 1) that has been passed since the last time. It refuses steps that arrive sooner
than they could be played. This stops made-up scores. It can't tell a person from a program that
presses the buttons well.

Every payment also sends the player's new state, and `src/client/Training/LevelBar.luau` shows it at
once: a bar over the Auto and Leave buttons fills, and each level up pops up the moment it is earned.

While a round is on, the Player attribute `InMinigame` is true. The level-up animation waits for
it, and chases and flying are off. `LevelService` owns levels, limits and multipliers
(docs/LEVELS.md).

## Files

| what | where |
|---|---|
| grounds, arches, prompts | `src/server/World/Training.luau` |
| the ring round the bulls | `src/server/World/BullRing.luau`; `assets/blender/bull_ring.py` writes `assets/World1/W1Pack_BullRing.glb` |
| rounds and XP | `src/server/Services/TrainingService.luau` |
| sign-up, round, result | `src/client/Training/Controller.luau` |
| what you see while playing | `BullGame.luau`, `BullUI.luau`, `RaceGame.luau`, `TrainingUI.luau` beside it |
| the bulls: joints, steam, change of look | `BullRig.luau`, `BullLook.luau` beside it, `src/shared/Training/BullModels.luau` |
| bull and rider clips | `assets/animation/bull_rig.py` writes `src/shared/Clips/Bull.luau` |
| bull models | `assets/blender/bull.py` writes `assets/World1/W1Pack_Bull.glb` and `W1Pack_BullWest.glb` |
| the shot and the chase tune | `RaceSound.luau` beside it; `assets/audio/make_race_shot.py` and `make_race_music.py` |
| the course you own | `RaceLook.luau` beside it, `src/shared/Training/RaceThemes.luau` |
| race clips | `assets/animation/training_r15.py` writes `src/shared/Clips/Training.luau` |
| models | `assets/blender/training.py` writes `assets/World1/W1Pack_Training.glb` |
| the eight other courses | `assets/blender/race_courses.py` writes `W1Pack_RaceA.glb`, `W1Pack_RaceB.glb` and `W1Pack_RaceC.glb` |
| the eight other chickens | `assets/blender/race_chickens.py` writes `assets/Animals/RaceChicken_*.glb` |

The clips are standard KeyframeSequences like the chase ones: edit and publish them the same way
(docs/CHASE.md). Until they are published, a live game plays without them. Until the model pack is
imported, plain shapes of the same size stand in.

## Adding a cinematic

`src/client/Training/Cutscenes.luau` is called before the countdown ("intro") and after the round
("outro") for each game. Both are empty. Set `Cutscenes.handlers.strength.intro` (or `speed`,
`outro`) to a function that moves the camera and yields until it is done. A long one also needs a
higher `Config.LATE_SLACK`.
