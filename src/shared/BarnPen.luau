--!strict
-- BarnPen: the inside of a barn as a place where animals live, like a pen.
--
-- Pure logic on plot-local XZ, no instances. `barn` is the saved { x, z, yaw }
-- and `tier` its entry in Progression.BARN_TIERS. The layout is the one
-- described at the top of Models/Barn.luau: the building stands at the left
-- end of the footprint and has 1-stud walls; from tier 9 the front door sits
-- at the back of a porch.
--
--   BarnPen.contains(barn, tier, x, z) -> is that point inside the building?
--   BarnPen.area(tier)                 -> square studs of space for animals, both floors
--   BarnPen.floorArea(tier)            -> square studs of space on one floor
--   BarnPen.building(barn, tier)       -> outline of the whole building
--   BarnPen.edges(barn, tier)          -> walls animals never cross, doorways included
--   BarnPen.upperContains(barn, tier, x, z) -> on the loft floor (not the stair strip or over the porch)?
--   BarnPen.upperEdges(barn, tier)     -> walls round the loft floor
--
-- Animals live on both floors, and each floor has its own half of the space:
-- the building's floor area times SPACE_MULTIPLIER. Room left on one floor
-- can't be used on the other. Bigger tiers have bigger floors.

local PenWalk = require(script.Parent.PenWalk)
local Progression = require(script.Parent.Config.Progression)

local BarnPen = {}

BarnPen.KEY = "barn" -- PlotService.penAt(...).key inside the barn
BarnPen.LEVELS = 2 -- floors animals live on (ground floor and loft)
BarnPen.SPACE_MULTIPLIER = 2 -- each floor holds twice its area (owner's request)
-- Animals on the loft keep this far from the railing round the stair opening.
local STAIR_CLEAR = 0.8

local WALL = 1
local PORCH_TIER = 9
local PORCH_DEPTH = 5

type Barn = { x: number, z: number, yaw: number }
type Tier = Progression.BarnTier

local function turn(barn: Barn, x: number, z: number): Vector2
	local c, s = math.cos(barn.yaw), math.sin(barn.yaw)
	return Vector2.new(x * c + z * s, -x * s + z * c)
end

-- Middle of the building (the saved spot is the middle of the footprint).
function BarnPen.centre(barn: Barn, tier: Tier): Vector2
	return Vector2.new(barn.x, barn.z) + turn(barn, (tier.width - Progression.barnFootprint(tier).X) / 2, 0)
end

-- A plot-local point measured from the middle of the building, front at -Z.
function BarnPen.toBuilding(barn: Barn, tier: Tier, x: number, z: number): Vector2
	local d = Vector2.new(x, z) - BarnPen.centre(barn, tier)
	local c, s = math.cos(barn.yaw), math.sin(barn.yaw)
	return Vector2.new(d.X * c - d.Y * s, d.X * s + d.Y * c)
end

function BarnPen.fromBuilding(barn: Barn, tier: Tier, p: Vector2): Vector2
	return BarnPen.centre(barn, tier) + turn(barn, p.X, p.Y)
end

function BarnPen.floorArea(tier: Tier): number
	return tier.width * tier.depth * BarnPen.SPACE_MULTIPLIER
end

function BarnPen.area(tier: Tier): number
	return BarnPen.floorArea(tier) * BarnPen.LEVELS
end

-- The porch cut out of the front: half its width and its depth.
local function porch(tier: Tier): (number, number)
	if tier.tier < PORCH_TIER then
		return 0, 0
	end
	local door = math.clamp(math.floor(tier.width * 0.34 + 0.5), 9, 16)
	return door + 1.5, PORCH_DEPTH
end

function BarnPen.contains(barn: Barn, tier: Tier, x: number, z: number): boolean
	local p = BarnPen.toBuilding(barn, tier, x, z)
	if math.abs(p.X) > tier.width / 2 - WALL or math.abs(p.Y) > tier.depth / 2 - WALL then
		return false
	end
	local halfWidth, depth = porch(tier)
	return not (math.abs(p.X) <= halfWidth + WALL and p.Y < -tier.depth / 2 + depth + WALL)
end

function BarnPen.building(barn: Barn, tier: Tier): { x: number, z: number, yaw: number, sx: number, sz: number }
	local c = BarnPen.centre(barn, tier)
	return { x = c.X, z = c.Y, yaw = barn.yaw, sx = tier.width, sz = tier.depth }
end

-- Adds the three walls round the porch, on the tiers that have one.
local function addPorch(walls: { PenWalk.Wall }, barn: Barn, tier: Tier)
	local halfWidth, depth = porch(tier)
	if depth > 0 then
		local x, z0, z1 = halfWidth + WALL, -tier.depth / 2 + WALL, -tier.depth / 2 + depth + WALL
		local corners = { Vector2.new(-x, z0), Vector2.new(-x, z1), Vector2.new(x, z1), Vector2.new(x, z0) }
		for i = 1, 3 do
			table.insert(walls, {
				a = BarnPen.fromBuilding(barn, tier, corners[i]),
				b = BarnPen.fromBuilding(barn, tier, corners[i + 1]),
			})
		end
	end
end

function BarnPen.edges(barn: Barn, tier: Tier): { PenWalk.Wall }
	local c = BarnPen.centre(barn, tier)
	local walls = PenWalk.rectangle(c.X, c.Y, barn.yaw, tier.width - WALL * 2, tier.depth - WALL * 2)
	addPorch(walls, barn, tier)
	return walls
end

-- The loft floor animals can stand on: the whole upper deck except the strip
-- along the left wall with the stair opening (Models/Barn.luau builds the
-- stair 4.6 studs wide up to tier 5 and 5.6 after). The part over the porch is
-- left out by upperContains and upperEdges: the porch is outside the barn, so
-- an animal above it would count as out of its pen.
function BarnPen.upperRect(barn: Barn, tier: Tier): { x: number, z: number, yaw: number, sx: number, sz: number }
	local stair = if tier.tier <= 5 then 4.6 else 5.6
	local x0 = -tier.width / 2 + WALL + stair + STAIR_CLEAR
	local x1 = tier.width / 2 - WALL
	local c = BarnPen.fromBuilding(barn, tier, Vector2.new((x0 + x1) / 2, 0))
	return { x = c.X, z = c.Y, yaw = barn.yaw, sx = x1 - x0, sz = tier.depth - WALL * 2 }
end

function BarnPen.upperContains(barn: Barn, tier: Tier, x: number, z: number): boolean
	local r = BarnPen.upperRect(barn, tier)
	return PenWalk.inRectangle(Vector2.new(x, z), r.x, r.z, r.yaw, r.sx, r.sz) and BarnPen.contains(barn, tier, x, z)
end

function BarnPen.upperEdges(barn: Barn, tier: Tier): { PenWalk.Wall }
	local r = BarnPen.upperRect(barn, tier)
	local walls = PenWalk.rectangle(r.x, r.z, r.yaw, r.sx, r.sz)
	addPorch(walls, barn, tier)
	return walls
end

return BarnPen
