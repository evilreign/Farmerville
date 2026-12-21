-- The Farmerville countryside village (round 3).
--
-- Runs after Terrain.build and Nature.build, before the market and the plots.
-- Everything here dresses the six winding dirt paths (WorldLayout.PATHS,
-- painted into the terrain by Terrain.luau), the market lane ring, the creek
-- and the countryside between the market and the farm plots:
--
--   * Path dressing: soft edge stones, rail fences on bends, signposts at
--     junctions, prop vignettes (barrels, produce crates, carts, hay bales,
--     milk churns, flower pots, planters, benches, troughs).
--   * Plot fronts: a sandy connector from each path start to the claim edge
--     (~26 studs), a timber farm gate with a "Plot N" sign just outside the
--     claim, a mailbox.
--   * Footbridges at every WorldLayout.BRIDGES point.
--   * About a dozen filler buildings with no gameplay purpose (cottages,
--     windmill, water mill on the creek, shed, greenhouse, well, hay barn,
--     orchard, vegetable garden, beehive garden), each facing a path and
--     linked to it by a stepping-stone footpath.
--   * Trees, bushes, flowers, rocks and lamps come from imported assets via
--     Shared.Util.Assets. If an asset category is not imported yet, nothing
--     is placed for it (no placeholder geometry, no spheres anywhere).
--
-- Output (Studio-editable): Folder "Village" with sub-Folders. Every object
-- (one building, bench, bridge, gate, sign, cart...) is ONE Model directly in
-- its folder with an invisible PrimaryPart "Root" whose pivot sits on the
-- ground, so it moves as one piece. Loose single parts (edge stones, stepping
-- stones, connector strips) sit directly in their folders. Moving parts are
-- tagged sub-Models (FV_Spin) inside their building.
--
-- Imported building assets (Buildings/Building_*: cottages, shed,
-- greenhouse, well, beehives, hay barn, windmill with spinning "Blades",
-- water mill with a spinning "Wheel", footbridge stretched to each span)
-- replace the part-built structures when present (docs/ASSETS.md).
--
-- Nothing is placed inside a plot claim (plus its 10-stud margin and front
-- approach, except each plot's own gate, connector, mailbox and lamp), no
-- nature goes in or near the market, and nothing goes in the creek water
-- (except the bridges). All lights have Shadows = false. Every random
-- choice comes from fixed seeds.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Build = require(Shared.Util.Build)
local Assets = require(Shared.Util.Assets)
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
	sand = RGB(214, 190, 146),
	water = RGB(92, 170, 196),
	waterLight = RGB(150, 214, 220), -- clear light water for small water parts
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

local BLOOMS = {
	RGB(246, 186, 206), -- blossom pink
	RGB(250, 232, 120), -- butter yellow
	RGB(196, 170, 240), -- lavender
	RGB(255, 252, 244), -- white
	RGB(244, 146, 120), -- coral
}

local PAINT_COLORS = { -- doors, shutters, carts
	RGB(108, 156, 170), -- duck-egg blue
	RGB(120, 166, 120), -- sage green
	RGB(196, 96, 84), -- soft red
	RGB(232, 196, 110), -- mustard
	RGB(150, 130, 186), -- lilac
}

local PRODUCE = {
	apples = RGB(214, 72, 60),
	carrots = RGB(240, 132, 48),
	cabbages = RGB(160, 206, 110),
	pumpkins = RGB(236, 132, 52),
	potatoes = RGB(206, 176, 124),
	corn = RGB(246, 206, 92),
	grain = RGB(232, 196, 110),
}
local PRODUCE_KINDS = { "apples", "carrots", "cabbages", "pumpkins", "potatoes", "corn" }

-------------------------------------------------------------------------------
-- Terrain height
-------------------------------------------------------------------------------
local terrainModule: any = nil

local function siblingModule(name: string): any
	local holder = script.Parent
	local mod = holder and holder:FindFirstChild(name)
	if mod and mod:IsA("ModuleScript") then
		local ok, res = pcall(require, mod)
		if ok and type(res) == "table" then
			return res
		end
	end
	return nil
end

local function resolveTerrain()
	local res = siblingModule("Terrain")
	if res and type(res.groundHeightAt) == "function" then
		terrainModule = res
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

-- Ground height the Village builds on (terrain height field plus its own
-- mounds). WorldBuilder's ground snap compares objects against this.
Village.groundAt = ground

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
-- Objects: every placed thing is one Model with an invisible Root PrimaryPart
-- spanning its footprint, bottom on the ground and pivot exactly at `base`.
-------------------------------------------------------------------------------
local F: { [string]: Instance } = {} -- output folders, set by Village.build

local function finishObject(m: Model, base: CFrame)
	local minX, minZ, maxX, maxY, maxZ = math.huge, math.huge, -math.huge, 0.5, -math.huge
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			local cf = base:ToObjectSpace(d.CFrame)
			local s = d.Size / 2
			local r, u, l = cf.RightVector, cf.UpVector, cf.LookVector
			local ex = abs(r.X) * s.X + abs(u.X) * s.Y + abs(l.X) * s.Z
			local ey = abs(r.Y) * s.X + abs(u.Y) * s.Y + abs(l.Y) * s.Z
			local ez = abs(r.Z) * s.X + abs(u.Z) * s.Y + abs(l.Z) * s.Z
			local p = cf.Position
			minX, maxX = min(minX, p.X - ex), max(maxX, p.X + ex)
			minZ, maxZ = min(minZ, p.Z - ez), max(maxZ, p.Z + ez)
			maxY = max(maxY, p.Y + ey)
		end
	end
	if minX > maxX then
		minX, maxX, minZ, maxZ = -0.5, 0.5, -0.5, 0.5
	end
	local size = V3(max(maxX - minX, 0.5), maxY, max(maxZ - minZ, 0.5))
	local root = Build.part({
		Name = "Root",
		Size = size,
		CFrame = base * CF((minX + maxX) / 2, maxY / 2, (minZ + maxZ) / 2),
		Transparency = 1,
		CanCollide = false,
		CanQuery = false,
		CastShadow = false,
		Parent = m,
	})
	root.PivotOffset = root.CFrame:ToObjectSpace(base)
	m.PrimaryPart = root
end

-- Creates an object Model in `folder`; fn(m) builds its parts.
local function object(name: string, folder: Instance, base: CFrame, fn: (Model) -> ()): Model
	local m = Instance.new("Model")
	m.Name = name
	fn(m)
	finishObject(m, base)
	m.Parent = folder
	return m
end

-------------------------------------------------------------------------------
-- Imported assets (vegetation, rocks, lamps). Nothing is placed when the
-- category has not been imported.
-------------------------------------------------------------------------------
local function plant(category: string, pos: Vector3, height: number, rng: Random, contains: string?, sink: number?): Model?
	-- Never in a plot claim, the creek or the market; trees also keep off the paths.
	local x, z = pos.X, pos.Z
	local r = if category == "Trees" then 3 elseif category == "Bushes" then 1.5 else 0.6
	-- Plot claims (+ margin and front approach) and the market (+ margin)
	-- never get nature.
	if WL.inKeepOut(x, z, r) or WL.distanceToCreek(x, z, 40) < r + 1 then
		return nil
	end
	if category == "Trees" and WL.distanceToPath(x, z, 40) < 4 then
		return nil
	end
	return Assets.place(category, rng, pos, {
		contains = contains,
		height = height,
		scaleRange = NumberRange.new(0.88, 1.12),
		parent = F.plants,
		sink = sink,
	})
end

local lamps: { { pos: Vector3, line: number?, s: number? } } = {}

-- Places a lamp asset sized by its kind, facing `look` (horizontal).
local function lamp(contains: string, pos: Vector3, look: Vector3, rng: Random, lineIndex: number?, s: number?): Model?
	local template = Assets.pick("Lamps", rng, contains)
	if not template then
		return nil
	end
	local name = string.lower(template.Name)
	local h = 11
	if string.find(name, "garden", 1, true) or string.find(name, "short", 1, true) then
		h = 4.5
	elseif string.find(name, "double", 1, true) then
		h = 12
	end
	local th = Assets.templateHeight(template)
	local scale = if th > 0 then h / th else 1
	local dir = V3(look.X, 0, look.Z)
	dir = if dir.Magnitude > 1e-3 then dir.Unit else V3(0, 0, -1)
	local yaw = atan2(-dir.X, -dir.Z)
	local m = Assets.spawn(template, CF(pos) * ANG(0, yaw, 0), scale, F.lamps)
	table.insert(lamps, { pos = pos, line = lineIndex, s = s })
	return m
end

-------------------------------------------------------------------------------
-- Imported building assets (category "Buildings", docs/ASSETS.md). Each one
-- replaces its part-built structure when it has been imported; otherwise the
-- part build is used. Assets import facing +Z; the village frames face the
-- path along their LookVector (-Z), so assets are turned half a turn.
-------------------------------------------------------------------------------
Village.BUILDING_ASSETS = {
	cottage = { "Building_Cottage_A", "Building_Cottage_B", "Building_Cottage_C" },
	shed = { "Building_Shed" },
	greenhouse = { "Building_Greenhouse" },
	well = { "Building_Well" },
	beehives = { "Building_Beehives" },
	haybarn = { "Building_HayBarn" },
	windmill = { "Building_Windmill" },
	watermill = { "Building_Watermill" },
}
local assetTurn: { [string]: number } = {}

-- Next imported template for a building kind (cycles through variants), or nil.
local function buildingTemplate(kindName: string): Instance?
	local names = Village.BUILDING_ASSETS[kindName]
	if not names then
		return nil
	end
	local n = assetTurn[kindName] or 0
	for i = 1, #names do
		local t = Assets.get("Buildings", names[(n + i - 1) % #names + 1])
		if t then
			assetTurn[kindName] = n + i
			return t
		end
	end
	return nil
end

local function templateSize(template: Instance): Vector3
	if template:IsA("Model") then
		local _, size = template:GetBoundingBox()
		return size
	elseif template:IsA("BasePart") then
		return template.Size
	end
	return Vector3.zero
end

-- Scale for a template whose widest side should be about `want` studs:
-- 1 unless it is far off (outside 0.5x..2x).
local function fitScale(template: Instance, want: number?): number
	if not want then
		return 1
	end
	local size = templateSize(template)
	local have = max(size.X, size.Z)
	if have <= 0 then
		return 1
	end
	local ratio = want / have
	if ratio > 2 or ratio < 0.5 then
		return ratio
	end
	return 1
end

-- Spawns an imported asset with its base on `base` (a ground CFrame) and its
-- front facing base.LookVector.
local function spawnAsset(template: Instance, base: CFrame, folder: Instance, name: string, want: number?): Model
	local m = Assets.spawn(template, base * ANG(0, pi, 0), fitScale(template, want), folder)
	m.Name = name
	return m
end

-- Tags a spinning child (windmill "Blades", water mill "Wheel") for the
-- client Animator (FV_Spin). The spin axis is the part's thinnest horizontal
-- side (a wheel or a sail cross is flat along its axle).
local function tagSpin(m: Instance, childName: string, speed: number): boolean
	local sub = m:FindFirstChild(childName, true)
	if not sub then
		return false
	end
	local size: Vector3
	if sub:IsA("BasePart") then
		size = sub.Size
	elseif sub:IsA("Model") then
		local _, s2 = sub:GetBoundingBox()
		size = s2
	else
		return false
	end
	sub:SetAttribute("SpinAxis", if size.X < size.Z then Vector3.xAxis else Vector3.zAxis)
	sub:SetAttribute("SpinSpeed", speed)
	sub:AddTag("FV_Spin")
	return true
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
	if WL.inPlotKeepOut(x, z, r) then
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
-- Small props: raw builders draw into a parent Model at ground CFrame `g`.
-------------------------------------------------------------------------------

-- A flat limestone edge stone (one loose part), partly sunk into the grass.
local function edgeStone(parent, pos: Vector3, rng: Random): BasePart
	local d = rng:NextNumber(1.2, 2.1)
	local h = rng:NextNumber(0.35, 0.55)
	local col = if rng:NextNumber() < 0.5 then vary(PAL.stoneWarm, rng, 0.02, 0.05, 0.06) else vary(PAL.rock, rng, 0.02, 0.05, 0.06)
	local s = CY(parent, h, d, CF(pos + V3(0, h * 0.2, 0)) * ANG(rng:NextNumber(-0.12, 0.12), rng:NextNumber(0, pi), rng:NextNumber(-0.12, 0.12)), col, MAT.Limestone)
	s.Name = "EdgeStone"
	return s
end

-- Produce heaped in a container opening. cf = centre of the opening (Y up).
local function produceTop(m, cf: CFrame, w: number, d: number, kind: string, rng: Random)
	local c = PRODUCE[kind] or PRODUCE.apples
	P(m, V3(w * 0.96, 0.24, d * 0.96), cf * CF(0, -0.06, 0), vary(c:Lerp(PAL.soil, 0.18), rng), MAT.Smooth)
	if kind == "carrots" or kind == "corn" then
		local n = math.clamp(floor(d / 0.5), 2, 4)
		for i = 1, n do
			local z = (i - (n + 1) / 2) * (d * 0.9 / n)
			local len = w * rng:NextNumber(0.62, 0.78)
			local dia = if kind == "corn" then 0.42 else 0.3
			local x = rng:NextNumber(-0.1, 0.1) * w
			CY(m, len, dia, cf * CF(x, 0.14, z) * ANG(0, rng:NextNumber(-0.15, 0.15), pi / 2), vary(c, rng), MAT.Smooth)
			WG(m, V3(0.1, 0.42, 0.5), cf * CF(x + len / 2 + 0.18, 0.24, z) * ANG(0, pi / 2, 0), vary(PAL.leafMid, rng), MAT.Smooth)
		end
	elseif kind == "pumpkins" or kind == "cabbages" then
		local n = max(1, floor(w / (if kind == "pumpkins" then 1.2 else 0.9)))
		for i = 1, n do
			local x = (i - (n + 1) / 2) * (w / n)
			local dia = min(w / n, d) * 0.9
			CY(m, dia * 0.6, dia, cf * CF(x, dia * 0.22, 0), vary(c, rng), MAT.Smooth)
			if kind == "pumpkins" then
				CY(m, 0.32, 0.16, cf * CF(x, dia * 0.55 + 0.1, 0), RGB(120, 140, 70), MAT.Smooth)
			else
				CY(m, dia * 0.45, dia * 1.15, cf * CF(x, dia * 0.12, 0) * ANG(0, rng:NextNumber(0, pi), 0), vary(PAL.leafMid, rng), MAT.Smooth)
			end
		end
	elseif kind == "grain" then
		WG(m, V3(w * 0.8, 0.35, d * 0.45), cf * CF(0, 0.22, -d * 0.22), vary(c, rng), MAT.Smooth)
		WG(m, V3(w * 0.8, 0.35, d * 0.45), cf * CF(0, 0.22, d * 0.22) * ANG(0, pi, 0), vary(c, rng), MAT.Smooth)
	else
		local nx = math.clamp(floor(w / 0.68), 1, 4)
		local nz = math.clamp(floor(d / 0.68), 1, 3)
		for ix = 1, nx do
			for iz = 1, nz do
				local x = (ix - (nx + 1) / 2) * (w / nx)
				local z = (iz - (nz + 1) / 2) * (d / nz)
				CY(m, 0.4, min(w / nx, d / nz) * 0.86, cf * CF(x, 0.12, z), vary(c, rng, 0.01, 0.06, 0.07), MAT.Smooth)
			end
		end
	end
end

local function barrelParts(m, g: CFrame, rng: Random)
	local col = vary(PAL.timber, rng)
	CY(m, 2.8, 2.0, g * CF(0, 1.4, 0), col, MAT.Wood, 2)
	CY(m, 1.3, 2.14, g * CF(0, 1.4, 0), col, MAT.Wood)
	CY(m, 0.2, 2.1, g * CF(0, 0.45, 0), RGB(96, 104, 100), MAT.Metal)
	CY(m, 0.2, 2.1, g * CF(0, 2.35, 0), RGB(96, 104, 100), MAT.Metal)
	CY(m, 0.1, 1.86, g * CF(0, 2.83, 0), vary(PAL.timberDark, rng), MAT.Wood)
end

local function crateParts(m, g: CFrame, rng: Random, kind: string?)
	local k = kind or pick(rng, PRODUCE_KINDS)
	local col = vary(PAL.timber, rng)
	P(m, V3(2.6, 1.4, 2.0), g * CF(0, 0.7, 0), col, MAT.Wood, 2)
	for _, sz in { -1, 1 } do
		P(m, V3(2.7, 0.26, 0.14), g * CF(0, 1.2, sz * 1.02), vary(PAL.timberDark, rng), MAT.Wood)
		P(m, V3(2.7, 0.26, 0.14), g * CF(0, 0.35, sz * 1.02), vary(PAL.timberDark, rng), MAT.Wood)
	end
	produceTop(m, g * CF(0, 1.4, 0), 2.3, 1.7, k, rng)
end

local function hayBaleParts(m, g: CFrame, rng: Random)
	local col = vary(PAL.hay, rng, 0.01, 0.04, 0.05)
	local c = g * CF(0, 1.55, 0) * ANG(0, 0, pi / 2)
	CY(m, 3.0, 3.1, c, col, MAT.Fabric, true)
	CY(m, 0.22, 3.18, c * CF(0, -0.85, 0), PAL.hayDark, MAT.Fabric)
	CY(m, 0.22, 3.18, c * CF(0, 0.85, 0), PAL.hayDark, MAT.Fabric)
end

local function churnParts(m, g: CFrame, rng: Random)
	local col = vary(PAL.churn, rng, 0.01, 0.02, 0.04)
	CY(m, 1.9, 1.2, g * CF(0, 0.95, 0), col, MAT.Metal, 2)
	CY(m, 0.16, 1.28, g * CF(0, 0.35, 0), vary(PAL.cream, rng), MAT.Metal)
	CY(m, 0.4, 0.95, g * CF(0, 2.1, 0), col, MAT.Metal)
	CY(m, 0.55, 0.62, g * CF(0, 2.5, 0), col, MAT.Metal)
	CY(m, 0.16, 0.8, g * CF(0, 2.84, 0), vary(PAL.cream, rng), MAT.Metal)
end

-- Terracotta pot with soil; returns the soil-top point for a flower asset.
local function potParts(m, g: CFrame, rng: Random, size: number?): Vector3
	local s = size or rng:NextNumber(0.9, 1.3)
	local col = vary(PAL.terracottaPot, rng)
	CY(m, 1.0 * s, 1.1 * s, g * CF(0, 0.5 * s, 0), col, MAT.Smooth, 2)
	CY(m, 0.25 * s, 1.32 * s, g * CF(0, 1.0 * s, 0), col, MAT.Smooth)
	CY(m, 0.06, 1.0 * s, g * CF(0, 1.1 * s, 0), PAL.soil, MAT.Sand)
	return (g * CF(0, 1.12 * s, 0)).Position
end

-- Planter box; returns soil points for flower assets.
local function planterParts(m, g: CFrame, rng: Random): { Vector3 }
	local col = vary(PAL.timber, rng)
	P(m, V3(5.0, 1.1, 1.8), g * CF(0, 0.55, 0), col, MAT.Wood, 2)
	P(m, V3(4.7, 0.12, 1.5), g * CF(0, 1.12, 0), PAL.soil, MAT.Sand)
	P(m, V3(5.2, 0.18, 2.0), g * CF(0, 1.1, 0), vary(PAL.timberDark, rng), MAT.Wood)
	for _, sx in { -1, 1 } do
		P(m, V3(0.42, 1.3, 2.0), g * CF(sx * 2.45, 0.65, 0), vary(PAL.timberDark, rng), MAT.Wood)
	end
	local out = {}
	for i = 1, 3 do
		table.insert(out, (g * CF((i - 2) * 1.5, 1.18, 0)).Position)
	end
	return out
end

-- Bench facing local -Z.
local function benchParts(m, g: CFrame, rng: Random)
	local wood = vary(PAL.timber, rng)
	local iron = PAL.lampPaint
	for i = 0, 2 do
		P(m, V3(5.0, 0.2, 0.5), g * CF(0, 1.55, -0.55 + i * 0.55), vary(wood, rng, 0.01, 0.03, 0.04), MAT.Wood, if i == 1 then 2 else nil)
	end
	for i = 0, 1 do
		local y = 2.4 + i * 0.6
		P(m, V3(5.0, 0.42, 0.18), g * CF(0, y, 0.75 + i * 0.12) * ANG(rad(-12), 0, 0), vary(wood, rng, 0.01, 0.03, 0.04), MAT.Wood)
	end
	for _, sx in { -2.2, 2.2 } do
		SLAB(m, g * V3(sx, 0, -0.8), g * V3(sx, 1.5, -0.6), 0.28, 0.28, nil, iron, MAT.Metal)
		SLAB(m, g * V3(sx, 0, 0.7), g * V3(sx, 3.4, 1.0), 0.28, 0.28, nil, iron, MAT.Metal)
		SLAB(m, g * V3(sx, 2.25, -0.85), g * V3(sx, 2.25, 0.85), 0.26, 0.2, nil, iron, MAT.Metal)
	end
end

local function mailboxParts(m, g: CFrame, rng: Random, plotId: number)
	local paint = PAINT_COLORS[(plotId % #PAINT_COLORS) + 1]
	P(m, V3(1.0, 0.5, 1.0), g * CF(0, 0.2, 0), vary(PAL.stone, rng), MAT.Limestone)
	P(m, V3(0.42, 3.6, 0.42), g * CF(0, 1.9, 0), vary(PAL.timber, rng), MAT.Wood, 2)
	P(m, V3(1.0, 0.7, 1.8), g * CF(0, 3.85, 0), paint, MAT.Smooth)
	CY(m, 1.8, 1.0, g * CF(0, 4.2, 0) * ANG(pi / 2, 0, 0), paint, MAT.Smooth)
	P(m, V3(0.06, 0.5, 0.7), g * CF(0.56, 4.75, 0.6), RGB(214, 84, 70), MAT.Smooth)
	ROD(m, g * V3(0.55, 3.8, 0.3), g * V3(0.55, 5.0, 0.3), 0.1, RGB(90, 90, 96), MAT.Metal)
end

local function cartParts(m, g: CFrame, rng: Random)
	local wood = vary(PAL.timber, rng)
	local paint = pick(rng, PAINT_COLORS)
	P(m, V3(3.4, 0.35, 5.6), g * CF(0, 2.0, 0), wood, MAT.Wood, 2)
	for _, sx in { -1, 1 } do
		P(m, V3(0.25, 1.0, 5.6), g * CF(sx * 1.6, 2.65, 0), vary(paint, rng), MAT.Wood)
		P(m, V3(0.35, 0.3, 5.7), g * CF(sx * 1.6, 3.2, 0), wood, MAT.Wood)
	end
	P(m, V3(3.4, 1.0, 0.25), g * CF(0, 2.65, 2.7), vary(paint, rng), MAT.Wood)
	P(m, V3(3.4, 1.0, 0.25), g * CF(0, 2.65, -2.7), vary(paint, rng), MAT.Wood)
	for _, sx in { -1, 1 } do
		local hub = g * CF(sx * 2.0, 1.5, 0.6)
		CY(m, 0.32, 3.0, hub * ANG(0, 0, pi / 2), vary(PAL.timberDark, rng), MAT.Wood)
		CY(m, 0.4, 2.3, hub * ANG(0, 0, pi / 2), wood, MAT.Wood)
		CY(m, 0.55, 0.7, hub * ANG(0, 0, pi / 2), vary(PAL.timberDark, rng), MAT.Wood)
	end
	SLAB(m, g * V3(-1.2, 1.9, -2.6), g * V3(-1.0, 0.25, -5.6), 0.3, 0.3, nil, wood, MAT.Wood)
	SLAB(m, g * V3(1.2, 1.9, -2.6), g * V3(1.0, 0.25, -5.6), 0.3, 0.3, nil, wood, MAT.Wood)
	if rng:NextNumber() < 0.5 then
		-- Load of produce crates.
		produceTop(m, g * CF(0, 2.55, -1.3), 2.9, 2.2, pick(rng, PRODUCE_KINDS), rng)
		produceTop(m, g * CF(0, 2.55, 1.3), 2.9, 2.2, pick(rng, PRODUCE_KINDS), rng)
	else
		-- Load of square hay bales.
		local col = vary(PAL.hay, rng)
		P(m, V3(2.9, 1.3, 2.4), g * CF(0, 2.82, -1.3), col, MAT.Fabric)
		P(m, V3(2.9, 1.3, 2.4), g * CF(0, 2.82, 1.3), vary(PAL.hay, rng), MAT.Fabric)
		P(m, V3(2.7, 1.2, 2.3), g * CF(0, 4.05, 0) * ANG(0, 0.2, 0), vary(PAL.hay, rng), MAT.Fabric)
	end
end

local function troughParts(m, g: CFrame, rng: Random)
	local col = vary(PAL.stone, rng)
	P(m, V3(4.4, 1.4, 1.9), g * CF(0, 0.7, 0), col, MAT.Limestone, 2)
	P(m, V3(4.6, 0.25, 2.1), g * CF(0, 1.35, 0), vary(PAL.stoneWarm, rng), MAT.Limestone)
	P(m, V3(4.0, 0.1, 1.5), g * CF(0, 1.42, 0), PAL.waterLight, MAT.Glass).Transparency = 0.3
end

local PROP_BUILDERS = {
	Barrel = barrelParts,
	Crate = crateParts,
	HayBale = hayBaleParts,
	MilkChurn = churnParts,
	Cart = cartParts,
	Trough = troughParts,
	Bench = benchParts,
}

-- Places one prop object in Village/Props.
local function prop(kind: string, g: CFrame, rng: Random, extra: any?): Model
	return object(kind, F.props, g, function(m)
		PROP_BUILDERS[kind](m, g, rng, extra)
	end)
end

local function flowerPot(g: CFrame, rng: Random, size: number?)
	local soil
	object("FlowerPot", F.props, g, function(m)
		soil = potParts(m, g, rng, size)
	end)
	plant("Flowers", soil, 1.5 * (size or 1), rng)
end

local function planter(g: CFrame, rng: Random)
	local soil
	object("Planter", F.props, g, function(m)
		soil = planterParts(m, g, rng)
	end)
	for _, p in soil do
		plant("Flowers", p, 1.6, rng)
	end
end

-------------------------------------------------------------------------------
-- Rail fence along a list of ground points (square posts, round rails).
-- Breaks rails where a point is false. One Model per run.
-------------------------------------------------------------------------------
local function railFenceParts(m, pts: { Vector3 | false }, rng: Random)
	local wood = vary(PAL.timber, rng)
	local prev: Vector3? = nil
	for i = 1, #pts do
		local p = pts[i]
		if p then
			local post = p :: Vector3
			P(m, V3(0.55, 3.5, 0.55), CF(post + V3(0, 1.45, 0)), vary(wood, rng, 0.01, 0.03, 0.05), MAT.Wood, 2)
			P(m, V3(0.7, 0.2, 0.7), CF(post + V3(0, 3.25, 0)), vary(PAL.timberDark, rng), MAT.Wood)
			if prev then
				for _, h in { 1.35, 2.55 } do
					ROD(m, prev + V3(0, h, 0), post + V3(0, h, 0), 0.32, vary(wood, rng, 0.01, 0.03, 0.05), MAT.Wood)
				end
			end
			occAdd(post.X, post.Z, 0.7)
			prev = post
		else
			prev = nil
		end
	end
end

local function railFence(folder: Instance, name: string, pts: { Vector3 | false }, rng: Random): Model?
	local first: Vector3? = nil
	local count = 0
	for _, p in pts do
		if p then
			count += 1
			first = first or (p :: Vector3)
		end
	end
	if count < 2 or not first then
		return nil
	end
	return object(name, folder, CF(first :: Vector3), function(m)
		railFenceParts(m, pts, rng)
	end)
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
	-- Pointed tip (two wedges).
	local tipX = 2.3
	WG(parent, V3(0.22, 0.45, 0.8), frame(cf * V3(tipX + 0.4, 0.225, 0), UP, -d), col, MAT.Wood)
	WG(parent, V3(0.22, 0.45, 0.8), frame(cf * V3(tipX + 0.4, -0.225, 0), -UP, -d), col, MAT.Wood)
end

local function signpost(pos: Vector3, arrows: { { dir: Vector3, text: string } }, rng: Random)
	local m = object("Signpost", F.signs, CF(pos), function(m)
		local wood = vary(PAL.timber, rng)
		P(m, V3(1.6, 0.6, 1.6), CF(pos + V3(0, 0.1, 0)) * ANG(0, rng:NextNumber(0, pi), 0), vary(PAL.stone, rng), MAT.Limestone)
		P(m, V3(0.7, 7.6, 0.7), CF(pos + V3(0, 3.6, 0)), wood, MAT.Wood, 2)
		WG(m, V3(0.8, 0.45, 0.4), CF(pos + V3(0, 7.62, -0.2)), vary(PAL.timberDark, rng), MAT.Wood)
		WG(m, V3(0.8, 0.45, 0.4), CF(pos + V3(0, 7.62, 0.2)) * ANG(0, pi, 0), vary(PAL.timberDark, rng), MAT.Wood)
		for i, a in arrows do
			local d = V3(a.dir.X, 0, a.dir.Z)
			if d.Magnitude > 1e-3 then
				d = d.Unit
				arrowBoard(m, pos + V3(0, 6.6 - (i - 1) * 1.15, 0) + d * 2.35, d, a.text, rng)
			end
		end
	end)
	plant("Flowers", pos + V3(1.1, 0, -1.0), 1.4, rng)
	occAdd(pos.X, pos.Z, 1.5)
	return m
end

-------------------------------------------------------------------------------
-- Plot entrances: connector strip (loose parts), gate (Model), mailbox, lamp.
-------------------------------------------------------------------------------
local function plotGate(plot, path, rng: Random)
	local L = plot.cframe.LookVector
	L = V3(L.X, 0, L.Z).Unit
	local Fr = V3(plot.front.X, 0, plot.front.Z)
	local R = L:Cross(UP)

	-- Sandy connector from the claim edge to the start of the painted path,
	-- in short segments that follow the ground.
	local reach = 26
	if path then
		local s0 = path.points[1]
		reach = math.clamp((V3(s0.X, 0, s0.Y) - Fr):Dot(L) + 4, 10, 34)
	end
	local nSeg = ceil(reach / 7)
	for i = 1, nSeg do
		local a = Fr + L * (0.4 + (reach - 0.4) * (i - 1) / nSeg)
		local b = Fr + L * (0.4 + (reach - 0.4) * i / nSeg)
		local ya, yb = ground(a.X, a.Z), ground(b.X, b.Z)
		local strip = SLAB(F.gates, V3(a.X, ya - 0.12, a.Z), V3(b.X, yb - 0.12, b.Z) + L * 0.2, 12, 0.3, UP, vary(PAL.sand, rng, 0.01, 0.03, 0.03), MAT.Sand)
		if strip then
			strip.Name = "Connector_" .. plot.id
		end
	end
	for _, side in { -1, 1 } do
		for i = 1, 4 do
			local t = (i - 0.4) / 4
			local c = Fr + L * (reach * t) + R * side * rng:NextNumber(6.6, 7.4)
			if WL.distanceToPlot(c.X, c.Z) > 1.5 then
				local stone = edgeStone(F.edging, gp(c.X, c.Z), rng)
				if stone then
					stone:SetAttribute("PlotId", plot.id) -- part of the plot's entrance
				end
			end
		end
	end

	-- Gate just outside the claim. Local -Z (LookVector) points away from the plot.
	local Gc = Fr + L * 3.5
	local gy = min(ground(Gc.X - R.X * 10, Gc.Z - R.Z * 10), ground(Gc.X + R.X * 10, Gc.Z + R.Z * 10), ground(Gc.X, Gc.Z))
	local base = V3(Gc.X, gy, Gc.Z)
	local gcf = CFrame.lookAt(base, base + L)
	local HALFW = 9.5
	local soils = {}
	local gate = object("PlotGate_" .. plot.id, F.gates, gcf, function(m)
		local wood = vary(PAL.timber, rng)
		local dark = vary(PAL.timberDark, rng)
		local function at(x: number, y: number, z: number?): CFrame
			return gcf * CF(x, y, z or 0)
		end
		for _, sx in { -1, 1 } do
			local x = sx * HALFW
			P(m, V3(2.4, 1.2, 2.4), at(x, 0.1), vary(PAL.stone, rng), MAT.Limestone, 2)
			P(m, V3(1.4, 11, 1.4), at(x, 5.9), wood, MAT.Wood, true)
			WG(m, V3(1.7, 0.6, 0.85), at(x, 11.7, -0.425), dark, MAT.Wood)
			WG(m, V3(1.7, 0.6, 0.85), at(x, 11.7, 0.425) * ANG(0, pi, 0), dark, MAT.Wood)
			SLAB(m, at(x, 7.6).Position, at(x - sx * 2.6, 9.8).Position, 0.55, 0.55, nil, dark, MAT.Wood)
			-- Flower box outside each post (flowers are assets).
			local bx = sx * (HALFW + 2.6)
			P(m, V3(3.2, 1.2, 1.8), at(bx, 0.6), vary(PAL.timber, rng), MAT.Wood, 2)
			P(m, V3(2.9, 0.1, 1.5), at(bx, 1.22), PAL.soil, MAT.Sand)
			table.insert(soils, at(bx - 0.7, 1.27).Position)
			table.insert(soils, at(bx + 0.7, 1.27).Position)
			-- Open gate leaf, swung outwards (towards the path).
			local hinge = at(x - sx * 0.8, 0)
			local leaf = hinge * ANG(0, sx * rad(-78), 0)
			local lw = HALFW - 1.2
			local function lp(u: number, y: number): CFrame
				return leaf * CF(-sx * u, y, 0)
			end
			for _, y in { 1.3, 3.6 } do
				P(m, V3(lw, 0.4, 0.25), lp(lw / 2, y), wood, MAT.Wood)
			end
			for _, u in { 0.2, lw / 2, lw - 0.2 } do
				P(m, V3(0.35, 3.0, 0.25), lp(u, 2.45), dark, MAT.Wood)
			end
			SLAB(m, lp(0.4, 1.4).Position, lp(lw - 0.4, 3.5).Position, 0.3, 0.2, leaf.LookVector, wood, MAT.Wood)
		end
		-- Cross beam with a small pitched roof.
		P(m, V3(2 * HALFW + 3, 1.0, 1.2), at(0, 10.4), wood, MAT.Wood, true)
		local roofCol = vary(PAL.roofTerra, rng)
		WG(m, V3(2 * HALFW + 3.6, 1.0, 1.1), at(0, 11.4, -0.55), roofCol, MAT.Smooth)
		WG(m, V3(2 * HALFW + 3.6, 1.0, 1.1), at(0, 11.4, 0.55) * ANG(0, pi, 0), roofCol, MAT.Smooth)
		-- Hanging sign.
		local signCF = at(0, 7.9)
		local cream = vary(PAL.cream, rng, 0.01, 0.03, 0.03)
		local board = P(m, V3(8, 2.2, 0.35), signCF, cream, MAT.Wood)
		board.Name = "PlotSign"
		signText(board, Enum.NormalId.Front, "Plot " .. plot.id)
		signText(board, Enum.NormalId.Back, "Plot " .. plot.id)
		for _, dy in { -1.2, 1.2 } do
			P(m, V3(8.4, 0.28, 0.45), signCF * CF(0, dy, 0), dark, MAT.Wood)
		end
		for _, sx in { -1, 1 } do
			ROD(m, signCF * V3(sx * 3, 1.3, 0), gcf * V3(sx * 3, 9.9, 0), 0.12, RGB(96, 96, 100), MAT.Metal)
		end
	end)
	gate:SetAttribute("PlotId", plot.id)
	for _, p in soils do
		plant("Flowers", p, 1.5, rng)
	end

	occAdd(Gc.X - R.X * HALFW, Gc.Z - R.Z * HALFW, 4)
	occAdd(Gc.X + R.X * HALFW, Gc.Z + R.Z * HALFW, 4)
	occAdd(Gc.X, Gc.Z, 6)

	-- Mailbox and a garden lamp.
	local mb = Fr + L * 7 + R * 13.5
	local mg = CFrame.lookAt(gp(mb.X, mb.Z), gp(mb.X, mb.Z) - R)
	local mbox = object("Mailbox", F.props, mg, function(m)
		mailboxParts(m, mg, rng, plot.id)
	end)
	mbox:SetAttribute("PlotId", plot.id)
	occAdd(mb.X, mb.Z, 1.4)
	local lp = Fr + L * 6 - R * 13.5
	local gateLamp = lamp("Garden", gp(lp.X, lp.Z), R, rng)
	if gateLamp then
		gateLamp:SetAttribute("PlotId", plot.id) -- part of the plot's entrance
	end
	occAdd(lp.X, lp.Z, 1.2)
	return gate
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

-- Imported footbridge (Building_Footbridge: deck along its local Z, about 30
-- studs long and 8 wide). It is stretched along Z to `span` studs (parts are
-- lengthened, not scaled up, so the deck keeps its width and height) and laid
-- along the path direction D, its base on the lower bank.
local function assetBridge(template: Instance, index: number, center: Vector3, D: Vector3, span: number, baseY: number): Model
	local rot = CFrame.lookAt(Vector3.zero, D).Rotation -- local Z along the path (deck is symmetric)
	local m = Assets.spawn(template, CF(center.X, baseY - 0.3, center.Z) * rot, 1, nil)
	m.Name = "Bridge_" .. index
	local bbCf, bbSize = m:GetBoundingBox()
	local frameCF = CF(bbCf.Position) * rot
	local length = bbSize.Z
	if length > 1 then
		local k = span / length
		for _, d in m:GetDescendants() do
			if d:IsA("BasePart") then
				local lc = frameCF:ToObjectSpace(d.CFrame)
				-- How much each of the part's own axes lies along the deck.
				local along = lc:VectorToObjectSpace(Vector3.zAxis)
				local function f(c: number): number
					return 1 + (k - 1) * c * c
				end
				d.Size = V3(d.Size.X * f(along.X), d.Size.Y * f(along.Y), d.Size.Z * f(along.Z))
				d.CFrame = frameCF * (CF(lc.X, lc.Y, lc.Z * k) * lc.Rotation)
			end
		end
		m:SetAttribute("SpanScale", k)
	end
	m.Parent = F.bridges
	return m
end

local function footbridge(info, index: number, rng: Random)
	local pos = info.position
	local ang = info.pathAngle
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
	local center = V3(pos.X, (yA + yB) / 2, pos.Y)
	local bcf = CFrame.lookAt(center, center + D) -- local -Z = along the path
	local function deckY(v: number): number
		local t = (v + H) / (2 * H)
		local base = yA + (yB - yA) * t
		return base + 0.2 + rise * (1 - (v / H) ^ 2)
	end
	local function P3(u: number, y: number, v: number): Vector3
		local p = bcf * V3(u, 0, -v)
		return V3(p.X, y, p.Z)
	end
	local corners = {}
	for _, sv in { -1, 1 } do
		for _, su in { -1, 1 } do
			table.insert(corners, { su = su, sv = sv, p = P3(su * (deckW / 2 + 3.2), 0, sv * (H + 1.0)) })
		end
	end
	local template = Assets.get("Buildings", "Building_Footbridge")
	local m: Model
	if template then
		m = assetBridge(template, index, center, D, 2 * H + 2, min(yA, yB))
	else
		m = object("Bridge_" .. index, F.bridges, bcf, function(m)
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
			-- Fascia beams along both deck edges.
			for _, su in { -1, 1 } do
				local prev: Vector3? = nil
				for i = 0, 8 do
					local v = -H + i * (2 * H / 8)
					local p = P3(su * (deckW / 2 + 0.1), deckY(v) - 0.65, v)
					if prev then
						SLAB(m, prev, p, 0.5, 0.9, nil, dark, MAT.Wood)
					end
					prev = p
				end
			end
			-- Under-arch beams following the arc.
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
			-- Stone abutments at both ends, reaching down into the bank.
			for _, sv in { -1, 1 } do
				local v = sv * (H - 1.5)
				local y = deckY(v)
				local c = P3(0, 0, v)
				local gy = ground(c.X, c.Z)
				local bottom = min(gy, y - 1.6) - 1.2
				local h = y - 0.2 - bottom
				P(m, V3(deckW + 2.4, h, 3.2), bcf.Rotation + V3(c.X, bottom + h / 2, c.Z), vary(PAL.stone, rng), MAT.Limestone, 2)
				for _, su in { -1, 1 } do
					local pc = P3(su * (deckW / 2 + 1.2), 0, v)
					P(m, V3(2.6, h + 0.6, 3.4), bcf.Rotation + V3(pc.X, bottom + (h + 0.6) / 2, pc.Z), vary(PAL.stoneWarm, rng), MAT.Limestone, 2)
				end
			end
			-- Railings: square posts following the arch, a top rail and a mid rail.
			local postN = ceil(2 * H / 4.4)
			for _, su in { -1, 1 } do
				local prevTop: Vector3? = nil
				local prevMid: Vector3? = nil
				for i = 0, postN do
					local v = -H + 1.2 + i * ((2 * H - 2.4) / postN)
					local y = deckY(v)
					local u = su * (deckW / 2 - 0.35)
					local isEnd = i == 0 or i == postN
					local hPost = if isEnd then 4.2 else 3.4
					local w = if isEnd then 0.8 else 0.5
					P(m, V3(w, hPost, w), bcf.Rotation + P3(u, y + hPost / 2 - 0.1, v), wood, MAT.Wood, 2)
					P(m, V3(w + 0.25, 0.25, w + 0.25), bcf.Rotation + P3(u, y + hPost - 0.05, v), dark, MAT.Wood)
					local top = P3(u, y + 3.1, v)
					local mid = P3(u, y + 1.7, v)
					if prevTop then
						SLAB(m, prevTop, top, 0.42, 0.32, nil, wood, MAT.Wood, 2)
						ROD(m, prevMid :: Vector3, mid, 0.26, wood, MAT.Wood)
					end
					prevTop, prevMid = top, mid
				end
			end
		end)
	end
	m:SetAttribute("BridgeIndex", index)
	m:SetAttribute("BridgeX", pos.X)
	m:SetAttribute("BridgeZ", pos.Y)
	-- Garden lamps on two diagonal corners, flowers on the others.
	for _, c in corners do
		local p = c.p
		if WL.distanceToCreek(p.X, p.Z, 40) > 1 and WL.distanceToPath(p.X, p.Z, 40) > 0.6 then
			if c.su == c.sv then
				lamp("Garden", gp(p.X, p.Z), -D * c.sv, rng)
			else
				plant("Flowers", gp(p.X, p.Z), 1.8, rng)
				plant("Bushes", gp(p.X + D.X * c.sv * 2.5, p.Z + D.Z * c.sv * 2.5), 3.2, rng)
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
	P(m, V3(w + 0.4, 0.3, d + 0.4), cf * CF(0, -0.1, 0), vary(PAL.stoneWarm, rng), MAT.Limestone)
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
		-- Eave board and verge boards.
		SLAB(m, cf * (eave + n * 0.3 + V3(-half - 0.1, -0.2, 0)), cf * (eave + n * 0.3 + V3(half + 0.1, -0.2, 0)), 0.7, 0.5, nw, vary(color, rng, 0.01, 0.03, 0.06), MAT.Smooth)
		for _, sx in { -1, 1 } do
			SLAB(m, cf * (eave + n * 0.5 + V3(sx * half, 0, 0)), cf * (ridge + n * 0.5 + V3(sx * half, 0, 0)), 0.45, 0.7, nw, vary(PAL.timber, rng, 0.01, 0.03, 0.06), MAT.Wood)
		end
	end
	ROD(m, cf * V3(-half - 0.3, ridgeY + 0.75, 0), cf * V3(half + 0.3, ridgeY + 0.75, 0), 1.15, vary(color, rng, 0.01, 0.03, 0.03), MAT.Smooth)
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
	P(m, V3(w + 0.6, 0.35, 0.5), face * CF(0, -h / 2 - 0.15, -0.3), vary(PAL.timber, rng), MAT.Wood)
	P(m, V3(w + 0.5, 0.4, 0.45), face * CF(0, h / 2 + 0.2, -0.25), vary(PAL.timber, rng), MAT.Wood)
	if full then
		for _, sx in { -1, 1 } do
			P(m, V3(w * 0.48, h + 0.2, 0.15), face * CF(sx * (w * 0.74 + 0.12), 0, -0.18), vary(paint, rng), MAT.Wood)
		end
		-- Window box with a low strip of leaves and a few flat blooms.
		P(m, V3(w + 0.4, 0.6, 0.7), face * CF(0, -h / 2 - 0.7, -0.5), vary(PAL.timber, rng), MAT.Wood)
		P(m, V3(w + 0.2, 0.35, 0.55), face * CF(0, -h / 2 - 0.25, -0.5), vary(PAL.leafMid, rng), MAT.Smooth)
		local fc = pick(rng, BLOOMS)
		for k = 1, 3 do
			CY(m, 0.14, 0.42, face * CF((k - 2) * w * 0.3, -h / 2 - 0.02, -0.5 + rng:NextNumber(-0.1, 0.1)), vary(fc, rng), MAT.Smooth)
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
	CY(m, 0.25, 0.25, face * CF(w * 0.3, h * 0.45, -0.35) * ANG(pi / 2, 0, 0), PAL.brass, MAT.Metal)
end

-- Little wall lantern with a warm light.
local function wallLantern(m, face: CFrame, rng: Random)
	ROD(m, face * V3(0, 0, 0), face * V3(0, 0, -0.7), 0.15, PAL.lampPaint, MAT.Metal)
	local c = face * V3(0, -0.4, -0.8)
	CY(m, 0.2, 0.75, CF(c + V3(0, 0.45, 0)), PAL.lampPaint, MAT.Metal)
	local g = CY(m, 0.7, 0.55, CF(c), RGB(255, 242, 214), MAT.Glass)
	g.Transparency = 0.4
	local b = CY(m, 0.4, 0.3, CF(c), PAL.glow, MAT.Neon)
	light(b, 10, 0.8)
	local _ = rng
end

-------------------------------------------------------------------------------
-- Filler buildings. Each takes (m, cf, rng, depth, G, extra) where G(lx, lz)
-- gives a ground CFrame at a local offset (building yaw). Things around a
-- building (barrels, pots, plants) are placed as their own objects.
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
			P(m, V3(0.9, H, 0.9), cf * CF(sx * W / 2, H / 2, sz * D / 2), vary(PAL.timber, rng), MAT.Wood)
		end
	end
	local plate = vary(PAL.timber, rng)
	for _, sz in { -1, 1 } do
		P(m, V3(W, 0.7, 0.7), cf * CF(0, H - 0.1, sz * D / 2), plate, MAT.Wood)
		P(m, V3(W, 0.45, 0.6), cf * CF(0, H * 0.47, sz * D / 2), plate, MAT.Wood)
	end
	for _, sx in { -1, 1 } do
		P(m, V3(0.7, 0.7, D), cf * CF(sx * W / 2, H - 0.1, 0), plate, MAT.Wood)
	end
	gableRoof(m, cf, W, D, H, Hr, 1.3, roofCol, rng, wallCol)
	-- Chimney.
	local chx = (if rng:NextNumber() < 0.5 then -1 else 1) * W * 0.3
	local chz = D * 0.18
	local chTop = H + Hr + 1.6
	local stone = vary(PAL.stone, rng)
	P(m, V3(2.2, chTop - H, 2.2), cf * CF(chx, (H + chTop) / 2, chz), stone, MAT.Limestone, true)
	P(m, V3(2.7, 0.45, 2.7), cf * CF(chx, chTop, chz), vary(PAL.stoneWarm, rng), MAT.Limestone)
	local pot = CY(m, 0.9, 1.0, cf * CF(chx, chTop + 0.6, chz), vary(PAL.terracottaPot, rng), MAT.Smooth)
	if rng:NextNumber() < 0.6 then
		smoke(pot)
	end
	-- Front: door, two full windows, wall lantern.
	local faceF = CFrame.lookAt((cf * CF(0, 0, -D / 2)).Position, (cf * CF(0, 0, -D / 2 - 1)).Position)
	door(m, faceF, 2.8, 6.0, paint, rng)
	wallLantern(m, faceF * CF(0, 7.4, 0), rng)
	for _, sx in { -1, 1 } do
		local wx = sx * (W * 0.29)
		local face = CFrame.lookAt((cf * CF(wx, 4.6, -D / 2)).Position, (cf * CF(wx, 4.6, -D / 2 - 1)).Position)
		window(m, face, 2.4, 2.4, true, rng, paint)
	end
	for _, sx in { -1, 1 } do
		local face = CFrame.lookAt((cf * CF(sx * W / 2, 4.6, 0)).Position, (cf * CF(sx * W / 2 + sx, 4.6, 0)).Position)
		window(m, face, 2.0, 2.2, false, rng, paint)
		local gface = CFrame.lookAt((cf * CF(sx * (W / 2 - 0.05), H + Hr * 0.38, 0)).Position, (cf * CF(sx * W, H + Hr * 0.38, 0)).Position)
		window(m, gface, 1.4, 1.4, false, rng, paint)
	end
	local back = CFrame.lookAt((cf * CF(0, 4.6, D / 2)).Position, (cf * CF(0, 4.6, D / 2 + 1)).Position)
	window(m, back, 2.2, 2.2, false, rng, paint)
	-- Doorstep stones.
	for i = 1, 3 do
		local g = G(rng:NextNumber(-0.3, 0.3), -D / 2 - 1.2 - i * 2.2)
		CY(m, 0.26, rng:NextNumber(1.8, 2.3), g * CF(0, 0.04, 0), vary(PAL.stoneWarm, rng), MAT.Limestone)
	end
	-- Garden (assets and props, each their own object).
	for _, sx in { -1, 1 } do
		plant("Bushes", G(sx * (W / 2 + 1.6), -D / 2 - 1.4).Position, rng:NextNumber(3, 4), rng)
		for k = 1, 2 do
			plant("Flowers", G(sx * (2.6 + k * 2.4), -D / 2 - 1.4).Position, 1.6, rng)
		end
	end
	plant("Trees", G(-(W / 2 + 9), D * 0.4).Position, rng:NextNumber(26, 32), rng, "Broadleaf")
	if rng:NextNumber() < 0.5 then
		prop("Barrel", G(W / 2 + 1.9, D * 0.1), rng)
	else
		flowerPot(G(W / 2 + 1.7, -D * 0.1), rng)
		flowerPot(G(W / 2 + 1.5, D * 0.15), rng, 0.8)
	end
end

function Structures.shed(m, cf: CFrame, rng: Random, depth: number, G)
	local W, D, H = 7.5, 5.5, 6.2
	local wood = vary(PAL.timber, rng)
	local paint = pick(rng, PAINT_COLORS)
	plinth(m, cf, W + 0.8, D + 0.8, depth, rng)
	P(m, V3(W, H, D), cf * CF(0, H / 2, 0), wood, MAT.Wood, true)
	for i = -2, 2 do
		if i ~= 0 then
			P(m, V3(0.3, H - 0.4, 0.15), cf * CF(i * 1.4, H / 2, -D / 2 - 0.07), vary(PAL.timberDark, rng), MAT.Wood)
		end
	end
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			P(m, V3(0.6, H + 0.6, 0.6), cf * CF(sx * W / 2, (H + 0.6) / 2, sz * D / 2), vary(PAL.timberDark, rng), MAT.Wood)
		end
	end
	-- Lean-to roof sloping to the back.
	local a = cf * V3(0, H + 1.4, -D / 2 - 1.0)
	local b = cf * V3(0, H + 0.1, D / 2 + 1.0)
	local roofCol = vary(if rng:NextNumber() < 0.5 then PAL.roofSlate else PAL.barnRed, rng)
	SLAB(m, a, b, W + 1.6, 0.5, cf.UpVector, roofCol, MAT.Smooth, true)
	for _, sx in { -1, 1 } do
		WG(m, V3(0.4, 1.3, D), frame(cf * V3(sx * (W / 2 - 0.2), H + 0.65, 0), cf.UpVector, cf.LookVector), wood, MAT.Wood)
	end
	local face = CFrame.lookAt((cf * CF(0, 0, -D / 2)).Position, (cf * CF(0, 0, -D / 2 - 1)).Position)
	door(m, face * CF(-1.6, 0, -0.08), 2.2, 4.8, paint, rng)
	local side = CFrame.lookAt((cf * CF(W / 2, 3.8, 0)).Position, (cf * CF(W / 2 + 1, 3.8, 0)).Position)
	window(m, side, 1.8, 1.6, true, rng, paint)
	-- A rake leaning on the wall.
	local rakeBase = G(1.6, -D / 2 - 0.6).Position
	ROD(m, rakeBase, rakeBase + cf:VectorToWorldSpace(V3(0.3, 5.0, 0.4)), 0.18, vary(PAL.timber, rng), MAT.Wood)
	ROD(m, rakeBase + cf:VectorToWorldSpace(V3(-0.5, 0.15, -0.05)), rakeBase + cf:VectorToWorldSpace(V3(0.6, 0.15, -0.05)), 0.2, RGB(120, 124, 128), MAT.Metal)
	prop("Barrel", G(-W / 2 - 1.6, -1.0), rng)
	flowerPot(G(2.9, -D / 2 - 1.1), rng)
	plant("Bushes", G(W / 2 + 1.4, D / 2 + 0.8).Position, 3.4, rng)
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
			SLAB(m, eave + cf.RightVector * x + nrm * 0.15, ridge + cf.RightVector * x + nrm * 0.15, 0.25, 0.25, nrm, white, MAT.Smooth)
			P(m, V3(0.28, H - 1.3, 0.28), cf * CF(x, 1.3 + (H - 1.3) / 2, sz * D / 2), white, MAT.Smooth)
		end
		P(m, V3(W, 0.32, 0.32), cf * CF(0, H, sz * D / 2), white, MAT.Smooth)
	end
	P(m, V3(W + 0.4, 0.4, 0.4), cf * CF(0, H + Hr + 0.1, 0), white, MAT.Smooth)
	-- Benches of seedling trays inside.
	for _, sz in { -1, 1 } do
		P(m, V3(W - 3, 0.3, 2.0), cf * CF(0, 2.8, sz * 2.4), vary(PAL.timber, rng), MAT.Wood)
		for i = 1, 6 do
			local x = -W / 2 + 2.2 + (i - 1) * (W - 4.4) / 5
			P(m, V3(1.5, 0.35, 1.5), cf * CF(x, 3.12, sz * 2.4), vary(PAL.terracottaPot, rng), MAT.Smooth)
			CY(m, 0.45, rng:NextNumber(0.9, 1.2), cf * CF(x, 3.5, sz * 2.4), vary(if i % 2 == 0 then PAL.leafLight else PAL.leafMid, rng), MAT.Smooth)
		end
	end
	local face = CFrame.lookAt((cf * CF(0, 0, -D / 2)).Position, (cf * CF(0, 0, -D / 2 - 1)).Position)
	door(m, face * CF(0, 1.3, -0.05), 2.2, 3.8, RGB(150, 196, 170), rng)
	for _, sx in { -1, 1 } do
		flowerPot(G(sx * 2.4, -D / 2 - 1.3), rng)
		plant("Flowers", G(sx * (W / 2 + 1.4), -D / 2 + 1).Position, 1.7, rng)
	end
	prop("Trough", G(W / 2 + 2.2, 1.0) * ANG(0, pi / 2, 0), rng)
end

function Structures.well(m, cf: CFrame, rng: Random, depth: number, G)
	local stone = vary(PAL.stone, rng)
	CY(m, 2.4 + depth, 5.0, cf * CF(0, (2.4 - depth) / 2, 0), stone, MAT.Limestone, true)
	CY(m, 0.2, 4.2, cf * CF(0, 2.15, 0), PAL.waterLight, MAT.Glass).Transparency = 0.3
	for i = 0, 9 do
		local a = i / 10 * pi * 2
		P(m, V3(1.5, 0.55, 0.9), cf * CF(cos(a) * 2.3, 2.55, sin(a) * 2.3) * ANG(0, -a + pi / 2, 0), vary(PAL.stoneWarm, rng), MAT.Limestone)
	end
	local wood = vary(PAL.timber, rng)
	for _, sx in { -1, 1 } do
		P(m, V3(0.6, 6.4, 0.6), cf * CF(sx * 2.7, 3.2, 0), wood, MAT.Wood, 2)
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
		local a = i * 2.2 + rng:NextNumber(-0.4, 0.4)
		plant("Bushes", G(cos(a) * 5, sin(a) * 5).Position, 3.2, rng)
	end
	for _, sx in { -1, 1 } do
		plant("Flowers", G(sx * 3.8, -3.6).Position, 1.6, rng)
	end
	prop("MilkChurn", G(-3.9, 2.2), rng)
end

function Structures.beehives(m, cf: CFrame, rng: Random, depth: number, G)
	local straw = vary(PAL.hay, rng)
	for i = -1, 1, 2 do
		-- Traditional straw skep on a stump.
		local g = G(i * 3.2, -1.0)
		CY(m, 1.3 + 0.4, 1.8, g * CF(0, 0.45, 0), vary(PAL.trunk, rng), MAT.Wood, 2)
		CY(m, 0.15, 2.0, g * CF(0, 1.3, 0), vary(PAL.timber, rng), MAT.Wood)
		for k = 0, 3 do
			CY(m, 0.6, 2.0 - k * 0.42, g * CF(0, 1.65 + k * 0.52, 0), vary(straw, rng, 0.01, 0.03, 0.05), MAT.Fabric)
		end
		P(m, V3(0.5, 0.35, 0.2), g * CF(0, 1.75, -0.98), RGB(70, 60, 50), MAT.Smooth)
	end
	for i = -1, 1, 2 do
		-- Painted box hive on legs.
		local g = G(i * 4.2, 3.2)
		local col = vary(if i < 0 then PAL.cream else RGB(240, 220, 160), rng)
		for _, sx in { -1, 1 } do
			for _, sz in { -0.7, 0.7 } do
				P(m, V3(0.25, 1.5, 0.25), g * CF(sx * 0.9, 0.45, sz), PAL.timber, MAT.Wood)
			end
		end
		for k = 0, 2 do
			P(m, V3(2.2, 0.85, 1.9), g * CF(0, 1.6 + k * 0.88, 0), vary(col, rng, 0.01, 0.03, 0.03), MAT.Wood, 2)
		end
		WG(m, V3(2.6, 0.5, 1.25), g * CF(0, 4.5, -0.625), PAL.roofSlate, MAT.Smooth)
		WG(m, V3(2.6, 0.5, 1.25), g * CF(0, 4.5, 0.625) * ANG(0, pi, 0), PAL.roofSlate, MAT.Smooth)
		P(m, V3(2.4, 0.15, 2.3), g * CF(0, 4.2, 0), vary(col, rng), MAT.Wood)
	end
	local beeSpot = P(m, V3(8, 3, 6), cf * CF(0, 3.2, 1), RGB(255, 255, 255), MAT.Smooth)
	beeSpot.Name = "BeeSpot"
	beeSpot.Transparency = 1
	bees(beeSpot)
	-- A honey stand.
	local stand = G(6.5, -4.0)
	P(m, V3(2.6, 0.25, 1.4), stand * CF(0, 2.4, 0), vary(PAL.timber, rng), MAT.Wood, 2)
	for _, sx in { -1, 1 } do
		P(m, V3(0.25, 2.4, 0.25), stand * CF(sx * 1.1, 1.15, 0), PAL.timber, MAT.Wood)
	end
	for k = 1, 3 do
		CY(m, 0.6, 0.5, stand * CF(-0.8 + (k - 1) * 0.8, 2.82, 0), RGB(240, 176, 60), MAT.Glass).Transparency = 0.15
	end
	-- Low rail fence round the back (part of the garden).
	local pts = {}
	for i = 0, 6 do
		local a = i / 6 * pi
		table.insert(pts, G(cos(a) * 9.5, sin(a) * 7 + 1.5).Position)
	end
	railFenceParts(m, pts, rng)
	-- Lavender and wildflower borders (assets).
	for i = 0, 6 do
		local a = pi + i / 6 * pi
		plant("Flowers", G(cos(a) * 8.5, sin(a) * 6.5 + 1).Position, 1.8, rng, "Lavender")
	end
	for i = 1, 3 do
		plant("Flowers", G(-5 + i * 2.6, -5.4).Position, 1.6, rng)
	end
end

local function hayBaleInBarn(m, g: CFrame, rng: Random)
	hayBaleParts(m, g, rng)
end

function Structures.haybarn(m, cf: CFrame, rng: Random, depth: number, G)
	local W, D, H = 14, 9, 7.5
	local wood = vary(PAL.timber, rng)
	for ix = -1, 1 do
		for _, sz in { -1, 1 } do
			local x, z = ix * W / 2, sz * D / 2
			local g = G(x, z)
			P(m, V3(1.6, 0.8, 1.6), g * CF(0, 0.1, 0), vary(PAL.stone, rng), MAT.Limestone)
			local baseY = g.Position.Y - 0.3
			local topY = (cf * V3(0, H, 0)).Y
			local wp = cf * V3(x, 0, z)
			P(m, V3(0.9, topY - baseY, 0.9), CF(wp.X, (topY + baseY) / 2, wp.Z) * cf.Rotation, wood, MAT.Wood, true)
		end
		P(m, V3(0.6, 0.6, D), cf * CF(ix * W / 2, H - 0.3, 0), wood, MAT.Wood)
	end
	for _, sz in { -1, 1 } do
		P(m, V3(W, 0.7, 0.7), cf * CF(0, H - 0.3, sz * D / 2), wood, MAT.Wood)
		for _, sx in { -1, 1 } do
			SLAB(m, cf * V3(sx * W / 2, H - 2.2, sz * D / 2), cf * V3(sx * (W / 2 - 1.8), H - 0.3, sz * D / 2), 0.4, 0.4, nil, wood, MAT.Wood)
		end
	end
	gableRoof(m, cf, W, D, H, 3.6, 1.2, PAL.barnRed, rng, vary(PAL.timber, rng))
	-- Hay inside.
	for i = 0, 2 do
		hayBaleInBarn(m, G(-4.5 + i * 4.5, -1.6) * ANG(0, pi / 2, 0), rng)
		hayBaleInBarn(m, G(-4.5 + i * 4.5, 1.8) * ANG(0, pi / 2, 0), rng)
	end
	hayBaleInBarn(m, G(-2.25, 0.1) * CF(0, 2.9, 0) * ANG(0, pi / 2, 0), rng)
	hayBaleInBarn(m, G(2.25, 0.1) * CF(0, 2.9, 0) * ANG(0, pi / 2, 0), rng)
	for _ = 1, 3 do
		P(m, V3(rng:NextNumber(1.4, 2.2), 0.1, rng:NextNumber(1, 1.6)), G(rng:NextNumber(-6, 6), -D / 2 - rng:NextNumber(0.5, 1.5)) * CF(0, 0.05, 0) * ANG(0, rng:NextNumber(0, pi), 0), vary(PAL.hay, rng), MAT.Fabric)
	end
	local pf = G(W / 2 + 0.8, -D / 2 + 0.6).Position
	ROD(m, pf, pf + cf:VectorToWorldSpace(V3(-0.5, 5.0, 0.2)), 0.18, PAL.timber, MAT.Wood)
	prop("Cart", G(W / 2 + 5.0, 0) * ANG(0, rad(15), 0), rng)
end

-- Orchard: rows of young fruit trees (assets), a low fence, ladder and crates.
function Structures.orchard(m, cf: CFrame, rng: Random, depth: number, G)
	for ix = -1, 1 do
		for iz = -1, 1 do
			local g = G(ix * 10 + rng:NextNumber(-1, 1), iz * 10 + rng:NextNumber(-1, 1))
			plant("Trees", g.Position, rng:NextNumber(14, 18), rng, if iz == 0 then "Blossom" else "Young")
			-- A mulch ring round the trunk.
			CY(m, 0.15, 2.2, g * CF(0, 0.05, 0), vary(PAL.soil, rng), MAT.Sand)
		end
	end
	-- Ladder.
	local lb = G(-7.0, -4.0).Position
	local lt = lb + cf:VectorToWorldSpace(V3(-1.2, 5.0, -0.5))
	for _, sx in { -0.5, 0.5 } do
		local off = cf.RightVector * sx
		SLAB(m, lb + off, lt + off, 0.22, 0.22, nil, PAL.timber, MAT.Wood)
	end
	for k = 1, 4 do
		local p = lb:Lerp(lt, k / 5)
		ROD(m, p - cf.RightVector * 0.5, p + cf.RightVector * 0.5, 0.14, PAL.timber, MAT.Wood)
	end
	-- Low rail fence on three sides.
	local pts = {}
	for i = 0, 4 do
		table.insert(pts, G(-15, -15 + i * 7.5).Position)
	end
	for i = 1, 3 do
		table.insert(pts, G(-15 + i * 7.5, 15).Position)
	end
	for i = 0, 4 do
		table.insert(pts, G(15, 15 - i * 7.5).Position)
	end
	railFenceParts(m, pts, rng)
	prop("Crate", G(4.5, -16.5), rng, "apples")
	prop("Crate", G(1.4, -16.8) * ANG(0, 0.3, 0), rng, "apples")
end

-- Vegetable garden: raised beds of cabbages, carrots, pumpkins and lettuce.
function Structures.vegetables(m, cf: CFrame, rng: Random, depth: number, G)
	local wood = vary(PAL.timber, rng)
	for i = 0, 3 do
		local z = -6 + i * 4
		local g = G(0, z)
		P(m, V3(11, 0.9 + 0.4, 2.6), g * CF(0, 0.25, 0), wood, MAT.Wood, 2)
		P(m, V3(10.6, 0.15, 2.2), g * CF(0, 0.85, 0), PAL.soil, MAT.Sand)
		local crop = (i % 4) + 1
		for k = 0, 6 do
			local c = g * CF(-4.5 + k * 1.5, 0.9, 0)
			if crop == 1 then -- cabbages
				CY(m, 0.6, 0.9, c * CF(0, 0.3, 0), vary(RGB(170, 214, 120), rng), MAT.Smooth)
				CY(m, 0.35, 1.25, c * CF(0, 0.18, 0) * ANG(0, rng:NextNumber(0, pi), 0), vary(PAL.leafMid, rng), MAT.Smooth)
			elseif crop == 2 then -- carrot tops: two crossed leaf blades
				for b = 0, 1 do
					WG(m, V3(0.08, 0.9, 0.5), c * ANG(0, b * pi / 2 + rng:NextNumber(-0.3, 0.3), 0) * CF(0, 0.45, 0.25) * ANG(0, pi, 0), vary(PAL.leafDeep, rng), MAT.Smooth)
				end
				CY(m, 0.18, 0.32, c * CF(0, 0.06, 0), RGB(240, 130, 50), MAT.Smooth)
			elseif crop == 3 then -- lettuce
				CY(m, 0.45, 0.85, c * CF(0, 0.22, 0), vary(PAL.leafLight, rng), MAT.Smooth)
			else -- pumpkins with leaves between
				if k % 2 == 0 then
					CY(m, 0.75, 1.15, c * CF(0, 0.38, 0), vary(RGB(236, 132, 52), rng), MAT.Smooth)
					CY(m, 0.3, 0.14, c * CF(0, 0.9, 0), RGB(120, 140, 70), MAT.Smooth)
				else
					CY(m, 0.2, 1.1, c * CF(0, 0.1, 0) * ANG(0, rng:NextNumber(0, pi), 0), vary(PAL.leafMid, rng), MAT.Smooth)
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
	produceTop(m, wb * CF(0, 1.72, 0), 1.7, 2.4, "carrots", rng)
	local wc = G(-7.4, 4.0)
	CY(m, 1.2, 1.0, wc * CF(0, 0.6, 0), RGB(150, 186, 170), MAT.Metal)
	ROD(m, wc * V3(0.4, 0.5, 0), wc * V3(1.3, 1.3, 0), 0.18, RGB(150, 186, 170), MAT.Metal)
	ROD(m, wc * V3(-0.3, 1.3, 0), wc * V3(0.3, 1.3, 0), 0.12, RGB(150, 186, 170), MAT.Metal)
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
	railFenceParts(m, pts, rng)
end

function Structures.windmill(m, cf: CFrame, rng: Random, depth: number, G)
	local wall = vary(PAL.cream, rng)
	CY(m, 1.2 + depth, 13.5, cf * CF(0, (1.2 - depth) / 2 - 1.2 + 0.3, 0), vary(PAL.stone, rng), MAT.Limestone, true)
	local tiers = { { 12, 7 }, { 10.6, 6.5 }, { 9.2, 6 } }
	local y = 0
	for _, t in tiers do
		CY(m, t[2], t[1], cf * CF(0, y + t[2] / 2, 0), vary(wall, rng, 0.01, 0.02, 0.02), MAT.Plaster, true)
		y += t[2]
		CY(m, 0.6, t[1] + 0.5, cf * CF(0, y, 0), vary(PAL.timber, rng), MAT.Wood)
	end
	local capY = y
	local roofCol = vary(PAL.roofSlate, rng)
	-- Stepped cap (stacked discs read as a soft dome without spheres).
	for i, d in { 10.2, 9.0, 7.4, 5.4, 3.0 } do
		CY(m, 1.1, d, cf * CF(0, capY + 0.55 + (i - 1) * 1.0, 0), vary(roofCol, rng, 0.005, 0.02, 0.03), MAT.Smooth, i == 1)
	end
	CY(m, 1.6, 0.35, cf * CF(0, capY + 6.0, 0), PAL.brass, MAT.Metal)
	local face = CFrame.lookAt((cf * CF(0, 0, -6)).Position, (cf * CF(0, 0, -7)).Position)
	door(m, face, 3.0, 5.6, pick(rng, PAINT_COLORS), rng)
	for k, wy in { 10.0, 16.5 } do
		local r = if k == 1 then 5.3 else 4.6
		for _, a in { 0.0, pi / 2, -pi / 2 } do
			local x, z = sin(a) * r, -cos(a) * r
			local wf = CFrame.lookAt((cf * CF(x, wy, z)).Position, (cf * CF(x * 2, wy, z * 2)).Position)
			window(m, wf, 1.5, 1.8, false, rng, PAL.cream)
		end
	end
	-- Sails (spin on the client): a tagged sub-Model inside the windmill.
	local hubPos = cf * V3(0, capY + 2.2, -5.6)
	local hubCF = CFrame.lookAt(hubPos, hubPos + cf.LookVector)
	local sails = Build.model("Sails", m)
	CY(sails, 2.4, 1.8, hubCF * ANG(pi / 2, 0, 0), vary(PAL.timberDark, rng), MAT.Wood)
	CY(sails, 0.6, 1.2, hubCF * CF(0, 0, -1.4) * ANG(pi / 2, 0, 0), PAL.brass, MAT.Metal)
	local cloth = RGB(246, 240, 226)
	for i = 0, 3 do
		local a = i * pi / 2 + rad(20)
		local arm = hubCF * ANG(0, 0, a)
		P(sails, V3(0.55, 15, 0.55), arm * CF(0, 7.5, -0.6), vary(PAL.timber, rng), MAT.Wood)
		P(sails, V3(3.4, 11.5, 0.12), arm * CF(1.9, 8.8, -0.75), vary(cloth, rng, 0.01, 0.02, 0.03), MAT.Fabric)
		for k = 0, 3 do
			P(sails, V3(3.7, 0.2, 0.2), arm * CF(1.85, 3.2 + k * 3.7, -0.85), vary(PAL.timber, rng), MAT.Wood)
		end
		P(sails, V3(0.2, 11.6, 0.2), arm * CF(3.7, 8.8, -0.85), vary(PAL.timber, rng), MAT.Wood)
	end
	sails.WorldPivot = hubCF
	sails:SetAttribute("SpinAxis", Vector3.zAxis)
	sails:SetAttribute("SpinSpeed", 18)
	sails:AddTag("FV_Spin")
	-- Tail pole down to a stone block.
	SLAB(m, cf * V3(0, capY + 1.6, 4.5), G(0, 12).Position + V3(0, 0.4, 0), 0.6, 0.6, nil, vary(PAL.timber, rng), MAT.Wood)
	P(m, V3(1.2, 0.9, 1.2), G(0, 12) * CF(0, 0.25, 0), vary(PAL.stone, rng), MAT.Limestone)
	for i = 0, 3 do
		local a = pi / 4 + i * pi / 2
		plant("Bushes", G(sin(a) * 8.6, -cos(a) * 8.6).Position, rng:NextNumber(3, 4), rng)
	end
	prop("Barrel", G(-4.4, -7.2), rng)
	prop("Crate", G(4.2, -7.4) * ANG(0, 0.3, 0), rng, "grain")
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
			P(m, V3(0.9, H - 2.6, 0.9), cf * CF(sx * (W / 2 - 0.1), 2.6 + (H - 2.6) / 2, sz * (D / 2 - 0.1)), vary(PAL.timber, rng), MAT.Wood)
		end
	end
	for _, sz in { -1, 1 } do
		P(m, V3(W, 0.55, 0.55), cf * CF(0, 2.6, sz * D / 2), vary(PAL.timber, rng), MAT.Wood)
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
	-- Wheel (tagged sub-Model).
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
	-- Axle from the wall.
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
	local wtr = SLAB(m, a3 + V3(0, 0.3, 0), b3 + V3(0, 0.3, 0), 1.4, 0.12, UP, PAL.waterLight, MAT.Glass)
	if wtr then
		wtr.Name = "Water"
		wtr.Transparency = 0.35
	end
	local fall = P(m, V3(0.15, 1.4, 1.2), CF(a3 + V3(0, -0.5, 0)) * cf.Rotation, RGB(196, 234, 240), MAT.Glass)
	fall.Name = "Water"
	fall.Transparency = 0.45
	local postBase = V3(fb.X, ground(fb.X, fb.Z) - 0.6, fb.Z)
	P(m, V3(0.6, topY + 0.5 - postBase.Y, 0.6), CF((postBase + V3(fb.X, topY + 0.5, fb.Z)) / 2) * cf.Rotation, wood, MAT.Wood, 2)
	-- Grain sacks and a crate at the front.
	for k = 1, 3 do
		local g = G(-W / 2 - 1.5 + k * 0.4, -D / 2 - 1.2 - k * 0.6)
		CY(m, 1.6, 1.4, g * CF(0, 0.8, 0), vary(RGB(226, 212, 176), rng), MAT.Fabric)
		CY(m, 0.4, 0.8, g * CF(0, 1.8, 0), vary(RGB(226, 212, 176), rng), MAT.Fabric)
	end
	prop("Crate", G(W / 2 + 1.9, -D / 2 + 1), rng, "grain")
end

-- Footprint radius, half-extents (for grounding) and builder for each kind.
local KINDS = {
	cottage = { radius = 16, hx = 10.5, hz = 8, build = Structures.cottage, plinth = true, name = "Cottage" },
	shed = { radius = 8, hx = 5, hz = 4, build = Structures.shed, plinth = true, name = "Shed" },
	greenhouse = { radius = 11, hx = 7.5, hz = 5, build = Structures.greenhouse, plinth = true, name = "Greenhouse" },
	well = { radius = 6.5, hx = 3.2, hz = 3.2, build = Structures.well, plinth = true, name = "Well" },
	beehives = { radius = 11, hx = 6, hz = 6, build = Structures.beehives, plinth = false, name = "BeehiveGarden" },
	haybarn = { radius = 14, hx = 8, hz = 5.5, build = Structures.haybarn, plinth = false, name = "HayBarn" },
	orchard = { radius = 19, hx = 15, hz = 17, build = Structures.orchard, plinth = false, name = "Orchard" },
	vegetables = { radius = 13, hx = 9, hz = 10, build = Structures.vegetables, plinth = false, name = "VegetableGarden" },
	windmill = { radius = 16, hx = 7, hz = 7, build = Structures.windmill, plinth = true, name = "Windmill" },
}

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------
function Village.build(parent: Instance?): Folder
	local root = Build.folder("Village", nil)
	resolveTerrain()
	root:SetAttribute("UsesTerrainHeights", terrainModule ~= nil)
	table.clear(occ)
	table.clear(lamps)
	table.clear(bridgeZones)
	table.clear(mounds)
	-- Keep the spawn pad clear.
	local spawnPos = WL.SPAWN_CFRAME.Position
	occAdd(spawnPos.X, spawnPos.Z, 12)

	F.buildings = Build.folder("Buildings", root)
	F.bridges = Build.folder("Bridges", root)
	F.gates = Build.folder("Gates", root)
	F.signs = Build.folder("Signposts", root)
	F.props = Build.folder("Props", root)
	F.fences = Build.folder("Fences", root)
	F.edging = Build.folder("PathEdging", root)
	F.footpaths = Build.folder("Footpaths", root)
	F.lamps = Build.folder("Lamps", root)
	F.plants = Build.folder("Plants", root)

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

	-- 1. Obstacles from Nature (tree trunks, rocks) so buildings avoid them.
	local trunks: { { number } } = {}
	local nature = siblingModule("Nature")
	if nature and type(nature.OBSTACLES) == "table" then
		for _, o in nature.OBSTACLES do
			if type(o) == "table" and type(o[1]) == "number" then
				table.insert(trunks, { o[1], o[2], (o[3] or 2) + 5 })
			end
		end
	end
	local natureFolder = (parent or Workspace):FindFirstChild("Nature")
	if natureFolder then
		for _, d in natureFolder:GetDescendants() do
			if d:IsA("Model") and (d:GetAttribute("AssetCategory") == "Trees" or d:GetAttribute("AssetCategory") == "Rocks") then
				local ok, cfb, size = pcall(function()
					return d:GetBoundingBox()
				end)
				if ok and cfb and size then
					local r = math.clamp(max(size.X, size.Z) * 0.3, 2, 14)
					table.insert(trunks, { cfb.Position.X, cfb.Position.Z, r })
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
		local span = ceil((r + 14) / 32)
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
			footbridge(b, i, rng)
		end
	end

	-- 3. Plot gates.
	do
		local rng = Random.new(SEED + 2)
		for _, plot in WL.PLOTS do
			plotGate(plot, pathByPlot[plot.id], rng)
			Build.throttle(4)
		end
	end

	-- 4. Junction signposts and lamps.
	do
		local rng = Random.new(SEED + 3)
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
				else
					table.insert(arrows, 1, { dir = -E, text = "Market" })
				end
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
								signpost(gp(x, z), arrows, rng)
								placedSign = true
							elseif not placedLamp then
								local ok = true
								for _, l in lamps do
									if (V2(l.pos.X, l.pos.Z) - V2(x, z)).Magnitude < 18 then
										ok = false
										break
									end
								end
								if ok and lamp("Double", gp(x, z), V3(e.X - x, 0, e.Y - z), rng, i, line.len) then
									occAdd(x, z, 1.4)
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
		local SPACING = 70
		local function lampOK(x: number, z: number): boolean
			if not clearAt(x, z, 1.2, 0.4) or not occFree(x, z, 1.4) then
				return false
			end
			for _, l in lamps do
				local dx, dz = l.pos.X - x, l.pos.Z - z
				if dx * dx + dz * dz < 36 * 36 then
					return false
				end
			end
			return true
		end
		if Assets.has("Lamps") then
			for _, line in lines do
				local side = if line.index % 2 == 0 then 1 else -1
				local s = if line.ring then 10 else 30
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
							if lamp("Post", gp(x, z), -n, rng, line.index, ss) then
								occAdd(x, z, 1.4)
								placed = true
							end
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
	end

	-- 6. Rail fences on bends (outer side) and a few straight stretches.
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
					local bend = abs(turn) > rad(22)
					local straight = not bend and rng:NextNumber() < 0.06 and s - last > 90
					if (bend and s - last > 60 and rng:NextNumber() < 0.6) or straight then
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
						railFence(F.fences, "RailFence", pts, rng)
						last = s
						s += half
					end
					s += 8
					Build.throttle(10)
				end
			end
		end
	end

	-- 7. Filler buildings between the market and the plots, each facing a path.
	do
		local rng = Random.new(SEED + 7)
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
				if not WL.inPlotKeepOut(p.X, p.Y, 1) and WL.distanceToCreek(p.X, p.Y, 40) > WL.CREEK_BANK + 1 and WL.distanceToPath(p.X, p.Y, 40) > -0.5 and WL.distanceToMarket(p.X, p.Y) > 1 then
					local st = CY(F.footpaths, 0.25, rng:NextNumber(1.7, 2.3), CF(p.X, ground(p.X, p.Y) + 0.05, p.Y), vary(PAL.stoneWarm, rng, 0.02, 0.04, 0.05), MAT.Limestone)
					st.Name = "SteppingStone"
					if rng:NextNumber() < 0.2 then
						local q = p + nrm * (if wob > 0 then 2.0 else -2.0)
						if WL.distanceToPath(q.X, q.Y, 40) > 1 and WL.distanceToPlot(q.X, q.Y) > 2 and WL.distanceToCreek(q.X, q.Y, 40) > WL.CREEK_BANK + 1 then
							plant("Flowers", gp(q.X, q.Y), 1.5, rng)
						end
					end
				end
				t += 3.1
				k += 1
			end
		end

		local plan = {
			"windmill", "cottage", "orchard", "cottage", "vegetables", "greenhouse",
			"haybarn", "beehives", "well", "shed", "cottage",
		}
		-- Candidate grid in the band between the market and the plots.
		local candidates = {}
		local STEP = 10
		local lim = 430
		for x = -lim, lim, STEP do
			for z = -lim, lim, STEP do
				local jx = x + rng:NextNumber(-3, 3)
				local jz = z + rng:NextNumber(-3, 3)
				local r = sqrt(jx * jx + jz * jz)
				if r < lim and WL.distanceToMarket(jx, jz) > 18 then
					local dPlot = WL.distanceToPlot(jx, jz)
					if dPlot > 18 then
						local dPath = WL.distanceToPath(jx, jz, 160)
						if dPath > 12 and dPath < 80 then
							local dCreek = WL.distanceToCreek(jx, jz, 120)
							if dCreek > 18 then
								table.insert(candidates, { x = jx, z = jz, dPlot = dPlot, dPath = dPath, dCreek = dCreek, r = r, jitter = rng:NextNumber(0, 18) })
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
			if c.dPlot < rad0 + 12 or c.dPath < rad0 + 6 or c.dCreek < rad0 + 10 then
				return false
			end
			if WL.distanceToMarket(c.x, c.z) < rad0 + 10 then
				return false
			end
			if nearBridge(c.x, c.z, rad0 + 12) then
				return false
			end
			if nearTrunk(c.x, c.z, rad0) then
				return false
			end
			if not occFree(c.x, c.z, rad0 + 10) then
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

		local function placeStructure(kindName: string, c): Model?
			local kind = KINDS[kindName]
			local np = nearestPathPoint(c.x, c.z)
			if not np then
				return nil
			end
			local face = V3(np.X - c.x, 0, np.Y - c.z)
			face = if face.Magnitude > 1e-3 then face.Unit else V3(0, 0, -1)
			local flat = CFrame.lookAt(V3(c.x, 0, c.z), V3(c.x, 0, c.z) + face)
			-- Ground the footprint: floor at the highest sample, foundation down to the lowest.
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
			local template = buildingTemplate(kindName)
			local m: Model
			if template then
				-- Imported building: same spot and facing, base just below the
				-- lowest ground under the footprint so no corner floats.
				m = spawnAsset(template, CF(c.x, gmin - 0.1, c.z) * flat.Rotation, F.buildings, kind.name, max(kind.hx, kind.hz) * 2)
				m:SetAttribute("FV_Building", true)
				if kindName == "windmill" then
					tagSpin(m, "Blades", 18)
				end
			else
				m = object(kind.name, F.buildings, cf, function(m)
					kind.build(m, cf, Random.new(SEED + 1000 + placed * 37), depth, makeG(cf))
				end)
			end
			occAdd(c.x, c.z, kind.radius)
			placed += 1
			table.insert(placedList, { x = c.x, z = c.z, kind = kindName })
			-- Stepping-stone footpath from the front to the path edge.
			local frontPt = cf * V3(0, 0, -(kind.hz + 2.5))
			local dir2 = V2(np.X - frontPt.X, np.Y - frontPt.Z)
			if dir2.Magnitude > 1 then
				local target = np - dir2.Unit * (WL.PATH_WIDTH / 2 - 0.5)
				footpath(frontPt, target)
			end
			return m
		end

		for _, kindName in plan do
			local kind = KINDS[kindName]
			local best, bestScore = nil, math.huge
			for _, c in candidates do
				if siteOK(c, kind) then
					local score = (c.dPath - kind.radius) * 0.6 + c.jitter
					for _, p in placedList do
						local dd = sqrt((p.x - c.x) ^ 2 + (p.z - c.z) ^ 2)
						if dd < 110 then
							score += (110 - dd) * 0.35
						end
						if p.kind == kindName and dd < 260 then
							score += (260 - dd) * 0.3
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
					-- A gentle grassy rise under the windmill (3 studs high).
					local terrain = Workspace:FindFirstChildOfClass("Terrain")
					local gy = ground(best.x, best.z)
					local mound = { x = best.x, z = best.z, r = 41, cy = gy - 38 }
					if terrain then
						pcall(function()
							terrain:FillBall(V3(mound.x, mound.cy, mound.z), mound.r, Enum.Material.Grass)
						end)
					end
					table.insert(mounds, mound)
				end
				placeStructure(kindName, best)
			end
			Build.throttle(2)
		end

		-- Water mill on the creek bank (wheel at the water's edge).
		do
			local kind = { radius = 12, hx = 7.5, hz = 6 }
			local cl = makeLine(WL.CREEK, WL.CREEK_WIDTH, false, nil, -1)
			local wheelDist = WL.CREEK_WIDTH / 2 + 2.0
			local houseDist = WL.CREEK_WIDTH / 2 + WL.CREEK_BANK + 1.5 + 5
			local best, bestScore = nil, math.huge
			local s = 40
			while s < cl.len - 40 do
				local c = lineAt(cl, s)
				local d = lineDir(cl, s, 6)
				for _, side in { -1, 1 } do
					local n = leftOf(d) * side
					local hx, hz = c.X + n.X * houseDist, c.Y + n.Z * houseDist
					local r = sqrt(hx * hx + hz * hz)
					if r < 430 and WL.distanceToMarket(hx, hz) > 30 then
						local dPlot = WL.distanceToPlot(hx, hz)
						local dPath = WL.distanceToPath(hx, hz, 160)
						if dPlot > 26 and dPath > 20 and dPath < 80 and not nearBridge(hx, hz, 30) and not nearTrunk(hx, hz, 10) and occFree(hx, hz, 24) then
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
								local score = dPath + r * 0.05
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
				local template = buildingTemplate("watermill")
				local mill: Model
				if template then
					-- The imported mill has its wheel on its +X side: turn that
					-- side to the creek and slide the mill so the wheel hangs
					-- over the water's edge; its front then runs along the bank.
					local wheelX = 6.75
					local wheelPart = template:FindFirstChild("Wheel", true)
					if wheelPart and wheelPart:IsA("BasePart") then
						local tcf = if template:IsA("Model") then (template :: Model):GetBoundingBox() else (template :: BasePart).CFrame
						wheelX = tcf:PointToObjectSpace(wheelPart.CFrame.Position).X
					end
					local creekPt = V3(best.x, 0, best.z) - best.n * houseDist
					local centre = creekPt + best.n * (wheelDist + wheelX)
					local look = V3(best.n.Z, 0, -best.n.X)
					local low = math.huge
					for _, lx in { -8, -3, 2 } do
						for _, lz in { -6, 0, 6 } do
							local p = centre + (-best.n) * -lx + look * lz
							low = min(low, ground(p.X, p.Z))
						end
					end
					local baseCF = CFrame.lookAt(V3(centre.X, low - 0.1, centre.Z), V3(centre.X, low - 0.1, centre.Z) + look)
					mill = spawnAsset(template, baseCF, F.buildings, "WaterMill", 20)
					mill:SetAttribute("FV_Building", true)
					tagSpin(mill, "Wheel", -24)
				else
					mill = object("WaterMill", F.buildings, cf, function(m)
						Structures.watermill(m, cf, Random.new(SEED + 900), floorY - gmin + 0.8, makeG(cf), extra)
					end)
				end
				-- On the creek bank: the ground snap would see the channel bed.
				mill:SetAttribute("FV_NoSnap", true)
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

	-- 8. Prop vignettes and benches along the paths (each prop its own object).
	do
		local rng = Random.new(SEED + 8)
		local kinds = { "barrels", "crates", "hay", "cart", "churns", "pots", "planter", "bench", "bench", "trough" }
		for _, line in lines do
			local s = if line.ring then 20 else 24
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
					local function G(lx: number, lz: number): CFrame
						local p = g * V3(lx, 0, lz)
						return CF(p.X, ground(p.X, p.Z), p.Z) * g.Rotation
					end
					if kind == "barrels" then
						prop("Barrel", G(-1.2, 0), rng)
						prop("Barrel", G(1.1, 0.4), rng)
						prop("Crate", G(0, 2.2) * ANG(0, rng:NextNumber(-0.3, 0.3), 0), rng)
					elseif kind == "crates" then
						prop("Crate", G(-1.5, 0) * ANG(0, 0.15, 0), rng)
						prop("Crate", G(1.6, 0.3) * ANG(0, -0.2, 0), rng)
					elseif kind == "hay" then
						prop("HayBale", G(-1.6, 0) * ANG(0, pi / 2, 0), rng)
						prop("HayBale", G(1.6, 0) * ANG(0, pi / 2, 0), rng)
					elseif kind == "cart" then
						prop("Cart", g * ANG(0, pi / 2 + rng:NextNumber(-0.3, 0.3), 0), rng)
					elseif kind == "churns" then
						for k = 0, 2 do
							prop("MilkChurn", G(-1.4 + k * 1.4, rng:NextNumber(-0.3, 0.3)), rng)
						end
					elseif kind == "pots" then
						for k = 0, 2 do
							flowerPot(G(-1.6 + k * 1.6, (k % 2) * 0.7), rng)
						end
					elseif kind == "planter" then
						planter(g, rng)
					elseif kind == "bench" then
						-- Benches face the view (back to the path).
						prop("Bench", CFrame.lookAt(base, base - toPath), rng)
						plant("Flowers", (g * CF(3.4, 0, 0.4)).Position, 1.6, rng)
						plant("Bushes", (g * CF(-3.6, 0, 0.8)).Position, 3.2, rng)
					else
						prop("Trough", g, rng)
					end
					occAdd(x, z, rads)
				end
				s += rng:NextNumber(40, 62) / DENSITY
				Build.throttle(6)
			end
		end
	end

	-- 9. Bushes, flowers and the odd rock along the path edges (assets).
	do
		local rng = Random.new(SEED + 9)
		if Assets.has("Bushes") or Assets.has("Flowers") or Assets.has("Rocks") then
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
						local r = if roll < 0.35 then 2.0 elseif roll < 0.9 then 1.2 else 1.8
						if clearAt(x, z, r, 0.6) and occFree(x, z, r) then
							local p = gp(x, z)
							if roll < 0.35 then
								plant("Bushes", p, rng:NextNumber(3, 4.5), rng)
							elseif roll < 0.9 then
								plant("Flowers", p, rng:NextNumber(1.4, 2.0), rng)
							else
								plant("Rocks", p, rng:NextNumber(1.6, 2.8), rng, nil, 0.3)
							end
							occAdd(x, z, r)
						end
						s += rng:NextNumber(18, 30) / DENSITY
						Build.throttle(20)
					end
				end
			end
		end
	end

	-- 10. Edge stones (irregular, partly sunk, never a continuous kerb).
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
						if dp > -1.0 and not WL.inPlotKeepOut(x, z, 0.8) and WL.distanceToMarket(x, z) > -7.5
							and WL.distanceToCreek(x, z, 40) > WL.CREEK_BANK + 0.5 and not nearBridge(x, z, 1) and occFree(x, z, 0.8) then
							edgeStone(F.edging, gp(x, z), rng)
							occAdd(x, z, 0.8)
						end
					end
					s += rng:NextNumber(6, 11)
					Build.throttle(30)
				end
			end
		end
	end

	root.Parent = parent or Workspace
	return root
end

return Village
