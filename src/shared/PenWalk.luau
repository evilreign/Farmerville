--!strict
--!native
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
--   PenWalk.plan(walls, from, goals, options)   -- corners to walk to the nearest goal, or nil

local PenWalk = {}

export type Wall = { a: Vector2, b: Vector2 }

-- The walls as plain numbers (ax, az, bx, bz, ...). Everything below looks at every
-- wall many times over, and reading vectors is most of what that costs. Kept for as
-- long as the caller keeps the list; adding walls to it is fine, changing them isn't.
local plain: { [{ Wall }]: { number } } = setmetatable({}, { __mode = "k" }) :: any
local function numbers(walls: { Wall }): { number }
	local n = plain[walls]
	if n and #n == #walls * 4 then
		return n
	end
	local new = table.create(#walls * 4)
	for i, w in walls do
		local at, a, b = i * 4, w.a, w.b
		new[at - 3], new[at - 2], new[at - 1], new[at] = a.X, a.Y, b.X, b.Y
	end
	plain[walls] = new
	return new
end

-- Squared distance from (px, pz) to the segment a-b.
local function toSegment2(px: number, pz: number, ax: number, az: number, bx: number, bz: number): number
	local dx, dz = bx - ax, bz - az
	local len2 = dx * dx + dz * dz
	local t = if len2 > 1e-9 then math.clamp(((px - ax) * dx + (pz - az) * dz) / len2, 0, 1) else 0
	local ex, ez = ax + dx * t - px, az + dz * t - pz
	return ex * ex + ez * ez
end

-- Only the walls that come within `radius` studs of (px, pz).
local function nearby(n: { number }, px: number, pz: number, radius: number): { number }
	local out: { number } = {}
	for i = 1, #n, 4 do
		local ax, az, bx, bz = n[i], n[i + 1], n[i + 2], n[i + 3]
		if
			(ax >= px - radius or bx >= px - radius)
			and (ax <= px + radius or bx <= px + radius)
			and (az >= pz - radius or bz >= pz - radius)
			and (az <= pz + radius or bz <= pz + radius)
			and toSegment2(px, pz, ax, az, bx, bz) <= radius * radius
		then
			local at = #out
			out[at + 1], out[at + 2], out[at + 3], out[at + 4] = ax, az, bx, bz
		end
	end
	return out
end

-- Distance from a point to the nearest wall.
local function wallDistance(walls: { Wall }, p: Vector2): number
	local n = numbers(walls)
	local px, pz = p.X, p.Y
	local best = math.huge
	for i = 1, #n, 4 do
		best = math.min(best, toSegment2(px, pz, n[i], n[i + 1], n[i + 2], n[i + 3]))
	end
	return math.sqrt(best)
end
PenWalk.wallDistance = wallDistance

-- Distance along the ray to the first wall it hits, or infinity.
local function firstHit(walls: { Wall }, from: Vector2, dir: Vector2): number
	local n = numbers(walls)
	local fx, fz, dx, dz = from.X, from.Y, dir.X, dir.Y
	local best = math.huge
	for i = 1, #n, 4 do
		local ax, az = n[i], n[i + 1]
		local sx, sz = n[i + 2] - ax, n[i + 3] - az
		local denom = dx * sz - dz * sx
		if math.abs(denom) > 1e-9 then
			local qx, qz = ax - fx, az - fz
			local t = (qx * sz - qz * sx) / denom
			local u = (qx * dz - qz * dx) / denom
			if t >= 0 and u >= -1e-6 and u <= 1 + 1e-6 then
				best = math.min(best, t)
			end
		end
	end
	return best
end
PenWalk.firstHit = firstHit

-- Distance from (fx, fz) along the unit vector (dx, dz) until a circle of radius
-- `side` touches the wall a-b. If it is already closer than that (someone built next
-- to the animal), it may still move away from the wall, but not towards it.
local function untilWall(ax: number, az: number, bx: number, bz: number, fx: number, fz: number, dx: number, dz: number, side: number): number
	local sx, sz = bx - ax, bz - az
	local length = math.sqrt(sx * sx + sz * sz)
	local mx, mz = fx - ax, fz - az
	local t = if length > 1e-6 then math.clamp((mx * sx + mz * sz) / (length * length), 0, 1) else 0
	local awayX, awayZ = mx - sx * t, mz - sz * t
	local d = math.sqrt(awayX * awayX + awayZ * awayZ)
	if d <= side then
		return if d > 1e-6 and dx * awayX + dz * awayZ >= -1e-4 * d then math.huge else 0
	end
	-- Outside: the wall's rounded outline is two circles and two sides.
	local best = math.huge
	for corner = 1, 2 do
		local cx, cz = mx, mz
		if corner == 2 then
			cx, cz = fx - bx, fz - bz
		end
		local b = cx * dx + cz * dz
		local disc = b * b - (cx * cx + cz * cz - side * side)
		if disc >= 0 then
			local hit = -b - math.sqrt(disc)
			if hit >= 0 then
				best = math.min(best, hit)
			end
		end
	end
	if length > 1e-6 then
		local ux, uz = sx / length, sz / length
		local height, slope = uz * -mx + ux * mz, uz * -dx + ux * dz
		if math.abs(slope) > 1e-9 then
			local hit = ((if height > 0 then side else -side) - height) / slope
			local along = (mx + dx * hit) * ux + (mz + dz * hit) * uz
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
	local n = numbers(walls)
	local fx, fz, dx, dz = from.X, from.Y, dir.X, dir.Y
	local best = want
	for i = 1, #n, 4 do
		local ax, az, bx, bz = n[i], n[i + 1], n[i + 2], n[i + 3]
		-- Most walls are nowhere near the way there: behind it, past the end or off to a side.
		local mx, mz = (ax + bx) / 2 - fx, (az + bz) / 2 - fz
		local reach = side + math.abs(ax - bx) / 2 + math.abs(az - bz) / 2 + 0.1
		local along, off = mx * dx + mz * dz, mx * dz - mz * dx
		if along < -reach or along > best + reach or off > reach or off < -reach then
			continue
		end
		best = math.min(best, untilWall(ax, az, bx, bz, fx, fz, dx, dz, side) - 0.01)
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
-- With `enough` it only tells whether there is a wall closer than that: it stops at the first
-- one, and without any it returns about `enough`, never less.
local function lineDistance(n: { number }, nx: number, nz: number, tx: number, tz: number, enough: number?): number
	local limit = if enough and enough > 0 then enough * enough else 0
	local lowX, highX, lowZ, highZ = math.min(nx, tx), math.max(nx, tx), math.min(nz, tz), math.max(nz, tz)
	local best = if limit > 0 then limit * 1.0001 + 1e-9 else math.huge
	for i = 1, #n, 4 do
		local ax, az, bx, bz = n[i], n[i + 1], n[i + 2], n[i + 3]
		-- Too far off to be the nearest?
		local gapX = math.max(lowX - math.max(ax, bx), math.min(ax, bx) - highX, 0)
		local gapZ = math.max(lowZ - math.max(az, bz), math.min(az, bz) - highZ, 0)
		if gapX * gapX + gapZ * gapZ >= best then
			continue
		end
		local wx, wz, sx, sz = bx - ax, bz - az, nx - tx, nz - tz
		local d1 = wx * (nz - az) - wz * (nx - ax)
		local d2 = wx * (tz - az) - wz * (tx - ax)
		if d1 * d2 < 0 then
			local d3 = sx * (az - tz) - sz * (ax - tx)
			local d4 = sx * (bz - tz) - sz * (bx - tx)
			if d3 * d4 < 0 then
				return 0
			end
		end
		best = math.min(
			best,
			toSegment2(nx, nz, ax, az, bx, bz),
			toSegment2(tx, tz, ax, az, bx, bz),
			toSegment2(ax, az, tx, tz, nx, nz),
			toSegment2(bx, bz, tx, tz, nx, nz)
		)
		if best < limit then
			break
		end
	end
	return math.sqrt(best)
end

local function bodyDistance(n: { number }, x: number, z: number, heading: number, spine: number, enough: number?): number
	local hx, hz = math.cos(heading) * spine, math.sin(heading) * spine
	return lineDistance(n, x + hx, z + hz, x - hx, z - hz, enough)
end

function PenWalk.bodyDistance(walls: { Wall }, p: Vector2, heading: number, spine: number, enough: number?): number
	return bodyDistance(numbers(walls), p.X, p.Y, heading, spine, enough)
end

-- Studs between the lines (ax, az)-(bx, bz) and (cx, cz)-(dx, dz); 0 when they cross.
-- For AnimalHerd, which asks this very often: no tables and no vectors.
function PenWalk.between(ax: number, az: number, bx: number, bz: number, cx: number, cz: number, dx: number, dz: number): number
	local wx, wz, sx, sz = dx - cx, dz - cz, ax - bx, az - bz
	if (wx * (az - cz) - wz * (ax - cx)) * (wx * (bz - cz) - wz * (bx - cx)) < 0 then
		if (sx * (cz - bz) - sz * (cx - bx)) * (sx * (dz - bz) - sz * (dx - bx)) < 0 then
			return 0
		end
	end
	return math.sqrt(
		math.min(
			toSegment2(ax, az, cx, cz, dx, dz),
			toSegment2(bx, bz, cx, cz, dx, dz),
			toSegment2(cx, cz, bx, bz, ax, az),
			toSegment2(dx, dz, bx, bz, ax, az)
		)
	)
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
	-- Even steps of the turn, so that every angle on the way is looked at.
	local steps = math.ceil(math.abs(off) / 0.2)
	local furthest = math.min(travel, speed * math.log(steps + 1) / (turnRate or PenWalk.TURN_RATE))
	local about = nearby(numbers(walls), p.X, p.Y, side + spine + furthest + 0.1)
	if #about == 0 then
		return true
	end
	local need = math.min(side, bodyDistance(about, p.X, p.Y, facing, spine)) - 0.05
	if need <= 0 then
		return true -- already touching something: let it get out
	end
	for i = 1, steps do
		local left = 1 - i / (steps + 1)
		local seconds = -math.log(left) / (turnRate or PenWalk.TURN_RATE)
		local far = math.min(travel, speed * seconds)
		if bodyDistance(about, p.X + dir.X * far, p.Y + dir.Y * far, heading + off * left, spine, need) < need then
			return false
		end
	end
	return true
end

-- Can it turn right round on the spot, one way or the other? Where it can't,
-- it could never leave again: animals don't walk backwards.
function PenWalk.canTurnBack(walls: { Wall }, p: Vector2, heading: number, spine: number, side: number): boolean
	local about = nearby(numbers(walls), p.X, p.Y, side + spine)
	if #about == 0 then
		return true
	end
	for _, way in { 1, -1 } do
		local free = true
		for i = 0, 16 do
			if bodyDistance(about, p.X, p.Y, heading + way * math.pi * i / 16, spine, side) < side then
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

-- The way for an animal's whole body to the nearest of `goals`, places to stand with
-- the heading it has to stand in: it turns on the spot, where its nose and tail have
-- the space to swing round, and walks straight in between. A* over a grid of places
-- times eight headings, then straightened. Where it can't turn at a goal itself, it
-- walks into it straight from up to BACK studs behind. Returns the corners, the last one
-- the goal, which goal it is, and how far behind it that last turn is, for it to back out
-- to (0 when it can turn there); nil when there is no way.
PenWalk.MAX_NODES = 5000
export type Goal = { p: Vector2, heading: number }
export type PlanOptions = {
	facing: number, -- how it stands now
	spine: number,
	side: number,
	maxNodes: number?,
	-- Called every few steps, for the caller to spread a long search over frames.
	-- Returning false gives up.
	pause: (() -> boolean)?,
}
local EIGHTH = math.pi / 4
local TURN_COST = 0.8 -- studs of walking that an eighth of a turn is worth
local PAUSE_EVERY = 12
local BACK = { 0, 2, 4, 6 }

local function between(h0: number, h1: number): number
	return (h1 - h0 + math.pi) % (2 * math.pi) - math.pi
end

function PenWalk.plan(walls: { Wall }, from: Vector2, goals: { Goal }, o: PlanOptions): ({ Vector2 }?, number?, number)
	if #goals == 0 then
		return nil, nil, 0
	end
	local n = numbers(walls)
	local spine, side = o.spine, o.side
	local fx, fz = from.X, from.Y

	local function room(x: number, z: number): number
		local best = math.huge
		for i = 1, #n, 4 do
			best = math.min(best, toSegment2(x, z, n[i], n[i + 1], n[i + 2], n[i + 3]))
		end
		return math.sqrt(best)
	end
	-- Where it stands now it may be closer to something than it should be, with its
	-- nose over the rim of a trough, say. Then it may get out, as long as its middle
	-- doesn't come closer to anything than it is.
	local startRoom = room(fx, fz)
	local function bodyFits(x: number, z: number, heading: number, reach: number): boolean
		local hx, hz = math.cos(heading) * reach, math.sin(heading) * reach
		return lineDistance(n, x + hx, z + hz, x - hx, z - hz, side) >= side
	end
	local startFits = bodyFits(fx, fz, o.facing, spine)
	local loose = if startFits then 0 else spine + side
	local function nearStart(x: number, z: number): boolean
		return loose > 0 and (x - fx) * (x - fx) + (z - fz) * (z - fz) <= loose * loose
	end
	local startNeed = math.min(side, startRoom) - 0.05

	-- Turning on the spot, the short way round. `clear`: the room round that place.
	local function canTurn(x: number, z: number, clear: number, h0: number, h1: number): boolean
		if clear >= side + spine or (x == fx and z == fz and not startFits) then
			return true
		end
		local off = between(h0, h1)
		local steps = math.max(1, math.ceil(math.abs(off) / 0.2))
		for i = 0, steps do
			if not bodyFits(x, z, h0 + off * i / steps, spine) then
				return false
			end
		end
		return true
	end
	local function canWalk(x0: number, z0: number, x1: number, z1: number, heading: number): boolean
		local dx, dz = x1 - x0, z1 - z0
		local half = math.sqrt(dx * dx + dz * dz) / 2
		if bodyFits((x0 + x1) / 2, (z0 + z1) / 2, heading, spine + half) then
			return true
		end
		return nearStart(x0, z0)
			and lineDistance(n, x0, z0, x1, z1, startNeed) >= startNeed
			and (nearStart(x1, z1) or bodyFits(x1, z1, heading, spine))
	end

	-- How far it is at least, to the circle round all the goals.
	local mx, mz = 0, 0
	for _, g in goals do
		mx += g.p.X / #goals
		mz += g.p.Y / #goals
	end
	local round, furthest = 0, 0
	for _, g in goals do
		round = math.max(round, math.sqrt((g.p.X - mx) ^ 2 + (g.p.Y - mz) ^ 2))
		furthest = math.max(furthest, (g.p - from).Magnitude)
	end
	local cell = math.clamp(math.max((spine + side) / 4, furthest / 30), 1, 8)

	-- Nodes: where (in cells from the start) and which way it faces, in eighths.
	local COLS = 1024
	local function key(i: number, j: number, h: number): number
		return ((i + COLS / 2) * COLS + j + COLS / 2) * 8 + h
	end
	local best: { [number]: number } = {}
	local parent: { [number]: number } = {}
	local done: { [number]: boolean } = {}
	local clearAt: { [number]: number } = {}
	local heap: { number } = {} -- cost and key, in turns
	local function push(cost: number, k: number)
		local at = #heap // 2 + 1
		while at > 1 do
			local up = at // 2
			if heap[up * 2 - 1] <= cost then
				break
			end
			heap[at * 2 - 1], heap[at * 2] = heap[up * 2 - 1], heap[up * 2]
			at = up
		end
		heap[at * 2 - 1], heap[at * 2] = cost, k
	end
	local function pop(): number
		local top = heap[2]
		local count = #heap // 2
		local cost, k = heap[count * 2 - 1], heap[count * 2]
		heap[count * 2], heap[count * 2 - 1] = nil :: any, nil :: any
		count -= 1
		if count > 0 then
			local at = 1
			while true do
				local down = at * 2
				if down > count then
					break
				end
				if down < count and heap[down * 2 + 1] < heap[down * 2 - 1] then
					down += 1
				end
				if heap[down * 2 - 1] >= cost then
					break
				end
				heap[at * 2 - 1], heap[at * 2] = heap[down * 2 - 1], heap[down * 2]
				at = down
			end
			heap[at * 2 - 1], heap[at * 2] = cost, k
		end
		return top
	end
	local function offer(i: number, j: number, h: number, g: number, by: number)
		local k = key(i, j, h)
		if not done[k] and g < (best[k] or math.huge) then
			best[k], parent[k] = g, by
			local x, z = fx + i * cell - mx, fz + j * cell - mz
			push(g + math.max(0, math.sqrt(x * x + z * z) - round), k)
		end
	end

	-- The places to come at each goal from: itself, and those behind it.
	type Entry = { x: number, z: number, room: number, goal: number, back: number }
	local entries: { Entry } = {}
	for index, g in goals do
		local dx, dz = math.cos(g.heading), math.sin(g.heading)
		for _, back in BACK do
			local x, z = g.p.X - dx * back, g.p.Y - dz * back
			if not bodyFits(x, z, g.heading, spine) then
				break
			end
			table.insert(entries, { x = x, z = z, room = room(x, z), goal = index, back = back })
		end
	end
	-- From a place, facing `h`: straight to one of those within `far` studs?
	local function finish(x: number, z: number, clear: number, h: number, far: number): Entry?
		local found: Entry?, least = nil, far
		for _, e in entries do
			local dx, dz = e.x - x, e.z - z
			local d = math.sqrt(dx * dx + dz * dz) + e.back
			if d <= least then
				local heading = if d - e.back > 1e-3 then math.atan2(dz, dx) else h
				if
					canWalk(x, z, e.x, e.z, heading)
					and canTurn(x, z, clear, h, heading)
					and canTurn(e.x, e.z, e.room, heading, goals[e.goal].heading)
				then
					found, least = e, d
				end
			end
		end
		return found
	end
	local function ending(e: Entry): { Vector2 }
		local goal = goals[e.goal].p
		return if e.back > 0 then { Vector2.new(e.x, e.z), goal } else { goal }
	end

	local reached = finish(fx, fz, startRoom, o.facing, math.huge)
	if reached then
		return ending(reached), reached.goal, reached.back
	end
	for h = 0, 7 do
		if canTurn(fx, fz, startRoom, o.facing, h * EIGHTH) then
			offer(0, 0, h, math.abs(between(o.facing, h * EIGHTH)) / EIGHTH * TURN_COST, -1)
		end
	end
	local last = -1
	local expanded = 0
	while #heap > 0 and expanded < (o.maxNodes or PenWalk.MAX_NODES) do
		local k = pop()
		if done[k] then
			continue
		end
		done[k] = true
		expanded += 1
		if expanded % PAUSE_EVERY == 0 and o.pause and not o.pause() then
			return nil, nil, 0
		end
		local h = k % 8
		local place = k // 8
		local i, j = place // COLS - COLS / 2, place % COLS - COLS / 2
		local x, z = fx + i * cell, fz + j * cell
		local clear = clearAt[place]
		if not clear then
			clear = room(x, z)
			clearAt[place] = clear
		end
		reached = finish(x, z, clear, h * EIGHTH, cell * 3 + 4)
		if reached then
			last = k
			break
		end
		local g = best[k]
		for turn = -1, 1, 2 do
			local to = (h + turn) % 8
			if not done[key(i, j, to)] and canTurn(x, z, clear, h * EIGHTH, to * EIGHTH) then
				offer(i, j, to, g + TURN_COST, k)
			end
		end
		local di, dj = math.round(math.cos(h * EIGHTH)), math.round(math.sin(h * EIGHTH))
		if math.abs(i + di) < COLS / 2 - 1 and math.abs(j + dj) < COLS / 2 - 1 and not done[key(i + di, j + dj, h)] then
			if canWalk(x, z, x + di * cell, z + dj * cell, h * EIGHTH) then
				offer(i + di, j + dj, h, g + cell * (if di ~= 0 and dj ~= 0 then math.sqrt(2) else 1), k)
			end
		end
	end
	if not reached or last < 0 then
		return nil, nil, 0
	end

	-- The places on the way, then as few straight walks as will do.
	local goalHeading = goals[reached.goal].heading
	local points: { Vector2 } = { Vector2.new(reached.x, reached.z) }
	local k = last
	while k >= 0 do
		local place = k // 8
		local p = from + Vector2.new((place // COLS - COLS / 2) * cell, (place % COLS - COLS / 2) * cell)
		if p ~= points[1] then
			table.insert(points, 1, p)
		end
		k = parent[k]
	end
	local function towards(a: Vector2, b: Vector2): number
		return math.atan2(b.Y - a.Y, b.X - a.X)
	end
	local out: { Vector2 } = {}
	local at, heading = 1, o.facing
	while at < #points do
		local p = points[at]
		local pick = at + 1
		for to = #points, at + 2, -1 do
			local q = points[to]
			local way = towards(p, q)
			local after = if to == #points then goalHeading else towards(q, points[to + 1])
			if canWalk(p.X, p.Y, q.X, q.Y, way) and canTurn(p.X, p.Y, room(p.X, p.Y), heading, way) and canTurn(q.X, q.Y, room(q.X, q.Y), way, after) then
				pick = to
				break
			end
		end
		heading = towards(p, points[pick])
		table.insert(out, points[pick])
		at = pick
	end
	if reached.back > 0 then
		table.insert(out, goals[reached.goal].p)
	end
	return out, reached.goal, reached.back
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
