# World 1 Earth

Players see it as "World 1 Earth" (`name` in `src/shared/Config/Worlds.luau`). In the code and these docs it is World 1 for short.

A separate area of the same place, 5,000 studs east of the farm world. You arrive in a
small **hub**, walk through the see-through **Zone 1** barrier, and you are in the **valley**,
where the wild animals live. Wild animals don't appear in the farm world.

## What is there

- **Hub**: a clearing 92 studs across, with a log lodge, a lookout tower and a covered
  wagon. The return portal stands on the side away from the barrier.
- **Valley**: one long valley about 160 studs wide, open to the sky, with cliffs and wooded
  hills on both sides: three zones of meadow, three of jungle, then three of savannah. It
  narrows to a gate with a barrier in front of each zone. The jungle fades into the savannah:
  from the middle of Zone 6 the ground dries from green through olive to gold (`DRY` and
  `DRYNESS` in `World1.luau`) and the plants of both sides stand mixed (`SOFT_START`).
- **Tunnels**: 44 in the valley walls, two looks each in the meadow, the jungle and the savannah. Animals
  walk out of the dark every 5 to 16 seconds until a zone has 16. One that has been there for
  4 to 8 minutes walks back into a tunnel and despawns once it is out of sight, so new ones
  keep coming. It can be chased until it reaches the opening. An animal too big for the
  opening fades as it goes through. Players can't go in. The game makes the lining (`Throat`) black
  (`ValleyKit.blackLining`): in the models its front is grey stone. The admin panel's **Clear spawned
  animals** sends its animals out the same way; pressing it again removes any that are still
  walking.
- **Gold and diamond animals**: a new animal is gold 1 time in 250 and diamond 1 in 1,000, once
  its `wild` switch is on (`Config/Finishes.luau`). They stay twice as long (`STAY_LONGER`).
  Nobody is told when one comes out or where it is: players find it by looking. For each zone
  with players in it that is a gold one about every 2 hours and a diamond one about every 7; more
  often when players catch animals and make room.
- **Abandoned mine**: at the far end, right of the stone lion, half buried. Players dig it out and it takes
  them to World 2 (docs/WORLD2.md, "The way in"). `World1Layout.MINE` says where; `W1Pack_SavannahMine` is
  the model.

| Zone | Length | Look | Animals, weakest first (`Animals.ZONES`) |
|---|---|---|---|
| 1 Clover Meadow | 360 | sunny farmland edge: hay, beehives, stone walls, a windpump | Frog, Duck, Chicken, Rabbit, Turkey |
| 2 Willow Brook | 400 | willows, ponds, reeds, boats, a waterfall | Sheep, Goat, Pig, Llama, Donkey |
| 3 Mossy Ruins | 400 | columns, arches and an old watchtower along a paved road | Emu, Cow, Horse, Ostrich, Buffalo |
| 4 Palm Thicket | 400 | palms, bananas, an explorers' camp | Tree Frog, Toucan, Koala, Sloth, Lemur |
| 5 Lost Lagoon | 400 | mangroves, bamboo, lagoons, a waterfall | Flamingo, Macaque, Giant Tortoise, Crocodile, Hippo |
| 6 Sunken Temple | 400 | giant trees and temple stone, the temple on the west side | Komodo Dragon, Anaconda, Gorilla, Jaguar, Tiger |
| 7 Golden Plains | 400 | tall gold grass and acacias, a thatched village, termite towers, a lookout | Iguana, Armadillo, Vulture, Warthog, Baboon |
| 8 Baobab Springs | 400 | giant baobabs, water holes with papyrus, a safari camp, a waterfall | Meerkat, Zebra, Gazelle, Hyena, King Cobra |
| 9 Red Rock Ridge | 400 | red cliffs, rock paintings, quiver trees, the great stone lion at the end | Giraffe, Cheetah, Rhino, Lion, Elephant |

All nine are open. With `open = false` in `Worlds.luau` a zone sells no tickets and only admins can
walk in. A zone's ticket only goes on sale while every zone before it is open too, because the way in
leads through them.

The music is one theme in three arrangements, for meadow (and the hub), jungle and savannah. It fades from
one to the next at the gates without starting over (`src/client/Music.luau`).

A zone with no player in or near it rests: its animals stand still and none come or go.

The same service (`World1Service.luau`) runs World 2's zones, numbered 10 and up (`src/shared/Valleys.luau`, docs/WORLD2.md).

## Tickets and claiming

- A ticket seller stands in front of every gate, on the right (`World1Layout.SELLERS`, built by
  `Portal.luau`).
- Every zone needs its own ticket, for one trip. Going back towards the hub, and in again on the
  same trip, is free (`TicketService`). The prices in `Worlds.luau` are for one zone each;
  `Worlds.costTo` adds up what it costs to reach a zone.
- **Auto-buy**, a button at the bottom of the screen in World 1 and in the ticket window
  (`UI/AutoTickets`), buys a missing ticket as you walk through the gate if you have the coins. It
  is off until the player turns it on, and is saved.
- Tilly takes back a ticket that isn't used yet for the coins it cost (`RefundTicket`). The price is
  saved with each ticket, so a price change can't be used to earn coins, and a free ticket can't be
  sold. A trip uses free tickets before bought ones.
- Before a ticket is bought for a zone where your stats are below what every animal needs
  (`ZoneNeeds.tooHard`), you are asked if you are sure: in the ticket window, and at the gate with
  auto-buy on, once a trip. The server refuses without that yes.
- Every ticket at Tilly's shows the stats the zone's easiest animal needs, green when you have
  them and red when you don't, and the highest stats in the zone (`WorldUI.openTickets`).
- The trip ends when you walk out through the first barrier, the **Meadow Gate**, or leave any
  other way. Walking out through the gate is what claims an animal you are leading.
- Close to the gate without an animal, you are warned that leaving wastes the ticket. With one
  on the lasso, you are told to take it back to the Meadow Gate.
- Teleporting away (My Farm, Market or a portal) or resetting your character in a zone wastes the
  ticket, so you are asked first (`UI/LeaveWarning`). An animal on the lasso goes home to your farm. In the
  hub nothing is lost, so nothing is asked. A new teleport button should go through `LeaveWarning.check`.

## Setting it up in Studio

1. Import every file in `assets/World1` (**File > Import**), as in [ASSETS.md](ASSETS.md).
2. In the Command Bar: `require(game.ServerScriptService.Server.Fresh).sortAssets()`
3. Then: `require(game.ServerScriptService.Server.Fresh).bake()`, and save the place.

Baking rebuilds the whole world, and then puts back what you changed by hand in
`Workspace.World` ([MAP_EDITING.md](MAP_EDITING.md)).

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
| `assets/blender/world1_mine.py` | Makes the abandoned mine. `world1_mine_view.py` takes pictures of it: buried, half dug and open |

**Moving things**: the swirls in the tunnels turn (`SWIRL_SPEED` in `World1.luau`, tag `FV_Spin`). Models
listed in `FIRES` there burn: their `Glow` part gets flames, embers, smoke and light, and the client
makes it lick and flicker (tag `W1_Fire`).

For other server code: `World1Service.setTicketGate(spend)`, `World1Service.EnteredZone`
and `World1Service.LeftZone` (see the top of the file). The Player attribute `World1Zone`
is 0 in the hub, 1 to 9 in a zone and nil elsewhere.

**Adding a zone**: a line in `World1Layout.ZONES` and its tunnels in `TUNNEL_SPOTS`, a table in
`SCENERY` (`World1.luau`), its animals in `Animals.ZONES` and its ticket in `Worlds.luau`.
