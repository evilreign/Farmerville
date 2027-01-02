# Client/server contract

The server creates `ReplicatedStorage.Remotes` at startup with:

| Name | Type | Direction | Payload |
|---|---|---|---|
| `Request` | RemoteFunction | client → server | `Request:InvokeServer(action: string, payload: table?) -> Result` |
| `StateChanged` | RemoteEvent | server → client | `(state: PlayerState)` sent on join and whenever anything changes |
| `Notify` | RemoteEvent | server → client | `(message: string, kind: "info" \| "success" \| "error")` |
| `CrateOpened` | RemoteEvent | server → client | `({ userId, crateId, itemId, at })` a crate opens at the CFrame `at`: to whoever opens it and everybody within 140 studs, for the show (`client/CrateShow.luau`) |
| `AnimalClaimed` | RemoteEvent | server → client | `(AnimalRecord)` when a caught animal goes into the bag (at the Zone 1 barrier, or straight after a catch outside World 1); the client opens the naming screen |
| `Celebration` | RemoteEvent | server → every client | `({ userId, kind: "speed" \| "strength" \| "rebirth", level, training? })` someone levelled up or was reborn; `training`: in a minigame |
| `Trade` | RemoteEvent | server → client | `{ kind = "ask", userId, name, displayName, seconds }`, `{ kind = "askOver", userId }`, `{ kind = "view", view: Trading.View }` whenever the trade changes, `{ kind = "over", done, message, got? }` |
| `RocketLaunch` | RemoteEvent | server → every client | `({ userId, trip })` someone goes aboard the rocket in World 2; `trip`: it takes them to World 3. Each client shows the launch itself (`client/RocketShow.luau`) |

Every `Result` is a table with `ok: boolean` and, when `ok` is false, `error: string`
(a short sentence safe to show to the player). Extra fields per action are listed below.

## PlayerState

```lua
{
  coins = number,
  inventory = { [itemId] = count },   -- unplaced items (incl. fence sections) and food portions
  feedOpen = { [itemId] = units },     -- what is left in opened bags of feed
  plotId = number?,                    -- 1..12, nil if no free plot
  landTier = number,                   -- 1..11 (Progression.LAND_TIERS)
  barnTier = number,                   -- 1..11 (Progression.BARN_TIERS)
  crates = { [crateId] = count }, -- bought and not opened yet
  crateShop = { endsAt = number, stock = { [crateId] = count } }, -- the crates Diana has left for you (missing = sold out); endsAt is os.time() seconds
  animals = { AnimalRecord },          -- every owned animal (Shared/AnimalInfo.luau); placed = nil means in the bag, placed.loose = it ran off
  hotbar = { ["1"] = ref, ... },       -- what the player keeps in the numbered bar's slots (Config/Hotbar.luau)
  newItems = { [ref] = true },         -- in the inventory and not looked at yet; refs as in hotbar (Shared/NewItems.luau)
  index = { [variant] = { [section] = count } }, -- caught so far, by section: the sizes, "Gold" and "Diamond" (Shared/AnimalIndex.luau)
  newIndex = { [ref] = true },         -- found for the index and not looked at yet; a ref is a section and a variant ("Gold/Horse_Bay")
  goods = { [key] = count },           -- what the animals gave; keys in Config/Goods.luau ("cow_milk", "cow_milk:Big", "cow_milk:Gold", "cow_milk:Big:Gold")
  goodsAt = { [key] = number },         -- os.time() when the last one of each was collected (missing = before this was kept)
  levels = { speed = L, strength = L }, -- L = { level, xp, needed, limit }; level is the Speed or Strength the chase uses
  trainingBoost = { speed, strength }, -- what gear and rebirths multiply training XP by, together
  orders = { window, endsAt, list = { { buyer, items = { { key, count } }, pay, done } }, shown?, shown2?, slots }, -- the order board (docs/ORDERS.md). endsAt is os.time() of the next one; the keys are good ids, never sized; pay is before the rebirth bonus and any size or finish bonus; shown and shown2 are the goods keys being advertised, size and finish included, slots how many can be at once (1 or 2)
  upgrades = { bucket, well, pasture, lasso, boots, race, bull }, -- tiers (Config/Upgrades.luau); pasture is no longer sold
  rebirth = { count, ready, reason?, trainingMultiplier, coinMultiplier }, -- reason: what is missing when not ready
  isAdmin = boolean,                   -- on the list in src/server/Admins.luau with the perks on: allow flying and the other perks
  adminPanel = boolean,                -- on that list, perks on or off: show the admin panel
  tickets = { ["<world>_<zone>"] = count }, -- zone tickets, at most Worlds.MAX_TICKETS for each world
  ticketsPaid = { ["<world>_<zone>"] = { price } }, -- what they cost, without the free ones; the last is refunded first
  freeTicket = boolean, -- no coins, tickets or earning animal: Zone 1 is free (TicketService.isStuck)
  autoTickets = boolean, -- auto-buy at the zone gates
  ticketsOnSale = { ["<world>_<zone>"] = boolean }, -- the zone is open and its barrier is built
  worlds = { ["<world>"] = boolean },  -- where the portal can go, for this player (string keys; "0" is the farm world)
  unlocks = { [name] = true },         -- Worlds.UNLOCKS: "mine" is dug out, "world2" is linked
  mineOpen = boolean,                  -- this player may dig out and enter the abandoned mine (docs/WORLD2.md)
  tutorial = { step, replay? },         -- the tutorial step the player is at, or "done" (docs/TUTORIAL.md)
  isStudio = boolean,                  -- true when running in Studio (show dev tools)
}
```

## Actions

| action | payload | extra result fields |
|---|---|---|
| `BuyItem` | `{ itemId, quantity }` | – (not landscaping or decorations: those only come out of crates) |
| `BuyCrate` | `{ crateId }` | – (one of it must be left for you). The crate goes to your crates, and into your arms if they are free |
| `HoldCrate` | `{ crateId? }` | – carries one of your unopened crates; without an id, puts it away |
| `OpenCrate` | `{ crateId }` | `itemId`: takes the crate and gives one of that item, then `CrateOpened` |
| `Place` | `{ itemId, cframe }` world CFrame of the model pivot | `uid` |
| `PlaceFence` | `{ itemId, a: Vector3, b: Vector3 }` world points (Y ignored) | `uids` (server splits the run into sections of at most 8 studs and uses one fence item per section). `Place`, `Move` and `PlaceFence` refuse what would go through the barn (`Shared/BarnWalls`); paths are let through |
| `Move` | `{ uid, cframe }` — `uid = "barn"` moves the barn, refused while `Progression.BARN_MOVES` is off | – |
| `MovePen` | `{ uid, cframe }`: a fence of a closed pen, and where that fence goes | `moved`. The whole pen goes along (`Shared/PenGroup`): fences, what stands inside, its paths and its animals. All or nothing |
| `Store` | `{ uid }` puts a placed item back in the inventory (not the barn) | – |
| `StoreFences` | `{ uid, count?, check? }` puts a fence and all that hang together with it in the inventory, except those that still have to keep an animal in. Refused when `uid` itself has to, or when `count` isn't how many would go. With `check: true` nothing is stored | `stored`. With `check`: `uids` that would go, and `kept`, how many would stay. Refused for animals: `animals`, how many are in the way |
| `SetGate` | `{ uid, gate: boolean }` makes a fence section a gate, or plain fence again. Refused when a closed pen would be left without a way in | – |
| `UpgradeLand` | `{}` refused while land comes with rebirths (`Progression.BY_REBIRTH`) | – |
| `UpgradeBarn` | `{}` the same | – |
| `BuyUpgrade` | `{ id, tier }` a line in `Config/Upgrades.luau` and the tier being bought, which must be the next one | `tier` |
| `GetEnclosure` | `{ uid }` of any fence section on your own farm; refused for someone else's, except for admins with their perks on | `enclosed: boolean, units: number, yardUnits: number` (above 0: joined to the barn, and `units` is both together)`, used: number` (space its animals take up)`, sections: number, tier: number, fenceName: string, supportsRarity: string` |
| `GetBarn` | `{}` your own barn | `tier: number, floorUnits: number` (space on each floor)`, yardUnits: number` (of the pens joined to the barn; above 0 it is all one space)`, groundUsed: number, loftUsed: number` |
| `TeleportHome` | `{}` | – (moves the character to the front of its own plot; a rider in Farmerville with their animal and passengers, also with `TeleportToShop`). Refused during a chase, like `TeleportToShop` and `UsePortal` (`TravelService.blocked`) |
| `TeleportToShop` | `{ shopId }` — a `Shops.luau` id, or `"square"` for the spawn on the market lane | – (moves the character 3 studs above the ground in front of that stall, facing the NPC; uses `Workspace.Market.ShopSpots[shopId]`, falling back to a point on the market lane) |
| `DevAddCoins` | `{}` Studio only, +100,000 coins | – |
| `AdminSpawnAnimals` | `{}` admins only, 100 wild animals around you (at most 300 at once) | `count` |
| `AdminSpawnSized` | `{ class, finish? }` admins only, one random wild animal in front of you: `Normal`, `Big`, `Huge` or `Gigantic`, and `Gold` or `Diamond` (of a kind whose look is imported) | `label, size, distance` |
| `AdminSpawnExact` | `{ variant, size, finish?, count? }` admins only, exactly this wild animal in front of you: `variant` such as `Horse_Bay`, `size` 1 to 25 in steps of 0.01, `finish` `Gold` or `Diamond` if its look is imported, `count` 1 to 10 | `label, size, count, distance` |
| `AdminVisit` | `{ userId }` admins only, puts you beside that player, in any world, on a farm or riding. Refused during your own chase or training | `name` |
| `AdminBring` | `{ userId }` admins only, puts that player beside you. Refused while they are in a chase or training, or when you are in a world that isn't open to them. An animal on their lasso or under them goes home; being brought into a World 1 zone costs no ticket, and one whose trip it ends comes back | `name` |
| `AdminClearIndex` | `{}` admins only, shows you an empty animal index while your perks are on; the real one is kept | – |
| `AdminFillIndex` | `{}` admins only, shows you an index with every animal caught at every size, in gold and in diamond, while your perks are on; the real one is kept | `count` |
| `AdminClearAnimals` | `{}` admins only, removes those animals | `count` |
| `Rebirth` | `{ confirmed = true }` both stats must be at the level limit; resets both levels | `rebirths` |
| `AdminLevelUp` | `{}` admins only, one level up in both stats, up to the limit | `speed, strength` |
| `AdminFindLevels` | `{ userId }` or `{ name }` admins only, somebody's levels and their limit, also of a player in another server or offline who has played before (`AdminLevels`). `where` is `here`, `elsewhere` or `away` | `userId, name, displayName, speed, strength, rebirths, limit, where` |
| `AdminSetLevels` | `{ userId, speed, strength }` admins only, exactly those levels for that player or for you. Refused over the limit of their rebirths | `speed, strength, where` |
| `AdminReadyAnimals` | `{}` admins only, every animal on your farm is ready to collect from | `count` |
| `AdminMaxLand` | `{}` admins only, your land at its full size for free | `size` |
| `TutorialStep` | `{ step }` the step the player is at now, or `"done"`. Only goes forward | – |
| `BuildLessonDone` | `{}` the lesson in build mode was finished or closed: it doesn't come up by itself again | – |
| `ChangelogSeen` | `{}` the "What's new" menu is open: it doesn't pop up again until the next update | – |
| `NewItemsSeen` | `{ refs = { ref, ... } }` the inventory shows these now: they are no longer new | – |
| `IndexSeen` | `{ refs = { ref, ... } }` the index shows these now: they are no longer new | – |
| `SaveSettings` | `{ settings }` everything in the settings menu as it is now (`Config/Settings.luau`) | – |
| `AdminReplayTutorial` | `{}` admins only, the tutorial from its first step again | – |
| `AdminBuryMine` | `{}` admins only, buries the abandoned mine for you again and unlinks World 2's portal | – |
| `AdminRestart` | `{ everywhere: boolean }` admins only. Everyone in this server, or in every server on this version or an older one, moves to a new server on the newest published version after a countdown (`RestartService`). Not in Studio. While it counts down Workspace has the attribute `RestartsAt` (server time); a player being moved has `MovingOn` | `seconds` |
| `AdminAnnounce` | `{ text, everywhere: boolean }` admins only, 1 to 200 characters (`Config/Announcements.luau`). Shows the message to everyone in this server, or in every server (not from Studio), through the `Announcement` event `{ from, text }`. Refused if Roblox's text filter would change it (`AnnounceService`) | – |
| `AdminMapMove` | `{ thing, cframe }` admins only, puts a piece of the map there, `thing` being it or a part of it. This server sees it; `AdminMapSave` keeps it (docs/MAP_EDITING.md, `LiveMap`). Refused for what the game needs where it is | `name, unsaved` |
| `AdminMapDelete` / `AdminMapReset` | `{ thing }` admins only, takes a piece away, or puts it where the published map has it | `name, unsaved` |
| `AdminMapBringBack` | `{}` admins only, the deleted piece closest to you is back | `name, distance, unsaved` |
| `AdminMapUndo` | `{}` admins only, takes back your last change | `name, unsaved` |
| `AdminMapSave` / `AdminMapDiscard` | `{}` admins only, keeps your changes for every server and every update, or throws them away. Leaving or turning the perks off saves them | `unsaved, count` |
| `AdminListSaves` | `{}` admins only, your saves in order. `current` is the number of the one you play | `saves = { { used, coins, animals, rebirths, land } }, current` |
| `AdminUseSave` | `{ slot, fresh? }` admins only. The save you play is kept as it is, and you leave and join again in save `slot` (1 to 5), a new farm if it is empty. `fresh = true` starts that one over; not for save 1. In Studio you have to join again yourself | – |
| `AskTrade` | `{ userId }` asks somebody in the server. If they asked you first, the trade opens (docs/TRADING.md) | – |
| `AnswerTrade` | `{ userId, yes }` | – |
| `OfferTrade` | `{ kind: "animal" \| "good" \| "item" \| "coins", id, count }` how many of it you offer, 0 for none (for coins `id` is "coins"). Any change takes back both yeses | – |
| `AcceptTrade` | `{ version, on }` yes to the two offers of that `version`; `on = false` takes it back | – |
| `LeaveTrade` | `{}` stops the trade. Nothing changes hands | – |
| `AdminMatchStats` | `{ on: boolean }` admins only, sets your Player attribute `MatchAnimalStats` (true or nil): chases use the animal's stats for yours | – |
| `AdminSetBattles` | `{ on: boolean }` admins only, sets your Player attribute `BattlesOff` (true or nil); no chase starts for you while it is set | – |
| `AdminSetPerks` | `{ on: boolean }` listed admins only, also with the perks off. On sets your Player attribute `AdminPerksOn`. Without it, as in every new visit, the game treats you as a regular player and refuses every other admin action | – |
| `LeaveSuggestion` | `{ text }` 1 to 300 characters (`Config/Suggestions.luau`), refused if Roblox's text filter would change it | – |
| `ReadSuggestions` | `{ page }` admins only, the notes on the suggestion board, newest first | `notes: { { id, name, at, text } }, page, pages, total` |
| `RemoveSuggestion` | `{ id }` admins only, takes a note down for good | – |

Only the yaw (rotation around Y) of a sent CFrame is kept; items are always upright.
Every model's pivot is at the BASE of its Root (`Build.root`), so a sent CFrame's
position is where the bottom of the item goes: send Y = 0 (plot-local, which is world
Y = 0) for the ground, or the top of a floor/item to stack. Heights within 0.15 studs of
the ground (down to −1) are snapped to exactly 0 so bases sit flush. The barn and fences
always stand at Y = 0.
Plots are rotated (`WorldLayout.PLOTS[i].cframe` has an arbitrary yaw); all footprint
checks happen in plot-local space, so clients should snap/rotate relative to the plot's
cframe for nice alignment.
The server checks the item's rotated footprint is inside the unlocked land
square and that it is between the ground and `Progression.MAX_BUILD_HEIGHT`.
Items may overlap and may be stacked on barns, floors or other items.

While somebody trades, their Player has the attribute `Trading` (true or nil).

## Plots in the workspace

```
Workspace.Plots
  Plot_<id>  (Model, attributes: PlotId, OwnerUserId (0 if free), OwnerName, LandTier, LandSize)
    Land     (Folder: the unlocked ground pad (Pad, top at Y = 0, attribute BuildSurface = true), log edging, corner posts with lanterns)
    Locked   (Folder: ClaimMarkers (flag stakes + string round the claim, gap at the front gate) and Scatter (boulders, bushes, flowers))
    Barn     (Model from Models.buildBarn, attributes Uid = "barn", BarnTier)
    Items    (Folder)
      <Model> (from Models.build / Models.buildFence, attributes Uid, ItemId, [FenceLength])
    Sign     (Model: the owner sign inside the claim near its front, beside the village's gate; Board has SurfaceGui SignGui_Front with Title/Subtitle labels)
```

Placed fence sections run along their model's local X axis; the two ends are
`pivot * CFrame.new(±FenceLength/2, 0, 0)`.

## Water

There are no water actions (a better well is `BuyUpgrade { id = "well", tier }`). Filling and pouring use the `WaterPrompt`
ProximityPrompt on the barn's `WellSpot` and on each trough's Root, and the
server (`WaterService`) moves the water while the owner holds E. Every trough also has a
`HelpPrompt` (attribute `Helps`), with which any other player pours their own bucket into it. Numbers are in
`src/shared/Config/Water.luau`.

- The barn's `Well` model carries `WellTier` (1 to 5).
- Trough models carry `Water`, `WaterCapacity` and `TroughActive` (true only
  inside a closed fence).
- Troughs that animals can't get to, food troughs too, have the tag `FV_TroughBlocked` and
  `CantReach`: the names of those animals, or "" outside any fence.
- The Player carries `BucketWater` and `BucketCapacity` (0 until the bucket is out).
- Prompts are tagged `FV_WaterPrompt` with `OwnerUserId`; the client hides
  everyone else's, and its own `HelpPrompt`s. It also sets the hold time of a `HelpPrompt` by
  the helper's bucket, and whether it shows. With an empty bucket a hold at a trough only takes the bucket out.
- Server code takes water with `WaterService.troughs(player)` and
  `WaterService.drink(player, uid, amount)`.
- Storing a trough throws away the water in it.

### Food

- Food troughs carry `Feed`, `FeedCapacity`, `FeedMix` ("Common 120 · Rare 40") and `TroughActive`.
- The Player carries `FeedBag` (the id of the bag they have out, nil without one), `FeedLeft`,
  and `FeedAction`, "Tear", "Pour" or "PourHigh" while that happens.
- Server code: `FeedService.hold(player, bagId)`, `FeedService.troughs(player)` and
  `FeedService.eat(player, uid, tier, amount)`.
- Storing a food trough puts its feed back into bags.

## Shops

`TeleportToShop` reads `Workspace.Market.ShopSpots.<shopId>`: a BasePart (or Model) resting on
the ground in front of each stall with its LookVector facing the NPC. If missing, the server
falls back to a point on the market lane.

Shop NPCs live under `Workspace.Market.NPCs`. Each has a `ProximityPrompt`
with attribute `ShopId` (see `src/shared/Config/Shops.luau`). The client listens
to `ProximityPromptService.PromptTriggered` and opens the matching shop window.

## Worlds and tickets

Worlds, zones, ticket prices and the ticket limit are in `src/shared/Config/Worlds.luau`.

| action | payload | extra result fields |
|---|---|---|
| `SkipRocket` | `{}` the passenger of the rocket doesn't want to see the rest of the launch | – |
| `UsePortal` | `{ worldId }` 0 is the farm world, where you arrive at the front of your own plot, or beside the portal without one. Only within 40 studs of a portal, and to a world the player has unlocked. Like the other two teleports it answers after the land there was sent (`TravelService.loadAhead`, up to 6 s); the client covers the screen meanwhile (`Client/Loading`) | – |
| `HoldDigTool` | `{ tool? }` `"Pickaxe"` or `"Shovel"` into the player's hand at the abandoned mine, put away without one or after 12 seconds. The pickaxe takes Strength 300, the shovel Speed 300 | – |
| `DigMine` | `{}` the abandoned mine at the end of World 1 is dug out. Within 40 studs of it, by the same two rules | – |
| `EnterMine` | `{}` down the mine into the tunnel behind World 2's hub, once it is dug out | – |
| `LeaveMine` | `{}` from that tunnel back up to the mine at the end of World 1, for a player who has dug it out. No ticket is needed or used, so they can't catch anything there until they have been back in the hub (`TicketService.visit`, Player attribute `NoCatch`) | – |
| `LinkPortal` | `{ worldId }` links the dead portal the player stands at in that world, which unlocks the world for them | – |
| `BuyTicket` | `{ worldId, zoneId }` one ticket for an open zone. `confirmed = true` if the zone is too hard for the player (`ZoneNeeds.tooHard`) | `needsConfirm` with the error when that is missing |
| `RefundTicket` | `{ worldId, zoneId }` gives back the unused ticket for that zone that was bought last | `coins`: what it cost, now back with the player. Fails for a free ticket |
| `SetAutoTickets` | `{ on = boolean }` auto-buy at the gates | – |
| `AllowAutoTicket` | `{ worldId, zoneId }` auto-buy may buy this ticket on this trip, though the zone is too hard | – |

- There is no action for using a ticket. The zone barrier's server code calls
  `TicketService.trySpend(player, worldId, zoneId)` as the player walks in.
- Every zone needs its own ticket, for one trip: until the player is back in the hub or leaves
  World 1. With auto-buy on, walking through the next gate buys a missing ticket.
- A new player starts with `Worlds.STARTING_TICKETS`. A player who can't pay for any trip and has
  no animal that earns coins (`freeTicket` in the state) gets the Zone 1 ticket free.
- Admins (`src/server/Admins.luau`) have unlimited tickets and see the same messages.
- The Player attribute `TripZone` is the deepest zone the player has used or still carries a ticket
  for, or 0 without a trip.
- The Player attributes `TicketsZone1` to `TicketsZone9` are above 0 when the player may
  walk into that zone now. Both count on through the worlds: 10 is World 2's first.
- A zone's tickets are on sale when `open` is true in `Worlds.luau` and a part tagged
  `W1_Barrier` with that number in its `Zone` attribute exists.
- `TravelService.onTravel(fn)` runs `fn(player, fromWorldId, toWorldId)` just before a
  player changes world, through the portal or the Home and Market buttons.
- Portals are Models tagged `FV_WorldPortal` with the attribute `WorldId`, in
  `Workspace.World.Portal`.

## Chase actions (docs/CHASE.md)

| action | payload | extra result fields |
|---|---|---|
| `ChaseBegin` | `{ animal: Model }` a model tagged `FV_WildAnimal` within reach | `token, points: { Vector3 }, speed, chase (Difficulty.Chase), variant, playerSpeed, playerStrength` |
| `ChaseResult` | `{ token, hits, misses, presses, finaleTime, distance }` | `caught: boolean, animal: AnimalRecord?, led: boolean` (`animal` when a new one went into the bag at once; `led` when it is on the lasso, to be claimed at the barrier) |
| `ChaseCancel` | `{ token }` | – |
| `LetGoAnimal` | `{}` lets go of the animal on the player's lasso; the trip goes on. Refused before the rope is on | – |
| `ChaseDevSpawn` | `{ variant?, size?, finish? }` Studio only: a wild animal in front of you | – |
| `RenameAnimal` | `{ uid, name }` one of your animals, 1 to 24 characters, checked by Roblox's text filter. Its default name always works | `name` |
| `ChaseDevStats` | `{ speed?, strength? }` Studio only: sets your Player attributes | – |

## Farm animals (FarmAnimalService)

| action | payload | extra result fields |
|---|---|---|
| `PlaceAnimal` | `{ uid, cframe, confirmed?, check? }` an animal from the bag, on bought land. A closed fence around the spot must have enough free space. With `check: true` nothing is placed | `needsConfirm: true` (nothing placed yet) when the spot isn't fenced in, or its fence is too weak, and `confirmed` wasn't sent; `weak` is then the name of the fence that is too weak. With `check`: `problem`, a few words on why the animal can't stand there, or nil |
| `StoreAnimal` | `{ uid }` puts a placed animal back in the bag (not a loose one) | – |
| `PickUpAnimals` | `{ uid }` of a fence: puts all the animals that could get out without it back in the bag, one on the leash too | `count` |
| `LeashAnimal` | `{ uid, on }` puts a placed animal on the leash, so it follows you around the farm world, or takes it off. One at a time: the one before goes home | – |
| `RideAnimal` | `{ uid, on }` gets you on the back of a placed animal, or off. It has to be near, big enough and have room over its back. It counts as being on the leash. Can wait a few seconds for the animal to stand still | – |
| `HopOn` | `{ rider }` sits you behind the player with that UserId on the animal they ride, if its back has room and they take passengers (RideService) | – |
| `HopOff` | `{}` puts you on the ground beside it | – |
| `RideAlone` | `{ alone }` whether you ride without passengers; the ones you have get off | – |
| `OpenGate` | `{ gate: Model }` opens or closes a barn or fence gate that the animal you ride stands at (BarnGateService). On foot it is the gate's own prompt | – |
| `CollectGood` | `{ uid }` takes what a placed animal of yours has grown | `key` of the good, `class` (the animal's size) if it could have been a sized one, and `finish` (`Gold` or `Diamond`) if the animal has one, so the good could have been that. The key says what it became |
| `HoldBucket` | `{}` takes your bucket in your hand | – |
| `SetHotbar` | `{ slots = { ["1"] = ref, ... } }` all slots of the numbered bar at once (Config/Hotbar.luau); what isn't real, or an animal you don't have, is left out | – |
| `HoldGood` | `{ key? }` puts one of your goods in your hand; without a key, puts it away | – |
| `HoldFeed` | `{ itemId? }` puts a bag of feed you own in your hands; without an id, puts it away. Buying feed with `BuyItem` does this too | – |

Placed animals are Models in `Workspace.FarmAnimals` with the attributes `AnimalUid`,
`OwnerUserId`, `OwnerName`, `AnimalName`, `Variant`, `Size`, `Finish` (`Gold`, `Diamond` or nil), `Water`, `Food`, `Grow` (seconds of
growth; these three update every 5 seconds), `Penned`, `WeakFence` (true while its fence can't hold it), `Loose`, `Leashed`, `RiddenBy` (its rider's UserId; the player has `Riding`, the animal's uid), and `FoodNear` and
`WaterNear` (true while it is low on food or water and can get to some). A loose animal also has
`LooseLeft` (seconds until it is gone for good, every second) and the `FV_WildAnimal` tag: only its owner can start the chase, and winning it puts the animal back in
the bag.

The Player attribute `HeldGood` is the key of the good in the player's hand, or nil. Server code
changes goods with `GoodsService.count`, `add` and `take`.

## Orders and selling (docs/ORDERS.md)

All of them are refused more than `Orders.REACH` studs from the trader. `paid` includes the rebirth bonus.

| action | payload | extra result fields |
|---|---|---|
| `FillOrder` | `{ window, index, items }` the board the player was shown, the place on it (1 to 10), and one goods key for each single item it asks for, in its order. Any size fits; the biggest raises the pay (`Orders.SIZES`), and gold and diamond ones their own share of it | `paid` |
| `FillOrders` | `{ window, confirmed = true }` fills every order it can with the items that pay the most in total (`Orders.fillAll`), special ones included | `paid, count` |
| `RefreshOrders` | `{}` anyone in `Admins.luau`, perks on or off: a new board for themselves right away | – |
| `ShowGood` | `{ key, slot? }` a goods key they own, not the one in the other place; the next board asks for that good, in any size or finish, 3 times or more. They keep it | – |
| `HideGood` | `{ slot }` takes what is advertised in that place (1 or 2) out again | – |
| `SellHeldGood` | `{ key }` must match the Player attribute `HeldGood`; sells one | `paid` |
| `SellAllGoods` | `{ confirmed = true }` | `paid, count` |
| `ReleaseAnimal` | `{ uid, confirmed = true }` one of your animals in the bag becomes a wild one where you stand (`ReleaseService`); not during a trade or on somebody else's farm | – |
| `SellAnimals` | `{ uids, confirmed = true }` your own animals, in the inventory; not one that is placed on the farm, and not during a trade. All or nothing, and they are gone for good | `paid, count`: `Orders.animalPrice`, without the rebirth bonus |

## Training minigames (docs/TRAINING.md)

| action | payload | extra result fields |
|---|---|---|
| `TrainBegin` | `{ kind: "strength" \| "speed", station }` within reach of that station | `token, seed, tier` (the tier you own), `next = { token, seed }` of the round that would follow |
| `TrainStep` | `{ token, tick, inputs }` how far you are, and `tick, input, tick, input...` since the last message. speed: 1 left, 2 right, 3 jump. strength: 1 left, 2 right, 3 forward, 4 back | `gained, level, atLimit` |
| `TrainResult` | the same for the last part, and `auto`. `again = true` starts the `next` round at once | the same, and `result, stars, total, levelsGained`. With `again`, the `next` after that |
| `TrainCancel` | `{ token }` | – |
| `TrainPause` | `{ token, tick, on }` stops the round's clock for a tip, or lets it go on. Only in the tutorial (docs/TUTORIAL.md) | – |
| `TrainSetTier` | `{ kind, tier }` admins only: switches to any tier for free | – |

## Walking (WalkService)

| action | payload | extra result fields |
|---|---|---|
| `WalkStopped` | `{ what: "Lost" \| "Focus" \| "Paused" \| "Frozen" }` what stopped a player who held a walking key (client `KeepWalking`). Counted as the custom event `WalkStopped_<what>` on the Creator Dashboard | – |
