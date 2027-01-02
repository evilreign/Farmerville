# Changing the map by hand

There are two ways: in Studio, or in the game itself (at the end of this page).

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
- What was changed in the game itself doesn't show in Studio, and isn't touched by a bake.
  `takeLiveEdits()` does it to the map in Studio too, where it is handwork like any other from then on.

Check: `lune run tests/map_edits/check.luau`

## In the game

Admin menu, page 2, **Move map pieces** (`src/client/Build/MapMode.luau`). Pick a tree, a house or any
other piece, then move it, turn it, raise or lower it, delete it, or put it back where the published map
has it. **Add a piece** opens a window with new ones: tables, shelves and decorations for the market. Nothing can be
resized or recoloured there: that is for Studio.

| | Computer | Touch screen | Gamepad |
|---|---|---|---|
| Pick, put down | click | tap, **Put down** | RT |
| Move | the mouse | **Move**, then look around | LT, then look around |
| Turn | R, Shift+R, a quarter with Q and E | buttons | LB, RB |
| Raise, lower | T, G | buttons | D-pad up, down |
| Steps: fine, medium or big | C | **Steps** | X |
| Exactly on the ground | B | **To the ground** | Y |
| Delete | Delete | button | D-pad right |
| Put back where it was at first | button | button | D-pad left |
| Add a piece, with nothing in hand | N, button | button | Y |
| Let go | X, right-click | **Cancel** | B |
| With nothing in hand: undo, bring back what was deleted, save, leave | Z, buttons | buttons | D-pad left, D-pad right, LT, B |

- A piece follows the ground at the height it had over it, with no corner of its foot in the ground, and
  stops at walls. A short press turns it 1, 5 or 15 degrees and raises it 0.05, 0.25 or 1 stud; held
  down it goes on, slower with finer steps. **Move** off (Hold still) keeps its place meanwhile.
- A piece can be put on top of another: point at the top of a table, or between the boards of a shelf. It doesn't
  move along when the table is moved after that.
- What can be added is the list in `src/shared/MapPieces.luau`, models in `Assets/Props` (the market's are
  `FarmPack_MarketDecor.glb`, [ASSETS.md](ASSETS.md)). At most 300 in one world. An added piece has no first place to go back
  to; **Delete** takes it away. After `takeLiveEdits()` it is in the place file too: delete it in the game, not in Studio,
  or the next server makes it again.
- Everyone in that server sees a change at once. **Save** keeps it for good, and every other running server
  of that world has it within seconds (after five minutes at most). Leaving the game or turning the perks
  off saves too; **Done** asks whether to save or throw it away.
- The same things stay locked as above, and everything else with a prompt or a tag that code uses
  (`src/shared/MapThings.luau`). Locked pieces get a red outline.
- It is in the DataStore `FarmervilleMap_v1`, a key for each world (`src/server/LiveMap.luau`), so
  publishing doesn't touch it. In Studio, Play uses keys of its own, and the published map stays as it is.
- It knows a piece by its folder, its name and where the published map has it. When a later version has
  the piece somewhere else, by code or by hand in Studio, that version wins and the change waits.
- The first farm server of the version after January 2, 2027 takes about three quarters of the crates and baskets of
  produce away, and of the fences with hay, a cart or a trough inside, each with all of that (`tidy` in `LiveMap.luau`).
  Once, as deletions like an admin's: **Bring back deleted** works on them, a piece at a time.
  What an admin had moved by then stays, with the crates within 12 studs of it and the whole fenced spot it is in.
- `takeLiveEdits()`, in Edit mode, needs Game Settings > Security > Enable Studio Access to API Services.

Checks: `lune run tests/live_map/check.luau` (the server), `lune run tests/live_map/screen.luau` (the controls)

## Benches

Players can sit on every bench in `Workspace.World`, also one that was moved, copied or added: `server/Services/BenchService.luau` finds them by
their name (`Bench`, `Prop_Bench`) or their model (`Prop_Bench`) when the game runs, and reads from the bench itself where its back is. The seats
are in a folder of their own, `Workspace.BenchSeats`, so a bench stays an ordinary piece of the map. Check: `lune run tests/benches/check.luau`
