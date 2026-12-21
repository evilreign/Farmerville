# Mesh assets (trees, bushes, flowers, grass, rocks, lamps)

The plants, rocks and lamps in the world are real 3D meshes made in Blender, not
shapes built from parts. They live in `assets/` as `.glb` files with their
painted textures baked in. Roblox can't load a mesh from a Git repo, so they
have to be imported into the place once. After that the world builder uses them
everywhere.

## One-time import (about 10 minutes)

1. `git pull`, then connect Rojo as usual (`rojo serve`, then **Connect** in Studio).
2. In Studio: **File > Import**, the **Import** button on the toolbar, or
   **Ctrl+M** (Cmd+M on Mac). Roblox renamed "Import 3D" to just "Import".
   Pick the `.glb` files from
   `assets/Trees`, `assets/Bushes`, `assets/Flowers`, `assets/Grass`,
   `assets/Rocks` or `assets/Lamps`. You can select several files at once.
   - Keep the file name as the model name (the default). The names matter:
     `Tree_…`, `Bush_…`, `Flowers_…`, `GrassTuft_…`, `Rock_…`, `Lamp_…`.
   - Leave **Anchored** on and the scale at 1 (the files are already 1 stud = 1 m).
   - Click **Import**. The models land in Workspace.
3. Repeat until all 31 files are in (9 trees, 6 bushes, 6 flowers, 3 grass tufts,
   4 rocks, 3 lamps).
4. In the **Command Bar** (View > Command Bar) run:

   ```lua
   require(game.ServerScriptService.Server.WorldBuilder).sortAssets()
   ```

   This moves every imported model into `ReplicatedStorage.Assets/<Category>`
   and turns on see-through edges for leaves, petals, grass and lamp glass.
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
inside `Workspace.World` (Creek, Nature, Village, Market, Spawn folders).

```lua
require(game.ServerScriptService.Server.WorldBuilder).bake()
```

- Run it again any time to throw away the baked world and build a fresh one
  (it asks nothing, so save first if you hand-moved things you want to keep).
- When `Workspace.World` is baked, Play uses it as is and only builds the plots.
  Without a bake, the world is built from code at the start of each Play.
- Studio caches scripts in the command bar. After pulling new code, stop and
  reconnect Rojo (or reopen the place) before baking again.
- `require(game.ServerScriptService.Server.WorldBuilder).clear()` removes the
  baked world.

Without imported assets the world still builds, just with no trees, bushes,
flowers, rocks or lamps (there are no stand-in shapes on purpose).

## Making more assets

The Blender scripts that made these are in `assets/blender/` (Blender 4.x/5.x,
run as `blender -b -P trees.py` or with the `bpy` Python module). They create
the meshes, paint the textures in `assets/textures/` and export the `.glb`
files. Previews of every asset are in `assets/previews/`.

Rules for new assets:

- Name the file `<Category prefix>_<Name>.glb`, origin at the bottom centre,
  1 m = 1 stud.
- Name the mesh parts `Trunk`, `Leaves`, `Stems`, `Petals`, `Grass`, `Rock`,
  `Post` or `Glass`. Parts named Leaves/Petals/Grass get no collision and see-through
  edges, and parts named Glass/Bulb/Glow/Flame get a warm light.
- Keep a tree under about 10k triangles and a flower or grass clump under 1k.
