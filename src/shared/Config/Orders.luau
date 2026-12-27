--!strict
-- What the animals' items are worth, and how the order board is filled
-- (docs/ORDERS.md). Every price and chance is here.
--
--   Orders.price(key)              what the trader pays for one item without an order
--   Orders.generate(rng, options)  a fresh list of orders
--   Orders.pick(order, goods)     which of the player's items would fill an order
--   Orders.fillAll(orders, goods) which orders to fill with which items for the most coins
--   Orders.multiplier(keys)       how many times the pay these items make it
--   Orders.payout(order, keys)    what it pays for exactly those items
--   Orders.windowAt(time)          the number of the 5 minutes that `time` (os.time) is in
--
-- `key` is a goods key: "<good id>", "<good id>:Big" or "<good id>:Big:Gold" (Config/Goods.luau).
-- Orders name goods by id alone. Any size counts, gold and diamond too, and those raise the pay.
-- Coins here are before the rebirth bonus, which LevelService.earnCoins adds.

local Finishes = require(script.Parent.Finishes)
local Goods = require(script.Parent.Goods)
local SizeWorth = require(script.Parent.SizeWorth)

local Orders = {}

Orders.REFRESH_SECONDS = 5 * 60 -- the same moment for every player
Orders.COUNT = 10
Orders.MAX_ITEMS = 3 -- an order asks for 1 to this many items

-- An order pays this many times what its items sell for. The lowest is well
-- above 1, so an order always beats selling.
Orders.BONUS_MIN = 2
Orders.BONUS_MAX = 3

-- How many of the next orders ask for the item a player shows off.
Orders.SHOWN_MIN = 3
Orders.SHOWN_MAX = 4

-- What the orders of one board are made from. They add up to COUNT. When a player
-- has nothing for one line, the next line down makes that order.
Orders.MIX = {
	{ from = "bag", orders = 3 }, -- items in their bag right now, never more than they have
	{ from = "animals", orders = 2 }, -- items their own animals give
	{ from = "rarity", orders = 3 }, -- items they don't have, from animals as rare as theirs
	{ from = "reach", orders = 2 }, -- any item from the zones they have unlocked
} :: { { from: string, orders: number } }

-- One board asks for the same item in at most this many orders, however much of it
-- a player has, so emptying the bag of everything else can't fill the board with one thing.
Orders.SAME_MAX = 4

-- Now and then a board has one order that asks for an item from the zone after the ones
-- they have unlocked, never from further ahead. This is the chance of it, for each board.
Orders.AHEAD_CHANCE = 0.35

Orders.TRADER = {
	name = "Hank",
	title = "Hank's Trading Post",
	outfit = { shirt = Color3.fromRGB(246, 232, 204), pants = Color3.fromRGB(130, 96, 70), skin = Color3.fromRGB(240, 204, 172) },
}
Orders.REACH = 45 -- studs from the trader; past this the server refuses

-- The worlds (Worlds.luau ids) whose animals the orders cover. The board shows the others locked.
Orders.WORLDS = { 1 }

-- Coins for one ordinary item, by the animal it comes from. Set from the time it
-- takes to grow (AnimalInfo growSeconds): change one and change the other by the same
-- share. One animal earns back a trip to its zone (Worlds.costTo) in half a minute of plain
-- selling in Zone 1, 5 minutes in Zone 2 and about 10 minutes from Zone 3 on, and in
-- about half that with orders, if every item is collected as soon as it is ready. Zones 1 and 2 are generous on purpose: a new player should
-- be ready for Zone 2 in 15 to 20 minutes. A price does nothing until its species has a good in Goods.luau.
Orders.SPECIES_PRICE = {
	-- Zone 1
	Frog = 260,
	Duck = 270,
	Chicken = 340,
	Rabbit = 350,
	Turkey = 600,
	-- Zone 2
	Sheep = 1450,
	Goat = 1500,
	Pig = 1600,
	Llama = 2350,
	Donkey = 2500,
	-- Zone 3
	Emu = 5800,
	Cow = 5200,
	Horse = 7000,
	Ostrich = 7400,
	Buffalo = 8800,
	-- Zone 4
	TreeFrog = 36000,
	Toucan = 40000,
	Koala = 46000,
	Sloth = 56000,
	Lemur = 48000,
	-- Zone 5
	Flamingo = 130000,
	Macaque = 150000,
	GiantTortoise = 210000,
	Crocodile = 185000,
	Hippo = 190000,
	-- Zone 6
	KomodoDragon = 520000,
	Anaconda = 540000,
	Gorilla = 580000,
	Jaguar = 600000,
	Tiger = 720000,
	-- Zone 7
	Iguana = 1200000,
	Armadillo = 1350000,
	Vulture = 1500000,
	Warthog = 1500000,
	Baboon = 1650000,
	-- Zone 8
	Meerkat = 3750000,
	Zebra = 4400000,
	Gazelle = 4000000,
	Hyena = 4650000,
	KingCobra = 5200000,
	-- Zone 9
	Giraffe = 9400000,
	Cheetah = 9600000,
	Rhino = 10500000,
	Lion = 10000000,
	Elephant = 11500000,
} :: { [string]: number }
local DEFAULT_PRICE = 150 -- a new species nobody has priced yet

-- By AnimalInfo.SIZE_CLASSES id, smallest first. A sized item sells for `times` the
-- ordinary price, a gold or diamond one for Finishes.times, and one that is both for the
-- two added together. Handed in for an order it multiplies the whole order's pay instead, and
-- the numbers of all the special items in it add up (Orders.multiplier). Selling can then never beat an order.
export type Size = { id: string, times: number }
Orders.SIZES = {
	{ id = "Big", times = SizeWorth.Big },
	{ id = "Huge", times = SizeWorth.Huge },
	{ id = "Gigantic", times = SizeWorth.Gigantic },
} :: { Size }

Orders.BUYERS = {
	"Miss Clementine", "The Bakery", "Sheriff Boone", "Grandma Pearl", "The Saloon", "Doc Willow",
	"Old Man Jeb", "The Schoolhouse", "Cookie the Cook", "Mayor Whitlock", "The Tailor", "Rosie May",
	"The General Store", "Banjo Pete", "The Blacksmith", "Widow Hargrove", "The Railroad", "Prospector Gus",
	"The Hotel", "Daisy Lou",
}

export type Item = { key: string, count: number } -- key is a good's id, never a sized key
export type Order = { buyer: string, items: { Item }, pay: number, done: boolean }

function Orders.windowAt(time: number): number
	return time // Orders.REFRESH_SECONDS
end

function Orders.windowEnd(window: number): number
	return (window + 1) * Orders.REFRESH_SECONDS
end

-- How many times the ordinary price an item of this size and finish is worth. A big gold
-- one is worth both numbers added together: 1.5 + 1.75 = 3.25.
function Orders.timesOf(class: string?, finish: string?): number
	local times = if finish then Finishes.times(finish) else 0
	for _, size in Orders.SIZES do
		if size.id == class then
			times += size.times
		end
	end
	return if times > 0 then times else 1
end

function Orders.price(key: string): number
	local good, class, finish = Goods.parse(key)
	if not good then
		return 0
	end
	local price = DEFAULT_PRICE
	for _, species in good.species do
		price = Orders.SPECIES_PRICE[species] or price
	end
	return price * Orders.timesOf(class, finish)
end

-- Every key of a good, the least valuable first. For the same price the ordinary
-- finish comes first.
local keysById: { [string]: { string } } = {}
function Orders.keysOf(id: string): { string }
	local keys = keysById[id]
	if not keys then
		keys = {}
		local place: { [string]: number } = {}
		for finish = #Finishes.LIST + 1, 1, -1 do -- rarest first there
			local info = Finishes.LIST[finish]
			for size = 0, #Orders.SIZES do
				local class = Orders.SIZES[size]
				local key = Goods.key(id, if class then class.id else nil, if info then info.id else nil)
				table.insert(keys, key)
				place[key] = #keys
			end
		end
		table.sort(keys, function(a, b)
			local pa, pb = Orders.price(a), Orders.price(b)
			return if pa == pb then place[a] < place[b] else pa < pb
		end)
		keysById[id] = keys
	end
	return keys
end

-- What a pile of goods, { [key] = count }, sells for without orders, and how
-- many items it is.
function Orders.pileValue(goods: { [string]: number }): (number, number)
	local coins, count = 0, 0
	for key, n in goods do
		local price = Orders.price(key)
		if price > 0 and n > 0 then
			coins += price * n
			count += n
		end
	end
	return coins, count
end

-- The good ids an order asks for, one entry for each single item.
function Orders.units(order: Order): { string }
	local units = {}
	for _, item in order.items do
		for _ = 1, item.count do
			table.insert(units, item.key)
		end
	end
	return units
end

-- The player's items that would fill an order, one key for each of its units,
-- the least valuable first so nothing special is spent by accident. Nil when
-- they don't have enough.
function Orders.pick(order: Order, goods: { [string]: number }): { string }?
	local used: { [string]: number } = {}
	local keys = {}
	for i, id in Orders.units(order) do
		for _, key in Orders.keysOf(id) do
			if (goods[key] or 0) > (used[key] or 0) then
				used[key] = (used[key] or 0) + 1
				keys[i] = key
				break
			end
		end
		if not keys[i] then
			return nil
		end
	end
	return keys
end

function Orders.canFill(order: Order, goods: { [string]: number }): boolean
	return Orders.pick(order, goods) ~= nil
end

-- How many of a good the player has, all sizes and finishes together.
function Orders.countAll(goods: { [string]: number }, id: string): number
	local n = 0
	for _, key in Orders.keysOf(id) do
		n += goods[key] or 0
	end
	return n
end

-- The biggest size among these items, or nil when all are ordinary.
function Orders.bestSize(keys: { string }): Size?
	local best: Size? = nil
	for _, key in keys do
		local _, class = Goods.parse(key)
		for _, size in Orders.SIZES do
			if size.id == class and (not best or size.times > best.times) then
				best = size
			end
		end
	end
	return best
end

-- The rarest finish among these items, or nil when all are ordinary.
function Orders.bestFinish(keys: { string }): Finishes.Finish?
	local best: Finishes.Finish? = nil
	for _, key in keys do
		local _, _, id = Goods.parse(key)
		local finish = Finishes.get(id)
		if finish and (not best or finish.times > best.times) then
			best = finish
		end
	end
	return best
end

-- What these items multiply an order's pay by: the numbers of all the special ones added
-- together, so two big ones make 1.5 + 1.5 = 3. Ordinary ones add nothing, and it is 1
-- when all are ordinary.
function Orders.multiplier(keys: { string }): number
	local times = 0
	for _, key in keys do
		local good, class, finish = Goods.parse(key)
		if good and (class or finish) then
			times += Orders.timesOf(class, finish)
		end
	end
	return if times > 0 then times else 1
end

function Orders.payout(order: Order, keys: { string }): number
	return math.floor(order.pay * Orders.multiplier(keys) + 0.5)
end

export type Fill = { index: number, keys: { string } } -- the order's place on the board, and one key for each unit

-- Which open orders to fill, and with which of the player's items, for the highest total
-- pay there is, and that total. Empty when they can't fill any.
--
-- Every order is tried three ways: with the most valuable items left, with the least
-- valuable, or not at all. Going from the best paid order down, the most valuable item left
-- is always right for the first way, because its number multiplies the largest pay. The least
-- valuable leave the special ones for others, and an order without any still gets its full pay.
function Orders.fillAll(list: { Order }, goods: { [string]: number }): ({ Fill }, number)
	type Open = { index: number, order: Order, units: { string }, most: number }
	type Pile = { keys: { string }, times: { number }, first: number, last: number, wanted: number }
	local piles: { [string]: Pile } = {} -- by good id: every single item they have, the least valuable first
	local open: { Open } = {}
	for index, order in list do
		if not order.done and Orders.canFill(order, goods) then
			table.insert(open, { index = index, order = order, units = Orders.units(order), most = 0 })
		end
	end
	table.sort(open, function(a, b)
		return if a.order.pay == b.order.pay then a.index < b.index else a.order.pay > b.order.pay
	end)
	for _, o in open do
		for _, id in o.units do
			local pile = piles[id]
			if not pile then
				pile = { keys = {}, times = {}, first = 1, last = 0, wanted = 0 }
				piles[id] = pile
			end
			pile.wanted += 1
		end
	end
	for id, pile in piles do
		for _, key in Orders.keysOf(id) do
			local times = Orders.multiplier({ key })
			for _ = 1, math.min(goods[key] or 0, pile.wanted) do -- the orders can't use more than that
				table.insert(pile.keys, key)
				table.insert(pile.times, if times > 1 then times else 0) -- ordinary ones add nothing
			end
		end
		pile.last = #pile.keys
	end
	-- The most each order could pay by itself, to give up early on ways that can't win.
	local rest = table.create(#open + 1, 0)
	for i = #open, 1, -1 do
		local o = open[i]
		local taken: { [string]: number } = {}
		local times = 0
		for _, id in o.units do
			local pile = piles[id]
			times += pile.times[pile.last - (taken[id] or 0)]
			taken[id] = (taken[id] or 0) + 1
		end
		o.most = o.order.pay * math.max(1, times)
		rest[i] = rest[i + 1] + o.most
	end

	local best, bestFills = 0, {} :: { Fill }
	local fills: { Fill } = {}
	local try: (i: number, pay: number) -> ()

	-- Fills order i from the valuable or the plain end of the piles, and goes on from there.
	local function fill(i: number, pay: number, valuable: boolean)
		local o = open[i]
		local keys, times = {}, 0
		for unit, id in o.units do
			local pile = piles[id]
			if pile.first > pile.last then
				break
			end
			local at = if valuable then pile.last else pile.first
			if valuable then
				pile.last -= 1
			else
				pile.first += 1
			end
			keys[unit] = pile.keys[at]
			times += pile.times[at]
		end
		-- Without anything special to hand in, the valuable end is no better than the plain one.
		if #keys == #o.units and (times > 0 or not valuable) then
			table.insert(fills, { index = o.index, keys = keys })
			try(i + 1, pay + o.order.pay * math.max(1, times))
			table.remove(fills)
		end
		for unit = 1, #keys do
			local pile = piles[o.units[unit]]
			if valuable then
				pile.last += 1
			else
				pile.first -= 1
			end
		end
	end

	function try(i: number, pay: number)
		if pay > best then
			best, bestFills = pay, table.clone(fills)
		end
		if i > #open or pay + rest[i] <= best then
			return
		end
		fill(i, pay, true)
		fill(i, pay, false)
		try(i + 1, pay)
	end
	try(1, 0)

	local total = 0
	for _, f in bestFills do
		total += Orders.payout(list[f.index], f.keys)
	end
	return bestFills, total
end

-- What an order's items would sell for in their ordinary size.
function Orders.sellValue(order: Order): number
	local coins = 0
	for _, item in order.items do
		coins += Orders.price(item.key) * item.count
	end
	return coins
end

-- What a player's orders can be made from: ids of goods (Config/Goods.luau).
export type Pools = {
	bag: { [string]: number }, -- how many they have, all sizes and finishes together
	animals: { string },
	rarity: { string },
	reach: { string },
	ahead: { string }, -- from the next zone (AHEAD_CHANCE)
	shown: string?, -- the one they are showing off
}

function Orders.generate(rng: Random, pools: Pools): { Order }
	local left = table.clone(pools.bag) -- what no order has asked for yet
	local asked: { [string]: number } = {} -- orders that ask for each good

	-- A good for the order that already asks for `counts`, or nil when that line has none.
	local function choose(from: string, counts: { [string]: number }): string?
		local ids: { string } = {}
		if from == "bag" then
			for id, n in left do
				if n > 0 then
					table.insert(ids, id)
				end
			end
			table.sort(ids)
		else
			ids = (pools :: any)[from]
		end
		local open = {}
		for _, id in ids do
			if counts[id] or (asked[id] or 0) < Orders.SAME_MAX then
				table.insert(open, id)
			end
		end
		return if #open > 0 then open[rng:NextInteger(1, #open)] else nil
	end

	-- When every line is at its limits, which happens with only Zone 1's few items
	-- to choose from: the one the fewest orders ask for.
	local function leastAsked(): string
		local best: string? = nil
		for _, id in pools.reach do
			if not best or (asked[id] or 0) < (asked[best] or 0) then
				best = id
			end
		end
		return best or Goods.LIST[1].id
	end

	local function makeOrder(buyer: string, line: number, first: string?): Order
		local total = rng:NextInteger(1, Orders.MAX_ITEMS)
		local counts: { [string]: number } = {}
		local items: { Item } = {}
		local value, n = 0, 0
		local function add(id: string)
			counts[id] = (counts[id] or 0) + 1
			left[id] = (left[id] or 0) - 1
			value += Orders.price(id)
			n += 1
			if counts[id] == 1 then
				table.insert(items, { key = id, count = 1 })
			else
				for _, item in items do
					if item.key == id then
						item.count += 1
					end
				end
			end
		end
		if first then
			add(first)
		end
		while n < total do
			local id = choose(Orders.MIX[line].from, counts)
			if id then
				add(id)
			elseif n > 0 then
				break -- a shorter order, rather than one that mixes in something out of reach
			elseif line < #Orders.MIX then
				line += 1
			else
				add(leastAsked())
			end
		end
		for id in counts do
			asked[id] = (asked[id] or 0) + 1
		end
		local pay = value * rng:NextNumber(Orders.BONUS_MIN, Orders.BONUS_MAX)
		return { buyer = buyer, items = items, pay = math.ceil(pay / 5) * 5, done = false }
	end

	local buyers = table.clone(Orders.BUYERS)
	rng:Shuffle(buyers)
	local lines = {} -- the line of MIX each order is made from
	for line, entry in Orders.MIX do
		for _ = 1, entry.orders do
			table.insert(lines, line)
		end
	end
	local shownOrders = 0
	if pools.shown and Goods.BY_ID[pools.shown] then
		shownOrders = rng:NextInteger(Orders.SHOWN_MIN, Orders.SHOWN_MAX)
	end
	-- The shown item takes the first lines, so what goes with it is something they have.
	local list = {}
	for i = 1, Orders.COUNT do
		local first = if i <= shownOrders then pools.shown else nil
		if i == Orders.COUNT and #pools.ahead > 0 and rng:NextNumber() < Orders.AHEAD_CHANCE then
			first = pools.ahead[rng:NextInteger(1, #pools.ahead)]
		end
		list[i] = makeOrder(buyers[i], lines[i], first)
	end
	rng:Shuffle(list)
	return list
end

-- A valid copy of saved orders. Without a usable list the window is -1, which
-- never matches the clock, so a new list gets made.
export type Saved = { window: number, list: { Order }, shown: string? }

local function whole(n: any, min: number): boolean
	return type(n) == "number" and n == n and n >= min and n < 1e9 and n % 1 == 0
end

function Orders.clean(raw: any): Saved
	local out: Saved = { window = -1, list = {}, shown = nil }
	if type(raw) ~= "table" then
		return out
	end
	-- Older saves could hold sized keys. A shown one keeps its good; a list with
	-- one is thrown away below.
	local shown = Goods.parse(raw.shown)
	if shown then
		out.shown = shown.id
	end
	if not whole(raw.window, 0) or type(raw.list) ~= "table" or #raw.list ~= Orders.COUNT then
		return out
	end
	local list: { Order } = {}
	for i, order in raw.list do
		if type(order) ~= "table" or type(order.buyer) ~= "string" or not whole(order.pay, 1) or type(order.items) ~= "table" or #order.items == 0 then
			return out
		end
		local items = {}
		for j, item in order.items do
			if type(item) ~= "table" or type(item.key) ~= "string" or not Goods.BY_ID[item.key] or not whole(item.count, 1) then
				return out
			end
			items[j] = { key = item.key, count = item.count }
		end
		list[i] = { buyer = order.buyer, items = items, pay = order.pay, done = order.done == true }
	end
	out.window = raw.window
	out.list = list
	return out
end

return Orders
