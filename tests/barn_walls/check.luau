-- Troughs and the walls of the barn (BarnPen.inWall), for every barn.
--   lune run tests/barn_walls/check.luau
-- The answer is compared with one worked out point by point: a trough is in a wall when
-- some point of it is in the building (BarnPen.covers) but not in a room (BarnPen.contains).
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local function load(path: string, modules: { [string]: any }): any
	local at = setmetatable({}, {
		__index = function(self, name)
			return modules[name] or self
		end,
	})
	local env = { Vector2 = roblox.Vector2, Vector3 = roblox.Vector3, Color3 = roblox.Color3, script = at }
	env.require = function(module)
		return module
	end
	return luau.load(fs.readFile(path), { debugName = path, environment = env, injectGlobals = true })()
end

local Progression = load("src/shared/Config/Progression.luau", {})
local BarnPen = load("src/shared/BarnPen.luau", { PenWalk = {}, Progression = Progression })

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
if failed > 0 then
	error(failed .. " failed")
end
