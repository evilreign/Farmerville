# Trading

Two players in the same server swap animals, goods, items and coins. The **Trade** button is under the other
buttons on the right (**T** on a keyboard). Or click a player: their card shows their name, Speed and Strength, and asks them too.

## How it goes

1. Trade opens a list of everybody in the server. **Ask to trade** sends a question that stands for 30 seconds.
2. When the other player says yes, both see the same board: "You give" and what the other one gives.
   **+ Add** opens everything you own, by animals, goods and items, and has a tab for coins. Tap something to
   offer it, and tap it on the board to take it back. An offer holds up to 12 different things. Coins count as one.
3. Both press **Accept**. Any change to either offer takes back both yeses, and nobody can accept for 3 seconds
   after it, so nobody can swap something out at the last moment.
4. The things change hands, and both see what they got.

Closing the board, leaving the game, a chase or a minigame stops the trade. Nothing changes hands then.

## What can be traded

- **Animals**, from the inventory or straight off the farm. One that is loose or on a leash has to be dealt with
  first (`FarmAnimalService.keptBy`). It arrives in the other player's inventory, so they need no space in a barn.
  Under a name somebody gave it, the board shows what the animal really is.
- **Goods and items**: whatever is in the inventory. An opened bag of feed stays with its owner.
- **Coins**: any whole amount somebody has. The coin tab takes a typed amount ("250,000" or "2.5M") and has
  buttons for more, half, all and none. The board always shows the exact amount. If a player spends coins in the
  meantime, their offer drops to what is left and both yeses are taken back. Traded coins go straight into the
  other player's coins, without boosts, and count for nothing else.
- Not: tickets, upgrades and buckets.

A traded animal unlocks its zone's orders for its new owner, like any animal they have. It does not count in
the animal index, which is about animals you caught. A trade may be one-sided. The board warns whoever gets nothing.

## Nothing doubled, nothing lost

`TradeService` never trusts one save. Both players first hand their things over to a receipt in their own data
(`data.trades`), and both are saved. Then "done" is written once, under the trade's id, in a data store of its own
(`FarmervilleTrades_v1`). Only then does each get the other's things. If a server stops anywhere in between, the
next one finds the receipt, looks up the answer (or writes "cancelled" if there is none) and gives each player
either what they got or what was theirs. Both always get the same answer.

A server from before trading existed doesn't know the receipts, and one from version 89 doesn't know the coins on
them. Restart old servers after publishing.

## Files

- `src/shared/Config/Trading.luau`: the numbers
- `src/server/Services/TradeService.luau`: asking, offers and the swap
- `src/client/UI/TradeUI.luau`: the list, the question, the board and the result
- `src/client/UI/PlayerCard.luau`: the card of a player you click; `src/client/App.luau` works out whom a click is for

## Tests

- `lune run tests/trading/check.luau [rounds]` trades on the real server code, with saves that fail, answers that get
  lost, players who leave and servers that crash, and counts everything afterwards.
- `lune run tests/menus/check.luau` checks the screens on a computer and on phones.
