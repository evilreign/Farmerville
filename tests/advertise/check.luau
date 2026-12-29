-- Advertising an item at Hank's: who has a second place for it, what the server refuses, and what
-- players hear when the orders come.
--   lune run tests/advertise/check.luau
-- Runs the real slotsOf(), showGood() and refreshAll() of OrderService. The orders themselves are in
-- tests/order_variety and the screen is in tests/menus.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local cache = {}
local names = setmetatable({}, {
	__index = function(_, name)
		return name
	end,
})
local function load(name: string): any
	if not cache[name] then
		cache[name] = luau.load(fs.readFile("src/shared/Config/" .. name .. ".luau"), {
			debugName = name,
			environment = { script = { Parent = names }, require = load, Color3 = roblox.Color3, CFrame = roblox.CFrame, Vector3 = roblox.Vector3 },
		})()
	end
	return cache[name]
end
local Orders, Goods, Worlds = load("Orders"), load("Goods"), load("Worlds")

local data, admin, due, near, told = nil :: any, false, false, true, nil :: string?
local function board(items: { { string } }): { any }
	local list = {}
	for i = 1, Orders.COUNT do
		local order = { buyer = "B" .. i, items = {}, pay = 10, done = false }
		for _, id in items[i] or { "rabbit_hair" } do
			table.insert(order.items, { key = id, count = 1 })
		end
		list[i] = order
	end
	return list
end
local nextBoard = {}

local source = fs.readFile("src/server/Services/OrderService.luau")
local function piece(pattern: string): string
	return assert(string.match(source, pattern), "not in OrderService: " .. pattern)
end
local service = luau.load(
	"local OrderService = {}\n" .. piece("\nlocal function slotsOf%(.-\nend\n") .. piece("\nlocal function showGood%(.-\nend\n") .. piece("\nlocal function hideGood%(.-\nend\n") .. piece("\nfunction OrderService.refreshAll%(.-\nend\n") .. "\nreturn { slots = slotsOf, show = showGood, hide = hideGood, refreshAll = OrderService.refreshAll }",
	{
		debugName = "advertise",
		environment = {
			Orders = Orders,
			Goods = Goods,
			OpenZones = { worldOf = function(zone)
				return (zone - 1) // 9 + 1, (zone - 1) % 9 + 1
			end },
			AdminList = { isAdmin = function()
				return admin
			end },
			PlayerData = { get = function()
				return data
			end },
			Net = {
				fail = function(message)
					return { ok = false, message = message }
				end,
				check = {
					string = function(v)
						return if type(v) == "string" then v else nil
					end,
					int = function(v, low, high)
						return if type(v) == "number" and v % 1 == 0 and v >= low and v <= high then v else nil
					end,
				},
				pushState = function() end,
				notify = function(_, text)
					told = text
				end,
			},
			atTrader = function()
				if near then
					return data, nil
				end
				return nil, { ok = false, message = "Go to Hank first." }
			end,
			refresh = function(_, d)
				if due then
					d.orders = { window = 2, list = board(nextBoard) }
				end
				return due
			end,
		},
	}
)()

local function player(unlockedZone: number, unlocks: { string }?)
	data = { goods = { cow_milk = 2, ["duck_feather:Big"] = 1 }, unlockedZone = unlockedZone, unlocks = {}, orders = { window = 1, list = board({}) } }
	for _, name in unlocks or {} do
		data.unlocks[name] = true
	end
end
check("the test's items exist", Goods.BY_ID.cow_milk ~= nil and Goods.BY_ID.duck_feather ~= nil and Goods.BY_ID.rabbit_hair ~= nil)

for _, case in {
	{ "new", 0, {}, 1 },
	{ "World 1's last zone", 9, { "mine" }, 1 },
	{ "been in World 2", 9, { "mine", "visited2" }, 2 },
	{ "linked the portal before this was kept", 9, { "mine", "world2" }, 2 },
	{ "had a ticket for World 2 before this was kept", 10, {}, 2 },
} :: { any } do
	player(case[2], case[3])
	check(case[1] .. ": places", service.slots(nil, data) == case[4], service.slots(nil, data))
end
player(0)
admin = true
check("an admin with their perks on: places", service.slots(nil, data) == 2)
admin = false

player(5)
check("the first place", service.show(nil, { key = "duck_feather:Big", slot = 1 }).ok and data.orders.shown == "duck_feather")
check("no place given is the first", service.show(nil, { key = "cow_milk" }).ok and data.orders.shown == "cow_milk" and data.orders.shown2 == nil)
local result = service.show(nil, { key = "duck_feather:Big", slot = 2 })
check("no second one before World 2", not result.ok and data.orders.shown2 == nil, result.message)
player(9, { "visited2" })
check("the second place", service.show(nil, { key = "cow_milk", slot = 1 }).ok and service.show(nil, { key = "duck_feather:Big", slot = 2 }).ok and data.orders.shown == "cow_milk" and data.orders.shown2 == "duck_feather")
for _, slot in { 0, 3, 1.5, "2" } :: { any } do
	check("no place " .. tostring(slot), not service.show(nil, { key = "cow_milk", slot = slot }).ok)
end
check("not the same in both", not service.show(nil, { key = "cow_milk", slot = 2 }).ok and not service.show(nil, { key = "duck_feather:Big", slot = 1 }).ok and data.orders.shown2 == "duck_feather")
check("only what they have", not service.show(nil, { key = "rabbit_hair", slot = 2 }).ok and not service.show(nil, { key = "nonsense", slot = 2 }).ok)

for _, slot in { 0, 3, "1" } :: { any } do
	check("nothing to take out of place " .. tostring(slot), not service.hide(nil, { slot = slot }).ok)
end
check("the first one out, the second stays", service.hide(nil, { slot = 1 }).ok and data.orders.shown == nil and data.orders.shown2 == "duck_feather" and data.goods.cow_milk == 2)
check("the second one out", service.hide(nil, { slot = 2 }).ok and data.orders.shown2 == nil and service.hide(nil, { slot = 2 }).ok)
check("and back in", service.show(nil, { key = "cow_milk", slot = 1 }).ok and service.show(nil, { key = "duck_feather:Big", slot = 2 }).ok)

local saved = Orders.clean(serde.decode("json", serde.encode("json", data.orders)))
check("both are saved", saved.shown == "cow_milk" and saved.shown2 == "duck_feather" and table.concat(Orders.shownIn(saved), " ") == "cow_milk duck_feather")
saved = Orders.clean({ shown = "cow_milk", shown2 = "cow_milk" })
check("a damaged save has none twice", saved.shown == "cow_milk" and saved.shown2 == nil and Orders.clean({ shown2 = 5 }).shown2 == nil)
check("only the second", table.concat(Orders.shownIn({ shown2 = "duck_feather" }), " ") == "duck_feather")

nextBoard = { { "cow_milk", "duck_feather" }, { "cow_milk", "duck_feather" }, { "cow_milk" }, { "duck_feather", "rabbit_hair" }, { "duck_feather" } }
due = true
service.refreshAll({ 1 })
check("what they hear about two", told ~= nil and string.find(told, "3 new orders", 1, true) ~= nil and string.find(told, "and 4 your", 1, true) ~= nil and string.find(told, "2 of them want both", 1, true) ~= nil, told)
told = nil
service.refreshAll({ 1 })
check("nothing advertised, nothing said", told == nil)
data.orders.shown = "cow_milk"
service.refreshAll({ 1 })
check("what they hear about one", told ~= nil and string.find(told, "3 new orders", 1, true) ~= nil and not string.find(told, "both", 1, true), told)

near = false
check("only at Hank's", not service.hide(nil, { slot = 1 }).ok and not service.show(nil, { key = "cow_milk" }).ok)

print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
