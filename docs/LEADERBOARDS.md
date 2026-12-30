# Global leaderboards

Three boards on the grass behind the spawn, facing the market: **Most money** (coins now), **Most money
earned** (all the coins they ever earned) and **Highest level**. Everybody in the game is on them, not only this
server. Each shows the ten best, and under the line your own score with your place, if you are among the first 100.

| What | Where |
|---|---|
| What counts, and the numbers | `src/shared/Config/Leaderboards.luau` |
| Writing and reading the scores | `src/server/Services/LeaderboardService.luau` |
| Putting the boards up | `src/server/World/Leaderboards.luau`, spot in `WorldLayout.LEADERBOARDS_CFRAME` |
| The words, drawn by each client | `src/client/UI/BoardText.luau` |
| The models | `assets/Props/FarmPack_Leaderboards.glb`, by `assets/blender/leaderboards.py` |

## One board for all worlds

The farm, World 1 and World 2 are places of one experience, and those share their data stores. Every server writes the
scores of its own players to one `OrderedDataStore` per board: when they join, every 90 seconds if a score changed, and
when they leave. Only the servers with the farm read them, once a minute. So a score is at most about two and a half minutes behind.

## What counts

- **Earned** is `earned` in the save. Selling items, orders and animals adds to it. Trades, refunds and coins an admin
  gives themselves don't. It wasn't counted before the boards, so an older save starts with the coins it
  has plus what its upgrades cost. Items, crates and tickets they bought aren't in that, so it can be too low, never far too high.
- **Level** is the highest they ever had in Speed or Strength. A rebirth sets both back to 1 but not their place on the board:
  it takes both at the limit, so that limit counts. Of two with the same level, the one with the better other stat is on top.
- Somebody who hasn't joined since the boards came is not on them until they do.
- **Admins aren't on them** (`Leaderboards.ADMINS`), because the admin panel gives coins and levels.

## Import, once

Import `FarmPack_Leaderboards.glb` (File > Import, scale 1) and run `require(game.ServerScriptService.Server.Fresh).sortAssets()`.
No bake is needed: the boards go up when the server starts, and take away the plants that stand there. Without the import there are none.
In Studio the boards only fill with **Enable Studio Access to API Services** on.

Checks: `lune run tests/leaderboards/check.luau` (scores), `place.luau` (where they stand), `text.luau` (the words)
