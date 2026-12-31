-- The order board mixes old and new items and doesn't repeat the same few.
--   lune run tests/order_variety/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local cache = {}
local parent = setmetatable({}, {
	__index = function(_, name)
		return name
	end,
})
local function load(name: string): any
	if not cache[name] then
		cache[name] = luau.load(fs.readFile("src/shared/Config/" .. name .. ".luau"), {
			debugName = name,
			environment = { script = { Parent = parent }, require = load, Color3 = roblox.Color3 },
		})()
	end
	return cache[name]
end
local Orders, Goods = load("Orders"), load("Goods")

-- Lune has no Random.
local rng = {}
function rng:NextInteger(a, b)
	return math.random(a, b)
end
function rng:NextNumber(a, b)
	return (a or 0) + math.random() * ((b or 1) - (a or 0))
end
function rng:Shuffle(list)
	for i = #list, 2, -1 do
		local j = math.random(1, i)
		list[i], list[j] = list[j], list[i]
	end
end
math.randomseed(4)

local failed = 0
local function check(ok: boolean, what: string)
	print((if ok then "ok    " else "FAIL  ") .. what)
	failed += if ok then 0 else 1
end

local BOARDS = 1000
local PER_ZONE = 5

-- Five goods from each zone, by their real prices: World 1's nine zones, then World 2's.
local BY_PRICE = table.clone(Goods.LIST)
table.sort(BY_PRICE, function(x, y)
	local px, py = Orders.price(x.id), Orders.price(y.id)
	return if px == py then x.id < y.id else px < py
end)
-- `owns(zonesBack, i)` says which ones the player has animals of, with 6 of each in the bag.
local function poolsFor(zones: number, owns: (number, number) -> boolean): any
	local pools = { bag = {}, animals = {}, rarity = {}, reach = {}, ahead = {}, zonesBack = {}, special = {}, last = {} }
	for i = 1, zones * PER_ZONE do
		local id = BY_PRICE[i].id
		local back = zones - 1 - (i - 1) // PER_ZONE
		pools.zonesBack[id] = back
		table.insert(pools.reach, id)
		if owns(back, (i - 1) % PER_ZONE + 1) then
			table.insert(pools.animals, id)
			pools.bag[id] = 6
		else
			table.insert(pools.rarity, id)
		end
	end
	return pools
end

type Result = { goods: number, ready: number, mixed: number, most: number, valid: boolean, sizes: { number }, zones: { [number]: number } }
-- zones: the share of the items that are from each zone, by how far back it is.
local function play(pools: any, watch: ((order: any) -> ())?): Result
	local r = { goods = 0, ready = 0, mixed = 0, most = 0, valid = true, sizes = { 0, 0, 0 }, zones = {} }
	local units = 0
	for _ = 1, BOARDS do
		local list = Orders.generate(rng, pools)
		local asked = {}
		for _, order in list do
			local new, old, count = false, false, 0
			for _, item in order.items do
				local back = pools.zonesBack[item.key]
				new, old = new or back == 0, old or back > 0
				asked[item.key] = (asked[item.key] or 0) + 1
				count += item.count
				r.zones[back] = (r.zones[back] or 0) + item.count
			end
			units += count
			local sells = Orders.sellValue(order)
			r.valid = r.valid and count >= 1 and count <= Orders.MAX_ITEMS and order.pay >= 2 * sells and order.pay <= 3 * sells + 5
			r.sizes[count] += 1 / BOARDS
			r.mixed += if new and old then 1 / BOARDS else 0
			r.ready += if Orders.canFill(order, pools.bag) then 1 / BOARDS else 0
			if watch then
				watch(order)
			end
		end
		r.valid = r.valid and #list == Orders.COUNT
		pools.last = {}
		for id, n in asked do
			r.goods += 1 / BOARDS
			r.most = math.max(r.most, n)
			pools.last[id] = true
		end
	end
	for back, n in r.zones do
		r.zones[back] = n / units
	end
	return r
end

local farms = {
	nothing = function()
		return false
	end,
	newest = function(back)
		return back == 0
	end,
	everything = function(_, i)
		return i <= 2
	end,
	-- just bought a ticket
	arrived = function(back, i)
		return back > 0 and i <= 3
	end,
}
for _, zones in { 1, 2, 5, 9 } do
	for _, farm in { "nothing", "newest", "everything", "arrived" } do
		local r = play(poolsFor(zones, farms[farm]))
		local newest, least = r.zones[0] or 0, 1
		for back = 0, zones - 1 do
			least = math.min(least, r.zones[back] or 0)
		end
		local ok = r.valid and (r.most <= Orders.SAME_MAX or zones == 1) and r.sizes[3] <= (if zones == 1 then 2.3 else 5.5) and r.goods >= 4.5
		if zones > 1 then
			ok = ok and r.mixed >= 1 and least >= 0.008
			for back = 1, zones - 1 do
				ok = ok and (farm == "arrived" or newest > r.zones[back])
			end
		end
		if farm == "arrived" and zones > 1 then
			ok = ok and r.ready >= 4
		end
		check(
			ok,
			string.format("%d zones, has %-10s %.1f/%.1f/%.1f orders of 1/2/3, newest zone %2.0f%%, rarest zone %.1f%%, %.1f mixed, %.1f goods, %.1f ready", zones, farm, r.sizes[1], r.sizes[2], r.sizes[3], newest * 100, least * 100, r.mixed, r.goods, r.ready)
		)
	end
end

-- All orders of a board are worth about the same (LEAST_SHARE), also with the cheapest item they have
-- advertised, and those still ask for it. Only the ready orders can be worth less, when there are no
-- more than READY_MIN of those and the bag has nothing better.
local function spread(what: string, pools: any, most: number)
	local cheap = pools.animals[1]
	local spreads, asks, low = {}, true, 0
	for i = 1, 300 do
		pools.shown = if i % 2 == 0 and cheap and pools.bag[cheap] then { cheap } else nil
		local list = Orders.generate(rng, pools)
		local worst, best, dearest, n, ready = math.huge, 0, 0, 0, 0
		for _, order in list do
			worst, best = math.min(worst, order.pay), math.max(best, order.pay)
			dearest = math.max(dearest, Orders.sellValue(order))
			ready += if Orders.canFill(order, pools.bag) then 1 else 0
			for _, item in order.items do
				n += if pools.shown and item.key == cheap then 1 else 0
			end
		end
		for _, order in list do
			if Orders.sellValue(order) < dearest * Orders.LEAST_SHARE - 1 and not (ready <= Orders.READY_MIN and Orders.canFill(order, pools.bag)) then
				low += 1
			end
		end
		asks = asks and (not pools.shown or n >= Orders.SHOWN_MIN)
		table.insert(spreads, best / worst)
	end
	table.sort(spreads)
	check(asks and low == 0 and spreads[300] <= most, string.format("%s: the best order pays %.1f times the worst, at most %.1f times, %d worth too little", what, spreads[150], spreads[300], low))
end
for _, zones in { 1, 2, 4, 9, 14, 18 } do
	for _, farm in { "nothing", "newest", "everything", "arrived" } do
		spread(string.format("%d zones, has %-10s", zones, farm), poolsFor(zones, farms[farm]), if farm == "arrived" then 12 else 6.1)
	end
end
-- Alex's board of December 30, which had orders for 15,086 and 326,110 beside one for 321 million:
-- World 2's third zone, with four items from its first and four old ones in the bag.
do
	local pools = poolsFor(12, farms.nothing)
	for species, n in { Sheep = 1, Goat = 1, Horse = 1, Lemur = 1, Skunk = 3, BighornSheep = 1 } do
		local id = Goods.forSpecies(species).id
		pools.bag[id] = n
		table.insert(pools.animals, id)
	end
	table.sort(pools.animals)
	spread("few valuable items in the bag", pools, 30)
end

-- An old item that is Big, gold and so on finds an order soon.
local pools = poolsFor(9, function(_, i)
	return i <= 3
end)
local id = pools.animals[1]
pools.special[id] = true
pools.bag[id] = 1
local usable = 0
play(pools, function(order)
	for _, item in order.items do
		if item.key == id and Orders.canFill(order, pools.bag) then
			usable += 1 / BOARDS
		end
	end
end)
check(usable > 0.6, string.format("a special Zone 1 item in Zone 9: usable on %.0f%% of boards", usable * 100))

-- A pile of one item can't take over the board.
pools = poolsFor(5, function(back, i)
	return back == 0 and i == 1
end)
pools.bag[pools.animals[1]] = 60
local pile = play(pools)
check(pile.most <= Orders.SAME_MAX, string.format("60 of one item: %.1f orders ready", pile.ready))

-- One item advertised, or two: each gets its orders, and most of those are for both at once.
for _, zones in { 1, 5 } do
	pools = poolsFor(zones, function(_, i)
		return i <= 2
	end)
	local a, b = pools.animals[#pools.animals - 1], pools.animals[#pools.animals]
	for _, shown in { { a }, { a, b } } do
		pools.shown = shown
		local both, single, least, most, valid = 0, 0, math.huge, 0, true
		local sizes = { 0, 0, 0 }
		for _ = 1, BOARDS do
			local list = Orders.generate(rng, pools)
			local asked = { [a] = 0, [b] = 0 }
			for _, order in list do
				local has, count = {}, 0
				for _, item in order.items do
					has[item.key] = true
					count += item.count
				end
				sizes[count] += 1 / BOARDS
				for id in asked do
					asked[id] += if has[id] then 1 else 0
				end
				both += if has[a] and has[b] then 1 else 0
				single += if has[a] ~= has[b] then 1 else 0
			end
			for _, id in shown do
				least = math.min(least, asked[id])
				most = math.max(most, asked[id])
			end
			valid = valid and #list == Orders.COUNT
		end
		check(valid and least >= Orders.SHOWN_MIN and (zones == 1 or most <= Orders.SAME_MAX) and sizes[1] < 4.6 and sizes[1] > 1, string.format("%d zones, %d advertised: each in %d to %d orders, %.1f of one item", zones, #shown, least, most, sizes[1]))
		if #shown == 2 then
			check(both / BOARDS > 2.2, string.format("%d zones: %.1f orders for both, %.1f for one of them", zones, both / BOARDS, single / BOARDS))
		end
	end
end
-- The chance itself, without the orders that ask for one of them by accident.
do
	local source = fs.readFile("src/shared/Config/Orders.luau")
	local plan = luau.load((string.match(source, "\nlocal function shownOrders%(.-\nend\n") :: string) .. "return shownOrders", { debugName = "shownOrders", environment = { Orders = Orders } })()
	local both, all, ok = 0, 0, true
	for _ = 1, 20000 do
		local orders, first = plan(rng, { "a", "b" }), true
		for _, order in orders do
			if first then -- before either has all it can take
				all += 1
				both += if #order == 2 then 1 else 0
				first = false
			end
		end
		ok = ok and #orders >= 3 and #orders <= 8
	end
	check(ok and math.abs(both / all - 0.75) < 0.015, string.format("an order for two advertised items asks for both %.1f%% of the time", both / all * 100))
	-- Two kinds of the same good.
	local two, orders, right = 0, 0, true
	for _ = 1, 10000 do
		local list = plan(rng, { "a", "a" })
		right = right and #list >= Orders.SHOWN_MIN and #list <= Orders.SHOWN_MAX
		orders += #list
		for _, order in list do
			two += if #order == 2 then 1 else 0
		end
	end
	check(right and math.abs(two / orders - 0.75) < 0.015, string.format("with two kinds of the same good, %.1f%% ask for two of it", two / orders * 100))
	pools.shown = { pools.animals[1] .. ":Diamond", pools.animals[1] .. ":Big" }
	local pairsOf, least, most = 0, math.huge, 0
	for _ = 1, BOARDS do
		local n = 0
		for _, order in Orders.generate(rng, pools) do
			for _, item in order.items do
				if item.key == pools.animals[1] then
					n += 1
					pairsOf += if item.count >= 2 then 1 / BOARDS else 0
				end
			end
		end
		least, most = math.min(least, n), math.max(most, n)
	end
	check(least >= Orders.SHOWN_MIN and most <= Orders.SAME_MAX and pairsOf > 2.4, string.format("on a board: in %d to %d orders, %.1f of those for two", least, most, pairsOf))
	check(#plan(rng, {}) == 0, "nothing advertised, nothing planned")
end

-- A board is saved and read back whole, however much World 2's last items pay. One that isn't would
-- give a new board to whoever leaves and comes back.
local dearest = Goods.forSpecies("Brachiosaurus").id
local board = Orders.generate(rng, { bag = { [dearest] = 60 }, animals = { dearest }, rarity = {}, reach = { dearest }, ahead = {}, zonesBack = {}, special = {}, last = {} })
board[1].done = true
local back = Orders.clean({ window = 5, list = board })
local most, same = 0, back.window == 5 and #back.list == #board and back.list[1].done
for i, order in back.list do
	most = math.max(most, order.pay)
	same = same and order.pay == board[i].pay
end
check(same and most > 1e9, string.format("a board that pays %.1f billion for one order is saved whole", most / 1e9))

assert(failed == 0, failed .. " failed")
-- What the server lets an order be made from: only items of animals that live in a zone the player
-- unlocked. An animal without a zone has an item too, before it is in the game itself.
do
	local zones, zone = {}, {}
	local listed = string.match(fs.readFile("src/shared/Animals.luau"), "\nAnimals%.ZONES = (%b{})") :: string
	zones = luau.load("return " .. listed, { debugName = "zones" })()
	for id, list in zones do
		for _, species in list do
			zone[species] = id
		end
	end
	local source = fs.readFile("src/server/Services/OrderService.luau")
	local from, to = string.find(source, "local zoneOfSpecies", 1, true), string.find(source, "-- A clean copy of the keys", 1, true)
	local serverPools = luau.load(string.sub(source, from :: number, (to :: number) - 1) .. "\nreturn poolsFor", {
		debugName = "poolsFor",
		environment = {
			Goods = Goods, Orders = Orders,
			Animals = { ZONES = zones },
			AnimalInfo = { speciesOf = function(variant)
				return variant
			end },
			Feed = { tierOfSpecies = function()
				return 1
			end },
			OpenZones = { worldOf = function(id)
				return (id - 1) // 9 + 1, (id - 1) % 9 + 1
			end },
			Worlds = { zone = function(world)
				return if world <= 2 then { open = true } else nil
			end, get = function()
				return { open = true }
			end },
		},
	})()
	local wrong = {}
	for unlocked = 0, #zones do
		local pools = serverPools({ unlockedZone = unlocked, animals = {}, goods = {}, orders = { list = {} } })
		for what, most in { reach = math.max(1, unlocked), rarity = math.max(1, unlocked), ahead = math.max(1, unlocked) + 1 } do
			for _, id in pools[what] do
				local home = zone[Goods.BY_ID[id].species[1]]
				if not home or home > most then
					table.insert(wrong, string.format("%s with Zone %d", id, unlocked))
				end
			end
		end
		if #pools.reach == 0 then
			table.insert(wrong, "nothing with Zone " .. unlocked)
		end
	end
	check(#wrong == 0, "orders only ask for items of animals one can catch " .. table.concat(wrong, ", ", 1, math.min(3, #wrong)))
end

print("all good")
