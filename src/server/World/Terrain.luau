-- Meadow terrain for the whole Farmerville world.
--
-- Layout (see Shared.Config.WorldLayout):
--   * The village square (|x|, |z| <= VILLAGE_HALF + 40) is perfectly flat Grass
--     with its top exactly at Y = 0.
--   * Outside it the meadow rolls gently, then rises into hills, ridges and a
--     raised rim toward the world edge, all from one deterministic height
--     function so other builders can ask Terrain.groundHeightAt(x, z).
--   * The four country lanes stay at Y = 0 (within ~17 studs of their centre
--     line) and blend smoothly into the meadow beyond.
--   * Water: a main pond south-west of the village fed by a meandering stream
--     that runs down out of the southern hills (it never crosses a lane), a small
--     spring pool at the stream's source, and a forest pond to the north-east.
--
-- Terrain is built from 20-stud columns (10-stud where slopes are steeper),
-- material chosen per column by slope, height, wetness and noise, then rock
-- outcrops are layered on with FillBall and the water is carved in with
-- FillBall (water) + FillCylinder (air) so beds and banks are smooth.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local WorldLayout = require(ReplicatedStorage.Shared.Config.WorldLayout)
local Build = require(ReplicatedStorage.Shared.Util.Build)

local Terrain = {}

local SEED = 41729
local WORLD_HALF = WorldLayout.WORLD_HALF -- 1200
local FLAT_HALF = WorldLayout.VILLAGE_HALF + 40 -- 680
local BASE_Y = -48 -- bottom of every terrain column
local COL = 20 -- column size (1200 - 680 = 520 = 26 * 20, so columns align with the flat square)

local floor, abs, max, min, sqrt = math.floor, math.abs, math.max, math.min, math.sqrt

local function clamp01(t: number): number
	return if t < 0 then 0 elseif t > 1 then 1 else t
end

local function smoothstep(e0: number, e1: number, x: number): number
	local t = clamp01((x - e0) / (e1 - e0))
	return t * t * (3 - 2 * t)
end

local function lerp(a: number, b: number, t: number): number
	return a + (b - a) * t
end

-------------------------------------------------------------------------------
-- Deterministic value noise
-------------------------------------------------------------------------------
local perm = table.create(512, 0)
local values = table.create(256, 0)
do
	local rng = Random.new(SEED)
	local p = {}
	for i = 0, 255 do
		p[i] = i
		values[i + 1] = rng:NextNumber(-1, 1)
	end
	for i = 255, 1, -1 do
		local j = rng:NextInteger(0, i)
		p[i], p[j] = p[j], p[i]
	end
	for i = 0, 511 do
		perm[i + 1] = p[i % 256]
	end
end

local function hash(ix: number, iz: number): number
	return perm[perm[(ix % 256) + 1] + (iz % 256) + 1]
end

local function vnoise(x: number, z: number): number
	local ix, iz = floor(x), floor(z)
	local fx, fz = x - ix, z - iz
	local ux = fx * fx * (3 - 2 * fx)
	local uz = fz * fz * (3 - 2 * fz)
	local a = values[hash(ix, iz) + 1]
	local b = values[hash(ix + 1, iz) + 1]
	local c = values[hash(ix, iz + 1) + 1]
	local d = values[hash(ix + 1, iz + 1) + 1]
	local top = a + (b - a) * ux
	local bottom = c + (d - c) * ux
	return top + (bottom - top) * uz
end

-- Fractal noise, roughly in [-1, 1]. Each octave is rotated to hide the lattice.
local function fbm(x: number, z: number, octaves: number): number
	local sum, amp, norm = 0, 1, 0
	local cx, cz = x, z
	for _ = 1, octaves do
		sum += vnoise(cx, cz) * amp
		norm += amp
		amp *= 0.5
		-- rotate ~37 degrees and double frequency
		cx, cz = (cx * 0.8 - cz * 0.6) * 2.03 + 17.3, (cx * 0.6 + cz * 0.8) * 2.03 - 9.1
	end
	return sum / norm * 1.6
end
Terrain.noise = fbm

-------------------------------------------------------------------------------
-- Base meadow height (no water shaping)
-------------------------------------------------------------------------------
local LANE_HALF = 9
local lanes = {}
for _, seg in WorldLayout.PATHS do
	-- Country lanes are the segments that leave the village square.
	local outside = max(abs(seg.b.X), abs(seg.b.Z)) > WorldLayout.VILLAGE_HALF + 1
	if outside then
		table.insert(lanes, { ax = seg.a.X, az = seg.a.Z, bx = seg.b.X, bz = seg.b.Z, half = seg.width / 2 })
	end
end

local function laneDistance(x: number, z: number): number
	local best = math.huge
	for _, l in lanes do
		local abx, abz = l.bx - l.ax, l.bz - l.az
		local len2 = abx * abx + abz * abz
		local t = clamp01(((x - l.ax) * abx + (z - l.az) * abz) / len2)
		local dx, dz = x - (l.ax + abx * t), z - (l.az + abz * t)
		local d = sqrt(dx * dx + dz * dz) - l.half + LANE_HALF
		if d < best then
			best = d
		end
	end
	return best
end

local function roundedDistance(x: number, z: number): number
	local ax, az = abs(x), abs(z)
	return (ax ^ 4 + az ^ 4) ^ 0.25
end

local function natural0(x: number, z: number): number
	local ax, az = abs(x), abs(z)
	local dSq = max(ax, az)
	if dSq <= FLAT_HALF then
		return 0
	end
	local dR = roundedDistance(x, z)

	-- Gentle roll just outside the village, a little dip-and-swell meadow.
	local near = smoothstep(FLAT_HALF, FLAT_HALF + 110, dSq)
	local h = near * (fbm(x / 170, z / 170, 3) * 3.2 + 1.2)

	-- Hillocks in the mid meadow.
	local mid = smoothstep(720, 920, dR)
	h += mid * max(0, fbm(x / 130 - 9.4, z / 130 + 2.7, 3) + 0.15) * 16

	-- Hills and ridges toward the edge (ridged noise).
	local hillW = smoothstep(840, 1160, dR)
	local r = 1 - abs(fbm(x / 290 + 11.2, z / 290 - 7.7, 3))
	h += hillW * (r * r * 50 + fbm(x / 95 + 3.1, z / 95 + 5.3, 2) * 7)

	-- A raised rim that frames the world.
	h += smoothstep(990, 1200, dR) * 26

	-- Keep the country lanes at Y = 0, blending out over ~65 studs.
	local ld = laneDistance(x, z)
	local f = 1 - smoothstep(LANE_HALF + 8, LANE_HALF + 72, ld)
	if f > 0 then
		h = h * (1 - f)
	end
	return h
end

-------------------------------------------------------------------------------
-- Water features (precomputed at require time, deterministic)
-------------------------------------------------------------------------------
-- Each carve "lobe" is a water ball whose centre sits c studs above the water
-- level, plus an air cylinder of the same radius above the level. The water
-- surface radius is sqrt(r^2 - c^2); between that and r there is a flat shore
-- shelf exactly at the water level.
export type Lobe = { x: number, z: number, r: number, c: number, level: number, wr: number, kind: string }

local lobes: { Lobe } = {}
local ponds = {}
local streamSamples = {} -- { x, z, level, r }

local function addLobe(x: number, z: number, r: number, c: number, level: number, kind: string): Lobe
	local lobe = { x = x, z = z, r = r, c = c, level = level, wr = sqrt(r * r - c * c), kind = kind }
	table.insert(lobes, lobe)
	return lobe
end

local function makePond(name: string, cx: number, cz: number, shape: { { number } }, levelOffset: number)
	-- Water level: lowest natural height across the pond footprint, minus a little.
	local lowest = math.huge
	for _, s in shape do
		lowest = min(lowest, natural0(cx + s[1], cz + s[2]))
	end
	local level = lowest + levelOffset
	local pond = { name = name, x = cx, z = cz, level = level, lobes = {}, outer = 0 }
	for _, s in shape do
		local r = s[3]
		local lobe = addLobe(cx + s[1], cz + s[2], r, r * 0.5, level, "pond")
		table.insert(pond.lobes, lobe)
		pond.outer = max(pond.outer, sqrt(s[1] * s[1] + s[2] * s[2]) + r)
	end
	table.insert(ponds, pond)
	return pond
end

-- Main pond, south-west of the village (between the west and south lanes).
local mainPond = makePond("MeadowPond", -812, 372, {
	{ 0, 0, 34 },
	{ 26, -14, 26 },
	{ -24, 12, 28 },
	{ 8, 26, 24 },
	{ -10, -24, 22 },
	{ 40, 8, 18 },
}, -0.5)

-- Forest pond to the north-east.
local forestPond = makePond("ForestPond", 905, -640, {
	{ 0, 0, 26 },
	{ 18, 12, 20 },
	{ -16, -10, 20 },
	{ 4, -20, 16 },
}, -0.5)

-- Stream: from a spring high in the southern hills down into the main pond.
local STREAM_POINTS = {
	Vector3.new(-318, 0, 1092),
	Vector3.new(-372, 0, 1030),
	Vector3.new(-430, 0, 978),
	Vector3.new(-512, 0, 942),
	Vector3.new(-566, 0, 880),
	Vector3.new(-640, 0, 846),
	Vector3.new(-716, 0, 808),
	Vector3.new(-752, 0, 742),
	Vector3.new(-792, 0, 684),
	Vector3.new(-778, 0, 610),
	Vector3.new(-810, 0, 540),
	Vector3.new(-798, 0, 470),
	Vector3.new(-806, 0, 412),
}

do
	-- Catmull-Rom through the control points, sampled every ~4 studs, with a
	-- small sideways wobble for a natural meander.
	local pts = STREAM_POINTS
	local raw = {}
	for i = 1, #pts - 1 do
		local p0 = pts[max(1, i - 1)]
		local p1 = pts[i]
		local p2 = pts[i + 1]
		local p3 = pts[min(#pts, i + 2)]
		local segLen = (p2 - p1).Magnitude
		local steps = max(2, floor(segLen / 4))
		for s = 0, steps - 1 do
			local t = s / steps
			local t2, t3 = t * t, t * t * t
			local p = (p1 * 2 + (p2 - p0) * t + (p0 * 2 - p1 * 5 + p2 * 4 - p3) * t2 + (p1 * 3 - p0 - p2 * 3 + p3) * t3) * 0.5
			table.insert(raw, p)
		end
	end
	table.insert(raw, pts[#pts])

	local dist = 0
	local level = math.huge
	for i, p in raw do
		if i > 1 then
			dist += (p - raw[i - 1]).Magnitude
		end
		local dir
		if i < #raw then
			dir = raw[i + 1] - p
		else
			dir = p - raw[i - 1]
		end
		dir = Vector3.new(dir.X, 0, dir.Z).Unit
		local side = Vector3.new(-dir.Z, 0, dir.X)
		local wobble = math.sin(dist / 23) * 3.2 + math.sin(dist / 9.5 + 1.3) * 1.1
		local q = p + side * wobble
		-- The stream follows the valley floor, always flowing downhill.
		level = min(level, natural0(q.X, q.Z) - 1.8)
		level = max(level, mainPond.level)
		-- Width varies gently along the stream; narrow at the spring.
		local r = 8 + math.sin(dist / 41) * 1.4 + smoothstep(0, 120, dist) * 1.6
		table.insert(streamSamples, { x = q.X, z = q.Z, level = level, r = r })
	end
	-- Spring pool at the source.
	local first = streamSamples[1]
	addLobe(first.x - 4, first.z + 6, 13, 6.5, first.level, "spring")
	-- Every 2nd stream sample becomes a carve lobe.
	for i, s in streamSamples do
		if i % 2 == 1 or i == #streamSamples then
			addLobe(s.x, s.z, s.r, s.r * 0.5, s.level, "stream")
		end
	end
end

-- Spatial hash of stream samples (for valley blending) and lobes (for queries).
local BUCKET = 32
local VALLEY_RADIUS = 76
local sampleBuckets: { [number]: { any } } = {}
local lobeBuckets: { [number]: { Lobe } } = {}

local function bucketKey(bx: number, bz: number): number
	return (bx + 1000) * 4096 + (bz + 1000)
end

local function insertRadius(buckets, item, x: number, z: number, radius: number)
	for bx = floor((x - radius) / BUCKET), floor((x + radius) / BUCKET) do
		for bz = floor((z - radius) / BUCKET), floor((z + radius) / BUCKET) do
			local k = bucketKey(bx, bz)
			local list = buckets[k]
			if not list then
				list = {}
				buckets[k] = list
			end
			table.insert(list, item)
		end
	end
end

for _, s in streamSamples do
	insertRadius(sampleBuckets, s, s.x, s.z, VALLEY_RADIUS)
end
for _, l in lobes do
	insertRadius(lobeBuckets, l, l.x, l.z, l.r + 40)
end

local EMPTY = {}
local function bucketAt(buckets, x: number, z: number)
	return buckets[bucketKey(floor(x / BUCKET), floor(z / BUCKET))] or EMPTY
end

-------------------------------------------------------------------------------
-- Final height (meadow + water shaping), before carving
-------------------------------------------------------------------------------
local function shapedHeight(x: number, z: number): number
	if abs(x) <= FLAT_HALF and abs(z) <= FLAT_HALF then
		return 0
	end
	local h = natural0(x, z)
	-- Ponds sit in a soft, level hollow.
	for _, pond in ponds do
		local dx, dz = x - pond.x, z - pond.z
		local d = sqrt(dx * dx + dz * dz)
		if d < pond.outer + 80 then
			local w = 1 - smoothstep(pond.outer - 4, pond.outer + 80, d)
			h = lerp(h, pond.level + 1.6, w)
		end
	end
	-- The stream runs in a shallow valley.
	local best, bestLevel = math.huge, 0
	for _, s in bucketAt(sampleBuckets, x, z) do
		local dx, dz = x - s.x, z - s.z
		local d2 = dx * dx + dz * dz
		if d2 < best then
			best = d2
			bestLevel = s.level
		end
	end
	if best < VALLEY_RADIUS * VALLEY_RADIUS then
		local w = 1 - smoothstep(10, VALLEY_RADIUS, sqrt(best))
		h = lerp(h, bestLevel + 1.6, w)
	end
	return h
end

-------------------------------------------------------------------------------
-- Rock outcrops (precomputed)
-------------------------------------------------------------------------------
local outcrops = {} -- { x, y, z, r, material }
local outcropBuckets: { [number]: { any } } = {}
do
	local rng = Random.new(SEED + 7)
	local tries = 0
	local clusters = 0
	while clusters < 46 and tries < 3000 do
		tries += 1
		local x = rng:NextNumber(-WORLD_HALF + 30, WORLD_HALF - 30)
		local z = rng:NextNumber(-WORLD_HALF + 30, WORLD_HALF - 30)
		local dR = roundedDistance(x, z)
		local h = shapedHeight(x, z)
		local ok = dR > 860 and h > 22 and laneDistance(x, z) > 60
		if ok then
			for _, l in lobes do
				if (Vector3.new(x - l.x, 0, z - l.z)).Magnitude < l.r + 40 then
					ok = false
					break
				end
			end
		end
		if ok then
			clusters += 1
			local count = rng:NextInteger(2, 5)
			local material = if h > 45 then Enum.Material.Slate else Enum.Material.Rock
			for _ = 1, count do
				local ox, oz = rng:NextNumber(-14, 14), rng:NextNumber(-14, 14)
				local r = rng:NextNumber(4.5, 11)
				local gx, gz = x + ox, z + oz
				local gy = shapedHeight(gx, gz)
				local o = { x = gx, z = gz, y = gy - r * rng:NextNumber(0.35, 0.65), r = r, material = material }
				table.insert(outcrops, o)
				insertRadius(outcropBuckets, o, gx, gz, r)
			end
		end
	end
end

-------------------------------------------------------------------------------
-- Public queries
-------------------------------------------------------------------------------

-- Water info at a point: returns (state, level) where state is "water",
-- "shore" (the flat shelf at the water's edge) or nil.
local function waterAt(x: number, z: number): (string?, number, number)
	local state, level, depth = nil, 0, 0
	for _, l in bucketAt(lobeBuckets, x, z) do
		local dx, dz = x - l.x, z - l.z
		local d2 = dx * dx + dz * dz
		if d2 <= l.r * l.r then
			if d2 <= l.wr * l.wr then
				local dep = sqrt(l.r * l.r - d2) - l.c
				if state ~= "water" or dep > depth then
					depth = dep
				end
				state = "water"
				level = l.level
			elseif state == nil then
				state = "shore"
				level = l.level
			end
		end
	end
	return state, level, depth
end

-- Approximate terrain surface height at (x, z), from the same functions used to
-- build it. In water it returns the bed height (see Terrain.isWater /
-- Terrain.waterLevelAt for the surface).
function Terrain.groundHeightAt(x: number, z: number): number
	local state, level, depth = waterAt(x, z)
	local h
	if state == "water" then
		h = level - depth
	elseif state == "shore" then
		h = level
	else
		h = shapedHeight(x, z)
	end
	for _, o in bucketAt(outcropBuckets, x, z) do
		local dx, dz = x - o.x, z - o.z
		local d2 = dx * dx + dz * dz
		if d2 < o.r * o.r then
			h = max(h, o.y + sqrt(o.r * o.r - d2))
		end
	end
	return h
end

function Terrain.isWater(x: number, z: number): boolean
	return (waterAt(x, z)) == "water"
end

-- Water surface height at (x, z), or nil if the point is not in water.
function Terrain.waterLevelAt(x: number, z: number): number?
	local state, level = waterAt(x, z)
	if state == "water" then
		return level
	end
	return nil
end

-- Approximate horizontal distance from (x, z) to the nearest water edge.
-- Negative inside water. Returns 999 when no water is within ~40 studs.
function Terrain.distanceToWater(x: number, z: number): number
	local best = 999
	for _, l in bucketAt(lobeBuckets, x, z) do
		local dx, dz = x - l.x, z - l.z
		local d = sqrt(dx * dx + dz * dz) - l.wr
		if d < best then
			best = d
		end
	end
	return best
end

-- Approximate slope (rise over run) at a point.
function Terrain.slopeAt(x: number, z: number): number
	local e = 5
	local hx = Terrain.groundHeightAt(x + e, z) - Terrain.groundHeightAt(x - e, z)
	local hz = Terrain.groundHeightAt(x, z + e) - Terrain.groundHeightAt(x, z - e)
	return sqrt(hx * hx + hz * hz) / (2 * e)
end

-- Distance from the nearest country lane's edge (lanes are WorldLayout's
-- out-of-village path segments).
function Terrain.laneDistance(x: number, z: number): number
	return laneDistance(x, z) - LANE_HALF
end

Terrain.roundedDistance = roundedDistance

-- Water features, for the nature scatter (reeds, lily pads, willows) and the
-- village worker. Ponds: { name, x, z, level, outer, lobes = { {x, z, r, wr, level} } }.
-- Stream: ordered samples { x, z, level, r } from the spring down to the main pond.
Terrain.PONDS = ponds
Terrain.STREAM = streamSamples
Terrain.LOBES = lobes
Terrain.OUTCROPS = outcrops

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------
local M = Enum.Material

local function columnMaterial(x: number, z: number, h: number): Enum.Material
	local dR = roundedDistance(x, z)
	-- Wet edges
	local dw = Terrain.distanceToWater(x, z)
	if dw < 14 then
		local n = fbm(x / 14, z / 14, 2)
		if dw < 7 then
			return if n > 0.1 then M.Sand else M.Mud
		end
		return if n > 0.25 then M.Mud else M.LeafyGrass
	end

	local e = 6
	local sx = shapedHeight(x + e, z) - shapedHeight(x - e, z)
	local sz = shapedHeight(x, z + e) - shapedHeight(x, z - e)
	local slope = sqrt(sx * sx + sz * sz) / (2 * e)

	if slope > 0.95 then
		return M.Rock
	elseif slope > 0.72 and h > 30 then
		return if h > 50 and fbm(x / 60, z / 60, 2) > -0.1 then M.Slate else M.Rock
	elseif h > 66 and slope > 0.45 then
		return M.Slate
	end

	local patch = fbm(x / 46 + 40, z / 46 - 12, 3)
	local hollow = fbm(x / 170, z / 170, 3) -- same field as the near-village roll
	local forest = smoothstep(760, 940, dR)

	if forest > 0.5 then
		-- Forest floor: leafy undergrowth with bare earth patches.
		if patch > 0.42 then
			return M.Ground
		elseif patch < -0.5 and slope > 0.25 then
			return M.Rock
		end
		return if fbm(x / 30 - 3, z / 30 + 8, 2) > -0.35 then M.LeafyGrass else M.Grass
	end

	if patch > 0.62 then
		return M.Ground
	elseif patch < -0.68 then
		return M.Mud
	elseif hollow < -0.32 then
		return M.LeafyGrass
	elseif slope > 0.32 then
		return if patch > 0.2 then M.Ground else M.LeafyGrass
	end
	return M.Grass
end

function Terrain.build(parent: Instance?)
	local terrain = (workspace:FindFirstChildOfClass("Terrain") or workspace.Terrain) :: Terrain
	local t0 = os.clock()
	terrain:Clear()

	-- 1. The village square: perfectly flat grass, top at Y = 0.
	local chunk = FLAT_HALF * 2 / 4 -- 340
	for i = 0, 3 do
		for j = 0, 3 do
			local cx = -FLAT_HALF + chunk * (i + 0.5)
			local cz = -FLAT_HALF + chunk * (j + 0.5)
			terrain:FillBlock(CFrame.new(cx, BASE_Y / 2, cz), Vector3.new(chunk, -BASE_Y, chunk), M.Grass)
		end
	end

	-- 2. Meadow cells. Each cell is a column up to its low edge plus a terrain
	-- wedge rising to its high edge along the steeper axis, so slopes are
	-- smooth ramps instead of stair steps. Very steep cells split into four.
	-- (A wedge's full-height face is at local +Z and it slopes down to -Z.)
	local function fillCell(x0: number, z0: number, size: number)
		local cx, cz = x0 + size / 2, z0 + size / 2
		local h00 = shapedHeight(x0, z0)
		local h10 = shapedHeight(x0 + size, z0)
		local h01 = shapedHeight(x0, z0 + size)
		local h11 = shapedHeight(x0 + size, z0 + size)
		local lo = min(h00, h10, h01, h11)
		local hi = max(h00, h10, h01, h11)
		if size > 10 and (hi - lo > 12 or (hi - lo > 2 and Terrain.distanceToWater(cx, cz) < 20)) then
			local q = size / 2
			fillCell(x0, z0, q)
			fillCell(x0 + q, z0, q)
			fillCell(x0, z0 + q, q)
			fillCell(x0 + q, z0 + q, q)
			return
		end
		local hc = shapedHeight(cx, cz)
		local material = columnMaterial(cx, cz, hc)
		if hi - lo <= 1.2 then
			local h = (h00 + h10 + h01 + h11 + hc * 4) / 8
			terrain:FillBlock(CFrame.new(cx, (BASE_Y + h) / 2, cz), Vector3.new(size, h - BASE_Y, size), material)
			return
		end
		-- Edge averages
		local west, east = (h00 + h01) / 2, (h10 + h11) / 2
		local north, south = (h00 + h10) / 2, (h01 + h11) / 2
		local low, high, yaw
		if abs(east - west) >= abs(south - north) then
			if east > west then
				low, high, yaw = west, east, math.pi / 2 -- uphill toward +X
			else
				low, high, yaw = east, west, -math.pi / 2
			end
		else
			if south > north then
				low, high, yaw = north, south, 0 -- uphill toward +Z
			else
				low, high, yaw = south, north, math.pi
			end
		end
		-- Lift the ramp so its mid-height matches the centre sample.
		local adjust = hc - (low + high) / 2
		low += adjust
		high += adjust
		terrain:FillBlock(CFrame.new(cx, (BASE_Y + low) / 2, cz), Vector3.new(size, low - BASE_Y, size), material)
		if high - low > 0.05 then
			terrain:FillWedge(
				CFrame.new(cx, (low + high) / 2, cz) * CFrame.Angles(0, yaw, 0),
				Vector3.new(size, high - low, size),
				material
			)
		end
	end

	local n = floor(WORLD_HALF * 2 / COL)
	local half = COL / 2
	for i = 0, n - 1 do
		local x0 = -WORLD_HALF + i * COL
		for j = 0, n - 1 do
			local z0 = -WORLD_HALF + j * COL
			local cx, cz = x0 + half, z0 + half
			if not (abs(cx) < FLAT_HALF and abs(cz) < FLAT_HALF) then
				fillCell(x0, z0, COL)
				Build.throttle(400)
			end
		end
	end

	-- 3. Rock outcrops layered on the hills, each with a grassy/mossy skirt.
	for _, o in outcrops do
		terrain:FillBall(Vector3.new(o.x, o.y, o.z), o.r, o.material)
	end

	-- 4. Water: all water balls first, then the air above every water level.
	for _, l in lobes do
		terrain:FillBall(Vector3.new(l.x, l.level + l.c, l.z), l.r, M.Water)
	end
	for _, l in lobes do
		local top = 14
		terrain:FillCylinder(CFrame.new(l.x, l.level + top / 2, l.z), top, l.r, M.Air)
	end

	if parent then
		terrain:SetAttribute("FV_TerrainBuildSeconds", os.clock() - t0)
	end
end

return Terrain
