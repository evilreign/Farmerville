--!strict
-- PenWalk: where an animal can walk without crossing a fence or anything else.
--
-- Pure logic on XZ (Vector2 x, z; plot-local or world), no instances. Walls
-- are segments { a, b }: fence sections, plus the outlines of the barn, of
-- placed items and of things in the world (AnimalNav). An animal is a circle of radius `side` (half its width) that
-- also needs `reach` (half its length) clear in front of where it stops.
--
--   PenWalk.open(walls, from, dir, want, side)  -- how far it can walk that way
--   PenWalk.clear(walls, from, to, side)        -- is the straight line open?
--   PenWalk.leg(walls, from, options)           -- a random next walk that fits its body
--   PenWalk.route(walls, from, to, side)        -- corners to walk, or nil
--   PenWalk.tightRoute(walls, ...)              -- the same where there is little room to turn

local PenWalk = {}

export type Wall = { a: Vector2, b: Vector2 }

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

-- Distance from `from` along `dir` until a circle of radius `side` touches
-- one wall. If it is already closer than that (someone built next to the
-- animal), it may still move away from the wall, but not towards it.
local function untilWall(w: Wall, from: Vector2, dir: Vector2, side: number): number
	local ab = w.b - w.a
	local length = ab.Magnitude
	local t = if length > 1e-6 then math.clamp((from - w.a):Dot(ab) / (length * length), 0, 1) else 0
	local away = from - (w.a + ab * t)
	local d = away.Magnitude
	if d <= side then
		return if d > 1e-6 and dir:Dot(away) >= -1e-4 * d then math.huge else 0
	end
	-- Outside: the wall's rounded outline is two circles and two sides.
	local best = math.huge
	for _, c in { w.a, w.b } do
		local m = from - c
		local b = m:Dot(dir)
		local disc = b * b - (m:Dot(m) - side * side)
		if disc >= 0 then
			local hit = -b - math.sqrt(disc)
			if hit >= 0 then
				best = math.min(best, hit)
			end
		end
	end
	if length > 1e-6 then
		local u = ab / length
		local normal = Vector2.new(-u.Y, u.X)
		local height, slope = (from - w.a):Dot(normal), dir:Dot(normal)
		if math.abs(slope) > 1e-9 then
			local hit = ((if height > 0 then side else -side) - height) / slope
			local along = (from + dir * hit - w.a):Dot(u)
			if hit >= 0 and along >= 0 and along <= length then
				best = math.min(best, hit)
			end
		end
	end
	return best
end

-- How far an animal at `from` can walk along `dir` (a unit vector), up to
-- `want` studs, keeping `side` studs from every wall.
function PenWalk.open(walls: { Wall }, from: Vector2, dir: Vector2, want: number, side: number): number
	local best = want
	for _, w in walls do
		best = math.min(best, untilWall(w, from, dir, side) - 0.01)
		if best <= 0 then
			return 0
		end
	end
	return best
end

function PenWalk.clear(walls: { Wall }, from: Vector2, to: Vector2, side: number): boolean
	local d = to - from
	local length = d.Magnitude
	return length < 1e-3 or PenWalk.open(walls, from, d / length, length, side) >= length - 0.06
end

-- Distance from an animal's spine (a line `spine` studs to the front and back
-- of `p`) to the nearest wall; 0 when it lies across one.
function PenWalk.bodyDistance(walls: { Wall }, p: Vector2, heading: number, spine: number): number
	local half = Vector2.new(math.cos(heading), math.sin(heading)) * spine
	local nose, tail = p + half, p - half
	local best = math.huge
	for _, w in walls do
		local d1, d2 = cross(w.b - w.a, nose - w.a), cross(w.b - w.a, tail - w.a)
		local d3, d4 = cross(nose - tail, w.a - tail), cross(nose - tail, w.b - tail)
		if d1 * d2 < 0 and d3 * d4 < 0 then
			return 0
		end
		best = math.min(
			best,
			pointToSegment(nose, w.a, w.b),
			pointToSegment(tail, w.a, w.b),
			pointToSegment(w.a, tail, nose),
			pointToSegment(w.b, tail, nose)
		)
	end
	return best
end

-- Animals swing round while they set off, covering this share of the turn
-- that is left every second (exponential; AnimalAnimator does the turning).
PenWalk.TURN_RATE = 5

-- The same for an animal of this size. A giant's nose would sweep across half
-- the meadow at the rate of a small one.
function PenWalk.turnRate(size: number): number
	return PenWalk.TURN_RATE / math.max(size, 1) ^ 0.7
end

-- Can it swing from facing `facing` to `heading` while setting off, without
-- its nose or tail hitting anything?
function PenWalk.turnClear(
	walls: { Wall },
	p: Vector2,
	facing: number,
	heading: number,
	travel: number,
	speed: number,
	spine: number,
	side: number,
	turnRate: number? -- TURN_RATE when left out; big animals are slower
): boolean
	local off = (facing - heading + math.pi) % (2 * math.pi) - math.pi
	local dir = Vector2.new(math.cos(heading), math.sin(heading))
	local need = math.min(side, PenWalk.bodyDistance(walls, p, facing, spine)) - 0.05
	if need <= 0 then
		return true -- already touching something: let it get out
	end
	-- Even steps of the turn, so that every angle on the way is looked at.
	local steps = math.ceil(math.abs(off) / 0.2)
	for i = 1, steps do
		local left = 1 - i / (steps + 1)
		local seconds = -math.log(left) / (turnRate or PenWalk.TURN_RATE)
		local at = p + dir * math.min(travel, speed * seconds)
		if PenWalk.bodyDistance(walls, at, heading + off * left, spine) < need then
			return false
		end
	end
	return true
end

-- Can it turn right round on the spot, one way or the other? Where it can't,
-- it could never leave again: animals don't walk backwards.
function PenWalk.canTurnBack(walls: { Wall }, p: Vector2, heading: number, spine: number, side: number): boolean
	if PenWalk.wallDistance(walls, p) >= side + spine then
		return true
	end
	for _, way in { 1, -1 } do
		local free = true
		for i = 0, 16 do
			if PenWalk.bodyDistance(walls, p, heading + way * math.pi * i / 16, spine) < side then
				free = false
				break
			end
		end
		if free then
			return true
		end
	end
	return false
end

PenWalk.STUCK = 6
export type LegOptions = {
	facing: number, -- the way it faces now
	side: number, -- half its width, plus a margin
	spine: number, -- how far nose and tail stick out beyond that
	speed: number,
	turnRate: number?,
	pick: (try: number) -> (number, number), -- a heading to try, and how far
	least: number, -- shortest walk worth taking
	margin: number, -- how much of `side` can be given up where it is tight
	stuck: number?, -- how many times in a row there was no room before this
	limit: ((heading: number, travel: number) -> number)?, -- e.g. up to the water's edge
}

-- The next straight walk: heading, distance, and whether something cut it
-- short. Nil when there is no room to walk.
function PenWalk.leg(walls: { Wall }, p: Vector2, o: LegOptions): (number?, number, boolean)
	-- Its whole body has to fit, turning included, and it only goes where it can
	-- turn round again; if need be without the margin. An animal that is in a
	-- corner already takes any way out. Only one that has been boxed in for a
	-- while (something was built around it) gets to turn without all of that
	-- room, or it would stand there forever.
	local bare = o.side - o.margin
	local passes = { { o.side, 1, 1 }, { bare, 1, 1 } }
	if not PenWalk.canTurnBack(walls, p, o.facing, o.spine, math.min(bare, PenWalk.bodyDistance(walls, p, o.facing, o.spine) - 0.05)) then
		table.insert(passes, { bare, 1, 0 })
	end
	if (o.stuck or 0) >= PenWalk.STUCK then
		table.insert(passes, { bare, 0.5, 0 })
		table.insert(passes, { bare, 0, 0 })
	end
	for _, pass in passes do
		local side, room, turnable = pass[1], pass[2], pass[3] == 1
		for try = 1, 12 do
			local heading, want = o.pick(try)
			local dir = Vector2.new(math.cos(heading), math.sin(heading))
			local travel = PenWalk.open(walls, p, dir, want + o.spine, side) - o.spine
			local least = math.min(o.least, want)
			if travel >= least and o.limit then
				travel = o.limit(heading, travel)
			end
			if
				travel >= least
				and (not turnable or PenWalk.canTurnBack(walls, p + dir * travel, heading, o.spine, bare))
				and (room == 0 or PenWalk.turnClear(walls, p, o.facing, heading, travel, o.speed, o.spine * room, side * room, o.turnRate))
			then
				return heading, travel, travel < want - 0.1
			end
		end
	end
	return nil, 0, true
end

-- Corners to walk from `from` to `to` around the walls (A* on a grid, then
-- straightened), ending at `to`. Nil when there is no way through, or none was
-- found within `maxNodes` steps of the search.
PenWalk.MAX_NODES = 700
local NEIGHBOURS = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 }, { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } }

function PenWalk.route(walls: { Wall }, from: Vector2, to: Vector2, side: number, maxNodes: number?): { Vector2 }?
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
	while #openList > 0 and expanded < (maxNodes or PenWalk.MAX_NODES) do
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

-- The same for a long animal in a pen with little room: it only turns on the
-- spot, where its nose and tail have the space to swing round, and walks
-- straight in between. `facing` is how it stands now and `last` how it has to
-- stand at `to`. Slower than route, so try that first.
PenWalk.MAX_TIGHT_NODES = 500
local EIGHTH = math.pi / 4
function PenWalk.tightRoute(walls: { Wall }, from: Vector2, facing: number, to: Vector2, last: number, spine: number, side: number, maxNodes: number?): { Vector2 }?
	if PenWalk.bodyDistance(walls, to, last, spine) < side then
		return nil -- it doesn't fit there at all
	end
	-- Where it stands now it may be closer to something than it should be.
	local startGap = math.min(side, PenWalk.bodyDistance(walls, from, facing, spine) - 0.05)
	-- Turning on the spot from one heading to another, the short way round.
	local function canTurn(p: Vector2, h0: number, h1: number): boolean
		if PenWalk.wallDistance(walls, p) >= side + spine then
			return true
		end
		local off = (h1 - h0 + math.pi) % (2 * math.pi) - math.pi
		local steps = math.max(1, math.ceil(math.abs(off) / 0.2))
		for i = 0, steps do
			if PenWalk.bodyDistance(walls, p, h0 + off * i / steps, spine) < (if p == from then startGap else side) then
				return false
			end
		end
		return true
	end
	local function canWalk(p: Vector2, q: Vector2): boolean
		local d = q - p
		if d.Magnitude < 1e-3 then
			return true
		end
		local ahead = d.Unit * spine
		return PenWalk.clear(walls, p - ahead, q + ahead, side)
	end

	local cell = 2
	type Node = { p: Vector2, i: number, j: number, h: number, heading: number, g: number, f: number, parent: Node?, done: boolean }
	local start: Node = { p = from, i = 0, j = 0, h = 0, heading = facing, g = 0, f = (to - from).Magnitude, parent = nil, done = false }
	local nodes: { [string]: Node } = {}
	local openList: { Node } = { start }
	local expanded = 0
	while #openList > 0 and expanded < (maxNodes or PenWalk.MAX_TIGHT_NODES) do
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
		local left = to - n.p
		if left.Magnitude <= cell * 3 then
			local heading = if left.Magnitude > 1e-3 then math.atan2(left.Y, left.X) else n.heading
			if canWalk(n.p, to) and canTurn(n.p, n.heading, heading) and canTurn(to, heading, last) then
				local out: { Vector2 } = { to }
				local cur: Node = n
				local nextHeading: number? = nil
				while cur.parent do
					-- Corners only, not every point along a straight.
					if cur.heading ~= nextHeading then
						table.insert(out, 1, cur.p)
					end
					nextHeading = cur.heading
					cur = cur.parent
				end
				return out
			end
		end
		for h = 1, 8 do
			local heading = h * EIGHTH
			local di, dj = math.round(math.cos(heading)), math.round(math.sin(heading))
			local i, j = n.i + di, n.j + dj
			local k = i .. "," .. j .. "," .. h
			local p = from + Vector2.new(i * cell, j * cell)
			local turn = math.abs((heading - n.heading + math.pi) % (2 * math.pi) - math.pi)
			local g = n.g + (p - n.p).Magnitude + turn * 2
			local seen = nodes[k]
			if not (seen and (seen.done or seen.g <= g)) and canWalk(n.p, p) and canTurn(n.p, n.heading, heading) then
				local f = g + (to - p).Magnitude
				if seen then
					seen.g, seen.f, seen.parent = g, f, n
				else
					local node: Node = { p = p, i = i, j = j, h = h, heading = heading, g = g, f = f, parent = n, done = false }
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
