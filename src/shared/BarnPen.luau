--!strict
-- BarnPen: the inside of a barn as a place where animals live, like a pen.
--
-- Pure logic on plot-local XZ, no instances. `barn` is the saved { x, z, yaw }
-- and `tier` its entry in Progression.BARN_TIERS. The layout is the one
-- described at the top of Models/Barn.luau: the building stands at the left
-- end of the footprint and has 1-stud walls; from tier 9 the front door sits
-- at the back of a porch.
--
--   BarnPen.contains(barn, tier, x, z, up?) -> is that point inside the building? up: on the loft,
--                                      which goes over the porch
--   BarnPen.area(tier)                 -> square studs of space for animals, both floors
--   BarnPen.floorArea(tier)            -> square studs of space on one floor
--   BarnPen.building(barn, tier)       -> outline of the whole building
--   BarnPen.edges(barn, tier)          -> walls animals never cross, doorways included
--   BarnPen.upperContains(barn, tier, x, z) -> on the loft floor (not the stair strip)?
--   BarnPen.upperEdges(barn, tier, height?) -> walls round the loft floor; for an animal that is
--                                      higher than the side walls, round where the roof is high enough
--   BarnPen.roofRise(tier, x)          -> how far the roof is over the side walls, x studs from the middle
--   BarnPen.covers(barn, tier, x, z, up?) -> inside the building or in its walls (not on the porch)?
--   BarnPen.inWall(barn, tier, spot, y) -> does that rectangle on the ground run into one of its walls?
--                                      (BarnWalls says what may stand where)
--   BarnPen.outline(barn, tier)        -> the outside of its walls, in pieces, every doorway one of them
--   BarnPen.nearest(barn, tier, p)     -> the closest point on the outside of its walls
--   BarnPen.doors(barn, tier)          -> its ground-floor doorways
--   BarnPen.shell(barn, tier, open)    -> both sides of its walls, with ways through the `open` doors
--   BarnPen.leaves(barn, tier, open)   -> the leaves of those doors, standing open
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
BarnPen.WALL = WALL -- studs the walls are thick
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

-- Is a point (measured from the middle) inside the building, `inset` studs from
-- the outside of its walls? The loft goes over the porch, so with `up` that counts too.
local function within(tier: Tier, p: Vector2, inset: number, up: boolean?): boolean
	if math.abs(p.X) > tier.width / 2 - inset or math.abs(p.Y) > tier.depth / 2 - inset then
		return false
	end
	local halfWidth, depth = porch(tier)
	return up == true or depth == 0 or not (math.abs(p.X) <= halfWidth + inset and p.Y < -tier.depth / 2 + depth + inset)
end
BarnPen.within = within

function BarnPen.contains(barn: Barn, tier: Tier, x: number, z: number, up: boolean?): boolean
	return within(tier, BarnPen.toBuilding(barn, tier, x, z), WALL, up)
end

function BarnPen.covers(barn: Barn, tier: Tier, x: number, z: number, up: boolean?): boolean
	return within(tier, BarnPen.toBuilding(barn, tier, x, z), 0, up)
end

local TOUCH = 0.05 -- something standing right against a wall isn't in it

-- `spot` is { x, z, yaw, sx, sz } like BarnPen.building, and `y` its height above the
-- barn's ground. A doorway counts as wall: the gate swings through it. The loft goes
-- over the porch, so upstairs the walls are a plain rectangle.
function BarnPen.inWall(barn: Barn, tier: Tier, spot: { x: number, z: number, yaw: number, sx: number, sz: number }, y: number): boolean
	local W, D = tier.width / 2, tier.depth / 2
	local walls = { { -W, -D, -W + WALL, D }, { W - WALL, -D, W, D }, { -W, D - WALL, W, D } } -- x0, z0, x1, z1
	local halfWidth, depth = porch(tier)
	if depth == 0 or y >= tier.groundHeight - 1 then
		table.insert(walls, { -W, -D, W, -D + WALL })
	else
		for side = -1, 1, 2 do
			local near, far, thick = side * halfWidth, side * W, side * (halfWidth + WALL)
			table.insert(walls, { math.min(near, far), -D, math.max(near, far), -D + WALL })
			table.insert(walls, { math.min(near, thick), -D, math.max(near, thick), -D + depth + WALL })
		end
		table.insert(walls, { -halfWidth, -D + depth, halfWidth, -D + depth + WALL })
	end
	local p = BarnPen.toBuilding(barn, tier, spot.x, spot.z)
	local turned = spot.yaw - barn.yaw
	local c, s = math.cos(turned), math.sin(turned)
	local hx, hz = spot.sx / 2 - TOUCH, spot.sz / 2 - TOUCH
	for _, w in walls do
		local dx, dz = (w[1] + w[3]) / 2 - p.X, (w[2] + w[4]) / 2 - p.Y
		local wx, wz = (w[3] - w[1]) / 2, (w[4] - w[2]) / 2
		-- They overlap unless there is a gap between them along one of their four sides.
		if
			math.abs(dx) < wx + hx * math.abs(c) + hz * math.abs(s)
			and math.abs(dz) < wz + hx * math.abs(s) + hz * math.abs(c)
			and math.abs(dx * c - dz * s) < hx + wx * math.abs(c) + wz * math.abs(s)
			and math.abs(dx * s + dz * c) < hz + wx * math.abs(s) + wz * math.abs(c)
		then
			return true
		end
	end
	return false
end

-- The corners of the building, `inset` studs in from the outside of its walls.
local function corners(tier: Tier, inset: number): { Vector2 }
	local x, z = tier.width / 2 - inset, tier.depth / 2 - inset
	local out = { Vector2.new(-x, z), Vector2.new(-x, -z) }
	local halfWidth, depth = porch(tier)
	if depth > 0 then
		local px, pz = halfWidth + inset, -tier.depth / 2 + depth + inset
		for _, p in { Vector2.new(-px, -z), Vector2.new(-px, pz), Vector2.new(px, pz), Vector2.new(px, -z) } do
			table.insert(out, p)
		end
	end
	table.insert(out, Vector2.new(x, -z))
	table.insert(out, Vector2.new(x, z))
	return out
end
BarnPen.corners = corners

-- A ground-floor doorway. `centre` is on the outside of the wall, `out` points away
-- from the building, and `half` is half its width. `leaf` is how far an open gate
-- sticks out, on the sides of the doorway in `hinges` (along `along`).
export type Door = {
	name: string, -- the gate's attribute Door (Models/Barn.luau)
	centre: Vector2,
	out: Vector2,
	along: Vector2,
	half: number,
	height: number,
	leaf: number,
	hinges: { number },
}

-- Measured from the middle of the building. The same doorways as Models/Barn.luau cuts.
local function doorsOf(tier: Tier): { Door }
	local W, D, t = tier.width, tier.depth, tier.tier
	local _, depth = porch(tier)
	local front = math.clamp(math.floor(W * 0.34 + 0.5), 9, 16)
	local small = if t <= 5 then 6 elseif t <= 8 then 7 else 8
	local tall = if t <= 5 then 9 elseif t <= 8 then 10 else 11
	local east, south = Vector2.new(1, 0), Vector2.new(0, 1)
	local doors: { Door } = {
		{ name = "Front", centre = Vector2.new(0, -D / 2 + depth), out = -south, along = east, half = front / 2, height = tier.groundHeight - 3, leaf = front / 2, hinges = { -1, 1 } },
		{ name = "Back", centre = Vector2.new(0, D / 2), out = south, along = east, half = small / 2, height = tall, leaf = small, hinges = { 1 } },
		{ name = "Side1", centre = Vector2.new(W / 2, -D / 2 + D * 0.3), out = east, along = south, half = small / 2, height = tall, leaf = small, hinges = { 1 } },
	}
	if t >= 8 then
		table.insert(doors, { name = "Side2", centre = Vector2.new(W / 2, -D / 2 + D * 0.74), out = east, along = south, half = small / 2, height = tall, leaf = small, hinges = { 1 } })
	end
	return doors
end

function BarnPen.doors(barn: Barn, tier: Tier): { Door }
	local out: { Door } = {}
	for _, d in doorsOf(tier) do
		local door = table.clone(d)
		door.centre = BarnPen.fromBuilding(barn, tier, d.centre)
		door.out, door.along = turn(barn, d.out.X, d.out.Y), turn(barn, d.along.X, d.along.Y)
		table.insert(out, door)
	end
	return out
end

-- Walks round the building and hands over every straight piece of wall, and every
-- doorway in `doors` (narrowed by `trim` on both sides) as a piece of its own.
local function pieces(tier: Tier, inset: number, doors: { Door }, trim: number, piece: (a: Vector2, b: Vector2, door: Door?) -> ())
	local loop = corners(tier, inset)
	for i, a in loop do
		local b = loop[i % #loop + 1]
		local length = (b - a).Magnitude
		local dir = (b - a) / length
		local here: { { from: number, to: number, door: Door } } = {}
		for _, door in doors do
			local rel = door.centre - door.out * inset - a
			local at, half = rel:Dot(dir), door.half - trim
			if math.abs(rel:Dot(door.out)) < 0.01 and math.abs(dir:Dot(door.out)) < 0.01 and at > 0 and at < length then
				table.insert(here, { from = at - half, to = at + half, door = door })
			end
		end
		table.sort(here, function(p: any, q: any)
			return p.from < q.from
		end)
		local done = 0
		for _, h in here do
			piece(a + dir * done, a + dir * h.from, nil)
			piece(a + dir * h.from, a + dir * h.to, h.door)
			done = h.to
		end
		piece(a + dir * done, b, nil)
	end
end

function BarnPen.outline(barn: Barn, tier: Tier): { { a: Vector2, b: Vector2, door: string? } }
	local out = {}
	pieces(tier, 0, doorsOf(tier), 0, function(a, b, door)
		table.insert(out, { a = BarnPen.fromBuilding(barn, tier, a), b = BarnPen.fromBuilding(barn, tier, b), door = if door then door.name else nil })
	end)
	return out
end

function BarnPen.nearest(barn: Barn, tier: Tier, p: Vector2): Vector2
	local best, least = p, math.huge
	for _, w in BarnPen.outline(barn, tier) do
		local ab = w.b - w.a
		local q = w.a + ab * math.clamp((p - w.a):Dot(ab) / ab:Dot(ab), 0, 1)
		local d = (q - p).Magnitude
		if d < least then
			best, least = q, d
		end
	end
	return best
end

BarnPen.JAMB = 0.45 -- of a doorway's width, taken up by the gate's posts on each side

-- `open` holds names of doors: { Front = true }.
function BarnPen.shell(barn: Barn, tier: Tier, open: { [string]: any }): { PenWalk.Wall }
	local walls: { PenWalk.Wall } = {}
	local function wall(a: Vector2, b: Vector2)
		table.insert(walls, { a = BarnPen.fromBuilding(barn, tier, a), b = BarnPen.fromBuilding(barn, tier, b) })
	end
	local doors: { Door } = {}
	for _, d in doorsOf(tier) do
		if open[d.name] then
			table.insert(doors, d)
			for side = -1, 1, 2 do
				-- Through the wall, and on along the leaf where one stands open.
				local jamb = d.centre + d.along * side * (d.half - BarnPen.JAMB)
				wall(jamb - d.out * WALL, jamb + d.out * (if table.find(d.hinges, side) then d.leaf else 0))
			end
		end
	end
	for _, inset in { 0, WALL } do
		pieces(tier, inset, doors, BarnPen.JAMB, function(a, b, door)
			if not door then
				wall(a, b)
			end
		end)
	end
	return walls
end

-- The leaves of the `open` doors, which stand out from the wall whoever fits through.
function BarnPen.leaves(barn: Barn, tier: Tier, open: { [string]: any }): { PenWalk.Wall }
	local walls: { PenWalk.Wall } = {}
	for _, d in doorsOf(tier) do
		for _, side in (if open[d.name] then d.hinges else {}) do
			local jamb = d.centre + d.along * side * (d.half - BarnPen.JAMB)
			table.insert(walls, {
				a = BarnPen.fromBuilding(barn, tier, jamb),
				b = BarnPen.fromBuilding(barn, tier, jamb + d.out * d.leaf),
			})
		end
	end
	return walls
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
-- stair 4.6 studs wide up to tier 5 and 5.6 after). It goes over the porch.
function BarnPen.roofRise(tier: Tier, x: number): number
	-- The profile in Models/Barn.luau.
	local W = tier.width
	local u = math.max(W / 2 - math.abs(x), 0)
	if tier.tier < 6 then
		return u * 0.84
	elseif u < W * 0.15 then
		return u * 2
	end
	return W * 0.3 + (u - W * 0.15) * 3 / 7
end

local ROOF_CLEAR = 1 -- studs between an animal's head and the roof
local RIDGE = 1.2 -- and this much more under the ridge, for its beam and the cupolas

-- How far from the side walls the roof is high enough for an animal: 0 up to about the
-- height of the walls, and nil when it doesn't fit under the ridge either.
local function roofInset(tier: Tier, height: number): number?
	local W, rise = tier.width, height + ROOF_CLEAR - tier.upperHeight
	if rise <= 0 then
		return 0
	elseif rise > BarnPen.roofRise(tier, 0) - RIDGE then
		return nil
	elseif tier.tier < 6 then
		return rise / 0.84
	elseif rise < W * 0.3 then
		return rise / 2
	end
	return W * 0.15 + (rise - W * 0.3) * 7 / 3
end

-- Is there any place on the loft where an animal can stand that is this high and wide?
function BarnPen.fitsUpper(tier: Tier, height: number, wide: number): boolean
	local inset = roofInset(tier, height)
	return inset ~= nil and tier.width - inset * 2 >= wide
end

function BarnPen.upperRect(barn: Barn, tier: Tier, height: number?): { x: number, z: number, yaw: number, sx: number, sz: number }
	local stair = if tier.tier <= 5 then 4.6 else 5.6
	local inset = if height then roofInset(tier, height) or tier.width / 2 - 0.1 else 0
	local x0 = -tier.width / 2 + math.max(WALL + stair + STAIR_CLEAR, inset)
	local x1 = tier.width / 2 - math.max(WALL, inset)
	local c = BarnPen.fromBuilding(barn, tier, Vector2.new((x0 + x1) / 2, 0))
	return { x = c.X, z = c.Y, yaw = barn.yaw, sx = x1 - x0, sz = tier.depth - WALL * 2 }
end

function BarnPen.upperContains(barn: Barn, tier: Tier, x: number, z: number): boolean
	local r = BarnPen.upperRect(barn, tier)
	return PenWalk.inRectangle(Vector2.new(x, z), r.x, r.z, r.yaw, r.sx, r.sz) and BarnPen.contains(barn, tier, x, z, true)
end

function BarnPen.upperEdges(barn: Barn, tier: Tier, height: number?): { PenWalk.Wall }
	local r = BarnPen.upperRect(barn, tier, height)
	return PenWalk.rectangle(r.x, r.z, r.yaw, r.sx, r.sz)
end

return BarnPen
