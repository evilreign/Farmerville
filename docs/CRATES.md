# Diana's crates

Diana sells crates and nothing else. `Config/Catalog.luau` has the crates and says which item comes out of which
(`theme`) and the odds. A crate gives one of one item; `Catalog.crateOdds(crate)` is the one place both the
server's roll and the shop's "See what's inside" page read. The rarest thing in a crate is a 1% find
(`Config/Rarity.luau`, `crateWeight`) and always moves. Items in `Catalog.HELD_BACK` stay out of every crate, and the shown chances still add up to 100%. 

The shop always lists every crate. Every 10 minutes each one is rolled by itself: whether it is in stock (`stockChance`) and how many
(1 to `stockMax`). The dearer the crate, the less often and the fewer: Path 95% and up to 3, Garden 85% and 3, Rustic 75% and 2, Leisure 65% and 2,
Lights 55% and 2, Water 45% and 1, Whimsy 30% and 1, Grand Festival 15% and 1. All servers roll the same, and each player has their own stock to buy from.

Ids of items are saved in players' farms and inventories: never rename one, and keep an item's `size`. To take an item out of the
game, move its id to `Catalog.REMOVED` with what one is worth: a save that still has some gets those coins for them when it loads.

Prices: Path 5,000, Garden 20,000, Rustic 75,000, Leisure 250,000, Lights 1,000,000, Water 4,000,000, Whimsy 15,000,000 and
the Grand Festival Crate 50,000,000. Each is about four times the one before and some 15 minutes of what a player earns when they
get to it: about 20 minutes into the game for the first, then a new one every 40 minutes or so, by the simulated player. Buying all that
Diana restocks costs about 90 million an hour on average, which players earn from their third rebirth on. Nothing from a crate can be sold.
The Grand one is a goal like the last farm upgrades (docs/UPGRADES.md), so it only gives Rare (40%), Epic (30%), Legendary (20%)
and Mythic (10%) decorations.

## Buying, carrying and opening

A bought crate isn't opened: it is in the save as `data.crates`, apart from the inventory, so it can't be placed or traded. The
inventory shows it under Landscape & Decor with Open and Hold. `CrateService` puts it in the player's arms as a Tool
(`Models/CrateTool.luau`), carried with the feed bag's clip `Feed_Hold` and as wide as their palms are apart (`FeedGrip.box`). A click, a tap, the
right trigger or the button over the hotbar opens it.

`OpenCrate` rolls the item, takes the crate and gives the item in one step, so leaving halfway loses nothing. The rest is a show,
`client/CrateShow.luau`, for the player and up to four crates of others near them:

1. The crate drops in front of them (`CrateSpot` finds the ground and a free side), bounces, rattles and throws its lid open: the clip
   `Crate_Drop`. Inside, the wood fades into golden light, which fills it from below and comes out, the same for every crate (`client/CrateInside.luau`). `Crate_Lid_Open` loops under it and keeps the lid open afterwards.
2. A wheel of everything that can be in it rises out, each item on a disc of its rarity's colour, and dips back into the crate at the bottom.
   It slows down like the prize wheel (`PrizeSpin`), hangs between two items and tips onto the one the server picked.
3. That one comes to the front, grows and turns, with its name and rarity. A Rare or better gets a column of light.
4. It flies to the player, and the crate sinks into the ground with its lid open (`CrateSpin.sunk`) and is gone.

The times and places are in `UI/CrateSpin.luau`; its LAND, AGAIN and OPEN are the markers of the clip, and `tests/crate_show/check.luau`
compares them. The camera goes to a place from which all of it fits on the screen, and walking off takes it back.

Up to six of a player's crates can be open at once (three on a slow phone). The next of the pile is in their arms as soon as the last one has
landed, and "Open another" is there during the show. `CrateService` knows where everybody's crates stand (for `STANDS` seconds) and
`CrateSpot` puts a new one on the nearest free ground beside them, 9 studs apart so that the wheels don't touch, closer only where there is no
room. The camera takes in all that are near. `UI/CrateWords.luau` says at the bottom of the screen what came out: large for a single crate that you
watch, a "You got:" line for each when several are open or you walked away. Check: `lune run tests/crate_several/check.luau`.

The Path, Garden, Lights and Water Crates are in the packs of their decorations. The other four are in `FarmPack_Crates.glb`, from
`assets/blender/crates.py`.

## Where a decoration comes from

| What | Where |
| --- | --- |
| Models, in Blender | `assets/blender/{paths,garden,...}.py`, one file per crate, on top of `decor_pack.py` |
| The files to import | `assets/Decor/FarmPack_<Name>.glb` (then `sortAssets`, as in docs/ASSETS.md) |
| Joints and clips | `assets/animation/decor_<crate>.py`; run `decor_rig.py`, which writes `Config/DecorRigs.luau` and `Clips/Decor.luau` |
| Lights and particles | `src/shared/Models/DecorFx/<Crate>.luau` |
| Putting it together | `src/shared/Models/DecorRig.luau` (nothing to add per item) |
| Playing it | `src/client/DecorClips.luau` (nothing to add per item) |

Until a pack is imported, `Models` builds the old version out of parts.

## Making a model

- A model is `def <catalog id>(s, rng)`. `s("Body")` is the Kit (buildings.py) of a part called Body. 1 m = 1 stud, the front
  faces **-Y**, the ground is z = 0, and it stays inside the catalog's `size` (catalog X, Y, Z = Blender x, **z, y**).
- `decor_pack.py` has the shapes (`slab`, `ball`, `bloom`, `rose`, `leaf`, `coat`, `fin`, `bird`, `butterfly`, `curve`, `pebble`, `blades`,
  ...), `crate(s, rng, sign, top)` for the crate itself, and most paints. Add your own paints in your own file with
  `D.B.PAINTS.update({...})`: `D.sol(dark, light, scale)` is a soft two-tone.
- Everything gets baked, painted textures: warm shades, light edges, darker creases (docs/ART_STYLE.md). One 2048 texture for
  about 6 to 10 models, given as `sheets` to `D.Pack`.
- Triangles: common up to 3,000, uncommon 6,000, rare 9,000, epic 14,000, legendary and mythic 30,000 in all, and never 20,000 in one part.
- Parts in `Pack.plain` get no texture but a colour and a material by name: `Water...` and `Glass...` and `Gem...` are see-through, `Veil...` is a see-through glow, anything else is
  neon, so it glows. Call upper leaves `Canopy` (nothing bumps into it).
- `python assets/blender/garden.py --draft --only deco_gnome` makes one model quickly and pictures it from both sides in
  `/tmp/decor_draft/look_deco_gnome.png`. Without options it bakes everything, checks the file and renders the previews.
- The Bronze Sundial and the Victorian Greenhouse have packs of their own, `FarmPack_Sundial.glb` from `garden_sundial.py` and `FarmPack_Greenhouse.glb` from
  `garden_greenhouse.py`, so they can change without the rest of the garden. Their shapes are still in `garden.py`. `FarmPack_Garden.glb` holds the old, lower
  greenhouse until it is baked again: after importing that pack, import the greenhouse's own one.

- Parts that need more than paint can bring their own pictures: `Pack(ready={item: {part: function}})`. `woods.py` sculpts the
  trunks of the maple and the pine this way and `sculpt.py` bakes the sculpture onto a light mesh. It needs scikit-image and scipy.

## Paths

Paths of one kind that touch are one path, at any angle:

- `src/shared/PathShape.luau` works out what to draw. All tiles of a kind that touch share one frame for their picture (that of most
  of them). Only the outside of the whole shape is an edge, little steps between turned tiles are evened out, and where two kinds
  meet there is a seam.
- `src/shared/Models/PathSurface.luau` draws it with plain blocks and wedges. Each has a `Texture` lined up to the frame with its
  offsets and its `Rotation`, so a tile is one block at any angle; what is left of a tile that was cut is wedges. A soft strip of the looser of the two
  materials (`LOOSE`, `BAND`) lies over a seam. No EditableMesh, so no game setting and no memory budget.
- The pictures come from `python assets/blender/path_sheets.py`, which looks at the models of `paths.py` from above. Upload
  `assets/textures/Path_*.png` and put the numbers in `Config/PathPictures.luau`. A picture has to repeat every `cell` studs and look the
  same after `turn` (`LOOKS` in `src/shared/PathLayers.luau`). The cobblestones have stones of their own in
  `assets/blender/path_cobble.py`, in a pattern of 8 x 8 studs.
- The brook, the cogs and the dragon scales have models of their own from `FarmPack_Paths.glb`, which move. `src/shared/PathMoves.luau`
  finds places for their parts in the shape. Cogs, koi and lily pads lie on the picture; the bodies of those models never show, because a
  model beside the picture leaves lines.
- Dragon scales always lie in rows with those of the picture, also on turned and curved tiles. Every row of a model is as wide as the path
  is there, and tiles that lie on each other share it (`scales` in `PathMoves`, `fit` in `PathSurface`). `client/DecorClips.luau` shows
  them only while they are up (the wave, or somebody on the tile). At rest, and in the preview while placing (`PathSurface.still`), there is
  only the picture.
- In a picture nothing may end at the edge in every row: `path_sheets.py` lets bricks and scales run over it (`OPEN`).
- One wave runs over a whole dragon scale path, from back to front as the scales point, and a little later to the side
  (`PathMoves.runAt`). It only depends on the place, so tiles near each other are always in step. The server gives each tile and ember its
  distance (`PathRun`), and the client plays them by the server's clock. The clip `Path_Dragon_Idle` has its wave at `PathMoves.WAVE`:
  change both together.
- Where somebody steps on a dragon scale path the same wave starts under their feet and runs out to the front and the back
  (`steps` in `client/DecorClips.luau`, `PathMoves.stepped`). A tile plays `Path_Dragon_Step0` to `7`: the row that rises first. Tiles behind
  the player play 7, so their rows rise the other way round. Another wave starts once the player is 4 studs on and the tile there has rested
  (`PathMoves.STEP`). Every screen works it out from where the players are. The orange lights (`Lit` in `DecorFx/Paths.luau`) come and go with the scales.
- The embers under the scales (`Ember`) are a bright sheet, so they never show on a farm: from the front you would look at it under the
  lifted scales. The undersides of the scales have a glowing red of their own (`scale_under` in `decor_pack.py`). Scales come and go at
  once: half see-through they can flash dark.
- `client/PathReady.luau` hides the paths of a kind until their pictures are loaded.
- All paths lie at one height. Where different kinds overlap, the lower one is cut away under the upper one: Roblox draws a `Texture`
  nearer to the camera than it is, more so from afar, so of two that lie over each other the wrong one can show. A new or moved path
  goes over the others; `items` in a save lists the paths from the lowest to the highest. A tile that lies all under another kind
  goes into the ground. Gaps of up to 5 square studs between paths are filled (`HOLE` in PathShape), so they don't look like holes.
  What stands on a path is kept on it by `PathLayers.settle`.
- After a change run `lune run tests/paths/check.luau`, `joined.luau`, `moves.luau`, `wave.luau`, `build.luau` and `old_saves.luau`.
- No clustered dots, holes or pits, also not in gravel, seeds or stone.

## The golden maple and its swing

It has a pack of its own, `FarmPack_GoldenMaple.glb`, from `golden_maple.py`: a sculpted trunk and a crown of leaf cards, with nothing round
behind them. `FarmPack_Garden.glb` still holds the old one until it is baked again: after importing that pack, import the maple's own one.
The crown reaches a stud over the 18 x 18 it takes up on a farm and is higher than its catalog `size`, which stays as it is for the trees
that are placed already; nothing bumps into leaves. The part `Leaves` needs cut-out alpha, which `sortAssets` sets.

`seat` in `decor_garden.py` says where somebody can sit. `DecorRig` welds a Seat to that moving part, so the clip moves whoever sits, and
`SwingService` gives it a prompt. Jumping gets them off. Before the server moves a character it calls `Sitting.standUp`: a sitting player is one piece with
the tree. The swing is a sine (`pendulum`), 3.3 seconds there and back, which fits ropes of 10 studs: change both together. Check: `lune run tests/swing/check.luau`.

## The spirit tree

It has a pack of its own, `FarmPack_SpiritTree.glb`. `spirit_tree.py --look ember` sculpts it (into `/tmp/spirit`), `spirit_pack.py`
makes the parts and the pack, `spirit_pack.py --frames 3 9 12` pictures its clip at those seconds. The light in its bark, blossom and mushrooms is an
emissive picture: after an import each of those parts must have an `EmissiveMaskContent` on its SurfaceAppearance. Studio's
import leaves it empty; the uploaded pictures are 120666321742612 (Body), 90402884695734 (Mushrooms) and 76974610502365 (Leaves and Blossom).
A pack with one model can also come in backwards. `sortAssets` turns it back: leave it where the import puts it.

Alex chose the pink one (`ember`). The lavender one (`willow`) and the pale one with teal leaves (`elder`) are kept for later: their settings are in
`LOOKS`, their finished trunks and pictures in the project's files under `crates/spirit-tree/stored`. Copy a folder's files to `/tmp/spirit` and run
`spirit_pack.py --look willow` to have it as a pack; the lights in `DecorFx/SpiritTree.luau` and the light, petal and texture names are shared.

## The Dino Footprint Stepping Stones

For the Fossilized Vault, a crate that isn't there yet: the item is in `Catalog.HELD_BACK`, so only admins can give it. It has a pack of its own,
`FarmPack_DinoStones.glb`, from `python assets/blender/dino_stones.py --export` (`--clip OUT.mp4` pictures the whole loop). It is not one of the joined paths.

Every footprint is a pair of stones of its own, all with the same outline and rim. The clip `Dino_Stones_Idle` raises a sheet of lava inside the rim; while it
hides the stone, `Show` and `Hide` change that for the next one, and the new print comes out of the sinking lava. The times are in
`assets/animation/decor_dino_stones.py`. The glow can't be in a clip: the markers `Heat <part>` and `Cool <part>` let `DecorClips` fade the part's
`EmissiveStrength` and `Color` (`heats` in the rig). `clock` in the rig keeps all stones in step by the server's clock.

After an import all twelve parts need `assets/textures/dino_stones_shine.png` as the `EmissiveMaskContent` of their SurfaceAppearance, which Studio leaves
empty. `sortAssets` sets it (`GLOW_PICTURES` in `Util/Assets.luau`) and prints on how many parts. The code sets the strength and the tint. Check: `lune run tests/dino_stones/check.luau`.

## Making it move

- A moving piece is a part of its own, called like its joint, and `Pack.joints` says where it turns, in Blender's x, y, z. Names are shared by all
  decorations, so begin them with the item: `GnomeHead`, `StormBolt1`. Moving parts never collide.
- In `assets/animation/decor_<crate>.py`, `RIGS` says what hangs from what and `clips()` calls `clip(name, {joint: keys}, markers=...)`. Poses are in the
  game's axes: x right, y up, **front at -z**; from Blender's (x, y, z) that is (-x, z, y). Clips are ordinary Roblox clips that can be opened in the Animation Editor:
  few keys, eased.
- The idle clip loops. A long loop (15 to 30 seconds) with one special thing in it is how an item surprises: the dragon path's
  wave of embers, the spirit tree waking up.
- Markers do what a clip can't: `Burst <name>` lets the emitters at that spot go once, `Glow <part>` makes a hidden glowing part and its light
  swell up and fade, `Shine <part>` does it slower (3.4 seconds), `Show <part>` and `Hide <part>`. Parts named in the rig's `hides` are gone until then. Glows are soft and at least a second
  apart (or start together), never a strobe; the generator refuses closer ones. `Light <part>` brings a hidden part, or the shine of a
  part's own picture (the rig's `shines`), up slowly and leaves it on until `Dim <part>`.
- While somebody stands on an item, `step` speeds its clip up or `awake` plays another one, with the lights and particles called Awake.
- New clips need a line with 0 in `src/shared/Chase/AnimationIds.luau`; `tools/upload_clips_and_sounds.ps1` uploads them and fills in the ids.
