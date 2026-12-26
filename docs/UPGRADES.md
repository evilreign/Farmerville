# Upgrades and rebirth

| Where | What |
|---|---|
| **The Rebirth menu** (side button or U) | Only the rebirth |
| **Your well** (click it) | A better well, which gives more water at a time |
| **Dusty's Training Gear** (stall 5 of the market) | Every other upgrade, on three pages: training gear (lassos for Strength XP, boots for Speed XP), farm gear (bucket, pasture), land and barn |

## Prices

The prices and boosts are a first guess, meant to be changed. Farm size and barn
are in `src/shared/Config/Progression.luau`; everything else is in
`src/shared/Config/Upgrades.luau`, except how much a bucket holds and how much
more water a well gives (`src/shared/Config/Water.luau`).

| Tier | Lassos and boots | XP | Bucket | Holds | Pasture | Animals eat and drink |
|---|---|---|---|---|---|---|
| 1 | free | 1x | free | 100 | free | as usual |
| 2 | 1,000 | 2.5x | 1,500 | 200 | 3,000 | 10% less |
| 3 | 6,000 | 5x | 6,000 | 400 | 12,000 | 20% less |
| 4 | 30,000 | 8.5x | 25,000 | 900 | 45,000 | 30% less |
| 5 | 250,000 | 14x | 1,000,000 | 2,000 | 7,000,000 | 40% less |
| 6 | 1,500,000 | 20x | | | | |

The last tiers, and the last land and barn sizes, cost millions on purpose. They are what a
player saves for between new animals after the fourth rebirth.

| Well | Price | Water at a time | Fills any bucket in |
|---|---|---|---|
| Stone Well | free | 1x | 8 seconds |
| Brick Well | 2,000 | 1.5x | 5.3 seconds |
| Copper Well | 8,000 | 2x | 4 seconds |
| Marble Well | 30,000 | 3x | 2.7 seconds |
| Golden Well | 3,000,000 | 4x | 2 seconds |

- The bull and the rooster race have eight coin upgrades each, bought at the minigame itself
  (docs/TRAINING.md).
- Tiers are bought in order and never lost, not even by a rebirth.
- Lassos and boots multiply with the rebirth bonus (docs/LEVELS.md).
- A better bucket fills and pours in the same time as the first one. Only a better
  well fills it sooner.
- A farm grows from 96 x 96 to at most 256 x 256 studs. The plots are laid out
  for that size: beyond it a farm would run into the paths and its neighbours.

## Rebirth

The menu (`src/client/UI/RebirthMenu.luau`) shows what a rebirth raises for good, what starts over,
what stays, and how far Speed and Strength are from the limit. It asks twice. The rules are in docs/LEVELS.md. When both stats reach the limit,
`src/client/RebirthGuide.luau` shows a card that leads there and marks the side button
until the player has rebirthed.

## Code

- `src/server/Services/UpgradeService.luau`: checks and charges `BuyUpgrade`, and
  gives LevelService the lasso and boots boost.
- `src/client/UI/UpgradeUI.luau`: Dusty's stall. `LandBarn.luau` is the land and barn page.
- `src/server/Services/WornGearService.luau`: puts the boots a player owns on their feet
  (`src/shared/Models/WornBoots.luau`; tier 1 is the avatar's own shoes) and sets their attribute
  `LassoTier`, which `src/client/Chase/RopeMesh.luau` reads to draw that lasso.
- The stall is an ordinary market stall: `Shops.luau` and `src/server/World/Market.luau`.
- `src/client/UI/EnclosurePopup.luau`: the sign for a clicked fence, barn or well. It sells the well.
- `src/shared/Models/Well.luau` builds the well. `WaterService` puts the owner's tier
  beside the barn.
- To add a line: add it to `Upgrades.LINES` and `Upgrades.SAVED`, give it a
  preview in `src/shared/Models/Gear.luau`, and use its tier (`data.upgrades.<id>`)
  on the server.
