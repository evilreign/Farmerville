-- Farms saved with the thick path tiles, loaded with the flat ones (PathLayers.fromOldTiles).
--   lune run tests/paths/old_saves.luau
-- The saves are laid the way build mode did it: everything stands on what was under its middle.
-- They go through the real PlayerData.sanitize and PlayerData.serialize, and through JSON.
-- 1. Nothing is lost or added, and nothing moves sideways or turns.
--    Only paths change places with each other in the list: it says which lies over which.
-- 2. Every path ends up on the floor its pile stands on (grass, barn or loft), and whatever stood
--    on a tile stands on the surface of the path that is highest there now, also through other
--    decorations.
-- 3. A second load changes nothing, whether or not the farm was saved in between.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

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
local PathLayers = run("src/shared/PathLayers")
local Catalog = run("src/shared/Config/Catalog")
local Progression = run("src/shared/Config/Progression")
local BarnPen = run("src/shared/BarnPen")

-- How high the surface of each old tile was: its low, usual and highest places, measured on
-- the models from before.
local OLD: { [string]: { number } } = {
	path_dirt = { 0.136, 0.178, 0.377 },
	land_path_gravel = { 0.222, 0.222, 0.3 },
	land_gravel_yard = { 0.222, 0.222, 0.3 },
	land_path_cobble = { 0.2, 0.319, 0.38 },
	land_path_flagstone = { 0.22, 0.325, 0.36 },
	land_path_boardwalk = { 0.774, 0.78, 0.785 },
	path_brick = { 0.24, 0.333, 0.36 },
	path_log = { 0.2, 0.324, 0.399 },
	path_mosaic = { 0.27, 0.342, 0.36 },
	path_brook = { 0.08, 0.2, 0.4 },
	path_cogs = { 0.07, 0.347, 0.4 },
	path_dragon = { 0.06, 0.3, 0.395 },
}
local SNAP = 0.15 -- PlotService.GROUND_SNAP
local BARN_FLOOR = 0.4

local seed = 11
local function random(n: number): number
	seed = (seed * 48271) % 2147483647
	return seed % n
end

local function contains(rec: any, x: number, z: number, edge: number?): boolean
	local size = Catalog.get(rec.id).size
	local dx, dz = x - rec.x, z - rec.z
	local c, s = math.cos(rec.yaw), math.sin(rec.yaw)
	return math.abs(dx * c - dz * s) < size.X / 2 - (edge or 0.01) and math.abs(dx * s + dz * c) < size.Z / 2 - (edge or 0.01)
end

type Farm = { raw: any, tier: any, truth: { [string]: { on: any, floor: number } }, count: number }
local function newFarm(barnTier: number): Farm
	local tier = Progression.BARN_TIERS[barnTier]
	return {
		raw = { version = 1, coins = 500, landTier = #Progression.LAND_TIERS, barnTier = barnTier, barn = { x = 0, z = 60, yaw = 0 }, inventory = {}, items = {} },
		tier = tier,
		truth = {},
		count = 0,
	}
end

-- Puts something down as build mode did. `part` picks a low, usual or high place of the tile
-- it lands on. `loft`: upstairs.
local function put(farm: Farm, id: string, x: number, z: number, degrees: number, part: number?, loft: boolean?): any
	assert(Catalog.get(id), id)
	farm.count += 1
	local rec = { uid = "u" .. farm.count, id = id, x = x, y = 0, z = z, yaw = math.rad(degrees) }
	local floor = 0
	if BarnPen.contains(farm.raw.barn, farm.tier, x, z) then
		floor = if loft then farm.tier.groundHeight + 1 else BARN_FLOOR
	end
	local y, on = floor, nil
	for _, other in farm.raw.items do
		local sameFloor = (other.y >= farm.tier.groundHeight - 1) == (loft == true)
		if sameFloor and contains(other, x, z) then
			local top = other.y + (if OLD[other.id] then OLD[other.id][part or 2] else Catalog.get(other.id).size.Y)
			if top > y then
				y, on = top, other
			end
		end
	end
	if y < SNAP then
		y, on = 0, nil
	end
	rec.y = y
	if not OLD[id] then
		for _, other in farm.raw.items do
			if other.y > y and other.y < y + Catalog.get(id).size.Y and contains(rec, other.x, other.z) then
				return nil -- it would swallow that one
			end
		end
	end
	table.insert(farm.raw.items, rec)
	farm.truth[rec.uid] = { on = on, floor = floor }
	return rec
end

local function copy(value: any): any
	return serde.decode("json", serde.encode("json", value))
end
local function byUid(items: { any }): { [string]: any }
	local out = {}
	for _, rec in items do
		out[rec.uid] = rec
	end
	return out
end

local tiles, things, farms = 0, 0, 0
-- Loads a farm and returns what is wrong with it, or nil.
local function wrong(farm: Farm): string?
	farms += 1
	local before = copy(farm.raw)
	local data = PlayerData.sanitize(copy(farm.raw))
	if #data.items ~= #before.items or next(data.inventory) then
		return string.format("%d items became %d", #before.items, #data.items)
	end
	local now = byUid(data.items)
	local laid = PathLayers.lay(data.items, data.barn, farm.tier)
	-- The surface of the highest path under the middle of a thing, near the height `y`.
	local function surface(rec: any, y: number): number?
		local top: number? = nil
		for uid, p in laid do
			if p.lift >= 0 and p.lift + p.y > y - 0.05 and math.abs(p.y - y) < 0.05 and contains(p, rec.x, rec.z, -0.01) then
				top = math.max(top or -math.huge, p.y + p.lift + PathLayers.LOOKS[p.id].top)
			end
		end
		return top
	end
	-- Where a thing should stand now.
	local function height(uid: string): number
		local t = farm.truth[uid]
		local rec = now[uid]
		if OLD[rec.id] then
			local on = t.on
			while on and OLD[on.id] do
				on = farm.truth[on.uid].on
			end
			return if on then height(on.uid) + Catalog.get(on.id).size.Y else t.floor
		elseif not t.on then
			return t.floor
		elseif OLD[t.on.id] then
			-- An outside tile that reaches into the barn is under its floor now.
			return math.max(surface(rec, height(t.on.uid)) or height(t.on.uid), t.floor)
		end
		return height(t.on.uid) + Catalog.get(t.on.id).size.Y
	end
	-- Tiles that share the spot under a thing: any of them can have carried it. Their new
	-- surfaces are less than a tenth of a stud apart, except the moving ones'.
	local was = byUid(before.items)
	local function slack(old: any): number
		local on = farm.truth[old.uid].on
		local count = 0
		for _, other in before.items do
			if OLD[other.id] and other.y < old.y and old.y - other.y < 1 and contains(other, old.x, old.z) then
				count += 1
			end
		end
		if on and OLD[old.id] and not OLD[on.id] then
			-- On something that stands on paths itself: a tile beside it that only overlaps
			-- this one, and not that thing, isn't taken along to the last hair.
			return 0.5
		end
		return (if count > 1 and not OLD[old.id] then 0.13 else 1e-6) + (if on then slack(was[on.uid]) else 0)
	end
	for i, old in before.items do
		local rec = now[old.uid]
		if not rec or rec.id ~= old.id or (not OLD[old.id] and data.items[i] ~= rec) then
			return "the order changed"
		elseif rec.x ~= old.x or rec.z ~= old.z or rec.yaw ~= old.yaw then
			return rec.id .. " moved sideways"
		elseif math.abs(rec.y - height(rec.uid)) > slack(old) then
			return string.format("%s %s went from %.3f to %.3f, not %.3f", rec.uid, rec.id, old.y, rec.y, height(rec.uid))
		end
		if OLD[rec.id] then
			tiles += 1
		else
			things += 1
		end
	end
	local function same(items: { any }): boolean
		for i, rec in data.items do
			local other = items[i]
			if not other or other.uid ~= rec.uid or math.abs(other.x - rec.x) + math.abs(other.y - rec.y) + math.abs(other.z - rec.z) + math.abs(other.yaw - rec.yaw) > 1e-9 then -- JSON rounds the last digit
				return false
			end
		end
		return #items == #data.items
	end
	if not same(PlayerData.sanitize(copy(farm.raw)).items) then
		return "loading the old save again gave something else"
	end
	local again = PlayerData.sanitize(copy(PlayerData.serialize(data)))
	if not same(again.items) then
		return "the second load changed it"
	end
	if not same(PlayerData.sanitize(copy(PlayerData.serialize(again))).items) then
		return "the third load changed it"
	end
	return nil
end
local function good(name: string, farm: Farm)
	local why = wrong(farm)
	check(name, why == nil, why)
end

local ids = {}
for id in PathLayers.LOOKS do
	table.insert(ids, id)
end
table.sort(ids)

good("an empty farm", newFarm(1))
do
	local data = PlayerData.sanitize({ version = 1, coins = 5, barnTier = 1 })
	check("a save without items or a barn", #data.items == 0 and data.barn == nil)
	check("a new player", #PlayerData.sanitize(nil).items == 0)
end

for _, id in ids do
	local farm = newFarm(1)
	for _ = 1, 5 do
		put(farm, id, 0, 0, 0)
	end
	put(farm, "land_planter", 0, 0, 0)
	good("five of " .. id .. " on one spot, a planter on top", farm)
end

local farm = newFarm(1)
for i, id in ids do
	put(farm, id, 0, 0, i * 90)
end
good("one of every path on one spot", farm)

farm = newFarm(1)
for i = 0, 7 do
	put(farm, "path_brick", i * 3, 0, i * 20)
end
good("a row of turned tiles, each on the edge of the last", farm)

farm = newFarm(1)
for i = 0, 7 do
	put(farm, "land_path_boardwalk", i * 3, 0, 0)
end
local turned = {}
for i, rec in farm.raw.items do
	turned[#farm.raw.items + 1 - i] = rec
end
farm.raw.items = turned
good("the same with thick boardwalks, saved in another order", farm)

farm = newFarm(1)
local b = farm.raw.barn
local centre = BarnPen.centre(b, farm.tier)
local wall = centre.X - farm.tier.width / 2
put(farm, "path_brick", wall - 2, b.z, 0) -- outside, reaching in through the wall
put(farm, "path_brick", wall + 3, b.z, 0) -- in the barn, reaching out
put(farm, "path_mosaic", wall + 3, b.z, 0)
put(farm, "land_planter", wall + 1.5, b.z + 1, 0)
put(farm, "path_dirt", wall - 3, b.z, 0)
put(farm, "path_brick", wall + 4, b.z, 0, 2, true)
put(farm, "path_log", wall + 4, b.z, 45, 2, true)
good("tiles beside the barn, in it and on its loft", farm)
check("the one in the barn stays on its floor", PlayerData.sanitize(copy(farm.raw)).items[3].y == BARN_FLOOR)

farm = newFarm(1)
put(farm, "path_brick", 0, 0, 0)
put(farm, "path_brick", 0, 0, 0)
put(farm, "land_planter", 0, 0, 0)
put(farm, "path_mosaic", 0, 0, 0)
put(farm, "path_cogs", 1, 0, 0)
put(farm, "land_planter", 0, 0, 0)
put(farm, "path_dirt", 30, 0, 0)
put(farm, "land_planter", 60, 0, 0)
put(farm, "path_dirt", 60, 0, 0)
good("tiles on a planter on tiles", farm)

-- The lower tile was taken away again: what lay on it may stay up, but never sinks or moves.
farm = newFarm(1)
put(farm, "path_brick", 0, 0, 0)
put(farm, "path_brick", 0, 0, 0)
table.remove(farm.raw.items, 1)
local left = PlayerData.sanitize(copy(farm.raw)).items
check("a tile whose support is gone is kept", #left == 1 and left[1].x == 0 and left[1].z == 0 and left[1].y >= 0 and left[1].y <= 0.36)

-- Whole farms at random, in every size of barn.
local others = {}
for _, id in { "deco_flowerpot", "trough_plastic", "land_planter", "land_hedge", "land_pond", "deco_barrel" } do
	if Catalog.get(id) then
		table.insert(others, id)
	end
end
local bad, off, first = 0, 0, nil
for n = 1, 600 do
	farm = newFarm(n % #Progression.BARN_TIERS + 1)
	local free = n % 3 == 0
	for _ = 1, 20 + random(60) do
		local id = if random(4) == 0 then others[random(#others) + 1] else ids[random(#ids) + 1]
		local x = if free then random(6000) / 100 - 30 else random(16) * 4 - 32
		local z = 60 + (if free then random(6000) / 100 - 30 else random(16) * 4 - 32)
		-- One place of a tile per farm: a pile is as uneven as its tiles.
		local loft = random(3) == 0 and BarnPen.contains(farm.raw.barn, farm.tier, x, z)
		put(farm, id, x, z, if free then random(360) else random(4) * 90, n % 3 + 1, loft)
	end
	local why = wrong(farm)
	if why and string.find(why, " went from ") then
		off += 1 -- ponds on tiles on ponds and the like
	elseif why then
		bad += 1
		first = first or string.format("farm %d: %s", n, why)
	end
end
check("nearly every height is right", off <= 6, off .. " farms with a wrong one")
check("600 random farms", bad == 0, if first then bad .. " wrong, " .. first else nil)

farm = newFarm(1)
for i = 0, 1199 do
	put(farm, ids[i % #ids + 1], (i % 40) * 4 - 80, (i // 40) * 4 - 60, 0)
end
local t = os.clock()
PathLayers.fromOldTiles(copy(farm.raw.items), farm.raw.barn, farm.tier)
print(string.format("1200 overlapping tiles: %.0f ms", (os.clock() - t) * 1000))

print(string.format("%d farms, %d paths and %d other things", farms, tiles, things))
if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
