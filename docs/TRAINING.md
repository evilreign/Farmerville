# Training grounds: the strength and speed minigames

Both are in the farm world (`src/shared/Config/TrainingLayout.luau`). Walk up to a sign-up spot
and press E. The card shows the course you own, what a flawless round pays you with your gear and rebirths, the next upgrade and its
price, and the Auto button (red is off, green is on). XP is paid a little at a time,
as each step of a round is passed.

## Mechanical bull (strength)

A yard with three mechanical bulls. One hand holds the saddle, the other your cowboy hat. A ride is
five steps of four bucks. The bull flings off a disc for every buck, and it falls into one of four open loops of rope at the bottom
of the screen. About two are in sight at a time. Press the button of that loop (A, S, W, D, arrows, D-pad, or tap the loop) just as the disc fills it, which is
the moment the buck lands. It is always the opposite way to the buck: it bucks left, you press right; it rears up, you press
down. Left and right are as you see them on the screen, where the bull faces you. A press a little too early misses
the buck; one while the disc is still far up does nothing. Right above the loop it says how you did: Perfect, Good, Early, Wrong or Missed. Miss, and you slide further down the side
of the bull; ride a buck well and you pull yourself back up. Slide all the way and you are bucked off.
Each step pays its XP as you finish it (up to 18% of a full ride), and holding on to the end pays a bit more (10%).
A Good press is worth 90% of a Perfect one, and a fall still pays for the bucks you rode in the step it cut short. So a
rider who is a little late, or falls now and then, levels up about as fast as a runner of the same skill (`GOOD`, `STEP_SHARE` and `FINISH_SHARE` in `src/shared/Training/BullRide.luau`).

Every upgrade is a new bull. The first ones are plain ranch and rodeo bulls (a barrel, a straw bale, a tractor, a
bison), then they get stranger, up to a dragon and a bull made of stars. The bulls are built on each player's own screen, so you see the look you own. When somebody else rides, your screen plays
the same ride from the seed and start time on the station part.

Each buck knocks the camera, which also drifts slowly round the bull; both are much weaker for players
who turned on Reduced Motion. The bull gives a small moo on every buck (one of four, never the same twice running), a long one when it throws you,
and snorts with its steam. The moos are a real cow with a little robot in it, made by
`assets/audio/make_bull_audio.py` from CC0 recordings (`assets/audio/recordings/SOURCES.md`). Sounds play
once they have ids in `src/shared/Chase/SoundIds.luau`.

**If the bull stands still in the Roblox app** but bucks in Studio, its clips aren't uploaded yet: run
`tools/upload_clips_and_sounds.ps1` (docs/CHASE.md, "Publishing").

## Rooster race (speed)

One long run (910 studs, 22 to 35 seconds) against a rooster on the right. A and D (arrows, D-pad, buttons) change lane.
Space (W, up, A on a gamepad, JUMP) clears hurdles and mud. Tall things have to be dodged: on the
farm course these are stacks of hay with a red and white cross, well above the height of a jump. Jump into
one and the game says to go around. From the fourth course on something rolls across the track. Golden pickups are a burst of speed, and so is
a last-moment jump over a hurdle. Each jump kicks out to the left or the right at random (`Train_Hurdle`, `Train_Hurdle_R`). The obstacles are only on the racer's own screen, so everyone can
race at once.

A pistol shot starts the race and a goofy chase tune plays until the finish, faster on the home stretch, the last third. On
auto it plays on from race to race. Only the racer hears them. The tune, "Cluck and Run", is our own: the
notes are written out in `assets/audio/make_race_music.py`.

On a touch screen the arrows and JUMP sit under the thumbs, beside Auto and Leave or, on a phone held upright,
above them (`TrainingUI.padSpots`). A swipe anywhere else does the same: left and right change lane, up jumps
(`Input.swipe`). `lune run tests/race_pads/check.luau` checks both on 18 screens.

### The course round Farmerville

Everyone else sees the racer do three laps of the oval in the farm world. The racer sees something else: a track
that goes once round the whole village, between the houses and the farms and past every farm's gate, in the look of
the tier they own. A race is half of it. The next race takes the other half, on Auto without a stop.

- `src/shared/Training/LongCourse.luau` is its way. A distance into the race is the same distance on both tracks,
  so the lane, the jumps and the speed that others see are the real ones. To move it, change `RADII`. To make races
  longer, change `RoosterRace.LAPS` (whole laps, so that a race still ends at the line others see), find new `RADII`
  that make it two races long, and pay more XP for the longer time (`race` in `src/shared/Config/Upgrades.luau`).
- `src/client/Training/RaceCourse.luau` puts up the track, the fence and the arches from the same models as the
  oval, on the racer's screen only. It keeps about 340 studs of track ahead, 250 on a phone, and uses what falls
  behind again.
- `src/client/Training/ClearWay.luau` hides the few trees, bushes, lamps and stones that stand on it, also on the
  racer's screen only, until the race is over. No house, gate or farm is in the way.
- The racer's real character runs the oval and that is what others get. What the racer sees is a copy of it
  (`Session.standIn`) that plays the same clips; the real one is hidden from them, because the course passes the oval.
- The server takes the grass blades off the ground under it (`Training.clearBlades`), the only change others can see.

It crosses the dirt path of each farm on a bridge, three in every race, so that the paths stay open. They are on the
racer's screen only, like the track.

- `src/shared/Training/Bridges.luau` says where they stand, how high and how long they are. `LongCourse.at` rises with
  them, so the racer, the rooster, the obstacles and the camera do too.
- `assets/blender/race_bridges.py` reads those numbers, the course and the paths, and bakes one model for each bridge,
  bent to the course and turned to its path. After a change to any of them, run it, copy the lines it prints into
  `Bridges.LIST` and import the pack again. Until it is imported, plain boards stand in.
- A bridge has one shape and 18 looks. Its materials are a texture for each tier, which `Models.bridge` puts on; on its
  piers and between them (not on phones) are the tier's own `BridgeTop` and `BridgeLine`. `race_bridge_looks.py` makes
  all of it, as `W1Pack_RaceBridgeA` to `C`. Run it after every run of `race_bridges.py`, which lays out the textures anew.
- The track and the obstacles behind the racer are taken down, except towards the finish: there the camera turns round
  and looks back as far as it looked ahead (`kept` in RaceGame).
- A ramp bends and a puddle doesn't. `LongCourse.resting` lays flat things as low as they can lie with no board showing
  through or level with them, which flickers. Use it for anything flat on the course.
- Every bridge has one row of obstacles on top, and these are only met on bridges: boards that have sprung up (a hurdle
  in all but looks), a toll gate (a bale) and, from tier 4, the tier's roller swinging from a gantry. A race has each of
  the three once. The test checks that every row by a bridge is in sight for over a second before you reach it.
- Which bridges a race has follows from its half of the way round, and that from its seed: the server's seeds take
  turns at being even and odd (`TrainingService`).

`lune run tests/long_race/check.luau` runs whole races on it, and measures how far it keeps from what stands in the
published place (`tests/long_race/farm.json`). Update that file when a house or a gate moves.

## Upgrades

Eighteen bulls and eighteen courses, two of each for every zone of World 1. The first is free, the others cost
coins and are kept by a rebirth. They are bought in order, and priced so that a zone's two come around the time a player gets there. Each one pays twice the XP of the one before, and trains a player further before XP drops off (docs/LEVELS.md, "Where an upgrade stops"). Dusty's boots and lassos multiply it, and matter as much (docs/LEVELS.md).
A race takes less time than a ride, so it gives less: 87 to 91% of the bull of the same tier up to the seventh, 84 to 85% up to the tenth and about 80% on the rest. For the same skill Speed and Strength then come in about equally fast, and a tier up in one beats the other. Prices and XP of both are the `race` and `bull` lines in `src/shared/Config/Upgrades.luau`.

| Zone | Course | Coins | XP for a full race | Rooster | The course |
|---|---|---|---|---|---|
| 1 | Clucky's Farm Run | free | 100 | Clucky, white | the farm's own dirt, white rails, hay bales |
| 1 | Pippin's Apple Orchard | 100 | 200 | Pippin, apple red with a straw hat | apple trees, picket fence, crates of apples; nothing rolls yet |
| 2 | Dusty's Cattle Trail | 600 | 400 | Dusty, cowboy hat and red bandana | cacti, red rocks, a longhorn gate |
| 2 | Casey's Railroad | 2,500 | 800 | Casey, engineer's cap and denim | a steam engine, signals, suitcases, rolling train wheels |
| 3 | Sheriff Strut's Main Street | 7,500 | 1,600 | Sheriff Strut, moustache and tin star | shopfronts, barrels, rolling wagon wheels |
| 3 | Six-Peck Pete's Canyon | 20,000 | 3,200 | Six-Peck Pete, masked, with a sack of loot | mesas, TNT crates, a tar pit, rolling powder kegs |
| 4 | Nugget's Gold Mine | 50,000 | 6,400 | Nugget, miner's helmet, beard and pickaxe | mine carts, lanterns, rolling boulders |
| 4 | Rumblebeak's Temple | 120,000 | 12,800 | Rumblebeak, stone with a crown of gold and jade | stepped pyramids, a stone head, rolling boulders |
| 5 | Mossbeak's Wild Wood | 250,000 | 25,600 | Mossbeak, mossy with a toadstool hat | giant toadstools, a fence of vines, rolling logs |
| 5 | Boocluck's Haunted Hollow | 500,000 | 51,200 | Boocluck, a sheet and a witch's hat | jack-o'-lanterns, ghosts, a crooked house, rolling pumpkins |
| 6 | Frostfeather's Glacier | 1,000,000 | 102,000 | Frostfeather, ice crystals | snowmen, icicle rails, rolling snowballs |
| 6 | Captain Cluckbeard's Cove | 2,000,000 | 205,000 | Captain Cluckbeard, tricorn, eyepatch and beard | shipwrecks, treasure, a shark, rolling cannonballs |
| 7 | Magmaclaw's Volcano | 4,000,000 | 410,000 | Magmaclaw, molten | small volcanoes, chains, lava boulders |
| 7 | Cogsworth's Clockwork City | 8,000,000 | 819,000 | Cogsworth, brass, with a key in his back | clock towers, pipes, rolling gears |
| 8 | Hydracluck's Castle | 12,000,000 | 1,640,000 | Hydracluck, three heads | turrets, battlements, rolling barrels |
| 8 | Thunderplume's Cloud Kingdom | 20,000,000 | 3,280,000 | Thunderplume, a storm cloud with lightning for a tail | marble columns, floating islands, balloons, rolling thunder |
| 9 | Cosmocluck's Galaxy | 35,000,000 | 6,550,000 | Cosmocluck, made of stars | crashed rockets, laser fence, rolling planets |
| 9 | King Gemcluck's Palace | 60,000,000 | 13,100,000 | King Gemcluck, cut diamond and a crown | crystal towers, a rainbow, gem trees, a rolling gem |

| Zone | Bulls | Coins | XP for a full ride |
|---|---|---|---|
| 1 | Barrel Buck, Haystack Hank | free, 100 | 110, 226 |
| 2 | Rusty Bucker, Tractor Toro | 600, 2,500 | 458, 919 |
| 3 | Ranch Hereford, Prairie Bison | 7,500, 20,000 | 1,840, 3,680 |
| 4 | Saloon Bronco, Carousel King | 50,000, 120,000 | 7,370, 15,200 |
| 5 | Rodeo Champion, Cactus Jack | 250,000, 500,000 | 29,900, 60,100 |
| 6 | Iron Longhorn, Frozen Fury | 1,000,000, 2,000,000 | 128,000, 257,000 |
| 7 | Midnight Outlaw, Bone Rattler | 4,000,000, 8,000,000 | 515,000, 1,030,000 |
| 8 | Molten Diablo, Emerald Dragon | 12,000,000, 20,000,000 | 2,080,000, 4,150,000 |
| 9 | Thunder Titan, Cosmic Taurus | 35,000,000, 60,000,000 | 8,330,000, 16,700,000 |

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

Auto and Leave are big buttons at the bottom of the screen for the whole visit; on the bull they are in the corners, away from the loops. Auto never plays: you still have
to press the buttons. When a round ends it runs straight into the next one, with no countdown, card or
pause, until you turn it off or press Leave.

There is no wait because the server hands out the seed of the following round (`next`) when a round
begins. The game calls `Link.again`, which swaps `link.sim` for the next round at once and sends the
result of the last one behind the player's back. The server starts its copy from the moment the last
round ended. Rules can have a `carryOn(old, seed, tier)` that starts the next round from how the last
one ended: the racer keeps their lane and speed. The race also puts up the next race's obstacles early.
The bull keeps bucking, a rider who was thrown off is back in the saddle in half a second, and the next
ride's discs are already on their way down before the last one ends. Other players' screens know such a ride by the station's `RideAgain`.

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
The result card fits itself to the screen (`Training/CardLayout.luau`, `lune run tests/training_cards/check.luau`). While it is up the
level bar is at the bottom edge and the tool bar is hidden.

While a round is on, the Player attribute `InMinigame` is true. The level-up animation (admin menu,
rebirth) waits for it, and chases and flying are off. `LevelService` owns levels, limits and multipliers
(docs/LEVELS.md).

In the tutorial the client can stop a round for a tip (`TrainPause`, `client/Training/Lesson.luau`). The server moves
the start of the round on by as long as the pause was, so the check above stays as strict. Others' screens stop with it:
`RacePaused` on the racer and `RidePaused` on the bull's station say since when.

## Files

| what | where |
|---|---|
| grounds, arches, prompts | `src/server/World/Training.luau` |
| the ring round the bulls | `src/server/World/BullRing.luau`; `assets/blender/bull_ring.py` writes `assets/World1/W1Pack_BullRing.glb` |
| rounds and XP | `src/server/Services/TrainingService.luau` |
| sign-up, round, result | `src/client/Training/Controller.luau` |
| what you see while playing | `BullGame.luau`, `BullUI.luau`, `RaceGame.luau`, `TrainingUI.luau` beside it |
| the discs and loops | `assets/blender/ui_kit.py` writes `assets/UI/Ride`; the image ids go in `Ride` in `src/shared/Config/UIArt.luau`. Until then plain shapes stand in |
| checks of the bull ride | `lune run tests/bull_ride/check.luau` |
| the bulls: joints, steam, change of look | `BullRig.luau`, `BullLook.luau` beside it, `src/shared/Training/BullModels.luau` |
| bull and rider clips | `assets/animation/bull_rig.py` writes `src/shared/Clips/Bull.luau` |
| bull models | `assets/blender/bull.py` writes `assets/World1/W1Pack_Bull.glb`, `W1Pack_BullWest.glb` and `W1Pack_BullMore.glb` |
| the shot and the chase tune | `RaceSound.luau` beside it; `assets/audio/make_race_shot.py` and `make_race_music.py` |
| the course round Farmerville the racer sees | `RaceCourse.luau` and `ClearWay.luau` beside it, `src/shared/Training/LongCourse.luau` |
| the course you own | `RaceLook.luau` beside it, `src/shared/Training/RaceThemes.luau` |
| the faces on the sign-up card | `src/client/Training/Faces.luau`: the model close up, with how each is framed |
| race clips | `assets/animation/training_r15.py` writes `src/shared/Clips/Training.luau` |
| models | `assets/blender/training.py` writes `assets/World1/W1Pack_Training.glb` |
| the other 17 courses | `assets/blender/race_courses.py` writes `W1Pack_RaceA.glb`, `W1Pack_RaceB.glb` and `W1Pack_RaceC.glb`; `race_courses2.py` writes `W1Pack_RaceD.glb`, `W1Pack_RaceE.glb` and `W1Pack_RaceF.glb` |
| the bridges | `assets/blender/race_bridges.py` writes `W1Pack_RaceBridges.glb`, `race_bridge_looks.py` writes `W1Pack_RaceBridgeA.glb` to `C` |
| the other 17 chickens | `assets/blender/race_chickens.py` writes `assets/Animals/RaceChicken_*.glb` |

The clips are standard KeyframeSequences like the chase ones: edit and publish them the same way
(docs/CHASE.md). Until they are published, a live game plays without them. Until the model pack is
imported, plain shapes of the same size stand in.

## Adding a cinematic

`src/client/Training/Cutscenes.luau` is called before the countdown ("intro") and after the round
("outro") for each game. Both are empty. Set `Cutscenes.handlers.strength.intro` (or `speed`,
`outro`) to a function that moves the camera and yields until it is done. A long one also needs a
higher `Config.LATE_SLACK`.
