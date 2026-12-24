# The upgrade shop and the training shop

Two stalls on the grass beside the market. Hold **E** at the shopkeeper.

| Shop | Where | Sells |
|---|---|---|
| Juniper's Upgrades (purple) | east of the market | farm size, barn, bucket, pasture, and the rebirth |
| Dusty's Training Gear (red) | west of the market | lassos (Strength XP), boots (Speed XP) |

This is the only place land and barn tiers are sold. **My Farm** (U) shows them
and has a button that takes the player to Juniper.

## Prices

The prices and boosts are a first guess, meant to be changed. Farm size and barn
are in `src/shared/Config/Progression.luau`; everything else is in
`src/shared/Config/Upgrades.luau`, except how much a bucket holds
(`src/shared/Config/Water.luau`).

| Tier | Lassos and boots | XP | Bucket | Holds | Pasture | Animals eat and drink |
|---|---|---|---|---|---|---|
| 1 | free | 1x | free | 100 | free | as usual |
| 2 | 2,000 | 1.25x | 1,500 | 200 | 3,000 | 10% less |
| 3 | 8,000 | 1.5x | 6,000 | 400 | 12,000 | 20% less |
| 4 | 30,000 | 2x | 25,000 | 900 | 45,000 | 30% less |
| 5 | 100,000 | 2.5x | 90,000 | 2,000 | 150,000 | 40% less |
| 6 | 300,000 | 3x | | | | |

- The bull and the rooster race have five coin upgrades each, bought at the minigame itself
  (docs/TRAINING.md).
- Tiers are bought in order and never lost, not even by a rebirth.
- Lassos and boots multiply with the rebirth bonus (docs/LEVELS.md).
- A better bucket fills and pours in the same time as the first one.
- A farm grows from 96 x 96 to at most 256 x 256 studs. The plots are laid out
  for that size: beyond it a farm would run into the paths and its neighbours.

## Rebirth

Juniper's Rebirth tab lists what the player loses, keeps and gains, with their own
numbers, and asks twice. The rules are in docs/LEVELS.md.

## Code

- `src/server/Services/UpgradeService.luau`: checks and charges `BuyUpgrade`, and
  gives LevelService the lasso and boots boost.
- `src/server/World/UpgradeShops.luau` builds the stalls;
  `src/server/World/Booth.luau` is what they share with the ticket booth.
- `src/client/UI/UpgradeUI.luau`: both windows.
- To add a line: add it to `Upgrades.LINES` and `Upgrades.SAVED`, give it a
  preview in `src/shared/Models/Gear.luau`, and use its tier (`data.upgrades.<id>`)
  on the server.
