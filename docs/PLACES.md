# Places

Farmerville and every world have a Roblox place of their own in the one experience, so a server
(and a phone) only has the world that its players are in. `src/shared/Config/Places.luau` has the
place id of each world. **A world without an id there is still in the farm's place**, as all of
them used to be, so the code can be published before the places are ready.

| World | Place | What it holds |
|---|---|---|
| 0, Farmerville | the start place, 80522668374362 | the market, the farms, the training grounds |
| 1, World 1 Earth | 132274143478832 | the hub and Zones 1 to 9 |
| 2, World 2 Agartha | 73211376513007 | the cave, from the mine to the rocket |

## One file

All places are published from the same Studio file, with all worlds in it. When a server starts it
looks at its place id and takes the other worlds out (`WorldBuilder.keepOwnWorlds`), with every spawn but its own, and
clears their terrain (`clearOtherLand`): Roblox shows distant land however far players stream. In Studio every world is there and nobody
is teleported. To see a place as its server does, set the number attribute `TestWorld` (0, 1 or 2)
on Workspace before Play, and remove it before saving. Going from place to place only works in the
published game. Things that were added by hand straight into `World`, or in a new folder in it, go by where they stand.

## Setting it up, once

1. Make the places in the Farmerville experience, "World 1 Earth" and "World 2 Agartha".
2. In the Creator Hub, for both: 10 players a server, and access only from the same experience.
3. Put their ids in `Places.IDS` (World 1 and 2: done), sync, save.
4. Publish as below. **Never publish the farm with an id in it before that world's place has this
   file**: the portal would bring players to an empty place.
5. Restart all servers, so that nobody stays on the old version.

## Every publish

The same file goes to each place, **the farm last**: File > Publish to Roblox As, World 1; again,
World 2; again, Farmerville. Studio stays connected to the place that was published last, so the
farm last also leaves the file where it belongs. Admin menu > Restart all restarts all three.

## How a trip goes

- `TravelService.travel` checks who may go. For a world in another place, `PlaceTravel.go` saves the
  farm and teleports. The next server waits until the last one has written its final save
  (`PlayerData`, "One server at a time").
- The server: a private server goes on as the same private server. Else home is the farm server they
  came from, and a world is the server where the others from their farm server went last
  (MemoryStore). If that one is full or gone, any other.
- Their Roblox friends in the server they leave see where they went, with their picture
  (`client/UI/FriendTravel.luau`).
- If Roblox can't move them, they stay, hear why, and can go on playing.
- Time in a world is not time away: the farm catches up at full speed for it (`tripSeconds`). The
  morning's 2x bonus isn't counted in.
- An animal on the lasso that goes home without its player walking out of the gate is marked
  `homeward`. It is put in the barn, and can be named, as soon as they are on their farm.
- Admin perks stay on. A ticket that is in use ends with the trip, as before.
- Somebody who joins a friend straight into a world they haven't unlocked, or before they finished
  the tutorial, is sent to the farm.
- Dying in a world brings you back to the start of that world, not to your farm.
- Trades and admin visits only work with players in the same server, so in the same world.

## A new world

Build it in this file as `World<n>` with a `World<n>Layout`, make its place, and follow the setup
above from step 2.

Checks: `lune run tests/places/check.luau`, `lune run tests/places/worlds.luau`

## How long a trip takes

Roblox's own part is starting a server, when there is none, and sending the player what is in
`ReplicatedStorage`; both grow with the place file. So:

- A live server takes out what only Studio needs before players get it (`server/StudioLeftovers.luau`).
- Keep `ServerStorage.RBX_ANIMSAVES`, the Animation Editor's own copies, small: every new server
  loads all of it. The clips are in `ReplicatedStorage.Assets.Animals.Clips` too; to edit one, copy it
  back in (docs/ANIMALS.md, "Editing an animation").
- Our own waits: `ARRIVE_LIMIT` and `ARRIVE_PICTURES` in `client/Loading.luau`. The console (F9)
  shows after every join how long each part took, in a line that starts with `[Loading]`.
