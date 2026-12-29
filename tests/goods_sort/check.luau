-- The order of the inventory's Goods tab, and that the server remembers what was collected last.
--   lune run tests/goods_sort/check.luau
-- The buttons themselves are pressed in tests/menus/check.luau.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

local node
node = function(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, name)
			if name == "Parent" then
				return node((string.gsub(path, "/[^/]+$", "")))
			elseif name == "FindFirstChild" or name == "WaitForChild" then
				return function(_, child)
					return node(path .. "/" .. child)
				end
			end
			return node(path .. "/" .. name)
		end,
	})
end

local now = 1000
local registered = {}
local data = { goods = { cow_milk = 3 } :: any, goodsAt = {} :: any }
local loaded: { [string]: any } = {
	["src/client/UI/Theme"] = {},
	["src/client/UI/Components"] = {},
	["src/shared/Models/Good"] = {},
	["src/shared/Animals"] = { ZONES = luau.load("return " .. string.match(fs.readFile("src/shared/Animals.luau"), "Animals%.ZONES = (%b{})") :: string)() },
	["src/server/Services/PlayerData"] = { get = function()
		return data
	end, markDirty = function() end },
	["src/server/Services/Net"] = {
		check = { int = function(n)
			return n
		end },
		register = function() end,
		addStateProvider = function(f)
			table.insert(registered, f)
		end,
	},
}
local env = {
	game = { GetService = function()
		return { Shared = node("src/shared"), FindFirstChild = function()
			return node("src/shared")
		end }
	end },
	os = setmetatable({ time = function()
		return now
	end }, { __index = os }),
	Vector2 = roblox.Vector2,
	Vector3 = roblox.Vector3,
	CFrame = roblox.CFrame,
	Color3 = roblox.Color3,
	Enum = roblox.Enum,
	Random = { new = function()
		return {}
	end },
}
local function load(path: string)
	if loaded[path] == nil then
		local file = if fs.isFile(path .. ".luau") then path .. ".luau" else path .. "/init.luau"
		local own: any = table.clone(env)
		own.script = node(path)
		own.require = function(at)
			return load(at.path)
		end
		loaded[path] = luau.load(fs.readFile(file), { debugName = path, environment = own })()
	end
	return loaded[path]
end

local GoodsSort = load("src/client/UI/GoodsSort")
local Goods = load("src/shared/Config/Goods")
local goods = { cow_milk = 900, ["cow_milk:Gold"] = 1, chicken_egg = 2, lion_hair = 1, trex_tooth = 1, ["chicken_egg:Gigantic"] = 1, nonsense = 4, duck_feather = 0 }
local times = { chicken_egg = 50, lion_hair = 40, cow_milk = 60 }
local function order(by: string): string
	local keys = {}
	for i, entry in GoodsSort.sorted(goods, times, by) do
		keys[i] = entry.key
	end
	return table.concat(keys, " ")
end

check("the tab starts with the price", GoodsSort.WAYS[1].id == "price")
local Orders = load("src/shared/Config/Orders")
local last = math.huge
local falls = true
local list = GoodsSort.sorted(goods, times, "price")
for _, entry in list do
	falls = falls and Orders.price(entry.key) <= last
	last = Orders.price(entry.key)
end
check("price: the dearest first, not the biggest pile", falls and #list == 6 and list[1].key == "trex_tooth", order("price"))
check("rarity: the rarest animal first", string.find(order("rarity"), "^trex_tooth lion_hair ") ~= nil, order("rarity"))
check("name: every size and finish together, the dearest first", order("name") == "chicken_egg:Gigantic chicken_egg cow_milk:Gold cow_milk lion_hair trex_tooth", order("name"))
check("newest: the last one first, unknown times at the end", string.find(order("newest"), "^cow_milk chicken_egg lion_hair trex_tooth ") ~= nil, order("newest"))

local Service = load("src/server/Services/GoodsService")
Service.start()
Service.add({}, "chicken_egg", 1)
now = 2000
Service.add({}, "cow_milk", 1)
check("server: when each was collected", data.goodsAt.chicken_egg == 1000 and data.goodsAt.cow_milk == 2000)
Service.take({ GetAttribute = function() end }, "cow_milk", 1)
check("server: using one doesn't change it", data.goodsAt.cow_milk == 2000)
local state: any = {}
for _, f in registered do
	f({}, state)
end
check("server: the player hears of it", state.goodsAt == data.goodsAt)
local clean = Goods.cleanTimes({ cow_milk = 5, lion_hair = 6, chicken_egg = "x", trex_tooth = -1 }, { cow_milk = 1, chicken_egg = 1, trex_tooth = 1 })
check("saves: only good times, of goods they have", clean.cow_milk == 5 and clean.lion_hair == nil and clean.chicken_egg == nil and clean.trex_tooth == nil)

print(if failed == 0 then "All good." else failed .. " failed.")
process.exit(if failed == 0 then 0 else 1)
