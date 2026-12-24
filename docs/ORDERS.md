# Orders and selling

Animals give items (see "What they give" in [ANIMALS.md](ANIMALS.md)). Hank's Trading Post,
beside the spawn, turns them into coins. Every price and chance is in
`src/shared/Config/Orders.luau`.

## Hank

Walk up to Hank and press **E**:

- **See the orders** opens the order board. The board beside the stall opens it too.
- **Sell what I'm holding** sells one of the item in the player's hand.
- **Sell everything** sells every item in the bag, after a second press to confirm.

## Orders

- The board holds 10 orders. Each asks for 1 to 3 items and can be filled once.
- An order pays 2 to 3 times what its items sell for, so it always beats selling.
- New orders come every 5 minutes, at the same moment for everyone. Each player has their
  own list. It is saved, so leaving and rejoining doesn't give a new one.
- About 60% of orders ask only for things the player's animals give or that are in their bag.
  The rest can ask for anything in the game.
- Those other orders ask for a Big item 10% of the time, Huge 3% and Gigantic 1%. A sized
  item only counts for an order that asks for that size. Orders for the player's own things can
  ask for a sized item too, if their animals can give it.

## Advertising an item

At the bottom of the board a player picks an item and presses **Advertise**. At least 3 of the
next 10 orders ask for it. The player keeps the item, and it stands on the barrel beside
the stall, where only they see it. It works for one refresh, then they can pick again.

## Prices

Coins for one ordinary item without an order:

| Zone 1 | | Zone 2 | | Zone 3 | |
|---|---|---|---|---|---|
| Chicken | 80 | Sheep | 200 | Cow | 400 |
| Rabbit | 90 | Goat | 210 | Emu | 420 |
| Duck | 100 | Pig | 240 | Ostrich | 480 |
| Frog | 110 | Llama | 320 | Horse | 520 |
| Turkey | 180 | Donkey | 340 | Buffalo | 600 |

Big is worth 3 times as much, Huge 10 times and Gigantic 40 times. The rebirth bonus is added
on top of both orders and sales.

## Where the code is

- `src/shared/Config/Orders.luau`: prices, chances and how a list is made.
- `src/server/Services/OrderService.luau`: checks and pays. The player must be near Hank.
- `src/server/World/TradingPost.luau`: builds the stall, Hank, the board and the barrel.
- `src/client/UI/TradingUI.luau`: the windows.
- `docs/NETWORK_API.md`, "Orders and selling": the requests and state.
