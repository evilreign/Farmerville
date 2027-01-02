# Orders and selling

Animals give items (see "What they give" in [ANIMALS.md](ANIMALS.md)). Hank's Trading Post,
beside the spawn, turns them into coins. Every price and chance is in
`src/shared/Config/Orders.luau`.

## Hank

Walk up to Hank and press **E**:

- **See the orders** opens the order board. The board beside the stall opens it too.
- **Sell what's in my hand** sells one of the item in the player's hand.
- **Sell everything** sells every item in the bag, after a second press to confirm.
- **Sell animals** is for selling the animals themselves (below).

## Selling animals

**Sell animals** opens the animals in the player's inventory (`UI/SellAnimals.luau`). A click
puts an X on one, another click takes it off, and **Sell** in the corner sells all with an X after asking once. Animals
on the farm aren't there, and the server refuses them: they go in the inventory first. An animal pays `ANIMAL_SHARE` (20%) of what one of its items sells
for, with its size and gold or diamond counted (`Orders.animalPrice`), and no rebirth bonus. That is for making
room, not for earning: keeping the animal gives a whole item every few minutes.

## Orders

- The board holds 10 orders. 4 ask for one item, 4 for two and 2 for three (`SIZES_OF_BOARD`), before the next rule. Each can be filled once.
- All orders of a board are worth about the same: the items of each sell for at least 25% of what those of the best one do
  (`LEAST_SHARE`), so the best order usually pays 3 to 5 times the worst and at most 6. An order that comes out lower asks for more items that
  make up for it, and pays for those too: ones the player has if that is enough, otherwise ones their animals give, otherwise any they
  have unlocked. An order for three swaps its cheapest item instead, but never an advertised one.
  - A ready order (below) takes them from what is left in the bag, or from another ready one that can miss it. When there is nothing, it asks
    for an item the player lacks and isn't ready any more, so with few valuable items in the bag fewer orders are ready.
  - The 3 orders that are always ready come first. When the bag, or a farm that makes up for an empty bag, has nothing valuable
    enough for those, they share what there is and pay less than the others.
- An order pays 2 to 3 times what its items sell for, so it always beats selling.
  Each notice shows how many times more, and how many coins more. The open order with
  the highest multiplier is marked **Best deal!** On a tie it is the one that pays more coins.
- New orders come every 5 minutes, at the same moment for everyone. Each player has their
  own list. It is saved, so leaving and rejoining doesn't give a new one.
- Every new board has at least 3 orders the player can fill right away, all of them together, with what is in their bag
  at that moment. How many there are is by chance (`Orders.READY`):

  | Ready orders | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
  |---|---|---|---|---|---|---|---|---|
  | Chance | 12% | 28% | 28% | 20% | 7% | 3% | 1.5% | 0.5% |

  - With fewer than 3 items in the bag that can be asked for, it is one order for each. Orders for a single item their own animals give make up the 3.
  - One kind of item can fill at most 4 orders (`SAME_MAX`), so a bag with only that has 3 or 4 ready.
  - With 3 or more of everything they can be asked for, which mostly happens with only Zone 1 unlocked, all 10 are ready.
  - A player with nothing in their bag and no animals has none.
  - Fewer than the chance gave when the bag can't make them all worth enough, never fewer than 3.
- The other orders ask for at least one item more than the player has (`Orders.MIX`). There are 7 of these at most, and
  which ones are left out on a board with more ready orders is by chance:

  | Orders | Made from |
  |---|---|
  | 2 | Items their own animals give |
  | 2 | Items they don't have, from their newest zone or from animals of the same rarity as theirs (the one that sets feed and fence) |
  | 3 | Anything from the zones they have unlocked |

  When there is nothing for one line, the next one makes that order. Checks: `lune run tests/order_ready/check.luau`
- Newer items come up more. The items of the furthest zone with a ticket weigh 1 together, those of the zone before 0.3, then 0.09, and
  no zone less than 0.05 (`OLDER_WEIGHT`, `OLDEST_WEIGHT`), so every zone keeps coming up. An order with only new items so
  far takes an old one next more easily, and the other way around (`MIXED_WEIGHT`).
- Older items the player has a Big, Huge, Gigantic, gold or diamond one of weigh 0.5 together in the orders made from the bag
  (`SPECIAL_WEIGHT`), so those can be used whatever zone they are from. One such item finds an order on most boards.
- An item comes up less with every order of the board that already asks for it, and when it was on the last board (`ASKED_WEIGHT`, `LAST_WEIGHT`).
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
- One board has the orders of every world: there is nothing to pick a world with.

## Advertising an item

At the bottom of the board a player picks an item and presses **Advertise**. At least 3 of the
next 10 orders ask for it. Any size or finish will do. The player keeps the item, and it stands on the barrel beside
the stall, where only they see it. It works for one refresh, then they can pick again.
**Take out** stops it before that. An advertised item is never replaced: another one only goes to a free place.

From the moment they have been in World 2 there is a second place with its own **Advertise** button, for good (`slotsOf` in
OrderService; until then it shows a lock). It takes a different item, or another kind of the same one, such as a
Big and a Diamond Cow Milk. Orders never ask for a size or finish, so for those "both" means two Cow Milk in one order. Each of the two gets at least 3 orders, and an order for them asks for
both at once 75% of the time (`TOGETHER_CHANCE`), otherwise for one of them. Checks: `lune run tests/order_variety/check.luau`
and `lune run tests/advertise/check.luau`.

## The delivery truck

Hank's truck stands beside the order board with its tailgate down, on the grass between his stall and the leftmost leaderboard.
Its road is laid past the trees and rocks of the baked map: when a later bake or handwork puts something there, move `HOME` in
`src/shared/Config/OrderTruck.luau`.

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
8 minutes and 13 minutes of selling, if every item is collected at once, and in about half that with orders. If ticket prices or
growing times change, change these too.

Zones 4 to 9 follow the same rule, at 13 to 30 minutes a trip: from 16,000 (Tree Frog) in Zone 4 to
2,900,000 (Elephant) in Zone 9. What one board pays a full farm sets the prices of the late upgrades ([UPGRADES.md](UPGRADES.md)), so change them together. All of them are in `Orders.SPECIES_PRICE`.
World 2's go on from 4,400,000 (Skunk) to 1,400,000,000 (Brachiosaurus), twice as much each zone.
Its animals take longer to grow, 15 seconds more each from Kentrosaurus (960) to Brachiosaurus (1,410), so a later one always earns more an hour.
World 2's tickets count the rebirth bonus in, because it is up to 14.8 times by then: one animal earns back the way to its zone in 13 to 20 minutes
of plain selling with the rebirths a player has when they get there. Check: `lune run tests/world2_prices/check.luau`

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
