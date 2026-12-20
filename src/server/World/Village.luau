-- The Farmerville countryside village (round 2, soft painterly style).
--
-- Runs after Terrain.build and Nature.build, before the market and the plots.
-- Everything here dresses the winding dirt paths (WorldLayout.PATHS, painted
-- into the terrain by Terrain.luau), the market lane ring, the creek and the
-- open meadow between the farm plots:
--
--   * Path dressing: soft limestone edge stones, flower clumps, round bushes,
--     lavender, rail fences on bends, new soft-style lamp posts every ~75 studs,
--     signposts at junctions, prop vignettes (barrels, produce crates, carts,
--     hay bales, milk churns, flower pots, planters, benches) and bunting on the
--     market approaches.
--   * Plot fronts: a sandy connector from each path to the claim edge, a farm
--     gate arch with a "Plot N" sign just outside the claim, a mailbox and lamp.
--   * Footbridges at every WorldLayout.BRIDGES point.
--   * Filler buildings with no gameplay purpose in the open meadow (cottages,
--     windmill, water mill, sheds, greenhouse, coop, well, beehives, hay barn,
--     orchard, vegetable garden, picnic spot, gazebo, scarecrow field), each
--     facing a path and linked to it by a stepping-stone footpath.
--
-- Nothing is placed inside a plot claim, inside the market (inside the lane
-- centre line) or in the creek water (except the bridges). All lights have
-- Shadows = false. Every random choice comes from fixed seeds.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Build = require(Shared.Util.Build)
local WL = require(Shared.Config.WorldLayout)

local Village = {}

-------------------------------------------------------------------------------
-- Shorthands
-------------------------------------------------------------------------------
local V3 = Vector3.new
local V2 = Vector2.new
local CF = CFrame.new
local ANG = CFrame.Angles
local RGB = Color3.fromRGB
local sin, cos, abs, sqrt = math.sin, math.cos, math.abs, math.sqrt
local floor, ceil, min, max = math.floor, math.ceil, math.min, math.max
local rad, pi, atan2 = math.rad, math.pi, math.atan2
local UP = Vector3.yAxis

local SEED = 52817
-- Scales the amount of small path dressing (plants, props, edge stones).
-- 1 = about 9,500 parts for the whole village; lower it if the world is over budget.
local DENSITY = 1

local MAT = {
	Smooth = Enum.Material.SmoothPlastic,
	Plastic = Enum.Material.Plastic,
	Wood = Enum.Material.Wood,
	Plaster = Enum.Material.Plaster,
	Sand = Enum.Material.Sand,
	Limestone = Enum.Material.Limestone,
	Sandstone = Enum.Material.Sandstone,
	Concrete = Enum.Material.Concrete,
	Fabric = Enum.Material.Fabric,
	Metal = Enum.Material.Metal,
	Marble = Enum.Material.Marble,
	Glass = Enum.Material.Glass,
	Neon = Enum.Material.Neon,
}

local PAL = {
	leafLight = RGB(150, 205, 80),
	leafMid = RGB(104, 172, 64),
	leafDeep = RGB(62, 124, 52),
	autumn1 = RGB(240, 150, 50),
	autumn2 = RGB(226, 110, 40),
	blossom = RGB(246, 186, 206),
	trunk = RGB(120, 86, 64),
	timber = RGB(176, 128, 86),
	timberDark = RGB(140, 100, 70),
	cream = RGB(244, 236, 214),
	barnRed = RGB(196, 82, 64),
	roofSlate = RGB(104, 120, 150),
	roofTerra = RGB(214, 120, 82),
	rock = RGB(150, 150, 176),
	stone = RGB(206, 198, 184),
	stoneWarm = RGB(222, 210, 188),
	moss = RGB(120, 180, 70),
	sand = RGB(214, 190, 146),
	water = RGB(92, 170, 196),
	glow = RGB(255, 214, 150),
	windowLit = RGB(255, 228, 172),
	lampPaint = RGB(50, 82, 72),
	brass = RGB(214, 176, 104),
	hay = RGB(228, 198, 112),
	hayDark = RGB(196, 160, 84),
	soil = RGB(140, 104, 76),
	terracottaPot = RGB(206, 118, 82),
	churn = RGB(214, 220, 222),
	signText = RGB(40, 72, 66),
}

local FLOWER_COLORS = {
	RGB(246, 186, 206), -- blossom pink
	RGB(250, 232, 120), -- butter yellow
	RGB(196, 170, 240), -- lavender
	RGB(255, 252, 244), -- white
	RGB(244, 146, 120), -- coral
	RGB(150, 184, 248), -- cornflower
	RGB(250, 196, 110), -- apricot
}

local PAINT_COLORS = { -- doors, shutters, carts
	RGB(108, 156, 170), -- duck-egg blue
	RGB(120, 166, 120), -- sage green
	RGB(196, 96, 84), -- soft red
	RGB(232, 196, 110), -- mustard
	RGB(150, 130, 186), -- lilac
}

local BUNTING_COLORS = {
	RGB(246, 186, 206),
	RGB(250, 232, 140),
	RGB(150, 200, 236),
	RGB(176, 218, 140),
	RGB(255, 250, 240),
	RGB(244, 160, 130),
}

local PRODUCE = {
	{ RGB(214, 72, 60), 0.7 }, -- apples
	{ RGB(244, 150, 50), 0.75 }, -- oranges
	{ RGB(160, 206, 104), 0.95 }, -- cabbages
	{ RGB(206, 176, 124), 0.65 }, -- potatoes
	{ RGB(206, 214, 92), 0.7 }, -- pears
	{ RGB(236, 122, 52), 1.0 }, -- pumpkins
}

-------------------------------------------------------------------------------
-- Terrain height
-------------------------------------------------------------------------------
local terrainModule: any = nil

local function resolveTerrain()
	local holder = script.Parent
	local mod = holder and holder:FindFirstChild("Terrain")
	if holder and not mod then
		local ok, found = pcall(function()
			return holder:WaitForChild("Terrain", 5)
		end)
		mod = if ok then found else nil
	end
	if mod and mod:IsA("ModuleScript") then
		local ok, res = pcall(require, mod)
		if ok and type(res) == "table" and type(res.groundHeightAt) == "function" then
			terrainModule = res
		end
	end
end

-- Small grassy rises this module adds itself (the windmill's mound).
local mounds: { { x: number, z: number, r: number, cy: number } } = {}

local function ground(x: number, z: number): number
	local h = WL.GROUND_Y
	if terrainModule then
		local ok, th = pcall(terrainModule.groundHeightAt, x, z)
		if ok and type(th) == "number" and th == th then
			h = th
		end
	end
	for _, md in mounds do
		local dx, dz = x - md.x, z - md.z
		local d2 = dx * dx + dz * dz
		if d2 < md.r * md.r then
			h = max(h, md.cy + sqrt(md.r * md.r - d2))
		end
	end
	return h
end

local function gp(x: number, z: number): Vector3
	return V3(x, ground(x, z), z)
end

-------------------------------------------------------------------------------
-- Geometry helpers. solid = true: collides and casts shadow; solid = 2:
-- collides without a shadow; otherwise a decor part.
-------------------------------------------------------------------------------
local function props(size, cf, color, mat, solid, parent)
	local t = {
		Size = size,
		CFrame = cf,
		Color = color,
		Material = mat or MAT.Smooth,
		Parent = parent,
	}
	if solid == 2 then
		t.noShadow = true
	elseif not solid then
		t.decor = true
	end
	return t
end

local function P(parent, size: Vector3, cf: CFrame, color: Color3, mat, solid): Part
	return Build.part(props(size, cf, color, mat, solid, parent))
end

local function WG(parent, size: Vector3, cf: CFrame, color: Color3, mat, solid): WedgePart
	return Build.wedge(props(size, cf, color, mat, solid, parent))
end

local function BL(parent, d: number, at, color: Color3, mat, solid): Part
	local cf = if typeof(at) == "Vector3" then CF(at) else at
	local t = props(nil, cf, color, mat, solid, parent)
	t.Diameter = d
	return Build.ball(t)
end

-- Cylinder along cf's Y axis, centred at cf.
local function CY(parent, h: number, d: number, cf: CFrame, color: Color3, mat, solid): Part
	local t = props(nil, cf, color, mat, solid, parent)
	t.Height = h
	t.Diameter = d
	return Build.cylinder(t)
end

-- A CFrame whose Y axis is yAxis and Z axis is zAxis (they must be perpendicular).
local function frame(pos: Vector3, yAxis: Vector3, zAxis: Vector3): CFrame
	return CFrame.fromMatrix(pos, yAxis:Cross(zAxis), yAxis, zAxis)
end

local function perpTo(d: Vector3): Vector3
	local ref = if abs(d.Y) < 0.9 then UP else Vector3.xAxis
	return d:Cross(ref).Unit
end

-- Cylinder from a to b.
local function ROD(parent, a: Vector3, b: Vector3, d: number, color: Color3, mat, solid): Part?
	local diff = b - a
	local len = diff.Magnitude
	if len < 1e-3 then
		return nil
	end
	local dir = diff / len
	return CY(parent, len, d, frame((a + b) / 2, dir, perpTo(dir)), color, mat, solid)
end

-- Box from a to b (length along a->b), width w, thickness t, top face towards `up`.
local function SLAB(parent, a: Vector3, b: Vector3, w: number, t: number, up: Vector3?, color: Color3, mat, solid): Part?
	local diff = b - a
	local len = diff.Magnitude
	if len < 1e-3 then
		return nil
	end
	local dir = diff / len
	local u = up or UP
	local y = u - dir * u:Dot(dir)
	if y.Magnitude < 1e-3 then
		y = perpTo(dir)
	end
	return P(parent, V3(w, t, len), frame((a + b) / 2, y.Unit, dir), color, mat, solid)
end

local function vary(c: Color3, rng: Random, h: number?, s: number?, v: number?): Color3
	return Build.vary(c, rng, h or 0.012, s or 0.05, v or 0.06)
end

local function pick(rng: Random, list)
	return list[rng:NextInteger(1, #list)]
end

local function light(part: BasePart, range: number, brightness: number, color: Color3?)
	Build.light(part, "Point", {
		Range = range,
		Brightness = brightness,
		Color = color or PAL.glow,
		Shadows = false,
	})
end

local function signText(part: BasePart, face: Enum.NormalId, text: string, color: Color3?)
	local g = Instance.new("SurfaceGui")
	g.Name = "Text" .. face.Name
	g.Face = face
	g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	g.PixelsPerStud = 64
	g.LightInfluence = 1
	g.MaxDistance = 160
	local pad = Instance.new("UIPadding")
	pad.PaddingLeft = UDim.new(0.06, 0)
	pad.PaddingRight = UDim.new(0.06, 0)
	pad.PaddingTop = UDim.new(0.1, 0)
	pad.PaddingBottom = UDim.new(0.1, 0)
	pad.Parent = g
	local t = Instance.new("TextLabel")
	t.Name = "Label"
	t.Size = UDim2.fromScale(1, 1)
	t.BackgroundTransparency = 1
	t.Text = text
	t.TextScaled = true
	t.Font = Enum.Font.FredokaOne
	t.TextColor3 = color or PAL.signText
	t.Parent = g
	g.Parent = part
end

local function smoke(part: BasePart)
	local e = Instance.new("ParticleEmitter")
	e.Name = "ChimneySmoke"
	e.Texture = "rbxasset://textures/particles/smoke_main.dds"
	e.Rate = 1.2
	e.Lifetime = NumberRange.new(5, 8)
	e.Speed = NumberRange.new(1.2, 2.2)
	e.SpreadAngle = Vector2.new(12, 12)
	e.EmissionDirection = Enum.NormalId.Top
	e.Acceleration = V3(0.6, 0.25, 0.2)
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1.2), NumberSequenceKeypoint.new(1, 5) })
	e.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.55),
		NumberSequenceKeypoint.new(0.6, 0.8),
		NumberSequenceKeypoint.new(1, 1),
	})
	e.Color = ColorSequence.new(RGB(236, 236, 240))
	e.LightEmission = 0
	e.LightInfluence = 1
	e.Rotation = NumberRange.new(0, 360)
	e.RotSpeed = NumberRange.new(-15, 15)
	e.Parent = part
end

local function bees(part: BasePart)
	local e = Instance.new("ParticleEmitter")
	e.Name = "Bees"
	e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	e.Rate = 4
	e.Lifetime = NumberRange.new(2, 4)
	e.Speed = NumberRange.new(0.6, 1.6)
	e.SpreadAngle = Vector2.new(180, 180)
	e.Size = NumberSequence.new(0.18)
	e.Color = ColorSequence.new(RGB(255, 214, 90))
	e.LightEmission = 0.3
	e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.2), NumberSequenceKeypoint.new(1, 0.8) })
	e.Parent = part
end

-------------------------------------------------------------------------------
-- Occupancy (circles in XZ) so nothing overlaps.
-------------------------------------------------------------------------------
local OCC_CELL = 24
local occ: { [number]: { { number } } } = {}

local function occKey(ix: number, iz: number): number
	return (ix + 2000) * 8192 + (iz + 2000)
end

local function occAdd(x: number, z: number, r: number)
	local e = { x, z, r }
	for ix = floor((x - r) / OCC_CELL), floor((x + r) / OCC_CELL) do
		for iz = floor((z - r) / OCC_CELL), floor((z + r) / OCC_CELL) do
			local k = occKey(ix, iz)
			local b = occ[k]
			if not b then
				b = {}
				occ[k] = b
			end
			table.insert(b, e)
		end
	end
end

local function occFree(x: number, z: number, r: number): boolean
	for ix = floor((x - r) / OCC_CELL), floor((x + r) / OCC_CELL) do
		for iz = floor((z - r) / OCC_CELL), floor((z + r) / OCC_CELL) do
			local b = occ[occKey(ix, iz)]
			if b then
				for _, e in b do
					local dx, dz = x - e[1], z - e[2]
					local rr = r + e[3]
					if dx * dx + dz * dz < rr * rr then
						return false
					end
				end
			end
		end
	end
	return true
end

-------------------------------------------------------------------------------
-- Layout queries
-------------------------------------------------------------------------------
local bridgeZones: { { x: number, z: number, r: number } } = {}

local function nearBridge(x: number, z: number, extra: number): boolean
	for _, b in bridgeZones do
		local dx, dz = x - b.x, z - b.z
		local r = b.r + extra
		if dx * dx + dz * dz < r * r then
			return true
		end
	end
	return false
end

-- True if a prop of radius r centred at (x, z) stays clear of plot claims, the
-- market, the creek (and its banks), bridges and (with pathMin) the paths.
local function clearAt(x: number, z: number, r: number, pathMin: number?): boolean
	if WL.distanceToMarket(x, z) < r + 0.5 then
		return false
	end
	if WL.distanceToPlot(x, z) < r + 1.5 then
		return false
	end
	if WL.distanceToCreek(x, z, 60) < r + WL.CREEK_BANK + 1.5 then
		return false
	end
	if nearBridge(x, z, r) then
		return false
	end
	if pathMin and WL.distanceToPath(x, z, 60) < r + pathMin then
		return false
	end
	return true
end

-------------------------------------------------------------------------------
-- Polylines
-------------------------------------------------------------------------------
type Line = {
	pts: { Vector2 },
	cum: { number },
	len: number,
	width: number,
	ring: boolean,
	plot: number?,
	index: number,
}

local function makeLine(points: { Vector2 }, width: number, ring: boolean, plot: number?, index: number): Line
	local cum = { 0 }
	for i = 2, #points do
		cum[i] = cum[i - 1] + (points[i] - points[i - 1]).Magnitude
	end
	return { pts = points, cum = cum, len = cum[#points], width = width, ring = ring, plot = plot, index = index }
end

local function lineAt(line: Line, s: number): Vector2
	local pts, cum = line.pts, line.cum
	if line.ring then
		s = s % line.len
	else
		s = math.clamp(s, 0, line.len)
	end
	local lo, hi = 1, #pts
	while hi - lo > 1 do
		local mid = (lo + hi) // 2
		if cum[mid] <= s then
			lo = mid
		else
			hi = mid
		end
	end
	local seg = cum[hi] - cum[lo]
	local t = if seg > 0 then (s - cum[lo]) / seg else 0
	local a, b = pts[lo], pts[hi]
	return V2(a.X + (b.X - a.X) * t, a.Y + (b.Y - a.Y) * t)
end

local function lineDir(line: Line, s: number, span: number?): Vector2
	local sp = span or 3
	local a = lineAt(line, s - sp)
	local b = lineAt(line, s + sp)
	local d = b - a
	if d.Magnitude < 1e-4 then
		return V2(0, 1)
	end
	return d.Unit
end

-- Left-hand normal of a direction in XZ, as a Vector3.
local function leftOf(d: Vector2): Vector3
	return V3(-d.Y, 0, d.X)
end

-------------------------------------------------------------------------------
-- Small soft props. `g` is a CFrame on the ground (position + yaw).
-------------------------------------------------------------------------------

-- A rounded limestone edge stone, partly sunk into the grass.
local function edgeStone(parent, pos: Vector3, rng: Random)
	local d = rng:NextNumber(1.0, 2.0)
	local col = if rng:NextNumber() < 0.5 then vary(PAL.stoneWarm, rng, 0.02, 0.05, 0.06) else vary(PAL.rock, rng, 0.02, 0.05, 0.06)
	BL(parent, d, pos + V3(0, d * 0.12, 0), col, MAT.Limestone)
	if rng:NextNumber() < 0.35 then
		local d2 = d * rng:NextNumber(0.5, 0.75)
		local a = rng:NextNumber(0, pi * 2)
		BL(parent, d2, pos + V3(cos(a) * d * 0.6, d2 * 0.1, sin(a) * d * 0.6), vary(PAL.rock, rng), MAT.Limestone)
	elseif rng:NextNumber() < 0.15 then
		BL(parent, d * 0.6, pos + V3(0, d * 0.48, 0), vary(PAL.moss, rng), MAT.Smooth)
	end
end

local function flowerClump(parent, pos: Vector3, rng: Random, scale: number?)
	local s = scale or 1
	local col = pick(rng, FLOWER_COLORS)
	for i = 1, 2 do
		local a = rng:NextNumber(0, pi * 2)
		local d = rng:NextNumber(1.1, 1.7) * s
		BL(parent, d, pos + V3(cos(a) * 0.4 * s, d * 0.28, sin(a) * 0.4 * s), vary(if i == 1 then PAL.leafMid else PAL.leafLight, rng), MAT.Smooth)
	end
	local n = rng:NextInteger(3, 5)
	for _ = 1, n do
		local a = rng:NextNumber(0, pi * 2)
		local r = rng:NextNumber(0.2, 0.8) * s
		local c = if rng:NextNumber() < 0.2 then pick(rng, FLOWER_COLORS) else col
		BL(parent, rng:NextNumber(0.42, 0.62) * s, pos + V3(cos(a) * r, rng:NextNumber(0.85, 1.3) * s, sin(a) * r), vary(c, rng, 0.01, 0.04, 0.04), MAT.Smooth)
	end
end

local function bush(parent, pos: Vector3, rng: Random, size: number?, accent: Color3?)
	local s = size or rng:NextNumber(2.2, 3.4)
	BL(parent, s, pos + V3(0, s * 0.34, 0), vary(PAL.leafMid, rng), MAT.Smooth)
	local n = rng:NextInteger(2, 3)
	for i = 1, n do
		local a = (i / n) * pi * 2 + rng:NextNumber(-0.5, 0.5)
		local d = s * rng:NextNumber(0.6, 0.78)
		BL(parent, d, pos + V3(cos(a) * s * 0.42, d * 0.3, sin(a) * s * 0.42), vary(PAL.leafDeep, rng), MAT.Smooth)
	end
	BL(parent, s * 0.62, pos + V3(rng:NextNumber(-0.2, 0.2) * s, s * 0.62, rng:NextNumber(-0.2, 0.2) * s), vary(PAL.leafLight, rng), MAT.Smooth)
	if accent then
		for _ = 1, 2 do
			local a = rng:NextNumber(0, pi * 2)
			BL(parent, s * 0.18, pos + V3(cos(a) * s * 0.4, s * rng:NextNumber(0.45, 0.75), sin(a) * s * 0.4), vary(accent, rng), MAT.Smooth)
		end
	end
end

local function lavender(parent, pos: Vector3, rng: Random)
	BL(parent, 1.6, pos + V3(0, 0.4, 0), vary(RGB(120, 160, 110), rng), MAT.Smooth)
	local col = if rng:NextNumber() < 0.7 then RGB(170, 140, 220) else RGB(246, 220, 120)
	for _ = 1, rng:NextInteger(4, 6) do
		local a = rng:NextNumber(0, pi * 2)
		local r = rng:NextNumber(0.1, 0.6)
		local base = pos + V3(cos(a) * r, 0.6, sin(a) * r)
		local tip = base + V3(cos(a) * 0.5, rng:NextNumber(1.6, 2.3), sin(a) * 0.5)
		ROD(parent, base, tip, 0.28, vary(col, rng, 0.02, 0.05, 0.05), MAT.Smooth)
	end
end

local function barrel(parent, g: CFrame, rng: Random)
	local col = vary(PAL.timber, rng)
	CY(parent, 2.8, 2.0, g * CF(0, 1.4, 0), col, MAT.Wood, 2)
	CY(parent, 1.3, 2.14, g * CF(0, 1.4, 0), col, MAT.Wood)
	CY(parent, 0.2, 2.1, g * CF(0, 0.45, 0), RGB(96, 104, 100), MAT.Metal)
	CY(parent, 0.2, 2.1, g * CF(0, 2.35, 0), RGB(96, 104, 100), MAT.Metal)
	CY(parent, 0.1, 1.86, g * CF(0, 2.83, 0), vary(PAL.timberDark, rng), MAT.Wood)
end

local function produceCrate(parent, g: CFrame, rng: Random, kind)
	local k = kind or pick(rng, PRODUCE)
	local col = vary(PAL.timber, rng)
	P(parent, V3(2.6, 1.4, 2.0), g * CF(0, 0.7, 0), col, MAT.Wood, 2)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			CY(parent, 1.45, 0.34, g * CF(sx * 1.25, 0.72, sz * 0.95), vary(PAL.timberDark, rng), MAT.Wood)
		end
	end
	P(parent, V3(2.7, 0.2, 0.26), g * CF(0, 1.32, -0.92), vary(PAL.timberDark, rng), MAT.Wood)
	P(parent, V3(2.7, 0.2, 0.26), g * CF(0, 1.32, 0.92), vary(PAL.timberDark, rng), MAT.Wood)
	local d = k[2]
	local nx = floor(2.2 / d)
	local nz = floor(1.6 / d)
	for ix = 1, nx do
		for iz = 1, nz do
			local x = (ix - (nx + 1) / 2) * d
			local z = (iz - (nz + 1) / 2) * d
			BL(parent, d * rng:NextNumber(0.92, 1.05), g * CF(x, 1.4 + d * 0.3, z), vary(k[1], rng, 0.01, 0.05, 0.06), MAT.Smooth)
		end
	end
end

local function hayBale(parent, g: CFrame, rng: Random)
	local col = vary(PAL.hay, rng, 0.01, 0.04, 0.05)
	local c = g * CF(0, 1.55, 0) * ANG(0, 0, pi / 2)
	CY(parent, 3.0, 3.1, c, col, MAT.Fabric, true)
	CY(parent, 0.22, 3.18, c * CF(0, -0.85, 0), PAL.hayDark, MAT.Fabric)
	CY(parent, 0.22, 3.18, c * CF(0, 0.85, 0), PAL.hayDark, MAT.Fabric)
end

local function milkChurn(parent, g: CFrame, rng: Random)
	local col = vary(PAL.churn, rng, 0.01, 0.02, 0.04)
	CY(parent, 1.9, 1.2, g * CF(0, 0.95, 0), col, MAT.Metal, 2)
	CY(parent, 0.16, 1.28, g * CF(0, 0.35, 0), vary(PAL.cream, rng), MAT.Metal)
	BL(parent, 1.2, g * CF(0, 1.9, 0), col, MAT.Metal)
	CY(parent, 0.55, 0.62, g * CF(0, 2.55, 0), col, MAT.Metal)
	CY(parent, 0.16, 0.8, g * CF(0, 2.86, 0), vary(PAL.cream, rng), MAT.Metal)
end

local function flowerPot(parent, g: CFrame, rng: Random, size: number?)
	local s = size or rng:NextNumber(0.85, 1.25)
	local col = vary(PAL.terracottaPot, rng)
	CY(parent, 1.0 * s, 1.1 * s, g * CF(0, 0.5 * s, 0), col, MAT.Smooth, 2)
	CY(parent, 0.25 * s, 1.32 * s, g * CF(0, 1.0 * s, 0), col, MAT.Smooth)
	BL(parent, 1.2 * s, g * CF(0, 1.35 * s, 0), vary(PAL.leafMid, rng), MAT.Smooth)
	local fc = pick(rng, FLOWER_COLORS)
	for i = 1, 3 do
		local a = i * 2.1 + rng:NextNumber(-0.3, 0.3)
		BL(parent, 0.5 * s, g * CF(cos(a) * 0.4 * s, 1.75 * s, sin(a) * 0.4 * s), vary(fc, rng), MAT.Smooth)
	end
end

local function planter(parent, g: CFrame, rng: Random)
	local col = vary(PAL.timber, rng)
	P(parent, V3(5.0, 1.1, 1.8), g * CF(0, 0.55, 0), col, MAT.Wood, 2)
	P(parent, V3(4.7, 0.12, 1.5), g * CF(0, 1.12, 0), PAL.soil, MAT.Sand)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			CY(parent, 1.3, 0.42, g * CF(sx * 2.45, 0.65, sz * 0.85), vary(PAL.timberDark, rng), MAT.Wood)
			BL(parent, 0.46, g * CF(sx * 2.45, 1.32, sz * 0.85), vary(PAL.timberDark, rng), MAT.Wood)
		end
	end
	for i = 1, 3 do
		BL(parent, 1.3, g * CF((i - 2) * 1.5, 1.35, 0), vary(PAL.leafMid, rng), MAT.Smooth)
	end
	for _ = 1, 7 do
		BL(parent, rng:NextNumber(0.45, 0.6), g * CF(rng:NextNumber(-2.1, 2.1), rng:NextNumber(1.7, 2.1), rng:NextNumber(-0.5, 0.5)), vary(pick(rng, FLOWER_COLORS), rng), MAT.Smooth)
	end
end

-- Bench facing local -Z.
local function bench(parent, g: CFrame, rng: Random)
	local wood = vary(PAL.timber, rng)
	local iron = PAL.lampPaint
	for i = 0, 2 do
		P(parent, V3(5.0, 0.2, 0.5), g * CF(0, 1.55, -0.55 + i * 0.55), vary(wood, rng, 0.01, 0.03, 0.04), MAT.Wood, if i == 1 then 2 else nil)
	end
	ROD(parent, g * V3(-2.5, 1.5, -0.85), g * V3(2.5, 1.5, -0.85), 0.32, wood, MAT.Wood)
	for i = 0, 1 do
		local y = 2.4 + i * 0.6
		P(parent, V3(5.0, 0.42, 0.18), g * CF(0, y, 0.75 + i * 0.12) * ANG(rad(-12), 0, 0), vary(wood, rng, 0.01, 0.03, 0.04), MAT.Wood)
	end
	for _, sx in { -2.2, 2.2 } do
		ROD(parent, g * V3(sx, 0, -0.8), g * V3(sx, 1.5, -0.6), 0.28, iron, MAT.Metal)
		ROD(parent, g * V3(sx, 0, 0.7), g * V3(sx, 3.4, 1.0), 0.28, iron, MAT.Metal)
		ROD(parent, g * V3(sx, 2.25, -0.85), g * V3(sx, 2.25, 0.85), 0.24, iron, MAT.Metal)
		BL(parent, 0.36, g * V3(sx, 2.25, -0.9), iron, MAT.Metal)
	end
end

local function mailbox(parent, g: CFrame, rng: Random, plotId: number)
	local paint = PAINT_COLORS[(plotId % #PAINT_COLORS) + 1]
	CY(parent, 0.5, 1.0, g * CF(0, 0.2, 0), vary(PAL.stone, rng), MAT.Limestone)
	CY(parent, 3.6, 0.42, g * CF(0, 1.9, 0), vary(PAL.timber, rng), MAT.Wood, 2)
	P(parent, V3(1.0, 0.7, 1.8), g * CF(0, 3.85, 0), paint, MAT.Smooth)
	CY(parent, 1.8, 1.0, g * CF(0, 4.2, 0) * ANG(pi / 2, 0, 0), paint, MAT.Smooth)
	CY(parent, 0.1, 0.75, g * CF(0, 3.95, -0.92) * ANG(pi / 2, 0, 0), vary(PAL.cream, rng), MAT.Smooth)
	ROD(parent, g * V3(0.55, 3.8, 0.3), g * V3(0.55, 5.0, 0.3), 0.1, RGB(90, 90, 96), MAT.Metal)
	P(parent, V3(0.06, 0.5, 0.7), g * CF(0.56, 4.75, 0.6), RGB(214, 84, 70), MAT.Smooth)
end

local function cart(parent, g: CFrame, rng: Random)
	local wood = vary(PAL.timber, rng)
	local paint = pick(rng, PAINT_COLORS)
	P(parent, V3(3.4, 0.35, 5.6), g * CF(0, 2.0, 0), wood, MAT.Wood, 2)
	for _, sx in { -1, 1 } do
		P(parent, V3(0.25, 1.0, 5.6), g * CF(sx * 1.6, 2.65, 0), vary(paint, rng), MAT.Wood)
		ROD(parent, g * V3(sx * 1.6, 3.15, -2.8), g * V3(sx * 1.6, 3.15, 2.8), 0.32, wood, MAT.Wood)
	end
	P(parent, V3(3.4, 1.0, 0.25), g * CF(0, 2.65, 2.7), vary(paint, rng), MAT.Wood)
	P(parent, V3(3.4, 1.0, 0.25), g * CF(0, 2.65, -2.7), vary(paint, rng), MAT.Wood)
	for _, sx in { -1, 1 } do
		local hub = g * CF(sx * 2.0, 1.5, 0.6)
		CY(parent, 0.32, 3.0, hub * ANG(0, 0, pi / 2), vary(PAL.timberDark, rng), MAT.Wood)
		CY(parent, 0.4, 2.3, hub * ANG(0, 0, pi / 2), wood, MAT.Wood)
		CY(parent, 0.55, 0.7, hub * ANG(0, 0, pi / 2), vary(PAL.timberDark, rng), MAT.Wood)
	end
	ROD(parent, g * V3(-1.2, 1.9, -2.6), g * V3(-1.0, 0.25, -5.6), 0.3, wood, MAT.Wood)
	ROD(parent, g * V3(1.2, 1.9, -2.6), g * V3(1.0, 0.25, -5.6), 0.3, wood, MAT.Wood)
	BL(parent, 0.4, g * V3(-1.0, 0.25, -5.6), wood, MAT.Wood)
	BL(parent, 0.4, g * V3(1.0, 0.25, -5.6), wood, MAT.Wood)
	if rng:NextNumber() < 0.5 then
		local k = pick(rng, PRODUCE)
		for _ = 1, 9 do
			BL(parent, k[2] * 1.15, g * CF(rng:NextNumber(-1.1, 1.1), 2.6 + rng:NextNumber(0, 0.5), rng:NextNumber(-2.1, 2.1)), vary(k[1], rng), MAT.Smooth)
		end
	else
		local col = vary(PAL.hay, rng)
		BL(parent, 3.2, g * CF(0, 2.6, -1.0), col, MAT.Fabric)
		BL(parent, 3.0, g * CF(0.2, 2.6, 1.2), col, MAT.Fabric)
		BL(parent, 2.2, g * CF(-0.2, 3.5, 0.2), vary(PAL.hay, rng), MAT.Fabric)
	end
end

-- Water trough with a soft rounded rim (decorative, near cottages and paths).
local function trough(parent, g: CFrame, rng: Random)
	local col = vary(PAL.stone, rng)
	P(parent, V3(4.4, 1.4, 1.9), g * CF(0, 0.7, 0), col, MAT.Limestone, 2)
	for _, sx in { -1, 1 } do
		CY(parent, 1.9, 1.4, g * CF(sx * 2.2, 0.7, 0) * ANG(pi / 2, 0, 0), col, MAT.Limestone)
	end
	P(parent, V3(4.0, 0.1, 1.5), g * CF(0, 1.3, 0), PAL.water, MAT.Glass).Transparency = 0.25
end

-------------------------------------------------------------------------------
-- Lamps (soft style): slender painted post, decorative base, curved arm and a
-- rounded lantern with a warm bulb. armDir: horizontal unit the arm reaches to.
-------------------------------------------------------------------------------
local function lantern(parent, top: Vector3, s: number, rng: Random, range: number)
	local paint = PAL.lampPaint
	CY(parent, 0.28 * s, 1.5 * s, CF(top - V3(0, 0.14 * s, 0)), paint, MAT.Metal)
	BL(parent, 0.95 * s, CF(top + V3(0, 0.02 * s, 0)), paint, MAT.Metal)
	local glass = CY(parent, 1.25 * s, 1.05 * s, CF(top - V3(0, 0.95 * s, 0)), RGB(255, 242, 214), MAT.Glass)
	glass.Transparency = 0.45
	for i = 0, 1 do
		local a = i * pi + 0.6
		CY(parent, 1.25 * s, 0.12 * s, CF(top + V3(cos(a) * 0.55 * s, -0.95 * s, sin(a) * 0.55 * s)), paint, MAT.Metal)
	end
	local bulb = BL(parent, 0.5 * s, CF(top - V3(0, 0.95 * s, 0)), PAL.glow, MAT.Neon)
	light(bulb, range, 1.1)
	CY(parent, 0.22 * s, 1.25 * s, CF(top - V3(0, 1.66 * s, 0)), paint, MAT.Metal)
	BL(parent, 0.32 * s, CF(top - V3(0, 1.86 * s, 0)), PAL.brass, MAT.Metal)
end

local lamps: { { pos: Vector3, line: number?, s: number? } } = {}

local function lampPost(parent, pos: Vector3, armDir: Vector3, rng: Random, lineIndex: number?, s: number?): Model
	local m = Build.model("LampPost", parent)
	local dir = V3(armDir.X, 0, armDir.Z)
	dir = if dir.Magnitude > 1e-3 then dir.Unit else V3(0, 0, -1)
	local base = CFrame.lookAt(pos, pos + dir)
	local paint = PAL.lampPaint
	local function at(y: number, z: number?): CFrame
		return base * CF(0, y, -(z or 0))
	end
	CY(m, 0.55, 2.2, at(0.12), vary(PAL.stone, rng), MAT.Limestone, 2)
	CY(m, 1.3, 1.25, at(1.0), paint, MAT.Metal, 2)
	BL(m, 1.3, at(1.65), paint, MAT.Metal)
	CY(m, 9.0, 0.42, at(6.6), paint, MAT.Metal, 2)
	CY(m, 0.3, 0.72, at(11.0), paint, MAT.Metal)
	BL(m, 0.68, at(11.4), paint, MAT.Metal)
	-- Curved arm: quarter arc from the post out over the path.
	local prev = base * V3(0, 9.6, 0)
	for i = 1, 4 do
		local t = i / 4 * pi / 2
		local p = base * V3(0, 9.6 + 1.7 * sin(t), -2.7 * (1 - cos(t)))
		ROD(m, prev, p, 0.22, paint, MAT.Metal)
		prev = p
	end
	local hang = base * V3(0, 10.85, -2.7)
	lantern(m, hang, 1, rng, 16)
	table.insert(lamps, { pos = pos, line = lineIndex, s = s })
	occAdd(pos.X, pos.Z, 1.4)
	return m
end

-------------------------------------------------------------------------------
-- Rail fence along a list of ground points (round posts, cylinder rails,
-- rounded caps). Breaks rails where a point is nil.
-------------------------------------------------------------------------------
local function railFence(parent, pts: { Vector3 | false }, rng: Random)
	local wood = vary(PAL.timber, rng)
	local prev: Vector3? = nil
	for i = 1, #pts do
		local p = pts[i]
		if p then
			local post = p :: Vector3
			CY(parent, 3.3, 0.55, CF(post + V3(0, 1.5, 0)), vary(wood, rng, 0.01, 0.03, 0.05), MAT.Wood, 2)
			BL(parent, 0.66, post + V3(0, 3.2, 0), vary(wood, rng, 0.01, 0.03, 0.05), MAT.Wood)
			if prev then
				for _, h in { 1.35, 2.55 } do
					ROD(parent, prev + V3(0, h, 0), post + V3(0, h, 0), 0.32, vary(wood, rng, 0.01, 0.03, 0.05), MAT.Wood)
				end
			end
			occAdd(post.X, post.Z, 0.7)
			prev = post
		else
			prev = nil
		end
	end
end

-------------------------------------------------------------------------------
-- Bunting: a sagging rope with small triangular flags (thin wedges).
-------------------------------------------------------------------------------
local function bunting(parent, a: Vector3, b: Vector3, rng: Random)
	local span = (b - a).Magnitude
	if span < 8 then
		return
	end
	local sag = math.clamp(span * 0.06, 1.2, 4)
	local function at(t: number): Vector3
		return a:Lerp(b, t) - V3(0, sag * 4 * t * (1 - t), 0)
	end
	local segs = 6
	local prev = a
	for i = 1, segs do
		local p = at(i / segs)
		ROD(parent, prev, p, 0.08, RGB(236, 230, 214), MAT.Fabric)
		prev = p
	end
	local horiz = V3(b.X - a.X, 0, b.Z - a.Z).Unit
	local n = floor(span / 3.3)
	local start = rng:NextInteger(1, #BUNTING_COLORS)
	for i = 1, n - 1 do
		local t = i / n
		local p = at(t)
		local col = BUNTING_COLORS[(start + i) % #BUNTING_COLORS + 1]
		-- Flat top on the rope, point hanging down (wedge Y axis points down).
		local size = V3(0.06, 1.15, 0.85)
		local cf = frame(p - V3(0, size.Y / 2 + 0.04, 0), -UP, horiz)
		WG(parent, size, cf, col, MAT.Fabric)
	end
end

-------------------------------------------------------------------------------
-- Signpost with arrow boards.
-------------------------------------------------------------------------------
local function arrowBoard(parent, center: Vector3, dir: Vector3, text: string, rng: Random)
	local d = V3(dir.X, 0, dir.Z).Unit
	local normal = d:Cross(UP)
	local cf = CFrame.fromMatrix(center, d, UP, normal)
	local col = vary(PAL.cream, rng, 0.01, 0.03, 0.03)
	local board = P(parent, V3(4.6, 0.9, 0.22), cf, col, MAT.Wood)
	signText(board, Enum.NormalId.Front, text)
	signText(board, Enum.NormalId.Back, text)
	-- Rounded tail.
	CY(parent, 0.22, 0.9, cf * CF(-2.3, 0, 0) * ANG(pi / 2, 0, 0), col, MAT.Wood)
	-- Pointed tip (two wedges).
	local tipX = 2.3
	WG(parent, V3(0.22, 0.45, 0.8), frame(cf * V3(tipX + 0.4, 0.225, 0), UP, -d), col, MAT.Wood)
	WG(parent, V3(0.22, 0.45, 0.8), frame(cf * V3(tipX + 0.4, -0.225, 0), -UP, -d), col, MAT.Wood)
end

local function signpost(parent, pos: Vector3, arrows: { { dir: Vector3, text: string } }, rng: Random)
	local m = Build.model("Signpost", parent)
	local wood = vary(PAL.timber, rng)
	BL(m, 1.4, pos + V3(0.6, 0.15, 0.3), vary(PAL.rock, rng), MAT.Limestone)
	BL(m, 1.1, pos + V3(-0.5, 0.1, -0.4), vary(PAL.stoneWarm, rng), MAT.Limestone)
	CY(m, 7.6, 0.75, CF(pos + V3(0, 3.6, 0)), wood, MAT.Wood, 2)
	CY(m, 0.3, 0.95, CF(pos + V3(0, 7.35, 0)), vary(PAL.timberDark, rng), MAT.Wood)
	BL(m, 0.95, pos + V3(0, 7.7, 0), vary(PAL.timberDark, rng), MAT.Wood)
	for i, a in arrows do
		local d = V3(a.dir.X, 0, a.dir.Z)
		if d.Magnitude > 1e-3 then
			d = d.Unit
			arrowBoard(m, pos + V3(0, 6.6 - (i - 1) * 1.15, 0) + d * 2.35, d, a.text, rng)
		end
	end
	flowerClump(m, pos + V3(0.9, 0, -0.9), rng, 0.8)
	occAdd(pos.X, pos.Z, 1.5)
	return m
end

-------------------------------------------------------------------------------
-- Plot entrances: connector strip, gate arch, mailbox, lamp.
-------------------------------------------------------------------------------
local function plotGate(parent, plot, path, rng: Random)
	local m = Build.model("PlotGate_" .. plot.id, parent)
	m:SetAttribute("PlotId", plot.id)
	local L = plot.cframe.LookVector
	L = V3(L.X, 0, L.Z).Unit
	local F = V3(plot.front.X, 0, plot.front.Z)
	local R = L:Cross(UP)

	-- Sandy connector from the claim edge to the start of the painted path.
	local reach = 14
	if path then
		local s0 = path.points[1]
		reach = math.clamp((V3(s0.X, 0, s0.Y) - F):Dot(L) + 3, 8, 24)
	end
	local a = F + L * 0.6
	local b = F + L * reach
	local gy = ground((a.X + b.X) / 2, (a.Z + b.Z) / 2)
	local strip = SLAB(m, a + V3(0, gy - 0.12, 0), b + V3(0, gy - 0.12, 0), 11, 0.3, UP, vary(PAL.sand, rng, 0.01, 0.03, 0.03), MAT.Sand)
	if strip then
		strip.Name = "Connector"
	end
	for i = 1, 4 do
		local t = (i - 0.5) / 4
		local c = a:Lerp(b, t) + R * rng:NextNumber(-2.2, 2.2)
		CY(m, 0.24, rng:NextNumber(2.4, 3.4), CF(c.X, ground(c.X, c.Z) + 0.06, c.Z), vary(PAL.stoneWarm, rng), MAT.Limestone)
	end
	for _, side in { -1, 1 } do
		for i = 1, 3 do
			local t = (i - 0.3) / 3
			local c = a:Lerp(b, t) + R * side * rng:NextNumber(6.0, 6.8)
			if WL.distanceToPlot(c.X, c.Z) > 1.5 then
				edgeStone(m, gp(c.X, c.Z), rng)
			end
		end
	end

	-- Gate arch, just outside the claim.
	local Gc = F + L * 3
	local gcf = CFrame.lookAt(V3(Gc.X, ground(Gc.X, Gc.Z), Gc.Z), V3(Gc.X, ground(Gc.X, Gc.Z), Gc.Z) + L)
	local wood = vary(PAL.timber, rng)
	local HALFW = 10
	local function at(x: number, y: number, z: number?): CFrame
		return gcf * CF(x, y, z or 0)
	end
	for _, sx in { -1, 1 } do
		local x = sx * HALFW
		CY(m, 0.7, 2.6, at(x, 0.15), vary(PAL.stone, rng), MAT.Limestone, 2)
		CY(m, 10.2, 1.7, at(x, 5.3), wood, MAT.Wood, true)
		CY(m, 0.32, 2.0, at(x, 8.9), vary(PAL.timberDark, rng), MAT.Wood)
		BL(m, 2.0, at(x, 10.4), wood, MAT.Wood)
		-- Climbing roses on the posts.
		for k = 1, 2 do
			local ang = k * 2.6 + sx
			local y = 2.5 + k * 2.6
			BL(m, rng:NextNumber(1.1, 1.5), at(x + cos(ang) * 0.85, y, sin(ang) * 0.85), vary(if k == 2 then PAL.leafLight else PAL.leafMid, rng), MAT.Smooth)
		end
		BL(m, 0.55, at(x + cos(sx) * 1.05, 5.8, sin(sx) * 1.05), vary(FLOWER_COLORS[1], rng), MAT.Smooth)
		-- Flower box outside each post.
		local bx = sx * (HALFW + 2.6)
		P(m, V3(3.2, 1.2, 1.8), at(bx, 0.6), vary(PAL.timber, rng), MAT.Wood, 2)
		BL(m, 1.4, at(bx - 0.7, 1.4), vary(PAL.leafMid, rng), MAT.Smooth)
		BL(m, 1.3, at(bx + 0.7, 1.4), vary(PAL.leafLight, rng), MAT.Smooth)
		local fc = pick(rng, FLOWER_COLORS)
		for k = 1, 3 do
			BL(m, 0.6, at(bx + (k - 2) * 0.9, 2.0 + rng:NextNumber(0, 0.25), rng:NextNumber(-0.4, 0.4)), vary(fc, rng), MAT.Smooth)
		end
	end
	-- Curved top beam.
	local function arch(t: number): Vector3
		return gcf * V3(-HALFW + 2 * HALFW * t, 10.1 + 2.6 * sin(pi * t), 0)
	end
	local prev = arch(0)
	for i = 1, 6 do
		local p = arch(i / 6)
		ROD(m, prev, p, 1.1, wood, MAT.Wood, 2)
		if i < 6 then
			BL(m, 1.1, p, wood, MAT.Wood)
		end
		prev = p
	end
	-- Hanging sign.
	local signCF = at(0, 7.7)
	local cream = vary(PAL.cream, rng, 0.01, 0.03, 0.03)
	local board = P(m, V3(8, 2.2, 0.35), signCF, cream, MAT.Wood)
	signText(board, Enum.NormalId.Front, "Plot " .. plot.id)
	signText(board, Enum.NormalId.Back, "Plot " .. plot.id)
	for _, sx in { -1, 1 } do
		CY(m, 0.35, 2.2, signCF * CF(sx * 4, 0, 0) * ANG(pi / 2, 0, 0), cream, MAT.Wood)
		local top = 10.1 + 2.6 * sin(pi * (0.5 + sx * 0.125))
		ROD(m, signCF * V3(sx * 2.5, 1.1, 0), gcf * V3(sx * 2.5, top - 0.4, 0), 0.12, RGB(96, 96, 100), MAT.Metal)
	end

	occAdd(Gc.X - R.X * HALFW, Gc.Z - R.Z * HALFW, 4)
	occAdd(Gc.X + R.X * HALFW, Gc.Z + R.Z * HALFW, 4)
	occAdd(Gc.X, Gc.Z, 6)

	-- Mailbox and gate lamp.
	local mb = F + L * 6.5 + R * 13.5
	mailbox(m, CFrame.lookAt(gp(mb.X, mb.Z), gp(mb.X, mb.Z) - R), rng, plot.id)
	occAdd(mb.X, mb.Z, 1.4)
	local lp = F + L * 5.5 - R * 13.5
	lampPost(parent.Parent and parent.Parent:FindFirstChild("Lamps") or parent, gp(lp.X, lp.Z), R, rng, nil, nil)
	return m
end

-------------------------------------------------------------------------------
-- Footbridges
-------------------------------------------------------------------------------
local function creekTangentAt(x: number, z: number): Vector2
	local best, bd = V2(1, 0), math.huge
	local pts = WL.CREEK
	for i = 1, #pts - 1 do
		local a, b = pts[i], pts[i + 1]
		local ab = b - a
		local l2 = ab:Dot(ab)
		if l2 > 0 then
			local t = math.clamp(((x - a.X) * ab.X + (z - a.Y) * ab.Y) / l2, 0, 1)
			local px, pz = a.X + ab.X * t, a.Y + ab.Y * t
			local d = (px - x) ^ 2 + (pz - z) ^ 2
			if d < bd then
				bd, best = d, ab.Unit
			end
		end
	end
	return best
end

local function footbridge(parent, info, index: number, rng: Random)
	local m = Build.model("Bridge_" .. index, parent)
	local pos = info.position
	local ang = info.pathAngle
	m:SetAttribute("BridgeIndex", index)
	m:SetAttribute("BridgeX", pos.X)
	m:SetAttribute("BridgeZ", pos.Y)
	local D = V3(sin(ang), 0, cos(ang))
	local tan = creekTangentAt(pos.X, pos.Y)
	local sinT = abs(D.X * tan.Y - D.Z * tan.X)
	local crossing = (WL.CREEK_WIDTH + 2 * WL.CREEK_BANK) / max(sinT, 0.55)
	local H = math.clamp(crossing / 2 + 5, 16, 34)
	local rise = math.clamp(H * 0.17, 2.4, 4.2)
	local deckW = 9
	local endA = pos - V2(D.X, D.Z) * H
	local endB = pos + V2(D.X, D.Z) * H
	local yA = ground(endA.X, endA.Y)
	local yB = ground(endB.X, endB.Y)
	local center = V3(pos.X, 0, pos.Y)
	local bcf = CFrame.lookAt(center, center + D) -- local -Z = along the path
	local function deckY(v: number): number
		local t = (v + H) / (2 * H)
		local base = yA + (yB - yA) * t
		return base + 0.2 + rise * (1 - (v / H) ^ 2)
	end
	local function P3(u: number, y: number, v: number): Vector3
		return bcf * V3(u, y, -v)
	end
	local wood = vary(PAL.timber, rng)
	local dark = vary(PAL.timberDark, rng)
	local N = ceil(2 * H / 2.1)
	local step = 2 * H / N
	for i = 0, N - 1 do
		local v0 = -H + i * step
		local v1 = v0 + step
		local a = P3(0, deckY(v0), v0)
		local b = P3(0, deckY(v1), v1)
		local dir = (b - a).Unit
		local nrm = (bcf.RightVector):Cross(dir)
		if nrm.Y < 0 then
			nrm = -nrm
		end
		local plank = SLAB(m, a - nrm * 0.3, b - nrm * 0.3 + dir * 0.06, deckW, 0.6, nrm, vary(wood, rng, 0.01, 0.04, 0.07), MAT.Wood, 2)
		if plank then
			plank.Name = "Deck"
			plank.CanCollide = true
		end
		Build.throttle()
	end
	-- Rounded fascia beams along both deck edges.
	for _, su in { -1, 1 } do
		local prev: Vector3? = nil
		for i = 0, 8 do
			local v = -H + i * (2 * H / 8)
			local p = P3(su * (deckW / 2 + 0.1), deckY(v) - 0.65, v)
			if prev then
				ROD(m, prev, p, 0.9, dark, MAT.Wood)
			end
			prev = p
		end
	end
	-- Under-arch beams (soft cylinders following the arc).
	for _, su in { -0.3, 0.3 } do
		local prev: Vector3? = nil
		for i = 0, 6 do
			local v = -H * 0.85 + i * (H * 1.7 / 6)
			local p = P3(su * deckW, deckY(v) - 1.4 - 0.5 * (1 - (v / H) ^ 2), v)
			if prev then
				ROD(m, prev, p, 0.8, dark, MAT.Wood)
			end
			prev = p
		end
	end
	-- Stone abutments at both ends (on the bank tops).
	for _, sv in { -1, 1 } do
		local v = sv * (H - 1.5)
		local y = deckY(v)
		local c = P3(0, y - 1.6, v)
		P(m, V3(deckW + 2.4, 2.8, 3.2), bcf * CF(0, y - 1.6, -v), vary(PAL.stone, rng), MAT.Limestone, 2)
		for _, su in { -1, 1 } do
			CY(m, 3.0, 3.2, bcf * CF(su * (deckW / 2 + 1.2), y - 1.4, -v), vary(PAL.stone, rng), MAT.Limestone, 2)
			BL(m, 1.4, P3(su * (deckW / 2 + 2.2), ground(c.X, c.Z) + 0.3, v - sv * 1.2), vary(PAL.rock, rng), MAT.Limestone)
		end
	end
	-- Railings: posts following the arch, a rounded top rail, lanterns at the ends.
	local postN = ceil(2 * H / 4.4)
	for _, su in { -1, 1 } do
		local prevTop: Vector3? = nil
		local prevMid: Vector3? = nil
		for i = 0, postN do
			local v = -H + 1.2 + i * ((2 * H - 2.4) / postN)
			local y = deckY(v)
			local u = su * (deckW / 2 - 0.35)
			local isEnd = i == 0 or i == postN
			local hPost = if isEnd then 4.4 else 3.4
			CY(m, hPost, if isEnd then 0.8 else 0.5, CF(P3(u, y + hPost / 2 - 0.1, v)), wood, MAT.Wood, 2)
			local top = P3(u, y + 3.1, v)
			local mid = P3(u, y + 1.7, v)
			if prevTop then
				ROD(m, prevTop, top, 0.38, wood, MAT.Wood, 2)
				ROD(m, prevMid :: Vector3, mid, 0.26, wood, MAT.Wood)
			end
			if isEnd then
				lantern(m, P3(u, y + 4.3 + 1.9 * 0.7, v), 0.7, rng, 12)
				CY(m, 0.3, 1.0, CF(P3(u, y + 4.35, v)), dark, MAT.Wood)
			else
				BL(m, 0.6, P3(u, y + 3.4, v), wood, MAT.Wood)
			end
			prevTop, prevMid = top, mid
		end
	end
	-- Flower pots at the four corners.
	for _, sv in { -1, 1 } do
		for _, su in { -1, 1 } do
			local p = P3(su * (deckW / 2 + 4.2), 0, sv * (H + 1.6))
			if WL.distanceToCreek(p.X, p.Z, 40) > 1 and WL.distanceToPath(p.X, p.Z, 40) > 0.6 then
				flowerPot(m, CF(p.X, ground(p.X, p.Z), p.Z), rng, 1.1)
			end
		end
	end
	table.insert(bridgeZones, { x = pos.X, z = pos.Y, r = H + 4 })
	occAdd(pos.X, pos.Y, H + 3)
	return m
end

-------------------------------------------------------------------------------
-- Building helpers (all in a local frame `cf`: base at floor level, front
-- towards local -Z).
-------------------------------------------------------------------------------

-- Stone plinth that reaches `depth` below the floor so nothing floats.
local function plinth(m, cf: CFrame, w: number, d: number, depth: number, rng: Random)
	local col = vary(PAL.stone, rng)
	local h = depth + 0.05
	P(m, V3(w, h, d), cf * CF(0, -h / 2 + 0.05, 0), col, MAT.Limestone, true)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			CY(m, h, 1.0, cf * CF(sx * w / 2, -h / 2 + 0.05, sz * d / 2), col, MAT.Limestone)
		end
	end
end

-- Gable roof with its ridge along local X.
local function gableRoof(m, cf: CFrame, W: number, D: number, H: number, Hr: number, ov: number, color: Color3, rng: Random, gableColor: Color3?)
	local tanA = Hr / (D / 2)
	local half = W / 2 + ov
	local ridgeY = H + Hr
	for _, sz in { -1, 1 } do
		local eave = V3(0, H - ov * tanA, sz * (D / 2 + ov))
		local ridge = V3(0, ridgeY, 0)
		local dir = (ridge - eave).Unit
		local n = V3(0, abs(dir.Z), sz * dir.Y)
		local nw = cf:VectorToWorldSpace(n)
		local slopeLen = (ridge - eave).Magnitude
		SLAB(m, cf * (eave + n * 0.35), cf * (ridge + n * 0.35 + dir * 0.35), 2 * half, 0.7, nw, vary(color, rng, 0.01, 0.03, 0.04), MAT.Smooth, true)
		-- Layered courses for a soft tiled look.
		for k = 0, 2 do
			local t0 = k / 3 * slopeLen
			local a = eave + dir * t0 + n * 0.8
			local b = eave + dir * (t0 + slopeLen * 0.24) + n * 0.8
			SLAB(m, cf * a, cf * b, 2 * half + 0.1, 0.25, nw, vary(color, rng, 0.01, 0.05, 0.08), MAT.Smooth)
		end
		-- Rounded eave and verge rolls.
		ROD(m, cf * (eave + n * 0.35 + V3(-half - 0.1, 0, 0)), cf * (eave + n * 0.35 + V3(half + 0.1, 0, 0)), 0.85, vary(color, rng, 0.01, 0.03, 0.06), MAT.Smooth)
		for _, sx in { -1, 1 } do
			ROD(m, cf * (eave + n * 0.5 + V3(sx * half, 0, 0)), cf * (ridge + n * 0.5 + V3(sx * half, 0, 0)), 0.7, vary(color, rng, 0.01, 0.03, 0.06), MAT.Smooth)
		end
	end
	ROD(m, cf * V3(-half - 0.3, ridgeY + 0.75, 0), cf * V3(half + 0.3, ridgeY + 0.75, 0), 1.15, vary(color, rng, 0.01, 0.03, 0.03), MAT.Smooth)
	BL(m, 1.3, cf * V3(-half - 0.3, ridgeY + 0.75, 0), color, MAT.Smooth)
	BL(m, 1.3, cf * V3(half + 0.3, ridgeY + 0.75, 0), color, MAT.Smooth)
	-- Gable triangles.
	local gc = gableColor or PAL.cream
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			local c = cf * V3(sx * (W / 2 - 0.45), H + Hr / 2, sz * D / 4)
			WG(m, V3(0.9, Hr, D / 2), frame(c, cf.UpVector, cf:VectorToWorldSpace(V3(0, 0, -sz))), gc, MAT.Plaster, 2)
		end
	end
end

-- A window on a wall. face: CFrame at the window centre on the wall surface,
-- LookVector pointing out of the wall.
local function window(m, face: CFrame, w: number, h: number, full: boolean, rng: Random, paint: Color3)
	P(m, V3(w, h, 0.2), face * CF(0, 0, -0.05), vary(PAL.windowLit, rng, 0.01, 0.03, 0.02), MAT.Smooth)
	local frameCol = vary(PAL.cream, rng, 0.01, 0.02, 0.02)
	P(m, V3(0.18, h, 0.16), face * CF(0, 0, -0.2), frameCol, MAT.Wood)
	P(m, V3(w, 0.18, 0.16), face * CF(0, 0, -0.2), frameCol, MAT.Wood)
	ROD(m, face * V3(-w / 2 - 0.3, -h / 2 - 0.15, -0.3), face * V3(w / 2 + 0.3, -h / 2 - 0.15, -0.3), 0.45, vary(PAL.timber, rng), MAT.Wood)
	ROD(m, face * V3(-w / 2 - 0.25, h / 2 + 0.2, -0.25), face * V3(w / 2 + 0.25, h / 2 + 0.2, -0.25), 0.5, vary(PAL.timber, rng), MAT.Wood)
	if full then
		for _, sx in { -1, 1 } do
			P(m, V3(w * 0.48, h + 0.2, 0.15), face * CF(sx * (w * 0.74 + 0.12), 0, -0.18), vary(paint, rng), MAT.Wood)
		end
		P(m, V3(w + 0.4, 0.6, 0.7), face * CF(0, -h / 2 - 0.7, -0.5), vary(PAL.timber, rng), MAT.Wood)
		BL(m, 0.9, face * CF(0, -h / 2 - 0.3, -0.5), vary(PAL.leafMid, rng), MAT.Smooth)
		local fc = pick(rng, FLOWER_COLORS)
		for k = 1, 3 do
			BL(m, 0.55, face * CF((k - 2) * w * 0.32, -h / 2 - 0.2, -0.55), vary(fc, rng), MAT.Smooth)
		end
	end
end

-- Arched door on a wall face (face as for window, centre at the door's bottom middle).
local function door(m, face: CFrame, w: number, h: number, paint: Color3, rng: Random)
	local col = vary(paint, rng)
	P(m, V3(w, h - w / 2, 0.3), face * CF(0, (h - w / 2) / 2, -0.12), col, MAT.Wood)
	CY(m, 0.3, w, face * CF(0, h - w / 2, -0.12) * ANG(pi / 2, 0, 0), col, MAT.Wood)
	CY(m, 0.2, w + 0.7, face * CF(0, h - w / 2, -0.02) * ANG(pi / 2, 0, 0), vary(PAL.timber, rng), MAT.Wood)
	for _, sx in { -1, 1 } do
		P(m, V3(0.35, h - w / 2, 0.25), face * CF(sx * (w / 2 + 0.17), (h - w / 2) / 2, -0.05), vary(PAL.timber, rng), MAT.Wood)
	end
	BL(m, 0.3, face * CF(w * 0.3, h * 0.45, -0.35), PAL.brass, MAT.Metal)
end

-- Little wall lantern with a warm light.
local function wallLantern(m, face: CFrame, rng: Random)
	ROD(m, face * V3(0, 0, 0), face * V3(0, 0, -0.7), 0.15, PAL.lampPaint, MAT.Metal)
	local c = face * V3(0, -0.4, -0.8)
	CY(m, 0.2, 0.75, CF(c + V3(0, 0.45, 0)), PAL.lampPaint, MAT.Metal)
	local g = CY(m, 0.7, 0.55, CF(c), RGB(255, 242, 214), MAT.Glass)
	g.Transparency = 0.4
	local b = BL(m, 0.32, c, PAL.glow, MAT.Neon)
	light(b, 10, 0.8)
end

-------------------------------------------------------------------------------
-- Filler buildings. Each takes (m, cf, rng, depth, G) where G(lx, lz) gives
-- a ground CFrame at a local offset (building yaw), and returns nothing.
-------------------------------------------------------------------------------
local Structures = {}

function Structures.cottage(m, cf: CFrame, rng: Random, depth: number, G)
	local W = rng:NextNumber(15, 19)
	local D = rng:NextNumber(11.5, 13.5)
	local H = 8.6
	local Hr = D * 0.48
	local roofCol = if rng:NextNumber() < 0.55 then PAL.roofTerra else PAL.roofSlate
	local wallCol = vary(if rng:NextNumber() < 0.6 then PAL.cream else RGB(246, 226, 200), rng, 0.01, 0.03, 0.02)
	local paint = pick(rng, PAINT_COLORS)
	plinth(m, cf, W + 1.2, D + 1.2, depth, rng)
	P(m, V3(W, H, D), cf * CF(0, H / 2, 0), wallCol, MAT.Plaster, true)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			CY(m, H, 1.0, cf * CF(sx * W / 2, H / 2, sz * D / 2), vary(PAL.timber, rng), MAT.Wood)
		end
	end
	local plate = vary(PAL.timber, rng)
	for _, sz in { -1, 1 } do
		ROD(m, cf * V3(-W / 2, H - 0.1, sz * D / 2), cf * V3(W / 2, H - 0.1, sz * D / 2), 0.8, plate, MAT.Wood)
		ROD(m, cf * V3(-W / 2, H * 0.47, sz * D / 2), cf * V3(W / 2, H * 0.47, sz * D / 2), 0.55, plate, MAT.Wood)
	end
	for _, sx in { -1, 1 } do
		ROD(m, cf * V3(sx * W / 2, H - 0.1, -D / 2), cf * V3(sx * W / 2, H - 0.1, D / 2), 0.8, plate, MAT.Wood)
	end
	gableRoof(m, cf, W, D, H, Hr, 1.3, roofCol, rng, wallCol)
	-- Chimney.
	local chx = (if rng:NextNumber() < 0.5 then -1 else 1) * W * 0.3
	local chz = D * 0.18
	local chTop = H + Hr + 1.6
	local stone = vary(PAL.stone, rng)
	CY(m, chTop - H, 2.3, cf * CF(chx, (H + chTop) / 2, chz), stone, MAT.Limestone, true)
	CY(m, 0.45, 2.8, cf * CF(chx, chTop, chz), vary(PAL.stoneWarm, rng), MAT.Limestone)
	local pot = CY(m, 0.9, 1.0, cf * CF(chx, chTop + 0.6, chz), vary(PAL.terracottaPot, rng), MAT.Smooth)
	if rng:NextNumber() < 0.6 then
		smoke(pot)
	end
	-- Front: door, two full windows, wall lantern.
	local dx = 0
	local faceF = CFrame.lookAt((cf * CF(dx, 0, -D / 2)).Position, (cf * CF(dx, 0, -D / 2 - 1)).Position)
	door(m, faceF, 2.8, 6.0, paint, rng)
	wallLantern(m, faceF * CF(0, 7.4, 0), rng)
	for _, sx in { -1, 1 } do
		local wx = sx * (W * 0.29)
		local face = CFrame.lookAt((cf * CF(wx, 4.6, -D / 2)).Position, (cf * CF(wx, 4.6, -D / 2 - 1)).Position)
		window(m, face, 2.4, 2.4, true, rng, paint)
	end
	-- Sides and back: simple windows.
	for _, sx in { -1, 1 } do
		local face = CFrame.lookAt((cf * CF(sx * W / 2, 4.6, 0)).Position, (cf * CF(sx * W / 2 + sx, 4.6, 0)).Position)
		window(m, face, 2.0, 2.2, false, rng, paint)
		local gface = CFrame.lookAt((cf * CF(sx * (W / 2 - 0.05), H + Hr * 0.38, 0)).Position, (cf * CF(sx * W, H + Hr * 0.38, 0)).Position)
		window(m, gface, 1.4, 1.4, false, rng, paint)
	end
	local back = CFrame.lookAt((cf * CF(0, 4.6, D / 2)).Position, (cf * CF(0, 4.6, D / 2 + 1)).Position)
	window(m, back, 2.2, 2.2, false, rng, paint)
	-- Front garden: stepping stones, flower beds, bushes, a bench or barrel.
	for i = 1, 3 do
		local g = G(dx + rng:NextNumber(-0.3, 0.3), -D / 2 - 1.2 - i * 2.2)
		CY(m, 0.26, rng:NextNumber(1.8, 2.3), g * CF(0, 0.04, 0), vary(PAL.stoneWarm, rng), MAT.Limestone)
	end
	for _, sx in { -1, 1 } do
		bush(m, G(sx * (W / 2 + 1.4), -D / 2 - 1.2).Position, rng, rng:NextNumber(2.4, 3.2), if rng:NextNumber() < 0.4 then FLOWER_COLORS[1] else nil)
		for k = 1, 2 do
			flowerClump(m, G(dx + sx * (2.6 + k * 2.4), -D / 2 - 1.3).Position, rng, 0.85)
		end
	end
	if rng:NextNumber() < 0.5 then
		barrel(m, G(W / 2 + 1.8, D * 0.1), rng)
	else
		flowerPot(m, G(W / 2 + 1.6, -D * 0.1), rng)
		flowerPot(m, G(W / 2 + 1.4, D * 0.15), rng, 0.8)
	end
end

function Structures.shed(m, cf: CFrame, rng: Random, depth: number, G)
	local W, D, H = 7.5, 5.5, 6.2
	local wood = vary(PAL.timber, rng)
	local paint = pick(rng, PAINT_COLORS)
	plinth(m, cf, W + 0.8, D + 0.8, depth, rng)
	P(m, V3(W, H, D), cf * CF(0, H / 2, 0), wood, MAT.Wood, true)
	-- Board battens on the front.
	for i = -2, 2 do
		if i ~= 0 then
			P(m, V3(0.3, H - 0.4, 0.15), cf * CF(i * 1.4, H / 2, -D / 2 - 0.07), vary(PAL.timberDark, rng), MAT.Wood)
		end
	end
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			CY(m, H + 0.6, 0.6, cf * CF(sx * W / 2, (H + 0.6) / 2, sz * D / 2), vary(PAL.timberDark, rng), MAT.Wood)
		end
	end
	-- Lean-to roof sloping to the back.
	local a = cf * V3(0, H + 1.4, -D / 2 - 1.0)
	local b = cf * V3(0, H + 0.1, D / 2 + 1.0)
	local roofCol = vary(if rng:NextNumber() < 0.5 then PAL.roofSlate else PAL.barnRed, rng)
	SLAB(m, a, b, W + 1.6, 0.5, cf.UpVector, roofCol, MAT.Smooth, true)
	ROD(m, a + cf.RightVector * -(W / 2 + 0.8), a + cf.RightVector * (W / 2 + 0.8), 0.6, roofCol, MAT.Smooth)
	ROD(m, b + cf.RightVector * -(W / 2 + 0.8), b + cf.RightVector * (W / 2 + 0.8), 0.6, roofCol, MAT.Smooth)
	for _, sx in { -1, 1 } do
		WG(m, V3(0.4, 1.3, D), frame(cf * V3(sx * (W / 2 - 0.2), H + 0.65, 0), cf.UpVector, cf.LookVector), wood, MAT.Wood)
	end
	local face = CFrame.lookAt((cf * CF(0, 0, -D / 2)).Position, (cf * CF(0, 0, -D / 2 - 1)).Position)
	door(m, face * CF(-1.6, 0, -0.08), 2.2, 4.8, paint, rng)
	local side = CFrame.lookAt((cf * CF(W / 2, 3.8, 0)).Position, (cf * CF(W / 2 + 1, 3.8, 0)).Position)
	window(m, side, 1.8, 1.6, true, rng, paint)
	-- Tools and clutter.
	local rakeBase = G(1.6, -D / 2 - 0.6).Position
	ROD(m, rakeBase, rakeBase + cf:VectorToWorldSpace(V3(0.3, 5.0, 0.4)), 0.18, vary(PAL.timber, rng), MAT.Wood)
	ROD(m, rakeBase + cf:VectorToWorldSpace(V3(-0.5, 0.15, -0.05)), rakeBase + cf:VectorToWorldSpace(V3(0.6, 0.15, -0.05)), 0.2, RGB(120, 124, 128), MAT.Metal)
	barrel(m, G(-W / 2 - 1.5, -1.0), rng)
	flowerPot(m, G(2.9, -D / 2 - 1.0), rng)
	bush(m, G(W / 2 + 1.0, D / 2 + 0.5).Position, rng, 2.6)
end

function Structures.greenhouse(m, cf: CFrame, rng: Random, depth: number, G)
	local W, D, H, Hr = 14, 9, 5.2, 3.4
	local white = RGB(242, 244, 238)
	plinth(m, cf, W + 0.6, D + 0.6, depth, rng)
	P(m, V3(W, 1.3, D), cf * CF(0, 0.65, 0), vary(PAL.stone, rng), MAT.Limestone, true)
	local glassCol = RGB(214, 238, 232)
	for _, sz in { -1, 1 } do
		local g = P(m, V3(W - 0.2, H - 1.3, 0.2), cf * CF(0, 1.3 + (H - 1.3) / 2, sz * (D / 2 - 0.1)), glassCol, MAT.Glass, 2)
		g.Transparency = 0.55
	end
	for _, sx in { -1, 1 } do
		local g = P(m, V3(0.2, H - 1.3, D - 0.2), cf * CF(sx * (W / 2 - 0.1), 1.3 + (H - 1.3) / 2, 0), glassCol, MAT.Glass, 2)
		g.Transparency = 0.55
		for _, sz in { -1, 1 } do
			local c = cf * V3(sx * (W / 2 - 0.1), H + Hr / 2, sz * D / 4)
			local w = WG(m, V3(0.2, Hr, D / 2), frame(c, cf.UpVector, cf:VectorToWorldSpace(V3(0, 0, -sz))), glassCol, MAT.Glass)
			w.Transparency = 0.55
		end
	end
	for _, sz in { -1, 1 } do
		local eave = cf * V3(0, H, sz * D / 2)
		local ridge = cf * V3(0, H + Hr, 0)
		local dir = (ridge - eave).Unit
		local nrm = cf.RightVector:Cross(dir)
		if nrm.Y < 0 then
			nrm = -nrm
		end
		local roof = SLAB(m, eave, ridge, W, 0.2, nrm, glassCol, MAT.Glass, 2)
		if roof then
			roof.Transparency = 0.5
		end
		for i = 0, 5 do
			local x = -W / 2 + i * W / 5
			ROD(m, eave + cf.RightVector * x + nrm * 0.15, ridge + cf.RightVector * x + nrm * 0.15, 0.25, white, MAT.Smooth)
			CY(m, H - 1.3, 0.28, cf * CF(x, 1.3 + (H - 1.3) / 2, sz * D / 2), white, MAT.Smooth)
		end
		ROD(m, cf * V3(-W / 2, H, sz * D / 2), cf * V3(W / 2, H, sz * D / 2), 0.32, white, MAT.Smooth)
	end
	ROD(m, cf * V3(-W / 2 - 0.2, H + Hr + 0.1, 0), cf * V3(W / 2 + 0.2, H + Hr + 0.1, 0), 0.4, white, MAT.Smooth)
	-- Benches of seedlings inside.
	for _, sz in { -1, 1 } do
		P(m, V3(W - 3, 0.3, 2.0), cf * CF(0, 2.8, sz * 2.4), vary(PAL.timber, rng), MAT.Wood)
		for i = 1, 6 do
			local x = -W / 2 + 2.2 + (i - 1) * (W - 4.4) / 5
			BL(m, rng:NextNumber(0.9, 1.3), cf * CF(x, 3.4, sz * 2.4), vary(if i % 2 == 0 then PAL.leafLight else PAL.leafMid, rng), MAT.Smooth)
			if i % 2 == 1 then
				BL(m, 0.4, cf * CF(x + 0.2, 3.9, sz * 2.4), vary(pick(rng, FLOWER_COLORS), rng), MAT.Smooth)
			end
		end
	end
	local face = CFrame.lookAt((cf * CF(0, 0, -D / 2)).Position, (cf * CF(0, 0, -D / 2 - 1)).Position)
	door(m, face * CF(0, 1.3, -0.05), 2.2, 3.8, RGB(150, 196, 170), rng)
	for _, sx in { -1, 1 } do
		flowerPot(m, G(sx * 2.4, -D / 2 - 1.2), rng)
		flowerClump(m, G(sx * (W / 2 + 1.2), -D / 2 + 1).Position, rng)
	end
	trough(m, G(W / 2 + 2.0, 1.0) * ANG(0, pi / 2, 0), rng)
end

function Structures.coop(m, cf: CFrame, rng: Random, depth: number, G)
	local W, D, H = 6.5, 5, 4
	local paint = vary(PAL.barnRed, rng)
	local wood = vary(PAL.timber, rng)
	local lift = 2.0
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			CY(m, lift + 0.4 + depth, 0.6, cf * CF(sx * (W / 2 - 0.4), (lift + 0.4 - depth) / 2, sz * (D / 2 - 0.4)), wood, MAT.Wood, 2)
		end
	end
	P(m, V3(W, H, D), cf * CF(0, lift + H / 2, 0), paint, MAT.Wood, true)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			CY(m, H, 0.5, cf * CF(sx * W / 2, lift + H / 2, sz * D / 2), vary(PAL.cream, rng), MAT.Wood)
		end
	end
	gableRoof(m, cf * CF(0, lift, 0), W, D, H, 2.2, 0.8, PAL.roofSlate, rng, paint)
	local face = CFrame.lookAt((cf * CF(-1.2, lift, -D / 2)).Position, (cf * CF(-1.2, lift, -D / 2 - 1)).Position)
	door(m, face, 1.3, 2.0, PAL.cream, rng)
	local wface = CFrame.lookAt((cf * CF(1.6, lift + 2.4, -D / 2)).Position, (cf * CF(1.6, lift + 2.4, -D / 2 - 1)).Position)
	window(m, wface, 1.2, 1.0, false, rng, PAL.cream)
	-- Ramp with slats.
	local top = cf * V3(-1.2, lift + 0.05, -D / 2 - 0.1)
	local bottom = G(-1.2, -D / 2 - 4.2).Position + V3(0, 0.1, 0)
	SLAB(m, top, bottom, 1.4, 0.2, cf.UpVector, wood, MAT.Wood, 2)
	for i = 1, 4 do
		local p = top:Lerp(bottom, i / 5) + V3(0, 0.15, 0)
		ROD(m, p - cf.RightVector * 0.7, p + cf.RightVector * 0.7, 0.18, vary(PAL.timberDark, rng), MAT.Wood)
	end
	-- Nesting box.
	P(m, V3(1.6, 1.8, 3.4), cf * CF(W / 2 + 0.8, lift + 1.2, 0), paint, MAT.Wood)
	SLAB(m, cf * V3(W / 2 + 0.05, lift + 2.4, 0), cf * V3(W / 2 + 1.8, lift + 1.95, 0), 3.8, 0.25, cf.UpVector, PAL.roofSlate, MAT.Smooth)
	-- Small fenced run behind (no animals).
	local runPts = {}
	for i = 0, 6 do
		local lx = -W / 2 - 1 + i * ((W + 2) / 6)
		runPts[#runPts + 1] = G(lx, D / 2 + 7).Position
	end
	local fence = {}
	table.insert(fence, G(-W / 2 - 1, D / 2 + 0.5).Position)
	table.insert(fence, G(-W / 2 - 1, D / 2 + 3.8).Position)
	for _, p in runPts do
		table.insert(fence, p)
	end
	table.insert(fence, G(W / 2 + 1, D / 2 + 3.8).Position)
	table.insert(fence, G(W / 2 + 1, D / 2 + 0.5).Position)
	railFence(m, fence, rng)
	-- Feed trough and straw.
	P(m, V3(3, 0.6, 0.9), G(0, D / 2 + 3.8) * CF(0, 0.3, 0), wood, MAT.Wood)
	BL(m, 1.8, G(-1.6, D / 2 + 5.4).Position, vary(PAL.hay, rng), MAT.Fabric)
	BL(m, 1.4, G(1.8, D / 2 + 5.6).Position, vary(PAL.hay, rng), MAT.Fabric)
end

function Structures.well(m, cf: CFrame, rng: Random, depth: number, G)
	local stone = vary(PAL.stone, rng)
	CY(m, 2.4 + depth, 5.0, cf * CF(0, (2.4 - depth) / 2, 0), stone, MAT.Limestone, true)
	CY(m, 0.2, 4.2, cf * CF(0, 2.15, 0), RGB(70, 120, 140), MAT.Glass)
	for i = 0, 9 do
		local a = i / 10 * pi * 2
		CY(m, 0.55, 1.5, cf * CF(cos(a) * 2.3, 2.55, sin(a) * 2.3) * ANG(0, -a, 0), vary(PAL.stoneWarm, rng), MAT.Limestone)
	end
	for i = 1, 3 do
		local a = rng:NextNumber(0, pi * 2)
		BL(m, rng:NextNumber(0.8, 1.2), cf * CF(cos(a) * 2.45, rng:NextNumber(0.6, 2.0), sin(a) * 2.45), vary(PAL.moss, rng), MAT.Smooth)
	end
	local wood = vary(PAL.timber, rng)
	for _, sx in { -1, 1 } do
		CY(m, 6.4, 0.6, cf * CF(sx * 2.7, 3.2, 0), wood, MAT.Wood, 2)
	end
	ROD(m, cf * V3(-3.0, 5.0, 0), cf * V3(3.0, 5.0, 0), 0.6, vary(PAL.timberDark, rng), MAT.Wood)
	CY(m, 1.4, 0.9, cf * CF(0, 5.0, 0) * ANG(0, 0, pi / 2), vary(PAL.timberDark, rng), MAT.Wood)
	ROD(m, cf * V3(3.0, 5.0, 0), cf * V3(3.5, 5.0, 0), 0.2, RGB(110, 110, 116), MAT.Metal)
	ROD(m, cf * V3(3.5, 5.0, 0), cf * V3(3.5, 4.2, 0), 0.2, RGB(110, 110, 116), MAT.Metal)
	ROD(m, cf * V3(0, 4.6, 0), cf * V3(0, 3.6, 0), 0.1, RGB(210, 196, 160), MAT.Fabric)
	CY(m, 1.0, 1.0, cf * CF(0, 3.1, 0), wood, MAT.Wood)
	CY(m, 0.14, 1.08, cf * CF(0, 3.3, 0), RGB(96, 104, 100), MAT.Metal)
	gableRoof(m, cf * CF(0, 6.2, 0), 5.0, 4.4, 0, 1.8, 0.6, PAL.roofTerra, rng, wood)
	for i = 1, 2 do
		local a = rng:NextNumber(0, pi * 2)
		bush(m, G(cos(a) * 4.6, sin(a) * 4.6).Position, rng, 2.2)
	end
	for _, sx in { -1, 1 } do
		flowerClump(m, G(sx * 3.6, -3.4).Position, rng)
	end
	milkChurn(m, G(-3.8, 2.0), rng)
end

function Structures.beehives(m, cf: CFrame, rng: Random, depth: number, G)
	local straw = vary(PAL.hay, rng)
	for i = -1, 1, 2 do
		-- Traditional straw skep on a stump.
		local g = G(i * 3.2, -1.0)
		CY(m, 1.3, 1.8, g * CF(0, 0.6, 0), vary(PAL.trunk, rng), MAT.Wood, 2)
		CY(m, 0.15, 2.0, g * CF(0, 1.3, 0), vary(PAL.timber, rng), MAT.Wood)
		for k = 0, 2 do
			CY(m, 0.6, 2.0 - k * 0.45, g * CF(0, 1.65 + k * 0.55, 0), vary(straw, rng, 0.01, 0.03, 0.05), MAT.Fabric)
		end
		BL(m, 0.9, g * CF(0, 3.1, 0), straw, MAT.Fabric)
		BL(m, 0.35, g * CF(0, 1.75, -0.95), RGB(70, 60, 50), MAT.Smooth)
	end
	for i = -1, 1, 2 do
		-- Painted box hive on legs.
		local g = G(i * 4.2, 3.2)
		local col = vary(if i < 0 then PAL.cream else RGB(240, 220, 160), rng)
		for _, sx in { -1, 1 } do
			ROD(m, g * V3(sx * 0.9, 0, -0.7), g * V3(sx * 0.9, 1.2, -0.7), 0.25, PAL.timber, MAT.Wood)
			ROD(m, g * V3(sx * 0.9, 0, 0.7), g * V3(sx * 0.9, 1.2, 0.7), 0.25, PAL.timber, MAT.Wood)
		end
		for k = 0, 2 do
			P(m, V3(2.2, 0.85, 1.9), g * CF(0, 1.6 + k * 0.88, 0), vary(col, rng, 0.01, 0.03, 0.03), MAT.Wood, 2)
		end
		SLAB(m, g * V3(0, 4.3, -1.2), g * V3(0, 4.3, 1.2), 2.6, 0.35, UP, PAL.roofSlate, MAT.Smooth)
		BL(m, 0.5, g * CF(0, 4.5, 0), PAL.roofSlate, MAT.Smooth)
	end
	local beeSpot = P(m, V3(8, 3, 6), cf * CF(0, 3.2, 1), RGB(255, 255, 255), MAT.Smooth)
	beeSpot.Transparency = 1
	bees(beeSpot)
	-- Lavender and wildflower borders.
	for i = 0, 6 do
		local a = pi + i / 6 * pi
		lavender(m, G(cos(a) * 8.5, sin(a) * 6.5 + 1).Position, rng)
	end
	for i = 1, 3 do
		flowerClump(m, G(-5 + i * 2.6, -5.2).Position, rng)
	end
	-- Low rail fence round the back.
	local pts = {}
	for i = 0, 6 do
		local a = i / 6 * pi
		table.insert(pts, G(cos(a) * 9.5, sin(a) * 7 + 1.5).Position)
	end
	railFence(m, pts, rng)
	-- A honey stand.
	local stand = G(6.5, -4.0)
	P(m, V3(2.6, 0.25, 1.4), stand * CF(0, 2.4, 0), vary(PAL.timber, rng), MAT.Wood, 2)
	for _, sx in { -1, 1 } do
		ROD(m, stand * V3(sx * 1.1, 0, 0), stand * V3(sx * 1.1, 2.3, 0), 0.25, PAL.timber, MAT.Wood)
	end
	for k = 1, 3 do
		CY(m, 0.6, 0.5, stand * CF(-0.8 + (k - 1) * 0.8, 2.82, 0), RGB(240, 176, 60), MAT.Glass).Transparency = 0.15
	end
end

function Structures.haybarn(m, cf: CFrame, rng: Random, depth: number, G)
	local W, D, H = 14, 9, 7.5
	local wood = vary(PAL.timber, rng)
	for ix = -1, 1 do
		for _, sz in { -1, 1 } do
			local x, z = ix * W / 2, sz * D / 2
			local g = G(x, z)
			CY(m, 0.6, 1.6, g * CF(0, 0.2, 0), vary(PAL.stone, rng), MAT.Limestone)
			local baseY = g.Position.Y
			local topY = (cf * V3(0, H, 0)).Y
			CY(m, topY - baseY, 0.9, CF((cf * V3(x, 0, z)).X, (topY + baseY) / 2, (cf * V3(x, 0, z)).Z), wood, MAT.Wood, true)
		end
		ROD(m, cf * V3(ix * W / 2, H - 0.3, -D / 2), cf * V3(ix * W / 2, H - 0.3, D / 2), 0.6, wood, MAT.Wood)
	end
	for _, sz in { -1, 1 } do
		ROD(m, cf * V3(-W / 2, H - 0.3, sz * D / 2), cf * V3(W / 2, H - 0.3, sz * D / 2), 0.7, wood, MAT.Wood)
		for _, sx in { -1, 1 } do
			ROD(m, cf * V3(sx * W / 2, H - 2.2, sz * D / 2), cf * V3(sx * (W / 2 - 1.8), H - 0.3, sz * D / 2), 0.4, wood, MAT.Wood)
		end
	end
	gableRoof(m, cf, W, D, H, 3.6, 1.2, PAL.barnRed, rng, vary(PAL.timber, rng))
	-- Hay inside.
	for i = 0, 2 do
		hayBale(m, G(-4.5 + i * 4.5, -1.6) * ANG(0, pi / 2, 0), rng)
		hayBale(m, G(-4.5 + i * 4.5, 1.8) * ANG(0, pi / 2, 0), rng)
	end
	hayBale(m, G(-2.25, 0.1) * CF(0, 2.9, 0) * ANG(0, pi / 2, 0), rng)
	hayBale(m, G(2.25, 0.1) * CF(0, 2.9, 0) * ANG(0, pi / 2, 0), rng)
	for i = 1, 3 do
		BL(m, rng:NextNumber(1.6, 2.4), G(rng:NextNumber(-6, 6), -D / 2 - rng:NextNumber(0.5, 1.5)).Position, vary(PAL.hay, rng), MAT.Fabric)
	end
	-- Pitchfork leaning on a post.
	local pf = G(W / 2 + 0.8, -D / 2 + 0.6).Position
	ROD(m, pf, pf + cf:VectorToWorldSpace(V3(-0.5, 5.0, 0.2)), 0.18, PAL.timber, MAT.Wood)
	cart(m, G(W / 2 + 5.0, 0) * ANG(0, rad(15), 0), rng)
end

function Structures.orchard(m, cf: CFrame, rng: Random, depth: number, G)
	local fruit = if rng:NextNumber() < 0.5 then RGB(220, 64, 56) else RGB(244, 150, 50)
	for ix = -1, 1 do
		for iz = -1, 1 do
			local g = G(ix * 9 + rng:NextNumber(-1, 1), iz * 9 + rng:NextNumber(-1, 1))
			local p = g.Position
			local h = rng:NextNumber(3.6, 4.6)
			local lean = V3(rng:NextNumber(-0.4, 0.4), 0, rng:NextNumber(-0.4, 0.4))
			local top = p + V3(0, h, 0) + lean
			ROD(m, p - V3(0, 0.3, 0), top, 0.75, vary(PAL.trunk, rng), MAT.Wood, 2)
			for k = 1, 2 do
				local a = rng:NextNumber(0, pi * 2)
				ROD(m, top - V3(0, 0.6, 0), top + V3(cos(a) * 1.6, 1.0, sin(a) * 1.6), 0.35, vary(PAL.trunk, rng), MAT.Wood)
			end
			local leaf = if rng:NextNumber() < 0.2 then PAL.blossom else PAL.leafMid
			BL(m, 3.8, top + V3(0, 1.4, 0), vary(leaf, rng), MAT.Smooth, nil).CastShadow = true
			for k = 1, 3 do
				local a = k * 2.1 + rng:NextNumber(-0.4, 0.4)
				BL(m, rng:NextNumber(2.4, 3.0), top + V3(cos(a) * 1.4, rng:NextNumber(0.8, 1.6), sin(a) * 1.4), vary(if k == 1 then PAL.leafLight else PAL.leafMid, rng), MAT.Smooth)
			end
			for k = 1, 3 do
				local a = rng:NextNumber(0, pi * 2)
				BL(m, 0.48, top + V3(cos(a) * 1.9, rng:NextNumber(0.3, 1.2), sin(a) * 1.9), vary(fruit, rng), MAT.Smooth)
			end
			Build.throttle()
		end
	end
	-- Ladder against a tree and baskets of fruit.
	local lb = G(-7.4, -4.0).Position
	local lt = lb + cf:VectorToWorldSpace(V3(-1.2, 5.0, -0.5))
	for _, sx in { -0.5, 0.5 } do
		local off = cf.RightVector * sx
		ROD(m, lb + off, lt + off, 0.2, PAL.timber, MAT.Wood)
	end
	for k = 1, 4 do
		local p = lb:Lerp(lt, k / 5)
		ROD(m, p - cf.RightVector * 0.5, p + cf.RightVector * 0.5, 0.14, PAL.timber, MAT.Wood)
	end
	for _, pos in { V2(4.5, -12.0), V2(-3.5, -11.6) } do
		local g = G(pos.X, pos.Y)
		CY(m, 1.0, 1.7, g * CF(0, 0.5, 0), vary(PAL.hay, rng), MAT.Fabric, 2)
		for k = 1, 4 do
			local a = k * 1.6
			BL(m, 0.6, g * CF(cos(a) * 0.4, 1.1, sin(a) * 0.4), vary(fruit, rng), MAT.Smooth)
		end
	end
	produceCrate(m, G(0.5, -12.4), rng, { fruit, 0.7 })
end

function Structures.vegetables(m, cf: CFrame, rng: Random, depth: number, G)
	local wood = vary(PAL.timber, rng)
	for i = 0, 3 do
		local z = -6 + i * 4
		local g = G(0, z)
		P(m, V3(11, 0.9, 2.6), g * CF(0, 0.3, 0), wood, MAT.Wood, 2)
		P(m, V3(10.6, 0.15, 2.2), g * CF(0, 0.8, 0), PAL.soil, MAT.Sand)
		local crop = (i % 4) + 1
		for k = 0, 6 do
			local c = g * CF(-4.5 + k * 1.5, 0.85, 0)
			if crop == 1 then
				BL(m, 0.95, c * CF(0, 0.35, 0), vary(RGB(160, 206, 110), rng), MAT.Smooth)
			elseif crop == 2 then
				BL(m, 0.5, c * CF(0, 0.35, 0), vary(PAL.leafDeep, rng), MAT.Smooth)
				CY(m, 0.4, 0.3, c * CF(0, 0.15, 0), RGB(240, 130, 50), MAT.Smooth)
			elseif crop == 3 then
				BL(m, 0.8, c * CF(0, 0.3, 0), vary(PAL.leafLight, rng), MAT.Smooth)
			else
				if k % 2 == 0 then
					BL(m, 1.1, c * CF(0, 0.45, 0), vary(RGB(236, 132, 52), rng), MAT.Smooth)
				else
					BL(m, 0.7, c * CF(0, 0.3, 0), vary(PAL.leafMid, rng), MAT.Smooth)
				end
			end
		end
		Build.throttle()
	end
	-- Wheelbarrow and watering can.
	local wb = G(7.0, -10.2) * ANG(0, rad(70), 0)
	P(m, V3(2.0, 0.9, 2.8), wb * CF(0, 1.3, 0) * ANG(rad(-8), 0, 0), vary(PAINT_COLORS[2], rng), MAT.Metal)
	CY(m, 0.3, 1.3, wb * CF(0, 0.65, -1.8) * ANG(0, 0, pi / 2), vary(PAL.timberDark, rng), MAT.Wood)
	for _, sx in { -1, 1 } do
		ROD(m, wb * V3(sx * 0.7, 1.0, -1.6), wb * V3(sx * 0.8, 1.6, 2.6), 0.2, PAL.timber, MAT.Wood)
		ROD(m, wb * V3(sx * 0.7, 0.9, 0.9), wb * V3(sx * 0.7, 0, 1.0), 0.18, PAL.timber, MAT.Wood)
	end
	BL(m, 1.2, wb * CF(0, 1.9, 0), vary(PAL.leafMid, rng), MAT.Smooth)
	local wc = G(-7.4, 4.0)
	CY(m, 1.2, 1.0, wc * CF(0, 0.6, 0), RGB(150, 186, 170), MAT.Metal)
	ROD(m, wc * V3(0.4, 0.5, 0), wc * V3(1.3, 1.3, 0), 0.18, RGB(150, 186, 170), MAT.Metal)
	ROD(m, wc * V3(-0.3, 1.3, 0), wc * V3(0.3, 1.3, 0), 0.12, RGB(150, 186, 170), MAT.Metal)
	-- Stepping stones and a rail fence on three sides.
	for i = 0, 3 do
		CY(m, 0.24, 1.6, G(-6.8, -6 + i * 4) * CF(0, 0.04, 0), vary(PAL.stoneWarm, rng), MAT.Limestone)
	end
	local pts = {}
	for i = 0, 3 do
		table.insert(pts, G(-8.5, -8.5 + i * 6).Position)
	end
	for i = 1, 3 do
		table.insert(pts, G(-8.5 + i * 5.6, 9.5).Position)
	end
	for i = 0, 3 do
		table.insert(pts, G(8.5, 9.5 - i * 6).Position)
	end
	railFence(m, pts, rng)
end

local function scarecrow(m, g: CFrame, rng: Random)
	local wood = vary(PAL.timber, rng)
	CY(m, 7.2, 0.45, g * CF(0, 3.4, 0), wood, MAT.Wood, 2)
	ROD(m, g * V3(-2.4, 5.2, 0), g * V3(2.4, 5.2, 0), 0.35, wood, MAT.Wood)
	local shirt = vary(pick(rng, PAINT_COLORS), rng)
	P(m, V3(2.4, 2.4, 1.0), g * CF(0, 4.6, 0), shirt, MAT.Fabric)
	P(m, V3(4.4, 0.8, 0.9), g * CF(0, 5.2, 0), shirt, MAT.Fabric)
	P(m, V3(1.2, 1.1, 1.05), g * CF(0.4, 4.2, 0), vary(PAL.hay, rng), MAT.Fabric)
	BL(m, 1.5, g * CF(0, 6.5, 0), RGB(222, 200, 150), MAT.Fabric)
	CY(m, 0.15, 2.6, g * CF(0, 7.1, 0), RGB(170, 130, 80), MAT.Fabric)
	CY(m, 0.9, 1.3, g * CF(0, 7.6, 0), RGB(170, 130, 80), MAT.Fabric)
	for _, sx in { -1, 1 } do
		BL(m, 0.7, g * CF(sx * 2.5, 5.1, 0), vary(PAL.hay, rng), MAT.Fabric)
	end
	BL(m, 0.8, g * CF(0, 3.3, 0), vary(PAL.hay, rng), MAT.Fabric)
end

function Structures.scarecrowField(m, cf: CFrame, rng: Random, depth: number, G)
	for r = 0, 4 do
		local z = -9 + r * 4.5
		local a = G(-11, z).Position
		local b = G(11, z).Position
		SLAB(m, a + V3(0, 0.15, 0), b + V3(0, 0.15, 0), 2.4, 0.5, UP, vary(PAL.soil, rng), MAT.Sand)
		for k = 0, 8 do
			local p = a:Lerp(b, (k + 0.5) / 9) + V3(rng:NextNumber(-0.3, 0.3), 0.4, rng:NextNumber(-0.3, 0.3))
			ROD(m, p, p + V3(rng:NextNumber(-0.3, 0.3), rng:NextNumber(1.8, 2.4), rng:NextNumber(-0.3, 0.3)), 0.6, vary(RGB(236, 206, 110), rng, 0.01, 0.05, 0.06), MAT.Fabric)
		end
		Build.throttle()
	end
	scarecrow(m, G(0, 0.0) * CF(0, 0, 0), rng)
	local pts = {}
	for i = 0, 4 do
		table.insert(pts, G(-13 + i * 6.5, 12).Position)
	end
	for _, sx in { -1, 1 } do
		table.insert(pts, false)
		for i = 0, 3 do
			table.insert(pts, G(sx * 13, 12 - i * 7).Position)
		end
	end
	railFence(m, pts, rng)
	hayBale(m, G(14.5, -10), rng)
	hayBale(m, G(-15, -8) * ANG(0, 0.6, 0), rng)
end

function Structures.picnic(m, cf: CFrame, rng: Random, depth: number, G)
	local wood = vary(PAL.timber, rng)
	local t = G(0, 0)
	P(m, V3(6.0, 0.3, 2.8), t * CF(0, 2.6, 0), wood, MAT.Wood, 2)
	for _, sz in { -1, 1 } do
		P(m, V3(6.0, 0.25, 1.0), t * CF(0, 1.5, sz * 2.4), wood, MAT.Wood, 2)
	end
	for _, sx in { -1, 1 } do
		ROD(m, t * V3(sx * 2.4, 0, -2.6), t * V3(sx * 2.4, 2.5, 0.4), 0.3, vary(PAL.timberDark, rng), MAT.Wood)
		ROD(m, t * V3(sx * 2.4, 0, 2.6), t * V3(sx * 2.4, 2.5, -0.4), 0.3, vary(PAL.timberDark, rng), MAT.Wood)
	end
	-- Parasol.
	CY(m, 5.6, 0.25, t * CF(0, 2.8, 0), PAL.cream, MAT.Metal)
	local canvas = pick(rng, BUNTING_COLORS)
	CY(m, 0.4, 7.5, t * CF(0, 5.4, 0), canvas, MAT.Fabric)
	CY(m, 0.4, 5.2, t * CF(0, 5.8, 0), vary(canvas, rng), MAT.Fabric)
	CY(m, 0.4, 2.8, t * CF(0, 6.2, 0), canvas, MAT.Fabric)
	BL(m, 0.5, t * CF(0, 6.5, 0), PAL.cream, MAT.Smooth)
	-- Plates and fruit.
	for k = 1, 3 do
		CY(m, 0.08, 0.9, t * CF(-2 + k * 1.1, 2.8, (k % 2) * 0.6 - 0.3), PAL.cream, MAT.Smooth)
	end
	for k = 1, 3 do
		BL(m, 0.5, t * CF(rng:NextNumber(-1.5, 1.5), 2.95, rng:NextNumber(-0.6, 0.6)), vary(PRODUCE[k][1], rng), MAT.Smooth)
	end
	-- Blanket and basket on the grass.
	local bl = G(-1.0, -6.0) * ANG(0, rad(12), 0)
	P(m, V3(5.0, 0.1, 4.0), bl * CF(0, 0.05, 0), RGB(240, 236, 226), MAT.Fabric)
	for k = -1, 1 do
		P(m, V3(5.02, 0.12, 0.6), bl * CF(0, 0.06, k * 1.3), RGB(214, 110, 100), MAT.Fabric)
	end
	local bk = bl * CF(1.4, 0, 0.6)
	CY(m, 0.9, 1.6, bk * CF(0, 0.45, 0), vary(PAL.hay, rng), MAT.Fabric)
	ROD(m, bk * V3(-0.7, 0.9, 0), bk * V3(0, 1.6, 0), 0.12, PAL.timber, MAT.Wood)
	ROD(m, bk * V3(0, 1.6, 0), bk * V3(0.7, 0.9, 0), 0.12, PAL.timber, MAT.Wood)
	for k = 1, 3 do
		local a = rng:NextNumber(0, pi * 2)
		bush(m, G(cos(a) * 7.5, sin(a) * 7.5 + 2).Position, rng, rng:NextNumber(2.4, 3.2), if k == 1 then FLOWER_COLORS[2] else nil)
	end
	flowerClump(m, G(4.5, -4.5).Position, rng)
	flowerClump(m, G(-4.8, 4.0).Position, rng)
end

function Structures.gazebo(m, cf: CFrame, rng: Random, depth: number, G)
	local R0 = 5.2
	local stone = vary(PAL.stone, rng)
	CY(m, 0.6 + depth, 12.4, cf * CF(0, (0.6 - depth) / 2 - 0.6, 0), stone, MAT.Limestone, true)
	CY(m, 0.3, 13.4, cf * CF(0, -0.15 - 0.6 + 0.3, 0), vary(PAL.stoneWarm, rng), MAT.Limestone, 2)
	local paint = vary(PAL.cream, rng)
	local roofCol = if rng:NextNumber() < 0.5 then PAL.roofSlate else PAL.roofTerra
	local H = 6.6
	local tops = {}
	for i = 0, 7 do
		local a = (i + 0.5) / 8 * pi * 2
		local x, z = sin(a) * R0, -cos(a) * R0
		CY(m, H, 0.6, cf * CF(x, H / 2, z), paint, MAT.Wood, 2)
		tops[i] = cf * V3(x, H, z)
		if i ~= 7 and i ~= 0 then
			-- railing (leave the front, between posts 7 and 0, open)
		end
	end
	for i = 0, 7 do
		local j = (i + 1) % 8
		ROD(m, tops[i], tops[j], 0.5, paint, MAT.Wood)
		if i ~= 7 then
			local a = tops[i] - V3(0, H - 2.6, 0)
			local b = tops[j] - V3(0, H - 2.6, 0)
			ROD(m, a, b, 0.35, paint, MAT.Wood, 2)
		end
	end
	-- Stepped round roof.
	local tiers = { { 13.0, 0.7 }, { 10.6, 0.9 }, { 8.0, 0.9 }, { 5.4, 0.9 }, { 2.8, 0.8 } }
	local y = H + 0.1
	for k, t in tiers do
		CY(m, t[2], t[1], cf * CF(0, y + t[2] / 2, 0), vary(roofCol, rng, 0.01, 0.03, 0.04), MAT.Smooth, if k == 1 then true else nil)
		y += t[2]
	end
	BL(m, 1.0, cf * CF(0, y + 0.2, 0), PAL.brass, MAT.Metal)
	local hang = cf * V3(0, H - 0.1, 0)
	ROD(m, hang + V3(0, 1, 0), hang - V3(0, 0.6, 0), 0.1, PAL.lampPaint, MAT.Metal)
	lantern(m, hang - V3(0, 0.6, 0), 0.8, rng, 12)
	-- Roses climbing three posts, planters at the entrance.
	for _, i in { 1, 3, 5 } do
		local a = (i + 0.5) / 8 * pi * 2
		for k = 1, 3 do
			BL(m, 1.1, cf * CF(sin(a) * (R0 + 0.5), k * 1.8, -cos(a) * (R0 + 0.5)), vary(if k == 2 then PAL.leafLight else PAL.leafMid, rng), MAT.Smooth)
		end
		BL(m, 0.5, cf * CF(sin(a) * (R0 + 0.9), 3.0, -cos(a) * (R0 + 0.9)), vary(FLOWER_COLORS[1], rng), MAT.Smooth)
	end
	for _, sx in { -1, 1 } do
		flowerPot(m, G(sx * 2.4, -7.6), rng, 1.2)
	end
	bench(m, cf * CF(0, 0, 3.0), rng)
end

function Structures.windmill(m, cf: CFrame, rng: Random, depth: number, G)
	local wall = vary(PAL.cream, rng)
	CY(m, 1.2 + depth, 13.5, cf * CF(0, (1.2 - depth) / 2 - 1.2 + 0.3, 0), vary(PAL.stone, rng), MAT.Limestone, true)
	local tiers = { { 12, 7 }, { 10.6, 6.5 }, { 9.2, 6 } }
	local y = 0
	for k, t in tiers do
		CY(m, t[2], t[1], cf * CF(0, y + t[2] / 2, 0), vary(wall, rng, 0.01, 0.02, 0.02), MAT.Plaster, true)
		y += t[2]
		CY(m, 0.6, t[1] + 0.5, cf * CF(0, y, 0), vary(PAL.timber, rng), MAT.Wood)
	end
	local capY = y
	local roofCol = vary(PAL.roofSlate, rng)
	CY(m, 1.6, 10.2, cf * CF(0, capY + 0.8, 0), roofCol, MAT.Smooth, true)
	BL(m, 9.6, cf * CF(0, capY + 1.6, 0), roofCol, MAT.Smooth, true)
	BL(m, 1.0, cf * CF(0, capY + 6.5, 0), PAL.brass, MAT.Metal)
	local face = CFrame.lookAt((cf * CF(0, 0, -6)).Position, (cf * CF(0, 0, -7)).Position)
	door(m, face * CF(0, 0, 0.0), 3.0, 5.6, pick(rng, PAINT_COLORS), rng)
	for k, wy in { 10.0, 16.5 } do
		local r = if k == 1 then 5.3 else 4.6
		for _, a in { 0.0, pi / 2, -pi / 2 } do
			local x, z = sin(a) * r, -cos(a) * r
			local wf = CFrame.lookAt((cf * CF(x, wy, z)).Position, (cf * CF(x * 2, wy, z * 2)).Position)
			window(m, wf, 1.5, 1.8, false, rng, PAL.cream)
		end
	end
	-- Sails (spin on the client).
	local hubPos = cf * V3(0, capY + 2.2, -5.6)
	local hubCF = CFrame.lookAt(hubPos, hubPos + cf.LookVector)
	local sails = Build.model("Sails", m)
	CY(sails, 2.4, 1.8, hubCF * ANG(pi / 2, 0, 0), vary(PAL.timberDark, rng), MAT.Wood)
	BL(sails, 1.6, hubCF * CF(0, 0, -1.2), PAL.brass, MAT.Metal)
	local cloth = RGB(246, 240, 226)
	for i = 0, 3 do
		local a = i * pi / 2 + rad(20)
		local arm = hubCF * ANG(0, 0, a)
		ROD(sails, arm * V3(0, 0, -0.6), arm * V3(0, 15, -0.6), 0.6, vary(PAL.timber, rng), MAT.Wood)
		P(sails, V3(3.4, 11.5, 0.12), arm * CF(1.9, 8.8, -0.75), vary(cloth, rng, 0.01, 0.02, 0.03), MAT.Fabric)
		for k = 0, 3 do
			ROD(sails, arm * V3(0, 3.2 + k * 3.7, -0.85), arm * V3(3.7, 3.2 + k * 3.7, -0.85), 0.2, vary(PAL.timber, rng), MAT.Wood)
		end
		ROD(sails, arm * V3(3.7, 3.0, -0.85), arm * V3(3.7, 14.6, -0.85), 0.2, vary(PAL.timber, rng), MAT.Wood)
	end
	sails.WorldPivot = hubCF
	sails:SetAttribute("SpinAxis", Vector3.zAxis)
	sails:SetAttribute("SpinSpeed", 18)
	sails:AddTag("FV_Spin")
	-- Tail pole and garden.
	ROD(m, cf * V3(0, capY + 1.6, 4.5), G(0, 12).Position + V3(0, 0.4, 0), 0.6, vary(PAL.timber, rng), MAT.Wood)
	BL(m, 0.8, G(0, 12).Position + V3(0, 0.3, 0), vary(PAL.stone, rng), MAT.Limestone)
	for i = 0, 3 do
		local a = pi / 4 + i * pi / 2
		bush(m, G(sin(a) * 8.3, -cos(a) * 8.3).Position, rng, rng:NextNumber(2.4, 3.2), if i % 2 == 0 then FLOWER_COLORS[2] else nil)
	end
	barrel(m, G(-4.2, -7.0), rng)
	produceCrate(m, G(4.0, -7.2) * ANG(0, 0.3, 0), rng, { RGB(236, 220, 170), 0.8 })
end

-- Water mill: house on the bank, wheel (FV_Spin) at its back over the water edge.
function Structures.watermill(m, cf: CFrame, rng: Random, depth: number, G, extra)
	local W, D, H = 13, 10, 8
	local wheelZ = extra and extra.wheelZ or (D / 2 + 3)
	plinth(m, cf, W + 1.2, D + 1.2, depth, rng)
	P(m, V3(W, 2.6, D), cf * CF(0, 1.3, 0), vary(PAL.stone, rng), MAT.Limestone, true)
	P(m, V3(W - 0.2, H - 2.6, D - 0.2), cf * CF(0, 2.6 + (H - 2.6) / 2, 0), vary(PAL.cream, rng), MAT.Plaster, true)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			CY(m, H - 2.6, 0.9, cf * CF(sx * (W / 2 - 0.1), 2.6 + (H - 2.6) / 2, sz * (D / 2 - 0.1)), vary(PAL.timber, rng), MAT.Wood)
		end
	end
	for _, sz in { -1, 1 } do
		ROD(m, cf * V3(-W / 2, 2.6, sz * D / 2), cf * V3(W / 2, 2.6, sz * D / 2), 0.6, vary(PAL.timber, rng), MAT.Wood)
	end
	gableRoof(m, cf, W - 0.2, D - 0.2, H, 4.6, 1.2, PAL.roofTerra, rng)
	local paint = pick(rng, PAINT_COLORS)
	local face = CFrame.lookAt((cf * CF(0, 0, -D / 2)).Position, (cf * CF(0, 0, -D / 2 - 1)).Position)
	door(m, face, 2.8, 5.6, paint, rng)
	wallLantern(m, face * CF(-2.4, 5.0, 0), rng)
	for _, sx in { -1, 1 } do
		local wf = CFrame.lookAt((cf * CF(sx * 4, 5.0, -D / 2)).Position, (cf * CF(sx * 4, 5.0, -D / 2 - 1)).Position)
		window(m, wf, 2.0, 2.0, true, rng, paint)
	end
	-- Wheel.
	local wheelY = extra and extra.wheelY or 4.4
	local wc = cf * V3(-W * 0.15, 0, wheelZ)
	local hub = CFrame.lookAt(V3(wc.X, wheelY, wc.Z), V3(wc.X, wheelY, wc.Z) + cf.LookVector)
	local wheel = Build.model("Wheel", m)
	local R1 = 5.4
	local wood = vary(PAL.timber, rng)
	CY(wheel, 3.0, 1.2, hub * ANG(pi / 2, 0, 0), vary(PAL.timberDark, rng), MAT.Wood)
	for _, sz in { -1.1, 1.1 } do
		local prev: Vector3? = nil
		for i = 0, 10 do
			local a = i / 10 * pi * 2
			local p = hub * V3(cos(a) * R1, sin(a) * R1, sz)
			if prev then
				ROD(wheel, prev, p, 0.45, wood, MAT.Wood)
			end
			prev = p
		end
		for i = 0, 2 do
			local a = i / 3 * pi
			ROD(wheel, hub * V3(cos(a) * R1, sin(a) * R1, sz), hub * V3(-cos(a) * R1, -sin(a) * R1, sz), 0.35, vary(PAL.timberDark, rng), MAT.Wood)
		end
	end
	for i = 0, 9 do
		local a = (i + 0.5) / 10 * pi * 2
		local c = hub * CF(cos(a) * (R1 - 0.2), sin(a) * (R1 - 0.2), 0) * ANG(0, 0, a)
		P(wheel, V3(1.3, 0.2, 2.4), c, vary(wood, rng, 0.01, 0.03, 0.05), MAT.Wood)
	end
	wheel.WorldPivot = hub
	wheel:SetAttribute("SpinAxis", Vector3.zAxis)
	wheel:SetAttribute("SpinSpeed", -24)
	wheel:AddTag("FV_Spin")
	-- Axle from the wall and a support post.
	ROD(m, cf * V3(-W * 0.15, wheelY - cf.Position.Y, D / 2), V3(wc.X, wheelY, wc.Z), 0.7, vary(PAL.timberDark, rng), MAT.Wood)
	-- Flume delivering water over the top of the wheel.
	local topY = wheelY + R1 + 0.9
	local fa = cf * V3(-W * 0.15 + 1.0, 0, wheelZ)
	local fb = cf * V3(W * 0.55, 0, wheelZ)
	local a3, b3 = V3(fa.X, topY, fa.Z), V3(fb.X, topY + 0.6, fb.Z)
	SLAB(m, a3, b3, 1.8, 0.25, UP, wood, MAT.Wood)
	for _, sz in { -0.85, 0.85 } do
		local off = cf.LookVector * sz
		SLAB(m, a3 + off + V3(0, 0.45, 0), b3 + off + V3(0, 0.45, 0), 0.2, 0.8, UP, wood, MAT.Wood)
	end
	local wtr = SLAB(m, a3 + V3(0, 0.3, 0), b3 + V3(0, 0.3, 0), 1.4, 0.12, UP, PAL.water, MAT.Glass)
	if wtr then
		wtr.Transparency = 0.2
	end
	local fall = P(m, V3(0.15, 1.4, 1.2), CF(a3 + V3(0, -0.5, 0)) * cf.Rotation, RGB(170, 220, 236), MAT.Glass)
	fall.Transparency = 0.35
	local postBase = V3(fb.X, ground(fb.X, fb.Z) - 0.4, fb.Z)
	ROD(m, postBase, V3(fb.X, topY + 0.5, fb.Z), 0.6, wood, MAT.Wood, 2)
	-- Sacks and a cart at the front.
	for k = 1, 3 do
		BL(m, 1.5, G(-W / 2 - 1.5 + k * 0.4, -D / 2 - 1.2 - k * 0.6).Position + V3(0, 0.5, 0), vary(RGB(226, 212, 176), rng), MAT.Fabric)
	end
	produceCrate(m, G(W / 2 + 1.8, -D / 2 + 1), rng, { RGB(236, 220, 170), 0.8 })
end

-- Footprint radius, half-extents (for grounding) and builder for each kind.
local KINDS = {
	cottage = { radius = 16, hx = 10.5, hz = 8, build = Structures.cottage, plinth = true },
	shed = { radius = 8, hx = 5, hz = 4, build = Structures.shed, plinth = true },
	greenhouse = { radius = 11, hx = 7.5, hz = 5, build = Structures.greenhouse, plinth = true },
	coop = { radius = 10, hx = 4, hz = 3, build = Structures.coop, plinth = true },
	well = { radius = 6.5, hx = 3.2, hz = 3.2, build = Structures.well, plinth = true },
	beehives = { radius = 11, hx = 6, hz = 6, build = Structures.beehives, plinth = false },
	haybarn = { radius = 14, hx = 8, hz = 5.5, build = Structures.haybarn, plinth = false },
	orchard = { radius = 16, hx = 12, hz = 13, build = Structures.orchard, plinth = false },
	vegetables = { radius = 13, hx = 9, hz = 10, build = Structures.vegetables, plinth = false },
	scarecrowField = { radius = 17, hx = 14, hz = 13, build = Structures.scarecrowField, plinth = false },
	picnic = { radius = 10, hx = 4, hz = 4, build = Structures.picnic, plinth = false },
	gazebo = { radius = 8.5, hx = 6.5, hz = 6.5, build = Structures.gazebo, plinth = true },
	windmill = { radius = 16, hx = 7, hz = 7, build = Structures.windmill, plinth = true },
}

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------
function Village.build(parent: Instance?)
	local root = Build.model("Village", parent or Workspace)
	resolveTerrain()
	root:SetAttribute("UsesTerrainHeights", terrainModule ~= nil)
	table.clear(occ)
	table.clear(lamps)
	table.clear(bridgeZones)
	table.clear(mounds)
	-- Keep the spawn pad clear.
	local spawnPos = WL.SPAWN_CFRAME.Position
	occAdd(spawnPos.X, spawnPos.Z, 12)

	local G = {
		edging = Build.model("PathEdging", root),
		lamps = Build.model("Lamps", root),
		signs = Build.model("Signposts", root),
		gates = Build.model("PlotGates", root),
		bridges = Build.model("Bridges", root),
		fences = Build.model("Fences", root),
		buildings = Build.model("Buildings", root),
		footpaths = Build.model("Footpaths", root),
		props = Build.model("Props", root),
		plants = Build.model("PathPlants", root),
		bunting = Build.model("Bunting", root),
	}

	-- Lines: every path plus the market lane ring.
	local lines: { Line } = {}
	for i, p in WL.PATHS do
		table.insert(lines, makeLine(p.points, p.width, false, p.plot, i))
	end
	local ring = makeLine(WL.MARKET_RING, WL.MARKET_LANE_WIDTH, true, nil, #lines + 1)
	table.insert(lines, ring)
	local pathByPlot = {}
	for _, p in WL.PATHS do
		pathByPlot[p.plot] = p
	end

	-- 1. Obstacles from Nature (tree trunks, boulders) so buildings avoid them.
	local trunks: { { number } } = {}
	local nature = (parent or Workspace):FindFirstChild("Nature")
	if nature then
		-- Trees (models with a root "Flare"): keep buildings out from under
		-- most of the canopy.
		for _, d in nature:GetDescendants() do
			if d:IsA("BasePart") and d.Name == "Flare" then
				local model = d.Parent
				if model and model:IsA("Model") then
					local ok, _, size = pcall(function()
						return model:GetBoundingBox()
					end)
					local r = if ok and size then math.clamp(max(size.X, size.Z) * 0.32, 3, 16) else 6
					local pos = d.CFrame.Position
					table.insert(trunks, { pos.X, pos.Z, r })
				end
			end
		end
		for _, d in nature:GetDescendants() do
			if d:IsA("BasePart") and d.Name ~= "Flare" then
				local nm = string.lower(d.Name)
				if string.find(nm, "trunk") or string.find(nm, "boulder") or (d.CanCollide and d.Transparency < 1 and min(d.Size.X, d.Size.Y, d.Size.Z) >= 1.5 and max(d.Size.X, d.Size.Y, d.Size.Z) < 60) then
					local r = math.clamp(max(d.Size.X, d.Size.Z) / 2, 1, 6)
					local pos = d.CFrame.Position
					table.insert(trunks, { pos.X, pos.Z, r })
				end
			end
		end
	end
	local trunkGrid: { [number]: { { number } } } = {}
	for _, t in trunks do
		local k = occKey(floor(t[1] / 32), floor(t[2] / 32))
		trunkGrid[k] = trunkGrid[k] or {}
		table.insert(trunkGrid[k], t)
	end
	local function nearTrunk(x: number, z: number, r: number): boolean
		local cx, cz = floor(x / 32), floor(z / 32)
		local span = ceil((r + 6) / 32)
		for ix = cx - span, cx + span do
			for iz = cz - span, cz + span do
				local b = trunkGrid[occKey(ix, iz)]
				if b then
					for _, t in b do
						local dx, dz = x - t[1], z - t[2]
						local rr = r + t[3]
						if dx * dx + dz * dz < rr * rr then
							return true
						end
					end
				end
			end
		end
		return false
	end

	-- 2. Bridges.
	do
		local rng = Random.new(SEED + 1)
		for i, b in WL.BRIDGES do
			footbridge(G.bridges, b, i, rng)
		end
	end

	-- 3. Plot gates.
	do
		local rng = Random.new(SEED + 2)
		for _, plot in WL.PLOTS do
			plotGate(G.gates, plot, pathByPlot[plot.id], rng)
			Build.throttle(4)
		end
	end

	-- 4. Junction signposts and lamps.
	local upstream: { [number]: { number } } = {}
	do
		local rng = Random.new(SEED + 3)
		-- Which path does each path end on? (nil = the market lane ring)
		local hostOf: { [number]: { line: Line, seg: number }? } = {}
		for i, line in lines do
			if not line.ring then
				local e = line.pts[#line.pts]
				local ringD = abs(e.Magnitude - WL.MARKET_RADIUS)
				local best, bestLine, bestSeg = ringD, nil, 0
				for j, other in lines do
					if j ~= i and not other.ring then
						for k = 1, #other.pts - 1 do
							local a, b = other.pts[k], other.pts[k + 1]
							local ab = b - a
							local l2 = ab:Dot(ab)
							if l2 > 0 then
								local t = math.clamp((e - a):Dot(ab) / l2, 0, 1)
								local d = (a + ab * t - e).Magnitude
								if d < best then
									best, bestLine, bestSeg = d, other, k
								end
							end
						end
					end
				end
				hostOf[i] = if bestLine then { line = bestLine, seg = bestSeg } else nil
			end
		end
		local function collect(i: number, out: { number }, depth: number)
			if depth > 12 then
				return
			end
			local line = lines[i]
			if line.plot then
				table.insert(out, line.plot)
			end
			for j, h in hostOf do
				if h and h.line.index == i then
					collect(j, out, depth + 1)
				end
			end
		end
		local function plotsText(list: { number }): string
			table.sort(list)
			if #list == 1 then
				return "Plot " .. list[1]
			end
			local parts = {}
			for _, id in list do
				table.insert(parts, tostring(id))
			end
			return "Plots " .. table.concat(parts, ", ")
		end
		for i, line in lines do
			if not line.ring then
				local ups = {}
				collect(i, ups, 0)
				upstream[i] = ups
				local e = line.pts[#line.pts]
				local E = V3(e.X, 0, e.Y)
				local backPt = lineAt(line, line.len - 30)
				local upDir = V3(backPt.X - e.X, 0, backPt.Y - e.Y)
				local arrows = { { dir = upDir, text = plotsText(ups) } }
				local h = hostOf[i]
				if h then
					local a, b = h.line.pts[h.seg], h.line.pts[h.seg + 1]
					local down = V3(b.X - a.X, 0, b.Y - a.Y)
					table.insert(arrows, 1, { dir = down, text = "Market" })
					local hostUps = {}
					collect(h.line.index, hostUps, 0)
					local filtered = {}
					local mine = {}
					for _, id in ups do
						mine[id] = true
					end
					for _, id in hostUps do
						if not mine[id] then
							table.insert(filtered, id)
						end
					end
					if #filtered > 0 then
						table.insert(arrows, { dir = -down, text = plotsText(filtered) })
					end
				else
					table.insert(arrows, 1, { dir = -E, text = "Market" })
				end
				-- Find a spot near the junction, just off the path edges.
				local placedSign = false
				local placedLamp = false
				local baseAng = atan2(upDir.Z, upDir.X)
				for ri = 0, 3 do
					local r = line.width / 2 + 3 + ri * 2.5
					for k = 0, 11 do
						local a = baseAng + (if k % 2 == 0 then 1 else -1) * (pi / 3 + floor(k / 2) * pi / 6)
						local x, z = e.X + cos(a) * r, e.Y + sin(a) * r
						local dp = WL.distanceToPath(x, z, 60)
						if dp > 1.2 and dp < 5 and clearAt(x, z, 1.2, nil) and occFree(x, z, 1.6) then
							if not placedSign then
								signpost(G.signs, gp(x, z), arrows, rng)
								placedSign = true
							elseif not placedLamp then
								local ok = true
								for _, l in lamps do
									if (V2(l.pos.X, l.pos.Z) - V2(x, z)).Magnitude < 18 then
										ok = false
										break
									end
								end
								if ok then
									lampPost(G.lamps, gp(x, z), V3(e.X - x, 0, e.Y - z), rng, i, line.len)
								end
								placedLamp = true
							end
						end
						if placedSign and placedLamp then
							break
						end
					end
					if placedSign and placedLamp then
						break
					end
				end
			end
		end
	end

	-- 5. Lamp posts along every path (alternating sides) and round the market lane.
	do
		local rng = Random.new(SEED + 4)
		local SPACING = 84
		local function lampOK(x: number, z: number): boolean
			if not clearAt(x, z, 1.2, 0.4) or not occFree(x, z, 1.4) then
				return false
			end
			for _, l in lamps do
				local dx, dz = l.pos.X - x, l.pos.Z - z
				if dx * dx + dz * dz < 40 * 40 then
					return false
				end
			end
			return true
		end
		for _, line in lines do
			local side = if line.index % 2 == 0 then 1 else -1
			local s = if line.ring then 10 else 34
			local stop = if line.ring then line.len - 10 else line.len - 12
			local step = if line.ring then 46 else SPACING
			while s < stop do
				local placed = false
				for _, ds in { 0, 6, -6, 12, -12, 18 } do
					local ss = s + ds
					local c = lineAt(line, ss)
					local d = lineDir(line, ss)
					local useSide = if line.ring then 1 else side
					local n = leftOf(d) * useSide
					local off = line.width / 2 + 1.8
					local x, z = c.X + n.X * off, c.Y + n.Z * off
					if lampOK(x, z) then
						lampPost(G.lamps, gp(x, z), -n, rng, line.index, ss)
						placed = true
						break
					end
				end
				if placed then
					side = -side
				end
				s += step
				Build.throttle(8)
			end
		end
	end

	-- 6. Bunting on the market approaches and round the market lane.
	do
		local rng = Random.new(SEED + 5)
		local byLine: { [number]: { any } } = {}
		for _, l in lamps do
			if l.line then
				byLine[l.line] = byLine[l.line] or {}
				table.insert(byLine[l.line], l)
			end
		end
		for idx, list in byLine do
			local line = lines[idx]
			local e = line.pts[#line.pts]
			local endsAtRing = line.ring or abs(e.Magnitude - WL.MARKET_RADIUS) < 6
			if endsAtRing then
				table.sort(list, function(a, b)
					return a.s < b.s
				end)
				for k = 1, #list - 1 do
					local a, b = list[k], list[k + 1]
					local near = line.ring or (a.s > line.len - 190)
					local dist = (a.pos - b.pos).Magnitude
					if near and dist < 92 then
						bunting(G.bunting, a.pos + V3(0, 8.4, 0), b.pos + V3(0, 8.4, 0), rng)
					end
				end
				if line.ring and #list > 2 then
					local a, b = list[#list], list[1]
					if (a.pos - b.pos).Magnitude < 92 then
						bunting(G.bunting, a.pos + V3(0, 8.4, 0), b.pos + V3(0, 8.4, 0), rng)
					end
				end
			end
		end
	end

	-- 7. Rail fences on bends (outer side) and a few straight stretches.
	do
		local rng = Random.new(SEED + 6)
		for _, line in lines do
			if not line.ring then
				local last = -1e9
				local s = 22
				while s < line.len - 22 do
					local d1 = lineDir(line, s - 14, 4)
					local d2 = lineDir(line, s + 14, 4)
					local turn = atan2(d1.X * d2.Y - d1.Y * d2.X, d1:Dot(d2))
					local bend = abs(turn) > rad(26)
					local straight = not bend and rng:NextNumber() < 0.04 and s - last > 140
					if (bend and s - last > 80 and rng:NextNumber() < 0.5) or straight then
						local side = if bend then (if turn > 0 then -1 else 1) else (if rng:NextNumber() < 0.5 then 1 else -1)
						local half = if bend then 17 else 14
						local pts = {}
						local ss = s - half
						while ss <= s + half do
							local c = lineAt(line, ss)
							local n = leftOf(lineDir(line, ss)) * side
							local off = line.width / 2 + 2.2
							local x, z = c.X + n.X * off, c.Y + n.Z * off
							if clearAt(x, z, 0.6, 0.8) and occFree(x, z, 0.7) then
								table.insert(pts, gp(x, z))
							else
								table.insert(pts, false)
							end
							ss += 5.5
						end
						railFence(G.fences, pts, rng)
						last = s
						s += half
					end
					s += 8
					Build.throttle(10)
				end
			end
		end
	end

	-- 8. Filler buildings in the open meadow, each facing a path.
	do
		local rng = Random.new(SEED + 7)
		-- Path sample points for "nearest path point".
		local samples: { [number]: { Vector2 } } = {}
		for _, line in lines do
			local s = 0
			while s <= line.len do
				local p = lineAt(line, s)
				local k = occKey(floor(p.X / 64), floor(p.Y / 64))
				samples[k] = samples[k] or {}
				table.insert(samples[k], p)
				s += 5
			end
		end
		local function nearestPathPoint(x: number, z: number): Vector2?
			local best, bd = nil, math.huge
			local cx, cz = floor(x / 64), floor(z / 64)
			for ix = cx - 2, cx + 2 do
				for iz = cz - 2, cz + 2 do
					local b = samples[occKey(ix, iz)]
					if b then
						for _, p in b do
							local d = (p.X - x) ^ 2 + (p.Y - z) ^ 2
							if d < bd then
								bd, best = d, p
							end
						end
					end
				end
			end
			return best
		end

		local function footpath(from: Vector3, to: Vector2)
			local a = V2(from.X, from.Z)
			local dv = to - a
			local len = dv.Magnitude
			if len < 3 then
				return
			end
			local dir = dv / len
			local nrm = V2(-dir.Y, dir.X)
			local t = 1.5
			local k = 0
			while t < len - 2 do
				local wob = (if k % 2 == 0 then 1 else -1) * 0.45 + sin(t * 0.15) * 0.6
				local p = a + dir * t + nrm * wob
				if WL.distanceToPlot(p.X, p.Y) > 2 and WL.distanceToCreek(p.X, p.Y, 40) > WL.CREEK_BANK + 1 and WL.distanceToPath(p.X, p.Y, 40) > -0.5 and WL.distanceToMarket(p.X, p.Y) > 1 then
					CY(G.footpaths, 0.25, rng:NextNumber(1.7, 2.3), CF(p.X, ground(p.X, p.Y) + 0.05, p.Y), vary(PAL.stoneWarm, rng, 0.02, 0.04, 0.05), MAT.Limestone)
					if rng:NextNumber() < 0.18 then
						local q = p + nrm * (if wob > 0 then 1.9 else -1.9)
						if WL.distanceToPath(q.X, q.Y, 40) > 1 and WL.distanceToPlot(q.X, q.Y) > 2 and WL.distanceToCreek(q.X, q.Y, 40) > WL.CREEK_BANK + 1 then
							flowerClump(G.footpaths, gp(q.X, q.Y), rng, 0.7)
						end
					end
				end
				t += 3.1
				k += 1
			end
		end

		local plan = {
			"windmill", "cottage", "orchard", "cottage", "vegetables", "haybarn", "greenhouse", "cottage",
			"well", "beehives", "coop", "scarecrowField", "cottage", "gazebo", "shed", "picnic",
			"orchard", "cottage", "coop", "shed", "well", "haybarn", "vegetables", "cottage",
		}
		-- Candidate grid.
		local candidates = {}
		local STEP = 14
		local lim = WL.VILLAGE_RADIUS - 60
		for x = -lim, lim, STEP do
			for z = -lim, lim, STEP do
				local jx = x + rng:NextNumber(-4, 4)
				local jz = z + rng:NextNumber(-4, 4)
				local r = sqrt(jx * jx + jz * jz)
				if r < lim and WL.distanceToMarket(jx, jz) > 30 then
					local dPlot = WL.distanceToPlot(jx, jz)
					if dPlot > 26 then
						local dPath = WL.distanceToPath(jx, jz, 160)
						if dPath > 26 and dPath < 95 then
							local dCreek = WL.distanceToCreek(jx, jz, 120)
							if dCreek > 26 then
								table.insert(candidates, { x = jx, z = jz, dPlot = dPlot, dPath = dPath, dCreek = dCreek, r = r, jitter = rng:NextNumber(0, 25) })
							end
						end
					end
				end
			end
			Build.throttle(4)
		end

		local placed = 0
		local placedList = {}
		local function siteOK(c, kind): boolean
			local rad0 = kind.radius
			if c.dPlot < rad0 + 20 or c.dPath < rad0 + 20 or c.dCreek < rad0 + 20 then
				return false
			end
			if WL.distanceToMarket(c.x, c.z) < rad0 + 20 then
				return false
			end
			if nearBridge(c.x, c.z, rad0 + 20) then
				return false
			end
			if nearTrunk(c.x, c.z, rad0 + 4) then
				return false
			end
			if not occFree(c.x, c.z, rad0 + 16) then
				return false
			end
			return true
		end

		local function makeG(cf: CFrame)
			return function(lx: number, lz: number): CFrame
				local p = cf * V3(lx, 0, lz)
				return CF(p.X, ground(p.X, p.Z), p.Z) * cf.Rotation
			end
		end

		local function placeStructure(kindName: string, c, extra): Model?
			local kind = KINDS[kindName]
			local np = nearestPathPoint(c.x, c.z)
			if not np then
				return nil
			end
			local face = V3(np.X - c.x, 0, np.Y - c.z)
			face = if face.Magnitude > 1e-3 then face.Unit else V3(0, 0, -1)
			local flat = CFrame.lookAt(V3(c.x, 0, c.z), V3(c.x, 0, c.z) + face)
			-- Ground the footprint: floor at the highest sample, plinth down to the lowest.
			local gmin, gmax = math.huge, -math.huge
			for _, sx in { -1, 0, 1 } do
				for _, sz in { -1, 0, 1 } do
					local p = flat * V3(sx * kind.hx, 0, sz * kind.hz)
					local h = ground(p.X, p.Z)
					gmin = min(gmin, h)
					gmax = max(gmax, h)
				end
			end
			if gmax - gmin > 6 then
				return nil
			end
			local floorY = if kind.plinth then gmax + 0.35 else ground(c.x, c.z)
			local depth = floorY - gmin + 0.8
			local cf = CF(c.x, floorY, c.z) * flat.Rotation
			local m = Build.model(kindName:sub(1, 1):upper() .. kindName:sub(2), G.buildings)
			kind.build(m, cf, Random.new(SEED + 1000 + placed * 37), depth, makeG(cf), extra)
			occAdd(c.x, c.z, kind.radius)
			placed += 1
			table.insert(placedList, { x = c.x, z = c.z, kind = kindName })
			-- Stepping-stone footpath from the front to the path edge.
			local frontPt = cf * V3(0, 0, -(kind.hz + 2.5))
			local dir2 = V2(np.X - frontPt.X, np.Y - frontPt.Z)
			if dir2.Magnitude > 1 then
				local lineW = WL.PATH_WIDTH
				local target = np - dir2.Unit * (lineW / 2 - 0.5)
				footpath(frontPt, target)
			end
			return m
		end

		-- Windmill mound: prefer the highest ground among good sites.
		for idx, kindName in plan do
			local kind = KINDS[kindName]
			local best, bestScore = nil, math.huge
			for _, c in candidates do
				if siteOK(c, kind) then
					local score = c.dPath - kind.radius + c.r * 0.035 + c.jitter
					-- Spread similar kinds apart and keep away from other buildings.
					for _, p in placedList do
						local dd = sqrt((p.x - c.x) ^ 2 + (p.z - c.z) ^ 2)
						if dd < 140 then
							score += (140 - dd) * 0.25
						end
						if p.kind == kindName and dd < 300 then
							score += (300 - dd) * 0.3
						end
					end
					if kindName == "windmill" then
						score -= ground(c.x, c.z) * 6
					end
					if score < bestScore then
						best, bestScore = c, score
					end
				end
			end
			if best then
				if kindName == "windmill" then
					-- A gentle grassy rise under the windmill (3 studs high,
					-- ~15 studs radius). ground() knows about it from here on.
					local terrain = Workspace:FindFirstChildOfClass("Terrain")
					local gy = ground(best.x, best.z)
					local mound = { x = best.x, z = best.z, r = 41, cy = gy - 38 }
					if terrain then
						pcall(function()
							terrain:FillBall(V3(mound.x, mound.cy, mound.z), mound.r, Enum.Material.Grass)
						end)
					end
					table.insert(mounds, mound)
					placeStructure(kindName, best, nil)
				else
					placeStructure(kindName, best, nil)
				end
			end
			Build.throttle(2)
		end

		-- Water mill on the creek bank (wheel at the water's edge).
		do
			local kind = { radius = 12, hx = 7.5, hz = 6 }
			local cl = makeLine(WL.CREEK, WL.CREEK_WIDTH, false, nil, -1)
			local wheelDist = WL.CREEK_WIDTH / 2 + 2.0 -- wheel plane from the creek centre line
			local houseDist = WL.CREEK_WIDTH / 2 + WL.CREEK_BANK + 1.5 + 5 -- house centre (back wall clears the bank)
			local best, bestScore = nil, math.huge
			local s = 40
			while s < cl.len - 40 do
				local c = lineAt(cl, s)
				local d = lineDir(cl, s, 6)
				for _, side in { -1, 1 } do
					local n = leftOf(d) * side
					local hx, hz = c.X + n.X * houseDist, c.Y + n.Z * houseDist
					local r = sqrt(hx * hx + hz * hz)
					if r < WL.VILLAGE_RADIUS - 80 and WL.distanceToMarket(hx, hz) > 40 then
						local dPlot = WL.distanceToPlot(hx, hz)
						local dPath = WL.distanceToPath(hx, hz, 160)
						if dPlot > 32 and dPath > 22 and dPath < 90 and not nearBridge(hx, hz, 40) and not nearTrunk(hx, hz, 10) and occFree(hx, hz, 26) then
							-- The water's edge must stay clear of the wheel and flume.
							local okCurve = true
							for _, ds in { -10, -6, -3, 0, 3, 6, 10 } do
								local qx = c.X + n.X * wheelDist + d.X * ds
								local qz = c.Y + n.Z * wheelDist + d.Y * ds
								if WL.distanceToCreek(qx, qz, 40) < 1.6 then
									okCurve = false
									break
								end
							end
							if okCurve then
								local score = dPath + r * 0.03
								if score < bestScore then
									bestScore = score
									best = { x = hx, z = hz, n = n }
								end
							end
						end
					end
				end
				s += 12
			end
			if best then
				-- Front faces the land, back (and the wheel) faces the creek.
				local flat = CFrame.lookAt(V3(best.x, 0, best.z), V3(best.x, 0, best.z) + best.n)
				local gmin, gmax = math.huge, -math.huge
				for _, sx in { -1, 0, 1 } do
					for _, sz in { -1, 0, 1 } do
						local p = flat * V3(sx * kind.hx, 0, sz * kind.hz)
						local h = ground(p.X, p.Z)
						gmin, gmax = min(gmin, h), max(gmax, h)
					end
				end
				local floorY = gmax + 0.35
				local cf = CF(best.x, floorY, best.z) * flat.Rotation
				local wheelZ = houseDist - wheelDist
				local wc = cf * V3(0, 0, wheelZ)
				local bankY = ground(wc.X, wc.Z)
				local extra = { wheelZ = wheelZ, wheelY = max(bankY, -1.5) + 5.4 + 0.3 }
				local m = Build.model("WaterMill", G.buildings)
				Structures.watermill(m, cf, Random.new(SEED + 900), floorY - gmin + 0.8, makeG(cf), extra)
				occAdd(best.x, best.z, 14)
				placed += 1
				local np = nearestPathPoint(best.x, best.z)
				if np then
					local frontPt = cf * V3(0, 0, -(kind.hz + 2.5))
					local dir2 = V2(np.X - frontPt.X, np.Y - frontPt.Z)
					if dir2.Magnitude > 1 then
						footpath(frontPt, np - dir2.Unit * (WL.PATH_WIDTH / 2 - 0.5))
					end
				end
			end
		end
		root:SetAttribute("FillerBuildings", placed)
		root:SetAttribute("NatureObstacles", #trunks)
	end

	-- 9. Prop vignettes and benches along the paths.
	do
		local rng = Random.new(SEED + 8)
		local kinds = { "barrels", "crates", "hay", "cart", "churns", "pots", "planter", "bench", "bench", "trough" }
		for _, line in lines do
			local s = if line.ring then 20 else 26
			local stop = if line.ring then line.len - 10 else line.len - 14
			while s < stop do
				local c = lineAt(line, s)
				local d = lineDir(line, s)
				local side = if line.ring then 1 else (if rng:NextNumber() < 0.5 then 1 else -1)
				local n = leftOf(d) * side
				local kind = pick(rng, kinds)
				local rads = if kind == "cart" then 5.2 elseif kind == "bench" then 3.0 else 3.2
				local off = line.width / 2 + rads + rng:NextNumber(1.2, 2.8)
				local x, z = c.X + n.X * off, c.Y + n.Z * off
				if clearAt(x, z, rads, 1.0) and occFree(x, z, rads) then
					local base = gp(x, z)
					local toPath = -n
					local g = CFrame.lookAt(base, base + toPath)
					if kind == "barrels" then
						barrel(G.props, g * CF(-1.2, 0, 0), rng)
						barrel(G.props, g * CF(1.1, 0, 0.4), rng)
						produceCrate(G.props, g * CF(0, 0, 2.0) * ANG(0, rng:NextNumber(-0.3, 0.3), 0), rng)
					elseif kind == "crates" then
						produceCrate(G.props, g * CF(-1.4, 0, 0) * ANG(0, 0.15, 0), rng)
						produceCrate(G.props, g * CF(1.5, 0, 0.3) * ANG(0, -0.2, 0), rng)
						produceCrate(G.props, g * CF(0, 1.42, 1.0) * ANG(0, 0.1, 0), rng)
					elseif kind == "hay" then
						hayBale(G.props, g * CF(-1.6, 0, 0) * ANG(0, pi / 2, 0), rng)
						hayBale(G.props, g * CF(1.6, 0, 0) * ANG(0, pi / 2, 0), rng)
						if rng:NextNumber() < 0.6 then
							hayBale(G.props, g * CF(0, 2.6, 0) * ANG(0, pi / 2, 0), rng)
						end
					elseif kind == "cart" then
						cart(G.props, g * ANG(0, pi / 2 + rng:NextNumber(-0.3, 0.3), 0), rng)
					elseif kind == "churns" then
						for k = 0, 2 do
							milkChurn(G.props, g * CF(-1.4 + k * 1.4, 0, rng:NextNumber(-0.3, 0.3)), rng)
						end
					elseif kind == "pots" then
						for k = 0, 2 do
							flowerPot(G.props, g * CF(-1.6 + k * 1.6, 0, (k % 2) * 0.7), rng)
						end
					elseif kind == "planter" then
						planter(G.props, g, rng)
					elseif kind == "bench" then
						-- Benches face the view (back to the path).
						bench(G.props, CFrame.lookAt(base, base - toPath), rng)
						flowerClump(G.props, (g * CF(3.4, 0, 0.4)).Position, rng, 0.9)
					else
						trough(G.props, g, rng)
					end
					occAdd(x, z, rads)
				end
				s += rng:NextNumber(76, 112) / DENSITY
				Build.throttle(6)
			end
		end
	end

	-- 10. Flower clumps, bushes and lavender along the path edges.
	do
		local rng = Random.new(SEED + 9)
		for _, line in lines do
			for _, side in (if line.ring then { 1 } else { -1, 1 }) do
				local s = rng:NextNumber(4, 12)
				local stop = line.len - (if line.ring then 0 else 6)
				while s < stop do
					local c = lineAt(line, s)
					local n = leftOf(lineDir(line, s)) * side
					local off = line.width / 2 + rng:NextNumber(1.8, 4.5)
					local x, z = c.X + n.X * off, c.Y + n.Z * off
					local roll = rng:NextNumber()
					local r = if roll < 0.35 then 1.8 else 1.3
					if clearAt(x, z, r, 0.6) and occFree(x, z, r) then
						local p = gp(x, z)
						if roll < 0.35 then
							bush(G.plants, p, rng, nil, if rng:NextNumber() < 0.3 then pick(rng, { PAL.blossom, FLOWER_COLORS[4], RGB(210, 70, 80) }) else nil)
						elseif roll < 0.8 then
							flowerClump(G.plants, p, rng)
						else
							lavender(G.plants, p, rng)
						end
						occAdd(x, z, r)
					end
					s += rng:NextNumber(30, 44) / DENSITY
					Build.throttle(20)
				end
			end
		end
	end

	-- 11. Soft edge stones (irregular, partly sunk, never a continuous kerb).
	do
		local rng = Random.new(SEED + 10)
		for _, line in lines do
			for _, side in (if line.ring then { 1 } else { -1, 1 }) do
				local s = rng:NextNumber(0, 6)
				local stop = line.len
				while s < stop do
					if rng:NextNumber() < 0.4 * DENSITY then
						local c = lineAt(line, s)
						local n = leftOf(lineDir(line, s)) * side
						local off = line.width / 2 + rng:NextNumber(-0.3, 0.9)
						local x, z = c.X + n.X * off, c.Y + n.Z * off
						local dp = WL.distanceToPath(x, z, 30)
						if dp > -1.0 and WL.distanceToPlot(x, z) > 2 and WL.distanceToMarket(x, z) > -7.5
							and WL.distanceToCreek(x, z, 40) > WL.CREEK_BANK + 0.5 and not nearBridge(x, z, 1) and occFree(x, z, 0.8) then
							edgeStone(G.edging, gp(x, z), rng)
							occAdd(x, z, 0.8)
						end
					end
					s += rng:NextNumber(6, 11)
					Build.throttle(30)
				end
			end
		end
	end

	return root
end

return Village
