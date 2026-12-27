-- The land and barn that come with rebirths (Progression.REBIRTH_TIERS, PlotService.growForRebirths).
--   lune run tests/rebirth_farm/check.luau
-- 1. Every barn in the table has the land it needs, and nothing ever gets smaller.
-- 2. A save grows to its rebirths, wherever its barn stands, and what is in the barn stays in it.
-- 3. Who has more than their rebirths give keeps it, and with BY_REBIRTH off nothing grows.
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

-- Stands for anything the server needs that these checks don't.
local anything: any
anything = setmetatable({}, {
	__index = function()
		return anything
	end,
	__call = function()
		return anything
	end,
})

-- The shared modules are real, except what builds models; a path stands for a ModuleScript.
local function isReal(path: string): boolean
	if string.match(path, "^src/shared/Models") or string.match(path, "^src/shared/Util/") then
		return false
	end
	return string.match(path, "^src/shared/") ~= nil or string.match(path, "PlotService$") ~= nil
end
local handlers: { [string]: (any, any) -> any } = {}
local loaded: { [string]: any } = {
	["src/server/Services/Net"] = setmetatable({
		register = function(action, handler)
			handlers[action] = handler
		end,
		fail = function(message)
			return { ok = false, error = message }
		end,
	}, { __index = anything }),
}
local function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			if key == "FindFirstChild" then
				return function() end
			end
			return node(if key == "Parent" then string.match(path, "^(.*)/[^/]+$") :: string else path .. "/" .. key)
		end,
	})
end
local function load(path: string): any
	if loaded[path] == nil then
		if not isReal(path) then
			return anything
		end
		loaded[path] = luau.load(luau.compile(fs.readFile(path .. ".luau")), {
			debugName = path,
			environment = {
				game = { GetService = function(_, name)
					return if name == "ReplicatedStorage" then { Shared = node("src/shared") } else anything
				end },
				script = node(path),
				require = function(n)
					return load(n.path)
				end,
				warn = function(...)
					check("no warnings", false, table.concat({ ... }, " "))
				end,
				Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, CFrame = roblox.CFrame, Color3 = roblox.Color3,
				Enum = roblox.Enum, Instance = { new = function()
					return anything
				end },
				Random = anything, RaycastParams = anything, OverlapParams = anything, workspace = anything, task = anything, Font = anything,
			},
		})()
	end
	return loaded[path]
end

local Progression = load("src/shared/Config/Progression")
local PlotService = load("src/server/Services/PlotService")
local TIERS = Progression.REBIRTH_TIERS
local LAST = #TIERS

local before = { land = 1, barn = 1 }
for rebirths = 0, LAST do
	local tier = TIERS[rebirths]
	local size = Progression.LAND_TIERS[tier.land].size
	check(
		string.format("%d rebirths: %d x %d, %s", rebirths, size, size, Progression.BARN_TIERS[tier.barn].name),
		Progression.BARN_TIERS[tier.barn].minLandTier <= tier.land and tier.land >= before.land and tier.barn >= before.barn
	)
	before = tier
end
check("the last one is the best there is", before.land == #Progression.LAND_TIERS and before.barn == #Progression.BARN_TIERS)

local function fits(data: any): boolean
	local size = Progression.barnFootprint(Progression.BARN_TIERS[data.barnTier])
	return PlotService.footprintInside(Progression.LAND_TIERS[data.landTier].size / 2, data.barn.x, data.barn.z, 0, size.X, size.Y)
end

-- Every way through the table, with the barn in the middle, at the back, and in every corner.
local grown, bad = 0, {}
for from = 0, LAST do
	for to = from, LAST + 2 do
		for _, sx in { -1, 0, 1 } do
			for _, sz in { -1, 0, 1 } do
				local tier = TIERS[from]
				local half = Progression.LAND_TIERS[tier.land].size / 2
				local size = Progression.barnFootprint(Progression.BARN_TIERS[tier.barn])
				local barn = { x = sx * (half - size.X / 2), z = sz * (half - size.Y / 2), yaw = 0 }
				local trough = { uid = "t", id = "trough_plastic", x = barn.x, y = 0, z = barn.z, yaw = 0 }
				local fence = { uid = "f", id = "fence_t1", x = -barn.x, y = 0, z = if sz == 0 then half - 1 else -barn.z, yaw = 0, len = 8 }
				local fx, fz = fence.x, fence.z
				local data = { rebirths = to, landTier = tier.land, barnTier = tier.barn, barn = barn, items = { trough, fence } }
				PlotService.growForRebirths(data)
				grown += 1
				local want = TIERS[math.min(to, LAST)]
				if data.landTier ~= want.land or data.barnTier ~= want.barn or not fits(data)
					or math.abs(trough.x - data.barn.x) > 1e-6 or math.abs(trough.z - data.barn.z) > 1e-6
					or ((sx ~= 0 or sz ~= 0) and (fence.x ~= fx or fence.z ~= fz)) then
					table.insert(bad, string.format("%d to %d at %d, %d", from, to, sx, sz))
				end
			end
		end
	end
end
check("every farm grows, and what is in the barn stays in it", #bad == 0, if #bad > 0 then table.concat(bad, "; ") else grown .. " farms")

local function save(rebirths: number, land: number, barn: number)
	return { rebirths = rebirths, landTier = land, barnTier = barn, barn = { x = 0, z = 0, yaw = 0 }, items = {}, coins = 1e12 }
end
local rich = save(1, 6, 2)
local landGrew, barnGrew = PlotService.growForRebirths(rich)
check("more land than the rebirths give stays, and the barn still grows", rich.landTier == 6 and rich.barnTier == 3 and not landGrew and barnGrew)
check("nothing is for sale", not handlers.UpgradeLand({}, {}).ok and not handlers.UpgradeBarn({}, {}).ok)

Progression.BY_REBIRTH = false
local bought = save(5, 2, 2)
landGrew, barnGrew = PlotService.growForRebirths(bought)
check("for coins, rebirths give nothing", bought.landTier == 2 and bought.barnTier == 2 and not landGrew and not barnGrew)
Progression.BY_REBIRTH = true

if failed > 0 then
	error(failed .. " failed")
end
print("all good")
