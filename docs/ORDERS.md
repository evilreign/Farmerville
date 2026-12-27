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
  Each notice shows how many times more, and how many coins more. The open order with
  the highest multiplier is marked **Best deal!** On a tie it is the one that pays more coins.
- New orders come every 5 minutes, at the same moment for everyone. Each player has their
  own list. It is saved, so leaving and rejoining doesn't give a new one.
- Each board is partly made for the player (`Orders.MIX`):

  | Orders | Made from |
  |---|---|
  | 3 | Items in their bag at that moment, never more than they have, except where the rule below asks for a newer item |
  | 2 | Items their own animals give |
  | 3 | Items they don't have, from animals of the same rarity as theirs (the one that sets feed and fence) |
  | 2 | Anything from the zones they have unlocked |

  When there is nothing for one line, the next one makes that order.
- Each order of the last two lines has a 35% chance to lean towards the bag as well (`LEAN_CHANCE`), from Zone 2 on: it takes items the
  player has where the rules below allow, and never more than they have. The others stay random. With a well-filled bag
  about 5 of the 10 orders can be filled at once. Holding a lot of one item doesn't make more orders ask for it than `SAME_MAX`.
- An order with an item from one zone before the player's newest asks for at least 2 items, which can all be from that
  zone. One with an item from further back asks for at least 3 (`Orders.leastItems`), and at least one of them is from the
  newest zone (`Orders.NEEDS_NEW`), once the player owns an animal or item from there. So a cheap Zone 1 item comes as part of an order that pays well. New is the
  furthest zone with a ticket, and the zone of an animal from further on.
- Each board aims for 5 orders with old and new items, 3 with only new ones and 2 from the zone before (`Orders.AGES`).
- Right after buying a ticket, the orders made from a player's bag and animals ask for anything they have, in those same
  numbers, so they can still fill some. The other orders already ask for items from the new zone.
- The items the fewest orders ask for so far are picked first, and those that weren't on the last board before those that were.
- Orders ask for items from the zones the player has unlocked. Buying a zone's ticket unlocks it and the
  zones before it (`unlockedZone` in PlayerData, set by TicketService), from the next board on. Zone 1 is
  always unlocked. Owning an animal, however they got it, unlocks its own zone too, but not the ones in between, for
  as long as they own it. About one board in three has one order for an item from the zone after the furthest one with a ticket
  (`AHEAD_CHANCE`), and nothing is ever asked for from further ahead.
- Walking in on admin perks unlocks nothing. Saves from before this was kept start at the furthest zone the player
  had been to. An admin's starts at the tickets they hold, because their index and animals can come from testing.
- At most 4 orders on a board ask for the same item (`SAME_MAX`). What a player holds changes which items are
  asked for, never the 2 to 3 times pay.
- Orders never ask for a size. A player can hand in a bigger item where an ordinary one is asked
  for, and the pay for the whole order goes up: Big 1.5x, Huge 2x, Gigantic 3x. The numbers of
  all the special items in the order add up (`Orders.multiplier`), so two Big ones make 1.5 + 1.5 = 3x. Ordinary
  ones add nothing.
  If they own a bigger one that fits, **Fill** asks which to hand in.
  A banner on the board gives the rule.
- **Fill Orders** fills everything the player can at once, with the items that give the highest total
  payout (`Orders.fillAll`). It first warns that this uses their special items, and lists which.
- The list to advertise from shows every kind of item apart, with the inventory's size, Gold and Diamond badges.
  The most valuable come first, with those bonuses counted (`Orders.price`), as in the sheets for handing in.
  Hank advertises the good itself, so the orders ask for an ordinary one and any kind fits.
- Admins also have **Refresh**, which gives them a new board right away by the same rules.
- Gold and diamond items do the same: Gold 1.75x and Diamond 2.75x, a little more than Big and a little less
  than Gigantic. An item that is both, such as a Big Gold one, counts for the two added together (1.5 + 1.75 = 3.25x),
  just as it does when sold.
  So an order still always pays at least twice what the same items sell for.
- What gets handed in without asking is the least valuable first (`Orders.keysOf`): ordinary, Big,
  Gold, Huge, then the rest by price.
- The board has a tab for each world. World 2 and World 3 are locked until their ids are in
  `Orders.WORLDS`; their orders still have to be built.

## Advertising an item

At the bottom of the board a player picks an item and presses **Advertise**. At least 3 of the
next 10 orders ask for it. Any size or finish will do. The player keeps the item, and it stands on the barrel beside
the stall, where only they see it. It works for one refresh, then they can pick again.

## The delivery truck

Hank's truck stands beside the order board with its tailgate down, on the grass between the board and the big oak.

- Every order you fill hops into the bed as one box. The truck holds 18.
- 30 seconds after the last box it shuts its tailgate, the driver waves, and it drives south over the meadow and fades out.
  An empty truck just waits. A full one leaves after 2 seconds.
- 20 seconds later it comes back empty, turns and backs into its place. Orders can be filled all the time: boxes for a truck that is
  away or full wait on the grass beside its place, and it comes back after 3 seconds to get them.
- Everyone has a truck of their own that only they see, because everyone has their own orders. It is only for show: the server
  and the pay know nothing of it, and it starts empty when you join.
- It is solid only while it is parked, and not until you have stepped away from it, so it can't hit you or shut you in.
- Until its models are imported ([ASSETS.md](ASSETS.md)) there is no truck.

## Prices

Coins for one ordinary item without an order:

| Zone 1 (trip 150) | | Zone 2 (trip 2,000) | | Zone 3 (trip 10,000) | |
|---|---|---|---|---|---|
| Frog | 260 | Sheep | 970 | Cow | 2,600 |
| Duck | 270 | Goat | 1,000 | Emu | 2,900 |
| Chicken | 340 | Pig | 1,050 | Horse | 3,500 |
| Rabbit | 350 | Llama | 1,550 | Ostrich | 3,700 |
| Turkey | 600 | Donkey | 1,700 | Buffalo | 4,400 |

They follow from how long each animal's item takes to grow (1 to 2 minutes in Zone 1, 3 to 4 in
Zone 2, 5 to 7 in Zone 3): one animal earns back a trip to its zone (`Worlds.costTo`) in about half a minute,
8 minutes and 20 minutes of selling, if every item is collected at once, and in about half that with orders. If ticket prices or
growing times change, change these too.

Zones 4 to 9 follow the same rule, at about 20 minutes a trip: from 18,000 (Tree Frog) in Zone 4 to
5,750,000 (Elephant) in Zone 9. All of them are in `Orders.SPECIES_PRICE`.

Sold without an order, a Big item is worth 1.5 times as much, a Huge one 2 times and a Gigantic
one 3 times (`src/shared/Config/SizeWorth.luau`). A gold item is worth 1.75 times as much and a diamond one 2.75 times
(`times` in `Finishes.luau`, which follows Big and Gigantic). One that is both is worth the two numbers added together. The rebirth bonus is added on top of both orders and sales.

## Where the code is

- `src/shared/Config/Orders.luau`: prices, chances and how a list is made.
- `src/server/Services/OrderService.luau`: checks and pays. The player must be near Hank.
- `src/server/World/TradingPost.luau`: builds the stall, Hank, the board and the barrel.
- `src/client/UI/TradingUI.luau`: the windows.
- `src/client/OrderTruck.luau`: the delivery truck. Its road, times and boxes are in `src/shared/Config/OrderTruck.luau`, its
  model in `assets/blender/order_truck.py`, its clips (`Truck_...`) in `assets/animation/decor_truck.py`, and
  `tests/order_truck` checks it.
- `docs/NETWORK_API.md`, "Orders and selling": the requests and state.
