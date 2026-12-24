# Orders and selling

Animals give items (see "What they give" in [ANIMALS.md](ANIMALS.md)). Hank's Trading Post,
beside the spawn, turns them into coins. Every price and chance is in
`src/shared/Config/Orders.luau`.

## Hank

Walk up to Hank and press **E**:

- **See the orders** opens the order board. The board beside the stall opens it too.
- **Sell what's in my hand** sells one of the item in the player's hand.
- **Sell everything** sells every item in the bag, after a second press to confirm.

## Orders

- The board holds 10 orders. Each asks for 1 to 3 items and can be filled once.
- An order pays 2 to 3 times what its items sell for, so it always beats selling.
  Each notice shows how many times more, and how many coins more. The biggest gain is marked
  **Best deal!**
- New orders come every 5 minutes, at the same moment for everyone. Each player has their
  own list. It is saved, so leaving and rejoining doesn't give a new one.
- About 60% of orders ask only for things the player's animals give or that are in their bag.
  The rest can ask for anything in the game.
- Orders never ask for a size. A player can hand in a bigger item where an ordinary one is asked
  for, and the pay for the whole order goes up: Big 1.5x, Huge 2x, Gigantic 3x. The biggest item
  counts, once. If they own a bigger one that fits, **Fill** asks which to hand in.
- The board has a tab for each world. World 2 and World 3 are locked until their ids are in
  `Orders.WORLDS`; their orders still have to be built.

## Advertising an item

At the bottom of the board a player picks an item and presses **Advertise**. At least 3 of the
next 10 orders ask for it. Any size will do. The player keeps the item, and it stands on the barrel beside
the stall, where only they see it. It works for one refresh, then they can pick again.

## Prices

Coins for one ordinary item without an order:

| Zone 1 (ticket 500) | | Zone 2 (ticket 2,500) | | Zone 3 (ticket 10,000) | |
|---|---|---|---|---|---|
| Chicken | 80 | Sheep | 580 | Cow | 2,200 |
| Rabbit | 90 | Goat | 600 | Emu | 3,000 |
| Duck | 100 | Pig | 650 | Horse | 3,800 |
| Frog | 120 | Llama | 1,100 | Ostrich | 3,900 |
| Turkey | 200 | Donkey | 1,150 | Buffalo | 4,200 |

| Zone 7 (ticket 1,500,000) | |
|---|---|
| Iguana | 380,000 |
| Armadillo | 415,000 |
| Vulture | 455,000 |
| Warthog | 460,000 |
| Baboon | 500,000 |

They follow from how long each animal's item takes to grow: one animal earns back a ticket to its
zone in about 1, 1.7 and 2 hours of selling (Zones 1, 2 and 3) and 3.3 hours in Zone 7, and in about half that with
orders. If ticket prices change, change these too.

Sold without an order, a Big item is worth 1.5 times as much, a Huge one 2 times and a Gigantic
one 3 times. The rebirth bonus is added on top of both orders and sales.

## Where the code is

- `src/shared/Config/Orders.luau`: prices, chances and how a list is made.
- `src/server/Services/OrderService.luau`: checks and pays. The player must be near Hank.
- `src/server/World/TradingPost.luau`: builds the stall, Hank, the board and the barrel.
- `src/client/UI/TradingUI.luau`: the windows.
- `docs/NETWORK_API.md`, "Orders and selling": the requests and state.
