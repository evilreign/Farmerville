--!native
-- Meadow terrain for the Farmerville starting world (round 2: soft and painterly).
--
-- Layout comes from Shared.Config.WorldLayout:
--   * Inside VILLAGE_RADIUS the meadow is level at Y = 0 with very gentle swells
--     and dips (at most about 3 studs) that fade smoothly to exactly 0 near plot
--     claims, paths and the market.
--   * Plot claims (distanceToPlot < 6), paths (distanceToPath < 4) and the market
--     (distanceToMarket < 6) are exactly flat with the surface at Y = 0.
--   * Beyond the village a soft ring of rounded green hills (40-70 studs) frames
--     the horizon, cresting near WORLD_HALF and rolling off just past it.
--   * The creek (WorldLayout.CREEK) is carved as a natural channel with sloped
--     sandy banks. Its water surface steps down at a few small riffles from
--     upstream to downstream so it reads as flowing; CreekFlow parts add drifting
--     foam flecks and riffle splashes. Where paths cross the creek the path stops
--     at each bank and the village's bridges span the water.
--
-- Every height comes from one deterministic function (Terrain.groundHeightAt),
-- usable straight after require, before build. The whole world is written with
-- Terrain:WriteVoxels in 256-stud chunks (about 140 calls in total), with
-- fractional occupancy so flat ground sits exactly at Y = 0 and slopes are smooth.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local WorldLayout = require(ReplicatedStorage.Shared.Config.WorldLayout)
local Build = require(ReplicatedStorage.Shared.Util.Build)

local Terrain = {}

local floor, ceil, abs, max, min, sqrt = math.floor, math.ceil, math.abs, math.max, math.min, math.sqrt
local M = Enum.Material

local SEED = 52817
local VILLAGE_RADIUS = WorldLayout.VILLAGE_RADIUS -- 1080
local WORLD_HALF = WorldLayout.WORLD_HALF -- 1400
local EDGE_RADIUS = WORLD_HALF + 80 -- no terrain beyond this radius
local CREEK_HALF = WorldLayout.CREEK_WIDTH / 2
local BANK = WorldLayout.CREEK_BANK
local PLOT_HALF = WorldLayout.PLOT_MAX_SIZE / 2
local MARKET_OUTER = WorldLayout.MARKET_RADIUS + WorldLayout.MARKET_LANE_WIDTH / 2 -- 105
local MARKET_INNER = WorldLayout.MARKET_INNER_RADIUS -- 87
local VOXEL = 4
local CHUNK = 128 -- studs per WriteVoxels chunk side (32 voxels); small chunks keep hill columns tight
local FLOOR_Y = -16 -- bottom of the terrain in the village

-- Creek fades out (the valley closes and the channel rises) toward the world edge.
local CREEK_FADE_START = 1250
local CREEK_FADE_END = 1350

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

local function vnoise(x: number, z: number): number
	local ix, iz = floor(x), floor(z)
	local fx, fz = x - ix, z - iz
	local ux = fx * fx * (3 - 2 * fx)
	local uz = fz * fz * (3 - 2 * fz)
	local hx0 = perm[(ix % 256) + 1]
	local hx1 = perm[((ix + 1) % 256) + 1]
	local zi0, zi1 = (iz % 256) + 1, ((iz + 1) % 256) + 1
	local a = values[perm[hx0 + zi0] + 1]
	local b = values[perm[hx1 + zi0] + 1]
	local c = values[perm[hx0 + zi1] + 1]
	local d = values[perm[hx1 + zi1] + 1]
	local top = a + (b - a) * ux
	local bottom = c + (d - c) * ux
	return top + (bottom - top) * uz
end

-- Fractal noise, roughly in [-1, 1] (rarely beyond). Octaves are rotated to hide the lattice.
local function fbm(x: number, z: number, octaves: number): number
	local sum, amp, norm = 0, 1, 0
	local cx, cz = x, z
	for _ = 1, octaves do
		sum += vnoise(cx, cz) * amp
		norm += amp
		amp *= 0.5
		cx, cz = (cx * 0.8 - cz * 0.6) * 2.03 + 17.3, (cx * 0.6 + cz * 0.8) * 2.03 - 9.1
	end
	return sum / norm * 1.6
end
Terrain.noise = fbm

-------------------------------------------------------------------------------
-- Fast plot distance (same result as WorldLayout.distanceToPlot, no CFrame math)
-------------------------------------------------------------------------------
type PlotRec = { x: number, z: number, c: number, s: number }
local plotRecs: { PlotRec } = {}
for _, plot in WorldLayout.PLOTS do
	table.insert(plotRecs, { x = plot.center.X, z = plot.center.Z, c = math.cos(plot.yaw), s = math.sin(plot.yaw) })
end

local function plotDistance(x: number, z: number): number
	local best = math.huge
	for _, p in plotRecs do
		local dx, dz = x - p.x, z - p.z
		-- Quick reject: anything further than the claim's diagonal plus margin.
		if abs(dx) < best + PLOT_HALF * 1.42 and abs(dz) < best + PLOT_HALF * 1.42 then
			local ax = abs(p.c * dx - p.s * dz)
			local az = abs(p.s * dx + p.c * dz)
			local d: number
			if ax < PLOT_HALF and az < PLOT_HALF then
				d = -min(PLOT_HALF - ax, PLOT_HALF - az)
			else
				local qx, qz = max(ax - PLOT_HALF, 0), max(az - PLOT_HALF, 0)
				d = sqrt(qx * qx + qz * qz)
			end
			if d < best then
				best = d
			end
		end
	end
	return best
end

-------------------------------------------------------------------------------
-- Creek index: distance to the water edge plus arc length along the creek
-------------------------------------------------------------------------------
type CSeg = { ax: number, az: number, bx: number, bz: number, s0: number, len: number }
local CREEK_CELL = 64
local creekGrid: { [number]: { CSeg } } = {}
local creekSegs: { CSeg } = {}
local creekLength = 0
local function cellKey(ix: number, iz: number): number
	return (ix + 1000) * 4096 + (iz + 1000)
end
do
	local pts = WorldLayout.CREEK
	for i = 1, #pts - 1 do
		local a, b = pts[i], pts[i + 1]
		local len = (b - a).Magnitude
		if len > 1e-4 then
			local seg: CSeg = { ax = a.X, az = a.Y, bx = b.X, bz = b.Y, s0 = creekLength, len = len }
			table.insert(creekSegs, seg)
			creekLength += len
			local pad = 4
			for ix = floor((min(a.X, b.X) - pad) / CREEK_CELL), floor((max(a.X, b.X) + pad) / CREEK_CELL) do
				for iz = floor((min(a.Y, b.Y) - pad) / CREEK_CELL), floor((max(a.Y, b.Y) + pad) / CREEK_CELL) do
					local k = cellKey(ix, iz)
					local bucket = creekGrid[k]
					if not bucket then
						bucket = {}
						creekGrid[k] = bucket
					end
					table.insert(bucket, seg)
				end
			end
		end
	end
end

-- Returns (distance to the water edge, negative in the water; arc length of the
-- nearest point; nearest segment). Searches up to `range` studs.
local function creekQuery(x: number, z: number, range: number): (number, number, CSeg?)
	local best, bestS, bestSeg = math.huge, 0, nil
	local cx, cz = floor(x / CREEK_CELL), floor(z / CREEK_CELL)
	local r = ceil(range / CREEK_CELL)
	for ix = cx - r, cx + r do
		for iz = cz - r, cz + r do
			local bucket = creekGrid[cellKey(ix, iz)]
			if bucket then
				for _, sg in bucket do
					local abx, abz = sg.bx - sg.ax, sg.bz - sg.az
					local t = clamp01(((x - sg.ax) * abx + (z - sg.az) * abz) / (sg.len * sg.len))
					local dx, dz = x - (sg.ax + abx * t), z - (sg.az + abz * t)
					local d2 = dx * dx + dz * dz
					if d2 < best then
						best, bestS, bestSeg = d2, sg.s0 + sg.len * t, sg
					end
				end
			end
		end
	end
	if bestSeg == nil then
		return math.huge, 0, nil
	end
	return sqrt(best) - CREEK_HALF, bestS, bestSeg
end

-- Point and flow direction on the creek at arc length s.
local function creekPointAt(s: number): (Vector2, Vector2)
	for _, sg in creekSegs do
		if s <= sg.s0 + sg.len then
			local t = clamp01((s - sg.s0) / sg.len)
			local dir = Vector2.new(sg.bx - sg.ax, sg.bz - sg.az) / sg.len
			return Vector2.new(sg.ax + (sg.bx - sg.ax) * t, sg.az + (sg.bz - sg.az) * t), dir
		end
	end
	local last = creekSegs[#creekSegs]
	return Vector2.new(last.bx, last.bz), Vector2.new(last.bx - last.ax, last.bz - last.az) / last.len
end

-- Coarse distance fields (16-stud grid, filled lazily, bilinear) for the wide,
-- smooth blend weights; exact queries are only made close to a feature.
local function coarseField(query: (number, number) -> number, cellSize: number?): (number, number) -> number
	local FIELD_CELL = cellSize or 16
	local cache: { [number]: number } = {}
	local function at(ix: number, iz: number): number
		local k = cellKey(ix, iz)
		local v = cache[k]
		if v == nil then
			v = min(query(ix * FIELD_CELL, iz * FIELD_CELL), 400)
			cache[k] = v
		end
		return v :: number
	end
	return function(x: number, z: number): number
		local fx, fz = x / FIELD_CELL, z / FIELD_CELL
		local gx, gz = floor(fx), floor(fz)
		fx -= gx
		fz -= gz
		local a, b = at(gx, gz), at(gx + 1, gz)
		local c, d = at(gx, gz + 1), at(gx + 1, gz + 1)
		return lerp(lerp(a, b, fx), lerp(c, d, fx), fz)
	end
end
local coarseCreekDistance = coarseField(function(x, z)
	local d = creekQuery(x, z, 192)
	return d
end)
local coarsePathDistance = coarseField(function(x, z)
	return WorldLayout.distanceToPath(x, z, 192)
end)

local function arcOf(p: Vector2): number
	local _, s = creekQuery(p.X, p.Y, 64)
	return s
end

-------------------------------------------------------------------------------
-- Water surface: steps down gently at small riffles from upstream to downstream.
-------------------------------------------------------------------------------
local WATER_TOP = -0.8 -- upstream pool level
local RIFFLE_DROP = 0.7 -- each riffle lowers the water by this much
local RIFFLE_LENGTH = 14 -- the step is eased over this many studs of creek

-- Riffles sit at roughly 1/4, 1/2 and 3/4 of the creek's run through the
-- village, nudged at least 60 studs away from the bridges.
local riffleArcs: { number } = {}
do
	local sIn, sOut = math.huge, -math.huge
	for _, sg in creekSegs do
		local r = sqrt(sg.ax * sg.ax + sg.az * sg.az)
		if r < VILLAGE_RADIUS - 40 then
			sIn = min(sIn, sg.s0)
			sOut = max(sOut, sg.s0 + sg.len)
		end
	end
	if sIn < sOut then
		local bridgeArcs = {}
		for _, b in WorldLayout.BRIDGES do
			table.insert(bridgeArcs, arcOf(b.position))
		end
		for _, f in { 0.22, 0.5, 0.78 } do
			local s = sIn + (sOut - sIn) * f
			for _ = 1, 20 do
				local clash = false
				for _, bs in bridgeArcs do
					if abs(bs - s) < 60 then
						clash = true
						s = if s < bs then bs - 61 else bs + 61
					end
				end
				if not clash then
					break
				end
			end
			table.insert(riffleArcs, s)
		end
		table.sort(riffleArcs)
	end
end

local function waterSurfaceAt(s: number): number
	local level = WATER_TOP
	for _, rs in riffleArcs do
		level -= RIFFLE_DROP * smoothstep(rs - RIFFLE_LENGTH / 2, rs + RIFFLE_LENGTH / 2, s)
	end
	return level
end

-------------------------------------------------------------------------------
-- Height model
-------------------------------------------------------------------------------
-- Village swells: very gentle, at most about +-3 studs.
local function swellAt(x: number, z: number): number
	local n = fbm(x / 230 + 31.7, z / 230 - 12.4, 3) * 2.0 + fbm(x / 90 - 4.2, z / 90 + 8.8, 2) * 0.5
	return math.clamp(n, -3, 3)
end

-- Soft rounded hills beyond the village: rise from the village edge, crest
-- near WORLD_HALF and roll off just past it.
local function hillAt(x: number, z: number, r: number): number
	if r < VILLAGE_RADIUS - 100 then
		return 0
	end
	local warp = fbm(x / 260 - 7.1, z / 260 + 3.3, 2) * 50
	local rr = r + warp
	local rise = smoothstep(VILLAGE_RADIUS - 60, WORLD_HALF - 30, rr)
	if rise <= 0 then
		return 0
	end
	rise = rise ^ 1.35
	local fall = 1 - smoothstep(WORLD_HALF + 10, EDGE_RADIUS + 10, r)
	local crest = 50 + fbm(x / 320 + 2.2, z / 320 - 5.5, 3) * 14 -- 36-64 typical
	local knolls = max(0, fbm(x / 140 + 9.1, z / 140 + 1.7, 2) + 0.2) * 12 -- rounded bumps on top
	return (crest + knolls * rise) * rise * fall
end

-- Both noises are large-scale and smooth, so they are sampled on a cached
-- 8-stud grid and interpolated (identical results every call).
local swellField = coarseField(swellAt, 8)
local hillField = coarseField(function(x, z)
	return hillAt(x, z, sqrt(x * x + z * z))
end, 8)

-- Full evaluation of a column. Returns:
--   height, water level (or nil), plot distance, path distance, creek distance, radius
local function evaluate(x: number, z: number): (number, number?, number, number, number, number)
	local r = sqrt(x * x + z * z)
	local dPlot = plotDistance(x, z)
	local dMarket = r - MARKET_OUTER
	if dPlot < -12 then
		-- Deep inside a plot claim: flat, nothing else nearby matters.
		return 0, nil, dPlot, math.huge, math.huge, r
	end
	local dPath = coarsePathDistance(x, z)
	if dPath < 32 then
		dPath = WorldLayout.distanceToPath(x, z, 64)
	end
	if dMarket < 6 then
		return 0, nil, dPlot, dPath, math.huge, r
	end
	local hillZone = r > VILLAGE_RADIUS - 120
	local dc, s = coarseCreekDistance(x, z), 0
	if dc < 48 then
		dc, s = creekQuery(x, z, 64)
	end

	-- Village swells, fading to exactly 0 near plots, paths, market and creek.
	local h = 0
	local wv = smoothstep(6, 70, dPlot) * smoothstep(4, 46, dPath) * smoothstep(6, 70, dMarket) * smoothstep(BANK, BANK + 40, dc)
	if wv > 0 then
		h = swellField(x, z) * wv
	end

	-- Hills, opening into a soft valley along the creek until near the edge.
	if hillZone then
		local closing = smoothstep(CREEK_FADE_START + 40, WORLD_HALF + 30, r)
		local valley = lerp(smoothstep(BANK + 2, BANK + 130, dc), 1, closing)
		local wh = smoothstep(6, 120, dPlot) * smoothstep(4, 70, dPath) * valley
		if wh > 0 then
			h += hillField(x, z) * wh
		end
	end

	-- Creek channel and banks.
	local water: number? = nil
	if dc < BANK then
		local c = 1 - smoothstep(CREEK_FADE_START, CREEK_FADE_END, r)
		if c > 0 then
			local surf = waterSurfaceAt(s)
			local carved: number
			if dc < 0 then
				local u = clamp01((dc + CREEK_HALF) / CREEK_HALF) -- 0 at the centre line, 1 at the water edge
				local wobble = fbm(x / 18, z / 18, 1) * 0.5
				carved = surf - (1.1 + 3.6 * (1 - u * u)) + wobble * (1 - u)
			else
				carved = lerp(surf - 1.1, h, smoothstep(0, BANK, dc))
			end
			h = lerp(h, carved, c)
			if dc < 0 and h < surf - 0.05 then
				water = surf
			end
		end
	end
	return h, water, dPlot, dPath, dc, r
end

-- Terrain surface height at (x, z). Exactly 0 on plot claims, paths and the
-- market (except where a path crosses the creek: the bridge spans that gap).
function Terrain.groundHeightAt(x: number, z: number): number
	if x * x + z * z > EDGE_RADIUS * EDGE_RADIUS then
		return 0
	end
	local h = evaluate(x, z)
	return h
end

-- True if (x, z) is creek water.
function Terrain.isWater(x: number, z: number): boolean
	local _, w = evaluate(x, z)
	return w ~= nil
end

-- Water surface Y at (x, z), or nil when there is no water.
function Terrain.waterLevelAt(x: number, z: number): number?
	local _, w = evaluate(x, z)
	return w
end

-- Distance to the creek's water edge (negative in the water). Huge if far.
function Terrain.distanceToWater(x: number, z: number): number
	local dc = creekQuery(x, z, 192)
	return dc
end

-- Approximate slope (rise over run) at (x, z).
function Terrain.slopeAt(x: number, z: number): number
	local e = 2
	local hx = Terrain.groundHeightAt(x + e, z) - Terrain.groundHeightAt(x - e, z)
	local hz = Terrain.groundHeightAt(x, z + e) - Terrain.groundHeightAt(x, z - e)
	return sqrt(hx * hx + hz * hz) / (2 * e)
end

function Terrain.roundedDistance(x: number, z: number): number
	return sqrt(x * x + z * z)
end

function Terrain.laneDistance(x: number, z: number): number
	return WorldLayout.distanceToPath(x, z)
end

-- Creek helpers for other builders (stones, reeds, bridges).
Terrain.CREEK_LENGTH = creekLength
Terrain.RIFFLES = {} :: { { position: Vector3, direction: Vector3, arc: number } }
for _, s in riffleArcs do
	local p, d = creekPointAt(s)
	table.insert(Terrain.RIFFLES, { position = Vector3.new(p.X, waterSurfaceAt(s), p.Y), direction = Vector3.new(d.X, 0, d.Y), arc = s })
end
-- Water surface Y and flow direction at the creek point nearest (x, z).
function Terrain.creekFlowAt(x: number, z: number): (number, Vector3)
	local _, s, sg = creekQuery(x, z, 256)
	if not sg then
		return WATER_TOP, Vector3.new(1, 0, 0)
	end
	return waterSurfaceAt(s), Vector3.new(sg.bx - sg.ax, 0, sg.bz - sg.az) / sg.len
end
-- Back-compat with round-1 callers: no ponds, streams or terrain outcrops now.
Terrain.PONDS = {}
Terrain.STREAM = {}
Terrain.OUTCROPS = {}

-------------------------------------------------------------------------------
-- Materials
-------------------------------------------------------------------------------
-- Junction aprons: paths widen a little where they meet another path or the
-- market lane, and at each plot's front gate.
local junctions: { Vector2 } = {}
for _, p in WorldLayout.PATHS do
	table.insert(junctions, p.points[#p.points])
	table.insert(junctions, p.points[1])
end

local function junctionWiden(x: number, z: number): number
	local best = math.huge
	for _, j in junctions do
		local dx, dz = x - j.X, z - j.Y
		local d2 = dx * dx + dz * dz
		if d2 < best then
			best = d2
		end
	end
	return 4 * (1 - smoothstep(0, 24, sqrt(best)))
end

local meadowPatchField = coarseField(function(x, z)
	return fbm(x / 64 - 8.8, z / 64 + 14.2, 3)
end, 8)
local hillPatchField = coarseField(function(x, z)
	return fbm(x / 95 + 12.1, z / 95 - 4.4, 3)
end, 8)

local function materialAt(x: number, z: number, h: number, water: number?, dPlot: number, dPath: number, dc: number, r: number): Enum.Material
	-- Creek bed and banks.
	if dc < BANK + 2 and r < CREEK_FADE_END then
		if dc < 0 then
			local u = (dc + CREEK_HALF) / CREEK_HALF
			if u < 0.55 + fbm(x / 10, z / 10, 1) * 0.15 then
				return M.Mud
			end
			return M.Sand
		end
		local n = fbm(x / 9 + 3.3, z / 9 - 1.1, 2)
		if dc < 1.6 + n * 1.2 then
			return M.Sand
		elseif dc < BANK * 0.75 then
			return if n > 0.15 then M.LeafyGrass else M.Ground
		else
			return if n > -0.3 then M.LeafyGrass else M.Grass
		end
	end
	-- Plot claims and the market interior stay clean Grass (repainted later).
	if dPlot < 2 or r < MARKET_INNER then
		return M.Grass
	end
	-- Sandy dirt paths with soft irregular edges and a leafy edge band.
	if dPath < 12 then
		local edgeNoise = fbm(x / 11 + 5.5, z / 11 + 2.5, 2) * 1.2
		local e = dPath - edgeNoise - junctionWiden(x, z)
		if e < 0 then
			return M.Ground
		elseif e < 2.2 + fbm(x / 7 - 2.1, z / 7 + 6.3, 1) * 0.9 then
			return M.LeafyGrass
		end
	end
	-- Hills: grass with more leafy patches higher up and on slopes.
	if h > 4 then
		local n = hillPatchField(x, z)
		local threshold = 0.5 - smoothstep(4, 60, h) * 0.6
		return if n > threshold then M.LeafyGrass else M.Grass
	end
	-- Meadow: bright Grass broken up by darker soft LeafyGrass patches.
	local n = meadowPatchField(x, z)
	if n > 0.3 then
		return M.LeafyGrass
	end
	return M.Grass
end

-- Terrain material painted at (x, z) by this module (before plots/market repaint).
function Terrain.surfaceMaterialAt(x: number, z: number): Enum.Material
	local h, w, dPlot, dPath, dc, r = evaluate(x, z)
	return materialAt(x, z, h, w, dPlot, dPath, dc, r)
end

-------------------------------------------------------------------------------
-- Creek flow cues (foam flecks drifting downstream, riffle splashes, stones)
-------------------------------------------------------------------------------
local SPARKLES = "rbxasset://textures/particles/sparkles_main.dds"
local FOAM = Color3.fromRGB(255, 255, 255)
local STONE = Color3.fromRGB(150, 150, 176)
local MOSS = Color3.fromRGB(120, 180, 70)

local function carrier(model: Model, name: string, cf: CFrame, size: Vector3): Part
	return Build.part({
		Name = name,
		Size = size,
		CFrame = cf,
		Transparency = 1,
		decor = true,
		Parent = model,
	})
end

local function buildCreekFlow(parent: Instance)
	local model = Build.model("CreekFlow")
	local rng = Random.new(SEED + 7)
	local emitters = 0

	-- Drifting foam flecks every ~40 studs.
	local s = 20
	while s < creekLength do
		local p, d = creekPointAt(s)
		local r = p.Magnitude
		if r < CREEK_FADE_START - 20 and Terrain.isWater(p.X, p.Y) then
			local surf = waterSurfaceAt(s)
			local pos = Vector3.new(p.X, surf + 0.12, p.Y)
			local cf = CFrame.lookAt(pos, pos + Vector3.new(d.X, 0, d.Y))
			local part = carrier(model, "FoamEmitter", cf, Vector3.new(CREEK_HALF * 1.1, 0.2, 3))
			local e = Instance.new("ParticleEmitter")
			e.Name = "Foam"
			e.Texture = SPARKLES
			e.Color = ColorSequence.new(FOAM)
			e.LightEmission = 0.2
			e.LightInfluence = 0.8
			e.Transparency = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 1),
				NumberSequenceKeypoint.new(0.2, 0.72),
				NumberSequenceKeypoint.new(0.75, 0.8),
				NumberSequenceKeypoint.new(1, 1),
			})
			e.Size = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 0.18),
				NumberSequenceKeypoint.new(1, 0.32),
			})
			e.EmissionDirection = Enum.NormalId.Front
			e.Speed = NumberRange.new(2.2, 3.4)
			e.SpreadAngle = Vector2.new(6, 0)
			e.Lifetime = NumberRange.new(3.5, 4.5)
			e.Rate = 2.5
			e.Rotation = NumberRange.new(0, 360)
			e.RotSpeed = NumberRange.new(-20, 20)
			e.Orientation = Enum.ParticleOrientation.FacingCamera
			e.LockedToPart = false
			e.Parent = part
			emitters += 1
		end
		s += 40
	end

	-- Riffles: small white splashes across the step, plus a few smooth stones.
	for _, rf in Terrain.RIFFLES do
		local pos = rf.position
		local dir = rf.direction
		local side = Vector3.new(-dir.Z, 0, dir.X)
		for i = -1, 1 do
			local p = pos + side * (i * CREEK_HALF * 0.55) + Vector3.new(0, 0.1, 0)
			-- Aim mostly up with a downstream lean.
			local cf = CFrame.lookAt(p, p + (dir * 0.6 + Vector3.new(0, 1, 0)).Unit)
			local part = carrier(model, "SplashEmitter", cf, Vector3.new(3, 0.6, 0.6))
			local e = Instance.new("ParticleEmitter")
			e.Name = "Splash"
			e.Texture = SPARKLES
			e.Color = ColorSequence.new(FOAM)
			e.LightEmission = 0.2
			e.LightInfluence = 0.8
			e.Transparency = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 0.55),
				NumberSequenceKeypoint.new(0.6, 0.7),
				NumberSequenceKeypoint.new(1, 1),
			})
			e.Size = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 0.22),
				NumberSequenceKeypoint.new(1, 0.4),
			})
			e.EmissionDirection = Enum.NormalId.Front
			e.Speed = NumberRange.new(2.5, 4.5)
			e.SpreadAngle = Vector2.new(25, 25)
			e.Acceleration = Vector3.new(0, -14, 0)
			e.Lifetime = NumberRange.new(0.5, 0.9)
			e.Rate = 7
			e.Rotation = NumberRange.new(0, 360)
			e.Parent = part
			emitters += 1
		end
		-- Rounded lilac-grey stones breaking the surface at the step.
		for _ = 1, 5 do
			local off = side * rng:NextNumber(-CREEK_HALF * 0.85, CREEK_HALF * 0.85) + dir * rng:NextNumber(-3, 3)
			local d = rng:NextNumber(1.4, 2.6)
			local c = pos + off
			Build.ball({
				Name = "RiffleStone",
				Diameter = d,
				CFrame = CFrame.new(c.X, pos.Y - d * 0.3, c.Z),
				Color = Build.vary(STONE, rng, 0.02, 0.05, 0.06),
				Material = M.SmoothPlastic,
				decor = true,
				Parent = model,
			})
			if rng:NextNumber() < 0.5 then
				Build.ball({
					Name = "Moss",
					Diameter = d * 0.62,
					CFrame = CFrame.new(c.X, pos.Y - d * 0.3 + d * 0.26, c.Z),
					Color = Build.vary(MOSS, rng, 0.02, 0.05, 0.06),
					Material = M.SmoothPlastic,
					decor = true,
					Parent = model,
				})
			end
		end
	end

	model.Parent = parent
	return emitters
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------
Terrain.lastStats = { calls = 0, chunks = 0, voxels = 0, seconds = 0, emitters = 0 }

function Terrain.build(parent: Instance?)
	local t0 = os.clock()
	local terrain = (workspace:FindFirstChildOfClass("Terrain") or (workspace :: any).Terrain) :: Terrain
	local calls, chunks, voxels = 0, 0, 0
	local evalTime, voxelTime = 0, 0
	local lastYield = os.clock()
	local N = CHUNK // VOXEL -- columns per chunk side
	local startC = -ceil(EDGE_RADIUS / CHUNK) * CHUNK

	for cx0 = startC, -startC - CHUNK, CHUNK do
		for cz0 = startC, -startC - CHUNK, CHUNK do
			-- Skip chunks entirely outside the world disc.
			local nx = math.clamp(0, cx0, cx0 + CHUNK)
			local nz = math.clamp(0, cz0, cz0 + CHUNK)
			if nx * nx + nz * nz < EDGE_RADIUS * EDGE_RADIUS then
				-- Pass 1: evaluate every column.
				local tp = os.clock()
				local heights = table.create(N * N, 0)
				local waters = table.create(N * N, false) :: { any }
				local mats = table.create(N * N, M.Air) :: { Enum.Material }
				local present = table.create(N * N, false)
				local hiY, loY = -math.huge, math.huge
				for i = 0, N - 1 do
					local x = cx0 + i * VOXEL + VOXEL / 2
					for k = 0, N - 1 do
						local z = cz0 + k * VOXEL + VOXEL / 2
						local idx = i * N + k + 1
						if x * x + z * z < EDGE_RADIUS * EDGE_RADIUS then
							local h, w, dPlot, dPath, dc, r = evaluate(x, z)
							heights[idx] = h
							waters[idx] = w or false
							mats[idx] = materialAt(x, z, h, w, dPlot, dPath, dc, r)
							present[idx] = true
							hiY = max(hiY, h, w or h)
							loY = min(loY, h)
						end
					end
				end
				if hiY > -math.huge then
					-- Floor: deep enough under the lowest column (and the village floor)
					-- that neighbouring chunks never show a gap.
					local bottom = min(FLOOR_Y, floor((loY - 10) / VOXEL) * VOXEL)
					if loY > 20 then
						bottom = floor((loY - 24) / VOXEL) * VOXEL
					end
					local top = ceil((hiY + 0.01) / VOXEL) * VOXEL + VOXEL
					local ny = (top - bottom) // VOXEL

					evalTime += os.clock() - tp
					tp = os.clock()
					-- Pass 2: voxel arrays [x][y][z].
					local matArr = table.create(N)
					local occArr = table.create(N)
					for i = 1, N do
						local mx = table.create(ny)
						local ox = table.create(ny)
						for j = 1, ny do
							mx[j] = table.create(N, M.Air)
							ox[j] = table.create(N, 0)
						end
						matArr[i] = mx
						occArr[i] = ox
						for k = 1, N do
							local idx = (i - 1) * N + k
							if present[idx] then
								local h = heights[idx]
								local w = waters[idx]
								local mat = mats[idx]
								for j = 1, ny do
									local y0 = bottom + (j - 1) * VOXEL
									if y0 >= h and (not w or y0 >= w) then
										break
									end
									local solid = clamp01((h - y0) / VOXEL)
									if w and w > y0 then
										local wf = clamp01((w - y0) / VOXEL)
										if solid >= 0.5 then
											mx[j][k] = mat
											ox[j][k] = solid
										elseif wf > solid then
											mx[j][k] = M.Water
											ox[j][k] = wf
										elseif solid > 0 then
											mx[j][k] = mat
											ox[j][k] = solid
										end
									elseif solid > 0 then
										mx[j][k] = mat
										ox[j][k] = solid
									end
								end
							end
						end
					end
					local region = Region3.new(Vector3.new(cx0, bottom, cz0), Vector3.new(cx0 + CHUNK, top, cz0 + CHUNK))
					voxelTime += os.clock() - tp
					terrain:WriteVoxels(region, VOXEL, matArr, occArr)
					calls += 1
					chunks += 1
					voxels += N * N * ny
				end
				if os.clock() - lastYield > 0.2 then
					task.wait()
					lastYield = os.clock()
				end
			end
		end
	end

	local emitters = buildCreekFlow(parent or workspace)

	local seconds = os.clock() - t0
	Terrain.lastStats = { calls = calls, chunks = chunks, voxels = voxels, seconds = seconds, emitters = emitters, evalSeconds = evalTime, voxelSeconds = voxelTime }
	print(string.format("[Farmerville] Terrain: %d WriteVoxels calls, %d voxels, %d creek emitters, %.2fs", calls, voxels, emitters, seconds))
end

return Terrain
