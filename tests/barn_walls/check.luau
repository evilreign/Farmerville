-- What may stand at the walls of the barn (BarnPen.inWall, BarnWalls), for every barn.
--   lune run tests/barn_walls/check.luau
-- The answer is compared with one worked out point by point: a trough is in a wall when
-- some point of it is in the building (BarnPen.covers) but not in a room (BarnPen.contains).
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

-- Stands for the services that some of the modules look at.
local anything: any
anything = setmetatable({}, {
	__index = function()
		return anything
	end,
	__call = function()
		return anything
	end,
	__iter = function()
		return function() end
	end,
})
-- The real modules; a path stands for a ModuleScript.
local loaded: { [string]: any } = {}
local function node(path: string): any
	return setmetatable({ path = path }, { __index = function(_, key)
		if key == "FindFirstChild" then
			return function() end
		end
		return node(if key == "Parent" then string.match(path, "^(.*)/[^/]+$") :: string else path .. "/" .. key)
	end })
end
local function load(path: string): any
	if loaded[path] == nil then
		local file = if fs.isFile(path .. ".luau") then path .. ".luau" else path .. "/init.luau"
		loaded[path] = luau.load(fs.readFile(file), {
			debugName = path,
			environment = {
				Vector2 = roblox.Vector2, Vector3 = roblox.Vector3, Color3 = roblox.Color3, CFrame = roblox.CFrame, Enum = roblox.Enum,
				game = anything,
				RaycastParams = anything, OverlapParams = anything, workspace = anything, task = anything,
				script = node(path),
				require = function(module)
					return load(module.path)
				end,
			},
		})()
	end
	return loaded[path]
end

local Progression = load("src/shared/Config/Progression")
local BarnPen = load("src/shared/BarnPen")

local STEP = 0.2
local random = Random and Random.new(7) or nil
local function between(a: number, b: number): number
	return if random then random:NextNumber(a, b) else a + (b - a) * math.random()
end

local checked, inside, failed = 0, 0, 0
for _, tier in Progression.BARN_TIERS do
	for _ = 1, 400 do
		local barn = { x = between(-20, 20), z = between(-20, 20), yaw = 0 }
		local spot = {
			x = barn.x + between(-0.75, 0.75) * tier.width,
			z = barn.z + between(-0.6, 0.6) * tier.depth,
			yaw = math.rad(math.floor(between(0, 24)) * 15),
			sx = between(3, 10),
			sz = between(2, 4),
		}
		local c, s = math.cos(spot.yaw), math.sin(spot.yaw)
		local function hits(shrink: number): boolean
			local hx, hz = spot.sx / 2 - shrink, spot.sz / 2 - shrink
			for i = 0, math.ceil(2 * hx / STEP) do
				for k = 0, math.ceil(2 * hz / STEP) do
					local lx, lz = math.min(-hx + i * STEP, hx), math.min(-hz + k * STEP, hz)
					local x, z = spot.x + lx * c + lz * s, spot.z - lx * s + lz * c
					if BarnPen.covers(barn, tier, x, z) and not BarnPen.contains(barn, tier, x, z) then
						return true
					end
				end
			end
			return false
		end
		local answer = BarnPen.inWall(barn, tier, spot, 0)
		checked += 1
		inside += if answer then 1 else 0
		-- Within a finger's width of a wall either answer is fine.
		if answer ~= hits(0.05) and hits(-0.1) == hits(0.2) then
			failed += 1
			print(string.format("FAIL  tier %d: %.2f, %.2f from the barn, turned %d", tier.tier, spot.x - barn.x, spot.z - barn.z, math.deg(spot.yaw)))
		end
	end
end
print(string.format("%d spots, %d of them in a wall, %d wrong", checked, inside, failed))

-- The middle of the ground floor and of the loft is free, and over the porch there is a wall upstairs only.
for _, tier in Progression.BARN_TIERS do
	local barn = { x = 0, z = 0, yaw = 0 }
	local centre = BarnPen.centre(barn, tier)
	local spot = { x = centre.X, z = centre.Y, yaw = 0, sx = 6, sz = 3 }
	assert(not BarnPen.inWall(barn, tier, spot, 0) and not BarnPen.inWall(barn, tier, spot, tier.groundHeight), "the middle is free")
	if tier.tier >= 9 then
		local porch = { x = centre.X, z = centre.Y - tier.depth / 2 + 1, yaw = 0, sx = 4, sz = 2 }
		assert(not BarnPen.inWall(barn, tier, porch, 0), "the porch is free")
		assert(BarnPen.inWall(barn, tier, porch, tier.groundHeight), "over the porch is the front wall")
	end
end

---------------------------------------------------------------------------
-- BarnWalls: fences, tall things and paths
---------------------------------------------------------------------------
local Catalog = load("src/shared/Config/Catalog")
local PathLayers = load("src/shared/PathLayers")
local BarnWalls = load("src/shared/BarnWalls")
local function check(name: string, tier: any, ok: boolean)
	if not ok then
		failed += 1
		print("FAIL  tier " .. tier.tier .. ": " .. name)
	end
end
local V2 = roblox.Vector2
local runs, through = 0, 0
for _, tier in Progression.BARN_TIERS do
	local barn = { x = 12, z = -7, yaw = 0 }
	local W, D, G = tier.width / 2, tier.depth / 2, tier.groundHeight
	local function at(x: number, z: number)
		return BarnPen.fromBuilding(barn, tier, V2.new(x, z))
	end
	local function run(ax: number, az: number, bx: number, bz: number, y: number?): boolean
		return BarnWalls.blocksRun(barn, tier, at(ax, az), at(bx, bz), y)
	end
	-- Against an answer counted point by point.
	for _ = 1, 100 do
		local a = at(between(-1.5, 1.5) * W, between(-1.5, 1.5) * D)
		local b = at(between(-1.5, 1.5) * W, between(-1.5, 1.5) * D)
		local length = (b - a).Magnitude
		-- In the wall by a finger's width, and in it at all.
		local deep, touching = 0, 0
		for i = 0.01, length, 0.02 do
			local on = a + (b - a) * (i / length)
			local p = BarnPen.toBuilding(barn, tier, on.X, on.Y)
			deep += if BarnPen.within(tier, p, 0.1) and not BarnPen.within(tier, p, 0.9) then 0.02 else 0
			touching += if BarnPen.within(tier, p, 0) and not BarnPen.within(tier, p, 1) then 0.02 else 0
		end
		local answer = BarnWalls.blocksRun(barn, tier, a, b)
		runs += 1
		through += if answer then 1 else 0
		check(string.format("a fence with %.2f studs in a wall", deep), tier, if answer then touching > 0.55 else deep < 0.65)
		-- It can always be drawn up to where it stops, unless it starts in a wall.
		if not BarnPen.covers(barn, tier, a.X, a.Y) or BarnPen.contains(barn, tier, a.X, a.Y) then
			check("it stops before the wall", tier, not BarnWalls.blocksRun(barn, tier, a, BarnWalls.stop(barn, tier, a, b)))
		end
	end
	check("right through", tier, run(-W - 10, 3, W + 10, 3))
	check("in through the back doorway", tier, run(0, D + 8, 0, D - 8))
	check("in through one wall", tier, run(-W - 10, 3, 0, 3))
	check("up to a wall outside", tier, not run(-W - 10, 3, -W, 3))
	check("from wall to wall inside", tier, not run(-W + 1, 3, W - 1, 3))
	check("along the outside", tier, not run(-W, -D, -W, D) and not run(-W - 10, D, W + 10, D))
	check("inside a wall", tier, run(-W + 0.5, -4, -W + 0.5, 4))
	check("from the wall inwards", tier, run(-W, 3, 0, 3))
	local stop = BarnWalls.stop(barn, tier, at(-W - 10, 3), at(W + 10, 3))
	check("it stops at the outside", tier, (stop - at(-W, 3)).Magnitude < 0.01)
	stop = BarnWalls.stop(barn, tier, at(0, 3), at(W + 10, 3))
	check("and from inside at the inside", tier, (stop - at(W - 1, 3)).Magnitude < 0.01)
	if tier.tier >= 9 then
		check("a fence on the porch", tier, not run(-3, -D + 2, 3, -D + 2) and run(-3, -D + 0.5, 3, -D + 0.5, G))
	end

	local function blocks(id: string, x: number, z: number, y: number?, len: number?): boolean
		local p = at(x, z)
		return BarnWalls.blocks(barn, tier, { id = id, x = p.X, y = y or 0, z = p.Y, yaw = 0, len = len })
	end
	check("a gnome in the wall", tier, blocks("deco_gnome", W, 3))
	check("a gnome in the barn and up in the loft", tier, not blocks("deco_gnome", 0, 3) and not blocks("deco_gnome", 0, 3, G))
	check("a gnome beside the barn", tier, not blocks("deco_gnome", -W - Catalog.get("deco_gnome").size.X / 2, 3))
	check("a pine in the barn goes through its ceiling", tier, blocks("land_tree_pine", 0, 0))
	check("and in the loft of a small one through the roof", tier, blocks("land_tree_pine", 0, 0, G) or tier.tier > 3)
	check("a pine beside the barn", tier, not blocks("land_tree_pine", -W - Catalog.get("land_tree_pine").size.X / 2, 0))
	for id in PathLayers.LOOKS do
		check("a path half in the barn", tier, not blocks(id, W, 0) and not blocks(id, 0, -D))
	end
end
print(string.format("%d fences, %d of them through a wall", runs, through))
if failed > 0 then
	error(failed .. " failed")
end
