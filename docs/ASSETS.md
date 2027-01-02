# Mesh assets (nature, buildings, market stalls, props, shopkeepers)

The plants, rocks, lamps, village buildings, market stalls, market props and
shopkeepers in the world are real 3D meshes made in Blender, not shapes built
from parts. They live in `assets/` as `.glb` files with their
painted textures baked in. Roblox can't load a mesh from a Git repo, so they
have to be imported into the place once. After that the world builder uses them
everywhere.

## One-time import (about 10 minutes)

1. `git pull`, then connect Rojo as usual (`rojo serve`, then **Connect** in Studio).
2. In Studio: **File > Import**, the **Import** button on the toolbar, or
   **Ctrl+M** (Cmd+M on Mac). Roblox renamed "Import 3D" to just "Import".
   Pick the `.glb` files from
   `assets/Trees`, `assets/Bushes`, `assets/Flowers`, `assets/Grass`,
   `assets/Rocks`, `assets/Lamps`, `assets/Buildings`, `assets/Stalls`,
   `assets/Props`, `assets/NPCs`, `assets/Portal`, `assets/Water`, `assets/Shops`, `assets/Goods` and `assets/World1`. You can select several files at once.
   - Keep the file name as the model name (the default). The names matter:
     `Tree_…`, `Bush_…`, `Flowers_…`, `GrassTuft_…`, `Rock_…`, `Lamp_…`,
     `Building_…`, `Stall_…`, `Prop_…`, `Market_…`, `NPC_…`, `Portal_…`, `Trough_…`,
     `Bucket_…`, `Well_…`, `W1_…`.
   - Leave **Anchored** on and the scale at 1 (the files are already 1 stud = 1 m).
   - Click **Import**. The models land in Workspace.
3. Repeat until all files are in: 30 nature files (8 trees, 6 bushes,
   6 flowers, 3 grass tufts, 4 rocks, 3 lamps) plus 31 village/market files
   (9 buildings, 5 stalls, 12 props incl. `Market_Fountain_Grand`, 5 shopkeepers) and 12 water files (6 troughs,
   the bucket and 5 wells), 3 portal files (`Portal_Arch`,
   `Stall_Tickets`, `NPC_Tickets`) and 14 World 1 files.
   `Building_Watermill` and `Building_Footbridge` are no longer used (the
   creek was removed); skip them, or delete them from
   `ReplicatedStorage.Assets.Buildings` if you imported them before (the game
   ignores them either way).
   Studio lists each as a model of MeshParts in the Explorer; that is normal.
   The pink blossom tree (`Tree_Blossom_A`) was removed. If you imported it
   before, delete it from `ReplicatedStorage.Assets.Trees` (the game ignores it
   either way).
4. In the **Command Bar** (View > Command Bar) run:

   ```lua
   require(game.ServerScriptService.Server.Fresh).sortAssets()
   ```

   This moves every imported model into `ReplicatedStorage.Assets/<Category>`
   (`Trees`, `Bushes`, `Flowers`, `Grass`, `Rocks`, `Lamps`, `Buildings`,
   `Stalls`, `Props`, `NPCs`, `Portal`, `Water`, `World1`) and turns on see-through edges for leaves,
   petals, grass and glass.
5. Leaves, petals and grass show dark boxes around them in the import window
   and right after import. That is expected: step 4 fixes it. If any still
   show as solid squares after step 4, select the `SurfaceAppearance`
   inside that `Leaves` / `Petals` / `Grass` / `Glass` part and set
   **AlphaMode** to **Transparency**.
6. Bake the world (next section) and save the place.

`ReplicatedStorage.Assets` is not managed by Rojo, so syncing never deletes it.
Save the place file (**File > Save to Roblox** or **Save to File**) so the
imported meshes are kept.

## Baking the world

Baking builds the whole world once in Edit mode, so you can see it, select any
tree, building or lamp and move it on its own. Every object is its own Model
inside `Workspace.World` (Nature, Village, Market, Spawn folders). Re-bake
after pulling this version: it removes the old `Creek` folder, bridges and
water mill and rewrites the terrain without the creek.

```lua
require(game.ServerScriptService.Server.Fresh).bake()
```

- Run it again any time to build the world anew. What you changed by hand comes back
  ([MAP_EDITING.md](MAP_EDITING.md)), except changes to the terrain.
- When `Workspace.World` is baked, Play uses it as is and only builds the plots.
  Without a bake, the world is built from code at the start of each Play.
- Always bake through `Server.Fresh`. Studio's Command Bar keeps the first
  copy of every script it has run, so the plain `WorldBuilder` command can
  quietly rebuild the world with old code after a `git pull`. `Fresh` swaps in
  brand-new copies of the scripts every time.
- The bake summary prints the code version and a terrain check (no water,
  market floor flat solid Brick). If a line says BAD, tell Claude. When you
  press Play with a world baked by older code, the Output warns you to re-bake.
- `require(game.ServerScriptService.Server.Fresh).clear()` removes the
  baked world.
- The bake ends by resting every object on the visible ground. If you sculpt
  the terrain or something looks sunk or floating later, run

  ```lua
  require(game.ServerScriptService.Server.Fresh).snapToGround()
  ```

  It drops or lifts each tree, rock, building, stall and prop so its bottom
  sits on the terrain (rocks and buildings keep a small intended sink) and
  prints how many it moved.

Without imported nature assets the world still builds, just with no trees,
bushes, flowers, rocks or lamps (there are no stand-in shapes on purpose).
Without `Buildings`, `Stalls`, `Props` or `NPCs` the village and market fall
back to the older part-built versions, so importing them is optional but makes
everything match the soft look of the trees.

How the village/market assets are used:

- `Building_Cottage_A/B/C` alternate for houses; `Building_Windmill` blades
  spin in Play. The builder scales the buildings up to suit a 5-stud player
  (cottages, shed, greenhouse, hay barn and windmill 1.4x, so a cottage door
  is about 8 studs; well 1.25x; beehives 1.2x), so keep importing them at
  scale 1.
- `Stall_<Shop>` replace the market stalls; the shop name is written on the
  stall's `Sign` part. `NPC_<Shop>` stand behind the counters and keep the
  shop's **Shop** prompt. What stands on the shelves is what the shop sells: when the
  server starts, `src/server/World/StallGoods.luau` takes the mesh's own `Goods` away and
  puts small copies of the real items there, so this needs no new import or bake. Keep the
  middle of the counter free, or it hides the shopkeeper's face.
- `Market_Fountain_Grand` is the plaza centrepiece (`assets/blender/fountain.py`): four rearing marble horses, bulls that
  pour, two bowls and a golden rooster. `src/server/World/Fountain.luau` puts it up when the server starts, in the place of
  the old one, so a baked world needs no new bake. Import it at scale 1 and keep the part names. The water is made on the
  clients (`src/client/Fountain.luau`) while a player is near, and its lights come on at night. The old
  `Market_Fountain_Stone` is only used until this one is imported. `Prop_…` items (benches, barrels, carts, crates, planters, bunting
  poles, notice board, market sign) are scattered around the plaza. The
  plaza is a round brick square about 116 studs across inside a 12-stud paved
  lane (`WorldLayout.MARKET_RADIUS` = 64).

## Water assets

`assets/Water` holds the five wells (`Well_Farm` is tier 1, then `Well_Brick`,
`Well_Copper`, `Well_Marble`, `Well_Golden`), the plastic bucket and the six shop troughs
(made by `assets/blender/water.py`). Until they are imported, simple part-built
versions stand in. The troughs have no water in them: the game adds the surface
so it can rise and fall. If you change the inside of a trough, update its
`basin` in `src/shared/Config/Water.luau` to match.

The wooden, tin, copper and golden buckets are one pack, `FarmPack_Buckets.glb`, made by `assets/blender/buckets.py`, and
the frost, molten, thunder, diamond and cosmic ones another, `FarmPack_HighBuckets.glb`, made by `high_buckets.py`.
Import them (scale 1, keep the names) and run `sortAssets()`, which replaces the old ones. No bake
is needed. The game adds the water, so nothing in a bucket may cross its inside; the scripts check that.

## Feed assets

`assets/Feed` holds 24 files. `assets/blender/feed_bags.py` makes the bags and `feed.py` the rest: six food troughs (`FeedTrough_…`, the same
sizes and insides as the water troughs), a bag for each rarity (`FeedBag_…`) and the feed that fills a trough
(`FeedPile_…`). Import them like the rest: scale 1, keep the names.

- A bag has four parts: `Bag` (the printed cloth), `Trim` (cord, seams, bottom and lining), `Top` (the sewn strip that
  gets torn off) and `Feed` (what shows once it is open). Its sides are flat where the hands go.
- A pile has two shapes: `Round` for the aluminum trough, `Square` for the others.
- The cloth and labels are painted by `assets/blender/feed_bag_art.py`, which `feed_bags.py` runs. Each bag has two
  1024 pictures: one is only for the printed cloth, so that the label stays sharp up close.

## World portal

`Portal_Arch`, `Stall_Tickets` and `NPC_Tickets` are made by
`assets/blender/portal.py` and placed by `src/server/World/Portal.luau`. Until
they are imported, simple part-built versions stand in.

- Keep the mesh names. The game makes `Runes`, `Crystals` and every `Swirl…`
  part glow (Neon), spins `SwirlArms1`, `SwirlArms2` and `SwirlArms3` round
  `SwirlCore`, and adds the particles itself.
- `Crystals`, `Sign` and `Tickets` sit on the front of their model. The game
  uses them to turn each one the right way round.

## World 1 assets

`assets/World1` holds the pieces made for the meadow valley (by
`assets/blender/world1.py`): the animal tunnel, three cliffs and an outcrop, the zone gate,
the lodge, lookout tower and wagon, a hollow log, stump, giant mushrooms, rail fence and
poplar. In `W1_CaveMouth` keep the part names `Void`, `SwirlGlow` and `Glow`: the game uses
them. Until they are imported the valley still works, with plain dark doorways for tunnels.
See [WORLD1.md](WORLD1.md).

### The World 1 scenery packs

World 1's trees, plants, flowers, props, cliffs and second animal tunnel come as six
**packs**: `W1Pack_Trees`, `W1Pack_Zone1` to `W1Pack_Zone4` and `W1Pack_Rocks` in
`assets/World1`. Each is one file with many models in it that share their textures: 64
models, but only 6 imports and 15 textures.

1. Import the six files like any other (**File > Import**, scale 1, keep the names). Don't
   rename or move the parts inside.
2. In the Command Bar: `require(game.ServerScriptService.Server.Fresh).sortAssets()`.
   It takes the packs apart into ordinary models (`W1_Windpump`, `W1_Tree_Willow`, ...) in
   `ReplicatedStorage.Assets.World1`, and prints "Took the asset packs apart into ... models"
   (64 when all six are there).
3. If something from a pack shows up plain grey, its texture didn't upload. Import that one
   pack again and repeat step 2; it replaces the old models.

The meshes in a pack are named `<Model>__<Part>` and stand in alphabetical order along +X.
Studio can turn a file round when importing it. `Assets.splitPacks` sees which way the row
runs and turns it back (a pack with one model: which side of the middle it is on, so don't
move it by hand), so every model from a pack faces +Z (it carries the attribute
`FrontFixed`).

Parts the game can use: `Fan` on `W1_Windpump` (turns round its Z axis), `Water` on the
pond, well and waterfall, `Glow` on the jetty's lantern and the tunnel's seed pods, and
`Void`, `SwirlGlow` and `Glow` on `W1_CaveMouth_B`, in the same places as on `W1_CaveMouth`.

To change them: `world1_textures.py` paints the leaves, flowers and bark, `world1_trees.py`
grows the plants, `world1_props.py` shapes everything else, and `world1_packs.py` bakes and
exports (`python assets/blender/world1_packs.py --only Zone3 --draft` for a quick look).

### The World 1 jungle packs

Zones 4 to 6 have five packs of their own in `assets/World1`: `W1Pack_JungleTrees` (12 trees,
7 low plants, 8 kinds of flower), `W1Pack_Jungle4` (Bamboo Camp), `W1Pack_Jungle5` (Lagoon),
`W1Pack_Jungle6` (Lost Temple) and `W1Pack_JungleRocks` (cliffs, boulders, the barrier gate and
two animal tunnels). That is 60 models from 5 imports. Import them and run `sortAssets()` as above.
With just these five it prints 60; packs it already took apart aren't counted again.

`W1_CaveMouth_C` and `W1_CaveMouth_D` have `Void`, `SwirlGlow` and `Glow` in the same places as
the other tunnels. `Sign` on `W1_JungleGate` is the board for the price, `Water` marks the lagoon,
waterfall and bamboo pipe, and `Glow` the torches and lanterns.

`world1_jungle_textures.py` paints the leaves, flowers and bark, `world1_jungle_trees.py` grows the
plants and `world1_jungle_props.py` shapes the rest. `world1_packs.py` exports them, as for the meadow.

### The World 1 savannah packs

Zones 7 to 9 have five packs in `assets/World1`: `W1Pack_SavannahTrees` (12 trees, 9 low plants,
8 kinds of flower), `W1Pack_Savannah7` (Golden Plains), `W1Pack_Savannah8` (Baobab Springs),
`W1Pack_Savannah9` (Red Rock Ridge) and `W1Pack_SavannahRocks` (tan and red cliffs, boulders, the
barrier gate and two animal tunnels). That is 70 models from 5 imports. Import them and run
`sortAssets()` as above; with just these five it prints 70.

`Lamp1` to `Lamp5` and `Bulbs` on `W1_BaobabArch` are its lanterns and strings of lights: the game makes them glow.

`W1_CaveMouth_E` and `W1_CaveMouth_F` have `Void` and `SwirlGlow` in the same places as the other
tunnels. `Sign` on `W1_SavannahGate` is the board, `Water` marks the water hole and the falls, and
`Glow` the lanterns, headlights and fires.

The ground colours of the savannah are the terrain materials Snow, Salt, Sand, Concrete and
Sandstone, recoloured in `Atmosphere.luau`. Don't paint terrain with them anywhere else.

A sixth, `W1Pack_SavannahMine`, is the abandoned mine that leads to World 2, one model in 28 parts (`Shade1` to `Shade3` and `Void` are the dark its tunnel fades into; the game makes them black), and the
`W1_MinePickaxe` and `W1_MineShovel` that players dig it out with. The
`Boulder`, `Plank` and `Dirt` parts are what players dig away, `Spoil` is the soil that piles up beside it,
and `Void` marks the end of the tunnel. After importing it, run `sortAssets()`: a baked world gets the new mine
and the hole in the hill behind it (`World1.ensureMine`). Save the place.

A seventh, `W1Pack_SavannahPool`, is Baobab Springs' water hole with its spring, `W1_SpringPool` (one model). It takes the place
of `W1_WateringHole` from `W1Pack_Savannah8`. After importing it, run `sortAssets()` and `bake()`. `world1_spring_pool.py` makes it.

`world1_savannah_textures.py`, `world1_savannah_trees.py` and `world1_savannah_props.py` make the rest,
and `world1_packs.py` exports them, as for the meadow.

### The training grounds packs

`assets/World1/W1Pack_Training.glb` (7 models of the race track) and `assets/World1/W1Pack_Bull.glb`
(six bulls, their arch, the control box and the cowboy hat) are two more packs, and `W1Pack_BullWest.glb` has the three plain western bulls and `W1Pack_BullMore.glb` the second bull of each zone (9 models). World 2's eighteen are in `W1Pack_BullMine.glb`, `W1Pack_BullDeep.glb` and `W1Pack_BullCore.glb`, six in each. `W1Pack_BullRing.glb` (5 models) is the fence, chutes and stands
round them; it doesn't need a bake, the server adds it when it starts. Each has one
texture. Import them the same way, run `sortAssets()`, then `bake()` again so the world uses them.
Until then plain shapes stand in. `assets/blender/training.py`, `bull.py` and `bull_ring.py` make
them. See [TRAINING.md](TRAINING.md).

### The race course packs

`assets/World1/W1Pack_RaceA.glb` (wild wood and glacier, 18 models), `W1Pack_RaceB.glb` (volcano,
castle and galaxy, 27 models), `W1Pack_RaceC.glb` (cattle trail, main street and gold mine, 26
models), `W1Pack_RaceD.glb` (orchard, railroad and bandit canyon, 26 models), `W1Pack_RaceE.glb` (temple, haunted
hollow and pirate cove, 27 models) and `W1Pack_RaceF.glb` (clockwork city, cloud kingdom and diamond palace, 27 models) are what the rooster race looks like after each upgrade. Import them the same way and run `sortAssets()`. They don't need a bake: the game places them on the screen of
the player who owns that course. World 2's courses are `W1Pack_RaceG.glb` to `W1Pack_RaceL.glb` (three courses and 27 models each, in the order of their
tiers), made by `race_w2.py`. The 35 roosters are in `assets/Animals` (see
[ANIMALS.md](ANIMALS.md)). `assets/blender/race_courses.py` makes the first three packs and `race_courses2.py` the others.
`race_surprises.py` makes `W1Pack_RaceSurprises.glb`, the tornado, warning signs and breaking boards that all courses share (9 models), and `W1Pack_RaceHole.glb`, the hole in a bridge (1 model),
`race_bridges.py` makes `W1Pack_RaceBridges.glb`, the bridges on the racer's way round Farmerville (7 models), and
`race_bridge_looks.py` makes `W1Pack_RaceBridgeA.glb` (36 models), `W1Pack_RaceBridgeB.glb` and `W1Pack_RaceBridgeC.glb`
(42 each), and `race_w2.py` makes `W1Pack_RaceBridgeD.glb` to `F` for World 2 (42 each): what the bridges look like on each course, and the obstacles on them. Import all seven together. The square
`BridgeSkin` tiles in them carry the bridges' textures.

## Dusty's Training Gear

One file, `assets/Shops/FarmPack_Shops.glb`, with one texture. It is a pack like the
ones above and holds 16 models: Dusty and the stall, 6 lassos and 6 pairs of boots, plus `Stall_Upgrades` and `NPC_Upgrades`, which the game no longer uses.

1. Import it (scale 1, keep the names).
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in
   `Stalls`, `NPCs` and `Gear`.
3. Re-bake the world.

Until then the stall and gear are simple shapes built from parts. The script is
`assets/blender/upgrade_shops.py`. `Stall_Builder` and `NPC_Builder` are no longer used.

### Boots and lassos in use

One file, `assets/Shops/FarmPack_Worn.glb`, with two textures. It is a pack like the ones above
and holds 23 models: 5 pairs of boots to wear, and the rope, noose and coil of each of the 6 lassos.

1. Import it (scale 1, keep the names).
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in `Gear`
   and `Lasso`.

It doesn't need a bake. Until then the boots are simple shapes and every lasso is the rope below
in its own colour. The script is `assets/blender/worn_gear.py`. It also writes
`src/shared/Models/WornShapes.luau`, the size and place of every boot mesh, so after changing a
boot, commit both files, import the pack again and publish the code and the models together.

The boots replace the player's own feet and lower legs (hidden while boots are on), so they can
have a slim ankle and a pointed toe. `assets/previews/worn_player.png` shows them on players.

### The boots and lassos above the golden ones

One file, `assets/Shops/FarmPack_HighGear.glb`, with two textures: frost, molten, thunder, diamond and cosmic, tiers 7 to 11.
It is a pack like the ones above and holds 30 models: for each tier the boots and lasso in the shop, the boots to wear, and the rope,
noose and coil.

1. Import it (scale 1, keep the names).
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in `Gear` and `Lasso`.

It doesn't need a bake, and the older two packs don't have to be imported again. Until then simple shapes in each tier's colour
stand in. The script is `assets/blender/high_gear.py`, which uses the shapes of `upgrade_shops.py` and `worn_gear.py` and also
writes these boots into `src/shared/Models/WornShapes.luau`. Pictures: `assets/previews/high_gear_*.png`.

### The building hammer

One file, `assets/Shops/Hammer_Farm.glb`, with one texture: the hammer players hold in build mode.

1. Import it (scale 1, keep the names `Body` and `Face`).
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. It lands in `Gear`.

It doesn't need a bake. Until then a hammer made of simple parts stands in. The script is
`assets/blender/hammer.py`, and `src/shared/Models/Hammer.luau` makes the tool. The picture on the
numbered bar is the `Hammer` icon below. Check: `lune run tests/hammer/check.luau`.

## Hank's Trading Post

One file, `assets/Shops/FarmPack_Trading.glb`, with one texture. It is a pack like the ones
above and holds 4 models: `Stall_Trading`, `NPC_Trading`, `Prop_OrderBoard` and `Prop_ShowStand`.

1. Import it (scale 1, keep the names).
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in
   `Stalls`, `NPCs` and `Props`.
3. Re-bake the world.

Until then simple shapes stand in. The script is `assets/blender/trading_post.py`.
See [ORDERS.md](ORDERS.md).

### Market pieces to place in the game

One file, `assets/Props/FarmPack_MarketDecor.glb`, with two textures. It is a pack like the ones above and holds 23 models,
`Prop_Mkt_…`: tables, shelves and pallets to put things on, decorations, and small things for on a table.

1. Import it (scale 1, keep the names).
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in `Props`.

It doesn't need a bake: nothing puts them in the world but an admin, with **Add a piece** in the map tool
([MAP_EDITING.md](MAP_EDITING.md)). The script is `assets/blender/market_decor.py`. Pictures: `assets/previews/market_*.png`.

## What the animals give

Fifteen files in `assets/Goods`, each with one texture. They are packs like the ones above, and hold
90 models, a different one for each species:

| File | Models | Script in `assets/blender` |
|---|---|---|
| `FarmPack_Goods.glb` | 7, zones 1 to 3: feathers, eggs, truffle, slime | `animal_items.py` |
| `FarmPack_GoodsWool.glb` | 5, zones 1 to 3: wool, fur and hair | `animal_items_wool.py` |
| `FarmPack_GoodsMilkFarm.glb` | 3, zones 1 to 3: milk | `animal_items_milk_farm.py` |
| `FarmPack_GoodsWild.glb` | 10, zones 4 to 9: feathers, eggs, slime, tooth, scale, venom | `animal_items_wild.py` |
| `FarmPack_GoodsFur.glb` | 12, zones 4 to 9: fur and hair | `animal_items_fur.py` |
| `FarmPack_GoodsMilk.glb` | 8, zones 4 to 9: milk | `animal_items_milk.py` |
| `FarmPack_GoodsW2Z1.glb` | 5, World 2 zone 1 | `animal_items_w2z1.py` |
| `FarmPack_GoodsW2Z2.glb` | 5, World 2 zone 2 | `animal_items_w2z2.py` |
| `FarmPack_GoodsW2Z3.glb` | 5, World 2 zone 3 | `animal_items_w2z3.py` |
| `FarmPack_GoodsW2Z4.glb` | 5, World 2 zone 4 | `animal_items_w2z4.py` |
| `FarmPack_GoodsW2Z5.glb` | 5, World 2 zone 5 | `animal_items_w2z5.py` |
| `FarmPack_GoodsW2Z6.glb` | 5, World 2 zone 6 | `animal_items_w2z6.py` |
| `FarmPack_GoodsW2Z7.glb` | 5, World 2 zone 7 | `animal_items_w2z7.py` |
| `FarmPack_GoodsW2Z8.glb` | 5, World 2 zone 8 | `animal_items_w2z8.py` |
| `FarmPack_GoodsW2Z9.glb` | 5, World 2 zone 9 | `animal_items_w2z9.py` |

They are the pictures in the inventory's Goods tab, and what a player holds.

1. Import them (scale 1, keep the names).
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in `Goods`.

Until then simple shapes stand in.

`assets/Goods/FarmPack_Prizes.glb` is the wagon wheel of wanted posters that turns when you
collect from a big animal: 6 models, one texture, imported the same way, also into `Goods`.
Simple shapes stand in until then. The script is `assets/blender/prize_wheel.py`.

## Diana's decorations

One file per crate in `assets/Decor/`: `FarmPack_Paths.glb`, `FarmPack_Garden.glb` with `FarmPack_SpiritTree.glb`, `FarmPack_Sundial.glb` and `FarmPack_Greenhouse.glb`, the `FarmPack_Lights` ones, `FarmPack_Crates.glb` (only crates), `FarmPack_DinoStones.glb` and the
`FarmPack_Water` ones. They are packs like the ones above; the models are called `Item_<id in the catalog>`, and the crate
itself is in there too.

1. Import each one (scale 1, keep the names). An upload that stops at 20 MB needs smaller files instead of
   `FarmPack_Garden.glb` and `FarmPack_WaterCrate.glb`. This writes the same models, two files each, to `assets/Decor/Split/`:
   `python assets/blender/split_pack.py FarmPack_Garden FarmPack_WaterCrate`.
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in `Items`.

Until then the old versions, built from parts, stand in, and nothing moves. [CRATES.md](CRATES.md) says how they are made.

## The delivery truck

One file, `assets/Decor/FarmPack_OrderTruck.glb`, with one texture: Hank's truck and three kinds of box, `Item_order_truck` and
`Item_order_box_a` to `_c`. Import it like Diana's decorations above; the models land in `Items`. Until then there is no truck.
The script is `assets/blender/order_truck.py`. [ORDERS.md](ORDERS.md) says what the truck does.

## The players' fences and gates

Two files, each with one texture: `assets/Shops/FarmPack_Fences.glb` (Common to Mythic, 60 models) and
`assets/Shops/FarmPack_FencesW2.glb` (Exotic, Ancient and Divine, 30 models). They are packs like the ones
above and hold for each fence a post, six lengths of panel and three lengths of gate.

1. Import them (scale 1, keep the names).
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in `Fences`.

It doesn't need a bake. Until then the fences and gates are built from parts. The scripts are
`assets/blender/fences.py` and `fences_w2.py`. Each also writes `src/shared/Models/FenceShapes.luau`, the size and place
of every mesh, which `FenceMesh.luau` uses to put a section of any length together. So after
changing a fence, commit both files and import the pack again.

## Village props

One file, `assets/Props/FarmPack_Village.glb`, with two textures. It is a pack like the ones above
and holds 40 models: hay bales, crates of produce, barrel, milk churn, water trough, wheelbarrow,
watering can, ladder, flower pots and box, vegetable beds, mailboxes, signposts, rail fence, stepping
stones and cafe tables. They take the place of the ones `Village.luau` and `Market.luau` build from parts.

1. Import it (scale 1, keep the names).
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in `Props`, and
   the ones in the world are swapped at once, each where it stands. Save the place.

It doesn't need a bake. A place that was saved before is swapped when the server starts, and a bake
swaps them at its end (`src/server/World/VillageProps.luau`). Until the pack is imported the part-built ones
stand in. The script is `assets/blender/village_props.py`; `lune run tests/village_props/check.luau` checks
the swap.


## The farms' gates and signs

One file, `assets/Props/FarmPack_PlotGate.glb`, with one texture. It holds two models: `Prop_PlotGate`, and
`Prop_SignLetters` with one mesh per letter, which the game sets on both sides of the sign (`PLOT 5`, or the
player's name and `FARM`). Until it is imported the old gates stay, with ordinary text on them.

1. **File > Import**, choose the file, keep the default settings and the names.
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in `Props`, the gates in
   the world are swapped where they stand (it prints "New gates for 7 farms"), and no new bake is needed. Save the place.

The script is `assets/blender/plot_gate.py`. The letters are drawn from the typeface Rye (SIL Open Font License) by
`plot_gate_letters.py`. `lune run tests/plot_sign/check.luau` checks what the signs say, `tests/village_props` the swap.

## Global leaderboards

One file, `assets/Props/FarmPack_Leaderboards.glb`, with one texture and three models: `Prop_BoardEarned`, `Prop_BoardLevel` and
`Prop_BoardMoney`, made by `assets/blender/leaderboards.py`. Import it at scale 1, keep the names and run `sortAssets()`. No bake is
needed. See [LEADERBOARDS.md](LEADERBOARDS.md).

## The signs to the portal

One file, `assets/Props/FarmPack_PortalSign.glb`, with one texture. It holds one model, `Prop_PortalSign`: a wooden arrow that
says NEW ANIMALS, with a little portal on top. `src/server/World/PortalSign.luau` puts up one by the
spawn and one across the market, pointing at the world portal. Until it is imported there are none.

1. **File > Import**, choose the file, keep the default settings and the names.
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The model lands in `Props` and the signs go up (it prints
   "Put up 2 signs to the portal"). No new bake is needed. Save the place.

Where they stand is `PORTAL_SIGNS` in `src/shared/Config/WorldLayout.luau`. Signs already in the world are left alone, so after
moving one there, or importing a changed model, delete the old ones (`PortalSign_...` in `World.Village.Signposts`) and run step 2
again. The script is `assets/blender/portal_sign.py`; `lune run tests/village_props/check.luau` checks where they point.

## The sign to the chicken run

One file, `assets/Props/FarmPack_ChickenRunSign.glb`, with one texture. It holds one model, `Prop_ChickenRunSign`: the same
wooden arrow, saying CHICKEN RUN, with a running rooster and a checkered flag on top. `PortalSign.luau` puts up one beside the market
lane, west of the trading post, pointing at the start of the race track. Import it like the portal's sign (it prints "Put up 1 signs to the chicken run").

Where it stands is `CHICKEN_RUN_SIGNS` in `src/shared/Config/WorldLayout.luau`; to move it, give the spot a new name too, and the old sign is taken down. The script is
`assets/blender/chicken_run_sign.py`; `lune run tests/village_props/check.luau` checks where it points.

## The sign to the bucking bulls

One file, `assets/Props/FarmPack_BuckingBullsSign.glb`, with one texture. It holds one model, `Prop_BuckingBullsSign`: the same
wooden arrow, saying BUCKING BULLS, with a bucking bull and a rodeo flag on top. `PortalSign.luau` puts up one beside the market lane,
in front of the world portal and to its left, pointing at the bulls' arch. Import it like the portal's sign (it prints "Put up 1 signs to the bucking bulls").

Where it stands is `BULL_SIGNS` in `src/shared/Config/WorldLayout.luau`; to move it, give the spot a new name too, and the old sign is taken down. The script is
`assets/blender/bucking_bulls_sign.py`; `lune run tests/village_props/check.luau` checks where it points.

## The arena round the chicken run

One file, `assets/Props/FarmPack_ChickenArena.glb`, with two textures and eight models, `Prop_Arena...`: a gate like the farms' with a
hanging CHICKEN RUN sign, a tower, the stands, the judges' box and the fence. `src/server/World/ChickenArena.luau` puts it up round the
race track. Until it is imported there is none.

1. **File > Import**, choose the file, keep the default settings and the names.
2. Run `require(game.ServerScriptService.Server.Fresh).sortAssets()`. The models land in `Props` and the arena goes up (it prints "Put up
   the arena round the chicken run"). No new bake is needed. Save the place.

Where each piece goes is `TrainingLayout.arena()`. After a change there, or a new import, delete `World.Training.ChickenArena` and run
step 2 again. The script is `assets/blender/chicken_arena.py`; `lune run tests/village_props/check.luau` checks that it fits.

## Lasso rope

`assets/Lasso` holds `Lasso_Rope` (1 stud of three-strand twisted rope that tiles
end to end) and `Lasso_Loop` (the noose with its honda knot), made by
`assets/blender/lasso.py`. The game lays copies of `Lasso_Rope` along the rope's
curve for the lasso throw and the walk back (`src/client/Chase/RopeMesh.luau`).
Import both, keep their names, and run
`require(game.ServerScriptService.Server.Fresh).sortAssets()` so they land in
`ReplicatedStorage.Assets.Lasso`. Until then the rope is built from thin twisted
strands of parts.

## Saddles

`assets/Saddles/FarmPack_Saddles1.glb` to `3` hold a saddle for each of the 91 animals that can be ridden, one mesh each
(`Saddle_Horse`, ...) with one shared texture. Import all three like the other packs and run `sortAssets()`: they go to
`ReplicatedStorage.Assets.Saddles`. Made by `assets/blender/saddles.py`, which also writes
`src/shared/Config/SaddleShapes.luau` and `SaddleSeats.luau`; they belong together.

## The inventory's leather

The inside of the bag behind the inventory needs no import. `assets/blender/ui.py`
models and lights it, then writes its shading into `src/client/UI/BagLining.luau`
as numbers. `src/client/UI/BagBackground.luau` draws those with gradients and adds
the canvas weave, leather rim and stitches. If you imported `UI_BagInterior` or
`UI_InventoryIcons` before, you can delete them.

## Making more assets

The Blender scripts that made these are in `assets/blender/` (Blender 4.x/5.x,
run as `blender -b -P trees.py` or with the `bpy` Python module). They create
the meshes, paint the textures in `assets/textures/` and export the `.glb`
files. Previews of every asset are in `assets/previews/`.

Rules for new assets:

- Name the file `<Category prefix>_<Name>.glb`, origin at the bottom centre,
  1 m = 1 stud. Buildings, stalls, props and NPCs face +Z (front of a stall,
  door of a house); the builder turns them to face the path or plaza.
- Name the mesh parts `Trunk`, `Leaves`, `Stems`, `Petals`, `Grass`, `Rock`,
  `Post` or `Glass`. Parts named Leaves/Petals/Grass get no collision and see-through
  edges, and parts named Glass/Bulb/Glow/Flame get a warm light.
- Keep a tree under about 10k triangles and a flower or grass clump under 1k.
- Foliage cards (leaves, petals, grass) are two copies, front and back, pushed
  a hair apart. Their normals don't follow the cards: grass and petals point
  mostly up, leaves point out from the canopy and up. No normal points edge-on
  or behind its own face. Without this, cards flip between dark and light as
  you walk past them. `trees.py` and `small_assets.py` do this for you.

## Menu and HUD pictures

`assets/blender/ui_kit.py` renders `assets/UI/*.png`: the board, title sign, paper and buttons that every western
menu shares, and the icons. Upload each as an image and put its number in `src/shared/Config/UIArt.luau`. Until
then the game draws its plain look. Menus use them through `C.board`, `C.icon` and `C.button({ art = true })`
in `src/client/UI/Components.luau`, and `src/client/UI/Art.luau`.

Build mode has 13 of the icons (`Hammer` to `Path` in `UIArt.luau`). Its screen is `src/client/Build/BuildUI.luau`.
`lune run tests/build_screen/check.luau` checks it on common screens, and `tests/build_screen/draw.js` draws it.

`News` (the button and the sign) and `Ribbon` (behind NEW) belong to the changelog, `src/client/UI/ChangelogMenu.luau`.

`Settings` is the settings menu's, `src/client/UI/SettingsMenu.luau`.

The world portal's menu has its own pictures in `assets/UI/Portal`, made with
`python assets/blender/portal_menu.py` out of the game's own models. Their ids go in the `Portal`
group of the same file. All eleven are needed: until then the portals are drawn in code.

`assets/UI/Sky` holds the clouds that spell "Welcome to Farmerville" behind the world portal, made by
`python assets/blender/welcome_clouds.py`. Upload the three as images and put their numbers in the `Sky` group.
Until then the sky is empty. `src/client/WelcomeClouds.luau` hangs them up; where and how big is at the top of it.

The loading screens' pictures are in `assets/UI/Loading`, made with `python assets/blender/loading_farm.py` (the
farm) and `python assets/blender/portal_menu.py --loading` (the portal's swirl and the look into each world). Their
ids go in the `Loading` group. Roblox makes a picture over 1024 smaller, so what is sharp on a 4K screen is in
pieces, put together by `src/shared/LoadingScreen.luau`. A set of pieces shows once each of them has an id; until then
the smaller picture does. Phones (screens up to 1400 wide) never load the 4K farm.
