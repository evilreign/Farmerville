--!strict
-- The flee path of a chase: where the wild animal runs (and the player runs
-- after it). The server plans it once around everything in the way (AnimalNav), and
-- sends the points to the client, so both run along the same line.
--
--   local points = Path.plan(start, awayFrom, weave, seed, body, length?, animal?)   -- server
--   local s = Path.sampler(points)                                   -- both
--   local pos, dir = s:at(distance)   -- smooth point and heading along it
--   s.length                          -- total length in studs
--
-- The planner walks forward STEP studs at a time. At every step it tries a
-- fan of headings around the current one (plus a gentle left/right weave),
-- and keeps the one with the most open space ahead that doesn't climb a
-- wall, drop into water or leave the village. Blocked ahead in every
-- direction, it turns as hard as it can. It goes round other animals where it
-- can, but they never block it: AnimalHerd.clearWay has them step aside.

local Config = require(script.Parent.Config)
local WorldLayout = require(script.Parent.Parent.Config.WorldLayout)
local Valleys = require(script.Parent.Parent.Valleys)
local AnimalNav = require(script.Parent.Parent.AnimalNav)
local AnimalHerd = require(script.Parent.Parent.AnimalHerd)
local PenWalk = require(script.Parent.Parent.PenWalk)

local Path = {}

local STEP = 6
local LOOK_AHEAD = 26 -- studs of clear space wanted ahead
local LOOK_AGAIN = 12 -- studs between looks at what is around
local MAX_CLIMB = 3.2 -- largest ground change per step
local TURNS = { 0, 12, -12, 24, -24, 40, -40, 60, -60, 85, -85, 115, -115 }
local HERD_COST = 0.8 -- score lost per stud of open space behind another animal
local CLIP_COST = 8 -- and per stud of a step that is inside one
local LOOP = 14 -- studs it keeps from where it has already been
local LOOP_COST = 4 -- per stud closer than that
local EDGE = WorldLayout.BOUNDARY_RADIUS - 40
local VALLEY_EDGE = 16 -- studs from the valley's walls where a chase starts turning back in

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

local function rotate(dir: Vector3, degrees: number): Vector3
	return (CFrame.Angles(0, math.rad(degrees), 0) * dir).Unit
end

-- How far a point is beyond the floor of a zone, by the valley's own count (negative = inside it).
local function pastZone(layout: any, at: Vector3, zone: number): number
	local p = layout.toLocal(at)
	return math.max(layout.zoneDistance(p.X, p.Z, zone), p.Z - layout.BARRIER_Z)
end

-- Plans a flee path starting at `start` (ground point under the animal),
-- heading away from `awayFrom`, wide enough for `body`. `weave` 0..1 is how
-- much it zig-zags. `animal`: the one that flees, to look out for the others.
function Path.plan(start: Vector3, awayFrom: Vector3, weave: number, seed: number, body: AnimalNav.Body, length: number?, animal: Model?): { Vector3 }
	local rng = Random.new(seed)
	local total = length or Config.PATH_LENGTH
	local dir = flat(start - awayFrom)
	dir = if dir.Magnitude > 0.01 then dir.Unit else Vector3.new(0, 0, -1)
	local pos = start
	local points = { start }
	local phase = rng:NextNumber(0, math.pi * 2)
	local weaveRate = rng:NextNumber(0.045, 0.07) -- radians of phase per stud
	local travelled = 0
	local stuck = 0 -- tries in a row without a way on
	-- The smooth curve through the points cuts corners a little.
	local valley = Valleys.at(start)
	local layout = if valley then valley.layout else nil
	local zone = if layout then layout.zoneAt(start) or 0 else 0
	local side = body.side + 0.5 + math.min(body.spine * 0.3, 2)

	-- What is in the way is looked up once every couple of steps.
	local lookedAt: Vector3? = nil
	local outlines: { AnimalNav.Outline } = {}
	-- Each of the others as a line from nose to tail, where it is or will stop.
	type Beast = { spine: { PenWalk.Wall }, p: Vector2, long: number, half: number }
	local herd: { Beast } = {}
	for _, o in if animal then AnimalHerd.standing(AnimalHerd.near(animal, total), math.huge) else {} do
		local p, half = Vector2.new(o.x, o.z), o.sz / 2
		local long = o.sx / 2 - half
		local d = Vector2.new(math.cos(o.yaw), -math.sin(o.yaw)) * long
		table.insert(herd, { spine = { { a = p - d, b = p + d } }, p = p, long = long, half = half })
	end
	local halfWidth = body.side - AnimalNav.PADDING
	while travelled < total do
		if not lookedAt or flat(pos - lookedAt).Magnitude > LOOK_AGAIN then
			lookedAt = pos
			outlines = AnimalNav.around(pos.X, pos.Z, LOOK_AHEAD + LOOK_AGAIN + STEP + side, body.height)
		end
		local here = Vector2.new(pos.X, pos.Z)
		local walls = AnimalNav.walls(outlines, here)
		local close: { Beast } = {}
		for _, o in herd do
			if (o.p - here).Magnitude < LOOK_AHEAD + side + o.long + o.half then
				table.insert(close, o)
			end
		end
		local wantTurn = math.sin(phase + travelled * weaveRate) * 9 * weave
		local bestScore, bestDir, bestPos = -math.huge, nil :: Vector3?, nil :: Vector3?
		-- Only when there is no way through with room to spare does it squeeze.
		for _, room in { 1, 0.5, 0.2 } do
			for _, turn in TURNS do
				local d = rotate(dir, turn + wantTurn)
				local nx, nz = pos.X + d.X * STEP, pos.Z + d.Z * STEP
				local gy = AnimalNav.ground(nx, nz, pos.Y)
				if math.abs(gy - pos.Y) <= MAX_CLIMB and not AnimalNav.isWater(nx, nz) then
					local open = PenWalk.open(walls, here, Vector2.new(d.X, d.Z), LOOK_AHEAD, side * room)
					if open >= STEP + 1 then
						local np = Vector3.new(nx, gy, nz)
						local r = flat(np).Magnitude
						local score = open * 1.0 - math.abs(turn) * 0.09
						local ahead, inside = open, 0
						local at, heading = Vector2.new(nx, nz), math.atan2(d.Z, d.X)
						for _, o in close do
							ahead = math.min(ahead, PenWalk.open(o.spine, here, Vector2.new(d.X, d.Z), ahead, halfWidth + o.half + 0.5))
							local near = halfWidth + o.half
							if (o.p - at).Magnitude < near + body.spine + o.long then
								inside = math.max(inside, near - PenWalk.bodyDistance(o.spine, at, heading, body.spine))
							end
						end
						score -= (open - ahead) * HERD_COST + inside * CLIP_COST
						-- Hemmed in by others it would run in circles.
						for i = 1, if #close > 0 then #points - 3 else 0 do
							score -= math.max(0, LOOP - flat(np - points[i]).Magnitude) * LOOP_COST
						end
						if layout then
							-- In the valley: away from its walls, and never through a barrier.
							local over = pastZone(layout, np, zone) + VALLEY_EDGE
							if over > 0 then
								score -= over * 2.5
							end
							if over > VALLEY_EDGE - 4 and over > pastZone(layout, pos, zone) + VALLEY_EDGE then
								score = -math.huge -- right at the wall: only ways back in
							end
						elseif r > EDGE then
							-- Near the boundary: prefer turning back inwards.
							score -= (r - EDGE) * 2 + math.max(0, d:Dot(flat(np).Unit)) * 30
						end
						if not layout and r < WorldLayout.MARKET_INNER_RADIUS then
							score -= 25 -- keep the stampede out of the market stalls
						end
						if score > bestScore then
							bestScore, bestDir, bestPos = score, d, np
						end
					end
				end
			end
			if bestDir then
				break
			end
		end
		if not bestDir or not bestPos then
			-- Boxed in: turn hard on the spot and try again next step.
			dir = rotate(dir, if rng:NextNumber() < 0.5 then 100 else -100)
			travelled += STEP * 0.5
			stuck += 1
			if stuck > 20 or travelled > total * 2 then
				break
			end
			continue
		end
		stuck = 0
		dir = bestDir
		pos = bestPos :: Vector3
		table.insert(points, bestPos :: Vector3)
		travelled += STEP
	end
	if #points == 1 then
		-- No way out at all: a short dash straight ahead, whatever is there.
		for i = 1, 5 do
			local p = start + dir * STEP * i
			table.insert(points, Vector3.new(p.X, AnimalNav.ground(p.X, p.Z, start.Y), p.Z))
		end
	end
	return points
end

export type Sampler = {
	points: { Vector3 },
	cum: { number },
	length: number,
	at: (self: Sampler, s: number) -> (Vector3, Vector3),
}

local function catmull(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, t: number): Vector3
	local t2, t3 = t * t, t * t * t
	return 0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (3 * p1 - p0 - 3 * p2 + p3) * t3)
end

local SamplerClass = {}
SamplerClass.__index = SamplerClass

-- Smooth position and flat heading at `s` studs along the path. Beyond the
-- end it carries straight on along the last heading.
function SamplerClass.at(self: Sampler, s: number): (Vector3, Vector3)
	local pts, cum = self.points, self.cum
	local n = #pts
	if n < 2 then
		return pts[1] or Vector3.zero, Vector3.new(0, 0, -1)
	end
	if s <= 0 then
		local d = flat(pts[2] - pts[1])
		return pts[1] + d.Unit * s, d.Unit
	end
	if s >= self.length then
		local d = flat(pts[n] - pts[n - 1]).Unit
		return pts[n] + d * (s - self.length), d
	end
	-- binary search for the segment
	local lo, hi = 1, n - 1
	while lo < hi do
		local mid = (lo + hi + 1) // 2
		if cum[mid] <= s then
			lo = mid
		else
			hi = mid - 1
		end
	end
	local i = lo
	local segLen = cum[i + 1] - cum[i]
	local t = if segLen > 0 then (s - cum[i]) / segLen else 0
	local p0, p1, p2, p3 = pts[math.max(1, i - 1)], pts[i], pts[i + 1], pts[math.min(n, i + 2)]
	local pos = catmull(p0, p1, p2, p3, t)
	local ahead = catmull(p0, p1, p2, p3, math.min(1, t + 0.05))
	local behind = catmull(p0, p1, p2, p3, math.max(0, t - 0.05))
	local d = flat(ahead - behind)
	if d.Magnitude < 1e-4 then
		d = flat(p2 - p1)
	end
	return pos, d.Unit
end

function Path.sampler(points: { Vector3 }): Sampler
	local cum = { 0 }
	for i = 2, #points do
		cum[i] = cum[i - 1] + (points[i] - points[i - 1]).Magnitude
	end
	local self = { points = points, cum = cum, length = cum[#cum] or 0 }
	return (setmetatable(self, SamplerClass) :: any) :: Sampler
end

return Path
