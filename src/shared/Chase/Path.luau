--!strict
-- The flee path of a chase: where the wild animal runs (and the player runs
-- after it). The server plans it once with raycasts against the world and
-- sends the points to the client, so both run along the same line.
--
--   local points = Path.plan(start, awayFrom, weave, seed, ignore)   -- server
--   local s = Path.sampler(points)                                   -- both
--   local pos, dir = s:at(distance)   -- smooth point and heading along it
--   s.length                          -- total length in studs
--
-- The planner walks forward STEP studs at a time. At every step it tries a
-- fan of headings around the current one (plus a gentle left/right weave),
-- and keeps the one with the most open space ahead that doesn't climb a
-- wall, drop into water or leave the village. Blocked ahead in every
-- direction, it turns as hard as it can.

local Config = require(script.Parent.Config)
local WorldLayout = require(script.Parent.Parent.Config.WorldLayout)

local Path = {}

local STEP = 6
local LOOK_AHEAD = 26 -- studs of clear space wanted ahead
local MAX_CLIMB = 3.2 -- largest ground change per step
local TURNS = { 0, 12, -12, 24, -24, 40, -40, 60, -60, 85, -85, 115, -115 }
local EDGE = WorldLayout.BOUNDARY_RADIUS - 40

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

local function rotate(dir: Vector3, degrees: number): Vector3
	return (CFrame.Angles(0, math.rad(degrees), 0) * dir).Unit
end

function Path.params(ignore: { Instance }): RaycastParams
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	params.RespectCanCollide = true -- leaves, grass and decor don't block
	params.IgnoreWater = false
	return params
end

-- Ground under (x, z) near height y, or nil when it's water or a void.
function Path.ground(x: number, z: number, y: number, params: RaycastParams): number?
	local hit = workspace:Raycast(Vector3.new(x, y + 30, z), Vector3.new(0, -90, 0), params)
	if not hit or hit.Material == Enum.Material.Water then
		return nil
	end
	return hit.Position.Y
end

-- How many studs are open ahead of `pos` along `dir` (up to LOOK_AHEAD),
-- tested at knee and chest height.
local function clearance(pos: Vector3, dir: Vector3, params: RaycastParams): number
	local best = LOOK_AHEAD
	for _, h in { 1.4, 3.5 } do
		local hit = workspace:Raycast(pos + Vector3.new(0, h, 0), dir * LOOK_AHEAD, params)
		if hit then
			-- A gentle slope hit at knee height isn't a wall.
			if not (h < 2 and hit.Normal.Y > 0.7) then
				best = math.min(best, hit.Distance)
			end
		end
	end
	return best
end

-- Plans a flee path starting at `start` (ground point under the animal),
-- heading away from `awayFrom`. `weave` 0..1 is how much it zig-zags.
function Path.plan(start: Vector3, awayFrom: Vector3, weave: number, seed: number, ignore: { Instance }, length: number?): { Vector3 }
	local params = Path.params(ignore)
	local rng = Random.new(seed)
	local total = length or Config.PATH_LENGTH
	local dir = flat(start - awayFrom)
	dir = if dir.Magnitude > 0.01 then dir.Unit else Vector3.new(0, 0, -1)
	local pos = start
	local points = { start }
	local phase = rng:NextNumber(0, math.pi * 2)
	local weaveRate = rng:NextNumber(0.045, 0.07) -- radians of phase per stud
	local travelled = 0
	while travelled < total do
		local wantTurn = math.sin(phase + travelled * weaveRate) * 9 * weave
		local bestScore, bestDir, bestPos = -math.huge, nil :: Vector3?, nil :: Vector3?
		for _, turn in TURNS do
			local d = rotate(dir, turn + wantTurn)
			local nx, nz = pos.X + d.X * STEP, pos.Z + d.Z * STEP
			local gy = Path.ground(nx, nz, pos.Y, params)
			if gy and math.abs(gy - pos.Y) <= MAX_CLIMB then
				local open = clearance(pos, d, params)
				if open >= STEP + 1 then
					local np = Vector3.new(nx, gy, nz)
					local r = flat(np).Magnitude
					local score = open * 1.0 - math.abs(turn) * 0.09
					if r > EDGE then
						-- Near the boundary: prefer turning back inwards.
						score -= (r - EDGE) * 2 + math.max(0, d:Dot(flat(np).Unit)) * 30
					end
					if r < WorldLayout.MARKET_INNER_RADIUS then
						score -= 25 -- keep the stampede out of the market stalls
					end
					if score > bestScore then
						bestScore, bestDir, bestPos = score, d, np
					end
				end
			end
		end
		if not bestDir or not bestPos then
			-- Boxed in: turn hard on the spot and try again next step.
			dir = rotate(dir, if rng:NextNumber() < 0.5 then 100 else -100)
			travelled += STEP * 0.5
			if #points > 1 and travelled > total * 2 then
				break
			end
			continue
		end
		dir = bestDir
		pos = bestPos :: Vector3
		table.insert(points, bestPos :: Vector3)
		travelled += STEP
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
