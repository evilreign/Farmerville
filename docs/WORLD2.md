# World 2: The Lost Mine

One cave, nine zones in a row, each 400 studs long, running to -Z from the arrival hub. It is open to every player who digs out the old mine at the end of World 1 (`open` in `Worlds.luau`).

| Zones | Area | Skin (gates, wall rocks, tunnels) |
|---|---|---|
| 1 Mine Entrance, 2 Gem Tunnels, 3 The Breakthrough | the mine | `world2_mine.py` |
| 4 Glowcap Forest, 5 Crystal Caverns, 6 Frozen Vault | the Crystal Deep | the Deep pack |
| 7 Bone Canyon, 8 Lava Fields, 9 Golden City of Agartha | the Core | `world2_core.py` |

## The way in
1. At the end of World 1's last zone stands an abandoned mine, buried in rocks, planks and soil. Digging it out takes two holds of the prompt: with a pickaxe, which needs Strength 300, each blow takes a rock or a plank (7 seconds), then with a shovel, which needs Speed 300, each scoop takes a heap of soil (5.5 seconds). The numbers are in `Worlds.MINE_NEEDS`, and the prompt says what is missing. The tools come out by themselves. Letting go keeps what is dug.
2. Its lamp lights up, and holding the prompt again takes them into the tunnel they dug, behind World 2's hub (`W2_MineEntryMouth`). They walk out of it into the hub; behind them it goes on into the dark.
3. The hub's portal stands to the right of the way out. It is dead: holding its prompt links it, and from then on every world portal goes to World 2. It is the only portal in World 2.

The prompt in the tunnel takes them back up to the mine at the end of World 1 (`LeaveMine`). They can look round there and walk home through the valley, but nothing can be caught on such a visit: that would be Zone 9 without its tickets.

The tunnel is 36 studs deep and looks endless: `world2_mineentry.py` paints it darker section by section and `buildEntry` makes its three sheets of black see-through. An invisible wall stops the player 19 studs in (`World2Layout.ENTRY.last`), before the sheets.

Steps 1 and 3 are saved for each player (`unlocks.mine` and `unlocks.world2` in `PlayerData`), and what is dug out or linked shows only on their own screen. All of it asks `TravelService.mayVisit`: with `open = false` for World 2 in `Worlds.luau`, only admins with their perks on can dig, and everyone else sees the mine buried, without a prompt. Admins need no levels to dig and no link to use the portals. **Bury the mine** on the admin panel's second page starts it over.

| File | What |
|---|---|
| `src/shared/Config/Worlds.luau` | `UNLOCKS`, and each world's `unlock` and `unlockHint` (what a locked world says in the portal menu). Another world can be locked the same way |
| `src/shared/Config/World1Layout.luau` `MINE`, `World2Layout.luau` `ENTRY`, `ENTRY_ARRIVAL_CFRAME`, `PORTAL_CFRAME` | Where the mine, the tunnel, the arrival and the portal are |
| `src/server/Services/MineService.luau` | The requests |
| `src/shared/Models/DigTool.luau` | The pickaxe and shovel in the player's right hand (`HoldDigTool`), which everybody sees |
| `assets/animation/dig_r15.py` | The two clips, `Dig_Pickaxe` and `Dig_Shovel` (`src/shared/Clips/Dig.luau`), and how the tools sit in the hand (`Config/DigPoses.luau`) |
| `src/client/AbandonedMine.luau`, `LinkPortal.luau` | What the player sees: the digging, and the portal dead and waking |

Check: `lune run tests/mine/check.luau`

## Where things are
- `src/shared/Config/World2Layout.luau`: the shape. Zone positions, trail, walls, ceiling, tunnels. Server and client both read it.
- `src/server/World/World2/init.luau`: builds the cave from the shape. `ZoneN.luau` says what stands in zone N; `Types.luau` explains each field.
- `src/client/World2Light.luau`: the cave's light, for the player who is in it.
- `assets/blender/world2_*.py`: the models. `world2_packs.py` exports them, `world2_view.py` takes pictures of a zone as the game would place it.

## The animals
| Zone | Animals, weakest first (`Animals.ZONES`) | Strength |
|---|---|---|
| 1 Mine Entrance (10) | Skunk, red fox, bighorn sheep, wolverine, cougar | 295 to 332 |
| 2 Gem Tunnels (11) | Dodo, procoptodon, Irish elk, Andrewsarchus, megatherium | 340 to 385 |
| 3 The Breakthrough (12) | Compsognathus, protoceratops, gallimimus, plateosaurus, kentrosaurus | 395 to 440 |

Zones 4 to 9 are in `Animals.ZONES` too, up to Strength 825 and Speed 885 (docs/CHASE.md, "The strength rule"). What every World 2 animal's item is worth is in `Orders.SPECIES_PRICE`. In the code zones are counted on from World 1's nine, so these are 10 to 12. `src/shared/Valleys.luau` turns
a place into such a number, for both worlds, and `World1Service.luau` runs the animals and the gates of both. An animal is
claimed by walking it out through the Mine Gate. A zone's animals come out when the first player gets near it, as many servers never have a visitor here.

Every zone needs its own ticket, as in World 1: Tilly sells World 2's at each gate, from 20 million coins in Zone 1 to 6 billion in Zone 9 (`Worlds.luau`). A player can
carry three for each world, and gets back what an unused one cost. A zone goes on sale with `open = true` there, once it has animals: until then it says "Coming soon" and its gate stays shut. Admins with their perks on walk in free.

It has no music of its own yet: `Music.luau` plays the farm's tune in the cave. Check: `lune run tests/valleys/check.luau`

## Change a zone
1. Edit its models and `ZoneN.luau`.
2. `python assets/blender/world2_packs.py --only Zone1 --draft` (`--pack Zone1House` for just one of its packs) writes quick packs to `/tmp/w2draft`.
3. `lune run tests/world2/check.luau /tmp/w2.json --packs=/tmp/w2draft` checks that the trail and tunnels are clear, the ceiling is not pierced and the zone is light enough for phones, and writes where everything stands. Send its output to a file: a pipe to `head` stops it before it has written.
4. `python assets/blender/world2_view.py --zone 1 --data /tmp/w2.json --packs /tmp/w2draft --draft`. The check also writes `/tmp/w2.rock`, every block of rock, so the picture shows rock that comes through a model.
5. Without `--draft`, `world2_packs.py` writes the real packs to `assets/World2/`.

## Closed in, and blended
- The rock over the ceiling reaches past the blocks beside it (`rockTop`): beside a wall the ceiling can rise 30 studs from one block to the next, and a layer of one thickness would let the sky in. The check looks for ways out of the cave.
- Zones run into each other: the light over 120 studs each side of a gate, more in zones 1 to 3 (`World2Light`), the walls along a slanting line (`wallMaterial`), and up to 90 studs from a gate some wall rocks and small things come from the zone behind it (`mixedZone`).
- While a player is in the cave, `World2Light` puts a dark shell round it, so that rock that has not come in yet shows no sky. `Loading` keeps the screen covered until there is rock on every side.
- Pictures of a gate: `world2_view.py --zone 6 --view border,borderback`.

## The Breakthrough's wall
62 studs into zone 3 (`World2Layout.BREAKTHROUGH`) the old wall closes the cave from side to side. The roof comes down onto it (`wallRoof`), so the only
way on is the hole the miners blew: 26 studs wide, 25 high in the middle and about 20 deep (`OPEN_HALF`, `OPEN_SPRING` in `world2_zone3.py`). Keep it that size: large animals
are led and ridden through it. Glowing cracks in the wall and a green light from behind (`BreakthroughLight`) show it from the gate. Light and haze turn green over 400 studs, halfway in the hole (`FADES` in `World2Light`).

## The animal tunnels' lining
`JP.lining` lines all ten tunnel mouths in the paint of the rocks round them (`mine_throat`, `dk_throat`, `fr_throat`, `core_throat`). Its front edge turns outwards behind
the rocks, so it can't stick out of them, and `JP.clear_opening` pushes stray rocks out of the opening. A new skin needs a `*_throat` paint too.

## The rocket to World 3
It stands in a court beside the Palace of the Sun, 352 studs into Zone 9, under a shaft in the roof that golden doors keep shut.
`Rocket.luau` places it and hangs what moves on Motor6Ds; `assets/blender/world2_rocket.py` and `world2_rocketshaft.py` make the
models (`world2_packs.py --only Rocket` writes both packs). `Services/RocketService.luau` answers the hold at its hatch: "Coming soon"
until World 3 is open in `Worlds.luau` and has a `World3Layout`, then it takes the player there. Until then an admin with their perks
on can launch it all the same, and comes back to the hatch.

The launch lasts 17 seconds: the player walks in, the hatch shuts, the engine warms up while the doors in the roof open on a stone
shaft that ends in the dark, and the rocket flies up it. Everyone near sees it, and sees it come back down until second 30; only the
passenger has the camera and a Skip button. Several players can launch at once: each client shows its own player's launch first.
- `Shared/RocketTimes.luau` is the clock. The clips, the sounds and the show all go by it, so a change there means making those again.
- `Rocket_Launch` and `Rocket_Doors` are ordinary clips (`Shared/Clips/Rocket.luau`, made by `assets/animation/rocket_rig.py`).
- `client/RocketShow.luau` does the fire, smoke, light, sound and the walk; `client/RocketShots.luau` holds the camera's places.
- `assets/audio/make_rocket_audio.py` makes the two sounds.
- The rock inside the shaft is taken out in the bake (`FillCylinder` in `Rocket.luau`). Terrain comes in blocks of
  4 studs, so the edge of that hole is up to 5 studs off: it has to come between the two walls of the shaft (`INNER` and `OUTER` in
  `world2_rocketshaft.py`), or rock comes through the stones. The roof is level round the shaft (`SHAFT` in `World2Layout.luau`),
  so that as much of its stone shows on every side. The camera stops below the first of the
  three see-through black discs in it, and well below the dark shell round the cave, whose roof is 230 studs up.
Until the clips are uploaded (`tools/upload_clips_and_sounds.ps1`) they only play in Studio. Test: `tests/rocket`.
Pictures: `world2_view.py --zone 9 --view rocket,rocketdoor,rocketstreet,rocketshaft`.

## The floor and the path
`assets/blender/world2_paths.py` makes one mesh per zone and one for the hub: `W2Pack_PathsMine.glb` (the hub and zones 1, 2 and 4), `W2Pack_PathsMine2.glb` (zone 3) and `W2Pack_Paths.glb` (5 to 9). Studio takes at most 20 MB in a file. After any change to the packs run `lune run tests/world2/packs.luau`: it finds packs that would come into Studio turned round. The path is not terrain, because terrain comes in blocks of 4 studs and gives stepped edges. It fades to its zone's floor colour at the edges: if a zone's `floor` or `beyond` changes, change `FLOORS` in that script, run it and import the packs again.

In the hub and zones 1 to 3 the floor is a mesh too, from wall to wall over the terrain, with a texture of 26 pixels a stud that repeats every 40 studs. The brown earth turns into green over 320 studs (`LONG_FADE`: from 80 studs before zone 3's gate to 240 behind it), and each 40 studs of that has a texture of its own.

Where the floor changes at the other gates (3 to 4, 5 to 6, 6 to 7), `BLENDS` lays a sheet of ground from wall to wall that fades from one colour to the other, with half of the sheet in each zone's path. If the packs aren't imported, the builder paints the old terrain path.

Alex has trypophobia: no clustered holes, spots or small round things, and no rows of small dark gaps.

## Into Studio
Import every `assets/World2/W2Pack_*.glb` into `ReplicatedStorage.Assets.World2`, then in the command bar run the same `sortAssets()` and `bake()` steps as for World 1 (`docs/ASSETS.md`). Until the world is open, only admins with their perks on can go in, through the portal or the mine (`TravelService.mayVisit`), and the gates between the zones open for them (`TicketService`). The builder warns with the names of models that are missing and leaves them out.
