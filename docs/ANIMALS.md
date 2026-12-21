# Farm animals (horses and cows)

The animals are rigged, animated meshes made in Blender, in the same soft
style as the trees. Each colour variant is its own `.glb` file; all variants of
a species share one mesh, one skeleton and one set of animations, so the
animations only need importing once per species.

| Species | Variants (`assets/Animals/`) | Clips (`assets/Animals/Clips/`) |
|---|---|---|
| Horse | `Horse_Bay`, `Horse_Chestnut`, `Horse_Black`, `Horse_Grey` | `Horse_Idle`, `Horse_Walk`, `Horse_Run`, `Horse_Graze` |
| Cow | `Cow_Holstein`, `Cow_Brown`, `Cow_Highland`, `Cow_Belted` | `Cow_Idle`, `Cow_Walk`, `Cow_Run`, `Cow_Graze` |

Previews: `assets/previews/horse_lineup.png`, `horse_motion.png`,
`cow_lineup.png`, `cow_motion.png`.

The walk, run, idle and graze animations are **not** imported into Studio.
They are baked into Luau data in `src/shared/AnimalClips/` (made by
`assets/blender/clips_to_luau.py`), which Rojo syncs like any other code, and
the game poses the animals' bones itself. So there is no Animation Editor
step, nothing to publish, and it works the same in Studio and in a live game.
(The files in `assets/Animals/Clips/` are only for anyone who wants the clips
in another tool; the game doesn't need them.)

## One-time import (about 5 minutes)

`git pull` and connect Rojo first, as in the README.

1. **File > Import** (Ctrl+M / Cmd+M). Select the 8 files in
   `assets/Animals/` (not the ones in `Clips`). You can select them all at once.
2. In the import window:
   - Keep the file name as the model name. The names matter: `Horse_…`, `Cow_…`.
   - Leave the scale at 1 (the files are already 1 stud = 1 m).
   - Keep the rig (bones). If the importer offers to import or upload the
     animation, you can turn that off; it isn't used.
3. Click **Import**. The 8 animals land in Workspace.
4. In the **Command Bar** (View > Command Bar) run:

   ```lua
   require(game.ReplicatedStorage.Shared.Animals).sortImported()
   ```

   This moves the 8 models into `ReplicatedStorage.Assets.Animals` and prints
   how many it moved and how many bones it found. It should say 8. Importing
   a newer version of the files replaces the old models of the same name.
   If you have animals named `Scene` or `Armature` (files from before Dec 21),
   delete them. If it says **NO BONES**, the rig was dropped on
   import: import again and keep the rig.
5. Save the place (`ReplicatedStorage.Assets` is not managed by Rojo, so
   syncing never deletes it).

### See them move

Press **Play**, then in the Command Bar:

```lua
require(game.ReplicatedStorage.Shared.Animals).demo()
```

Every variant appears in a ring about 45 studs in front of you and wanders around:
grazing, idling, walking and now and then running. They are in
`Workspace.AnimalDemo` and vanish when you stop. During Play the Command Bar
runs on the client unless you switch it to **Server** on the Test tab; the
demo works either way (from the client only you see the animals). The Output
window says how many it spawned and where, or why it couldn't.

## Using animals in code (server)

```lua
local Animals = require(game.ReplicatedStorage.Shared.Animals)

local cow = Animals.spawn("Cow_Holstein", CFrame.new(x, groundY, z), someFolder)
Animals.wander(cow, penCentre, 20)              -- graze/walk/run inside a circle
Animals.moveTo(cow, Vector3.new(x2, y2, z2), "Run") -- or move it yourself
Animals.setState(cow, "Graze")                  -- "Idle" or "Graze" when standing
```

The `cframe` you pass is where the hooves stand; the animal faces its
LookVector. Nothing places animals in the world yet; that is up to the pens
and plots code.

## Why they are cheap

- **No per-frame server work.** `moveTo` sets a few attributes once per leg
  (from, to, start time, speed, gait) and snaps the model to the end point
  when the leg is over. `wander` is one sleeping task per animal.
- **Clients do the motion, only nearby.** `src/client/AnimalAnimator.luau`
  slides walking and running animals along their leg and poses their bones
  from the clip data, every frame within 60 studs of the camera, 15 times a
  second out to 160 studs, and not at all beyond that. The server's
  end-of-leg snap keeps far animals in the right place.
- **Light assets.** One mesh (3,000 to 3,800 triangles), one 512 x 512 texture
  and 24 bones per animal. No Animator, no Humanoid, no physics, no
  collisions (they are anchored and `CanCollide` is off).
- **Speeds match the clips.** Each species lists the ground speed of its Walk
  and Run clips (`walkSpeed`, `runSpeed`), and the client scales playback by
  the actual speed so hooves don't slide at other speeds.

## Adding more animals

Follow `assets/blender/ANIMAL_SPEC.md` (same bone names, same four clip names,
facing +Y in Blender, origin at the hooves). Copy `horse.py` or `cow.py` as a
start, run it with Blender's Python (`python assets/blender/<species>.py
--preview` with the `bpy` module, or `blender -b -P`), and add the species with its printed walk/run speeds to `Animals.SPECIES`
in `src/shared/Animals.luau`.

**Project rule: new animals and any future animation work use Roblox's own
animation system** (animations imported into Studio, played through an
`Animator`), not clip data baked into code. The baked approach
(`clips_to_luau.py`, `src/shared/AnimalClips/`) is kept only for the current
horses and cows. Don't extend it to new species.

## Regenerating

```
python assets/blender/horse.py --preview
python assets/blender/cow.py --preview
python assets/blender/name_animal_roots.py  # name each file's root after the file, so Studio names the model
python assets/blender/clips_to_luau.py   # re-bake the clip data the game uses
```

Each run takes about a minute, rebuilds the textures, the variant and clip
files and the previews, and re-imports every file to check the triangle count,
bone names, clips, ground contact and file size.
