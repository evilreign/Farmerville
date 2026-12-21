-- Everything that grows in the Farmerville meadow (round 3).
--
-- Only imported mesh assets are placed (src/shared/Util/Assets.luau): trees,
-- bushes, flowers, grass tufts and rocks made in Blender and imported into
-- ReplicatedStorage.Assets. If a category has not been imported, nothing is
-- placed for it: there is no fallback geometry (no spheres, ever).
--
-- Layout (well spaced trees, about 90-130 in all):
--   * a few landmark oaks at open focal spots near the market and between farms
--   * small loose groves of 2-3 trees in the countryside between plots
--   * single trees along the winding paths, a few by the creek, blossom trees
--     on the market approaches, young trees near some plot corners
--   * an outer ring of woodland round the village edge (inside the boundary)
--     and up on the ring of hills just beyond it, so every side is framed
--   * trees keep apart: each reserves 0.9 x its canopy radius, so canopies
--     at most just touch (no dense clumps)
--   * bushes at tree bases and path edges, flower patches along paths, the
--     creek and the market approaches, sparse single flowers in the meadow
--   * grass tufts scattered sparsely over the meadow
--   * rock groups at grove edges and creek bends
--   * an invisible boundary wall ring
--
-- Output (every placed asset is its own Model, so it can be moved on its own
-- in Studio):
--   <parent>.Nature (Folder)
--     Trees, Bushes, Flowers, Grass, Rocks (Folders of asset Models)
--     Boundary (Folder of invisible wall parts)
--
-- Nothing is placed inside a plot's full 256 x 256 claim (plus a 10-stud
-- margin and the corridor in front of its gate: WorldLayout.inPlotKeepOut),
-- inside the market or within 12 studs of its lane (inMarketKeepOut), on a
-- path or in the creek. Every asset's bounding-box bottom sits on
-- Terrain.groundHeightAt (rocks are sunk a little on purpose); after the
-- terrain is written WorldBuilder snaps everything onto the real surface.
-- Deterministic: fixed seeds.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Build = require(Shared.Util.Build)
local Assets = require(Shared.Util.Assets)
local WorldLayout = require(Shared.Config.WorldLayout)

local Terrain: any = nil
do
	local mod = script.Parent:FindFirstChild("Terrain") or script.Parent:WaitForChild("Terrain", 5)
	if mod then
		local ok, result = pcall(require, mod)
		if ok then
			Terrain = result
		else
			warn("[Nature] could not require Terrain: " .. tostring(result))
		end
	end
end

local Nature = {}

local SEED = 63117
local V3 = Vector3.new
local V2 = Vector2.new
local sqrt, sin, cos, pi = math.sqrt, math.sin, math.cos, math.pi
local min, max, floor = math.min, math.max, math.floor
local TAU = pi * 2
local function clamp01(t: number): number
	return math.clamp(t, 0, 1)
end

local VILLAGE_RADIUS = WorldLayout.VILLAGE_RADIUS
local BOUNDARY_RADIUS = WorldLayout.BOUNDARY_RADIUS
local CREEK_HALF = WorldLayout.CREEK_WIDTH / 2
local MARKET_OUTER = WorldLayout.MARKET_RADIUS + WorldLayout.MARKET_LANE_WIDTH / 2
local CLAIM_HALF = WorldLayout.PLOT_MAX_SIZE / 2
local MEADOW_RADIUS = min(VILLAGE_RADIUS, BOUNDARY_RADIUS - 30)
-- Outer ring of trees (village edge and the hill crests beyond the boundary).
local OUTER_INNER_RADIUS = VILLAGE_RADIUS - 110 -- 570
local OUTER_MAX_RADIUS = WorldLayout.WORLD_HALF - 40 -- 880

-- Sizes (studs tall) from the art brief.
Nature.SIZES = {
	tree = { 26, 44 },
	landmark = { 48, 54 },
	young = { 14, 18 },
	bush = { 4, 8 },
	flower = { 1.5, 2.5 },
	grass = { 1, 2 },
	rock = { 2, 8 },
}
local SIZES = Nature.SIZES

-- Obstacles other builders (Village) can avoid: { x, z, r } per tree trunk/rock.
Nature.OBSTACLES = {} :: { { number } }

-------------------------------------------------------------------------------
-- Ground queries
-------------------------------------------------------------------------------
local function ground(x: number, z: number): number
	if Terrain and Terrain.groundHeightAt then
		local ok, h = pcall(Terrain.groundHeightAt, x, z)
		if ok and type(h) == "number" then
			return h
		end
	end
	return WorldLayout.GROUND_Y
end

local function inWater(x: number, z: number): boolean
	if WorldLayout.distanceToCreek(x, z, 40) < 0 then
		return true
	end
	if Terrain and Terrain.isWater then
		local ok, w = pcall(Terrain.isWater, x, z)
		if ok and w then
			return true
		end
	end
	return false
end

-- Lowest ground under a disc of radius r (5 samples): used to sink wide
-- assets on slopes so no side floats.
local function lowGround(x: number, z: number, r: number): number
	local g = ground(x, z)
	if r <= 0.5 then
		return g
	end
	local low = g
	for i = 0, 3 do
		local a = i * pi / 2 + pi / 4
		low = min(low, ground(x + cos(a) * r, z + sin(a) * r))
	end
	return low
end

local function nearBridge(x: number, z: number, r: number): boolean
	for _, b in WorldLayout.BRIDGES do
		local dx, dz = x - b.position.X, z - b.position.Y
		if dx * dx + dz * dz < r * r then
			return true
		end
	end
	return false
end

local SPAWN_POS = WorldLayout.SPAWN_CFRAME.Position
local function nearSpawn(x: number, z: number, r: number): boolean
	local dx, dz = x - SPAWN_POS.X, z - SPAWN_POS.Z
	return dx * dx + dz * dz < r * r
end

-- Clearance test. m = margin from plots/market/paths; creekMin = minimum
-- distance from the creek's water edge (defaults to past the bank).
local function clear(x: number, z: number, m: number, creekMin: number?): boolean
	if x * x + z * z > MEADOW_RADIUS * MEADOW_RADIUS then
		return false
	end
	if WorldLayout.distanceToMarket(x, z) < m then
		return false
	end
	if WorldLayout.distanceToPath(x, z, m + 40) < m then
		return false
	end
	local cm = creekMin or (m + WorldLayout.CREEK_BANK)
	if WorldLayout.distanceToCreek(x, z, cm + 40) < cm then
		return false
	end
	if (WorldLayout.distanceToPlot(x, z)) < m then
		return false
	end
	-- Plot claims (+ margin and front approach) and the market (+ margin)
	-- are kept completely free of nature.
	if WorldLayout.inKeepOut(x, z, 0) then
		return false
	end
	if nearSpawn(x, z, 14 + m) or nearBridge(x, z, 18 + m) then
		return false
	end
	return not inWater(x, z)
end

-------------------------------------------------------------------------------
-- Occupancy grid so trees, bushes and rocks don't overlap
-------------------------------------------------------------------------------
local OCC_CELL = 24
local OCC_MAXR = 16
type Grid = { [number]: { { number } } }
-- Big things (trees, rock groups) and small things (bushes) keep separate
-- grids, so a bush can sit under a canopy but not on a trunk or another bush.
local occ: Grid = {}
local smallOcc: Grid = {}

local function okey(ix: number, iz: number): number
	return ix * 65536 + iz
end

local function gridFree(grid: Grid, x: number, z: number, r: number): boolean
	local reach = r + OCC_MAXR
	local x0, x1 = floor((x - reach) / OCC_CELL), floor((x + reach) / OCC_CELL)
	local z0, z1 = floor((z - reach) / OCC_CELL), floor((z + reach) / OCC_CELL)
	for ix = x0, x1 do
		for iz = z0, z1 do
			local bucket = grid[okey(ix, iz)]
			if bucket then
				for _, o in bucket do
					local dx, dz = x - o[1], z - o[2]
					local rr = r + o[3]
					if dx * dx + dz * dz < rr * rr then
						return false
					end
				end
			end
		end
	end
	return true
end

local function gridAdd(grid: Grid, x: number, z: number, r: number)
	local k = okey(floor(x / OCC_CELL), floor(z / OCC_CELL))
	local bucket = grid[k]
	if not bucket then
		bucket = {}
		grid[k] = bucket
	end
	table.insert(bucket, { x, z, min(r, OCC_MAXR) })
end

local function occFree(x: number, z: number, r: number): boolean
	return gridFree(occ, x, z, r)
end
local function occAdd(x: number, z: number, r: number)
	gridAdd(occ, x, z, r)
end

-------------------------------------------------------------------------------
-- Template picking
-------------------------------------------------------------------------------
local function hasAny(name: string, words: { string }?): boolean
	if not words then
		return false
	end
	local lower = string.lower(name)
	for _, w in words do
		if string.find(lower, string.lower(w), 1, true) then
			return true
		end
	end
	return false
end

-- Picks a template from a category. `want` (any of these substrings) narrows
-- the choice when something matches; `avoid` removes matches when that still
-- leaves something. Returns nil if the category is empty.
local function pickTemplate(category: string, rng: Random, want: { string }?, avoid: { string }?): Instance?
	local list = Assets.list(category)
	if #list == 0 then
		return nil
	end
	if avoid then
		local kept = {}
		for _, t in list do
			if not hasAny(t.Name, avoid) then
				table.insert(kept, t)
			end
		end
		if #kept > 0 then
			list = kept
		end
	end
	if want then
		local wanted = {}
		for _, t in list do
			if hasAny(t.Name, want) then
				table.insert(wanted, t)
			end
		end
		if #wanted > 0 then
			list = wanted
		end
	end
	return list[rng:NextInteger(1, #list)]
end

local function templateMatches(category: string, words: { string }): boolean
	for _, t in Assets.list(category) do
		if hasAny(t.Name, words) then
			return true
		end
	end
	return false
end

-------------------------------------------------------------------------------
-- Placement
-------------------------------------------------------------------------------
local folders: { [string]: Folder } = {}
local counts: { [string]: number } = {}

-- Spawns `template` with its base on the ground at (x, z), `height` studs tall.
-- sink: studs lowered into the ground; spread: footprint radius used to sink
-- on slopes so no edge floats.
local function placeAt(category: string, template: Instance?, x: number, z: number, height: number, rng: Random, sink: number?, spread: number?): Model?
	if not template then
		return nil
	end
	local th = Assets.templateHeight(template)
	local scale = if th > 0 then height / th else 1
	local g = if spread and spread > 0.5 then lowGround(x, z, spread) else ground(x, z)
	local cf = CFrame.new(x, g - (sink or 0), z) * CFrame.Angles(0, rng:NextNumber(0, TAU), 0)
	local ok, model = pcall(Assets.spawn, template, cf, scale, folders[category])
	if not ok then
		warn("[Nature] could not place " .. template.Name .. ": " .. tostring(model))
		return nil
	end
	counts[category] = (counts[category] or 0) + 1
	Build.throttle(25)
	return model
end

-- Tree kinds -> name filters.
local NORMAL_AVOID = { "Young", "Large" }
local TREE_WANT: { [string]: { string }? } = {
	green = { "Broadleaf", "Oak", "Green" },
	autumn = { "Autumn" },
	blossom = { "Blossom", "Cherry" },
	birch = { "Birch" },
	landmark = { "Oak_Large", "Large" },
	young = { "Young" },
}

local function treeTemplate(kind: string, rng: Random): Instance?
	if kind == "landmark" or kind == "young" then
		return pickTemplate("Trees", rng, TREE_WANT[kind], nil)
	end
	-- Green trees never take autumn/blossom/birch variants by accident.
	local avoid = table.clone(NORMAL_AVOID)
	if kind == "green" then
		table.insert(avoid, "Autumn")
		table.insert(avoid, "Blossom")
		table.insert(avoid, "Cherry")
		table.insert(avoid, "Birch")
	end
	return pickTemplate("Trees", rng, TREE_WANT[kind], avoid)
end

local function canopyRadius(kind: string, height: number): number
	if kind == "landmark" then
		return height * 0.42
	elseif kind == "young" then
		return height * 0.3
	end
	return height * 0.34
end

-------------------------------------------------------------------------------
-- Polyline walking
-------------------------------------------------------------------------------
-- Calls fn(pos: Vector2, dir: Vector2) at irregular arc-length intervals.
local function walkPolyline(points: { Vector2 }, rng: Random, minGap: number, maxGap: number, fn: (Vector2, Vector2) -> ())
	local nextAt = rng:NextNumber(0, maxGap)
	local acc = 0
	for i = 1, #points - 1 do
		local a, b = points[i], points[i + 1]
		local seg = (b - a).Magnitude
		if seg > 1e-3 then
			local dir = (b - a) / seg
			while nextAt <= acc + seg do
				fn(a + dir * (nextAt - acc), dir)
				nextAt += rng:NextNumber(minGap, maxGap)
			end
			acc += seg
		end
	end
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------
Nature.MAX_TREES = 128
-- Each tree reserves a disc of TREE_SPACING x its canopy radius; two trees
-- stay at least the sum of their discs apart (about one canopy diameter).
local TREE_SPACING = 0.9
-- Trees reserved for the outer ring round the village edge and hills.
Nature.OUTER_TREES = 48

function Nature.build(parent: Instance?): Folder
	table.clear(occ)
	table.clear(smallOcc)
	table.clear(counts)
	table.clear(Nature.OBSTACLES)
	local root = parent or workspace
	local old = root:FindFirstChild("Nature")
	if old then
		old:Destroy()
	end
	local nature = Build.folder("Nature")
	for _, name in { "Trees", "Bushes", "Flowers", "Grass", "Rocks" } do
		folders[name] = Build.folder(name, nature)
	end
	local boundaryG = Build.folder("Boundary", nature)
	-- Parent early so anything that looks at the world while it grows finds it.
	nature.Parent = root

	local haveTrees = Assets.has("Trees")
	local haveBushes = Assets.has("Bushes")
	local haveFlowers = Assets.has("Flowers")
	local haveGrass = Assets.has("Grass")
	local haveRocks = Assets.has("Rocks")
	local hasBlossom = templateMatches("Trees", { "Blossom", "Cherry" })
	local hasAutumn = templateMatches("Trees", { "Autumn" })
	local hasBirch = templateMatches("Trees", { "Birch" })

	local treeCount = 0
	local section = "landmark"
	local bySection: { [string]: number } = {}
	local byKind: { [string]: number } = {}
	local treeSites: { { x: number, z: number, R: number, H: number } } = {}

	-- Tries to grow a tree at (x, z). creekTree allows the trunk on the bank.
	local function tryTree(rng: Random, x: number, z: number, kind: string, H: number, creekTree: boolean?): boolean
		if not haveTrees or treeCount >= Nature.MAX_TREES then
			return false
		end
		local R = canopyRadius(kind, H)
		local trunkClear = if kind == "landmark" then 10 elseif kind == "young" then 4 else 6
		if not clear(x, z, trunkClear, if creekTree then 3 else nil) then
			return false
		end
		-- Keep canopies off plot land (and its margin) and the market.
		if WorldLayout.inPlotKeepOut(x, z, R * 0.7) or WorldLayout.inMarketKeepOut(x, z, R * 0.6) then
			return false
		end
		-- Spread out: neighbouring canopies may only just touch.
		if not occFree(x, z, R * TREE_SPACING) then
			return false
		end
		if kind == "autumn" and not hasAutumn then
			kind = "green"
		elseif kind == "blossom" and not hasBlossom then
			kind = "green"
		elseif kind == "birch" and not hasBirch then
			kind = "green"
		end
		local model = placeAt("Trees", treeTemplate(kind, rng), x, z, H, rng, 0.1, 0)
		if not model then
			return false
		end
		model:SetAttribute("FootprintRadius", R)
		occAdd(x, z, R * TREE_SPACING)
		gridAdd(smallOcc, x, z, if kind == "landmark" then 4 else 2.2)
		table.insert(Nature.OBSTACLES, { x, z, if kind == "landmark" then 4 else 2.5 })
		treeCount += 1
		bySection[section] = (bySection[section] or 0) + 1
		byKind[kind] = (byKind[kind] or 0) + 1
		table.insert(treeSites, { x = x, z = z, R = R, H = H })
		return true
	end

	local function normalHeight(rng: Random): number
		return rng:NextNumber(SIZES.tree[1], SIZES.tree[2])
	end

	local function pickKind(rng: Random, x: number, z: number): string
		local r = rng:NextNumber()
		if WorldLayout.distanceToMarket(x, z) < 160 and r < 0.3 then
			return "blossom"
		end
		if r < 0.1 then
			return "autumn"
		elseif r < 0.22 then
			return "birch"
		elseif r < 0.25 then
			return "blossom"
		end
		return "green"
	end

	-- Plots sorted by angle round the market (neighbours are adjacent).
	local plotsByAngle = table.clone(WorldLayout.PLOTS)
	table.sort(plotsByAngle, function(a, b)
		return math.atan2(a.center.X, a.center.Z) < math.atan2(b.center.X, b.center.Z)
	end)

	---------------------------------------------------------------------------
	-- 1. Landmark oaks: two near the market approaches, two between farms.
	---------------------------------------------------------------------------
	if haveTrees then
		local rng = Random.new(SEED + 1)
		local placed = 0
		local a0 = rng:NextNumber(0, TAU)
		for i = 0, 47 do
			if placed >= 2 then
				break
			end
			local a = a0 + i * TAU / 48 * 11
			local H = rng:NextNumber(SIZES.landmark[1], SIZES.landmark[2])
			local R = canopyRadius("landmark", H)
			local rr = MARKET_OUTER + R * 0.8 + rng:NextNumber(14, 30)
			if clear(sin(a) * rr, cos(a) * rr, R * 0.6) and tryTree(rng, sin(a) * rr, cos(a) * rr, "landmark", H) then
				placed += 1
			end
		end
		local focal = 0
		for _ = 1, 600 do
			if focal >= 2 then
				break
			end
			local a = rng:NextNumber(0, TAU)
			local r = rng:NextNumber(220, 520)
			local x, z = sin(a) * r, cos(a) * r
			local H = rng:NextNumber(SIZES.landmark[1], SIZES.landmark[2])
			if clear(x, z, 34) and tryTree(rng, x, z, "landmark", H) then
				focal += 1
			end
		end
	end

	---------------------------------------------------------------------------
	-- 2. Small groves in the countryside between neighbouring plots.
	---------------------------------------------------------------------------
	local groveCentres: { Vector2 } = {}
	section = "groves"
	if haveTrees then
		local rng = Random.new(SEED + 2)
		local n = #plotsByAngle
		for i = 1, n do
			local a, b = plotsByAngle[i], plotsByAngle[i % n + 1]
			local mid = (a.center + b.center) / 2
			local found: Vector2? = nil
			for _ = 1, 160 do
				local x = mid.X + rng:NextNumber(-70, 70)
				local z = mid.Z + rng:NextNumber(-70, 70)
				if clear(x, z, 24) then
					found = V2(x, z)
					break
				end
			end
			if found then
				table.insert(groveCentres, found)
			end
		end
		-- One extra grove inward of every other plot pair, nearer the market.
		for i = 1, n, 2 do
			local a, b = plotsByAngle[i], plotsByAngle[i % n + 1]
			local mid = (a.center + b.center) / 2 * 0.62
			for _ = 1, 120 do
				local x = mid.X + rng:NextNumber(-50, 50)
				local z = mid.Z + rng:NextNumber(-50, 50)
				local far = true
				for _, c in groveCentres do
					if (c - V2(x, z)).Magnitude < 110 then
						far = false
						break
					end
				end
				if far and clear(x, z, 22) then
					table.insert(groveCentres, V2(x, z))
					break
				end
			end
		end
		-- One autumn grove as an accent; the rest are mixed.
		local autumnIndex = if #groveCentres > 0 then rng:NextInteger(1, #groveCentres) else 0
		for gi, c in groveCentres do
			local want = rng:NextInteger(2, 3)
			local autumnGrove = gi == autumnIndex
			local grown = 0
			for _ = 1, want * 6 do
				if grown >= want then
					break
				end
				local ang = rng:NextNumber(0, TAU)
				local r = if grown == 0 then rng:NextNumber(0, 4) else rng:NextNumber(24, 40)
				local x, z = c.X + cos(ang) * r, c.Y + sin(ang) * r
				local kind = if autumnGrove and rng:NextNumber() < 0.7 then "autumn" else pickKind(rng, x, z)
				local H = if grown == 0 then rng:NextNumber(38, SIZES.tree[2]) else normalHeight(rng)
				if tryTree(rng, x, z, kind, H) then
					grown += 1
				end
			end
		end
	end

	---------------------------------------------------------------------------
	-- 6. Young trees by some plot corners, outside the claim.
	---------------------------------------------------------------------------
	section = "plotCorners"
	if haveTrees then
		local rng = Random.new(SEED + 6)
		for _, plot in WorldLayout.PLOTS do
			local corners = { { 1, 1 }, { -1, 1 }, { 1, -1 }, { -1, -1 } }
			rng:Shuffle(corners)
			local got = 0
			for _, cn in corners do
				if got >= 1 then
					break
				end
				local push = rng:NextNumber(13, 20)
				local w = plot.cframe:PointToWorldSpace(V3(cn[1] * (CLAIM_HALF + push), 0, cn[2] * (CLAIM_HALF + push)))
				if tryTree(rng, w.X, w.Z, "young", rng:NextNumber(SIZES.young[1], SIZES.young[2])) then
					got += 1
				end
			end
		end
	end
	---------------------------------------------------------------------------
	-- 3. Single trees along the winding paths (irregular, open gaps between).
	---------------------------------------------------------------------------
	section = "paths"
	if haveTrees then
		local rng = Random.new(SEED + 3)
		for _, p in WorldLayout.PATHS do
			walkPolyline(p.points, rng, 60, 95, function(pos: Vector2, dir: Vector2)
				if rng:NextNumber() < 0.25 then
					return -- an open gap
				end
				local perp = V2(-dir.Y, dir.X)
				local s = if rng:NextNumber() < 0.5 then 1 else -1
				local off = p.width / 2 + rng:NextNumber(9, 15)
				local q = pos + perp * (s * off) + dir * rng:NextNumber(-5, 5)
				tryTree(rng, q.X, q.Y, pickKind(rng, q.X, q.Y), normalHeight(rng))
			end)
		end
	end

	---------------------------------------------------------------------------
	-- 4. Blossom trees on the market approaches (between the paths).
	---------------------------------------------------------------------------
	section = "market"
	if haveTrees then
		local rng = Random.new(SEED + 4)
		local placed = 0
		local a0 = rng:NextNumber(0, TAU)
		for i = 0, 29 do
			if placed >= 6 then
				break
			end
			local a = a0 + i * TAU / 30 + rng:NextNumber(-0.05, 0.05)
			local H = rng:NextNumber(26, 32)
			local rr = MARKET_OUTER + WorldLayout.MARKET_KEEP_OUT + rng:NextNumber(10, 20)
			if tryTree(rng, sin(a) * rr, cos(a) * rr, if hasBlossom then "blossom" else "green", H) then
				placed += 1
			end
		end
	end

	---------------------------------------------------------------------------
	-- 5. A few trees by the creek (birches where we have them).
	---------------------------------------------------------------------------
	section = "creek"
	local creekBends: { Vector2 } = {}
	if haveTrees or haveRocks then
		local rng = Random.new(SEED + 5)
		local creekTrees = 0
		walkPolyline(WorldLayout.CREEK, rng, 70, 120, function(pos: Vector2, dir: Vector2)
			if pos.Magnitude > MEADOW_RADIUS - 20 or nearBridge(pos.X, pos.Y, 30) then
				return
			end
			local perp = V2(-dir.Y, dir.X)
			local s = if rng:NextNumber() < 0.5 then 1 else -1
			local q = pos + perp * (s * (CREEK_HALF + rng:NextNumber(8, 12)))
			table.insert(creekBends, pos + perp * (-s * (CREEK_HALF + rng:NextNumber(3, 5))))
			local kind = if rng:NextNumber() < 0.45 then "birch" elseif rng:NextNumber() < 0.2 then "autumn" else "green"
			if creekTrees < 8 and rng:NextNumber() < 0.6 and tryTree(rng, q.X, q.Y, kind, rng:NextNumber(28, 40), true) then
				creekTrees += 1
			end
		end)
	end

	---------------------------------------------------------------------------
	-- 5b. Outer ring: trees round the edge of the village and up on the ring of
	--     hills, in loose pairs and singles (never a regular row), so the
	--     village is framed by woodland from every direction.
	---------------------------------------------------------------------------
	section = "outer"
	if haveTrees then
		local rng = Random.new(SEED + 11)
		local startCount = treeCount
		local budget = Nature.OUTER_TREES
		local function outerClear(x: number, z: number, R: number): boolean
			local r = sqrt(x * x + z * z)
			if r > OUTER_MAX_RADIUS then
				return false
			end
			if WorldLayout.inPlotKeepOut(x, z, R * 0.7) or WorldLayout.inMarketKeepOut(x, z, R) then
				return false
			end
			if WorldLayout.distanceToPath(x, z, 60) < 8 then
				return false
			end
			if WorldLayout.distanceToCreek(x, z, 60) < WorldLayout.CREEK_BANK + 6 or inWater(x, z) then
				return false
			end
			if nearBridge(x, z, 24) or nearSpawn(x, z, 30) then
				return false
			end
			-- Not on steep hillsides (trunks would hang over the slope).
			if Terrain and Terrain.slopeAt then
				local ok, sl = pcall(Terrain.slopeAt, x, z)
				if ok and type(sl) == "number" and sl > 0.55 then
					return false
				end
			end
			return occFree(x, z, R * TREE_SPACING)
		end
		local function growOuter(x: number, z: number, kind: string, H: number): boolean
			if treeCount >= Nature.MAX_TREES or treeCount - startCount >= budget then
				return false
			end
			local R = canopyRadius(kind, H)
			if not outerClear(x, z, R) then
				return false
			end
			if kind == "autumn" and not hasAutumn then
				kind = "green"
			elseif kind == "birch" and not hasBirch then
				kind = "green"
			elseif kind == "blossom" and not hasBlossom then
				kind = "green"
			end
			local model = placeAt("Trees", treeTemplate(kind, rng), x, z, H, rng, 0.1, 0)
			if not model then
				return false
			end
			model:SetAttribute("FootprintRadius", R)
			occAdd(x, z, R * TREE_SPACING)
			gridAdd(smallOcc, x, z, 2.2)
			table.insert(Nature.OBSTACLES, { x, z, 2.5 })
			treeCount += 1
			bySection[section] = (bySection[section] or 0) + 1
			byKind[kind] = (byKind[kind] or 0) + 1
			table.insert(treeSites, { x = x, z = z, R = R, H = H })
			return true
		end
		local function outerKind(): string
			local roll = rng:NextNumber()
			return if roll < 0.18 then "autumn" elseif roll < 0.32 then "birch" else "green"
		end
		-- Two bands: the village edge just inside the boundary, and the hill
		-- crests just outside it (seen from everywhere, never reached).
		local bands = {
			{ r0 = OUTER_INNER_RADIUS, r1 = BOUNDARY_RADIUS - 14, share = 0.6 },
			{ r0 = BOUNDARY_RADIUS + 12, r1 = OUTER_MAX_RADIUS, share = 0.4 },
		}
		for _, band in bands do
			local want = floor(budget * band.share + 0.5)
			local got = 0
			local slots = want * 2
			local a0 = rng:NextNumber(0, TAU)
			for i = 0, slots - 1 do
				if got >= want then
					break
				end
				-- Evenly round the ring with jitter, so there are no bare sides.
				local a = a0 + (i + rng:NextNumber(-0.35, 0.35)) / slots * TAU
				for _ = 1, 6 do
					local r = rng:NextNumber(band.r0, band.r1)
					local x, z = sin(a) * r, cos(a) * r
					local H = rng:NextNumber(SIZES.tree[1], SIZES.tree[2]) * (if band.r0 > BOUNDARY_RADIUS then 1.1 else 1)
					if growOuter(x, z, outerKind(), H) then
						got += 1
						-- Sometimes a companion tree nearby (a loose pair).
						if rng:NextNumber() < 0.35 then
							local ca = rng:NextNumber(0, TAU)
							local cr = rng:NextNumber(26, 40)
							if growOuter(x + cos(ca) * cr, z + sin(ca) * cr, outerKind(), normalHeight(rng)) then
								got += 1
							end
						end
						break
					end
				end
			end
		end
	end

	task.wait()

	---------------------------------------------------------------------------
	-- 7. Bushes: at tree bases, along path edges and by plot corners.
	---------------------------------------------------------------------------
	local function tryBush(rng: Random, x: number, z: number, h: number?, margin: number?): boolean
		if not haveBushes then
			return false
		end
		local H = h or rng:NextNumber(SIZES.bush[1], SIZES.bush[2])
		local r = H * 0.6
		if not clear(x, z, margin or 1.5) or not gridFree(smallOcc, x, z, r * 0.7) then
			return false
		end
		local m = placeAt("Bushes", pickTemplate("Bushes", rng), x, z, H, rng, 0, r)
		if m then
			gridAdd(smallOcc, x, z, r * 0.7)
			return true
		end
		return false
	end
	if haveBushes then
		local rng = Random.new(SEED + 7)
		for _, t in treeSites do
			local n = if rng:NextNumber() < 0.75 then rng:NextInteger(1, 2) else 0
			for _ = 1, n do
				for _ = 1, 6 do
					local a = rng:NextNumber(0, TAU)
					local r = rng:NextNumber(3, 6) + t.H * 0.05
					if tryBush(rng, t.x + cos(a) * r, t.z + sin(a) * r) then
						break
					end
				end
			end
		end
		for _, p in WorldLayout.PATHS do
			walkPolyline(p.points, rng, 38, 70, function(pos: Vector2, dir: Vector2)
				local perp = V2(-dir.Y, dir.X)
				local s = if rng:NextNumber() < 0.5 then 1 else -1
				local q = pos + perp * (s * (p.width / 2 + rng:NextNumber(3.5, 6)))
				tryBush(rng, q.X, q.Y, rng:NextNumber(4, 6), 1)
			end)
		end
		for _, plot in WorldLayout.PLOTS do
			for _, cn in { { 1, 1 }, { -1, 1 }, { 1, -1 }, { -1, -1 } } do
				local n = rng:NextInteger(1, 2)
				for _ = 1, n do
					local w = plot.cframe:PointToWorldSpace(V3(cn[1] * (CLAIM_HALF + rng:NextNumber(9, 15)), 0, cn[2] * (CLAIM_HALF + rng:NextNumber(9, 15))))
					tryBush(rng, w.X, w.Z, nil, 1)
				end
			end
		end
	end
	task.wait()

	---------------------------------------------------------------------------
	-- 8. Rocks: small groups at grove edges and creek bends.
	---------------------------------------------------------------------------
	local rockGroups = 0
	local function rockGroup(rng: Random, x: number, z: number, creekSide: boolean?): boolean
		if not haveRocks then
			return false
		end
		if not clear(x, z, 2, if creekSide then 1 else nil) or not occFree(x, z, 3) then
			return false
		end
		local n = rng:NextInteger(2, 4)
		local placed = 0
		for i = 1, n do
			local H = if i == 1 then rng:NextNumber(4, SIZES.rock[2]) else rng:NextNumber(SIZES.rock[1], 4)
			local a = rng:NextNumber(0, TAU)
			local r = if i == 1 then 0 else rng:NextNumber(H * 0.6 + 2, H + 5)
			local bx, bz = x + cos(a) * r, z + sin(a) * r
			if clear(bx, bz, 1, if creekSide then 0.5 else nil) and occFree(bx, bz, H * 0.4) then
				local m = placeAt("Rocks", pickTemplate("Rocks", rng), bx, bz, H, rng, H * 0.18, H * 0.5)
				if m then
					occAdd(bx, bz, H * 0.45)
					gridAdd(smallOcc, bx, bz, H * 0.45)
					if H >= 4 then
						table.insert(Nature.OBSTACLES, { bx, bz, H * 0.5 })
					end
					placed += 1
				end
			end
		end
		if placed > 0 then
			rockGroups += 1
		end
		return placed > 0
	end
	if haveRocks then
		local rng = Random.new(SEED + 8)
		for _, c in groveCentres do
			for _ = 1, 8 do
				local a = rng:NextNumber(0, TAU)
				local r = rng:NextNumber(26, 36)
				if rockGroup(rng, c.X + cos(a) * r, c.Y + sin(a) * r) then
					break
				end
			end
		end
		for i, b in creekBends do
			if i % 2 == 1 then
				rockGroup(rng, b.X, b.Y, true)
			end
		end
		-- A couple of lone groups in the open meadow between farms.
		local extra = 0
		for _ = 1, 200 do
			if extra >= 4 then
				break
			end
			local a = rng:NextNumber(0, TAU)
			local r = rng:NextNumber(160, MEADOW_RADIUS - 30)
			if clear(sin(a) * r, cos(a) * r, 12) and rockGroup(rng, sin(a) * r, cos(a) * r) then
				extra += 1
			end
		end
	end
	task.wait()

	---------------------------------------------------------------------------
	-- 9. Flowers: patches along paths, the creek and market approaches;
	--    sparse singles in the meadow.
	---------------------------------------------------------------------------
	local flowerPatches = 0
	local function flowerPatch(rng: Random, x: number, z: number, n: number, spread: number, margin: number?)
		if not haveFlowers then
			return
		end
		-- Mostly one variety per patch, the odd different one mixed in.
		local main = pickTemplate("Flowers", rng)
		local any = false
		for i = 1, n do
			local a = rng:NextNumber(0, TAU)
			local r = if i == 1 then 0 else rng:NextNumber(0.8, spread)
			local fx, fz = x + cos(a) * r, z + sin(a) * r
			if clear(fx, fz, margin or 0.6, 1) then
				local t = if rng:NextNumber() < 0.8 then main else pickTemplate("Flowers", rng)
				if placeAt("Flowers", t, fx, fz, rng:NextNumber(SIZES.flower[1], SIZES.flower[2]), rng) then
					any = true
				end
			end
		end
		if any then
			flowerPatches += 1
		end
	end
	if haveFlowers then
		local rng = Random.new(SEED + 9)
		for _, p in WorldLayout.PATHS do
			walkPolyline(p.points, rng, 22, 40, function(pos: Vector2, dir: Vector2)
				local perp = V2(-dir.Y, dir.X)
				local s = if rng:NextNumber() < 0.5 then 1 else -1
				local q = pos + perp * (s * (p.width / 2 + rng:NextNumber(1.5, 4)))
				flowerPatch(rng, q.X, q.Y, rng:NextInteger(3, 5), 2.2)
			end)
		end
		walkPolyline(WorldLayout.CREEK, rng, 30, 55, function(pos: Vector2, dir: Vector2)
			if pos.Magnitude > MEADOW_RADIUS - 20 then
				return
			end
			local perp = V2(-dir.Y, dir.X)
			local s = if rng:NextNumber() < 0.5 then 1 else -1
			local q = pos + perp * (s * (CREEK_HALF + WorldLayout.CREEK_BANK + rng:NextNumber(1, 4)))
			flowerPatch(rng, q.X, q.Y, rng:NextInteger(3, 6), 2.6)
		end)
		-- Market approaches: a ring of patches just outside the market lane.
		local a0 = rng:NextNumber(0, TAU)
		for i = 0, 35 do
			local a = a0 + i * TAU / 36 + rng:NextNumber(-0.04, 0.04)
			local rr = MARKET_OUTER + WorldLayout.MARKET_KEEP_OUT + rng:NextNumber(1.5, 8)
			flowerPatch(rng, sin(a) * rr, cos(a) * rr, rng:NextInteger(3, 6), 2.5)
		end
		-- Around the tree bases and rocks.
		for _, t in treeSites do
			if rng:NextNumber() < 0.5 then
				local a = rng:NextNumber(0, TAU)
				local r = rng:NextNumber(4, 8)
				flowerPatch(rng, t.x + cos(a) * r, t.z + sin(a) * r, rng:NextInteger(2, 4), 2)
			end
		end
		-- Sparse singles in the meadow, denser near the market and paths.
		local singles = 0
		for _ = 1, 900 do
			if singles >= 140 then
				break
			end
			local a = rng:NextNumber(0, TAU)
			local r = sqrt(rng:NextNumber(0.02, 1)) * MEADOW_RADIUS
			local x, z = sin(a) * r, cos(a) * r
			local near = WorldLayout.distanceToPath(x, z, 80)
			if (near < 60 or rng:NextNumber() < 0.35) and clear(x, z, 1) then
				if placeAt("Flowers", pickTemplate("Flowers", rng), x, z, rng:NextNumber(SIZES.flower[1], SIZES.flower[2]), rng) then
					singles += 1
				end
			end
		end
	end
	task.wait()

	---------------------------------------------------------------------------
	-- 10. Grass tufts: sparse over the whole meadow, a little denser near paths
	--     and tree bases; far tufts are larger so they still read at distance.
	---------------------------------------------------------------------------
	local tufts = 0
	if haveGrass then
		local rng = Random.new(SEED + 10)
		local MAX_TUFTS = 520
		for _ = 1, 3000 do
			if tufts >= MAX_TUFTS then
				break
			end
			local a = rng:NextNumber(0, TAU)
			local r = sqrt(rng:NextNumber(0.02, 1)) * MEADOW_RADIUS
			local x, z = sin(a) * r, cos(a) * r
			local near = WorldLayout.distanceToPath(x, z, 60)
			local keep = if near < 30 then 1 else 0.6
			if rng:NextNumber() < keep and clear(x, z, 0.8, 1.5) then
				local far = clamp01((r - 300) / 300)
				local H = rng:NextNumber(SIZES.grass[1], SIZES.grass[2]) * (1 + far * 0.25)
				if placeAt("Grass", pickTemplate("Grass", rng), x, z, min(H, SIZES.grass[2] * 1.2), rng) then
					tufts += 1
				end
			end
		end
		-- Small clumps round tree bases and rocks.
		for _, t in treeSites do
			for _ = 1, rng:NextInteger(1, 3) do
				local a = rng:NextNumber(0, TAU)
				local rr = rng:NextNumber(2.5, 6)
				local x, z = t.x + cos(a) * rr, t.z + sin(a) * rr
				if clear(x, z, 0.5, 1) and placeAt("Grass", pickTemplate("Grass", rng), x, z, rng:NextNumber(SIZES.grass[1], SIZES.grass[2]), rng) then
					tufts += 1
				end
			end
		end
	end

	---------------------------------------------------------------------------
	-- Boundary: invisible collision wall ring.
	---------------------------------------------------------------------------
	do
		local N = 64
		local seg = 2 * BOUNDARY_RADIUS * sin(pi / N) + 2
		for i = 0, N - 1 do
			local a = (i + 0.5) / N * TAU
			local x, z = sin(a) * BOUNDARY_RADIUS, cos(a) * BOUNDARY_RADIUS
			local g = ground(x, z)
			Build.part({
				Name = "Wall",
				Size = V3(seg, 260, 4),
				CFrame = CFrame.lookAt(V3(x, g + 110, z), V3(0, g + 110, 0)),
				Transparency = 1,
				CanCollide = true,
				CanQuery = false,
				CastShadow = false,
				Parent = boundaryG,
			})
		end
	end

	Nature.stats = {
		trees = treeCount,
		treesBySection = bySection,
		treesByKind = byKind,
		groves = #groveCentres,
		bushes = counts.Bushes or 0,
		rocks = counts.Rocks or 0,
		rockGroups = rockGroups,
		flowers = counts.Flowers or 0,
		flowerPatches = flowerPatches,
		grassTufts = tufts,
		assetsImported = {
			Trees = haveTrees,
			Bushes = haveBushes,
			Flowers = haveFlowers,
			Grass = haveGrass,
			Rocks = haveRocks,
		},
	}
	if not (haveTrees or haveBushes or haveFlowers or haveGrass or haveRocks) then
		print("[Nature] no vegetation assets in ReplicatedStorage.Assets yet; the meadow is bare until they are imported")
	end
	return nature
end

return Nature
