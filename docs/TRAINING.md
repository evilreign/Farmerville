# Training grounds: the strength and speed minigames

Both are in the farm world (`src/shared/Config/TrainingLayout.luau`). Walk up to a sign-up spot
and press E. The card shows the course you own, the most a round can pay you with your gear and rebirths (with a full hot streak), the next upgrade and its
price, and the Auto button (red is off, green is on). XP is paid a little at a time,
as each step of a round is passed.

## Mechanical bull (strength)

A yard with three mechanical bulls. One hand holds the saddle, the other your cowboy hat. A ride is
five steps, each worth four bucks. The bull flings off a disc for every buck, and it falls into one of four open loops of rope at the bottom
of the screen. Apart from combos about two are in sight at a time. Press the button of that loop (A, S, W, D, arrows, D-pad, or tap the loop) just as the disc fills it, which is
the moment the buck lands. It is always the opposite way to the buck: it bucks left, you press right; it rears up, you press
down. Left and right are as you see them on the screen, where the bull faces you. A press a little too early misses
the buck; one while the disc is still far up does nothing. Right above the loop it says how you did: Perfect, Good, Early, Wrong or Missed. Miss, and you slide further down the side
of the bull; ride a buck well and you pull yourself back up. Slide all the way and you are bucked off.
Each step pays its XP as you finish it (up to 18% of a full ride), and holding on to the end pays a bit more (10%).
A Good press is worth 90% of a Perfect one, and a fall still pays for the bucks you rode in the step it cut short. So a
rider who is a little late, or falls now and then, still earns a fair part (`GOOD`, `STEP_SHARE` and `FINISH_SHARE` in `src/shared/Training/BullRide.luau`).

**Moves.** A bull also has moves of its own: two to five bucks in quick succession, a combo. A snort, a puff of steam and the
move's name (SPIN!, DOUBLE KICK!) come 1.3 gaps before its first buck, and its discs have an orange ring. A move always has the
same pattern or its mirror image. It counts for as much as two single bucks, for XP and for how far you slip, and each of its bucks for
its part of that, so a ride pays the same and takes about as long whatever the bull does. Two presses are never less than a quarter of a
second apart, also at full speed. How far off a press may be is then up to half the time between the two (`BullRide.room`).

Each move has a clip for the bull and one for its rider (`Bull_Move_Spin`, `Ride_Move_Spin`, and `_M` for the mirror image), made by `assets/animation/bull_rig.py`,
which reads the bucks and beats from `BullStyles.luau`: run it again after changing those. A buck lands at each `Hit` marker, and `BullRig.moveSpeed` plays
the clip as fast as the ride goes. `Bull_Warn` is the toss of the head before a move. A move whose clip isn't uploaded plays the single bucks' clips instead,
and so do the spins for who has motion turned off.

**Tempers.** Which moves a bull has, how many in each step, the rhythm of its single bucks and its speed are in
`src/shared/Training/BullStyles.luau`, one line for each of the 36. No two are the same. The first three have combos of two, up to the seventh three, up to the 26th four,
and only the last ten may have five (`LONGEST`). What the bull is like shows during the countdown.

Every buck you ride in a row makes the bull 5% faster and pays 5% more XP, up to 50% of both after ten. An early, wrong or
missed press puts both back to normal. How far off a press may be stays the same in time, whatever the speed. With Auto on
the streak goes on from ride to ride. The number left of the steps counts the bucks in a row, and goes back to 0 with a mistake. From three on it says HOT STREAK with a flame beside it, the grip bar's edge turns orange and flames come off
the bull, which everybody sees. Watchers also see the count over the rider, from three on (`RideStreak`). The numbers are `FASTER`, `MOST` and `HOT` in `BullRide.luau`. The stars on the result card don't count the extra.

Every upgrade is a new bull. The first ones are plain ranch and rodeo bulls (a barrel, a straw bale, a tractor, a
bison), then they get stranger, up to a dragon and a bull made of stars. World 2's are stranger still: some beat their wings, and some have crystals, slabs or rings turning round them (clips `Bull_Wings` and `Bull_Orbit`, on joints of their own). The bulls are built on each player's own screen, so you see the look you own. When somebody else rides, your screen plays
the same ride from the seed, start time and speed (`RideSeed`, `RideBegan`, `RidePace`) on the station part.

Each buck knocks the camera a little, which also drifts slowly round the bull. How much all of it moves, the bull too, is in
`src/client/Training/Motion.luau`; `Motion.set(true)` turns it off, and so does Reduced Motion on the device. The bull gives a small moo on every buck (one of four, never the same twice running), a long one when it throws you,
and snorts with its steam. The moos are a real cow with a little robot in it, made by
`assets/audio/make_bull_audio.py` from CC0 recordings (`assets/audio/recordings/SOURCES.md`). Sounds play
once they have ids in `src/shared/Chase/SoundIds.luau`.

**If the bull stands still in the Roblox app** but bucks in Studio, its clips aren't uploaded yet: run
`tools/upload_clips_and_sounds.ps1` (docs/CHASE.md, "Publishing").

## Rooster race (speed)

One long run (910 studs, 22 to 35 seconds) against a rooster on the right. A and D (arrows, D-pad, buttons) change lane.
You ease out of one lane and into the next (`LANE_EASE`), and a second press on the way bends the run without a stop.
The place across is part of the race the server plays along, so what you see is also what counts for a hit.
Check: `lune run tests/lane_switch/check.luau`.
Space (W, up, A on a gamepad, JUMP) clears hurdles and mud. Tall things have to be dodged: on the
farm course these are stacks of hay with a red and white cross, well above the height of a jump. Jump into
one and the game says to go around. From the fourth course on something rolls across the track. Golden pickups are a burst of speed, and so is
a last-moment jump over a hurdle. There are about 20 pickups in a race, some in a row beside mud and most halfway between
two rows (`LOOSE_CORN`), where you can always get to them. All of them together are 15% of the XP (`CORN_SHARE`), however many there are, and their bursts are short
(`BOOST_TICKS`), so that a flawless race takes as long as it did with half as many. `lune run tests/race_boosts/check.luau` checks both on every course. Each jump kicks out to the left or the right at random (`Train_Hurdle`, `Train_Hurdle_R`). The obstacles are only on the racer's own screen, so everyone can
race at once.

A pistol shot starts the race and a goofy chase tune plays until the finish, faster on the home stretch, the last third. On
auto it plays on from race to race. Only the racer hears them. The tune, "Cluck and Run", is our own: the
notes are written out in `assets/audio/make_race_music.py`.

On a touch screen the arrows and JUMP sit under the thumbs, beside Auto and Leave or, on a phone held upright,
above them (`TrainingUI.padSpots`). A swipe anywhere else does the same: left and right change lane, up jumps
(`Input.swipe`). `lune run tests/race_pads/check.luau` checks both on 18 screens.

### Hot streak and close calls

Every row passed cleanly and every pickup adds one to the streak, and each pays 2% more XP than the one before, up to 40% after twenty.
Missing a pickup doesn't matter. A tumble puts it back to 0. On Auto it goes on from race to race. The count is under the race's bar,
with the extra XP at the other end. From five on it says HOT STREAK with a flame, as on the bull, and flames come off the racer's
heels, which everyone sees who isn't racing (`RaceHeat` on the racer). Both games draw it with `src/client/Training/Streak.luau`.

Changing lane at most 9 steps (0.3 seconds) before something would have hit you is a close call: "CLOSE CALL!", a little burst of speed and
one more on the streak (`CLOSE_TICKS`). A last-moment jump stays a perfect jump.

A race pays 78% of its XP without the extra (`PAYS`), so that a good player gets the same as before there were streaks: 96% of it with 7 rows in
10 right, 99 to 101% with 9 in 10, and 109% for a flawless race (`MAX_SHARE`, which the sign-up card shows). The numbers are `EXTRA`,
`MOST`, `HOT` and `PAYS` in `RoosterRace.luau`. The stars don't count the extra. Checks: `lune run tests/race_boosts/check.luau` and
`lune run tests/bull_ride/balance.luau`.

### Surprises

Every race has one stampede and one tornado, in either order, each in place of a row (`SURPRISES` in `RoosterRace.luau`). They come
from the race's seed like everything else on the course, so the server knows where they are. Neither is ever near a bridge, and
neither can be jumped.

- **Stampede**: bulls cross the track one after another, four lanes apart (`HERD`), so there is always a way between them. They
  leap over the fence on both sides. They are the game's own `Cow_Bull` with its running clip, which slows down in the air.
- **Tornado**: sweeps two lanes and never comes into the third. Once the racer is past, it swerves out over the fence and tears along
  beside them for 100 studs before it lifts off (`RaceSurprises.ride`, only for show). Whoever it hits spins round three times.
- **Breaking bridge**: on one bridge a race, boards snap behind the runner, and then a hole opens ahead, in the lane they are in or
  heading for (`hole` in `RoosterRace.luau`; `HOLE`, `HOLE_SEEN`, `FALL_TICKS`). It takes the place of the row on top of that bridge,
  never of the one that swings. Only leaving the lane helps, not jumping. Whoever falls in is under for 1.3 seconds, comes out at the
  far end at a quarter of their speed, and has lost the streak. That costs about two seconds in all.

A yellow sign stands 46 studs before a stampede or a tornado. 2.4 seconds before any of the three there is a farm bell, a moo for the
bulls, and the floating sign (see "Words"). Others on the oval see the bulls (one row) and the tornado, but not the bridge.
Phones get one row of bulls instead of two. `src/client/Training/RaceSurprises.luau` draws them all, and
`lune run tests/race_surprises/check.luau` checks them, also that the bulls clear the tallest fence.

### Words

Few and small, so that the way ahead stays clear. What a runner bumps into says so in small words over itself (`TrainingUI.above`), and
"Perfect!" and "Close call!" are over the runner. Corn has only its sound and its sparkle. In the middle of the screen are the countdown,
who won.

What is coming has no words either: a road sign with a picture floats over it (`RaceDanger.luau`), with an arrow. The one for the bulls is
on the side they come from and points the way they run. The one for the tornado goes along with it, and the one for the bridge is over
the lane that gives way. The pictures are `Danger` in `UIArt.luau` (`assets/UI/Danger`, made by `ui_kit.py`); until they are uploaded it is a plain "!".

### Sounds

`RaceSound.luau` plays them all, only for the racer: a gale and a gallop that swell as the tornado and the bulls come nearer (the
music makes room for the gale), thunder for each bolt that reaches the ground, and short ones for jumps, landings, corn (higher the longer
the streak), perfect jumps, close calls, a streak that gets hot, each kind of tumble, breaking boards, the countdown, and the end:
cheers, or the rooster's crow. `assets/audio/make_race_sounds.py` makes them from real recordings (`assets/audio/recordings/SOURCES.md`)
and writes `Config/RaceSounds.luau`, which says where each is in its file. They are quiet until their three files are uploaded.
`lune run tests/race_sounds/check.luau` checks them.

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

It crosses the dirt path of each farm on a bridge, three or four in every race, so that the paths stay open. They are on the
racer's screen only, like the track.

- `src/shared/Training/Bridges.luau` says where they stand, how high and how long they are. `LongCourse.at` rises with
  them, so the racer, the rooster, the obstacles and the camera do too.
- `assets/blender/race_bridges.py` reads those numbers, the course and the paths, and bakes one model for each bridge,
  bent to the course and turned to its path. After a change to any of them, run it, copy the lines it prints into
  `Bridges.LIST` and import the pack again. Until it is imported, plain boards stand in. When only a farm or a path has
  moved, run `tools/farm_paths.py` and then `race_bridges.py --bend`: the textures stay, and only this one pack changes.
- A bridge has one shape and 36 looks. Its materials are a texture for each tier, which `Models.bridge` puts on; on its
  piers and between them (not on phones) are the tier's own `BridgeTop` and `BridgeLine`. `race_bridge_looks.py` makes
  all of it, as `W1Pack_RaceBridgeA` to `C`, and `race_w2.py` the same for World 2's, as `D` to `F` (first `skin`, then `bridge`). Run both after every run of `race_bridges.py`, which lays out the textures anew.
- The track and the obstacles behind the racer are taken down, except towards the finish: there the camera turns round
  and looks back as far as it looked ahead (`kept` in RaceGame).
- A ramp bends and a puddle doesn't. `LongCourse.resting` lays flat things as low as they can lie with no board showing
  through or level with them, which flickers. Use it for anything flat on the course.
- Every bridge has one row of obstacles on top, and these are only met on bridges: boards that have sprung up (a hurdle
  in all but looks), a toll gate (a bale) and, from tier 4, the tier's roller swinging from a gantry. A race has each of
  the three once, and one of them twice if it has four bridges. The test checks that every row by a bridge is in sight for over a second before you reach it.
- Which bridges a race has follows from its half of the way round, and that from its seed: the server's seeds take
  turns at being even and odd (`TrainingService`).

`lune run tests/long_race/check.luau` runs whole races on it, and measures how far it keeps from what stands in the
published place (`tests/long_race/farm.json`). Update that file when a house or a gate moves.

## Upgrades

Eighteen bulls and eighteen courses, two of each for every zone of World 1, and then eighteen of each for World 2 (below). The first is free, the others cost
coins and are kept by a rebirth. They are bought in order, and priced so that a zone's two come around the time a player gets there. Each one pays 2.2 to 2.6 times the XP of the one before. Dusty's boots and lassos multiply it, and matter as much (docs/LEVELS.md).
A bull gives 65% of the race of the same tier, and its hot streak makes up for that: for a good player Speed and Strength come in about equally fast (docs/LEVELS.md, "Pace, by the minute"), and a tier up in one beats the other. Prices and XP of both are the `race` and `bull` lines in `src/shared/Config/Upgrades.luau`.

| Zone | Course | Coins | XP for a full race | Rooster | The course |
|---|---|---|---|---|---|
| 1 | Clucky's Farm Run | free | 100 | Clucky, white | the farm's own dirt, white rails, hay bales |
| 1 | Pippin's Apple Orchard | 100 | 250 | Pippin, apple red with a straw hat | apple trees, picket fence, crates of apples; nothing rolls yet |
| 2 | Dusty's Cattle Trail | 600 | 625 | Dusty, cowboy hat and red bandana | cacti, red rocks, a longhorn gate |
| 2 | Casey's Railroad | 1,800 | 1,600 | Casey, engineer's cap and denim | a steam engine, signals, suitcases, rolling train wheels |
| 3 | Sheriff Strut's Main Street | 5,000 | 3,900 | Sheriff Strut, moustache and tin star | shopfronts, barrels, rolling wagon wheels |
| 3 | Six-Peck Pete's Canyon | 12,000 | 9,800 | Six-Peck Pete, masked, with a sack of loot | mesas, TNT crates, a tar pit, rolling powder kegs |
| 4 | Nugget's Gold Mine | 30,000 | 24,000 | Nugget, miner's helmet, beard and pickaxe | mine carts, lanterns, rolling boulders |
| 4 | Rumblebeak's Temple | 80,000 | 61,000 | Rumblebeak, stone with a crown of gold and jade | stepped pyramids, a stone head, rolling boulders |
| 5 | Mossbeak's Wild Wood | 200,000 | 150,000 | Mossbeak, mossy with a toadstool hat | giant toadstools, a fence of vines, rolling logs |
| 5 | Boocluck's Haunted Hollow | 500,000 | 380,000 | Boocluck, a sheet and a witch's hat | jack-o'-lanterns, ghosts, a crooked house, rolling pumpkins |
| 6 | Frostfeather's Glacier | 1,500,000 | 950,000 | Frostfeather, ice crystals | snowmen, icicle rails, rolling snowballs |
| 6 | Captain Cluckbeard's Cove | 3,000,000 | 2,400,000 | Captain Cluckbeard, tricorn, eyepatch and beard | shipwrecks, treasure, a shark, rolling cannonballs |
| 7 | Magmaclaw's Volcano | 7,000,000 | 6,000,000 | Magmaclaw, molten | small volcanoes, chains, lava boulders |
| 7 | Cogsworth's Clockwork City | 14,000,000 | 14,000,000 | Cogsworth, brass, with a key in his back | clock towers, pipes, rolling gears |
| 8 | Hydracluck's Castle | 30,000,000 | 31,000,000 | Hydracluck, three heads | turrets, battlements, rolling barrels |
| 8 | Thunderplume's Cloud Kingdom | 70,000,000 | 68,000,000 | Thunderplume, a storm cloud with lightning for a tail | marble columns, floating islands, balloons, rolling thunder |
| 9 | Cosmocluck's Galaxy | 200,000,000 | 150,000,000 | Cosmocluck, made of stars | crashed rockets, laser fence, rolling planets |
| 9 | King Gemcluck's Palace | 500,000,000 | 330,000,000 | King Gemcluck, cut diamond and a crown | crystal towers, a rainbow, gem trees, a rolling gem |

| Zone | Bulls | Coins | XP for a full ride |
|---|---|---|---|
| 1 | Barrel Buck, Haystack Hank | free, 100 | 65, 165 |
| 2 | Rusty Bucker, Tractor Toro | 600, 1,800 | 405, 1,050 |
| 3 | Ranch Hereford, Prairie Bison | 5,000, 12,000 | 2,550, 6,400 |
| 4 | Saloon Bronco, Carousel King | 30,000, 80,000 | 15,500, 40,000 |
| 5 | Rodeo Champion, Cactus Jack | 200,000, 500,000 | 98,000, 250,000 |
| 6 | Iron Longhorn, Frozen Fury | 1,500,000, 3,000,000 | 620,000, 1,550,000 |
| 7 | Midnight Outlaw, Bone Rattler | 7,000,000, 14,000,000 | 3,900,000, 9,100,000 |
| 8 | Molten Diablo, Emerald Dragon | 30,000,000, 70,000,000 | 20,000,000, 44,000,000 |
| 9 | Thunder Titan, Cosmic Taurus | 200,000,000, 500,000,000 | 98,000,000, 215,000,000 |

### World 2

Bulls 19 to 36 take you through World 2. Their speed is that of the last one of World 1, since faster would leave no time to read the discs; what sets them apart is their moves and rhythm. Coins and XP are rounded here.

| Bull | Coins | XP for a full ride | The look |
|---|---|---|---|
| 19 Minecart Maverick | 1 billion | 475 million | a runaway mine cart with lanterns |
| 20 Drillhorn | 2 billion | 1.05 billion | a digging machine with drill horns and tracks |
| 21 Geode Grinder | 3 billion | 2.3 billion | a geode split open, full of amethyst |
| 22 Ruby Rampage | 4.5 billion | 5 billion | a great cut ruby set in gold |
| 23 Amber Ancient | 6.5 billion | 11 billion | amber with ferns caught in it |
| 24 Tricerabull | 9.5 billion | 24 billion | three horns and a painted frill |
| 25 Glowcap Stomper | 14 billion | 53 billion | bark, moss and glowing mushrooms |
| 26 Moonmoth | 20 billion | 115 billion | a moth with wings that beat |
| 27 Prism Breaker | 30 billion | 260 billion | clear crystal that breaks light into a rainbow |
| 28 Crystal Scorpion | 44 billion | 570 billion | a crystal scorpion, its sting over the rider |
| 29 Mammoth Mauler | 65 billion | 1.25 trillion | shaggy, with great curled tusks |
| 30 Aurora Yak | 95 billion | 2.7 trillion | a midnight yak trailing northern lights |
| 31 Canyon Colossus | 140 billion | 6 trillion | a golem of canyon stone, rune slabs floating round it |
| 32 Tyrant Rex | 200 billion | 13.5 trillion | a tyrannosaur with horns |
| 33 Phoenix Fury | 300 billion | 29 trillion | a bird of fire with beating wings |
| 34 Core Crusher | 440 billion | 64 trillion | broken black armour round a blazing planet, inside turning rings |
| 35 Golden Griffin | 650 billion | 145 trillion | gold wings, an eagle's beak and a lion's mane |
| 36 The Inner Sun | 950 billion | 310 trillion | the sun of Agartha itself, turning behind the rider |

Races 19 to 36 match them zone for zone. They are as long and as fast as the 18th, because the XP of a round rests on how long it takes; what lies on the course differs a little.

| Race | Coins | XP for a full race | The course |
|---|---|---|---|
| 19 Drillbeak's Drillworks | 1 billion | 730 million | tunnel borers, hazard stripes, a rolling drill drum |
| 20 Batwick's Echo Cavern | 2 billion | 1.6 billion | bats asleep on the arch, stalactites, a moonlit pool |
| 21 Geodine's Geode Grotto | 3 billion | 3.5 billion | halved geodes with giant crystals, agate fences |
| 22 Magnus's Lodestone Loop | 4.5 billion | 7.7 billion | an arch that is one giant magnet, floating iron |
| 23 Triceracluck's Lost Valley | 6.5 billion | 17 billion | two long-necked dinosaurs hold the sign, eggs and ferns |
| 24 Ugg's Stone Age Village | 9.5 billion | 37 billion | mammoth tusks, hide huts, cave paintings |
| 25 Luna's Moonmoth Grove | 14 billion | 82 billion | glowing mushrooms, moon-moths, lantern flowers |
| 26 Snapcluck's Hungry Garden | 20 billion | 180 billion | you run through the jaws of a giant flytrap |
| 27 Maestro Chime's Singing Crystals | 30 billion | 400 billion | an organ of crystal pipes, bells, a fence of sheet music |
| 28 Krakenpeck's Sunless Sea | 44 billion | 880 billion | a kraken over the arch, giant shells, a rolling pearl |
| 29 Ragnar's Viking Vault | 65 billion | 1.9 trillion | dragon longships in the ice, rune stones, shields |
| 30 Aurora's Palace of Lights | 95 billion | 4.2 trillion | towers of ice wound in northern lights, an ice swan |
| 31 Tyrannocluck's Bone Canyon | 140 billion | 9.3 trillion | the skull and ribs of a giant, a fossil dig |
| 32 Pharaoh Cluckhamun's Tomb | 200 billion | 21 trillion | a winged sun over the gate, chicken-headed sphinxes, a scarab wheel |
| 33 Forgewing's Titan Forge | 300 billion | 45 trillion | two colossal hammers, pouring crucibles, a fence of swords |
| 34 Ember's Firebird Nest | 440 billion | 99 trillion | an arch of burning wings, a golden egg in its nest |
| 35 Vimana's Skyships of Agartha | 650 billion | 220 trillion | temples that fly on rings of light, a rolling gyroscope |
| 36 Solarius's Inner Sun | 950 billion | 480 trillion | guardians hold up the sun of Agartha, golden domes and trees |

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
pause, until you turn it off or press Leave. Falling off the bull ends it too: you are back at the bull with Auto off, and hold E to ride again.

There is no wait because the server hands out the seed of the following round (`next`) when a round
begins. The game calls `Link.again`, which swaps `link.sim` for the next round at once and sends the
result of the last one behind the player's back. The server starts its copy from the moment the last
round ended. Rules can have a `carryOn(old, seed, tier)` that starts the next round from how the last
one ended: the racer keeps their lane and speed. The race also puts up the next race's obstacles early.
The bull keeps bucking after a ride that was ridden out, and the next
ride's discs are already on their way down before the last one ends. Other players' screens know such a ride by the station's `RideAgain`.

## Watching a race

Everyone who isn't racing also sees a racer's rooster and the obstacles they meet (`src/client/Training/RaceWatch.luau`); a racer sees only their own. The obstacles are the real ones, put on
the oval from the race's seed, for the three racers nearest the camera (one on a touch screen: `FULL`).
They are up 170 studs ahead of the racer (`AHEAD`), past the finish line too when Auto is on (`RaceNext`).
What the racer has passed stays up for another 80 studs (`BEHIND`), about three seconds, and for three seconds after the finish (`LINGER`).
All of them fade in and out, for a second each (`FADE`).
`RaceFollow.luau` works out what was hit and which corn was taken from how the character moves, so nothing is sent for it. The server puts the race's number,
course and start time on the racer as Player attributes (`Race`, `RaceTier`, `RaceSeed`, `RaceNext`, `RaceRolling`, `RaceBegan`), and
each screen works out how far the rooster is with `RoosterRace.roosterAt`. The start time is
corrected when the racer's steps come in late, so the rooster keeps its real distance to them.

Over a bull that somebody else rides are the rider's four loops, and each arrow falls into its loop and fills it as the buck lands
(`WatchArrows.luau`). The arrows follow from the ride's seed and speed. An arrow bursts where it was when the rider pressed,
so you see how far off that was, and it says Perfect, Good, Early, Wrong or Missed. What was missed turns grey and falls on. Under the loops
is a place for each buck of the step, with a star or an X that stays put until the next step begins. How it went comes from the
server (`RideMarks` on the station), which hears of each buck as soon as it is judged (`Link.luau`). `RideBegan` allows for the time that takes,
and watchers see the ride another 0.2 seconds later (`LAG` in `BullLook.luau`), so an arrow and its result go together.
You don't see these while you ride yourself. `lune run tests/watch_runs/check.luau` checks all of it.

## How a round is checked

The rules are in `src/shared/Training` (`Games.luau` lists them), in fixed steps of 1/30 s from a seed
the server picks. The client sends which step each button was pressed on, a few times a second
(`TrainStep`, sent by `Link.luau`). The server plays the same round from that and pays for the part
of it (`share`, 0 to 1, and up to 1.5 on the bull and 1.08 in a race with a streak) that has been passed since the last time. It refuses steps that arrive sooner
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
| what each bull is like: moves, combos, rhythm | `src/shared/Training/BullStyles.luau` |
| what you see while playing | `BullGame.luau`, `BullUI.luau`, `RaceGame.luau`, `TrainingUI.luau` beside it |
| the discs and loops | `assets/blender/ui_kit.py` writes `assets/UI/Ride`; the image ids go in `Ride` in `src/shared/Config/UIArt.luau`. Until then plain shapes stand in |
| checks of the bull ride | `lune run tests/bull_ride/check.luau` |
| the bulls: joints, steam, change of look | `BullRig.luau`, `BullLook.luau` beside it, `src/shared/Training/BullModels.luau` |
| bull and rider clips | `assets/animation/bull_rig.py` writes `src/shared/Clips/Bull.luau` |
| bull models | `assets/blender/bull.py` writes `assets/World1/W1Pack_Bull.glb`, `W1Pack_BullWest.glb` and `W1Pack_BullMore.glb`; `assets/blender/bull_w2/build.py` writes World 2's, `W1Pack_BullMine.glb`, `W1Pack_BullDeep.glb` and `W1Pack_BullCore.glb` |
| the shot, the chase tune and the other sounds | `RaceSound.luau` beside it; `assets/audio/make_race_shot.py`, `make_race_music.py` and `make_race_sounds.py` |
| the course round Farmerville the racer sees | `RaceCourse.luau` and `ClearWay.luau` beside it, `src/shared/Training/LongCourse.luau` |
| the course you own | `RaceLook.luau` beside it, `src/shared/Training/RaceThemes.luau` |
| the faces on the sign-up card | `src/client/Training/Faces.luau`: the model close up, with how each is framed |
| race clips | `assets/animation/training_r15.py` writes `src/shared/Clips/Training.luau` |
| models | `assets/blender/training.py` writes `assets/World1/W1Pack_Training.glb` |
| World 1's other 17 courses | `assets/blender/race_courses.py` writes `W1Pack_RaceA.glb`, `W1Pack_RaceB.glb` and `W1Pack_RaceC.glb`; `race_courses2.py` writes `W1Pack_RaceD.glb`, `W1Pack_RaceE.glb` and `W1Pack_RaceF.glb` |
| World 2's 18 courses, bridges and chickens | `assets/blender/race_w2.py`, with a file for each in `race_w2/` (its README has the rules), writes `W1Pack_RaceG.glb` to `L`, `W1Pack_RaceBridgeD.glb` to `F` and their `RaceChicken_*.glb` |
| the bridges | `assets/blender/race_bridges.py` writes `W1Pack_RaceBridges.glb`, `race_bridge_looks.py` writes `W1Pack_RaceBridgeA.glb` to `C` |
| the surprises | `assets/blender/race_surprises.py` writes `W1Pack_RaceSurprises.glb` |
| World 1's other 17 chickens | `assets/blender/race_chickens.py` writes `assets/Animals/RaceChicken_*.glb` |

The clips are standard KeyframeSequences like the chase ones: edit and publish them the same way
(docs/CHASE.md). Until they are published, a live game plays without them. Until the model pack is
imported, plain shapes of the same size stand in.

## Adding a cinematic

`src/client/Training/Cutscenes.luau` is called before the countdown ("intro") and after the round
("outro") for each game. Both are empty. Set `Cutscenes.handlers.strength.intro` (or `speed`,
`outro`) to a function that moves the camera and yields until it is done. A long one also needs a
higher `Config.LATE_SLACK`.
