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
	for _, farm in { "nothing", "newest", "oldest", "one" } do
		-- The goods stand in for five from each zone; which ones they are makes no difference.
		local pools = { bag = {}, animals = {}, rarity = {}, reach = {}, ahead = {}, zonesBack = {}, last = {} }
		for i = 1, zones * PER_ZONE do
			local id = Goods.LIST[i].id
			local back = zones - 1 - (i - 1) // PER_ZONE
			pools.zonesBack[id] = back
			table.insert(pools.reach, id)
			if (farm == "newest" and back == 0) or (farm == "oldest" and back == zones - 1) or (farm == "one" and i == zones * PER_ZONE) then
				table.insert(pools.animals, id)
				pools.bag[id] = 6
			else
				table.insert(pools.rarity, id)
			end
		end
		local kinds = { mixed = 0, new = 0, old = 0 }
		local goods, far, most, valid = 0, 0, 0, true
		for _ = 1, BOARDS do
			local list = Orders.generate(rng, pools)
			local asked = {}
			for _, order in list do
				local new, old, count, far_ = false, false, 0, false
				for _, item in order.items do
					local back = pools.zonesBack[item.key]
					valid = valid and back ~= nil
					new, old, far_ = new or back == 0, old or back > 0, far_ or back > Orders.RECENT_ZONES
					asked[item.key] = (asked[item.key] or 0) + 1
					count += item.count
				end
				local times = order.pay / Orders.sellValue(order)
				valid = valid and count >= 1 and count <= Orders.MAX_ITEMS and times >= 2 and order.pay <= Orders.sellValue(order) * 3 + 5
				local kind = if new and old then "mixed" elseif new then "new" else "old"
				kinds[kind] += 1
				far += if kind == "old" and far_ then 1 else 0
			end
			valid = valid and #list == Orders.COUNT
			pools.last = {}
			for id, n in asked do
				goods += 1
				most = math.max(most, n)
				pools.last[id] = true
			end
		end
		local mixed, new, old = kinds.mixed / BOARDS, kinds.new / BOARDS, kinds.old / BOARDS
		local text = string.format("%d zones, animals: %-8s %.1f goods, %.1f mixed, %.1f new, %.1f old orders", zones, farm, goods / BOARDS, mixed, new, old)
		local ok = valid and (most <= Orders.SAME_MAX or zones == 1)
		if zones > 1 then
			ok = ok and goods / BOARDS >= 9 and mixed >= 3 and new >= 0.8 and old >= 0.5
			-- Only what they have themselves makes an old order from far back.
			ok = ok and (farm == "oldest" or far == 0)
		end
		check(ok, text)
	end
end
assert(failed == 0, failed .. " failed")
print("all good")
