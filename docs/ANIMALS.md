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

The variant files also contain all four animations. The `Clips` files hold
the same skeleton with exactly one animation each, because the Animation
Editor imports one animation per file.

## One-time import (about 15 minutes)

`git pull` and connect Rojo first, as in the README.

### 1. Import the models

1. **File > Import** (Ctrl+M / Cmd+M). Select the 8 files in
   `assets/Animals/` (not the ones in `Clips`). You can select them all at once.
2. In the import window:
   - Keep the file name as the model name. The names matter: `Horse_…`, `Cow_…`.
   - Leave the scale at 1 (the files are already 1 stud = 1 m) and
     **Anchored** on.
   - The importer sees the skeleton and imports each as a rigged model. Keep
     the rig. If it offers to import the animation too, that's fine either way.
3. Click **Import**. The 8 animals land in Workspace. Leave them there for
   step 2.

### 2. Import the animations (once per species)

1. Open **Avatar > Animation Editor** and click **Horse_Bay** in the
   viewport to pick it as the rig.
2. In the Animation Editor, open the **…** menu, then **Import > From FBX
   Animation** (it accepts `.glb` too; newer Studio builds call it
   **Import from file**). Pick `assets/Animals/Clips/Horse_Walk.glb`.
3. Turn **Looping** on (the loop button next to play).
4. **…** menu **> Save As**, and name it exactly `Horse_Walk`.
5. Repeat for `Horse_Idle`, `Horse_Run` and `Horse_Graze`.
6. Pick **Cow_Holstein** as the rig and do the same for the four `Cow_…` clips.

The names must be `<Species>_<Clip>` exactly. Studio saves them in
`ServerStorage.RBX_ANIMSAVES`.

### 3. Sort everything into place

In the **Command Bar** (View > Command Bar) run:

```lua
require(game.ReplicatedStorage.Shared.Animals).sortImported()
```

This moves the 8 models into `ReplicatedStorage.Assets.Animals` and copies
the 8 saved clips into `ReplicatedStorage.Assets.Animals.Clips`. It prints
which clips are ready. Save the place (`ReplicatedStorage.Assets` is not
managed by Rojo, so syncing never deletes it).

### 4. See them move

Press **Play**, then in the Command Bar (it runs on the server during Play):

```lua
require(game.ReplicatedStorage.Shared.Animals).demo()
```

Every variant appears in a ring 30 studs in front of you and wanders around:
grazing, idling, walking and now and then running. They are in
`Workspace.AnimalDemo` and vanish when you stop.

### 5. Before publishing the game: publish the clips

In Studio, the game plays the saved clips directly. A live game needs real
animation ids:

1. In the Animation Editor, load each saved clip (**…** > **Load**), then
   **…** > **Publish to Roblox**. Copy the id it shows.
2. Paste the ids into `src/shared/Animals.luau`, under the species' `clipIds`:

   ```lua
   Horse = {
       walkSpeed = 1.5,
       runSpeed = 7.5,
       clipIds = {
           Idle = "rbxassetid://1234567890",
           Walk = "rbxassetid://...",
           Run = "rbxassetid://...",
           Graze = "rbxassetid://...",
       },
   },
   ```

Published ids are used first; the saved clips are the fallback.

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
  slides walking and running animals along their leg and plays the clips,
  but only within 160 studs of the camera. Further away it stops the
  animation and does nothing; the server's end-of-leg snap keeps them in the
  right place.
- **Light assets.** One mesh (about 3,000 triangles), one 512 x 512 texture,
  24 bones and an `AnimationController` per animal. No Humanoid, no physics,
  no collisions (they are anchored and `CanCollide` is off).
- **Speeds match the clips.** Each species lists the ground speed of its Walk
  and Run clips (`walkSpeed`, `runSpeed`), and the client scales playback by
  the actual speed so hooves don't slide at other speeds.

## Adding more animals

Follow `assets/blender/ANIMAL_SPEC.md` (same bone names, same four clip names,
facing +Y in Blender, origin at the hooves). Copy `horse.py` or `cow.py` as a
start, run it with Blender's Python (`python assets/blender/<species>.py
--preview` with the `bpy` module, or `blender -b -P`), then add the species
with its printed walk/run speeds to `Animals.SPECIES` in
`src/shared/Animals.luau`. The import steps above are the same, and the
runtime needs no other change.

## Regenerating

```
python assets/blender/horse.py --preview
python assets/blender/cow.py --preview
```

Each run takes about a minute, rebuilds the textures, the variant and clip
files and the previews, and re-imports every file to check the triangle count,
bone names, clips, ground contact and file size.
