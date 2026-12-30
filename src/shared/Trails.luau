--!strict
-- The world's own paths, for the wild animals that keep off them (Animals.wander): the trail
-- through the middle of World 1's and World 2's valleys, and the dirt paths between the farms.
-- The paths that players lay on their farms are PlotService's.
--
--   Trails.near(p, radius) -> PathGround.Ground?   nil when there is no path within `radius`
--   Trails.beside(p)       -> Vector2              in a valley: the same spot, but well to the side of the trail
--   Trails.spot(layout, z, side, out) -> number    local x of a spot `out` (0 to 1) of the way from there to the wall
-- Points are the world's X and Z.
local PathGround = require(script.Parent.PathGround)
local Valleys = require(script.Parent.Valleys)
local WorldLayout = require(script.Parent.Config.WorldLayout)

local Trails = {}

Trails.HALF_WIDTH = 9 -- of a valley's trail, with its frayed edges
Trails.GAP = 2 -- studs of grass kept between a path and an animal
Trails.BESIDE = 28 -- studs from the trail's middle to the middle of where an animal wanders
local WALL = 14 -- and at least this far from the valley's wall

local function farmPath(x: number, z: number): boolean
	return WorldLayout.distanceToPath(x, z, 40) < Trails.GAP
end

function Trails.near(p: Vector2, radius: number): PathGround.Ground?
	local valley = Valleys.at(Vector3.new(p.X, 0, p.Y))
	if not valley then
		return if WorldLayout.distanceToPath(p.X, p.Y, radius + 40) < radius + Trails.GAP then PathGround.of(farmPath) else nil
	end
	local layout = valley.layout
	local origin = layout.toWorld(0, 0, 0)
	local half = Trails.HALF_WIDTH + Trails.GAP
	-- It winds, by less than a stud sideways for each stud along.
	if math.abs(p.X - origin.X - layout.trailX(p.Y - origin.Z)) > half + radius * 1.5 then
		return nil
	end
	return PathGround.of(function(x, z)
		return math.abs(x - origin.X - layout.trailX(z - origin.Z)) < half
	end)
end

function Trails.spot(layout: any, z: number, side: number, out: number): number
	local trail = layout.trailX(z)
	local room = math.max(side * (side * (layout.halfWidth(z, side) - WALL) - trail), 0)
	local least = math.min(Trails.BESIDE, room)
	return trail + side * (least + (room - least) * out)
end

function Trails.beside(p: Vector2): Vector2
	local valley = Valleys.at(Vector3.new(p.X, 0, p.Y))
	if not valley then
		return p
	end
	local layout = valley.layout
	local origin = layout.toWorld(0, 0, 0)
	local x, z = p.X - origin.X, p.Y - origin.Z
	local side = if x < layout.trailX(z) then -1 else 1
	local least = Trails.spot(layout, z, side, 0)
	return Vector2.new(origin.X + (if side < 0 then math.min(x, least) else math.max(x, least)), p.Y)
end

return Trails
