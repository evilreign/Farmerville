# World 1

A separate area of the same place, 5,000 studs east of the farm world. You arrive in a
small **hub**, walk through the see-through **Zone 1** barrier, and you are in the **meadow
valley**, where the wild animals live. Wild animals no longer appear in the farm world.

## What is there

- **Hub**: a clearing 92 studs across (the market and its lane are 140), with a log lodge,
  a lookout tower and a covered wagon. The return portal and the ticket seller stand on
  the side away from the barrier.
- **Barrier**: going in takes one Zone 1 ticket. Coming back is free, and is the moment an
  animal you are leading becomes yours.
- **Meadow**: about 160 studs wide and 720 long, open to the sky, with cliffs and wooded
  hills on both sides. Invisible walls stop players climbing out.
- **Tunnels**: eight in the valley walls, four each side. Animals walk out of the dark
  every 5 to 16 seconds until there are 20 in the meadow. One that has been there for 4
  to 8 minutes with nobody near it strolls back into a tunnel, so new ones keep coming.
  Players can't go in.

Species and how often they appear are in `World1Service.MEADOW`. Ostriches and emus are
left out for now: they aren't meadow animals.

## Setting it up in Studio

1. Import the 14 files in `assets/World1` (**File > Import**), as in [ASSETS.md](ASSETS.md).
2. In the Command Bar: `require(game.ServerScriptService.Server.Fresh).sortAssets()`
3. Then: `require(game.ServerScriptService.Server.Fresh).bake()`, and save the place.

Baking rebuilds the whole world, so anything you moved by hand in `Workspace.World` goes
back to where it was. If you'd rather keep a world you baked earlier, skip step 3: the
game then builds World 1 each time it starts.

To look around before the portal is in, press Play and run this in the Command Bar (on
the client):

```lua
game.Players.LocalPlayer.Character:PivotTo(CFrame.new(5000, 5, 14))
```

## Files

| File | What |
|---|---|
| `src/shared/Config/World1Layout.luau` | Sizes and positions: hub, barrier, valley, tunnels, where the portal and seller go |
| `src/server/World/World1.luau` | Builds the terrain and everything standing on it |
| `src/server/Services/World1Service.luau` | Who is in which zone, tickets at the barrier, the animals |
| `src/client/World1.luau` | Opens the barrier for you if you may pass; the blinking eyes in the tunnels |
| `assets/blender/world1.py` | Makes the assets |

For other server code: `World1Service.setTicketGate(spend)`, `World1Service.EnteredZone`
and `World1Service.LeftZone` (see the top of the file). The Player attribute `World1Zone`
is 0 in the hub, 1 in Zone 1 and nil elsewhere.

Zones 2 and 3 aren't built. The valley can carry on north from
`World1Layout.VALLEY_END_Z`.
