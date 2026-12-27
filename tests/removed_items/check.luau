-- Items taken out of the game (Catalog.REMOVED): saves that still have some, and the crates.
--   lune run tests/removed_items/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Stands for the services that these checks don't need.
local anything: any
anything = setmetatable({}, {
	__index = function()
		return anything
	end,
	__call = function()
		return anything
	end,
})

-- Modules: a path stands for a ModuleScript, `require` runs the file.
local loaded: { [string]: any } = {}
loaded["src/shared/AnimalNav"] = anything
local function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			if key == "FindFirstChild" then
				return function() end
			end
			return node(if key == "Parent" then string.match(path, "^(.*)/") :: string else path .. "/" .. key)
		end,
	})
end
local function run(path: string): any
	if loaded[path] == nil then
		loaded[path] = luau.load(fs.readFile(path .. ".luau"), {
			debugName = path,
			injectGlobals = true,
			environment = {
				game = { GetService = function(_, name)
					return if name == "ReplicatedStorage" then { Shared = node("src/shared") } else anything
				end },
				script = node(path),
				require = function(n)
					return run(n.path)
				end,
				Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, CFrame = roblox.CFrame, Color3 = roblox.Color3, Enum = roblox.Enum,
				Random = anything, task = anything, RaycastParams = anything, OverlapParams = anything, workspace = anything, Instance = anything,
			},
		})()
	end
	return loaded[path]
end
local PlayerData = run("src/server/Services/PlayerData")
local Catalog = run("src/shared/Config/Catalog")

for id in Catalog.REMOVED do
	check(id .. " is not an item any more", Catalog.get(id) == nil)
end
for _, crate in Catalog.CRATES do
	local total = 0
	for _, odd in Catalog.crateOdds(crate) do
		total += odd.chance
	end
	check(crate.name .. ": the chances add up", math.abs(total - 1) < 1e-9, total)
end

local MOUND = "land_grass_mound"
local function rec(uid: string, id: string, x: number, y: number): any
	return { uid = uid, id = id, x = x, y = y, z = 40, yaw = 0.5 }
end
local function save(inventory: any, items: any): any
	return { version = 1, coins = 100, landTier = 3, barnTier = 1, flatPaths = true, inventory = inventory, items = items }
end

local raw = save({ [MOUND] = 2, land_hedge = 5 }, { rec("a", "land_hedge", 0, 0), rec("b", MOUND, 20, 0), rec("c", "deco_flowerpot", 20, 2.3), rec("d", "path_brick", -20, 0) })
local data = PlayerData.sanitize(raw)
check("a crate's three mounds pay what the crate cost", data.coins == 100 + 2500, data.coins)
check("no mounds in the bag, the rest is there", data.inventory[MOUND] == nil and data.inventory.land_hedge == 5)
local same = #data.items == 3
for i, uid in { "a", "c", "d" } do
	local new, old = data.items[i], raw.items[if i == 1 then 1 else i + 1]
	same = same and new.uid == uid and new.id == old.id and new.x == old.x and new.y == old.y and new.z == old.z and new.yaw == old.yaw
end
check("nothing else on the farm moved or went", same)

local again = PlayerData.sanitize(PlayerData.serialize(data))
check("paid once", again.coins == data.coins and #again.items == 3, again.coins)

check("one mound", PlayerData.sanitize(save({ [MOUND] = 1 }, {})).coins == 934)
check("a mound saved twice counts once", PlayerData.sanitize(save({}, { rec("a", MOUND, 0, 0), rec("a", MOUND, 0, 0) })).coins == 934)
check("no mounds, no coins", PlayerData.sanitize(save({ land_hedge = 1 }, { rec("a", "land_hedge", 0, 0) })).coins == 100)
check("bad counts", PlayerData.sanitize(save({ [MOUND] = 0 / 0 }, {})).coins == 100 and PlayerData.sanitize(save({ [MOUND] = -4 }, {})).coins == 100)
raw = save({}, { rec("a", MOUND, 0, 0), rec("b", "path_brick", 9, 0) })
raw.flatPaths = nil
data = PlayerData.sanitize(raw)
check("a farm from before the flat paths", data.coins == 934 and #data.items == 1 and data.items[1].uid == "b")

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
