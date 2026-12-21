--!native
-- Meadow terrain for the Farmerville starting world (round 3: small 6-plot map).
--
-- Layout comes from Shared.Config.WorldLayout:
--   * Inside VILLAGE_RADIUS (680) the meadow is level at Y = 0 with very gentle
--     swells and dips (at most about 3 studs) that fade smoothly to exactly 0
--     near plot claims, paths and the market.
--   * Plot claims (distanceToPlot < 6), paths (distanceToPath < 4) and the market
--     (distanceToMarket < 6) are exactly flat with the surface at Y = 0.
--   * The market floor is painted here too, in the same voxel pass (no
--     later Fill* calls): the plaza inside MARKET_INNER_RADIUS is one clean
--     material (Brick, tinted warm by Atmosphere), the lane round it is pale
--     Cobblestone, and the paving breaks up into the sandy dirt paths just
--     outside the lane. Every voxel down from Y = 0 is solid, so the plaza is
--     exactly flush with the meadow and the paths.
--   * Just beyond the village a soft ring of rounded green hills (about 35-60
--     studs) frames the view, cresting near WORLD_HALF (920). No terrain beyond
--     EDGE_RADIUS (950).
--   * There is no water and nothing is carved out of the meadow.
--   * Ground cover: most of the village is LeafyGrass (no grass blades), with
--     irregular soft patches of Grass (the only material that grows blades,
--     about 30% of the open meadow). Both are coloured the same soft bright
--     green by Atmosphere, so patches blend without a colour edge. Paths are
--     sandy Ground with a LeafyGrass edge band.
--
-- Every height comes from one deterministic function (Terrain.groundHeightAt),
-- usable straight after require, before build. The world is written with
-- Terrain:WriteVoxels in 128-stud chunks with fractional occupancy, so flat
-- ground sits exactly at Y = 0 and slopes are smooth. build() does not depend on
-- the game running (works from a Studio Edit-mode bake).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local WorldLayout = require(ReplicatedStorage.Shared.Config.WorldLayout)

local Terrain = {}

local floor, ceil, abs, max, min, sqrt = math.floor, math.ceil, math.abs, math.max, math.min, math.sqrt
local M = Enum.Material

local SEED = 52817
local VILLAGE_RADIUS = WorldLayout.VILLAGE_RADIUS -- 680
local WORLD_HALF = WorldLayout.WORLD_HALF -- 920
local EDGE_RADIUS = WORLD_HALF + 30 -- 950: no terrain beyond this radius
local PLOT_HALF = WorldLayout.PLOT_MAX_SIZE / 2
local MARKET_OUTER = WorldLayout.MARKET_OUTER_RADIUS -- 70
local MARKET_INNER = WorldLayout.MARKET_INNER_RADIUS -- 58
local LANE_BLEND = 16 -- the paved lane fades into the dirt paths over this many studs
local VOXEL = 4
local CHUNK = 128 -- studs per WriteVoxels chunk side (32 voxels); small chunks keep hill columns tight
local FLOOR_Y = -16 -- bottom of the terrain in the village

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

local function cellKey(ix: number, iz: number): number
	return (ix + 1000) * 4096 + (iz + 1000)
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
local coarsePathDistance = coarseField(function(x, z)
	return WorldLayout.distanceToPath(x, z, 192)
end)

-------------------------------------------------------------------------------
-- Height model
-------------------------------------------------------------------------------
-- Village swells: very gentle, at most about +-3 studs.
local function swellAt(x: number, z: number): number
	local n = fbm(x / 230 + 31.7, z / 230 - 12.4, 3) * 2.0 + fbm(x / 90 - 4.2, z / 90 + 8.8, 2) * 0.5
	return math.clamp(n, -3, 3)
end

-- Soft rounded hills just beyond the village: rise from about VILLAGE_RADIUS,
-- crest near WORLD_HALF and ease down a little toward the terrain's edge (the
-- crest hides the edge from anywhere inside the boundary ring).
local function hillAt(x: number, z: number, r: number): number
	if r < VILLAGE_RADIUS - 90 then
		return 0
	end
	local warp = fbm(x / 180 - 7.1, z / 180 + 3.3, 2) * 36
	local rr = r + warp
	local rise = smoothstep(VILLAGE_RADIUS - 30, WORLD_HALF - 50, rr)
	if rise <= 0 then
		return 0
	end
	rise = rise ^ 1.3
	local fall = 1 - 0.45 * smoothstep(WORLD_HALF, EDGE_RADIUS + 20, r)
	local crest = 44 + fbm(x / 220 + 2.2, z / 220 - 5.5, 3) * 12 -- ~32-56 typical
	local knolls = max(0, fbm(x / 100 + 9.1, z / 100 + 1.7, 2) + 0.2) * 10 -- rounded bumps on top
	return (crest + knolls * rise) * rise * fall
end

-- Both noises are large-scale and smooth, so they are sampled on a cached
-- 8-stud grid and interpolated (identical results every call).
local swellField = coarseField(swellAt, 8)
local hillField = coarseField(function(x, z)
	return hillAt(x, z, sqrt(x * x + z * z))
end, 8)

-- Full evaluation of a column. Returns:
--   height, plot distance, path distance, radius
local function evaluate(x: number, z: number): (number, number, number, number)
	local r = sqrt(x * x + z * z)
	local dPlot = plotDistance(x, z)
	local dMarket = r - MARKET_OUTER
	if dPlot < -12 then
		-- Deep inside a plot claim: flat, nothing else nearby matters.
		return 0, dPlot, math.huge, r
	end
	local dPath = coarsePathDistance(x, z)
	if dPath < 32 then
		dPath = WorldLayout.distanceToPath(x, z, 64)
	end
	if dMarket < 6 then
		return 0, dPlot, dPath, r
	end

	-- Village swells, fading to exactly 0 near plots, paths and the market.
	local h = 0
	local wv = smoothstep(6, 70, dPlot) * smoothstep(4, 46, dPath) * smoothstep(6, 70, dMarket)
	if wv > 0 then
		h = swellField(x, z) * wv
	end

	-- Hills just beyond the village.
	if r > VILLAGE_RADIUS - 100 then
		local wh = smoothstep(6, 120, dPlot) * smoothstep(4, 70, dPath)
		if wh > 0 then
			h += hillField(x, z) * wh
		end
	end
	return h, dPlot, dPath, r
end

-- Terrain surface height at (x, z). Exactly 0 on plot claims, paths and the
-- market.
function Terrain.groundHeightAt(x: number, z: number): number
	if x * x + z * z > EDGE_RADIUS * EDGE_RADIUS then
		return 0
	end
	local h = evaluate(x, z)
	return h
end

-- Approximate slope (rise over run) at (x, z).
function Terrain.slopeAt(x: number, z: number): number
	local e = 2
	local hx = Terrain.groundHeightAt(x + e, z) - Terrain.groundHeightAt(x - e, z)
	local hz = Terrain.groundHeightAt(x, z + e) - Terrain.groundHeightAt(x, z - e)
	return sqrt(hx * hx + hz * hz) / (2 * e)
end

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

-- Grass (blade) patches: a broad soft noise broken up by a finer one, so the
-- patches have irregular, organic outlines. GRASS_THRESHOLD is tuned so about
-- 30% of the open meadow grows blades.
local GRASS_THRESHOLD = 0.22
local grassPatchField = coarseField(function(x, z)
	return fbm(x / 70 - 8.8, z / 70 + 14.2, 3) + fbm(x / 22 + 3.1, z / 22 - 6.7, 2) * 0.3
end, 8)

-- The market floor: one clean plaza material (no edge ring, no blending
-- into the lane) and a pale paved lane round it.
Terrain.PLAZA_MATERIAL = M.Brick
Terrain.LANE_MATERIAL = M.Cobblestone

local function materialAt(x: number, z: number, h: number, dPlot: number, dPath: number, r: number): Enum.Material
	if r < MARKET_INNER then
		return Terrain.PLAZA_MATERIAL
	elseif r < MARKET_OUTER then
		return Terrain.LANE_MATERIAL
	end
	-- Plot claims: plain LeafyGrass (PlotService repaints them).
	if dPlot < 2 then
		return M.LeafyGrass
	end
	-- Sandy dirt paths with soft irregular edges and a LeafyGrass edge band.
	if dPath < 12 then
		local edgeNoise = fbm(x / 11 + 5.5, z / 11 + 2.5, 2) * 1.2
		local e = dPath - edgeNoise - junctionWiden(x, z)
		if e < 0 then
			-- Just outside the paved lane the paving breaks up into the sandy
			-- dirt paths over LANE_BLEND studs.
			if r < MARKET_OUTER + LANE_BLEND then
				local t = smoothstep(MARKET_OUTER, MARKET_OUTER + LANE_BLEND, r)
				local n = fbm(x / 6 + 11.3, z / 6 - 4.7, 2) * 0.5 + 0.5
				if n > t then
					return Terrain.LANE_MATERIAL
				end
			end
			return M.Ground
		elseif e < 2.2 + fbm(x / 7 - 2.1, z / 7 + 6.3, 1) * 0.9 then
			return M.LeafyGrass
		end
	end
	-- Hills: no blades (far away, cheap).
	if h > 4 or r > VILLAGE_RADIUS then
		return M.LeafyGrass
	end
	-- Open meadow: LeafyGrass with irregular soft Grass patches, kept off the
	-- immediate path edges and plot claim borders.
	if dPath > 5 and dPlot > 6 and grassPatchField(x, z) > GRASS_THRESHOLD then
		return M.Grass
	end
	return M.LeafyGrass
end

-- Terrain material painted at (x, z) by this module (before plots repaint).
function Terrain.surfaceMaterialAt(x: number, z: number): Enum.Material
	local h, dPlot, dPath, r = evaluate(x, z)
	return materialAt(x, z, h, dPlot, dPath, r)
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------
Terrain.lastStats = { calls = 0, chunks = 0, voxels = 0, seconds = 0 }

function Terrain.build(_parent: Instance?)
	local t0 = os.clock()
	local terrain = (workspace:FindFirstChildOfClass("Terrain") or (workspace :: any).Terrain) :: Terrain
	local calls, chunks, voxels = 0, 0, 0
	local evalTime, voxelTime = 0, 0
	local lastYield = os.clock()
	local N = CHUNK // VOXEL -- columns per chunk side
	local startC = -ceil(EDGE_RADIUS / CHUNK) * CHUNK
	-- Start from empty terrain so a re-bake leaves nothing behind from an older,
	-- larger world.
	terrain:Clear()

	for cx0 = startC, -startC - CHUNK, CHUNK do
		for cz0 = startC, -startC - CHUNK, CHUNK do
			-- Skip chunks entirely outside the world disc.
			local nx = math.clamp(0, cx0, cx0 + CHUNK)
			local nz = math.clamp(0, cz0, cz0 + CHUNK)
			if nx * nx + nz * nz < EDGE_RADIUS * EDGE_RADIUS then
				-- Pass 1: evaluate every column.
				local tp = os.clock()
				local heights = table.create(N * N, 0)
				local mats = table.create(N * N, M.Air) :: { Enum.Material }
				local present = table.create(N * N, false)
				local hiY, loY = -math.huge, math.huge
				for i = 0, N - 1 do
					local x = cx0 + i * VOXEL + VOXEL / 2
					for k = 0, N - 1 do
						local z = cz0 + k * VOXEL + VOXEL / 2
						local idx = i * N + k + 1
						if x * x + z * z < EDGE_RADIUS * EDGE_RADIUS then
							local h, dPlot, dPath, r = evaluate(x, z)
							heights[idx] = h
							mats[idx] = materialAt(x, z, h, dPlot, dPath, r)
							present[idx] = true
							hiY = max(hiY, h)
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
								local mat = mats[idx]
								for j = 1, ny do
									local y0 = bottom + (j - 1) * VOXEL
									if y0 >= h then
										break
									end
									-- Full voxels below the surface; the top one holds
									-- the fraction, so flat ground (h = 0) is whole
									-- voxels up to exactly Y = 0.
									mx[j][k] = mat
									ox[j][k] = clamp01((h - y0) / VOXEL)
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

	local seconds = os.clock() - t0
	Terrain.lastStats = { calls = calls, chunks = chunks, voxels = voxels, seconds = seconds, evalSeconds = evalTime, voxelSeconds = voxelTime }
	print(string.format("[Farmerville] Terrain: %d WriteVoxels calls, %d voxels, %.2fs", calls, voxels, seconds))
end

return Terrain
