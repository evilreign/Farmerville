# Changing the map by hand

Everything in `Workspace.World` can be moved, turned, resized, recoloured, copied and deleted in
Studio. A bake keeps it: it first compares the world with what the code had built, builds the world
anew, and then does the same changes again (`src/server/MapEdits.luau`). `sortAssets()` and `clear()`
look at the changes too. There is nothing to run by hand: change things with the game stopped, and save.

## Where things go

| For | Put new things in |
|---|---|
| Farmerville | `World > Village > Props` |
| World 1 Earth, about 5,000 studs along X | `World > World1 > Props` |
| World 2 Agartha, about 10,000 studs along X | `World > World2 > Props` |

A copy made with Ctrl+D is in the right folder by itself. A new folder of your own inside `World` works
too. A copy of one of our models that was pasted into Workspace is moved into the world by the next
bake or `sortAssets()`. Other models that lie in Workspace, outside `World`, stay there: a bake doesn't
touch them, but they are in all three places. Anchor what comes from the Toolbox, and look for scripts in it.

## What to leave where it is

Code goes by the place of these: the farm gates, the market stalls, shopkeepers and the spots in front
of them, the trading post, the portals, ticket booths and zone gates, the bull ring, the race track, the
mine, the rocket, the spawn and the boundary walls. Deleted ones come back with the next bake.
The farms, the leaderboards and the suggestion board are only there while the game runs: in Edit mode
their places look empty.

## Good to know

- **Not kept: changes to the terrain.** A bake makes the ground anew.
- A thing is known again by its folder, its name and where the code puts it. When the code later puts
  it somewhere else, or doesn't build it, the change waits (the bake says how many) and comes back when it can.
- Something that was resized, recoloured or taken apart is kept as your copy. A later change of that
  model by code doesn't reach it.
- `snapToGround()` also puts things on the ground that were lifted a little on purpose.
- `handEdits()` says what was changed. `forgetHandEdits()` makes the next bake as the code has it.
  Both run through `require(game.ServerScriptService.Server.Fresh)`.
- Everything is in `ServerStorage.MapEdits`, saved with the place, not in this repository. Don't delete it.
  A live server takes it out as it starts.
- The first `sortAssets()` or `bake()` with this code makes the list of what the code built. What was
  moved before that isn't known, and goes with the next bake, unless `keepAsIs("Market/Decor/Fountain")`
  is run for it: folder and name of the thing. It is then kept as your copy. The fountain is the one that needs it: it
  was given half a turn in the place on December 29. (The farm gates get theirs from the code.)
- On a world with that list (attribute `MapBase`) a server no longer clears plants or puts signs back
  at start. So a new spot for a sign, or a new prop in the place of an old one, needs `sortAssets()`.

Check: `lune run tests/map_edits/check.luau`
