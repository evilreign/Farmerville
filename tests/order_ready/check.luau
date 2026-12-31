-- A new board always has orders the player can fill right away (Orders.READY): how many, and how often.
--   lune run tests/order_ready/check.luau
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
-- The most orders the bag is enough for together. Orders.fillAll looks for the most coins instead.
local function mostTogether(list: { any }, bag: { [string]: number }): number
	local open = {}
	for _, order in list do
		if Orders.canFill(order, bag) then
			table.insert(open, order)
		end
	end
	local left, best = table.clone(bag), 0
	local function try(i: number, n: number)
		best = math.max(best, n)
		if best >= Orders.READY_MIN or i > #open then
			return
		end
		if Orders.canFill(open[i], left) then
			for _, item in open[i].items do
				left[item.key] -= item.count
			end
			try(i + 1, n + 1)
			for _, item in open[i].items do
				left[item.key] += item.count
			end
		end
		try(i + 1, n)
	end
	try(1, 0)
	return best
end
-- How many orders are ready on a new board. All of a board's READY_MIN can be filled together.
local function readyOf(pools: any, boards: number): ({ number }, number, number)
	local hist, least, sure = table.create(11, 0), math.huge, math.huge
	for _ = 1, boards do
		local list = Orders.generate(rng, pools)
		local n, easy = 0, 0
		for _, order in list do
			if Orders.canFill(order, pools.bag) then
				n += 1
			elseif #order.items == 1 and order.items[1].count == 1 and table.find(pools.animals, order.items[1].key) then
				easy += 1
			end
		end
		local together = mostTogether(list, pools.bag)
		hist[n + 1] += 100 / (boards)
		least, sure = math.min(least, together), math.min(sure, together + easy)
	end
	return hist, least, sure
end
local function line(hist: { number }): string
	local out = {}
	for n, share in hist do
		if share > 0 then
			table.insert(out, string.format("%d: %.1f%%", n - 1, share))
		end
	end
	return table.concat(out, ", ")
end
for _, zones in { 2, 5, 9, 18 } do
	for _, farm in { "newest", "everything", "arrived" } do
		local hist, least = readyOf(poolsFor(zones, farms[farm]), 1000)
		local ok = least >= Orders.READY_MIN
		for _, chance in Orders.READY do
			-- Who just arrived has only older items: where the new ones are worth much more, fewer are ready.
			ok = ok and (farm == "arrived" or math.abs(hist[chance[1] + 1] - chance[2]) < 4)
		end
		check(ok, string.format("%d zones, has %-10s ready: %s", zones, farm, line(hist)))
	end
end
-- Little in the bag: `held` is how many of each of the player's goods, the newest first.
for _, zones in { 1, 2, 9 } do
	for _, held in { {}, { 1 }, { 2 }, { 3 }, { 60 }, { 1, 1 }, { 2, 1 }, { 2, 2 }, { 1, 1, 1 }, { 0, 0, 5 }, { 3, 3, 3, 3, 3 } } :: { { number } } do
		for _, adverts in { 0, 1, 2, 3 } do -- 3 is two kinds of the same good
			local pools = poolsFor(zones, farms.newest)
			local all = 0
			for i, id in pools.animals do
				pools.bag[id] = if (held[i] or 0) > 0 then held[i] else nil
				all += math.min(held[i] or 0, Orders.SAME_MAX)
			end
			local a, b = pools.animals[1], pools.animals[2]
			pools.shown = if adverts == 0 then nil elseif adverts == 1 then { a } elseif adverts == 2 then { a, b } else { a, a .. ":Big" }
			local hist, least, sure = readyOf(pools, 400)
			check(
				least >= math.min(all, Orders.READY_MIN) and sure >= Orders.READY_MIN,
				string.format("%d zones, bag %s, %d advertised: at least %d ready, %d with one item from the farm (%s)", zones, table.concat(held, "+"), adverts, least, sure, line(hist))
			)
		end
	end
end
-- A bag of only cheap old items is enough too: this is what used to give boards with nothing to fill.
do
	local pools = poolsFor(9, farms.newest)
	pools.bag = { [BY_PRICE[1].id] = 5, [BY_PRICE[2].id] = 5 }
	local hist, least = readyOf(pools, 500)
	check(least >= Orders.READY_MIN, "only cheap items in the bag, ready: " .. line(hist))
end

assert(failed == 0, failed .. " failed")
print("all good")
