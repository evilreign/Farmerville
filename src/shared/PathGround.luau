--!strict
-- Where the paths of a farm are, for the animals that keep off them. Pure logic, no instances.
--
--   PathGround.new(faces)            from the shapes that are drawn (PathShape), so with their round corners
--   PathGround.of(covers)            from a function (x, z) -> boolean, for the world's own paths (Trails)
--   PathGround.near(ground, p, radius)            is there any path about that close? Very quick
--   PathGround.on(ground, p, heading, body)       does an animal there stand on one?
--   PathGround.leg(ground, p, heading, want, most, body, cross)   how far to walk that way, see there
--
-- Whether a spot is on a path is only worked out when someone asks, once for each spot.

local PathFaces = require(script.Parent.PathFaces)

local PathGround = {}

export type Ground = { cells: { [number]: { PathFaces.Face } }, spots: { [number]: boolean }, covers: ((x: number, z: number) -> boolean)? }
export type Body = { side: number, spine: number } -- half its width, and how much further nose and tail reach

local CELL = 8 -- studs along a side of the squares in which faces are looked up
local STEP = 0.5 -- studs between two spots
local WIDE = 4096 -- more than there are cells or spots along a farm

local function key(x: number, z: number): number
	return (x + WIDE / 2) * WIDE + z + WIDE / 2
end

function PathGround.new(faces: { PathFaces.Face }): Ground
	local cells: { [number]: { PathFaces.Face } } = {}
	for _, face in faces do
		local lowX, highX, lowZ, highZ = math.huge, -math.huge, math.huge, -math.huge
		for _, q in face do
			lowX, highX = math.min(lowX, q.x), math.max(highX, q.x)
			lowZ, highZ = math.min(lowZ, q.z), math.max(highZ, q.z)
		end
		if #face >= 3 then
			for x = math.floor(lowX / CELL), math.floor(highX / CELL) do
				for z = math.floor(lowZ / CELL), math.floor(highZ / CELL) do
					local k = key(x, z)
					local list = cells[k] or {}
					cells[k] = list
					table.insert(list, face)
				end
			end
		end
	end
	return { cells = cells, spots = {} }
end

function PathGround.of(covers: (x: number, z: number) -> boolean): Ground
	return { cells = {}, spots = {}, covers = covers }
end

function PathGround.near(ground: Ground, p: Vector2, radius: number): boolean
	if next(ground.cells) == nil then
		return false
	end
	for x = math.floor((p.X - radius) / CELL), math.floor((p.X + radius) / CELL) do
		for z = math.floor((p.Y - radius) / CELL), math.floor((p.Y + radius) / CELL) do
			if ground.cells[key(x, z)] then
				return true
			end
		end
	end
	return false
end

local function covered(ground: Ground, x: number, z: number): boolean
	if ground.covers then
		return ground.covers(x, z)
	end
	local sx, sz = math.round(x / STEP), math.round(z / STEP)
	local k = key(sx, sz)
	local known = ground.spots[k]
	if known == nil then
		known = false
		local q = { x = sx * STEP, z = sz * STEP }
		for _, face in ground.cells[key(math.floor(q.x / CELL), math.floor(q.z / CELL))] or {} do
			if PathFaces.holds(face, q) then
				known = true
				break
			end
		end
		ground.spots[k] = known
	end
	return known
end

-- Is there a path across the way at (x, z), under its middle or its legs?
local function across(ground: Ground, x: number, z: number, dx: number, dz: number, side: number): boolean
	return covered(ground, x, z) or covered(ground, x - dz * side, z + dx * side) or covered(ground, x + dz * side, z - dx * side)
end

function PathGround.on(ground: Ground, p: Vector2, heading: number, body: Body): boolean
	local dx, dz = math.cos(heading), math.sin(heading)
	local n = math.ceil(body.spine / STEP)
	for i = -n, n do
		if across(ground, p.X + dx * i * STEP, p.Y + dz * i * STEP, dx, dz, body.side) then
			return true
		end
	end
	return false
end

-- How far to go in a direction so that it doesn't stop on a path: `want` studs, or on to the
-- far side of the path there, but never more than `most`. Without a far side it stops before that
-- path. Unless it may `cross`, it stops before the first path it gets to; one it already stands on
-- it leaves in any case. Nil if there is nowhere to stop. Second: whether a path cut it short.
-- Third: whether it walks over any.
function PathGround.leg(ground: Ground, p: Vector2, heading: number, want: number, most: number, body: Body, cross: boolean): (number?, boolean, boolean)
	local dx, dz = math.cos(heading), math.sin(heading)
	local reach = math.ceil(body.spine / STEP)
	-- The last step at which there was a path under any of it: every spot counts from when its nose
	-- gets there until its tail has left.
	local last = -math.huge
	for i = -reach, reach - 1 do
		if across(ground, p.X + dx * i * STEP, p.Y + dz * i * STEP, dx, dz, body.side) then
			last = i
		end
	end
	local best: number? = nil
	local crossed, pending = false, last > -math.huge
	local steps = math.floor(most / STEP + 1e-6)
	for i = 0, steps do
		local nose = i + reach
		if across(ground, p.X + dx * nose * STEP, p.Y + dz * nose * STEP, dx, dz, body.side) then
			last = nose
		end
		if last < i - reach then
			best = i * STEP
			crossed = crossed or pending
			pending = false
			if i * STEP >= want - STEP then
				return math.max(i * STEP, math.min(want, most)), false, crossed
			end
		else
			pending = true
			if best and not cross then
				return best, true, crossed
			end
		end
	end
	return best, true, crossed
end

return PathGround
