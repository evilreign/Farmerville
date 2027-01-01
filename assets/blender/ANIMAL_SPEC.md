# Animal asset spec (shared by every animal script)

Every animal (horse, cow, and any added later) follows this spec so one
Roblox runtime (`src/client/Animals.luau`) can drive them all.

## Files

- Generator: `assets/blender/<species>.py` (lowercase, e.g. `horse.py`), run as
  `/tmp/bvenv/bin/python assets/blender/<species>.py [--preview]` (bpy 5.x module).
  Seeded and reproducible. It may import helpers from `trees.py`
  (e.g. `MeshBuilder`), but does not change other scripts.
- Textures: `assets/textures/<Species>_<Variant>.png`, painted procedurally by
  the script, 512 x 512, soft painterly gradients (no noise, no harsh edges).
- Models: `assets/Animals/<Species>_<Variant>.glb`, e.g. `Horse_Bay.glb`.
  Each holds the skinned mesh, the armature and all clips.
- Clip files: `assets/Animals/Clips/<Species>_<Clip>.glb`, e.g.
  `Horse_Walk.glb`: the same armature and mesh with exactly one action, so
  each clip is imported into Studio on its own. The game plays the clips
  Studio imports through a normal Animator (project rule: Roblox's own
  animation system, never animation data baked into code). After exporting,
  run `python assets/blender/name_animal_roots.py` so each file imports
  under its own name.
- Previews: `assets/previews/<species>_lineup.png` (all variants side by
  side, 1600 x 640) and `assets/previews/<species>_motion.png` (a contact
  sheet: 4 frames of Walk on one row, 4 frames of Run on the next).
  Render with EEVEE at low samples to stay cheap.

## Variants

Variants differ only in colour: the same mesh, rig and animation, with a
different texture. 3 to 4 per species.

Dinosaurs have a scaly hide on a 2048 x 2048 texture: see `DINOSAUR_SKIN.md`.

## Mesh

- One mesh object named `Body`, one material, one texture (eyes, hooves,
  mane, tail, horns, udder all painted on it). One draw call per animal.
- Soft, rounded, stylized forms that match the trees (`assets/previews/trees_closeup.png`):
  chunky smooth shapes, no sharp edges, no realism. Smooth shading.
- 1,500 to 4,500 triangles. Closed, single-sided, normals outwards.
  Furry animals may go to 6,500 for real tufts of fur (`fur_tufts.py`, used by the baboon).
- Units: 1 m = 1 stud. Origin at the ground between the hooves, ground at
  z = 0 in the rest pose (hooves touch z = 0, never below).
- Facing: the animal looks along **+Y** in Blender (becomes Roblox's forward
  -Z after the glTF Y-up export). Left/right symmetric about x = 0.
- Size: real size next to a Roblox R15 player (about 5.2 studs tall).
  Horse about 4.7 studs at the withers, 6.5 at the ears, 8.2 nose to tail;
  cow about 4.2 at the back, 4.85 to the horn tips, 6.85 nose to rump.

## Armature (exact bone names, shared by all four-legged animals)

Object named `Armature`. Deform bones only, 4 or fewer weights per vertex,
weights normalized. Rest pose = standing.

```
Root                      at the origin, on the ground
└─ Hips
   ├─ Spine
   │  └─ Chest
   │     └─ Neck
   │        └─ Head
   │           ├─ EarL
   │           └─ EarR
   │     ├─ LegFL_Upper ─ LegFL_Lower ─ LegFL_Hoof
   │     └─ LegFR_Upper ─ LegFR_Lower ─ LegFR_Hoof
   ├─ LegBL_Upper ─ LegBL_Lower ─ LegBL_Hoof
   ├─ LegBR_Upper ─ LegBR_Lower ─ LegBR_Hoof
   └─ Tail1 ─ Tail2 ─ Tail3
```

(Front legs are children of `Chest`, back legs and tail children of `Hips`.)
23 bones. A species may add a few extra bones (horse and cow add `Jaw` under `Head`) but must keep all
of these names.

## Other body plans

**Four-legged animals of any size** (sheep, goat, pig, buffalo, donkey,
llama, rabbit, frog) use the armature above. A species may leave out bones
it doesn't have (a frog has no ears or tail) and may add a few (`Jaw`,
`Hump`, extra tail or ear bones). `Root`, `Hips` and `Head` are always
required: the game uses Hips -> Head to find which way the animal faces.
Hopping animals keep the same names; their back legs are just long.

**Birds** (chicken, duck, turkey, ostrich, emu) use this armature:

```
Root                      at the origin, on the ground
└─ Hips
   ├─ Spine
   │  └─ Chest
   │     ├─ Neck ─ Neck2 ─ Head ─ Jaw (lower beak)
   │     ├─ WingL_Upper ─ WingL_Lower
   │     └─ WingR_Upper ─ WingR_Lower
   ├─ LegL_Upper ─ LegL_Lower ─ LegL_Foot ─ LegL_Toe
   ├─ LegR_Upper ─ LegR_Lower ─ LegR_Foot ─ LegR_Toe
   └─ Tail1 ─ Tail2
```

(Long-necked birds may add `Neck3`.) Bird knees bend so the lower leg
(tarsus) angles back-down from the ankle joint, like a real bird.

**Variants with a different body** (bull for the cow, hog for the pig) share
their species' armature and clips exactly (same bone names and nearly the
same rest pose) so the species' clips play on them; only the mesh and
texture differ. They are exported as variant files of that species
(`Cow_Bull.glb`, `Pig_Hog.glb`).

## Sizes next to a Roblox player (5.2 studs)

Small animals are a little bigger than life so they read well in a game.

| Species | Size (studs) |
|---|---|
| Chicken | 1.8 to the top of the comb |
| Duck | 1.6 to the top of the head |
| Turkey | 2.8 to the top of the head |
| Rabbit | 1.3 at the back, ears up about 2.1 |
| Frog | 0.9 tall sitting, 1.5 long |
| Sheep | 3.0 at the back, 4.3 long |
| Goat | 2.4 at the back (short-legged, stocky), 3.9 long, horns to about 3.45 |
| Pig | 2.7 at the back, 4.6 long; Hog (boar) 3.2 at the back, tusks |
| Buffalo (American bison) | 5.6 at the hump, 8.6 long |
| Bull | about 4.7 at the back, 7.4 long, big horns, no udder |
| Donkey | 4.0 at the withers, ears about 6.1 |
| Llama | 4.6 at the back, 6.9 to the ear tips |
| Ostrich | 7.8 to the top of the head, 4.4 at the back |
| Emu | 5.4 to the top of the head |
| Tree frog | 1.2 tall sitting, 1.8 long |
| Toucan | 1.9 to the top of the head, 2.4 long |
| Koala | 2.6 to the ear tips, 2.8 long |
| Sloth | 1.9 to the top of the head, 3.1 long |
| Lemur | 2.4 to the ear tips, 3.7 to the tip of the raised tail |
| Flamingo | 5.5 to the top of the head |
| Macaque | 3.4 to the top of the head, 4.4 long with its tail |
| Giant Tortoise | 3.25 to the top of the shell, 6.65 long, 3.5 wide |
| Crocodile | 2.8 tall, 14.4 long |
| Baby Crocodile | 0.8 tall, 4.6 long (asset only, not in the game yet) |
| Hippo | 5.9 tall, 13.8 long (the file is 4.4 by 10.2; the game stands it 1.35 times as big, `scale` in `Animals.SPECIES`) |
| Iguana | 1.4 to the top of the crest, 5.8 long with its tail |
| Armadillo | 1.7 to the top of the shell, 5.1 long with its tail |
| Vulture | 3.1 to the top, hunched, 3.3 long |
| Warthog | 3.0 to the mane, 5.1 long, tusks and a tufted tail |
| Baboon | 3.5 to the top of the head, 4.5 long |
| Giraffe | 15 to the top of the horns, 10 long |
| Cheetah | 3.7 to the ear tips, 6.75 long with its tail |
| Rhino | 7.2 at the hump, 13.6 long with its horn |
| Lion | 5.4 to the top of the mane, 9.5 long with its tail; Lioness 4.8 |
| Elephant | 12 tall, 16.3 long with its tusks, 6.8 wide with the ears |

## Eyelids (every species)

Four extra deform bones, children of `Head`: `LidL`, `LidR` (upper lids) and
`LidLowL`, `LidLowR` (lower lids), L = the animal's own left (-X in Blender),
pivoting at (or just behind) each eye. Each eye gets an upper and a lower
lid in the same Body mesh and texture, weighted 100% to its lid bone
(nothing else is weighted to the lid bones). The lid must read against both
the face and the eye on every colour: a contrasting tone (lighter on dark
coats and dark eye patches, a different hue where the face is a strong
colour, like the turkey's red) with a dark lash line on a smooth free edge.
At rest the lids are hidden (tucked under the skin or a socket rim) and the
eye looks unchanged. About 200 to 340 triangles.
Shared builders: `equine_lids.py` (horse, donkey), `sheep_goat_pig_lids.py`,
the lid kit in `rabbit.py` (rabbit, frog, llama), `bird_common.py` (all
birds), `zone6_common.py` (the jungle and savannah animals), and the lid code in
`cow.py` / `buffalo.py`.

Only `Squint` and `Blink` key the lid bones, and they key nothing else, so the game
can play them over the other clips. `blink.py` makes `Blink` from `Squint`; run it again after a change to the
head, the eyes, the lids or `Squint`. Run `split_lid_channels.py` after every export to
enforce that (some exporter settings add constant channels for every bone).

## Clips (action names, exact)

24 fps, all loop seamlessly (first frame == last frame) except `Startle`, `Squint` and `Blink`, in place
(no root motion: the Root bone does not travel; the game moves the model).

| Clip    | Length    | Notes |
|---------|-----------|-------|
| `Idle`  | 3 s (72)  | breathing, small head move, ear flick, tail swish |
| `Walk`  | 1 s (24)  | four-beat walk, head nods with the stride |
| `Run`   | 0.5 to 0.6 s | gallop (horse) / lumbering canter (cow), body pitches, hooves leave the ground |
| `Graze` | 4 s (96)  | head down to the grass, chewing, tail swish |
| `Startle` | 1 to 1.5 s, NOT looped | chase start: horse rears up on its hind legs; cow jumps and tosses its head. Starts and ends in the neutral standing pose |
| `Squint` | 2 s (48), NOT looped | chase standoff: lids ease shut over frames 0-30 into a menacing squint (the upper lid comes down from the top with a level edge over about 60% of the eye's height, 50% on the horse and donkey, inner corner a little lower; a slit of pupil must still show; the lower lid rises 15-20%; the head stays still), frames 30-48 hold still; keys only the 4 lid bones |
| `Blink` | 0.33 s (8), NOT looped | the lids shut all the way by frame 2 and are open again at frame 8; keys only the 4 lid bones; made by `blink.py`, not by the species' script |
| `Flee`  | 0.45 to 0.55 s | flat-out run for the chase: longer, more extended stride than Run, ears pinned back, tail streaming, more body stretch |
| `Struggle` | about 1 s | while the player hangs on: bucking, kicking out behind, head thrashing, in place |
| `Exhausted` | 3 s (72) | after being caught: head low, heavy breathing (big flank and chest motion), weight shifting |

Feet on the ground must not slide (for hoppers, the feet stay planted between hops): report the ground speed (studs per
second at the clip's normal playback rate) for Walk and Run so the game can
match movement speed. Print them at the end of the run and write them in the
script's docstring.

## Export (glTF binary)

`bpy.ops.export_scene.gltf(export_format="GLB", export_yup=True,
export_apply=False, export_skins=True, export_animations=True,
export_animation_mode="ACTIONS", export_force_sampling=True,
export_def_bones=True, export_materials="EXPORT", export_image_format="AUTO")`
(adjust parameter names for the installed version if needed). Make sure all
actions end up in the variant files and exactly one in each clip file.

## Checks the script must run after export

Re-import every exported file and print a table: file, triangles, bone
count, action names with frame ranges, min Z of the mesh in rest pose
(must be within 0.02 of 0), size, KB. Fail loudly if a bone name from the
list is missing, if an action is missing, or if a file is over 1.5 MB.
Also evaluate the Walk and Run actions at several frames and check the
lowest hoof stays at roughly z = 0 for walk (never below -0.05).
