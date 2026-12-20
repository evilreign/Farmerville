# Farmerville art style

Goal: as close to a photoreal Unreal Engine 5 look as Roblox allows, without lag.
Everything in the world (nature, village, pavilion, barns, items) follows the
same rules below so it all looks like one place.

## The look

A warm late-afternoon meadow village. Soft golden sunlight, long soft shadows,
light haze in the distance, lush layered greenery, hand-built timber and stone.
Think storybook-realistic: real materials and proportions, slightly saturated
colour, lots of small detail and variation. No neon colours, no flat plastic,
no pure white or pure black.

## Engine features we rely on

- `Lighting.Technology = Future` (real-time shadows from every light, specular).
- 2022 PBR materials (`MaterialService.Use2022Materials = true`). Every part uses
  a real material: `Wood`, `WoodPlanks`, `Brick`, `Cobblestone`, `Slate`,
  `Concrete`, `Granite`, `Limestone`, `Sandstone`, `Basalt`, `Rock`, `Pebble`,
  `Fabric`, `Metal`, `CorrodedMetal`, `DiamondPlate`, `Glass`, `Ice`, `Marble`,
  `Grass`, `LeafyGrass`, `Ground`, `Mud`, `Salt`, `Plaster`, `Pavement`,
  `Cardboard`, `Leather`, `Carpet`, `ClayRoofTiles`, `RoofShingles`,
  `CeramicTiles`, `Rubber`, `Foil`.
  Use `SmoothPlastic` only for paint-like surfaces that are very small, and
  `Neon` only for glowing magical parts (Mythic items, lamp filaments).
- Terrain with grass decoration (animated grass blades) for the meadow.
- Atmosphere, Bloom, SunRays, ColorCorrection, DepthOfField, Clouds.
- `PointLight` / `SpotLight` / `SurfaceLight` for lamps and windows (warm,
  `Color3.fromRGB(255, 196, 128)`), with `Shadows = false` unless the light is a
  major one (Future lighting makes shadowed lights expensive).
- Built-in particle textures only (no uploaded assets):
  `rbxasset://textures/particles/sparkles_main.dds`,
  `rbxasset://textures/particles/fire_main.dds`,
  `rbxasset://textures/particles/smoke_main.dds`, and `Fire`/`Smoke`/`Sparkles`.
- `Beam` and `Trail` with default textures for light ribbons and water sheen.

We cannot upload meshes or images from this repo, so all shapes are built from
parts (blocks, wedges, corner wedges, cylinders, balls) using
`src/shared/Util/Build.luau`.

## Layering and detail (what makes it look high definition)

- Never one box where three would read better. Walls get a base course
  (stone plinth), the wall body, corner posts, and trim boards. Roofs get a
  rafter overhang, fascia boards and stepped shingle rows. Floors get
  boards or flagstones with slight colour variation.
- Bevel edges with thin trim parts and small wedges so silhouettes are not blocky.
- Vary colour per part with `Build.vary(color, rng)`: planks, stones, leaves and
  flowers should never be one identical colour.
- Slight random rotation (1 to 4 degrees) on organic or hand-made parts
  (stones, logs, posts, leaves) so nothing looks machine-perfect.
- Ground contact: put something where objects meet the ground (stone footings,
  tufts of grass, dirt patches, moss) so they sit in the world.
- Aged surfaces: darker colour at the base of walls, moss on stone,
  `CorrodedMetal` on old iron, lighter sun-bleached wood on top rails.

## Palette (base colours; vary them)

| Use | RGB |
|---|---|
| Weathered oak | 139, 104, 72 |
| Dark timber beams | 86, 62, 44 |
| Barn red | 142, 52, 40 |
| Cream trim / plaster | 236, 226, 204 |
| Fieldstone | 150, 144, 132 |
| Slate roof | 74, 80, 88 |
| Shingle roof (warm) | 112, 78, 58 |
| Terracotta | 186, 98, 62 |
| Wrought iron | 46, 46, 50 |
| Brass / gold trim | 212, 168, 78 |
| Meadow grass | 104, 140, 60 |
| Deep leaf green | 62, 102, 46 |
| Light leaf green | 124, 162, 72 |
| Path cobble | 132, 124, 112 |
| Warm lamp light | 255, 196, 128 |

Rarity accents for items (use sparingly, as trims or glows):
Common none, Uncommon green-painted wood or copper, Rare polished stone and
blue-grey slate, Epic deep purple paint, ornate iron, Legendary gold trim and
marble, Mythic glowing `Neon` / `Glass` / `ForceField` parts in pink, cyan and
violet with soft PointLights and sparkles.

## Performance budget (so it stays smooth)

- Mark small detail parts `Build.decor(part)` (or `decor = true`): no collision,
  no raycast, no shadow. Only the parts a player walks on or bumps into collide.
- Part counts: small item 10 to 60 parts, large item up to 150, barn top tier
  up to about 900, a tree 8 to 25 parts, whole world under about 40,000 parts.
- Lights: at most 2 per item, `Shadows = false` unless it is a large light.
  `Range` 8 to 20.
- Particles: `Rate` under 20 per emitter, only on Epic and above items or key
  world features (fountain, chimneys).
- Repeat identical sizes where possible (Roblox instances identical parts
  efficiently), then vary colour and rotation rather than size.
- Anything that moves (windmill sails, water wheels, floating isles, balloons)
  is animated on the client only. Put the moving parts in a sub-Model, tag it
  with CollectionService tag `FV_Spin` (attributes `SpinAxis: Vector3` in the
  sub-model's local space and `SpinSpeed: number` degrees per second) or
  `FV_Bob` (attributes `BobHeight: number` studs and `BobPeriod: number`
  seconds). Set the sub-model's `WorldPivot` to its rotation centre. The client
  animator handles the rest.
