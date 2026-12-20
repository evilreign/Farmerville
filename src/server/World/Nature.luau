-- Everything that grows in the Farmerville meadow, in the soft painterly style
-- of the player's reference picture (docs/ART_STYLE.md):
--
--   * Stylized trees: 2-3 slender, gently curving trunks splitting from a small
--     root flare, thin tapering branches, and a big loose canopy of many
--     overlapping leaf clumps coloured by height (deep undersides, mid greens,
--     lime sunlit tops) with small clumps poking out so the outline stays soft.
--     Variants: green broadleaf, autumn orange, pink-white blossom, and big old
--     landmark oaks.
--   * Trees stand in KEY AREAS only: small groves between farms, irregular
--     rows and short avenues along the winding paths, creek-bank trees leaning
--     over the water, landmark oaks near the market, a tree or two by each plot
--     corner, and a sparse, cheap frame on the hill ring.
--   * Round bush clusters (some flowering or with berries), lilac-grey boulders
--     with moss caps, wildflower clusters and soft grass tufts in the meadow,
--     reeds, cattails, ferns and lily pads along the creek.
--   * An invisible boundary wall ring.
--
-- Nothing is placed inside a plot claim, the market, on a path or in the creek
-- (WorldLayout), except creek plants. Everything sits on Terrain.groundHeightAt.
-- Detail parts are decor (no collision, query or shadow); trunks and big
-- boulders collide; only the upper, larger canopy clumps cast shadows.
-- Deterministic: fixed seeds always grow the same meadow.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Build = require(ReplicatedStorage.Shared.Util.Build)
local WorldLayout = require(ReplicatedStorage.Shared.Config.WorldLayout)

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

local SEED = 52031
local M = Enum.Material
local rgb = Color3.fromRGB
local V3 = Vector3.new
local V2 = Vector2.new
local UP = Vector3.yAxis
local sqrt, sin, cos, pi, rad = math.sqrt, math.sin, math.cos, math.pi, math.rad
local min, max, clamp, floor = math.min, math.max, math.clamp, math.floor
local TAU = pi * 2

local VILLAGE_RADIUS = WorldLayout.VILLAGE_RADIUS
local BOUNDARY_RADIUS = WorldLayout.BOUNDARY_RADIUS
local CREEK_HALF = WorldLayout.CREEK_WIDTH / 2
local MARKET_OUTER = WorldLayout.MARKET_RADIUS + WorldLayout.MARKET_LANE_WIDTH / 2

-------------------------------------------------------------------------------
-- Palette (docs/ART_STYLE.md)
-------------------------------------------------------------------------------
local C = {
	trunk = rgb(120, 86, 64),
	trunkDark = rgb(98, 70, 54),
	leafLight = rgb(150, 205, 80),
	leafMid = rgb(104, 172, 64),
	leafDeep = rgb(62, 124, 52),
	leafSun = rgb(176, 220, 96),
	autumnLight = rgb(246, 176, 64),
	autumnMid = rgb(240, 150, 50),
	autumnDeep = rgb(226, 110, 40),
	autumnSun = rgb(252, 200, 90),
	blossomLight = rgb(255, 228, 236),
	blossomMid = rgb(246, 186, 206),
	blossomDeep = rgb(222, 150, 178),
	blossomSun = rgb(255, 242, 246),
	rock = rgb(150, 150, 176),
	rockDark = rgb(128, 128, 156),
	moss = rgb(120, 180, 70),
	stem = rgb(96, 150, 62),
	grass = rgb(128, 190, 70),
	grassLight = rgb(160, 210, 90),
	reed = rgb(126, 168, 78),
	reedDry = rgb(196, 184, 120),
	cattail = rgb(128, 86, 58),
	lily = rgb(92, 160, 70),
	fern = rgb(84, 150, 62),
}

local FLOWER_COLOURS = {
	rgb(250, 248, 240), -- white
	rgb(255, 220, 90), -- yellow
	rgb(246, 170, 200), -- pink
	rgb(190, 160, 230), -- lilac
	rgb(232, 110, 100), -- soft red
	rgb(130, 190, 240), -- sky blue
}
local FLOWER_CENTRE = rgb(255, 206, 70)

type Palette = { deep: Color3, mid: Color3, light: Color3, sun: Color3 }
local PALETTES: { [string]: Palette } = {
	green = { deep = C.leafDeep, mid = C.leafMid, light = C.leafLight, sun = C.leafSun },
	oak = { deep = C.leafDeep, mid = C.leafMid, light = C.leafLight, sun = C.leafSun },
	autumn = { deep = C.autumnDeep, mid = C.autumnMid, light = C.autumnLight, sun = C.autumnSun },
	blossom = { deep = C.blossomDeep, mid = C.blossomMid, light = C.blossomLight, sun = C.blossomSun },
}

-------------------------------------------------------------------------------
-- Ground queries (Terrain is rebuilt by another module; fall back gracefully)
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

local function waterLevel(x: number, z: number): number
	if Terrain and Terrain.waterLevelAt then
		local ok, l = pcall(Terrain.waterLevelAt, x, z)
		if ok and type(l) == "number" then
			return l
		end
	end
	return -1.5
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

-- Clearance test. m = margin from plots/market/paths; creekMin = minimum
-- distance from the creek's water edge (defaults to past the bank).
local function clear(x: number, z: number, m: number, creekMin: number?): boolean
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
	return true
end

-------------------------------------------------------------------------------
-- Occupancy grid so trees, bushes and rocks don't overlap
-------------------------------------------------------------------------------
local OCC_CELL = 24
local OCC_MAXR = 16
local occ: { [number]: { { number } } } = {}

local function okey(ix: number, iz: number): number
	return ix * 65536 + iz
end

local function occFree(x: number, z: number, r: number): boolean
	local reach = r + OCC_MAXR
	local x0, x1 = floor((x - reach) / OCC_CELL), floor((x + reach) / OCC_CELL)
	local z0, z1 = floor((z - reach) / OCC_CELL), floor((z + reach) / OCC_CELL)
	for ix = x0, x1 do
		for iz = z0, z1 do
			local bucket = occ[okey(ix, iz)]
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

local function occAdd(x: number, z: number, r: number)
	local k = okey(floor(x / OCC_CELL), floor(z / OCC_CELL))
	local bucket = occ[k]
	if not bucket then
		bucket = {}
		occ[k] = bucket
	end
	table.insert(bucket, { x, z, min(r, OCC_MAXR) })
end

-------------------------------------------------------------------------------
-- Small geometry helpers
-------------------------------------------------------------------------------
local function lerpColor(a: Color3, b: Color3, t: number): Color3
	return a:Lerp(b, clamp(t, 0, 1))
end

local function bezier(p0: Vector3, p1: Vector3, p2: Vector3, t: number): Vector3
	local u = 1 - t
	return p0 * (u * u) + p1 * (2 * u * t) + p2 * (t * t)
end

local function decorBall(parent: Instance, pos: Vector3, d: number, color: Color3, material: Enum.Material?): Part
	return Build.ball({
		Name = "Ball",
		Diameter = d,
		CFrame = CFrame.new(pos),
		Color = color,
		Material = material or M.SmoothPlastic,
		decor = true,
		Parent = parent,
	})
end

-- A cylinder from a to b, extended by `overlap` studs at b so chained
-- segments meet without a visible gap.
local function limb(parent: Instance, a: Vector3, b: Vector3, d: number, color: Color3, solid: boolean, overlap: number?): Part
	local dir = b - a
	if dir.Magnitude < 1e-3 then
		dir = UP * 0.01
	end
	local bb = b + dir.Unit * (overlap or 0)
	local p = Build.cylinderBetween(a, bb, d, {
		Name = "Limb",
		Color = color,
		Material = M.SmoothPlastic,
		decor = not solid,
		Parent = parent,
	})
	if solid then
		p.CastShadow = true
	end
	return p
end

-- A tapering blade (grass, reed leaf, fern frond): a thin wedge whose point is
-- at the top, rotated by yaw and tilted outward by tilt radians.
local function blade(parent: Instance, base: Vector3, yaw: number, tilt: number, length: number, width: number, color: Color3)
	local cf = CFrame.new(base) * CFrame.Angles(0, yaw, 0) * CFrame.Angles(-tilt, 0, 0) * CFrame.new(0, length / 2, 0)
	return Build.wedge({
		Name = "Blade",
		Size = V3(0.1, length, width),
		CFrame = cf,
		Color = color,
		Material = M.SmoothPlastic,
		decor = true,
		Parent = parent,
	})
end

-------------------------------------------------------------------------------
-- Trees
-------------------------------------------------------------------------------
export type TreeOptions = {
	kind: string?, -- "green" | "autumn" | "blossom" | "oak"
	height: number?, -- studs (green 28-45, oak 45-60)
	lean: Vector3?, -- horizontal offset of the canopy from the base (studs)
	simple: boolean?, -- cheap far-away version
	seed: number?,
	rng: Random?,
	name: string?,
}

-- Canopy radius for a given kind and height (placement uses this to keep
-- canopies out of plot claims).
local function canopyRadius(kind: string, height: number): number
	if kind == "oak" then
		return height * 0.5
	end
	return height * 0.34
end
Nature.canopyRadius = canopyRadius

-- Builds one stylized tree with its base at `base` (on the ground). Returns the Model.
function Nature.buildTree(parent: Instance?, base: Vector3, opts: TreeOptions?): Model
	local o: TreeOptions = opts or {}
	local kind = o.kind or "green"
	local rng = o.rng or Random.new(o.seed or 1)
	local simple = o.simple == true
	local isOak = kind == "oak"
	local H = o.height or (if isOak then rng:NextNumber(46, 58) else rng:NextNumber(28, 44))
	local lean = o.lean or Vector3.zero
	local pal = PALETTES[kind] or PALETTES.green

	local R = canopyRadius(kind, H) * (if isOak then 1 else rng:NextNumber(0.88, 1.04))
	local Ry = R * (if isOak then 0.56 else rng:NextNumber(0.66, 0.78))
	local cc = base + V3(lean.X, H - Ry, lean.Z) -- canopy centre

	local model = Build.model(o.name or (if isOak then "Oak" else "Tree"))

	local trunkCol = Build.vary(C.trunk, rng, 0.01, 0.05, 0.05)
	local trunkLow = lerpColor(trunkCol, C.trunkDark, 0.5)

	-- Root flare: a half-sunk dome and a few roots spreading into the ground.
	local nT = if isOak then 1 elseif simple then rng:NextInteger(1, 2) else rng:NextInteger(2, 3)
	local d0 = if isOak then H * 0.085 elseif nT == 1 then H * 0.058 else H * 0.042
	local flareD = d0 * (if nT > 1 then 2.2 else 1.7)
	local dome = Build.ball({
		Name = "Flare",
		Diameter = flareD,
		CFrame = CFrame.new(base + V3(0, -flareD * 0.18, 0)),
		Color = trunkLow,
		Parent = model,
	})
	dome.CastShadow = false
	local baseAng = rng:NextNumber(0, TAU)
	if not simple then
		local nR = if isOak then 5 else 3
		for i = 1, nR do
			local a = baseAng + (i + rng:NextNumber(-0.3, 0.3)) * TAU / nR + 0.4
			local dir = V3(cos(a), 0, sin(a))
			local top = base + UP * (d0 * 0.9) + dir * (d0 * 0.2)
			local foot = base + dir * (flareD * rng:NextNumber(0.7, 1.0)) - UP * (d0 * 0.15)
			limb(model, top, foot, d0 * rng:NextNumber(0.38, 0.5), trunkLow, false, d0 * 0.1)
		end
	end

	-- Trunks: each a bezier curve split into tapering cylinders.
	local anchors: { Vector3 } = {}
	local segs = if simple then 2 else 3
	for i = 1, nT do
		local ai = baseAng + (i - 1) * TAU / nT + rng:NextNumber(-0.35, 0.35)
		local out = V3(cos(ai), 0, sin(ai))
		local start = base + out * (if nT > 1 then d0 * 0.35 else 0)
		local topY = if isOak then -Ry * 0.35 else -Ry * 0.2 + rng:NextNumber(-0.12, 0.12) * Ry
		if i > 1 then
			topY -= rng:NextNumber(0, 0.12) * H
		end
		local top = cc + out * (R * (if nT > 1 then rng:NextNumber(0.22, 0.38) else 0.05)) + V3(0, topY, 0)
		local side = V3(-out.Z, 0, out.X) * rng:NextNumber(-1, 1) * R * 0.12
		local ctrl = start:Lerp(top, 0.45) + out * (R * (if isOak then 0.05 else rng:NextNumber(0.12, 0.3))) + side
		local pts = {}
		for k = 0, segs do
			local p = bezier(start, ctrl, top, k / segs)
			if k > 0 and k < segs then
				p += V3(rng:NextNumber(-0.4, 0.4), 0, rng:NextNumber(-0.4, 0.4))
			end
			pts[k + 1] = p
		end
		local diam = {}
		for k = 0, segs do
			diam[k + 1] = d0 * (1 - 0.62 * k / segs) * (if i > 1 then 0.9 else 1)
		end
		for k = 1, segs do
			local col = lerpColor(trunkLow, trunkCol, (k - 1) / segs + 0.3)
			limb(model, pts[k], pts[k + 1], (diam[k] + diam[k + 1]) / 2, col, true, diam[k + 1] * 0.25)
			if k < segs and (not simple) and k == 1 then
				local j = decorBall(model, pts[k + 1], (diam[k] + diam[k + 1]) / 2 * 1.02, col)
				j.Name = "Joint"
			end
		end

		-- Branches reaching up and out into the canopy.
		local nb = if isOak then 6 elseif simple then 1 elseif nT == 3 then rng:NextInteger(1, 2) else rng:NextInteger(1, 3)
		for j = 1, nb do
			local fromK = if isOak then segs + 1 else (if j % 2 == 1 then segs else segs + 1)
			local from = pts[fromK]
			local bd = diam[fromK] * (if isOak then 0.75 else 0.62)
			local ba = if isOak then ai + j * TAU / nb + rng:NextNumber(-0.3, 0.3) else ai + rng:NextNumber(-1.3, 1.3)
			local bout = V3(cos(ba), 0, sin(ba))
			local tip = cc + bout * (R * rng:NextNumber(0.5, 0.78)) + UP * (Ry * rng:NextNumber(-0.2, 0.35))
			if simple then
				limb(model, from, tip, bd, trunkCol, false, 0)
			else
				local mid = from:Lerp(tip, 0.5) + UP * ((tip - from).Magnitude * 0.12)
				limb(model, from, mid, bd, trunkCol, isOak, bd * 0.3)
				limb(model, mid, tip, bd * 0.6, trunkCol, false, 0)
			end
			table.insert(anchors, tip)
		end
		if simple then
			table.insert(anchors, top)
		end
	end

	-- Canopy: many overlapping leaf clumps.
	type Clump = { pos: Vector3, d: number, core: boolean? }
	local clumps: { Clump } = {}
	table.insert(clumps, { pos = cc - UP * (Ry * 0.12), d = min(R, Ry) * 1.75, core = true })
	for _, a in anchors do
		table.insert(clumps, { pos = a + rng:NextUnitVector() * (R * 0.1), d = R * (if simple then rng:NextNumber(0.8, 1.0) else rng:NextNumber(0.55, 0.78)) })
		if (not simple) and rng:NextNumber() < 0.4 then
			table.insert(clumps, { pos = a + rng:NextUnitVector() * (R * 0.25), d = R * rng:NextNumber(0.4, 0.55) })
		end
	end
	local nFill = if simple then rng:NextInteger(3, 5) elseif isOak then rng:NextInteger(20, 26) else rng:NextInteger(7, 10)
	local phase = rng:NextNumber(0, TAU)
	for idx = 0, nFill - 1 do
		local y = 1 - (idx + 0.5) / nFill * 1.55
		local r = sqrt(max(0, 1 - y * y))
		local phi = idx * 2.39996 + phase
		local f = rng:NextNumber(0.6, 0.84)
		local pos = cc + V3(cos(phi) * r * R * f, y * Ry * f, sin(phi) * r * R * f)
		table.insert(clumps, { pos = pos, d = R * rng:NextNumber(0.46, 0.66) * (if simple then 1.2 else 1) })
	end
	local nPoke = if simple then 0 elseif isOak then rng:NextInteger(6, 9) else rng:NextInteger(3, 5)
	for _ = 1, nPoke do
		local phi = rng:NextNumber(0, TAU)
		local y = rng:NextNumber(-0.25, 0.85)
		local r = sqrt(max(0, 1 - y * y))
		local f = rng:NextNumber(0.96, 1.08)
		table.insert(clumps, { pos = cc + V3(cos(phi) * r * R * f, y * Ry * f, sin(phi) * r * R * f), d = R * rng:NextNumber(0.2, 0.32) })
	end

	local bottom = cc.Y - Ry
	local shadowCount = 0
	for _, c in clumps do
		local t = clamp((c.pos.Y - bottom) / (2 * Ry) + rng:NextNumber(-0.08, 0.08), 0, 1)
		local col: Color3
		if c.core then
			col = lerpColor(pal.deep, pal.mid, 0.25)
		elseif t < 0.45 then
			col = lerpColor(pal.deep, pal.mid, t / 0.45)
		elseif t < 0.8 then
			col = lerpColor(pal.mid, pal.light, (t - 0.45) / 0.35)
		else
			col = lerpColor(pal.light, pal.sun, (t - 0.8) / 0.2)
		end
		if kind == "blossom" and t < 0.32 and rng:NextNumber() < 0.55 then
			col = lerpColor(C.leafDeep, C.leafMid, rng:NextNumber())
		end
		col = Build.vary(col, rng, 0.012, 0.05, 0.05)
		local ball = decorBall(model, c.pos, c.d, col)
		ball.Name = "Leaves"
		local casts
		if simple then
			casts = c.core == true
		else
			casts = (not c.core) and t > 0.5 and c.d > R * 0.4
		end
		if casts then
			ball.CastShadow = true
			shadowCount += 1
		end
	end
	if shadowCount == 0 and not simple then
		-- Always cast at least a soft canopy shadow from the core.
		for _, p in model:GetChildren() do
			if p.Name == "Leaves" then
				(p :: BasePart).CastShadow = true
				break
			end
		end
	end

	model.WorldPivot = CFrame.new(base)
	if parent then
		model.Parent = parent
	end
	return model
end

-------------------------------------------------------------------------------
-- Bushes, rocks, flowers, grass, creek plants
-------------------------------------------------------------------------------
local BUSH_DOTS = {
	berry = { rgb(214, 70, 82), rgb(170, 60, 120) },
	pink = { rgb(246, 170, 200), rgb(255, 214, 228) },
	white = { rgb(252, 250, 244), rgb(255, 238, 200) },
	yellow = { rgb(255, 220, 90), rgb(255, 236, 150) },
}
local BUSH_DOT_KINDS = { "berry", "pink", "white", "yellow" }

-- A soft round bush cluster. size ~ 2.5-6 studs. dots: nil | "berry" | "pink" | "white" | "yellow"
local function bush(parent: Instance, rng: Random, x: number, z: number, size: number, dots: string?)
	local g = ground(x, z)
	local model = Build.model("Bush", parent)
	local n = clamp(floor(size * 0.9 + rng:NextInteger(1, 3)), 3, 7)
	local dark = Build.vary(lerpColor(C.leafDeep, C.leafMid, rng:NextNumber(0.2, 0.7)), rng, 0.01, 0.05, 0.05)
	local light = Build.vary(lerpColor(C.leafMid, C.leafLight, rng:NextNumber(0.3, 0.9)), rng, 0.01, 0.05, 0.05)
	local balls: { { pos: Vector3, d: number } } = {}
	for i = 1, n do
		local d, ox, oz
		if i == 1 then
			d, ox, oz = size, 0, 0
		else
			local a = rng:NextNumber(0, TAU)
			local r = size * rng:NextNumber(0.3, 0.55)
			d = size * rng:NextNumber(0.5, 0.8)
			ox, oz = cos(a) * r, sin(a) * r
		end
		local pos = V3(x + ox, g + d * 0.32, z + oz)
		local t = clamp((pos.Y + d * 0.5 - g) / (size * 0.95), 0, 1)
		local ball = decorBall(model, pos, d, Build.vary(lerpColor(dark, light, t), rng, 0.008, 0.03, 0.04))
		ball.Name = "Leaves"
		if i == 1 and size >= 3.5 then
			ball.CastShadow = true
		end
		table.insert(balls, { pos = pos, d = d })
	end
	if dots then
		local cols = BUSH_DOTS[dots] or BUSH_DOTS.pink
		local nd = rng:NextInteger(4, 8)
		for _ = 1, nd do
			local b = balls[rng:NextInteger(1, #balls)]
			local dir = rng:NextUnitVector()
			dir = V3(dir.X, math.abs(dir.Y) * 0.8 + 0.25, dir.Z).Unit
			local dd = if dots == "berry" then rng:NextNumber(0.3, 0.42) else rng:NextNumber(0.4, 0.6)
			decorBall(model, b.pos + dir * (b.d * 0.48), dd, Build.vary(cols[rng:NextInteger(1, #cols)], rng, 0.01, 0.05, 0.04)).Name = "Blossom"
		end
	end
	return model
end

-- One rounded lilac-grey boulder with a mossy cap, buried ~20% of its height.
local function boulder(parent: Instance, rng: Random, x: number, z: number, size: number)
	local g = ground(x, z)
	local model = Build.model("Boulder", parent)
	local body = Build.vary(lerpColor(C.rock, C.rockDark, rng:NextNumber(0, 0.5)), rng, 0.01, 0.04, 0.05)
	local c = V3(x, g + size * 0.3, z)
	local main = Build.ball({
		Name = "Rock",
		Diameter = size,
		CFrame = CFrame.new(c),
		Color = body,
		Material = M.Limestone,
		Parent = model,
	})
	main.CanCollide = size >= 3
	main.CanQuery = size >= 3
	main.CastShadow = size >= 4
	-- Moss cap: a slightly smaller ball raised so only its top pokes through.
	decorBall(model, c + UP * (size * 0.2), size * 0.82, Build.vary(C.moss, rng, 0.015, 0.06, 0.05)).Name = "Moss"
	local lumps = if size > 2.5 then rng:NextInteger(1, 2) else 0
	for _ = 1, lumps do
		local a = rng:NextNumber(0, TAU)
		local d = size * rng:NextNumber(0.5, 0.72)
		local p = V3(x + cos(a) * size * 0.38, 0, z + sin(a) * size * 0.38)
		p = V3(p.X, ground(p.X, p.Z) + d * 0.28, p.Z)
		local lump = Build.ball({
			Name = "Rock",
			Diameter = d,
			CFrame = CFrame.new(p),
			Color = Build.vary(body, rng, 0.008, 0.03, 0.05),
			Material = M.Limestone,
			Parent = model,
		})
		Build.decor(lump)
		lump.CanCollide = d >= 3
		if rng:NextNumber() < 0.5 then
			decorBall(model, p + UP * (d * 0.2), d * 0.82, Build.vary(C.moss, rng, 0.015, 0.06, 0.05)).Name = "Moss"
		end
	end
	return model
end

-- A small group of 2-5 boulders around (x, z). Returns false if it didn't fit.
local function boulderGroup(parent: Instance, rng: Random, x: number, z: number, scale: number, creekMin: number?): boolean
	if not clear(x, z, 6, creekMin) or inWater(x, z) or not occFree(x, z, 4) then
		return false
	end
	local n = rng:NextInteger(2, 5)
	for i = 1, n do
		local size = (if i == 1 then rng:NextNumber(4, 7) else rng:NextNumber(1.4, 3.6)) * scale
		local a = rng:NextNumber(0, TAU)
		local r = if i == 1 then 0 else rng:NextNumber(2.5, 6) * scale
		local bx, bz = x + cos(a) * r, z + sin(a) * r
		if clear(bx, bz, size * 0.5 + 1, creekMin) and not inWater(bx, bz) then
			boulder(parent, rng, bx, bz, size)
			occAdd(bx, bz, size * 0.5)
		end
	end
	return true
end

-- One wildflower. style: "ball" | "disc" | "daisy"
local function flower(parent: Instance, rng: Random, x: number, g: number, z: number, color: Color3)
	local h = rng:NextNumber(0.7, 1.5)
	local tilt = CFrame.Angles(rng:NextNumber(-0.15, 0.15), 0, rng:NextNumber(-0.15, 0.15))
	local baseCF = CFrame.new(x, g - 0.1, z) * tilt
	Build.cylinder({
		Name = "Stem",
		Height = h,
		Diameter = 0.12,
		CFrame = baseCF * CFrame.new(0, h / 2, 0),
		Color = Build.vary(C.stem, rng, 0.01, 0.05, 0.05),
		decor = true,
		Parent = parent,
	})
	local head = (baseCF * CFrame.new(0, h, 0)).Position
	local r = rng:NextNumber()
	if r < 0.45 then
		decorBall(parent, head, rng:NextNumber(0.42, 0.62), color).Name = "Petals"
	else
		Build.cylinder({
			Name = "Petals",
			Height = 0.12,
			Diameter = rng:NextNumber(0.7, 1.0),
			CFrame = CFrame.new(head) * tilt,
			Color = color,
			decor = true,
			Parent = parent,
		})
		if r > 0.8 then
			decorBall(parent, head + UP * 0.06, 0.32, FLOWER_CENTRE).Name = "Centre"
		end
	end
end

-- A cluster of 3-8 wildflowers around (x, z), mostly one or two colours.
local function flowerCluster(parent: Instance, rng: Random, x: number, z: number, n: number, spread: number?)
	local g = ground(x, z)
	local c1 = FLOWER_COLOURS[rng:NextInteger(1, #FLOWER_COLOURS)]
	local c2 = FLOWER_COLOURS[rng:NextInteger(1, #FLOWER_COLOURS)]
	local s = spread or 2
	for _ = 1, n do
		local a = rng:NextNumber(0, TAU)
		local r = rng:NextNumber(0, s)
		local col = if rng:NextNumber() < 0.7 then c1 else c2
		flower(parent, rng, x + cos(a) * r, g, z + sin(a) * r, Build.vary(col, rng, 0.01, 0.05, 0.04))
	end
end

-- A one-part flower dot for the far meadow (reads as a speck of colour).
local function flowerDot(parent: Instance, rng: Random, x: number, z: number)
	local d = rng:NextNumber(0.55, 0.8)
	decorBall(parent, V3(x, ground(x, z) + d * 0.3, z), d, Build.vary(FLOWER_COLOURS[rng:NextInteger(1, #FLOWER_COLOURS)], rng, 0.01, 0.05, 0.04)).Name = "FlowerDot"
end

-- A soft tuft of 2-3 grass blades in a fan.
local function grassTuft(parent: Instance, rng: Random, x: number, z: number)
	local g = ground(x, z) - 0.1
	local n = rng:NextInteger(2, 3)
	local yaw0 = rng:NextNumber(0, TAU)
	local col = Build.vary(lerpColor(C.grass, C.grassLight, rng:NextNumber()), rng, 0.01, 0.05, 0.05)
	for i = 1, n do
		local yaw = yaw0 + (i - 1) * TAU / n + rng:NextNumber(-0.4, 0.4)
		blade(parent, V3(x, g, z), yaw, rng:NextNumber(0.2, 0.45), rng:NextNumber(1.3, 2.2), rng:NextNumber(0.4, 0.6), Build.vary(col, rng, 0.006, 0.03, 0.05))
	end
end

-- A fern: 5-7 fronds radiating from a small centre.
local function fern(parent: Instance, rng: Random, x: number, z: number)
	local g = ground(x, z) - 0.05
	local model = Build.model("Fern", parent)
	local n = rng:NextInteger(5, 7)
	local yaw0 = rng:NextNumber(0, TAU)
	local col = Build.vary(C.fern, rng, 0.01, 0.05, 0.05)
	for i = 1, n do
		blade(model, V3(x, g, z), yaw0 + i * TAU / n + rng:NextNumber(-0.2, 0.2), rng:NextNumber(0.8, 1.1), rng:NextNumber(2.2, 3.2), rng:NextNumber(0.6, 0.8), Build.vary(col, rng, 0.006, 0.04, 0.06))
	end
end

-- Reeds and cattails at the water's edge.
local function reedClump(parent: Instance, rng: Random, x: number, z: number)
	local g = ground(x, z)
	local wl = waterLevel(x, z)
	local model = Build.model("Reeds", parent)
	local n = rng:NextInteger(4, 7)
	for _ = 1, n do
		local a = rng:NextNumber(0, TAU)
		local r = rng:NextNumber(0, 1.6)
		local bx, bz = x + cos(a) * r, z + sin(a) * r
		local bottom = g - 0.2
		local top = max(bottom + rng:NextNumber(3, 5), wl + rng:NextNumber(2.5, 4))
		local tipLean = V3(rng:NextNumber(-0.5, 0.5), 0, rng:NextNumber(-0.5, 0.5))
		local col = lerpColor(C.reed, C.reedDry, rng:NextNumber(0, 0.35))
		limb(model, V3(bx, bottom, bz), V3(bx, top, bz) + tipLean, rng:NextNumber(0.16, 0.22), Build.vary(col, rng, 0.01, 0.04, 0.05), false, 0)
	end
	local nc = rng:NextInteger(1, 3)
	for _ = 1, nc do
		local a = rng:NextNumber(0, TAU)
		local bx, bz = x + cos(a) * 0.8, z + sin(a) * 0.8
		local bottom = g - 0.2
		local top = max(bottom + rng:NextNumber(3.8, 5.2), wl + 3.2)
		limb(model, V3(bx, bottom, bz), V3(bx, top, bz), 0.16, Build.vary(C.reed, rng, 0.01, 0.04, 0.05), false, 0)
		Build.cylinder({
			Name = "Cattail",
			Height = 1.2,
			Diameter = 0.45,
			CFrame = CFrame.new(bx, top - 0.9, bz),
			Color = Build.vary(C.cattail, rng, 0.01, 0.04, 0.05),
			decor = true,
			Parent = model,
		})
	end
end

local function lilyPads(parent: Instance, rng: Random, x: number, z: number)
	local model = Build.model("LilyPads", parent)
	local n = rng:NextInteger(3, 6)
	for _ = 1, n do
		local a = rng:NextNumber(0, TAU)
		local r = rng:NextNumber(0, 3.5)
		local px, pz = x + cos(a) * r, z + sin(a) * r
		if WorldLayout.distanceToCreek(px, pz, 40) < -1.8 then
			local wl = waterLevel(px, pz)
			local d = rng:NextNumber(1.6, 3)
			Build.cylinder({
				Name = "Pad",
				Height = 0.12,
				Diameter = d,
				CFrame = CFrame.new(px, wl + 0.07, pz),
				Color = Build.vary(C.lily, rng, 0.012, 0.05, 0.06),
				decor = true,
				Parent = model,
			})
			if rng:NextNumber() < 0.25 then
				decorBall(model, V3(px + d * 0.15, wl + 0.3, pz), 0.6, if rng:NextNumber() < 0.6 then C.blossomMid else rgb(252, 250, 244)).Name = "LilyFlower"
			end
		end
	end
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

local function allPaths(): { { points: { Vector2 }, width: number } }
	local list = {}
	for _, p in WorldLayout.PATHS do
		table.insert(list, { points = p.points, width = p.width })
	end
	table.insert(list, { points = WorldLayout.MARKET_RING, width = WorldLayout.MARKET_LANE_WIDTH })
	return list
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------
function Nature.build(parent: Instance?)
	table.clear(occ)
	local nature = Build.model("Nature")
	local treesG = Build.model("Trees", nature)
	local bushesG = Build.model("Bushes", nature)
	local rocksG = Build.model("Boulders", nature)
	local flowersG = Build.model("Flowers", nature)
	local grassG = Build.model("GrassTufts", nature)
	local creekG = Build.model("Creekside", nature)
	local boundaryG = Build.model("Boundary", nature)

	local treeCount = 0
	local section = "landmark"
	local bySection: { [string]: number } = {}
	local treeSites: { { x: number, z: number, R: number, kind: string } } = {}

	-- Tries to grow a tree at (x, z). lean = horizontal canopy offset.
	-- creekTree = true allows the trunk on the creek bank.
	local function tryTree(rng: Random, x: number, z: number, kind: string, height: number, lean: Vector3?, creekTree: boolean?, simple: boolean?): boolean
		local R = canopyRadius(kind, height)
		local lv = lean or Vector3.zero
		local trunkClear = if kind == "oak" then 10 else 6
		if creekTree then
			if not clear(x, z, trunkClear, 3) then
				return false
			end
		elseif not clear(x, z, trunkClear) then
			return false
		end
		if inWater(x, z) then
			return false
		end
		local cx, cz = x + lv.X, z + lv.Z
		if (WorldLayout.distanceToPlot(cx, cz)) < R + 3 then
			return false
		end
		if WorldLayout.distanceToMarket(cx, cz) < R + 3 then
			return false
		end
		if WorldLayout.distanceToPath(cx, cz, R + 40) < R * 0.55 then
			return false
		end
		if not occFree(x, z, R * 0.45) then
			return false
		end
		local g = ground(x, z)
		local seed = floor(x * 7.31 + z * 13.17) + SEED
		Nature.buildTree(treesG, V3(x, g, z), {
			kind = kind,
			height = height,
			lean = lv,
			simple = simple,
			rng = Random.new(seed),
		})
		occAdd(x, z, R * 0.45)
		treeCount += 1
		bySection[section] = (bySection[section] or 0) + 1
		table.insert(treeSites, { x = x, z = z, R = R, kind = kind })
		Build.throttle(4)
		return true
	end

	local function pickKind(rng: Random, x: number, z: number): string
		local r = rng:NextNumber()
		if WorldLayout.distanceToMarket(x, z) < 260 and r < 0.3 then
			return "blossom"
		end
		if r < 0.15 then
			return "autumn"
		end
		if r < 0.19 then
			return "blossom"
		end
		return "green"
	end

	---------------------------------------------------------------------------
	-- 1. Landmark oaks near the market lane and at a few focal spots.
	---------------------------------------------------------------------------
	do
		local rng = Random.new(SEED + 1)
		local placed = 0
		local start = rng:NextNumber(0, TAU)
		for i = 0, 35 do
			if placed >= 3 then
				break
			end
			local a = start + i * TAU / 36 * 7 -- hop around the ring
			local H = rng:NextNumber(50, 58)
			local R = canopyRadius("oak", H)
			local rr = MARKET_OUTER + R + rng:NextNumber(6, 14)
			if tryTree(rng, sin(a) * rr, cos(a) * rr, "oak", H) then
				placed += 1
			end
		end
		-- Focal oaks: the open spots farthest from everything inside the village.
		local focal = 0
		for _ = 1, 400 do
			if focal >= 4 then
				break
			end
			local a = rng:NextNumber(0, TAU)
			local r = sqrt(rng:NextNumber(0.08, 0.8)) * VILLAGE_RADIUS
			local x, z = sin(a) * r, cos(a) * r
			local H = rng:NextNumber(46, 56)
			local R = canopyRadius("oak", H)
			if clear(x, z, R + 20) and tryTree(rng, x, z, "oak", H) then
				focal += 1
			end
		end
	end

	---------------------------------------------------------------------------
	-- 2. Groves of 3-6 trees in the countryside between farms.
	---------------------------------------------------------------------------
	local groveCentres: { Vector2 } = {}
	section = "groves"
	do
		local rng = Random.new(SEED + 2)
		local MAX_GROVES = 17
		for _ = 1, 5000 do
			if #groveCentres >= MAX_GROVES then
				break
			end
			local a = rng:NextNumber(0, TAU)
			local r = sqrt(rng:NextNumber(0.03, 1)) * (VILLAGE_RADIUS - 40)
			local x, z = sin(a) * r, cos(a) * r
			local dp = WorldLayout.distanceToPlot(x, z)
			-- Between farms, near where players walk (not out in empty meadow).
			local near = min(dp, WorldLayout.distanceToPath(x, z, 160))
			if dp > 34 and near < 130 and clear(x, z, 26) then
				local ok = true
				for _, c in groveCentres do
					if (c - V2(x, z)).Magnitude < 125 then
						ok = false
						break
					end
				end
				if ok then
					table.insert(groveCentres, V2(x, z))
				end
			end
		end
		for gi, c in groveCentres do
			local n = rng:NextInteger(3, 5)
			local autumnGrove = rng:NextNumber() < 0.15
			local grown = 0
			for _ = 1, n * 4 do
				if grown >= n then
					break
				end
				local a = rng:NextNumber(0, TAU)
				local r = if grown == 0 then rng:NextNumber(0, 4) else rng:NextNumber(10, 28)
				local x, z = c.X + cos(a) * r, c.Y + sin(a) * r
				local kind = if autumnGrove and rng:NextNumber() < 0.7 then "autumn" else pickKind(rng, x, z)
				local H = if grown == 0 then rng:NextNumber(38, 45) else rng:NextNumber(28, 42)
				-- Edge trees lean slightly outward toward the light.
				local out = V3(x - c.X, 0, z - c.Y)
				local lean = if out.Magnitude > 1 then out.Unit * rng:NextNumber(1, 4) else Vector3.zero
				if tryTree(rng, x, z, kind, H, lean) then
					grown += 1
				end
			end
			if gi % 6 == 0 then
				task.wait()
			end
		end
	end

	---------------------------------------------------------------------------
	-- 3. Trees lining the winding paths (irregular, sometimes an avenue).
	---------------------------------------------------------------------------
	section = "paths"
	do
		local rng = Random.new(SEED + 3)
		for _, p in WorldLayout.PATHS do
			local avenueLeft = 0
			walkPolyline(p.points, rng, 56, 100, function(pos: Vector2, dir: Vector2)
				local perp = V2(-dir.Y, dir.X)
				local sides: { number }
				if avenueLeft > 0 then
					sides = { 1, -1 }
					avenueLeft -= 1
				elseif rng:NextNumber() < 0.12 then
					avenueLeft = rng:NextInteger(2, 4)
					sides = { 1, -1 }
				elseif rng:NextNumber() < 0.3 then
					return -- an open gap
				else
					sides = { if rng:NextNumber() < 0.5 then 1 else -1 }
				end
				for _, s in sides do
					local off = p.width / 2 + rng:NextNumber(10, 16)
					local q = pos + perp * (s * off) + dir * rng:NextNumber(-4, 4)
					local kind = pickKind(rng, q.X, q.Y)
					local H = rng:NextNumber(28, 40)
					-- lean the canopy away from the path a little
					local lean = V3(perp.X * s, 0, perp.Y * s) * rng:NextNumber(2, 5)
					tryTree(rng, q.X, q.Y, kind, H, lean)
				end
			end)
		end
		-- A few blossom trees around the outside of the market lane.
		local placed = 0
		local a0 = rng:NextNumber(0, TAU)
		for i = 0, 23 do
			if placed >= 7 then
				break
			end
			local a = a0 + i * TAU / 24 + rng:NextNumber(-0.08, 0.08)
			local H = rng:NextNumber(28, 34)
			local R = canopyRadius("blossom", H)
			local rr = MARKET_OUTER + rng:NextNumber(11, 15)
			local lean = V3(sin(a), 0, cos(a)) * (R * 0.6)
			if tryTree(rng, sin(a) * rr, cos(a) * rr, "blossom", H, lean) then
				placed += 1
			end
		end
	end

	---------------------------------------------------------------------------
	-- 4. Creek-bank trees, some leaning over the water.
	---------------------------------------------------------------------------
	section = "creek"
	do
		local rng = Random.new(SEED + 4)
		walkPolyline(WorldLayout.CREEK, rng, 55, 100, function(pos: Vector2, dir: Vector2)
			if pos.Magnitude > VILLAGE_RADIUS + 60 or nearBridge(pos.X, pos.Y, 26) then
				return
			end
			local perp = V2(-dir.Y, dir.X)
			local s = if rng:NextNumber() < 0.5 then 1 else -1
			local off = CREEK_HALF + rng:NextNumber(7, 11)
			local q = pos + perp * (s * off)
			local kind = if rng:NextNumber() < 0.15 then "autumn" else "green"
			local H = rng:NextNumber(28, 40)
			-- lean toward the water
			local lean = V3(-perp.X * s, 0, -perp.Y * s) * rng:NextNumber(4, 9)
			tryTree(rng, q.X, q.Y, kind, H, lean, true)
		end)
	end

	---------------------------------------------------------------------------
	-- 5. One or two trees by each plot's corners, outside the claim.
	---------------------------------------------------------------------------
	section = "plotCorners"
	do
		local rng = Random.new(SEED + 5)
		local HALF = WorldLayout.PLOT_MAX_SIZE / 2
		for _, plot in WorldLayout.PLOTS do
			local corners = { { 1, 1 }, { -1, 1 }, { 1, -1 }, { -1, -1 } }
			rng:Shuffle(corners)
			local want = rng:NextInteger(1, 2)
			local got = 0
			for _, cn in corners do
				if got >= want then
					break
				end
				local H = rng:NextNumber(30, 42)
				local R = canopyRadius("green", H)
				local push = R + rng:NextNumber(5, 10)
				local local3 = V3(cn[1] * (HALF + push * 0.75), 0, cn[2] * (HALF + push * 0.75))
				local w = plot.cframe:PointToWorldSpace(local3)
				if tryTree(rng, w.X, w.Z, pickKind(rng, w.X, w.Z), H) then
					got += 1
				end
			end
		end
	end

	---------------------------------------------------------------------------
	-- 6. A sparse, cheap frame of trees on the hill ring.
	---------------------------------------------------------------------------
	section = "hillRing"
	do
		local rng = Random.new(SEED + 6)
		local placed = 0
		for i = 0, 140 do
			if placed >= 26 then
				break
			end
			local a = i / 140 * TAU * 3 + rng:NextNumber(-0.05, 0.05)
			local r = rng:NextNumber(VILLAGE_RADIUS + 10, BOUNDARY_RADIUS + 60)
			local x, z = sin(a) * r, cos(a) * r
			local kind = if rng:NextNumber() < 0.18 then "autumn" else "green"
			if tryTree(rng, x, z, kind, rng:NextNumber(32, 44), nil, false, true) then
				placed += 1
			end
		end
	end

	---------------------------------------------------------------------------
	-- Bushes: at tree bases, along paths, at plot corners, by the creek.
	---------------------------------------------------------------------------
	local bushCount = 0
	local function tryBush(rng: Random, x: number, z: number, size: number, creekMin: number?): boolean
		if not clear(x, z, size * 0.6 + 1, creekMin) or inWater(x, z) or not occFree(x, z, size * 0.5) then
			return false
		end
		local dots: string? = nil
		local r = rng:NextNumber()
		if r < 0.28 then
			dots = BUSH_DOT_KINDS[rng:NextInteger(2, 4)]
		elseif r < 0.38 then
			dots = "berry"
		end
		bush(bushesG, rng, x, z, size, dots)
		occAdd(x, z, size * 0.5)
		bushCount += 1
		Build.throttle(20)
		return true
	end
	do
		local rng = Random.new(SEED + 7)
		for _, t in treeSites do
			local n = if t.kind == "oak" then rng:NextInteger(2, 4) else rng:NextInteger(0, 1)
			for _ = 1, n do
				local a = rng:NextNumber(0, TAU)
				local r = rng:NextNumber(3, 7) * (if t.kind == "oak" then 1.6 else 1)
				local creekMin = if WorldLayout.distanceToCreek(t.x, t.z, 40) < 20 then 2 else nil
				tryBush(rng, t.x + cos(a) * r, t.z + sin(a) * r, rng:NextNumber(2.6, 4.8), creekMin)
			end
		end
		for _, p in allPaths() do
			walkPolyline(p.points, rng, 34, 70, function(pos: Vector2, dir: Vector2)
				local perp = V2(-dir.Y, dir.X)
				local s = if rng:NextNumber() < 0.5 then 1 else -1
				local size = rng:NextNumber(2.4, 4.2)
				local q = pos + perp * (s * (p.width / 2 + size * 0.6 + rng:NextNumber(1.5, 4)))
				tryBush(rng, q.X, q.Y, size)
				if rng:NextNumber() < 0.35 then
					local q2 = q + dir * rng:NextNumber(3, 5) + perp * (s * rng:NextNumber(0.5, 2))
					tryBush(rng, q2.X, q2.Y, size * 0.7)
				end
			end)
		end
		local HALF = WorldLayout.PLOT_MAX_SIZE / 2
		for _, plot in WorldLayout.PLOTS do
			for _, cn in { { 1, 1 }, { -1, 1 }, { 1, -1 }, { -1, -1 } } do
				local n = rng:NextInteger(1, 2)
				for _ = 1, n do
					local lx = cn[1] * (HALF + rng:NextNumber(4, 10))
					local lz = cn[2] * (HALF + rng:NextNumber(4, 10))
					if rng:NextNumber() < 0.5 then
						lx = cn[1] * (HALF - rng:NextNumber(0, 14) + 7)
					else
						lz = cn[2] * (HALF - rng:NextNumber(0, 14) + 7)
					end
					local w = plot.cframe:PointToWorldSpace(V3(lx, 0, lz))
					tryBush(rng, w.X, w.Z, rng:NextNumber(2.6, 4.4))
				end
			end
		end
		walkPolyline(WorldLayout.CREEK, rng, 22, 48, function(pos: Vector2, dir: Vector2)
			if pos.Magnitude > VILLAGE_RADIUS + 60 or nearBridge(pos.X, pos.Y, 18) then
				return
			end
			local perp = V2(-dir.Y, dir.X)
			local s = if rng:NextNumber() < 0.5 then 1 else -1
			local q = pos + perp * (s * (CREEK_HALF + rng:NextNumber(4, 8)))
			tryBush(rng, q.X, q.Y, rng:NextNumber(2.4, 4), 2.5)
		end)
	end

	---------------------------------------------------------------------------
	-- Boulders: grove edges, creek, path bends.
	---------------------------------------------------------------------------
	local boulderGroups = 0
	do
		local rng = Random.new(SEED + 8)
		for _, c in groveCentres do
			if rng:NextNumber() < 0.6 then
				local a = rng:NextNumber(0, TAU)
				local r = rng:NextNumber(26, 36)
				if boulderGroup(rocksG, rng, c.X + cos(a) * r, c.Y + sin(a) * r, rng:NextNumber(0.8, 1.2)) then
					boulderGroups += 1
				end
			end
		end
		walkPolyline(WorldLayout.CREEK, rng, 90, 160, function(pos: Vector2, dir: Vector2)
			if pos.Magnitude > VILLAGE_RADIUS + 60 or nearBridge(pos.X, pos.Y, 24) then
				return
			end
			local perp = V2(-dir.Y, dir.X)
			local s = if rng:NextNumber() < 0.5 then 1 else -1
			local q = pos + perp * (s * (CREEK_HALF + rng:NextNumber(4, 7)))
			if boulderGroup(rocksG, rng, q.X, q.Y, rng:NextNumber(0.6, 1), 2) then
				boulderGroups += 1
			end
		end)
		-- Path bends: outside of turns sharper than ~25 degrees.
		for _, p in WorldLayout.PATHS do
			local pts = p.points
			local lastAt = -1e9
			local acc = 0
			for i = 4, #pts - 3 do
				acc += (pts[i] - pts[i - 1]).Magnitude
				local d1 = pts[i] - pts[i - 3]
				local d2 = pts[i + 3] - pts[i]
				if d1.Magnitude > 1 and d2.Magnitude > 1 and acc - lastAt > 90 then
					local u1, u2 = d1.Unit, d2.Unit
					local turn = math.acos(clamp(u1:Dot(u2), -1, 1))
					if turn > rad(25) then
						local cross = u1.X * u2.Y - u1.Y * u2.X
						local perp = V2(-u1.Y, u1.X)
						local s = if cross > 0 then -1 else 1 -- outside of the bend
						local q = pts[i] + perp * (s * (p.width / 2 + rng:NextNumber(6, 10)))
						if boulderGroup(rocksG, rng, q.X, q.Y, rng:NextNumber(0.6, 0.9)) then
							boulderGroups += 1
							lastAt = acc
						end
					end
				end
			end
		end
	end

	---------------------------------------------------------------------------
	-- Wildflowers: denser along paths, the market approaches and the creek,
	-- sparse in open meadow; plus grass tufts and flower dots further out.
	---------------------------------------------------------------------------
	local flowerClusters, tufts, dots = 0, 0, 0
	local function tryFlowers(rng: Random, x: number, z: number, n: number, creekMin: number?)
		if not clear(x, z, 2.6, creekMin) or inWater(x, z) or not occFree(x, z, 0.5) then
			return
		end
		flowerCluster(flowersG, rng, x, z, n)
		flowerClusters += 1
		Build.throttle(30)
	end
	local function tryTuft(rng: Random, x: number, z: number)
		if not clear(x, z, 1.2) or inWater(x, z) or not occFree(x, z, 0.3) then
			return
		end
		grassTuft(grassG, rng, x, z)
		tufts += 1
		Build.throttle(60)
	end
	do
		local rng = Random.new(SEED + 9)
		for _, p in allPaths() do
			walkPolyline(p.points, rng, 16, 32, function(pos: Vector2, dir: Vector2)
				local nearMarket = WorldLayout.distanceToMarket(pos.X, pos.Y) < 220
				if rng:NextNumber() > (if nearMarket then 0.65 else 0.35) then
					return
				end
				local perp = V2(-dir.Y, dir.X)
				local s = if rng:NextNumber() < 0.5 then 1 else -1
				local q = pos + perp * (s * (p.width / 2 + rng:NextNumber(2, 9)))
				tryFlowers(rng, q.X, q.Y, if nearMarket then rng:NextInteger(3, 5) else 3)
				if rng:NextNumber() < 0.5 then
					local q2 = pos + perp * (s * (p.width / 2 + rng:NextNumber(1.5, 6))) + dir * rng:NextNumber(-4, 4)
					tryTuft(rng, q2.X, q2.Y)
				end
			end)
		end
		walkPolyline(WorldLayout.CREEK, rng, 24, 46, function(pos: Vector2, dir: Vector2)
			if pos.Magnitude > VILLAGE_RADIUS + 60 or nearBridge(pos.X, pos.Y, 16) then
				return
			end
			local perp = V2(-dir.Y, dir.X)
			local s = if rng:NextNumber() < 0.5 then 1 else -1
			local q = pos + perp * (s * (CREEK_HALF + rng:NextNumber(2.5, 8)))
			tryFlowers(rng, q.X, q.Y, rng:NextInteger(3, 4), 2)
		end)
		-- Around tree and grove bases.
		for _, t in treeSites do
			if rng:NextNumber() < 0.3 then
				local a = rng:NextNumber(0, TAU)
				local r = rng:NextNumber(5, 12)
				tryFlowers(rng, t.x + cos(a) * r, t.z + sin(a) * r, rng:NextInteger(3, 4))
			end
		end
		-- Open meadow: a little of everything, weighted toward where players walk.
		for _ = 1, 9000 do
			Build.throttle(400)
			local a = rng:NextNumber(0, TAU)
			local r = sqrt(rng:NextNumber(0.01, 1)) * (VILLAGE_RADIUS + 20)
			local x, z = sin(a) * r, cos(a) * r
			local dPath = WorldLayout.distanceToPath(x, z, 160)
			local dPlot = WorldLayout.distanceToPlot(x, z)
			local near = min(dPath, dPlot, WorldLayout.distanceToMarket(x, z))
			local w = if near < 60 then 1 elseif near < 160 then 0.55 else 0.3
			if rng:NextNumber() < w then
				local roll = rng:NextNumber()
				if roll < 0.025 then
					tryFlowers(rng, x, z, rng:NextInteger(3, 4))
				elseif roll < 0.095 then
					tryTuft(rng, x, z)
				elseif roll < 0.14 then
					if clear(x, z, 1.5) and not inWater(x, z) and occFree(x, z, 0.4) then
						flowerDot(flowersG, rng, x, z)
						dots += 1
					end
				end
			end
		end
	end

	---------------------------------------------------------------------------
	-- Creek plants: reeds and cattails, lily pads, ferns.
	---------------------------------------------------------------------------
	local creekCounts = { reeds = 0, lily = 0, ferns = 0 }
	do
		local rng = Random.new(SEED + 10)
		walkPolyline(WorldLayout.CREEK, rng, 22, 44, function(pos: Vector2, dir: Vector2)
			if pos.Magnitude > VILLAGE_RADIUS + 60 or nearBridge(pos.X, pos.Y, 16) then
				return
			end
			local perp = V2(-dir.Y, dir.X)
			local s = if rng:NextNumber() < 0.5 then 1 else -1
			local q = pos + perp * (s * (CREEK_HALF + rng:NextNumber(-1.5, 2)))
			if WorldLayout.distanceToPath(q.X, q.Y, 40) > 3 and (WorldLayout.distanceToPlot(q.X, q.Y)) > 3 then
				reedClump(creekG, rng, q.X, q.Y)
				creekCounts.reeds += 1
			end
			Build.throttle(20)
		end)
		walkPolyline(WorldLayout.CREEK, rng, 60, 120, function(pos: Vector2, dir: Vector2)
			if pos.Magnitude > VILLAGE_RADIUS + 60 or nearBridge(pos.X, pos.Y, 20) or rng:NextNumber() < 0.35 then
				return
			end
			local perp = V2(-dir.Y, dir.X)
			local q = pos + perp * rng:NextNumber(-(CREEK_HALF - 4), CREEK_HALF - 4)
			lilyPads(creekG, rng, q.X, q.Y)
			creekCounts.lily += 1
		end)
		walkPolyline(WorldLayout.CREEK, rng, 50, 90, function(pos: Vector2, dir: Vector2)
			if pos.Magnitude > VILLAGE_RADIUS + 60 or nearBridge(pos.X, pos.Y, 16) then
				return
			end
			local perp = V2(-dir.Y, dir.X)
			local s = if rng:NextNumber() < 0.5 then 1 else -1
			local q = pos + perp * (s * (CREEK_HALF + rng:NextNumber(3, 7)))
			if clear(q.X, q.Y, 2, 2) and not inWater(q.X, q.Y) and occFree(q.X, q.Y, 1) then
				fern(creekG, rng, q.X, q.Y)
				occAdd(q.X, q.Y, 1.2)
				creekCounts.ferns += 1
			end
		end)
		-- Ferns in the shade of groves.
		for _, c in groveCentres do
			local n = rng:NextInteger(0, 2)
			for _ = 1, n do
				local a = rng:NextNumber(0, TAU)
				local r = rng:NextNumber(4, 18)
				local x, z = c.X + cos(a) * r, c.Y + sin(a) * r
				if clear(x, z, 2) and not inWater(x, z) and occFree(x, z, 1) then
					fern(creekG, rng, x, z)
					occAdd(x, z, 1.2)
					creekCounts.ferns += 1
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

	nature.WorldPivot = CFrame.new()
	nature.Parent = parent or workspace
	Nature.stats = {
		trees = treeCount,
		treesBySection = bySection,
		groves = #groveCentres,
		bushes = bushCount,
		boulderGroups = boulderGroups,
		flowerClusters = flowerClusters,
		flowerDots = dots,
		grassTufts = tufts,
		reedClumps = creekCounts.reeds,
		lilyClusters = creekCounts.lily,
		ferns = creekCounts.ferns,
	}
	return nature
end

return Nature
