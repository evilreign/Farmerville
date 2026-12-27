--!strict
-- What the barn is in the way of: nothing on a farm may go through its walls, its ceiling or its
-- roof. Pure logic on plot-local records, used by the server and by build mode. `barn` is the
-- saved { x, z, yaw } and `tier` its entry in Progression.BARN_TIERS (see BarnPen).
--
--   BarnWalls.blocks(barn, tier, rec)      would { id, x, y, z, yaw, len? } go through the barn?
--   BarnWalls.blocksRun(barn, tier, a, b, y?)  would a fence from a to b?
--   BarnWalls.stop(barn, tier, a, b)       how far a fence from a gets on its way to b
--   BarnWalls.inside(barn, tier, p)        is that point inside, or right against a wall from there?
--   BarnWalls.nearestInside(barn, tier, p) the closest point on the inner side of the walls
--
-- Things may stand right against a wall on both sides, and a fence may end at one or run along
-- it. A doorway counts as wall. Paths are never in the way: they may lie half in the barn.
-- It only looks at new spots: what already goes through the barn of an older farm stays.

local BarnPen = require(script.Parent.BarnPen)
local Catalog = require(script.Parent.Config.Catalog)
local PathLayers = require(script.Parent.PathLayers)
local Progression = require(script.Parent.Config.Progression)

local BarnWalls = {}

BarnWalls.MESSAGE = "The barn is in the way."

local WALL = BarnPen.WALL
local TOUCH = 0.05 -- something right against a wall isn't in it
local BITE = 0.6 -- studs of a fence that may be in a wall: it still ends there
local SLACK = 1 -- studs a thing may be taller than its room (the floor lies a bit above the grass)

type Barn = { x: number, z: number, yaw: number }
type Tier = Progression.BarnTier
export type Record = { id: string, x: number, y: number, z: number, yaw: number, len: number? }

-- Upstairs there is no porch: the loft goes over it.
local function levelOf(tier: Tier, y: number): Tier
	if y < tier.groundHeight - 1 then
		return tier
	end
	local upper = table.clone(tier)
	upper.tier = 1
	return upper
end

-- The height of the roof over a point `x` studs from the middle of the building
-- (the roof profile in Models/Barn.luau).
local function roofOver(tier: Tier, x: number): number
	local W = tier.width
	local u = math.max(W / 2 - math.abs(x), 0)
	local rise
	if tier.tier < 6 then
		rise = u * 0.84
	elseif u < W * 0.15 then
		rise = u * 2
	else
		rise = W * 0.3 + (u - W * 0.15) * 3 / 7
	end
	return tier.groundHeight + tier.upperHeight + rise
end

-- The pieces of the line from a to b that lie in a wall, as shares of its length.
local function inWalls(barn: Barn, tier: Tier, a: Vector2, b: Vector2): { { from: number, to: number } }
	local p = BarnPen.toBuilding(barn, tier, a.X, a.Y)
	local way = BarnPen.toBuilding(barn, tier, b.X, b.Y) - p
	local cuts = { 0, 1 }
	for _, inset in { TOUCH, WALL - TOUCH } do
		local loop = BarnPen.corners(tier, inset)
		for i, c in loop do
			local side = loop[i % #loop + 1] - c
			local across = way.X * side.Y - way.Y * side.X
			if math.abs(across) > 1e-9 then
				local t = ((c.X - p.X) * side.Y - (c.Y - p.Y) * side.X) / across
				if t > 0 and t < 1 then
					table.insert(cuts, t)
				end
			end
		end
	end
	table.sort(cuts)
	local out = {}
	for i = 2, #cuts do
		local middle = p + way * ((cuts[i - 1] + cuts[i]) / 2)
		if BarnPen.within(tier, middle, TOUCH) and not BarnPen.within(tier, middle, WALL - TOUCH) then
			table.insert(out, { from = cuts[i - 1], to = cuts[i] })
		end
	end
	return out
end

function BarnWalls.blocksRun(barn: Barn, tier: Tier, a: Vector2, b: Vector2, y: number?): boolean
	local share = 0
	for _, piece in inWalls(barn, levelOf(tier, y or 0), a, b) do
		share += piece.to - piece.from
	end
	return share * (b - a).Magnitude > BITE
end

function BarnWalls.blocks(barn: Barn?, tier: Tier, rec: Record): boolean
	local item = Catalog.get(rec.id)
	if not barn or not item or PathLayers.isPath(rec.id) then
		return false
	end
	if rec.len then
		local half = Vector2.new(math.cos(rec.yaw), -math.sin(rec.yaw)) * (rec.len / 2)
		local middle = Vector2.new(rec.x, rec.z)
		return BarnWalls.blocksRun(barn, tier, middle - half, middle + half, rec.y)
	end
	local spot = { x = rec.x, z = rec.z, yaw = rec.yaw, sx = item.size.X, sz = item.size.Z }
	if BarnPen.inWall(barn, tier, spot, rec.y) then
		return true
	end
	local top = rec.y + item.size.Y - SLACK
	local upstairs = rec.y >= tier.groundHeight - 1
	if not upstairs and top <= tier.groundHeight then
		return false
	end
	-- It is as high as the loft: next to the building that is fine, in it or under it isn't.
	if BarnPen.inWall(barn, tier, spot, tier.groundHeight) then
		return true
	end
	local p = BarnPen.toBuilding(barn, tier, rec.x, rec.z)
	return BarnPen.within(levelOf(tier, tier.groundHeight), p, 0) and (not upstairs or top > roofOver(tier, p.X))
end

function BarnWalls.inside(barn: Barn, tier: Tier, p: Vector2): boolean
	return BarnPen.within(tier, BarnPen.toBuilding(barn, tier, p.X, p.Y), WALL - 2 * TOUCH)
end

function BarnWalls.nearestInside(barn: Barn, tier: Tier, p: Vector2): Vector2
	local at = BarnPen.toBuilding(barn, tier, p.X, p.Y)
	local best, least = at, math.huge
	local loop = BarnPen.corners(tier, WALL)
	for i, c in loop do
		local side = loop[i % #loop + 1] - c
		local q = c + side * math.clamp((at - c):Dot(side) / side:Dot(side), 0, 1)
		if (q - at).Magnitude < least then
			best, least = q, (q - at).Magnitude
		end
	end
	return BarnPen.fromBuilding(barn, tier, best)
end

-- Returns b itself when nothing is in the way.
function BarnWalls.stop(barn: Barn, tier: Tier, a: Vector2, b: Vector2): Vector2
	if not BarnWalls.blocksRun(barn, tier, a, b) then
		return b
	end
	local hit = a + (b - a) * inWalls(barn, tier, a, b)[1].from
	return if BarnWalls.inside(barn, tier, hit) then BarnWalls.nearestInside(barn, tier, hit) else BarnPen.nearest(barn, tier, hit)
end

return BarnWalls
