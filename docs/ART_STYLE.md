# Farmerville art style (v2: soft and painterly)

The player's reference: a stylized, painterly game look. Bright clear sky, soft
diffuse light, lush saturated greens with yellow-green highlights, big fluffy
tree canopies made of many soft leaf clumps on slender branching trunks, round
bushes, warm sandy dirt paths, rounded lilac-grey rocks with mossy tops, tufts
of grass. Calm and soft on the eyes: no harsh contrast, no noisy textures, no
sharp boxy silhouettes. Everything in the game must share this one finish.

Player feedback we are fixing: "too harsh", "too many hard edges", "half is
low res and half isn't", "too much open space", "trees look horrible", "too
much grass and too tall", "everything is in the ground".

## Rules

1. **Soft, with edges used sparingly.** Prefer cylinders and wedges over plain
   blocks for decorative shapes, but crisp edges are fine in moderation. No
   random spheres. Where a block is needed (walls,
   planks), soften it: rounded corner posts (cylinders), cap rails, bevel
   strips, a ball or cylinder where edges meet. Foliage comes from the imported mesh assets.
2. **Calm materials.** Use `SmoothPlastic`, `Plastic`, `Wood`, `Plaster`,
   `Sand`, `Limestone`, `Sandstone`, `Concrete`, `Fabric`, `Metal`, `Marble`,
   `Glass`, `Neon` (glow only), `ForceField` (magic only). Avoid `WoodPlanks`,
   `Cobblestone`, `Brick`, `Slate`, `Granite`, `Pebble`, `Rock`,
   `CorrodedMetal`, `DiamondPlate`, `Grass`/`LeafyGrass` on parts.
   `src/shared/Util/Style.luau` remaps these automatically and lifts dark
   colours (the server runs it over the whole world, and Models runs it on
   every item), but design for the calm set from the start.
3. **Palette** (vary per part with `Build.vary`):

| Use | RGB |
|---|---|
| Leaf light (sunlit tops) | 150, 205, 80 |
| Leaf mid | 104, 172, 64 |
| Leaf deep (undersides) | 62, 124, 52 |
| Autumn accent trees | 240, 150, 50 / 226, 110, 40 |
| Blossom accent | 246, 186, 206 |
| Trunk / branch | 120, 86, 64 |
| Warm timber | 176, 128, 86 |
| Painted cream | 244, 236, 214 |
| Barn red (soft) | 196, 82, 64 |
| Roof (soft slate blue) | 104, 120, 150 |
| Roof (terracotta) | 214, 120, 82 |
| Rock (lilac grey) | 150, 150, 176 |
| Moss on rock | 120, 180, 70 |
| Sandy path | 214, 190, 146 |
| Water | 92, 170, 196 |
| Lamp glow | 255, 214, 150 |

4. **Matching detail.** Similar objects get similar detail. Lamps, fences,
   benches and signs are built with the same care as buildings and trees.
5. **Grounding.** Every object sits flush on the ground: base at the surface,
   never sunk. Use soft transitions where things meet the ground (a ring of
   small bushes, flowers, a stone footing).
6. **Density over emptiness.** Fill space near players with life: flowers,
   bushes, props, small buildings, fences, carts, crates. Keep the far
   background simple and cheap.
7. **Player scale.** A Roblox character is about 5 studs tall. Buildings are
   sized to it: a cottage door is about 8 studs tall, so the village
   buildings are 1.4x the size the `Building_*` meshes were modelled at (the
   well 1.25x, the beehive stands 1.2x; see `Village.BUILDING_SCALE`).
8. **Ground is one clean surface.** Terrain is written in a single voxel pass
   (`World/Terrain.luau`), including the market floor (one Brick plaza, a
   Cobblestone lane round it), flush at Y = 0. Do not paint or dig terrain
   afterwards with `Fill*` calls: they voxelise differently and leave dips
   and patchy material blends. There is no water on the map.

## Shop menus

Every place that sells something opens as a market stall: a striped awning in the shop's
colour, its name on a wooden sign, the shopkeeper talking, your coins, and the goods on paper
cards against a plank wall. `src/client/UI/Stall.luau` draws it.

- A window becomes a stall with `Window.open({ stall = { awning = Color3?, figure = "NPC_..." }, ... })`.
  The stalls in the market take both from `src/shared/Config/Shops.luau`.
- Cards are `C.panel({ style = "paper" })`, and a preview stands on `C.shelf(area, colour)`.
- Words use `Theme.Fonts.western` for names and titles, and `Colors.woodText` / `woodTextDim`.
- Buttons are `"woodOn"` (green: yes, buy) and `"wood"` (everything else).

A new catalog category needs no drawing of its own: list it in the shop's `categories`.
Preview: `assets/previews/shop_menus.png`.

## Other menus

No menu is white or see-through. They are all wood and paper, in the art from `UIArt.Kit`:

- `Window.open({ title, subtitle, signWidth, ... })` is a big wooden board with its title on a sign.
- A small menu or a question is `C.panel({ style = "board", sign = "Title", onClose = f })`: paper in a
  wooden frame. Leave out `sign` or `onClose` for a board without them. The padding is built in.
- Buttons on boards are `C.button({ art = true, style = "gold" })` for the main one, `"wood"` for the
  rest and `"danger"` for something you could regret.
- Words are the same as on the shop menus, with `Colors.woodGood` and `woodBad` for good and bad news.

`lune run tests/menus/check.luau` builds each of them and fails if one has a white surface.

## Engine features

- Lighting is set in `default.project.json` (Future, soft shadows, bright
  sky fill, Atmosphere haze, Bloom, gentle DepthOfField). Do not change
  Lighting from scripts.
- Terrain grass blades: `Terrain.Decoration` with `GrassLength` 0.35, set in
  the project file. Only the `Grass` terrain material grows blades, so most
  ground is `LeafyGrass` with `Grass` only in soft patches.
- Trees, bushes, flowers, grass tufts, rocks and lamps are imported mesh
  assets (see `docs/ASSETS.md`), placed through `src/shared/Util/Assets.luau`.
  Never build foliage or flowers out of spheres.
- Built-in particle textures only:
  `rbxasset://textures/particles/sparkles_main.dds`, `fire_main.dds`,
  `smoke_main.dds`.
- Moving parts animate on the client: put them in a sub-Model tagged
  `FV_Spin` (`SpinAxis: Vector3`, `SpinSpeed: number` deg/s) or `FV_Bob`
  (`BobHeight`, `BobPeriod`), with its `WorldPivot` at the rotation centre.
  Tag with `instance:AddTag("FV_Spin")`.

## Performance budget

- Detail parts use `Build.decor` (no collision, query or shadow). Only leaf
  clumps at the top of a canopy and big trunks cast shadows.
- Whole world target: under ~40,000 parts. Spend them near the players
  (market, paths, between plots), not in the far background.
- Lights: `Shadows = false`, Range 8 to 20.
- Particles: low Rate, built-in textures.
