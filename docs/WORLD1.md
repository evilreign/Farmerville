# World 1

A separate area of the same place, 5,000 studs east of the farm world. You arrive in a
small **hub**, walk through the see-through **Zone 1** barrier, and you are in the **valley**,
where the wild animals live. Wild animals don't appear in the farm world.

## What is there

- **Hub**: a clearing 92 studs across, with a log lodge, a lookout tower and a covered
  wagon. The return portal and the ticket seller stand on the side away from the barrier.
- **Valley**: one long meadow about 160 studs wide, open to the sky, with cliffs and wooded
  hills on both sides. It narrows to a gate with a barrier in front of each of its four zones.
- **Tunnels**: 19 in the valley walls, in two looks. Animals walk out of the dark every 5 to
  16 seconds until a zone has 16. One that has been there for 4 to 8 minutes
  walks back into a tunnel and despawns once it is out of sight, so new ones keep coming. It can
  be chased until it reaches the opening. An animal too big for the opening fades as it goes
  through. Players can't go in. The admin panel's **Clear spawned animals** sends its animals out
  the same way; pressing it again removes any that are still walking.

| Zone | Length | Look | Animals, weakest first (`Animals.ZONES`) |
|---|---|---|---|
| 1 Clover Meadow | 360 | sunny farmland edge: hay, beehives, stone walls, a windpump | Frog, Duck, Chicken, Rabbit |
| 2 Willow Brook | 400 | willows, ponds, reeds, boats | Turkey, Sheep, Pig, Goat |
| 3 Mossy Ruins | 400 | columns, arches and standing stones along an old paved road | Cow, Donkey, Llama, Emu |
| 4 Windy Highlands | 400 | pines, boulders, cairns, a watchtower and a waterfall | Horse, Ostrich, Buffalo |

A zone with no player in or near it rests: its animals stand still and none come or go.

## Tickets and claiming

- A barrier asks for a ticket each time you go into a deeper zone. A zone's ticket also covers
  the zones before it, for that trip (`TicketService`). Going back towards the hub is free.
- The trip ends when you walk out through the first barrier, the **Meadow Gate**, or leave any
  other way. Walking out through the gate is what claims an animal you are leading.
- Close to the gate without an animal, you are warned that leaving wastes the ticket. With one
  on the lasso, you are told to take it back to the Meadow Gate.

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
| `src/shared/Config/World1Layout.luau` | Sizes and positions: hub, zones, barriers, tunnels, where the portal and seller go |
| `src/server/World/World1.luau` | Builds the terrain and everything standing on it |
| `src/server/Services/World1Service.luau` | Who is in which zone, tickets at the barrier, the animals |
| `src/client/World1.luau` | Opens the barrier for you if you may pass; the blinking eyes in the tunnels |
| `assets/blender/world1.py` | Makes the assets |

For other server code: `World1Service.setTicketGate(spend)`, `World1Service.EnteredZone`
and `World1Service.LeftZone` (see the top of the file). The Player attribute `World1Zone`
is 0 in the hub, 1 to 4 in a zone and nil elsewhere.

**Adding a zone**: a line in `World1Layout.ZONES` and its tunnels in `TUNNEL_SPOTS`, a table in
`SCENERY` (`World1.luau`), its animals in `Animals.ZONES` and its ticket in `Worlds.luau`.
