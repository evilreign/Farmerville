# Food

Golden Grain Food Co. sells six food troughs and six kinds of animal feed. All numbers are in
`src/shared/Config/Feed.luau`; the rules are in `src/server/Services/FeedService.luau`.

## Troughs

The same six as for water: same size, price and capacity (200 to 8,000). They cost 500, 2,000, 8,000, 40,000,
250,000 and 2,500,000. They only work inside
a closed fence or in the barn. One trough can hold several kinds of feed at once.

## Feed

| Bag | Price | Holds | Feeds animals from |
|---|---|---|---|
| Common | 100 | 100 | Zones 1–2 |
| Uncommon | 250 | 150 | Zones 1–4 |
| Rare | 1,000 | 200 | Zones 1–6 |
| Epic | 5,000 | 250 | Zones 1–8 |
| Legendary | 25,000 | 350 | Zones 1–10 |
| Mythic | 100,000 | 500 | every zone |

There is a new feed every two zones. Zones 10 to 12 aren't built, so no animal needs Mythic feed yet, and its card
in the shop says so (`Feed.isNeeded`).

Feed is a small regular cost. Judge a price by the coins a player has when they catch their first animal of that rarity,
not by what the farm earns an hour: those coins mostly go to tickets and upgrades, and filling a farm's troughs takes
several bags. In the simulation they have 900 to 2,900 coins at Zone 3, 100,000 at Zone 5, 1.5 million at Zone 7 and
11 million at Zone 9.

The same rarity decides which fence an animal needs (`Feed.tierOfSpecies`, `Catalog.fenceFor`). Water has no rarity.

An animal goes to a trough at 25% below full, like for water, and eats the plainest feed there
that it can eat. With no food left its item grows at half speed. It never dies.

## Pouring

A bought bag goes straight into your arms. It can also be taken out with **Hold** in the
inventory. Holding **E** at a trough:

1. a new bag is torn open (1.4 s, the strip comes off at 0.78 s). Letting go before that
   leaves the bag shut;
2. the bag is tipped and pours. A full bag takes 5 seconds, and the trough fills as it runs.

What is left in an opened bag is saved. An empty bag is thrown away and the next one of the same
kind comes out. Packing up a trough puts its feed back into bags.

## Animations

`Feed_Hold`, `Feed_Tear`, `Feed_Pour` and `Feed_PourHigh` (arms up, for the gilded and marble
troughs) are ordinary clips in `src/shared/Clips/Feed.luau`, written by
`assets/animation/feed_r15.py` (previews in `assets/previews/feed_*.png`). They move only the
upper body, so walking works with a bag. The published game plays them only after
`tools/upload_clips_and_sounds.ps1` has filled in their ids.

Both palms stay on the bag for every body shape and size:

- Both arms mirror each other and only turn about the line between the shoulders. So the palms
  face each other and stay the same distance apart in every pose, however long the arms are.
  Keep to that when you edit a clip.
- `src/shared/Models/FeedGrip.luau` works that distance out from the avatar's measurements when
  the bag is taken out. It makes the bag that wide and sets the Tool's `Grip`. It also tells how
  high a brim the avatar can pour over and how far from the trough to stand. It moves no joints.
- The arm angles it needs are in `src/shared/Config/FeedPoses.luau`, which `feed_r15.py` writes
  together with the clips. The script stops if a palm leaves the bag on any of five measured bodies.

## Models

From `assets/Feed`, sorted into `ReplicatedStorage.Assets.Feed`. Stand-ins built from parts are
used until they are imported.

- `FeedTrough_Plastic`, `_Wooden`, `_Aluminum`, `_Concrete`, `_Gilded`, `_Marble`
- `FeedBag_Common` to `FeedBag_Mythic`, each with the parts `Bag`, `Trim`, `Top` (torn off) and `Feed`
- `FeedPile_Common` to `FeedPile_Mythic`, the heap in a trough, with the parts `Square` and
  `Round` (for the aluminum trough)

## Saves from before

Nothing owned is lost. Each old feeder becomes a food trough that costs at least as much:

| Old | New |
|---|---|
| Feed Pail, Wooden Feed Trough | Plastic Food Trough |
| Hay Rack | Wooden Food Trough |
| Grain Hopper | Concrete Food Trough |
| Automatic Feeder | Gilded Wooden Food Trough |
| Golden Banquet Trough | Marble Food Trough |

A placed one stays where it is if the new trough fits in its place, and otherwise goes to the
inventory. Every animal starts with a full stomach the first time a save from before is loaded.
