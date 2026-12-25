--!strict
-- What the animals' items are worth, and how the order board is filled
-- (docs/ORDERS.md). Every price and chance is here.
--
--   Orders.price(key)              what the trader pays for one item without an order
--   Orders.generate(rng, options)  a fresh list of orders
--   Orders.pick(order, goods)     which of the player's items would fill an order
--   Orders.payout(order, keys)    what it pays for exactly those items
--   Orders.windowAt(time)          the number of the 5 minutes that `time` (os.time) is in
--
-- `key` is a goods key: "<good id>" or "<good id>:Big" (Config/Goods.luau).
-- Orders name goods by id alone. Any size counts, and a sized one raises the pay.
-- Coins here are before the rebirth bonus, which LevelService.earnCoins adds.

local Goods = require(script.Parent.Goods)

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

-- The share of orders made only from what the player's own animals give or what
-- is in their bag. The rest can also ask for things from the next zone (OrderService).
Orders.OWN_SHARE = 0.6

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
-- share. One animal earns back a trip to its zone (Worlds.costTo) in about 1 minute of plain
-- selling in Zone 1, a quarter of an hour in Zone 2 and 40 minutes in Zone 3, and in
-- about half that with orders, if every item is collected as soon as it is ready. Zones 1 and 2 are generous on purpose: a new player should
-- be ready for Zone 2 in 15 to 20 minutes. A price does nothing until its species has a good in Goods.luau.
Orders.SPECIES_PRICE = {
	-- Zone 1
	Frog = 130,
	Duck = 135,
	Chicken = 170,
	Rabbit = 175,
	Turkey = 300,
	-- Zone 2
	Sheep = 480,
	Goat = 500,
	Pig = 530,
	Llama = 780,
	Donkey = 830,
	-- Zone 3
	Emu = 1450,
	Cow = 1300,
	Horse = 1750,
	Ostrich = 1850,
	Buffalo = 2200,
	-- Zone 4
	TreeFrog = 9000,
	Toucan = 10000,
	Koala = 11500,
	Sloth = 14000,
	Lemur = 12000,
	-- Zone 5
	Flamingo = 33000,
	Macaque = 38000,
	GiantTortoise = 53000,
	Crocodile = 46000,
	Hippo = 48000,
	-- Zone 6
	KomodoDragon = 130000,
	Anaconda = 135000,
	Gorilla = 145000,
	Jaguar = 150000,
	Tiger = 180000,
	-- Zone 7
	Iguana = 300000,
	Armadillo = 340000,
	Vulture = 370000,
	Warthog = 375000,
	Baboon = 410000,
	-- Zone 8
	Meerkat = 940000,
	Zebra = 1100000,
	Gazelle = 1000000,
	Hyena = 1160000,
	KingCobra = 1300000,
	-- Zone 9
	Giraffe = 2350000,
	Cheetah = 2400000,
	Rhino = 2650000,
	Lion = 2500000,
	Elephant = 2900000,
} :: { [string]: number }
local DEFAULT_PRICE = 150 -- a new species nobody has priced yet

-- By AnimalInfo.SIZE_CLASSES id, smallest first. A sized item sells for `times` the
-- ordinary price. Handed in for an order it multiplies the whole order's pay
-- instead: the biggest one counts, once. Selling can then never beat an order.
export type Size = { id: string, times: number }
Orders.SIZES = {
	{ id = "Big", times = 1.5 },
	{ id = "Huge", times = 2 },
	{ id = "Gigantic", times = 3 },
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

function Orders.price(key: string): number
	local good, class = Goods.parse(key)
	if not good then
		return 0
	end
	local price = DEFAULT_PRICE
	for _, species in good.species do
		price = Orders.SPECIES_PRICE[species] or price
	end
	for _, size in Orders.SIZES do
		if size.id == class then
			price *= size.times
		end
	end
	return price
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
-- the smallest sizes first so nothing special is spent by accident. Nil when
-- they don't have enough.
function Orders.pick(order: Order, goods: { [string]: number }): { string }?
	local used: { [string]: number } = {}
	local keys = {}
	for i, id in Orders.units(order) do
		local choices = { id }
		for _, size in Orders.SIZES do
			table.insert(choices, Goods.key(id, size.id))
		end
		for _, key in choices do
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

-- How many of a good the player has, all sizes together.
function Orders.countAll(goods: { [string]: number }, id: string): number
	local n = goods[id] or 0
	for _, size in Orders.SIZES do
		n += goods[Goods.key(id, size.id)] or 0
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

function Orders.payout(order: Order, keys: { string }): number
	local size = Orders.bestSize(keys)
	return math.floor(order.pay * (if size then size.times else 1) + 0.5)
end

-- What an order's items would sell for in their ordinary size.
function Orders.sellValue(order: Order): number
	local coins = 0
	for _, item in order.items do
		coins += Orders.price(item.key) * item.count
	end
	return coins
end

local function makeOrder(rng: Random, buyer: string, first: { string }, total: number, nextKey: () -> string): Order
	local items: { Item } = {}
	local value = 0
	for i = 1, total do
		local key = first[i] or nextKey()
		value += Orders.price(key)
		local known = false
		for _, item in items do
			if item.key == key then
				item.count += 1
				known = true
			end
		end
		if not known then
			table.insert(items, { key = key, count = 1 })
		end
	end
	local pay = value * rng:NextNumber(Orders.BONUS_MIN, Orders.BONUS_MAX)
	return { buyer = buyer, items = items, pay = math.ceil(pay / 5) * 5, done = false }
end

-- options.own: ids of goods the player can get themselves. options.any: ids an order
-- outside OWN_SHARE may ask for, or nil for every good. options.shown: the id of the
-- one they are showing off.
function Orders.generate(rng: Random, options: { own: { string }, any: { string }?, shown: string? }): { Order }
	local any: { string } = options.any or {}
	if #any == 0 then
		any = {}
		for _, good in Goods.LIST do
			table.insert(any, good.id)
		end
	end
	local buyers = table.clone(Orders.BUYERS)
	rng:Shuffle(buyers)
	local wanted: { [number]: boolean } = {}
	if options.shown and Goods.BY_ID[options.shown] then
		local places = {}
		for i = 1, Orders.COUNT do
			places[i] = i
		end
		rng:Shuffle(places)
		for i = 1, rng:NextInteger(Orders.SHOWN_MIN, Orders.SHOWN_MAX) do
			wanted[places[i]] = true
		end
	end
	local function ownKey(): string
		return options.own[rng:NextInteger(1, #options.own)]
	end
	local list = {}
	for i = 1, Orders.COUNT do
		local own = #options.own > 0 and rng:NextNumber() < Orders.OWN_SHARE
		local first = if wanted[i] then { options.shown :: string } else {}
		list[i] = makeOrder(rng, buyers[i], first, rng:NextInteger(1, Orders.MAX_ITEMS), function()
			-- What goes with a shown item is always something they can get.
			return if #options.own > 0 and (own or wanted[i]) then ownKey() else any[rng:NextInteger(1, #any)]
		end)
	end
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
