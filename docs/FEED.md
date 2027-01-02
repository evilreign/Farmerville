# Food

Aemion Grain Food Company sells six food troughs and nine kinds of animal feed. All numbers are in
`src/shared/Config/Feed.luau`; the rules are in `src/server/Services/FeedService.luau`.

## Troughs

The same six as for water, with the same size, capacity and price (`src/shared/Config/Water.luau`). By the income
table in docs/UPGRADES.md each one from the third on takes about 15 to 50 minutes to earn: Aluminum after 1 hour of
play, Concrete after 2, Gilded after 4 and Marble after 5. The price doesn't go up with how many a player has.

| Trough | Rarity | Price | Holds |
|---|---|---|---|
| Plastic | Common | 500 | 200 |
| Wooden | Uncommon | 2,000 | 600 |
| Aluminum | Rare | 50,000 | 1,500 |
| Concrete | Epic | 750,000 | 3,000 |
| Gilded | Legendary | 10,000,000 | 5,000 |
| Marble | Mythic | 100,000,000 | 8,000 |

The rarity only shows on the trough's card. Any animal uses any trough, and crates don't give them.

They only work inside
a closed fence or in the barn. One trough can hold several kinds of feed at once.

Pointing at a trough, tapping it, or looking at it with a gamepad shows its card
(`src/client/UI/TroughCard.luau`): name, rarity, how full it is and each feed in it.
It stands still beside the trough, wherever the pointer is on it. One of yours that
animals can't get to has a red "!" over it (`src/client/TroughSigns.luau`). Close by, a few words over the
nearest "!" say why, and the card says what to do about it.

## Feed

| Bag | Rarity | Price | Holds | Feeds animals from |
|---|---|---|---|---|
| Meadow's Common Grain Mix | Common | 200 | 100 | Zones 1–2 |
| Mossy Uncommon Palm Hay | Uncommon | 2,200 | 175 | Zones 1–4 |
| Lagoon's Rare Lily Pellets | Rare | 40,000 | 250 | Zones 1–6 |
| Baobab's Epic Harvest Medley | Epic | 280,000 | 350 | Zones 1–8 |
| Red Rock's Legendary Harvest Feast | Legendary | 1,800,000 | 475 | Zones 1–10 |
| Gem Tunnel's Mythic Ambrosia | Mythic | 6,700,000 | 650 | Zones 1–12 |
| Glowcap's Exotic Forest Mix | Exotic | 27,000,000 | 850 | Zones 1–14 |
| Amber's Ancient Fern Crunch | Ancient | 110,000,000 | 1,100 | Zones 1–16 |
| Sunfire's Divine Eternal Feast | Divine | 430,000,000 | 1,400 | every zone |

Zones 10 to 18 are World 2's 1 to 9. Each bag is named after a zone whose animals it is for,
with its rarity in the name. The name is also printed on
its label, so a new name needs new art (`STYLES` in `assets/blender/feed_bag_art.py`).

There is a new feed every two zones. While no open zone has an animal that needs a feed, its card
in the shop says so (`Feed.isNeeded`).

Prices come from what the animals pay (`Feed.PAYOUTS_PER_BAG`). A bag costs 0.77 times what the first animal of its
rarity pays for one item without an order: Frog 260, Emu 2,900, Flamingo 52,000, Iguana 360,000, Giraffe 2,350,000,
Dodo 8,700,000, Microraptor 35,000,000, Leaellynasaura 140,000,000, Fire Salamander 560,000,000. Change a payout (docs/ORDERS.md) and the feed follows.

From Zone 3 up, the first animal of each rarity spends 0.3 to 1.3% of its earnings on feed, and no animal more than
1.7%. In Zones 1 and 2 it is under 0.2%. In the simulation a player always has the coins for the first bag when they
catch the first animal of a rarity (run for the feeds up to Mythic).

The same rarity decides which fence an animal needs (`Feed.tierOfSpecies`, `Catalog.fenceFor`). It goes on every two
zones through World 2: Exotic (its zones 4 and 5), Ancient (6 and 7) and Divine (8 and 9). Animals that stood on a farm
before those three had a fence and feed of their own stay held by the Starlight fence (`placed.oldFence`) and go on
eating Mythic feed (`placed.oldFeed`, `Feed.feedTierOfSpecies`) until they are picked up. Test: `tests/rarity_fences`. Water has no rarity.

An animal goes to a trough at 25% below full, like for water, and eats the plainest feed there
that it can eat. With no food left its item grows at half speed. It never dies.
While its item waits to be harvested it goes through food at half speed (`AnimalInfo.READY_APPETITE`).

## Pouring

A bought bag goes straight into your arms. It can also be taken out with **Hold** in the
inventory. Holding **E** at a trough:

1. a new bag is torn open (1.4 s, the strip comes off at 0.78 s). Letting go before that
   leaves the bag shut;
2. the bag is tipped and pours. A full bag takes 5 seconds, and the trough fills as it runs.

Each trough remembers its feed (`rec.lastFeed`, saved): the first one poured into it. **E** pours that one,
also when you carry another bag home from the shop or from the trough before. The prompt says which. Without it
you pour the nearest plainer one you have, or with no plainer one the nearest better one
(`Feed.nearestOwned`). The trough still goes back to its own feed once you have that again. To change
it, take a bag out yourself, from the hotbar or with **Hold**: the next trough you pour it into remembers that one.
Check: `lune run tests/trough_memory/check.luau`

What is left in an opened bag is saved. An empty bag is thrown away and the next one of the same
kind comes out, or a plainer one when that was the last. Packing up a trough puts its feed back into bags.

## Animations

`Feed_Hold`, `Feed_Tear`, `Feed_Pour` and `Feed_PourHigh` (arms up, for the gilded and marble
troughs) are ordinary clips in `src/shared/Clips/Feed.luau`, written by
`assets/animation/feed_r15.py` (previews in `assets/previews/feed_*.png`). They move only the
upper body, so walking works with a bag. The published game plays them only after
`tools/upload_clips_and_sounds.ps1` has filled in their ids.

Both palms stay on the bag for every body shape and size:

- Both arms mirror each other and only turn about the line between the shoulders. So the palms
  face each other and stay the same distance apart all through a clip, however long the arms are.
  Carrying and tearing press each hand about 0.1 studs further into the bag than pouring does.
  Keep to that when you edit a clip.
- `src/shared/Models/FeedGrip.luau` works that distance out from the avatar's measurements when
  the bag is taken out. It makes the bag that wide, but never so tall that it hides the face, and
  sets the Tool's `Grip`. Modelled hands sink a little into the cloth (`press`). It also tells how
  high a brim the avatar can pour over and how far from the trough to stand. It moves no joints.
- Carried, the fingers go round the bag's front corners. For pouring they lie along its sides,
  so `FeedBag.regrip` turns the bag in the hands (the Tool's own weld) while the arms go up.
- The arm angles it needs are in `src/shared/Config/FeedPoses.luau`, which `feed_r15.py` writes
  together with the clips. The script stops if a palm leaves the bag on any of six measured bodies.

## Models

From `assets/Feed`, sorted into `ReplicatedStorage.Assets.Feed`. Stand-ins built from parts are
used until they are imported.

- `FeedTrough_Plastic`, `_Wooden`, `_Aluminum`, `_Concrete`, `_Gilded`, `_Marble`
- `FeedBag_Common` to `FeedBag_Divine`, each with the parts `Bag`, `Trim`, `Top` (torn off) and `Feed`
- `FeedPile_Common` to `FeedPile_Divine`, the heap in a trough, with the parts `Square` and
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
