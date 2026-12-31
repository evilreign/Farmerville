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
--   Orders.animalPrice(species, class, finish)  what an animal itself sells for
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
-- How many orders of a board ask for 1, 2 and 3 items. They add up to COUNT. An order gets
-- shorter when the player has too little for it, and longer only to be worth enough (LEAST_SHARE).
Orders.SIZES_OF_BOARD = { 4, 4, 2 }
Orders.MAX_ITEMS = #Orders.SIZES_OF_BOARD

-- An order pays this many times what its items sell for. The lowest is well
-- above 1, so an order always beats selling.
Orders.BONUS_MIN = 2
Orders.BONUS_MAX = 3

-- How many of the next orders ask for the item a player shows off. With two items, for each of them.
Orders.SHOWN_MIN = 3
Orders.SHOWN_MAX = 4
-- With two items shown off: the chance that an order for them asks for both at once.
Orders.TOGETHER_CHANCE = 0.75

-- How many orders of a new board the player can fill right away, all of them together, with what is
-- in their bag, and how often it is that many: { orders, weight }. The weights add up to 100.
-- With too little in the bag it is as many as that is enough for, and orders for one item their own
-- animals give make up the least number. With 3 or more of everything they can be asked for, it is more.
-- With few valuable items in the bag it is less, so that every order is worth enough (LEAST_SHARE).
Orders.READY = {
	{ 3, 12 },
	{ 4, 28 },
	{ 5, 28 },
	{ 6, 20 },
	{ 7, 7 },
	{ 8, 3 },
	{ 9, 1.5 },
	{ 10, 0.5 },
}
Orders.READY_MIN = Orders.READY[1][1]

-- What the other orders of a board are made from. They add up to COUNT - READY_MIN; a board with more
-- ready orders leaves some out by chance. When a player has nothing for one line, the next line
-- down makes that order. Each asks for at least one item more than they have, where there is one.
Orders.MIX = {
	{ from = "animals", orders = 2 }, -- items their own animals give
	{ from = "rarity", orders = 2 }, -- items they don't have, from their newest zone or from animals as rare as theirs
	{ from = "reach", orders = 3 }, -- any item from the zones they have unlocked
} :: { { from: string, orders: number } }

-- Newer items come up more. The items of the furthest zone the player has unlocked weigh 1
-- together, and those of each zone before that this many times the zone after it, but never
-- less than OLDEST_WEIGHT, so that every zone keeps coming up.
Orders.OLDER_WEIGHT = 0.3
Orders.OLDEST_WEIGHT = 0.05
-- What the older items in their bag that are big, gold and so on weigh together, when an
-- order is made from the bag. Players should get to use those, whatever zone they are from.
Orders.SPECIAL_WEIGHT = 0.5
-- To mix them: this many times the weight for an old item in an order with only new ones so
-- far, and the other way around.
Orders.MIXED_WEIGHT = 3

-- One board asks for the same item in at most this many orders, however much of it
-- a player has, so emptying the bag of everything else can't fill the board with one thing.
Orders.SAME_MAX = 4

-- For variety an item weighs less with every order of this board that asks for it, and when
-- the board before asked for it.
Orders.ASKED_WEIGHT = 0.65
Orders.LAST_WEIGHT = 0.75

-- Now and then a board has one order that asks for an item from the zone after the ones
-- they have unlocked, never from further ahead. This is the chance of it, for each board.
Orders.AHEAD_CHANCE = 0.35

-- All orders of a board are worth about the same: the items of each sell for at least this share of
-- what those of the board's best order do. One that comes out lower gets more items to make up for
-- it: ones they have where that is enough, otherwise their animals', otherwise any they have unlocked.
-- An order that is full already swaps its cheapest item, never an advertised one. A ready order takes
-- them from what is left in the bag, or from another ready one that can miss it. Without any there
-- it asks for an item they lack and isn't ready any more, but never with only READY_MIN ready ones:
-- those can stay below this when the bag has nothing better.
Orders.LEAST_SHARE = 0.25

Orders.TRADER = {
	name = "Hank",
	title = "Hank's Trading Post",
	outfit = { shirt = Color3.fromRGB(246, 232, 204), pants = Color3.fromRGB(130, 96, 70), skin = Color3.fromRGB(240, 204, 172) },
}
Orders.REACH = 45 -- studs from the trader; past this the server refuses

-- Coins for one ordinary item, by the animal it comes from. Set from the time it
-- takes to grow (AnimalInfo growSeconds): change one and change the other by the same
-- share. One animal earns back a trip to its zone (Worlds.costTo) in half a minute of plain
-- selling in Zone 1, 8 minutes in Zone 2 and 20 to 30 minutes from Zone 3 on, and in
-- about half that with orders, if every item is collected as soon as it is ready.
-- What a board pays a full farm sets the prices of the late upgrades: change both (docs/UPGRADES.md). Zones 1 and 2 are generous on purpose: a new player should
-- be ready for Zone 2 in 15 to 20 minutes. A price does nothing until its species has a good in Goods.luau.
Orders.SPECIES_PRICE = {
	-- Zone 1
	Frog = 260,
	Duck = 270,
	Chicken = 340,
	Rabbit = 350,
	Turkey = 600,
	-- Zone 2
	Sheep = 970,
	Goat = 1000,
	Pig = 1050,
	Llama = 1550,
	Donkey = 1700,
	-- Zone 3
	Emu = 2900,
	Cow = 2600,
	Horse = 3500,
	Ostrich = 3700,
	Buffalo = 4400,
	-- Zone 4
	TreeFrog = 16000,
	Toucan = 18000,
	Koala = 20500,
	Sloth = 25000,
	Lemur = 21500,
	-- Zone 5
	Flamingo = 52000,
	Macaque = 60000,
	GiantTortoise = 84000,
	Crocodile = 74000,
	Hippo = 76000,
	-- Zone 6
	KomodoDragon = 180000,
	Anaconda = 190000,
	Gorilla = 205000,
	Jaguar = 210000,
	Tiger = 250000,
	-- Zone 7
	Iguana = 360000,
	Armadillo = 405000,
	Vulture = 450000,
	Warthog = 450000,
	Baboon = 495000,
	-- Zone 8
	Meerkat = 950000,
	Zebra = 1100000,
	Gazelle = 1000000,
	Hyena = 1150000,
	KingCobra = 1300000,
	-- Zone 9
	Giraffe = 2350000,
	Cheetah = 2400000,
	Rhino = 2600000,
	Lion = 2500000,
	Elephant = 2900000,
	-- World 2, twice as much each zone. That pays for runs and bulls 19 to 36 and the last boots and lassos on the way.
	-- World 2, zone 1 (Mine Entrance)
	Skunk = 4400000,
	RedFox = 4600000,
	BighornSheep = 4800000,
	Wolverine = 5100000,
	Cougar = 5300000,
	-- World 2, zone 2 (Gem Tunnels)
	Dodo = 8700000,
	Procoptodon = 9200000,
	IrishElk = 9700000,
	Andrewsarchus = 10000000,
	Megatherium = 11000000,
	-- World 2, zone 3 (The Breakthrough)
	Compsognathus = 17000000,
	Protoceratops = 18000000,
	Gallimimus = 19000000,
	Plateosaurus = 20000000,
	Kentrosaurus = 21000000,
	-- World 2, zone 4 (Glowcap Forest)
	Microraptor = 35000000,
	Psittacosaurus = 37000000,
	GlowcapStag = 39000000,
	Iguanodon = 40000000,
	Arthropleura = 42000000,
	-- World 2, zone 5 (Crystal Caverns)
	Carbuncle = 70000000,
	Caihong = 74000000,
	Pulmonoscorpius = 77000000,
	Ankylosaurus = 81000000,
	Kosmoceratops = 85000000,
	-- World 2, zone 6 (Frozen Vault)
	Leaellynasaura = 140000000,
	DireWolf = 150000000,
	WoollyRhino = 150000000,
	Yeti = 160000000,
	WoollyMammoth = 170000000,
	-- World 2, zone 7 (Bone Canyon)
	Velociraptor = 280000000,
	Pteranodon = 290000000,
	Pachycephalosaurus = 310000000,
	Utahraptor = 320000000,
	Stegosaurus = 340000000,
	-- World 2, zone 8 (Lava Fields)
	FireSalamander = 560000000,
	Concavenator = 590000000,
	Carnotaurus = 620000000,
	Spinosaurus = 650000000,
	TRex = 680000000,
	-- World 2, zone 9 (Golden City)
	Griffin = 1100000000,
	Tsintaosaurus = 1200000000,
	Quetzalcoatlus = 1200000000,
	Giganotosaurus = 1300000000,
	Brachiosaurus = 1400000000,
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

-- An animal sells for this share of what one of its items does. Low on purpose: selling is for making
-- room, and must stay a worse way to earn than keeping the animal, which gives a whole item every few minutes.
Orders.ANIMAL_SHARE = 0.2

-- Coins for the animal itself. Exactly this, without the rebirth bonus.
function Orders.animalPrice(species: string, class: string?, finish: string?): number
	return math.floor((Orders.SPECIES_PRICE[species] or DEFAULT_PRICE) * Orders.timesOf(class, finish) * Orders.ANIMAL_SHARE + 0.5)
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
	shown: { string }?, -- what they are showing off: one goods key, or two. Those can be of the same good, such as a Big and a Diamond one
	zonesBack: { [string]: number }, -- for each good, how many zones before their newest one it is from; 0 is new
	special: { [string]: boolean }, -- goods they have a bigger, gold or diamond one of
	last: { [string]: boolean }, -- what the board before this one asked for
}

local SPECIAL = -1

-- What each order for the shown items has to ask for. Every item gets SHOWN_MIN to SHOWN_MAX
-- orders, those for both at once counted for each. Orders don't ask for a size or finish, so with two
-- kinds of the same good "both" is two of it, and the same orders are for the one and the other.
-- `shown` are ids of goods.
local function shownOrders(rng: Random, shown: { string }): { { string } }
	local plan = {}
	if #shown == 0 then
		return plan
	end
	local each = rng:NextInteger(Orders.SHOWN_MIN, Orders.SHOWN_MAX)
	local a, b = shown[1], shown[2]
	if not b then
		for _ = 1, each do
			table.insert(plan, { a })
		end
		return plan
	end
	if a == b then
		for _ = 1, each do
			table.insert(plan, if rng:NextNumber() < Orders.TOGETHER_CHANCE then { a, b } else { a })
		end
		return plan
	end
	local forA, forB = 0, 0
	while forA < each or forB < each do
		if math.max(forA, forB) < Orders.SHOWN_MAX and rng:NextNumber() < Orders.TOGETHER_CHANCE then
			forA, forB = forA + 1, forB + 1
			table.insert(plan, { a, b })
		elseif forA < forB or (forA == forB and rng:NextNumber() < 0.5) then
			forA += 1
			table.insert(plan, { a })
		else
			forB += 1
			table.insert(plan, { b })
		end
	end
	return plan
end

-- Which of the orders for shown items are ready: as many as the bag is enough for, up to `target`.
-- Where one for two items would keep the board below READY_MIN it becomes one for each, so every
-- shown item still gets its orders. Also how many are ready.
local function readyShown(plan: { { string } }, bag: { [string]: number }, target: number): ({ { string } }, { boolean }, number)
	local left = table.clone(bag)
	local out: { { string } }, isReady: { boolean }, ready = {}, {}, 0
	local function add(first: { string })
		local need: { [string]: number } = {}
		local enough = ready < target
		for _, id in first do
			need[id] = (need[id] or 0) + 1
			enough = enough and need[id] <= (left[id] or 0)
		end
		if #first == 2 and ready < Orders.READY_MIN then
			local after = 0 -- ready orders the rest of the bag is enough for
			for id, n in left do
				after += math.clamp(n - (need[id] or 0), 0, Orders.SAME_MAX)
			end
			local some = (left[first[1]] or 0) > 0 or (left[first[2]] or 0) > 0
			if some and (not enough or after < Orders.READY_MIN - ready - 1) then
				add({ first[1] })
				if first[1] ~= first[2] then
					add({ first[2] })
				end
				return
			end
		end
		table.insert(out, first)
		table.insert(isReady, enough)
		if enough then
			ready += 1
			for _, id in first do
				left[id] -= 1
			end
		end
	end
	for _, first in plan do
		add(first)
	end
	-- Room on the board for the least number of ready ones.
	for i = #out, 1, -1 do
		if #out - ready > Orders.COUNT - Orders.READY_MIN and not isReady[i] then
			table.remove(out, i)
			table.remove(isReady, i)
		end
	end
	return out, isReady, ready
end

function Orders.generate(rng: Random, pools: Pools): { Order }
	local left = table.clone(pools.bag) -- what no ready order has asked for yet
	local asked: { [string]: number } = {} -- orders that ask for each good

	-- A good for the order that already asks for `counts`, or nil when that line has none.
	-- With `least`, only one that sells for that much, and with `fits` only one it is true for.
	local function choose(from: string, counts: { [string]: number }, least: number?, fits: ((id: string) -> boolean)?): string?
		local ids: { string } = {}
		if from == "bag" then
			for id, n in left do
				if n > 0 then
					table.insert(ids, id)
				end
			end
			table.sort(ids)
		else
			ids = (pools :: any)[if from == "farm" then "animals" else from]
		end
		local hasNew, hasOld = false, false
		for id in counts do
			if (pools.zonesBack[id] or 0) > 0 then
				hasOld = true
			else
				hasNew = true
			end
		end
		-- The special older items count as a zone of their own, with SPECIAL as its place.
		local open: { string }, groups: { number }, sizes = {}, {}, {} :: { [number]: number }
		for _, id in ids do
			if (counts[id] or (asked[id] or 0) < Orders.SAME_MAX) and Orders.price(id) >= (least or 0) and (not fits or fits(id)) then
				local back = math.max(0, pools.zonesBack[id] or 0)
				local group = if from == "bag" and back > 0 and pools.special[id] then SPECIAL else back
				table.insert(open, id)
				table.insert(groups, group)
				sizes[group] = (sizes[group] or 0) + 1
			end
		end
		local weights: { number }, total = {}, 0
		for i, id in open do
			local group = groups[i]
			local together = if group == SPECIAL then Orders.SPECIAL_WEIGHT else math.max(Orders.OLDEST_WEIGHT, Orders.OLDER_WEIGHT ^ group)
			local weight = together / sizes[group] * Orders.ASKED_WEIGHT ^ (asked[id] or 0)
			local old = group ~= 0
			if (old and hasNew and not hasOld) or (not old and hasOld and not hasNew) then
				weight *= Orders.MIXED_WEIGHT
			end
			if pools.last[id] then
				weight *= Orders.LAST_WEIGHT
			end
			weights[i] = weight
			total += weight
		end
		local at = rng:NextNumber() * total
		for i, id in open do
			at -= weights[i]
			if at <= 0 then
				return id
			end
		end
		return open[#open]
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

	-- How many ready orders for one item can still be made, if this one also takes `extra` and
	-- already asks for `counts`.
	local function room(counts: { [string]: number }, extra: string?): number
		local orders = 0
		for id, n in left do
			local used = (asked[id] or 0) + (if counts[id] or id == extra then 1 else 0)
			orders += math.clamp(n - (if id == extra then 1 else 0), 0, math.max(0, Orders.SAME_MAX - used))
		end
		return orders
	end

	-- Whether the bag alone fills an order for `counts`.
	local function inBag(counts: { [string]: number }): boolean
		for id, n in counts do
			if n > (pools.bag[id] or 0) then
				return false
			end
		end
		return true
	end

	-- A good that an order for `counts` can't be filled with any more after up to `more` of it.
	local function chooseLacking(from: string, counts: { [string]: number }, more: number, least: number?): string?
		local function lacks(id: string): boolean
			return (counts[id] or 0) + more > (pools.bag[id] or 0)
		end
		return choose(from, counts, least, lacks) or choose("animals", counts, least, lacks) or choose("reach", counts, least, lacks)
	end

	-- `from` is "bag" for a ready order: that takes only what is left in the bag, and leaves enough
	-- for `after` more of them. "farm" is for the ones that make up the least number. Its pay is set
	-- last, after topUp. `first` stays in the order whatever happens.
	local function makeOrder(buyer: string, from: string, total: number, first: { string }, after: number): Order
		local counts: { [string]: number } = {}
		local items: { Item } = {}
		local n = 0
		local function add(id: string)
			counts[id] = (counts[id] or 0) + 1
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
		for _, id in first do
			add(id)
		end
		if from == "bag" or from == "farm" then
			while n < total do
				local id: string? = nil
				if from == "farm" then -- rather not one that needs the same item as a ready order
					id = choose(from, counts, nil, function(other)
						return not pools.bag[other]
					end) or choose(from, counts)
				else
					id = choose(from, counts, nil, function(other)
						return n == 0 or room(counts, other) >= after
					end)
				end
				if not id then
					break
				end
				add(id)
				if from == "bag" then -- those of `first` are taken out before any order is made
					left[id] -= 1
				end
			end
		else
			-- One they can't fill yet. It gets longer than `total` when that takes more items.
			while n < total or (n < Orders.MAX_ITEMS and inBag(counts)) do
				local id: string? = nil
				if inBag(counts) then
					local lacking = chooseLacking(from, counts, 1)
					if lacking and n >= total - 1 then
						id = lacking
					elseif not lacking then
						id = chooseLacking(from, counts, Orders.MAX_ITEMS - n)
						if not id and n >= total then
							break -- they have enough of everything
						end
					end
				end
				id = id or choose(from, counts)
				if id then
					add(id)
				elseif n > 0 then
					break -- a shorter order, rather than one that mixes in something out of reach
				else
					add(leastAsked())
				end
			end
		end
		for id in counts do
			asked[id] = (asked[id] or 0) + 1
		end
		return { buyer = buyer, items = items, pay = 0, done = false }
	end

	local function has(order: Order, id: string): Item?
		for _, item in order.items do
			if item.key == id then
				return item
			end
		end
		return nil
	end

	local function put(order: Order, id: string)
		local item = has(order, id)
		if item then
			item.count += 1
		else
			table.insert(order.items, { key = id, count = 1 })
			asked[id] = (asked[id] or 0) + 1
		end
	end

	local function take(order: Order, id: string)
		local item = has(order, id) :: Item
		item.count -= 1
		if item.count == 0 then
			table.remove(order.items, table.find(order.items, item))
			asked[id] -= 1
		end
	end

	-- What can leave an order, the cheapest first: everything but `first`.
	local function spare(order: Order, first: { string }): { string }
		local ids = {}
		for _, item in order.items do
			local keep = 0
			for _, id in first do
				keep += if id == item.key then 1 else 0
			end
			if item.count > keep then
				table.insert(ids, item.key)
			end
		end
		table.sort(ids, function(a, b)
			local pa, pb = Orders.price(a), Orders.price(b)
			return if pa == pb then a < b else pa < pb
		end)
		return ids
	end

	-- One more item for an order that sells for less than `floor` (LEAST_SHARE), or a dearer one for
	-- its cheapest. False when there is none. A ready one stays ready and the others stay out of
	-- reach; with `lacking` it gets out of reach.
	local function topUp(order: Order, from: string, first: { string }, floor: number, lacking: boolean?): boolean
		local value = Orders.sellValue(order)
		if value >= floor or (from == "farm" and #first > 0) then -- those ask for one item only
			return false
		end
		local cheapest: string? = nil -- to swap, when there is no room for one more
		if #Orders.units(order) >= Orders.MAX_ITEMS or from == "farm" then
			cheapest = spare(order, first)[1]
			if not cheapest then
				return false
			end
			value -= Orders.price(cheapest)
		end
		local counts: { [string]: number } = {}
		for _, item in order.items do
			counts[item.key] = item.count
		end
		local wasReady = inBag(counts)
		if cheapest then
			counts[cheapest] = if counts[cheapest] > 1 then counts[cheapest] - 1 else nil
		end
		local lack = from ~= "bag" and (lacking or not wasReady) and inBag(counts) -- the new item has to be one they lack
		local function fits(id: string): boolean
			if from == "bag" then
				return (left[id] or 0) > 0
			elseif from == "farm" then -- a ready order can need what is in the bag
				return not pools.bag[id]
			end
			return not lack or (counts[id] or 0) + 1 > (pools.bag[id] or 0)
		end
		local least = floor - value
		local id: string? = nil
		if from == "bag" or from == "farm" then
			id = choose(from, counts, least, fits)
		else
			id = choose("bag", counts, least, fits) or choose("animals", counts, least, fits) or choose("reach", counts, least, fits)
		end
		if not id then -- nothing is worth that much by itself: the dearest there is
			for _, other in if from == "farm" then pools.animals else pools.reach do
				if (counts[other] or (asked[other] or 0) < Orders.SAME_MAX) and fits(other) and (not id or Orders.price(other) > Orders.price(id)) then
					id = other
				end
			end
		end
		if not id or (cheapest and Orders.price(id) <= Orders.price(cheapest)) then
			return false
		end
		if cheapest then
			take(order, cheapest)
		end
		put(order, id)
		if from == "bag" then
			left[id] -= 1
			if cheapest then
				left[cheapest] += 1
			end
		end
		return true
	end

	-- Moves an item from `rich` to `poor`, both ready, for `poor`'s cheapest if that has no room or
	-- `rich` has nothing else. Only when both are worth `goal` after it.
	local function share(poor: Order, poorFirst: { string }, rich: Order, richFirst: { string }, goal: number): boolean
		local full = #Orders.units(poor) >= Orders.MAX_ITEMS
		local poorValue, richValue = Orders.sellValue(poor), Orders.sellValue(rich)
		for _, id in spare(rich, richFirst) do
			local price = Orders.price(id)
			if poorValue + price >= goal and (has(poor, id) or (has(rich, id) :: Item).count == 1 or asked[id] < Orders.SAME_MAX) then
				if not full and richValue - price >= goal then
					take(rich, id)
					put(poor, id)
					return true
				end
				local back = spare(poor, poorFirst)[1]
				if back and back ~= id and (has(rich, back) or (has(poor, back) :: Item).count == 1 or asked[back] < Orders.SAME_MAX) then
					local less = price - Orders.price(back)
					if poorValue + less >= goal and richValue - less >= goal then
						take(rich, id)
						take(poor, back)
						put(poor, id)
						put(rich, back)
						return true
					end
				end
			end
		end
		return false
	end

	local buyers = table.clone(Orders.BUYERS)
	rng:Shuffle(buyers)
	local lines = {} -- what each order that isn't ready is made from
	for _, entry in Orders.MIX do
		for _ = 1, entry.orders do
			table.insert(lines, entry.from)
		end
	end
	rng:Shuffle(lines)
	local target = Orders.READY_MIN
	local roll = rng:NextNumber() * 100
	for _, chance in Orders.READY do
		roll -= chance[2]
		if roll <= 0 then
			target = chance[1]
			break
		end
	end
	local sizes = {} -- how many items each order asks for
	for size, orders in Orders.SIZES_OF_BOARD do
		for _ = 1, orders do
			table.insert(sizes, size)
		end
	end
	rng:Shuffle(sizes)
	local shown = {}
	for _, key in pools.shown or {} do
		local good = Goods.parse(key)
		if good then
			table.insert(shown, good.id)
		end
	end
	local plan, isReady, ready = readyShown(shownOrders(rng, shown), pools.bag, target)
	-- An order for both shown items needs room for two. There are more of those than it can take.
	for i, first in plan do
		if sizes[i] < #first then
			for j, size in sizes do
				if size >= #first and #(plan[j] or {}) < #first then
					sizes[i], sizes[j] = size, sizes[i]
					break
				end
			end
		end
	end
	-- Counted from the start, so that no other order fills up with them as well (SAME_MAX).
	-- By order: one for two of the same good counts once.
	local function count(first: { string }, by: number)
		for j, id in first do
			if table.find(first, id) == j then
				asked[id] = (asked[id] or 0) + by
			end
		end
	end
	for _, first in plan do
		count(first, 1)
	end
	-- What each order is made from: those for the shown items first, then more ready ones, then the
	-- rest. The ready ones are all made before the others, which can't take their items' place then.
	local list: { Order }, kinds: { string } = {}, {}
	local function make(i: number, kind: string, after: number)
		local first = plan[i] or {}
		if kind == "" then
			for _, line in { table.remove(lines) or "reach", "rarity", "reach" } do
				kind = line
				if choose(line, {}) then
					break
				end
			end
			if i == Orders.COUNT and #pools.ahead > 0 and rng:NextNumber() < Orders.AHEAD_CHANCE then
				first = { pools.ahead[rng:NextInteger(1, #pools.ahead)] }
			end
		elseif kind == "farm" then
			sizes[i] = 1
		end
		plan[i], kinds[i] = first, kind
		list[i] = makeOrder(buyers[i], kind, sizes[i], first, after)
	end
	local planned = #plan
	for i = 1, planned do
		if isReady[i] then
			for _, id in plan[i] do
				left[id] -= 1
			end
		end
	end
	for i = 1, planned do
		if isReady[i] then
			count(plan[i], -1) -- makeOrder counts it
			make(i, "bag", target - ready)
		end
	end
	local made = planned
	while ready < target and made < Orders.COUNT and room({}) > 0 do
		ready += 1
		made += 1
		make(made, "bag", target - ready)
	end
	-- A single shown item that their own animals give counts for the least number too.
	for i = 1, Orders.COUNT do
		if not list[i] then
			local first = plan[i]
			local farm = ready < Orders.READY_MIN
			if first then
				count(first, -1)
				farm = farm and #first == 1 and not pools.bag[first[1]] and table.find(pools.animals, first[1]) ~= nil
			else
				farm = farm and choose("farm", {}) ~= nil
			end
			if farm then
				ready += 1
			end
			make(i, if farm then "farm" else "", 0)
		end
	end
	-- Make them worth about the same (LEAST_SHARE).
	local floor = 0
	local function raise(i: number)
		for _ = 1, Orders.MAX_ITEMS * 2 do
			if not topUp(list[i], kinds[i], plan[i], floor) then
				break
			end
		end
	end
	-- The ready orders that are worth too little still, the cheapest first.
	local function poor(): { number }
		local out = {}
		for i, order in list do
			if kinds[i] == "bag" and Orders.sellValue(order) < floor then
				table.insert(out, i)
			end
		end
		table.sort(out, function(a, b)
			local va, vb = Orders.sellValue(list[a]), Orders.sellValue(list[b])
			return if va == vb then a < b else va < vb
		end)
		return out
	end
	-- With `least` the board has no more ready orders than it must: when the bag is too poor for all
	-- of those to be worth enough, they share what there is instead of leaving one with next to nothing.
	local function raiseReady(least: boolean)
		for _, i in poor() do
			raise(i)
		end
		for _, i in poor() do
			for _ = 1, Orders.MAX_ITEMS do
				local value = Orders.sellValue(list[i])
				local goal = if least then math.min(floor, value * 2) else floor
				local shared = false
				for j, rich in list do
					if value < floor and j ~= i and kinds[j] == "bag" and share(list[i], plan[i], rich, plan[j], goal) then
						shared = true
						break
					end
				end
				if not shared then
					break
				end
			end
		end
	end
	-- What an order gets can make it the best one, so again until nothing changes.
	for _ = 1, 4 do
		local best = 0
		for _, order in list do
			best = math.max(best, Orders.sellValue(order))
		end
		if best * Orders.LEAST_SHARE <= floor then
			break
		end
		floor = best * Orders.LEAST_SHARE
		raiseReady(false)
		for _, i in poor() do
			if ready <= Orders.READY_MIN then
				break
			end
			local units = Orders.units(list[i])
			for _, id in units do
				left[id] += 1
			end
			if topUp(list[i], "reach", plan[i], floor, true) then
				kinds[i] = "reach"
				ready -= 1
			else -- they have enough of everything
				for _, id in units do
					left[id] -= 1
				end
			end
		end
		raiseReady(true) -- with what those gave back
		for i in list do
			if kinds[i] ~= "bag" then
				raise(i)
			end
		end
	end
	for _, order in list do
		order.pay = math.ceil(Orders.sellValue(order) * rng:NextNumber(Orders.BONUS_MIN, Orders.BONUS_MAX) / 5) * 5
	end
	rng:Shuffle(list)
	return list
end

-- A valid copy of saved orders. Without a usable list the window is -1, which
-- never matches the clock, so a new list gets made.
-- shown and shown2 are the goods keys in the two places to advertise in, never the same one.
export type Saved = { window: number, list: { Order }, shown: string?, shown2: string? }

-- The goods keys being advertised, for Pools.shown.
function Orders.shownIn(saved: { shown: string?, shown2: string? }): { string }
	local out = {}
	if saved.shown then
		table.insert(out, saved.shown)
	end
	if saved.shown2 and saved.shown2 ~= saved.shown then
		table.insert(out, saved.shown2)
	end
	return out
end

-- Three of World 2's last items pay over 12 billion. Past 1e15 a number soon stops counting in ones.
local function whole(n: any, min: number): boolean
	return type(n) == "number" and n == n and n >= min and n < 1e15 and n % 1 == 0
end

function Orders.clean(raw: any): Saved
	local out: Saved = { window = -1, list = {}, shown = nil }
	if type(raw) ~= "table" then
		return out
	end
	if Goods.parse(raw.shown) then
		out.shown = raw.shown
	end
	if Goods.parse(raw.shown2) and raw.shown2 ~= out.shown then
		out.shown2 = raw.shown2
	end
	-- Older saves could hold sized keys in the list, which is thrown away then.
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
