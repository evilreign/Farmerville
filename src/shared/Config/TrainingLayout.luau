--!strict
-- Where the training grounds are in the farm world: a strength yard with three
-- mechanical bulls east of the market and an oval race track west of it, both in
-- gaps between farm paths.
--
-- WorldLayout reads this so terrain, trees and houses keep clear, so this file
-- must not require WorldLayout.

local TrainingLayout = {}

-- A frame `distance` studs from the market centre at `degrees` (seen from the
-- centre, x = sin, z = cos) that looks at the market (-Z towards the market,
-- +Z away from it).
local function frame(degrees: number, distance: number): CFrame
	local a = math.rad(degrees)
	return CFrame.lookAt(Vector3.new(math.sin(a), 0, math.cos(a)) * distance, Vector3.zero)
end

-- Both training grounds sit close round the market (owner's request), each
-- in a gap between two farm paths: the bull yard just outside the lane on the
-- east side (where the upgrade stall stood), the rooster track on the west
-- side, as close in as its oval fits between the paths.
TrainingLayout.YARD_CFRAME = frame(113, 100)
TrainingLayout.YARD_RADIUS = 27 -- holds the ring's fence
TrainingLayout.TRACK_CFRAME = frame(294, 176)
TrainingLayout.TRACK_RADIUS = 78 -- circle that holds the whole track
-- Circles (local x, local z, radius in the track frame) that hug the oval and
-- the strip on the market side; trees and props keep off these.
TrainingLayout.TRACK_CIRCLES = { { -35, 0, 44 }, { 0, 0, 44 }, { 35, 0, 44 }, { -24, -44, 18 }, { 24, -44, 18 } }

-------------------------------------------------------------------------------
-- Strength yard
-------------------------------------------------------------------------------
TrainingLayout.STRENGTH_ARCH = TrainingLayout.YARD_CFRAME * CFrame.new(0, 0, -21)

export type Bull = { pad: CFrame, console: CFrame, signUp: CFrame }
-- pad: the middle of the mat, facing the way the bull does (towards the arch).
-- console: its control box, front towards whoever walks up. signUp: where they stand.
TrainingLayout.BULLS = {} :: { Bull }
for i, spot in { Vector3.new(-14.5, 0, 6), Vector3.new(0, 0, 13), Vector3.new(14.5, 0, 6) } do
	local pad = TrainingLayout.YARD_CFRAME * CFrame.new(spot) * CFrame.Angles(0, math.rad((i - 2) * 18), 0)
	local console = pad * CFrame.new(-5, 0, -6.6)
	TrainingLayout.BULLS[i] = { pad = pad, console = console, signUp = console * CFrame.new(0, 0, -2.5) }
end

-------------------------------------------------------------------------------
-- The ring round the bulls (World/BullRing.luau, assets/blender/bull_ring.py).
-- A round fence with a flat front, where the arch is the only way in. The bulls,
-- their riders and the ride camera all stay inside it. The preview of
-- bull_ring.py reads the plain numbers here and repeats the sums of ring().
-------------------------------------------------------------------------------
TrainingLayout.RING_RADIUS = 25.4
TrainingLayout.RING_FRONT = -21 -- z of the flat front, in line with the arch
TrainingLayout.RING_ARCH_HALF = 7.9 -- from the middle of the arch to where a wing starts, inside its post
TrainingLayout.RING_RAILS = 7 -- lengths of fence on each side
TrainingLayout.CHUTES_WIDTH = 16 -- between its corner posts
TrainingLayout.CHUTES_Z = 28.74 -- z of the middle of the chutes' footprint
TrainingLayout.STAND_ANGLE = 118 -- degrees round from the arch, on both sides
TrainingLayout.STAND_DISTANCE = 29.8

export type RingPiece = { model: string, cframe: CFrame }
-- Every piece of the ring. Each frame is the middle of the piece's footprint, and
-- looks at the bulls (a length of fence looks the same from both sides).
function TrainingLayout.ring(): { RingPiece }
	local out: { RingPiece } = {}
	local function put(model: string, frameInYard: CFrame)
		table.insert(out, { model = model, cframe = TrainingLayout.YARD_CFRAME * frameInYard })
	end
	local r, front = TrainingLayout.RING_RADIUS, TrainingLayout.RING_FRONT
	local corner = math.sqrt(r * r - front * front)
	-- Angles from the front, where the arch is.
	local from = math.atan2(corner, -front)
	local to = math.pi - math.asin(TrainingLayout.CHUTES_WIDTH / 2 / r)
	local count = TrainingLayout.RING_RAILS
	for _, side in { 1, -1 } do
		put("Wing", CFrame.new(side * (TrainingLayout.RING_ARCH_HALF + corner) / 2, 0, front))
		local function at(i: number): Vector3
			local a = from + (to - from) * i / count
			return Vector3.new(math.sin(a) * r * side, 0, -math.cos(a) * r)
		end
		for i = 0, count - 1 do
			-- A length of fence has its own post at its +X end (seen in the game); that
			-- goes nearest the arch, and the last one ends in the chutes' corner post.
			local p, q = at(i), at(i + 1)
			local d = (p - q).Unit
			put(if i % 2 == 0 then "Rail" else "Banner", CFrame.new((p + q) / 2) * CFrame.Angles(0, math.atan2(-d.Z, d.X), 0))
		end
		local a = math.rad(TrainingLayout.STAND_ANGLE) * side
		put("Stand", CFrame.new(Vector3.new(math.sin(a), 0, -math.cos(a)) * TrainingLayout.STAND_DISTANCE) * CFrame.Angles(0, math.pi - a, 0))
	end
	put("Chutes", CFrame.new(0, 0, TrainingLayout.CHUTES_Z))
	return out
end

-- Circles (local x, local z, radius in the yard frame) that hold what stands
-- outside the fence; trees and props keep off these too.
TrainingLayout.RING_CIRCLES = { { 0, TrainingLayout.CHUTES_Z, 10 } }
for _, side in { 1, -1 } do
	local a = math.rad(TrainingLayout.STAND_ANGLE) * side
	table.insert(TrainingLayout.RING_CIRCLES, { math.sin(a) * TrainingLayout.STAND_DISTANCE, -math.cos(a) * TrainingLayout.STAND_DISTANCE, 8 })
end

-------------------------------------------------------------------------------
-- Race track: two straights and two half circles. Distances along it are
-- measured on the middle line from the start, which is halfway along the
-- straight nearest the market.
-------------------------------------------------------------------------------
TrainingLayout.STRAIGHT = 70
TrainingLayout.TURN_RADIUS = 26 -- of the middle line
TrainingLayout.LANE_WIDTH = 5
TrainingLayout.TRACK_WIDTH = 19 -- three lanes, and a strip on the inside for the rooster
TrainingLayout.ROOSTER_OFFSET = -7.9 -- from the middle line, negative = inside
TrainingLayout.RAIL_OFFSET = 10.5
TrainingLayout.VERGE = 8 -- strip of an upgraded course's own ground outside the fence
TrainingLayout.TRACK_LENGTH = 2 * TrainingLayout.STRAIGHT + 2 * math.pi * TrainingLayout.TURN_RADIUS

local HALF = TrainingLayout.STRAIGHT / 2
local R = TrainingLayout.TURN_RADIUS
local TURN = math.pi * R

-- The point `s` studs along the track and `offset` studs to the outside of its
-- middle line, looking the way you run.
function TrainingLayout.trackAt(s: number, offset: number?): CFrame
	local o = offset or 0
	local d = s % TrainingLayout.TRACK_LENGTH
	local x, z, dx, dz -- in the track's frame; near side is -Z, runners go towards +X there
	if d < HALF then
		x, z, dx, dz = d, -R - o, 1, 0
	elseif d < HALF + TURN then
		local a = (d - HALF) / R
		x, z = HALF + math.sin(a) * (R + o), -math.cos(a) * (R + o)
		dx, dz = math.cos(a), math.sin(a)
	elseif d < HALF * 3 + TURN then
		x, z, dx, dz = HALF - (d - HALF - TURN), R + o, -1, 0
	elseif d < HALF * 3 + TURN * 2 then
		local a = (d - HALF * 3 - TURN) / R
		x, z = -HALF - math.sin(a) * (R + o), math.cos(a) * (R + o)
		dx, dz = -math.cos(a), -math.sin(a)
	else
		x, z, dx, dz = d - TrainingLayout.TRACK_LENGTH, -R - o, 1, 0
	end
	local at = Vector3.new(x, 0, z)
	return TrainingLayout.TRACK_CFRAME * CFrame.lookAt(at, at + Vector3.new(dx, 0, dz))
end

-- The other way round: how far along the track (x, z) in the world is, 0 to TRACK_LENGTH.
function TrainingLayout.trackDistance(x: number, z: number): number
	local p = TrainingLayout.TRACK_CFRAME:PointToObjectSpace(Vector3.new(x, 0, z))
	local d
	if p.X > HALF then
		d = HALF + math.atan2(p.X - HALF, -p.Z) * R
	elseif p.X < -HALF then
		d = HALF * 3 + TURN + math.atan2(-HALF - p.X, p.Z) * R
	elseif p.Z < 0 then
		d = p.X
	else
		d = HALF * 2 + TURN - p.X
	end
	return d % TrainingLayout.TRACK_LENGTH
end

-- Studs from the middle line to (x, z) in the world, negative on the inside.
function TrainingLayout.trackOffset(x: number, z: number): number
	local p = TrainingLayout.TRACK_CFRAME:PointToObjectSpace(Vector3.new(x, 0, z))
	local along = math.max(math.abs(p.X) - HALF, 0)
	return math.sqrt(along * along + p.Z * p.Z) - R
end

-- Lane 1 is the inside one. Fractions are part way between lanes.
function TrainingLayout.laneOffset(lane: number): number
	return (lane - 2) * TrainingLayout.LANE_WIDTH + 1
end

-- Where each length of fence goes: both sides of the track, with a gap in the
-- outside one to walk in by. A fence model runs along its X axis.
TrainingLayout.RAIL_LENGTH = 8
function TrainingLayout.rails(): { CFrame }
	local out = {}
	for _, offset in { TrainingLayout.RAIL_OFFSET, -TrainingLayout.RAIL_OFFSET } do
		local radius = R + offset
		local around = 2 * TrainingLayout.STRAIGHT + 2 * math.pi * radius
		local count = math.floor(around / TrainingLayout.RAIL_LENGTH + 0.5)
		for i = 0, count - 1 do
			-- Turns are longer on the outside: step evenly along the fence itself.
			local d = (i + 0.5) * around / count
			local turn = math.pi * radius
			local s: number
			if d < HALF then
				s = d
			elseif d < HALF + turn then
				s = HALF + (d - HALF) / radius * R
			elseif d < HALF * 3 + turn then
				s = d - turn + TURN
			elseif d < HALF * 3 + turn * 2 then
				s = HALF * 3 + TURN + (d - HALF * 3 - turn) / radius * R
			else
				s = d - around + TrainingLayout.TRACK_LENGTH
			end
			local back = TrainingLayout.TRACK_LENGTH - s
			if offset < 0 or back <= 4 or back >= 24 then
				table.insert(out, TrainingLayout.trackAt(s, offset) * CFrame.Angles(0, math.pi / 2, 0))
			end
		end
	end
	return out
end

-- How far along the track you are when you have gone `turn` (0 to 1) of the way
-- round its middle, by angle from the start.
function TrainingLayout.distanceAtTurn(turn: number): number
	local angle = turn % 1 * 2 * math.pi
	local dx, dz = math.sin(angle), -math.cos(angle)
	if math.abs(dx) * R <= math.abs(dz) * HALF then
		local x = dx * R / math.abs(dz)
		return if dz < 0 then x % TrainingLayout.TRACK_LENGTH else HALF * 2 + TURN - x
	end
	local side = math.sign(dx)
	local along = HALF * math.abs(dx)
	local reach = along + math.sqrt(along * along - HALF * HALF + R * R)
	local a = math.atan2(math.abs(dx) * reach - HALF, -dz * side * reach)
	return (if side > 0 then HALF else HALF * 3 + TURN) + a * R
end

-- Where a racer signs up: on the grass outside the start, on the market's side.
TrainingLayout.RACE_SIGN_UP = TrainingLayout.TRACK_CFRAME * CFrame.new(-13, 0, -R - 17)
TrainingLayout.COOP = TrainingLayout.TRACK_CFRAME * CFrame.new(-19, 0, -R - 18)
-- Where the rooster you will race struts about, beside its coop.
TrainingLayout.BIRD_SPOT = TrainingLayout.TRACK_CFRAME * CFrame.new(-6, 0, -R - 15)

-------------------------------------------------------------------------------
-- The western arena round the track (World/ChickenArena.luau, assets/blender/chicken_arena.py):
-- covered stands along the back and round the far half of both bends, a fence round the
-- rest, and a gate in front of the coop. It stays outside the ground of the upgraded
-- courses (RAIL_OFFSET + VERGE). chicken_arena.py reads the plain numbers here and
-- repeats the sums of arena().
-------------------------------------------------------------------------------
TrainingLayout.ARENA_OFFSET = 21 -- front of the stands and the fence, from the middle of the track
TrainingLayout.ARENA_BAY = 10 -- width of a bay on the straight
TrainingLayout.ARENA_BENDS = 6 -- bays in each bend
TrainingLayout.ARENA_RAILS = 8 -- lengths of fence in each bend
TrainingLayout.ARENA_GATE_X = -9.6 -- middle of the gate, in the track's frame
TrainingLayout.ARENA_GATE_Z = -56.3
TrainingLayout.ARENA_TOWER = 17.6 -- from there to the middle of a tower
-- From a model's own origin to the middle of its box, which Assets.spawn puts on the spot: x, z.
-- chicken_arena.py prints them (x the other way round).
TrainingLayout.ARENA_SHIFT = {
	Gate = Vector2.zero,
	Tower = Vector2.zero,
	Box = Vector2.new(0, 3.45),
	Stand = Vector2.new(0, 3.57),
	Bend = Vector2.new(0, 3.57),
	Frame = Vector2.new(0, 3.75),
	End = Vector2.new(0, 3.75),
	Fence = Vector2.new(0.164, 0),
}
TrainingLayout.ARENA_BOX_UP = 11.2 -- the judges' box starts this high

export type ArenaPiece = { model: string, cframe: CFrame }
-- Every piece, by its own origin, looking at the track. The gate and the fence look the same from both sides.
function TrainingLayout.arena(): { ArenaPiece }
	local out: { ArenaPiece } = {}
	local function put(model: string, at: Vector3, look: Vector3)
		table.insert(out, { model = model, cframe = TrainingLayout.TRACK_CFRAME * CFrame.lookAt(at, at + look) })
	end
	local r = R + TrainingLayout.ARENA_OFFSET
	-- The point where the stands' front is at this angle round a bend, 0 = the market's side.
	local function bend(side: number, a: number, radius: number): (Vector3, Vector3)
		local dir = Vector3.new(math.sin(a) * side, 0, -math.cos(a))
		return Vector3.new(side * HALF, 0, 0) + dir * radius, -dir
	end

	local bends, rails = TrainingLayout.ARENA_BENDS, TrainingLayout.ARENA_RAILS
	local step = math.pi / 2 / bends
	for _, side in { 1, -1 } do
		for i = 0, bends do
			put(if i == 0 then "End" else "Frame", bend(side, math.pi / 2 + step * i, r))
			if i < bends then
				put("Bend", bend(side, math.pi / 2 + step * (i + 0.5), r * math.cos(step / 2)))
			end
		end
	end
	local inwards = Vector3.new(0, 0, -1)
	local bays = math.floor(TrainingLayout.STRAIGHT / TrainingLayout.ARENA_BAY + 0.5)
	for i = 1, bays do
		put("Stand", Vector3.new(-HALF + (i - 0.5) * TrainingLayout.ARENA_BAY, 0, r), inwards)
		if i < bays then
			put("Frame", Vector3.new(-HALF + i * TrainingLayout.ARENA_BAY, 0, r), inwards)
		end
	end
	put("Box", Vector3.new(0, 0, r), inwards)

	-- A length of fence from p to q, with its own post at p. In the game that is its +X end.
	local function fence(p: Vector3, q: Vector3)
		local d = (p - q).Unit
		put("Fence", (p + q) / 2, Vector3.new(d.Z, 0, -d.X))
	end
	local gate = Vector3.new(TrainingLayout.ARENA_GATE_X, 0, TrainingLayout.ARENA_GATE_Z)
	local length = 2 * r * math.sin(math.pi / 4 / rails)
	for _, side in { 1, -1 } do
		for i = 0, rails - 1 do
			fence((bend(side, math.pi / 2 * i / rails, r)), (bend(side, math.pi / 2 * (i + 1) / rails, r)))
		end
		-- From the corner to the tower; the last length ends inside it.
		local corner = bend(side, 0, r)
		local tower = gate + Vector3.new(side * TrainingLayout.ARENA_TOWER, 0, 0)
		local way = tower - corner
		for i = 1, math.floor((way.Magnitude - 2) / length + 0.5) do
			fence(corner + way.Unit * length * i, corner + way.Unit * length * (i - 1))
		end
		put("Tower", tower, Vector3.new(0, 0, -side)) -- the flags fly away from the gate
	end
	put("Gate", gate, Vector3.new(0, 0, 1))
	return out
end

-- The dirt path from the market lane through the gate to the gap in the track's fence, and how
-- far it is from its middle. World/Training paints it, World/ChickenArena keeps it clear.
TrainingLayout.ARENA_PATH_FROM = -112 -- z in the track's frame: a little into the lane, which stays paved
TrainingLayout.ARENA_PATH_TO = -38
TrainingLayout.ARENA_PATH_HALF = 6

function TrainingLayout.arenaPathOffset(x: number, z: number): number
	local p = TrainingLayout.TRACK_CFRAME:PointToObjectSpace(Vector3.new(x, 0, z))
	if p.Z < TrainingLayout.ARENA_PATH_FROM or p.Z > TrainingLayout.ARENA_PATH_TO then
		return math.huge
	end
	return math.abs(p.X - TrainingLayout.ARENA_GATE_X)
end

function TrainingLayout.onArenaPath(x: number, z: number): boolean
	return TrainingLayout.arenaPathOffset(x, z) < TrainingLayout.ARENA_PATH_HALF
end

-- Inside the arena, or so close to it that tall grass would stick through or hide it.
function TrainingLayout.nearArena(x: number, z: number): boolean
	if TrainingLayout.trackOffset(x, z) < TrainingLayout.ARENA_OFFSET + 14 or TrainingLayout.arenaPathOffset(x, z) < TrainingLayout.ARENA_PATH_HALF + 8 then
		return true
	end
	local p = TrainingLayout.TRACK_CFRAME:PointToObjectSpace(Vector3.new(x, 0, z))
	return math.abs(p.X - TrainingLayout.ARENA_GATE_X) < TrainingLayout.ARENA_TOWER + 12 and math.abs(p.Z - TrainingLayout.ARENA_GATE_Z) < 16
end

-- The middle line as a closed polyline, so the terrain paints it like a path.
TrainingLayout.TRACK_POINTS = {} :: { Vector2 }
for i = 0, 96 do
	local p = TrainingLayout.trackAt(i / 96 * TrainingLayout.TRACK_LENGTH).Position
	table.insert(TrainingLayout.TRACK_POINTS, Vector2.new(p.X, p.Z))
end

return TrainingLayout
