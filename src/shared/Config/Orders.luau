--!strict
-- What the animals' items are worth, and how the order board is filled
-- (docs/ORDERS.md). Every price and chance is here.
--
--   Orders.price(key)              what the trader pays for one item without an order
--   Orders.generate(rng, options)  a fresh list of orders
--   Orders.windowAt(time)          the number of the 5 minutes that `time` (os.time) is in
--
-- `key` is a goods key: "<good id>" or "<good id>:Big" (Config/Goods.luau).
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
-- is in their bag. The rest can ask for anything in the game.
Orders.OWN_SHARE = 0.6

Orders.TRADER = {
	name = "Hank",
	title = "Hank's Trading Post",
	outfit = { shirt = Color3.fromRGB(246, 232, 204), pants = Color3.fromRGB(130, 96, 70), skin = Color3.fromRGB(240, 204, 172) },
}
Orders.REACH = 45 -- studs from the trader; past this the server refuses

-- Coins for one ordinary item, by the animal it comes from. Slower and
-- stronger animals give items that are worth more.
Orders.SPECIES_PRICE = {
	-- Zone 1
	Chicken = 80,
	Rabbit = 90,
	Duck = 100,
	Frog = 110,
	Turkey = 180,
	-- Zone 2
	Sheep = 200,
	Goat = 210,
	Pig = 240,
	Llama = 320,
	Donkey = 340,
	-- Zone 3
	Cow = 400,
	Emu = 420,
	Ostrich = 480,
	Horse = 520,
	Buffalo = 600,
} :: { [string]: number }
local DEFAULT_PRICE = 150 -- a new species nobody has priced yet

-- By AnimalInfo.SIZE_CLASSES id: times the ordinary price, and the chance that
-- an item asked for at random is that size.
Orders.SIZES = {
	{ id = "Gigantic", price = 40, chance = 0.01 },
	{ id = "Huge", price = 10, chance = 0.03 },
	{ id = "Big", price = 3, chance = 0.1 },
}

Orders.BUYERS = {
	"Miss Clementine", "The Bakery", "Sheriff Boone", "Grandma Pearl", "The Saloon", "Doc Willow",
	"Old Man Jeb", "The Schoolhouse", "Cookie the Cook", "Mayor Whitlock", "The Tailor", "Rosie May",
	"The General Store", "Banjo Pete", "The Blacksmith", "Widow Hargrove", "The Railroad", "Prospector Gus",
	"The Hotel", "Daisy Lou",
}

export type Item = { key: string, count: number }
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
			price *= size.price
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

-- Whether `goods` has everything an order asks for.
function Orders.canFill(order: Order, goods: { [string]: number }): boolean
	for _, item in order.items do
		if (goods[item.key] or 0) < item.count then
			return false
		end
	end
	return true
end

local function anyKey(rng: Random): string
	local good = Goods.LIST[rng:NextInteger(1, #Goods.LIST)]
	local roll = rng:NextNumber()
	for _, size in Orders.SIZES do
		if roll < size.chance then
			return Goods.key(good.id, size.id)
		end
		roll -= size.chance
	end
	return Goods.key(good.id)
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

-- options.own: keys the player can get themselves (repeat a key to make it
-- likelier). options.shown: the key they are showing off.
function Orders.generate(rng: Random, options: { own: { string }, shown: string? }): { Order }
	local buyers = table.clone(Orders.BUYERS)
	rng:Shuffle(buyers)
	local wanted: { [number]: boolean } = {}
	if options.shown and Goods.parse(options.shown) then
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
			return if #options.own > 0 and (own or wanted[i]) then ownKey() else anyKey(rng)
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
	if type(raw.shown) == "string" and Goods.parse(raw.shown) then
		out.shown = raw.shown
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
			if type(item) ~= "table" or type(item.key) ~= "string" or not Goods.parse(item.key) or not whole(item.count, 1) then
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
