# Upgrades and rebirth

| Where | What |
|---|---|
| **The Rebirth menu** (side button or U) | Only the rebirth |
| **Your well** (press **Y** beside it, or click it) | A better well, which gives more water at a time. Marina sells the same ones |
| **Dusty's Training Gear** (stall 5 of the market) | Lassos for Strength XP and boots for Speed XP |
| **Wells, Buckets & Troughs**, Marina's stall (stall 3) | Buckets and wells, on the page Wells & Buckets beside the troughs |
| **Rebirthing** | More land and a bigger barn, see below |

## Prices

The prices and boosts are a first guess, meant to be changed. Land and barns
are in `src/shared/Config/Progression.luau`; everything else is in
`src/shared/Config/Upgrades.luau`, except how much a bucket holds and how much
more water a well gives (`src/shared/Config/Water.luau`).

| Tier | Lassos and boots | XP | Pasture | Animals eat and drink |
|---|---|---|---|---|
| 1 | free | 1x | free | as usual |
| 2 | 700 | 4x | 3,000 | 10% less |
| 3 | 3,500 | 16x | 20,000 | 20% less |
| 4 | 15,000 | 64x | 150,000 | 30% less |
| 5 | 250,000 | 250x | 25,000,000 | 40% less |
| 6 | 7,000,000 | 1,000x | | |
| 7, Frost | 400 million | 3,000x | | |
| 8, Molten | 1.2 billion | 9,000x | | |
| 9, Thunder | 4 billion | 27,000x | | |
| 10, Diamond | 12 billion | 80,000x | | |
| 11, Cosmic | 35 billion | 240,000x | | |

| Bucket | Holds | Price | A normal player buys it after |
|---|---|---|---|
| Plastic | 100 | free | |
| Wooden | 250 | 10,000 | 0.9 h |
| Tin | 500 | 100,000 | 2.5 h |
| Copper | 1,000 | 1,000,000 | 3.3 h |
| Golden | 2,000 | 10,000,000 | 4.4 h |
| Frost | 3,000 | 100,000,000 | 5 h |
| Molten | 4,500 | 1 billion | 7 h |
| Thunder | 6,500 | 4 billion | 10 h |
| Diamond | 9,000 | 12 billion | 13 h |
| Cosmic | 12,000 | 40 billion | 17 h |

The times are from the simulation, where a player buys a bucket once they have three times its price. A farm there drinks about
1,000 water an hour after 4 hours and 4,000 after 17, when all its animals together hold about 14,000. The biggest trough holds 8,000.
A server that still runs the version with five buckets lowers a better one to golden when it saves, so restart old servers when publishing.

## Land and barns

They come with rebirths (owner's request) and aren't sold. The table is `REBIRTH_TIERS` in
`src/shared/Config/Progression.luau`:

| Rebirths | Land, studs | Barn |
|---|---|---|
| 0 | 96 x 96 | Homestead Shed |
| 1 | 128 x 128 | Farmstead Barn |
| 2 | 160 x 160 | Bank Barn |
| 3 | 192 x 192 | Grand Gambrel |
| 4 | 208 x 208 | Dairy Hall |
| 5 | 224 x 224 | Estate Barn |
| 6 | 240 x 240 | Manor Barn |
| 7 and up | 256 x 256 | Royal Stables |

The first steps are the biggest because the first rebirths take the longest. Nobody loses anything: who has more
land or a better barn than their rebirths give keeps it, and it grows again once the table passes it. Who has
rebirthed before gets theirs when they join (`PlotService.growForRebirths`).

Everything in and around the barn goes along when it grows (`BarnGrowth.luau`). What stands at a wall keeps its distance
to that wall, inside and outside, and what is on the loft goes up with it. A pen moves as one, with its animals and all
that is in it, and stays joined to the barn's doorway. Fences that go round the barn, and paths, get longer: the extra
sections and tiles are free. If something has no room any more it goes to the nearest free spot, or back to the
inventory, and the player is told. In farms
whose barn grew over things before this was there, those are taken out when the player joins
(`PlotService.repairBarn`).

To sell them for coins again, set `Progression.BY_REBIRTH` to `false`. That brings back the Land & Barn page at Dusty's
stall (`LandBarn.luau`) and the old texts, and rebirths stop giving them. Players keep what they have. The prices, from
the first upgrade to the last:

| | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Land | 1,000 | 3,000 | 10,000 | 35,000 | 100,000 | 300,000 | 1M | 5M | 30M | 500M |
| Barn | 1,500 | 5,000 | 18,000 | 60,000 | 200,000 | 600,000 | 2M | 12M | 75M | 1B |

The prices of the last two were set as the biggest goals, for after the sixth rebirth.

## The pasture

The pasture is no longer sold: the well took its place. Players who bought
a tier keep it and what it saves.

## How prices are set

A normal player's income in coins an hour, from the simulation (docs/LEVELS.md), with the coins kept at each rebirth:

| After | 30 min | 1 h | 2 h | 3 h | 4 h | 5 h | 6 h |
|---|---|---|---|---|---|---|---|
| Coins an hour since the start | 60,000 | 220,000 | 1.9M | 15M | 64M | 240M | 390M |

Each upgrade costs 5 to 30 minutes of what a player earns when they want it, and the last ones about an hour.
Tiers 7 to 11 of the lassos and boots are for after World 1. In the simulation a normal player buys the first after 5.5 to 6 hours
and tier 9 after about 9. They don't change how long World 1 takes.

The last runs, bulls, boots and lassos are priced by what one order board pays a full farm. An upgrade should wait for the zone it belongs to
(owner's request). A farm with a couple of Zone 8 animals and the rest from Zones 6 and 7, with some Huge and gold items, makes about 80 to 160 million coins from
a board of 5 minutes. For it the last run or bull is about 4 boards, and both together 9. The two for Zone 9 come to 1.4 billion for race and bull together. With a
farm full of Zone 9 animals a board pays about 300 million.

World 2's runs and bulls go up 2 times from the first to the second and then about 1.5 times each, from 1 to 950 billion. They were 1.4 to 1.5 times
apart, and 1 billion next to 1.4 looked like the same price (owner's request). Steeper is possible but slow, because coins are what players
wait for there. The simulation, twelve runs of a normal player, hours to every animal of both worlds (before levels past 300 got cheaper, which made it 15.5 with the prices of now):

| Steps | Last one costs | Hours |
|---|---|---|
| about 1.45 (before) | 550 billion | 24.8 |
| 2, then about 1.5 (now) | 950 billion | 27.6 |
| 2, then a little over 1.5 | 1.4 trillion | 29.1 |
| 2, then about 1.6 | 3.5 trillion | 35.6 |

Change an animal's price (docs/ORDERS.md)
and these have to move with it. Nothing bought with coins can be sold back.

| Well | Price | Water at a time | Fills any bucket in |
|---|---|---|---|
| Stone Well | free | 1x | 8 seconds |
| Brick Well | 100,000 | 1.5x | 5.3 seconds |
| Copper Well | 1,000,000 | 2x | 4 seconds |
| Marble Well | 10,000,000 | 3x | 2.7 seconds |
| Golden Well | 100,000,000 | 4x | 2 seconds |

The first better well is meant to take a while: it is a goal for after the first hour, by the table above.

- The bull and the rooster race have 35 coin upgrades each, two for every zone of World 1 and 18 for World 2, bought at the minigame itself
  (docs/TRAINING.md).
- Tiers are bought in order and never lost, not even by a rebirth.
- Lassos and boots multiply with the rebirth bonus (docs/LEVELS.md).
- A better bucket fills and pours in the same time as the first one. Only a better
  well fills it sooner.
- A farm grows from 96 x 96 to at most 256 x 256 studs. The plots are laid out
  for that size: beyond it a farm would run into the paths and its neighbours.

## Rebirth

The menu (`src/client/UI/RebirthMenu.luau`, with a layout each for computers, phones on their side and upright phones in
`RebirthLayout.luau`; check: `lune run tests/rebirth_menu/check.luau`) shows what a rebirth raises for good, what starts over,
what stays, and how far Speed and Strength are from the limit. It asks twice. The rules are in docs/LEVELS.md. When both stats reach the limit,
`src/client/RebirthGuide.luau` says so at once and marks the side button until the player has rebirthed.
In a race or a bull ride a sign pops up beside that button (`UI/RebirthSign.luau`) and the round goes on; its
"Let's go" leaves the round for the menu. After the round, or right away outside training, comes the full
screen (`UI/RebirthReady.luau`). Check: `lune run tests/rebirth_sign/check.luau`.

## Code

- `src/server/Services/UpgradeService.luau`: checks and charges `BuyUpgrade`, and
  gives LevelService the lasso and boots boost.
- `src/client/UI/UpgradeUI.luau`: Dusty's stall, and Marina's page of buckets and wells. `LandBarn.luau` is the land and barn page, for when they are sold.
- `src/server/Services/WornGearService.luau`: puts the boots a player owns on their feet
  (`src/shared/Models/WornBoots.luau`; tier 1 is the avatar's own shoes) and sets their attribute
  `LassoTier`, which `src/client/Chase/RopeMesh.luau` reads to draw that lasso.
- The stalls are ordinary market stalls: `Shops.luau` and `src/server/World/Market.luau`.
- `src/client/UI/EnclosurePopup.luau`: the sign for a clicked fence, barn or well. It sells the well.
- `src/shared/Models/Well.luau` builds the well. `WaterService` puts the owner's tier
  beside the barn.
- To add a line: add it to `Upgrades.LINES` and `Upgrades.SAVED`, give it a
  preview in `src/shared/Models/Gear.luau`, and use its tier (`data.upgrades.<id>`)
  on the server.
