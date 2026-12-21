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
  each clip can be imported into Studio on its own. Project rule: new animals
  and any future animation work use Roblox's own animation system. Only the
  current horses and cows play from baked clip data (`clips_to_luau.py`,
  `src/shared/AnimalClips/`); don't extend that to new species.
- Previews: `assets/previews/<species>_lineup.png` (all variants side by
  side, 1600 x 640) and `assets/previews/<species>_motion.png` (a contact
  sheet: 4 frames of Walk on one row, 4 frames of Run on the next).
  Render with EEVEE at low samples to stay cheap.

## Variants

Variants differ only in colour: the same mesh, rig and animation, with a
different texture. 3 to 4 per species.

## Mesh

- One mesh object named `Body`, one material, one texture (eyes, hooves,
  mane, tail, horns, udder all painted on it). One draw call per animal.
- Soft, rounded, stylized forms that match the trees (`assets/previews/trees_closeup.png`):
  chunky smooth shapes, no sharp edges, no realism. Smooth shading.
- 1,500 to 3,500 triangles. Closed, single-sided, normals outwards.
- Units: 1 m = 1 stud. Origin at the ground between the hooves, ground at
  z = 0 in the rest pose (hooves touch z = 0, never below).
- Facing: the animal looks along **+Y** in Blender (becomes Roblox's forward
  -Z after the glTF Y-up export). Left/right symmetric about x = 0.
- Size: horse about 2.4 studs at the withers / 3.2 at the ears, 3.6 long
  (a little larger than real horses relative to the Roblox R15 character, 5
  studs tall, reads well); cow about 2.2 at the back, 3.4 long, stockier.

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

## Clips (action names, exact)

24 fps, all loop seamlessly (first frame == last frame), in place
(no root motion: the Root bone does not travel; the game moves the model).

| Clip    | Length    | Notes |
|---------|-----------|-------|
| `Idle`  | 3 s (72)  | breathing, small head move, ear flick, tail swish |
| `Walk`  | 1 s (24)  | four-beat walk, head nods with the stride |
| `Run`   | 0.5 to 0.6 s | gallop (horse) / lumbering canter (cow), body pitches, hooves leave the ground |
| `Graze` | 4 s (96)  | head down to the grass, chewing, tail swish |

Hooves on the ground must not slide: report the ground speed (studs per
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
