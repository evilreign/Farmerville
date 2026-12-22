--!strict
-- PenWalk: where an animal can walk on a plot without crossing a fence.
--
-- Pure logic on plot-local XZ (Vector2 x, z), no instances. Walls are
-- segments { a, b }: fence sections, plus the outlines of the barn and of
-- placed items. An animal is a circle of radius `side` (half its width) that
-- also needs `reach` (half its length) clear in front of where it stops.
--
--   PenWalk.open(walls, from, dir, want, side)  -- how far it can walk that way
--   PenWalk.clear(walls, from, to, side)        -- is the straight line open?
--   PenWalk.route(walls, from, to, side)        -- corners to walk, or nil

local PenWalk = {}

export type Wall = { a: Vector2, b: Vector2 }

local STEP = 0.5 -- studs between clearance checks along a line

local function cross(a: Vector2, b: Vector2): number
	return a.X * b.Y - a.Y * b.X
end

local function pointToSegment(p: Vector2, a: Vector2, b: Vector2): number
	local ab = b - a
	local len2 = ab:Dot(ab)
	local t = if len2 > 1e-9 then math.clamp((p - a):Dot(ab) / len2, 0, 1) else 0
	return (a + ab * t - p).Magnitude
end

-- Distance from a point to the nearest wall.
local function wallDistance(walls: { Wall }, p: Vector2): number
	local best = math.huge
	for _, w in walls do
		best = math.min(best, pointToSegment(p, w.a, w.b))
	end
	return best
end
PenWalk.wallDistance = wallDistance

-- Distance along the ray to the first wall it hits, or infinity.
local function firstHit(walls: { Wall }, from: Vector2, dir: Vector2): number
	local best = math.huge
	for _, w in walls do
		local s = w.b - w.a
		local denom = cross(dir, s)
		if math.abs(denom) > 1e-9 then
			local q = w.a - from
			local t = cross(q, s) / denom
			local u = cross(q, dir) / denom
			if t >= 0 and u >= -1e-6 and u <= 1 + 1e-6 then
				best = math.min(best, t)
			end
		end
	end
	return best
end
PenWalk.firstHit = firstHit

-- How far an animal at `from` can walk along `dir` (a unit vector), up to
-- `want` studs, keeping `side` studs from every wall. An animal that already
-- stands closer than that (someone built a fence next to it) may still walk
-- away from the wall, but never through it.
function PenWalk.open(walls: { Wall }, from: Vector2, dir: Vector2, want: number, side: number): number
	local limit = math.min(want, firstHit(walls, from, dir) - 0.05)
	local closest = wallDistance(walls, from)
	local travelled = 0
	while travelled < limit do
		local nextT = math.min(limit, travelled + STEP)
		local d = wallDistance(walls, from + dir * nextT)
		if d < side and d < closest - 1e-6 then
			break
		end
		closest = d
		travelled = nextT
	end
	return math.max(travelled, 0)
end

function PenWalk.clear(walls: { Wall }, from: Vector2, to: Vector2, side: number): boolean
	local d = to - from
	local length = d.Magnitude
	if length < 1e-3 then
		return true
	end
	if firstHit(walls, from, d / length) <= length then
		return false
	end
	-- Nothing is crossed, so the closest approach is at an end of one of the
	-- two segments.
	local tight = false
	for _, w in walls do
		if pointToSegment(to, w.a, w.b) < side or pointToSegment(w.a, from, to) < side or pointToSegment(w.b, from, to) < side then
			return PenWalk.open(walls, from, d / length, length, side) >= length - 0.06
		elseif pointToSegment(from, w.a, w.b) < side then
			tight = true
		end
	end
	return not tight or PenWalk.open(walls, from, d / length, length, side) >= length - 0.06
end

-- Corners to walk from `from` to `to` around the walls (A* on a grid, then
-- straightened), ending at `to`. Nil when there is no way through.
PenWalk.MAX_NODES = 700
local NEIGHBOURS = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 }, { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } }

function PenWalk.route(walls: { Wall }, from: Vector2, to: Vector2, side: number): { Vector2 }?
	if PenWalk.clear(walls, from, to, side) then
		return { to }
	end
	local cell = math.clamp((to - from).Magnitude / 12, 2, 6)
	local function key(i: number, j: number): string
		return i .. "," .. j
	end
	local function at(i: number, j: number): Vector2
		return from + Vector2.new(i * cell, j * cell)
	end
	type Node = { i: number, j: number, p: Vector2, g: number, f: number, parent: Node?, done: boolean }
	local start: Node = { i = 0, j = 0, p = from, g = 0, f = (to - from).Magnitude, parent = nil, done = false }
	local nodes: { [string]: Node } = { [key(0, 0)] = start }
	local openList: { Node } = { start }
	local expanded = 0
	while #openList > 0 and expanded < PenWalk.MAX_NODES do
		local bestIndex = 1
		for k = 2, #openList do
			if openList[k].f < openList[bestIndex].f then
				bestIndex = k
			end
		end
		local n = openList[bestIndex]
		openList[bestIndex] = openList[#openList]
		table.remove(openList)
		n.done = true
		expanded += 1
		if (to - n.p).Magnitude <= cell * 2 and PenWalk.clear(walls, n.p, to, side) then
			local chain: { Vector2 } = { to }
			local cur: Node? = n
			while cur do
				table.insert(chain, 1, cur.p)
				cur = cur.parent
			end
			-- Straighten: from each corner, go to the furthest one in sight.
			local out: { Vector2 } = {}
			local i = 1
			while i < #chain do
				local j = #chain
				while j > i + 1 and not PenWalk.clear(walls, chain[i], chain[j], side) do
					j -= 1
				end
				table.insert(out, chain[j])
				i = j
			end
			return out
		end
		for _, o in NEIGHBOURS do
			local i, j = n.i + o[1], n.j + o[2]
			local k = key(i, j)
			local seen = nodes[k]
			local p = at(i, j)
			local g = n.g + (p - n.p).Magnitude
			if not (seen and (seen.done or seen.g <= g)) and PenWalk.clear(walls, n.p, p, side) then
				local f = g + (to - p).Magnitude
				if seen then
					seen.g, seen.f, seen.parent = g, f, n
				else
					local node: Node = { i = i, j = j, p = p, g = g, f = f, parent = n, done = false }
					nodes[k] = node
					table.insert(openList, node)
				end
			end
		end
	end
	return nil
end

-- The four sides of a turned rectangle (yaw as in CFrame.Angles(0, yaw, 0)).
function PenWalk.rectangle(x: number, z: number, yaw: number, sx: number, sz: number): { Wall }
	local c, s = math.cos(yaw), math.sin(yaw)
	local function corner(lx: number, lz: number): Vector2
		return Vector2.new(x + lx * c + lz * s, z - lx * s + lz * c)
	end
	local hx, hz = sx / 2, sz / 2
	local p = { corner(-hx, -hz), corner(hx, -hz), corner(hx, hz), corner(-hx, hz) }
	return { { a = p[1], b = p[2] }, { a = p[2], b = p[3] }, { a = p[3], b = p[4] }, { a = p[4], b = p[1] } }
end

-- Is a point inside that rectangle?
function PenWalk.inRectangle(p: Vector2, x: number, z: number, yaw: number, sx: number, sz: number): boolean
	local dx, dz = p.X - x, p.Y - z
	local c, s = math.cos(yaw), math.sin(yaw)
	return math.abs(dx * c - dz * s) <= sx / 2 and math.abs(dx * s + dz * c) <= sz / 2
end

return PenWalk
