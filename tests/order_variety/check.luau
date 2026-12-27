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

local BOARDS = 500
local PER_ZONE = 5
for _, zones in { 1, 2, 3, 9 } do
	for _, farm in { "nothing", "newest", "arrived", "oldest", "one" } do
		-- The goods stand in for five from each zone; which ones they are makes no difference.
		local pools = { bag = {}, animals = {}, rarity = {}, reach = {}, ahead = {}, zonesBack = {}, ownsNew = farm == "newest" or farm == "one" or (farm == "oldest" and zones == 1), last = {} }
		for i = 1, zones * PER_ZONE do
			local id = Goods.LIST[i].id
			local back = zones - 1 - (i - 1) // PER_ZONE
			pools.zonesBack[id] = back
			table.insert(pools.reach, id)
			if (farm == "newest" and back == 0) or (farm == "arrived" and back > 0 and back <= 2) or (farm == "oldest" and back == zones - 1) or (farm == "one" and i == zones * PER_ZONE) then
				table.insert(pools.animals, id)
				pools.bag[id] = 6
			else
				table.insert(pools.rarity, id)
			end
		end
		local kinds = { mixed = 0, new = 0, old = 0 }
		local goods, most, valid, ready = 0, 0, true, 0
		for _ = 1, BOARDS do
			local list = Orders.generate(rng, pools)
			local asked = {}
			for _, order in list do
				local new, old, count, oldest = false, false, 0, 0
				for _, item in order.items do
					local back = pools.zonesBack[item.key]
					valid = valid and back ~= nil
					new, old, oldest = new or back == 0, old or back > 0, math.max(oldest, back)
					asked[item.key] = (asked[item.key] or 0) + 1
					count += item.count
				end
				local times = order.pay / Orders.sellValue(order)
				valid = valid and count >= 1 and count <= Orders.MAX_ITEMS and times >= 2 and order.pay <= Orders.sellValue(order) * 3 + 5
				local kind = if new and old then "mixed" elseif new then "new" else "old"
				kinds[kind] += 1
				-- One zone back: at least 2 items. Further back: at least 3, one of them new
				-- once they own something new.
				valid = valid and count >= math.min(3, 1 + oldest) and (new or oldest < 2 or not pools.ownsNew)
				ready += if Orders.canFill(order, pools.bag) then 1 else 0
			end
			valid = valid and #list == Orders.COUNT
			pools.last = {}
			for id, n in asked do
				goods += 1
				most = math.max(most, n)
				pools.last[id] = true
			end
		end
		local mixed, new = kinds.mixed / BOARDS, kinds.new / BOARDS
		local text = string.format("%d zones, animals: %-8s %.1f goods, %.1f mixed, %.1f new orders, %.1f ready", zones, farm, goods / BOARDS, mixed, new, ready / BOARDS)
		local ok = valid and (most <= Orders.SAME_MAX or zones == 1)
		if zones > 1 then
			ok = ok and goods / BOARDS >= 9 and mixed >= 2 and new >= 1
			-- Someone who just bought a ticket, with nothing from the new zone.
			ok = ok and ((farm ~= "arrived" and farm ~= "oldest") or ready / BOARDS >= 3)
		end
		check(ok, text)
	end
end
-- Orders lean towards the bag, but one item in it can't take over the board.
local function filled(perZone: number, count: number): (number, number)
	local pools = { bag = {}, animals = {}, rarity = {}, reach = {}, ahead = {}, zonesBack = {}, ownsNew = true, last = {} }
	for i = 1, 5 * PER_ZONE do
		local id = Goods.LIST[i].id
		pools.zonesBack[id] = 4 - (i - 1) // PER_ZONE
		table.insert(pools.reach, id)
		if (i - 1) % PER_ZONE < perZone and (perZone > 1 or i > 4 * PER_ZONE) then
			pools.bag[id] = count
		else
			table.insert(pools.rarity, id)
		end
	end
	local ready, most = 0, 0
	for _ = 1, BOARDS do
		local n = 0
		for _, order in Orders.generate(rng, pools) do
			n += if Orders.canFill(order, pools.bag) then 1 else 0
		end
		ready += n
		most = math.max(most, n)
	end
	return ready / BOARDS, most
end
local ready, most = filled(2, 8)
check(ready > 3.5 and ready < 6.5, string.format("a mixed bag: %.1f of 10 orders ready, up to %d", ready, most))
ready, most = filled(1, 60)
check(most <= Orders.SAME_MAX, string.format("60 of one item: %.1f of 10 orders ready, up to %d", ready, most))
assert(failed == 0, failed .. " failed")
print("all good")
