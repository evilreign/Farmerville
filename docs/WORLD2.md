# World 2: The Lost Mine

One cave, nine zones in a row, each 400 studs long, running to -Z from the arrival hub. It is closed to players until `Worlds.luau` opens it.

| Zones | Area | Skin (gates, wall rocks, tunnels) |
|---|---|---|
| 1 Mine Entrance, 2 Gem Tunnels, 3 The Breakthrough | the mine | `world2_mine.py` |
| 4 Glowcap Forest, 5 Crystal Caverns, 6 Frozen Vault | the Crystal Deep | the Deep pack |
| 7 Bone Canyon, 8 Lava Fields, 9 Golden City of Agartha | the Core | `world2_core.py` |

## Where things are
- `src/shared/Config/World2Layout.luau`: the shape. Zone positions, trail, walls, ceiling, tunnels. Server and client both read it.
- `src/server/World/World2/init.luau`: builds the cave from the shape. `ZoneN.luau` says what stands in zone N; `Types.luau` explains each field.
- `src/client/World2Light.luau`: the cave's light, for the player who is in it.
- `assets/blender/world2_*.py`: the models. `world2_packs.py` exports them, `world2_view.py` takes pictures of a zone as the game would place it.

## The animals
| Zone | Animals, weakest first (`Animals.ZONES`) | Strength |
|---|---|---|
| 1 Mine Entrance (10) | Skunk, red fox, bighorn sheep, wolverine, cougar | 275 to 310 |
| 2 Gem Tunnels (11) | Dodo, procoptodon, Irish elk, Andrewsarchus, megatherium | 315 to 350 |
| 3 The Breakthrough (12) | Compsognathus, protoceratops, gallimimus, plateosaurus, kentrosaurus | 355 to 400 |

Zones 4 to 9 have none yet. In the code zones are counted on from World 1's nine, so these are 10 to 12. `src/shared/Valleys.luau` turns
a place into such a number, for both worlds, and `World1Service.luau` runs the animals and the gates of both. An animal is
claimed by walking it out through the Mine Gate. While the world is closed its animals come out when the first admin walks in.

Before it opens to players: tickets and prices (`Worlds.luau`; the server lets everyone who may visit through for free, but
`src/client/World2Barriers.luau` opens the barriers only for admins), items for its animals to give, and
music (`Music.luau` plays the farm's tune in the cave). Check: `lune run tests/valleys/check.luau`

## Change a zone
1. Edit its models and `ZoneN.luau`.
2. `python assets/blender/world2_packs.py --only Zone1 --draft` writes quick packs to `/tmp/w2draft`.
3. `lune run tests/world2/check.luau /tmp/w2.json --packs=/tmp/w2draft` checks that the trail and tunnels are clear, the ceiling is not pierced and the zone is light enough for phones, and writes where everything stands. Send its output to a file: a pipe to `head` stops it before it has written.
4. `python assets/blender/world2_view.py --zone 1 --data /tmp/w2.json --packs /tmp/w2draft --draft`
5. Without `--draft`, `world2_packs.py` writes the real packs to `assets/World2/`.

## Closed in, and blended
- The rock over the ceiling reaches past the blocks beside it (`rockTop`): beside a wall the ceiling can rise 30 studs from one block to the next, and a layer of one thickness would let the sky in. The check looks for ways out of the cave.
- Zones run into each other: the light over 120 studs each side of a gate (`World2Light`), the walls along a slanting line (`wallMaterial`), and up to 90 studs from a gate some wall rocks and small things come from the zone behind it (`mixedZone`).
- While a player is in the cave, `World2Light` puts a dark shell round it, so that rock that has not come in yet shows no sky. `Loading` keeps the screen covered until there is rock on every side.
- Pictures of a gate: `world2_view.py --zone 6 --view border,borderback`.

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
- The rock inside the shaft is taken out in the bake (`FillCylinder` in `Rocket.luau`). The camera stops below the first of the
  three see-through black discs in it, and well below the dark shell round the cave, whose roof is 230 studs up.
Until the clips are uploaded (`tools/upload_clips_and_sounds.ps1`) they only play in Studio. Test: `tests/rocket`.
Pictures: `world2_view.py --zone 9 --view rocket,rocketdoor,rocketstreet,rocketshaft`.

## The path
`assets/blender/world2_paths.py` makes one path mesh per zone and one for the hub (`W2Pack_Paths.glb`). It is not terrain, because terrain comes in blocks of 4 studs and gives stepped edges. A path fades to its zone's floor colour at the edges: if a zone's `floor` or `beyond` changes, change `FLOORS` in that script, run it and import the pack again. Where the floor changes inside a zone, `BLENDS` lays a sheet of ground from wall to wall that fades from one colour to the other (The Breakthrough, 22 to 102 studs in), and so it does through the gates where the floor changes (3 to 4, 5 to 6, 6 to 7), with half of the sheet in each zone's path. If the pack isn't imported, the builder paints the old terrain path.

Alex has trypophobia: no clustered holes, spots or small round things, and no rows of small dark gaps.

## Into Studio
Import every `assets/World2/W2Pack_*.glb` into `ReplicatedStorage.Assets.World2`, then in the command bar run the same `sortAssets()` and `bake()` steps as for World 1 (`docs/ASSETS.md`). Until the world is open, only admins with their perks on can go in, through the portal (`TravelService.mayVisit`), and the gates between the zones open for them (`client/World2Barriers`). The builder warns with the names of models that are missing and leaves them out.
