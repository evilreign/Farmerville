-- Pavilion.luau
-- Builds the central plaza of Farmerville: the octagonal market pavilion with
-- its eight shop stalls and shopkeeper NPCs, the tiered fountain, and the
-- paved plaza around it (radial flagstones, four walled gardens, avenues,
-- benches, lamp posts, a well, a notice board, entrances and a clock tower).
--
-- Usage (server):  require(script.Parent.Pavilion).build(workspace)
--
-- Everything is built inside the square |x| < WorldLayout.PLAZA_HALF,
-- |z| < WorldLayout.PLAZA_HALF around WorldLayout.PAVILION_CENTER (the origin).
-- Pavilion bays: bay 1 faces south (+Z, towards spawn) then clockwise seen from
-- above: 2 = SW, 3 = W, 4 = NW, 5 = N, 6 = NE, 7 = E, 8 = SE.
-- Each shop's stall sits in bay `shop.stall`, its NPC stands behind the counter
-- facing outwards (towards visitors arriving from that side).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Build = require(Shared.Util.Build)
local WorldLayout = require(Shared.Config.WorldLayout)
local Shops = require(Shared.Config.Shops)

local Pavilion = {}

-------------------------------------------------------------------------------
-- Constants and palette
-------------------------------------------------------------------------------

local PI = math.pi
local T8 = math.tan(PI / 8)
local C8 = math.cos(PI / 8)

local M = Enum.Material

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

local COL = {
	oak = rgb(139, 104, 72),
	oakLight = rgb(168, 130, 92),
	timber = rgb(86, 62, 44),
	cream = rgb(236, 226, 204),
	plaster = rgb(230, 218, 192),
	stone = rgb(150, 144, 132),
	granite = rgb(120, 116, 110),
	lime = rgb(212, 202, 180),
	sand = rgb(196, 180, 152),
	marble = rgb(226, 220, 208),
	slate = rgb(74, 80, 88),
	iron = rgb(46, 46, 50),
	gold = rgb(212, 168, 78),
	copper = rgb(92, 150, 128),
	leafDeep = rgb(62, 102, 46),
	leafLight = rgb(124, 162, 72),
	hedge = rgb(56, 92, 42),
	cobble = rgb(132, 124, 112),
	lamp = rgb(255, 196, 128),
	bulb = rgb(255, 214, 156),
	water = rgb(64, 124, 146),
	waterLight = rgb(150, 200, 214),
	soil = rgb(78, 58, 42),
	terracotta = rgb(186, 98, 62),
	bark = rgb(96, 74, 56),
	straw = rgb(218, 186, 112),
	burlap = rgb(176, 148, 104),
	chalk = rgb(44, 54, 48),
	barnRed = rgb(142, 52, 40),
	glass = rgb(196, 214, 206),
	glassWarm = rgb(255, 226, 170),
	dark = rgb(40, 30, 24),
}

local FLOWER_COLORS = {
	rgb(214, 86, 110), -- rose
	rgb(238, 196, 84), -- marigold
	rgb(150, 110, 196), -- lavender
	rgb(240, 236, 224), -- white
	rgb(232, 140, 90), -- apricot
	rgb(110, 140, 214), -- cornflower
	rgb(236, 160, 190), -- pink
}

local SIGN_FONT = Enum.Font.Merriweather
local CHALK_FONT = Enum.Font.IndieFlower
local SIGN_TEXT = rgb(244, 234, 210)
local SIGN_STROKE = rgb(38, 26, 18)

local LAMP_RANGE = 18

-------------------------------------------------------------------------------
-- Build helpers (all parts go to `current` unless a Parent is given)
-------------------------------------------------------------------------------

local rng = Random.new(20261220)
local current: Instance = workspace
local lightCount = 0

local function vary(c: Color3, h: number?, s: number?, v: number?): Color3
	return Build.vary(c, rng, h, s, v)
end

local function jit(deg: number): number
	return math.rad(rng:NextNumber(-deg, deg))
end

local function pick<T>(list: { T }): T
	return list[rng:NextInteger(1, #list)]
end

local function withParent(props: { [string]: any })
	Build.throttle(250)
	if props.Parent == nil then
		props.Parent = current
	end
	return props
end

local function part(props: { [string]: any }): Part
	return Build.part(withParent(props))
end

local function wedge(props: { [string]: any }): WedgePart
	return Build.wedge(withParent(props))
end

local function ball(props: { [string]: any }): Part
	return Build.ball(withParent(props))
end

local function cyl(props: { [string]: any }): Part
	return Build.cylinder(withParent(props))
end

local function cylBetween(a: Vector3, b: Vector3, d: number, props: { [string]: any }): Part
	return Build.cylinderBetween(a, b, d, withParent(props))
end

local function beam(a: Vector3, b: Vector3, props: { [string]: any }, up: Vector3?): Part
	return Build.beam(a, b, withParent(props), up)
end

local function group(name: string, parent: Instance?): Model
	return Build.model(name, parent or current)
end

-- Runs fn with `current` set to the given container.
local function into(container: Instance, fn: () -> ())
	local prev = current
	current = container
	fn()
	current = prev
end

local function pointLight(p: BasePart, range: number?, brightness: number?, color: Color3?): Light
	lightCount += 1
	return Build.light(p, "Point", {
		Range = range or LAMP_RANGE,
		Brightness = brightness or 1.2,
		Color = color or COL.lamp,
		Shadows = false,
	})
end

local function polar(angle: number, r: number, y: number): Vector3
	return Vector3.new(math.sin(angle) * r, y, math.cos(angle) * r)
end

-- Bay k (1..8): local +Z points out of the bay. Bay 1 = south (+Z), then
-- clockwise seen from above (bay 2 = SW, 3 = W ...).
local function bayAngle(k: number): number
	return -(k - 1) * PI / 4
end

local function bayCF(k: number): CFrame
	return CFrame.Angles(0, bayAngle(k), 0)
end

-- Angle of the octagon vertex between bay k and bay k + 1.
local function vertexAngle(k: number): number
	return bayAngle(k) - PI / 8
end

-- A SurfaceGui with a single text label on the given face of a part.
local function surfaceText(p: BasePart, face: Enum.NormalId, text: string, opts: { [string]: any }?)
	local o = opts or {}
	local gui = Instance.new("SurfaceGui")
	gui.Name = "Text_" .. face.Name
	gui.Face = face
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = o.ppu or 60
	gui.LightInfluence = o.lightInfluence or 0.8
	gui.Brightness = 1.2
	gui.ClipsDescendants = true
	local label = Instance.new("TextLabel")
	label.Name = "Label"
	label.BackgroundTransparency = 1
	label.Size = UDim2.fromScale(1, 1)
	label.Font = o.font or SIGN_FONT
	label.Text = text
	label.TextScaled = true
	label.TextWrapped = true
	label.TextColor3 = o.color or SIGN_TEXT
	label.TextStrokeColor3 = o.stroke or SIGN_STROKE
	label.TextStrokeTransparency = o.strokeT or 0.15
	label.TextXAlignment = Enum.TextXAlignment.Center
	label.TextYAlignment = Enum.TextYAlignment.Center
	local pad = Instance.new("UIPadding")
	pad.PaddingLeft = UDim.new(0.05, 0)
	pad.PaddingRight = UDim.new(0.05, 0)
	pad.PaddingTop = UDim.new(o.padY or 0.12, 0)
	pad.PaddingBottom = UDim.new(o.padY or 0.12, 0)
	pad.Parent = label
	local limit = Instance.new("UITextSizeConstraint")
	limit.MaxTextSize = o.maxSize or 100
	limit.Parent = label
	label.Parent = gui
	gui.Parent = p
	return gui
end

-------------------------------------------------------------------------------
-- Shared small props
-------------------------------------------------------------------------------

-- Flower cluster: a leafy mound with a few blooms. base = ground point.
local function flowerCluster(base: Vector3, color: Color3, size: number?)
	local s = size or 1
	ball({
		Diameter = 1.5 * s,
		CFrame = CFrame.new(base + Vector3.new(0, 0.35 * s, 0)),
		Material = M.LeafyGrass,
		Color = vary(COL.leafDeep, 0.02, 0.08, 0.1),
		decor = true,
	})
	for _ = 1, 2 do
		ball({
			Diameter = 0.7 * s,
			CFrame = CFrame.new(base + Vector3.new(rng:NextNumber(-0.45, 0.45) * s, (0.85 + rng:NextNumber(0, 0.25)) * s, rng:NextNumber(-0.45, 0.45) * s)),
			Material = M.SmoothPlastic,
			Color = vary(color, 0.015, 0.08, 0.08),
			decor = true,
		})
	end
end

-- Terracotta pot with a plant. base = CFrame on the surface.
local function pottedPlant(base: CFrame, scale: number, flowerColor: Color3?)
	local s = scale
	cyl({ Height = 0.9 * s, Diameter = 1.0 * s, CFrame = base * CFrame.new(0, 0.45 * s, 0), Material = M.Concrete, Color = vary(COL.terracotta), decor = true })
	cyl({ Height = 0.18 * s, Diameter = 1.15 * s, CFrame = base * CFrame.new(0, 0.86 * s, 0), Material = M.Concrete, Color = vary(COL.terracotta, 0.01, 0.05, 0.1), decor = true })
	for i = 1, 3 do
		local a = i * 2.1
		ball({
			Diameter = (0.75 + rng:NextNumber(0, 0.25)) * s,
			CFrame = base * CFrame.new(math.cos(a) * 0.22 * s, (1.2 + i * 0.12) * s, math.sin(a) * 0.22 * s),
			Material = M.LeafyGrass,
			Color = vary(COL.leafLight, 0.02, 0.08, 0.1),
			decor = true,
		})
	end
	if flowerColor then
		for i = 1, 2 do
			ball({
				Diameter = 0.36 * s,
				CFrame = base * CFrame.new((i - 1.5) * 0.5 * s, 1.75 * s, 0.25 * s),
				Material = M.SmoothPlastic,
				Color = vary(flowerColor, 0.01, 0.06, 0.06),
				decor = true,
			})
		end
	end
end

-- Wooden crate with a band and painted lid strip. cf = centre of crate.
local function crate(cf: CFrame, size: Vector3, paint: Color3?)
	part({ Size = size, CFrame = cf, Material = M.WoodPlanks, Color = vary(COL.oakLight, 0.01, 0.06, 0.08) })
	part({ Size = Vector3.new(size.X + 0.08, 0.22, size.Z + 0.08), CFrame = cf, Material = M.Wood, Color = vary(COL.timber), decor = true })
	if paint then
		part({
			Size = Vector3.new(size.X + 0.06, 0.16, size.Z + 0.06),
			CFrame = cf * CFrame.new(0, size.Y / 2 - 0.08, 0),
			Material = M.Wood,
			Color = vary(paint, 0.01, 0.05, 0.05),
			decor = true,
		})
	end
end

local function barrel(base: CFrame, scale: number?)
	local s = scale or 1
	cyl({ Height = 2.7 * s, Diameter = 2.0 * s, CFrame = base * CFrame.new(0, 1.35 * s, 0), Material = M.WoodPlanks, Color = vary(COL.oak) })
	cyl({ Height = 1.3 * s, Diameter = 2.16 * s, CFrame = base * CFrame.new(0, 1.35 * s, 0), Material = M.WoodPlanks, Color = vary(COL.oak), decor = true })
	for _, y in { 0.45, 2.25 } do
		cyl({ Height = 0.18 * s, Diameter = 2.1 * s, CFrame = base * CFrame.new(0, y * s, 0), Material = M.CorrodedMetal, Color = vary(COL.iron), decor = true })
	end
	cyl({ Height = 0.1, Diameter = 1.84 * s, CFrame = base * CFrame.new(0, 2.7 * s, 0), Material = M.Wood, Color = vary(COL.oakLight), decor = true })
end

-- Hanging lantern; top = CFrame where the chain ends. Returns the glowing part.
local function lantern(top: CFrame, scale: number?, withLight: boolean?): BasePart
	local s = scale or 1
	cyl({ Height = 0.35 * s, Diameter = 1.7 * s, CFrame = top * CFrame.new(0, -0.2 * s, 0), Material = M.Metal, Color = COL.iron, decor = true })
	cyl({ Height = 0.45 * s, Diameter = 0.9 * s, CFrame = top * CFrame.new(0, 0.1 * s, 0), Material = M.Metal, Color = COL.iron, decor = true })
	part({ Size = Vector3.new(1.3, 1.9, 1.3) * s, CFrame = top * CFrame.new(0, -1.35 * s, 0), Material = M.Glass, Color = COL.glassWarm, Transparency = 0.35, decor = true })
	for _, c in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
		part({ Size = Vector3.new(0.14, 2.0, 0.14) * s, CFrame = top * CFrame.new(c[1] * 0.66 * s, -1.35 * s, c[2] * 0.66 * s), Material = M.Metal, Color = COL.iron, decor = true })
	end
	cyl({ Height = 0.25 * s, Diameter = 1.5 * s, CFrame = top * CFrame.new(0, -2.4 * s, 0), Material = M.Metal, Color = COL.iron, decor = true })
	local flame = cyl({ Height = 0.6 * s, Diameter = 0.32 * s, CFrame = top * CFrame.new(0, -1.4 * s, 0), Material = M.Neon, Color = COL.bulb, decor = true })
	if withLight then
		pointLight(flame, LAMP_RANGE, 1.3)
	end
	return flame
end

-- String of festoon bulbs hanging between a and b with the given sag.
local function festoon(a: Vector3, b: Vector3, sag: number, bulbs: number)
	local segs = bulbs + 1
	local prev = a
	for i = 1, segs do
		local t = i / segs
		local p = a:Lerp(b, t) - Vector3.new(0, sag * 4 * t * (1 - t), 0)
		cylBetween(prev, p, 0.1, { Material = M.Rubber, Color = COL.dark, decor = true })
		if i < segs then
			ball({ Diameter = 0.5, CFrame = CFrame.new(p - Vector3.new(0, 0.32, 0)), Material = M.Neon, Color = vary(COL.bulb, 0.01, 0.05, 0.02), decor = true })
		end
		prev = p
	end
end

-------------------------------------------------------------------------------
-- Roofs: a regular n-sided pyramid roof made of overlapping tile courses
-------------------------------------------------------------------------------

type RoofOpts = {
	n: number,
	center: Vector3,
	angle0: number, -- facing angle of side 1 (0 = +Z)
	aOut: number, -- apothem of the eave
	aIn: number, -- apothem where the roof stops at the top
	yOut: number, -- height of the roof surface at the eave
	pitch: number, -- radians
	spacing: number, -- course spacing along the slope
	thick: number,
	color: Color3,
	material: Enum.Material,
	hipWidth: number,
	fascia: boolean?,
	hipEnds: boolean?,
}

-- Height of the roof surface at apothem a.
local function roofY(o: RoofOpts, a: number): number
	return o.yOut + (o.aOut - a) * math.tan(o.pitch)
end

local function polyRoof(o: RoofOpts)
	local n = o.n
	local tn = math.tan(PI / n)
	local cp, sp = math.cos(o.pitch), math.sin(o.pitch)
	local slopeLen = (o.aOut - o.aIn) / cp
	local rows = math.max(1, math.ceil(slopeLen / o.spacing))
	local spacing = slopeLen / rows
	local width = spacing * 1.3
	local lift = math.atan(o.thick / width)
	for k = 1, n do
		local ang = o.angle0 - (k - 1) * 2 * PI / n
		local frame = CFrame.new(o.center) * CFrame.Angles(0, ang, 0)
		local sideTone = vary(o.color, 0.008, 0.04, 0.05)
		for i = 0, rows - 1 do
			local s = (i + 0.5) * spacing
			local a = o.aOut - s * cp
			local y = o.yOut + s * sp
			local len = 2 * (a + width * 0.5 * cp) * tn + 0.1
			part({
				Name = "Tiles",
				Size = Vector3.new(len, o.thick, width),
				CFrame = frame * CFrame.new(0, y + cp * o.thick * 0.5, a + sp * o.thick * 0.5) * CFrame.Angles(o.pitch - lift, 0, 0),
				Material = o.material,
				Color = vary(sideTone, 0.006, 0.04, 0.06),
				CanCollide = false,
				CanQuery = false,
			})
		end
		if o.fascia then
			part({
				Name = "Fascia",
				Size = Vector3.new(2 * o.aOut * tn + 0.6, 0.9, 0.35),
				CFrame = frame * CFrame.new(0, o.yOut - 0.2, o.aOut + 0.2),
				Material = M.Wood,
				Color = vary(COL.timber),
				decor = true,
			})
		end
	end
	-- Copper hip caps over the joints between sides.
	local cosN = math.cos(PI / n)
	local yIn = roofY(o, o.aIn)
	for k = 1, n do
		local va = o.angle0 - (k - 1) * 2 * PI / n - PI / n
		local lift2 = o.thick + 0.25
		local pa = o.center + polar(va, o.aOut / cosN + 0.4, o.yOut + lift2 - 0.15)
		local pb = o.center + polar(va, o.aIn / cosN, yIn + lift2)
		beam(pa, pb, { Name = "Hip", Width = o.hipWidth, Thickness = 0.55, Material = M.Metal, Color = vary(COL.copper, 0.01, 0.05, 0.05), decor = true })
		if o.hipEnds then
			ball({ Diameter = o.hipWidth * 1.1, CFrame = CFrame.new(pa), Material = M.Metal, Color = COL.copper, decor = true })
		end
	end
end

-------------------------------------------------------------------------------
-- Pavilion geometry (heights in studs above the meadow, Y = 0)
-------------------------------------------------------------------------------

local PLAT_TOP = 3.0
local PLAT_APO = 60
local STEP1_APO = 65
local STEP2_APO = 62.5
local COL_APO = 53 -- outer column ring apothem
local COL_R = COL_APO / C8
local INNER_R = 36 -- inner column ring radius (vertex)
local INNER_APO = INNER_R * C8
local DRUM_APO = 33

local LOWER: RoofOpts = {
	n = 8,
	center = Vector3.zero,
	angle0 = 0,
	aOut = 65,
	aIn = 33.5,
	yOut = 23,
	pitch = math.rad(26),
	spacing = 1.95,
	thick = 0.4,
	color = COL.slate,
	material = M.Slate,
	hipWidth = 1.9,
	fascia = true,
	hipEnds = true,
}
local PLATE_TOP = roofY(LOWER, COL_APO) - 1.25 -- wall plate top (rafters sit on it)
local PLATE_Y = PLATE_TOP - 0.8
local DRUM_BASE = roofY(LOWER, INNER_APO) - 3.2
local UPPER: RoofOpts = {
	n = 8,
	center = Vector3.zero,
	angle0 = 0,
	aOut = 37.5,
	aIn = 10.5,
	yOut = 0, -- set below
	pitch = math.rad(26),
	spacing = 1.9,
	thick = 0.38,
	color = COL.slate,
	material = M.Slate,
	hipWidth = 1.6,
	fascia = true,
	hipEnds = true,
}
local DRUM_TOP = roofY(LOWER, DRUM_APO) + 10.6
-- Upper roof surface meets the top of the drum wall exactly (no light slot).
UPPER.yOut = DRUM_TOP - (UPPER.aOut - DRUM_APO) * math.tan(UPPER.pitch) - 0.15
local CUPOLA_BASE = roofY(UPPER, 10.5) + 0.2
local CUPOLA_APO = 9.2
local CUPOLA_TOP = CUPOLA_BASE + 7.6
local CAP: RoofOpts = {
	n = 8,
	center = Vector3.zero,
	angle0 = 0,
	aOut = 12.2,
	aIn = 1.2,
	yOut = CUPOLA_TOP + 0.9,
	pitch = math.rad(38),
	spacing = 1.7,
	thick = 0.32,
	color = COL.slate,
	material = M.Slate,
	hipWidth = 1.1,
	fascia = true,
	hipEnds = true,
}

-- Regular octagon slab from four overlapping rectangles (tops offset slightly
-- so overlapping faces never flicker).
local function octSlab(apothem: number, y0: number, y1: number, props: { [string]: any })
	local h = y1 - y0
	for i = 0, 3 do
		local p = table.clone(props)
		p.Size = Vector3.new(2 * apothem * T8 + 0.02, h, 2 * apothem)
		p.CFrame = CFrame.new(0, y0 + h / 2 + i * 0.012, 0) * CFrame.Angles(0, i * PI / 4, 0)
		p.Color = vary(props.Color, 0.004, 0.02, 0.025)
		part(p)
	end
end

local function buildPlatform(model: Model)
	local g = group("Platform", model)
	into(g, function()
		-- Steps (granite) and platform core.
		octSlab(STEP1_APO, -0.6, 1.0, { Material = M.Granite, Color = COL.granite })
		octSlab(STEP2_APO, -0.6, 2.0, { Material = M.Granite, Color = rgb(128, 124, 118) })
		octSlab(PLAT_APO, -0.6, PLAT_TOP - 0.05, { Material = M.Slate, Color = rgb(92, 90, 86) })
		-- Step nosings: lighter worn limestone edges.
		for k = 1, 8 do
			local f = bayCF(k)
			for _, s in { { STEP1_APO, 1.0 }, { STEP2_APO, 2.0 } } do
				local a, y = s[1], s[2]
				part({
					Size = Vector3.new(2 * a * T8 + 0.1, 0.18, 0.9),
					CFrame = f * CFrame.new(0, y + 0.06 + (k % 2) * 0.01, a - 0.45),
					Material = M.Limestone,
					Color = vary(COL.lime, 0.01, 0.04, 0.05),
					decor = true,
				})
			end
			-- Coping around the platform edge.
			part({
				Size = Vector3.new(2 * PLAT_APO * T8 + 0.05, 0.4, 2.4),
				CFrame = f * CFrame.new(0, PLAT_TOP - 0.05 + (k % 2) * 0.012, PLAT_APO - 1.2),
				Material = M.Limestone,
				Color = vary(COL.lime, 0.01, 0.04, 0.05),
			})
			-- Moss where the steps meet the ground, a few tufts per side.
			for _ = 1, 2 do
				local x = rng:NextNumber(-20, 20)
				ball({
					Diameter = rng:NextNumber(0.8, 1.4),
					CFrame = f * CFrame.new(x, 0.05, STEP1_APO + 0.1),
					Material = M.Grass,
					Color = vary(COL.leafDeep, 0.02, 0.1, 0.1),
					decor = true,
				})
			end
		end
		-- Marble centre (under the fountain).
		octSlab(17.2, PLAT_TOP - 0.3, PLAT_TOP + 0.03, { Material = M.Marble, Color = COL.marble })
		-- Radial flagstone floor, one sector per bay.
		local a0, a1 = 17.2, PLAT_APO - 2.4
		local rows = 9
		local depth = (a1 - a0) / rows
		local grout = 0.2
		for k = 1, 8 do
			local f = bayCF(k)
			for r = 0, rows - 1 do
				local am = a0 + (r + 0.5) * depth
				local len = 2 * am * T8
				local n = math.max(2, math.floor(len / 7.4 + 0.5))
				local w = len / n
				for i = 1, n do
					local x = -len / 2 + (i - 0.5) * w
					local base = rng:NextNumber() < 0.65 and COL.lime or COL.sand
					part({
						Size = Vector3.new(w - grout, 0.25, depth - grout),
						CFrame = f * CFrame.new(x, PLAT_TOP - 0.1 + (k % 2) * 0.015 + rng:NextNumber(0, 0.02), am) * CFrame.Angles(0, jit(0.6), 0),
						Material = base == COL.lime and M.Limestone or M.Sandstone,
						Color = vary(base, 0.01, 0.05, 0.07),
						decor = true,
					})
				end
			end
			-- Basalt inlay along the hip line between this bay and the next.
			local va = vertexAngle(k)
			beam(polar(va, a0 / C8, PLAT_TOP + 0.06), polar(va, a1 / C8, PLAT_TOP + 0.06), {
				Width = 1.1,
				Thickness = 0.2,
				Material = M.Basalt,
				Color = vary(rgb(70, 66, 62)),
				decor = true,
			})
		end
		-- Brass compass ring around the fountain surround.
		for i = 0, 15 do
			local a = i * PI / 8
			part({
				Size = Vector3.new(6.9, 0.16, 0.5),
				CFrame = CFrame.new(polar(a, 17.6, PLAT_TOP + 0.05)) * CFrame.Angles(0, a, 0),
				Material = M.Metal,
				Color = vary(COL.gold, 0.01, 0.05, 0.05),
				decor = true,
			})
		end
	end)
end

local function buildColumns(model: Model)
	local g = group("Frame", model)
	into(g, function()
		for k = 1, 8 do
			local va = vertexAngle(k)
			local rot = CFrame.Angles(0, va, 0)
			-- Outer column.
			local base = CFrame.new(polar(va, COL_R, PLAT_TOP)) * rot
			part({ Size = Vector3.new(5.2, 1.2, 5.2), CFrame = base * CFrame.new(0, 0.6, 0), Material = M.Granite, Color = vary(COL.granite) })
			part({ Size = Vector3.new(4.4, 1.0, 4.4), CFrame = base * CFrame.new(0, 1.7, 0), Material = M.Limestone, Color = vary(COL.lime) })
			cyl({ Height = 0.6, Diameter = 4.0, CFrame = base * CFrame.new(0, 2.5, 0), Material = M.Limestone, Color = vary(COL.lime), decor = true })
			local shaftH = PLATE_Y - 0.8 - 1.2 - (PLAT_TOP + 2.8)
			part({ Size = Vector3.new(3, shaftH, 3), CFrame = base * CFrame.new(0, 2.8 + shaftH / 2, 0) * CFrame.Angles(0, jit(1), 0), Material = M.Wood, Color = vary(COL.timber) })
			for _, y in { 4.0, 2.8 + shaftH - 1.2 } do
				part({ Size = Vector3.new(3.25, 0.35, 3.25), CFrame = base * CFrame.new(0, y, 0), Material = M.CorrodedMetal, Color = vary(COL.iron), decor = true })
			end
			local capY = PLATE_Y - 0.8 - PLAT_TOP
			part({ Size = Vector3.new(3.9, 0.7, 3.9), CFrame = base * CFrame.new(0, capY - 0.95, 0), Material = M.Wood, Color = vary(COL.oak) })
			part({ Size = Vector3.new(3.3, 0.5, 4.6), CFrame = base * CFrame.new(0, capY - 0.35, 0), Material = M.Wood, Color = vary(COL.oak) })
			-- Knee braces along the ring (both directions) and out under the eave.
			local colTop = polar(va, COL_R, PLATE_Y - 4.2)
			for _, dir in { -1, 1 } do
				local along = va + dir * (PI / 2 + PI / 8)
				local tip = polar(va, COL_R, PLATE_Y - 0.6) + Vector3.new(math.sin(along), 0, math.cos(along)) * 4.2
				beam(colTop, tip, { Width = 0.9, Thickness = 0.9, Material = M.Wood, Color = vary(COL.oak), decor = true })
			end
			beam(colTop, polar(va, COL_R + 4.6, roofY(LOWER, (COL_R + 4.6) * C8) - 1.3), { Width = 0.9, Thickness = 0.9, Material = M.Wood, Color = vary(COL.oak), decor = true })

			-- Inner column.
			local ib = CFrame.new(polar(va, INNER_R, PLAT_TOP)) * rot
			part({ Size = Vector3.new(4.2, 1.0, 4.2), CFrame = ib * CFrame.new(0, 0.5, 0), Material = M.Granite, Color = vary(COL.granite) })
			cyl({ Height = 0.6, Diameter = 3.4, CFrame = ib * CFrame.new(0, 1.3, 0), Material = M.Limestone, Color = vary(COL.lime), decor = true })
			local ih = DRUM_BASE - 1.5 - 0.7 - (PLAT_TOP + 1.6)
			part({ Size = Vector3.new(2.5, ih, 2.5), CFrame = ib * CFrame.new(0, 1.6 + ih / 2, 0) * CFrame.Angles(0, jit(1), 0), Material = M.Wood, Color = vary(COL.timber) })
			part({ Size = Vector3.new(3.2, 0.7, 3.2), CFrame = ib * CFrame.new(0, 1.6 + ih + 0.35, 0), Material = M.Wood, Color = vary(COL.oak) })
			part({ Size = Vector3.new(2.8, 0.35, 2.8), CFrame = ib * CFrame.new(0, 3.2, 0), Material = M.CorrodedMetal, Color = vary(COL.iron), decor = true })

			-- Radial tie beam from outer to inner column.
			beam(polar(va, COL_R, PLATE_Y - 1.6), polar(va, INNER_R, PLATE_Y - 1.6), { Width = 1.4, Thickness = 1.7, Material = M.Wood, Color = vary(COL.timber), decor = true })
		end
		for k = 1, 8 do
			local f = bayCF(k)
			-- Wall plate on the outer columns.
			part({ Size = Vector3.new(2 * COL_APO * T8 + 2.2, 1.6, 1.9), CFrame = f * CFrame.new(0, PLATE_Y, COL_APO), Material = M.Wood, Color = vary(COL.timber) })
			-- Carved frieze board under the plate.
			part({ Size = Vector3.new(2 * COL_APO * T8 - 3, 0.6, 0.3), CFrame = f * CFrame.new(0, PLATE_Y - 1.1, COL_APO + 0.8), Material = M.Wood, Color = vary(COL.oak), decor = true })
			-- Inner ring beam carrying the drum.
			part({ Size = Vector3.new(2 * INNER_APO * T8 + 2, 1.5, 1.6), CFrame = f * CFrame.new(0, DRUM_BASE - 0.75, INNER_APO), Material = M.Wood, Color = vary(COL.timber) })
		end
	end)
end

local function buildRoof(model: Model)
	local g = group("Roof", model)
	into(g, function()
		polyRoof(LOWER)
		polyRoof(UPPER)
		polyRoof(CAP)

		-- Exposed rafters under the lower roof: three per bay plus the hips.
		for k = 1, 8 do
			local f = bayCF(k)
			for _, x in { -0.5, 0, 0.5 } do
				local lat = x * LOWER.aIn * T8 * 1.6
				local a0, a1 = LOWER.aIn + 0.5, LOWER.aOut + 0.6
				beam(
					(f * CFrame.new(lat, roofY(LOWER, a0) - 0.6, a0)).Position,
					(f * CFrame.new(lat, roofY(LOWER, a1) - 0.6, a1)).Position,
					{ Width = 0.8, Thickness = 1.1, Material = M.Wood, Color = vary(COL.timber), decor = true }
				)
			end
			local va = vertexAngle(k)
			beam(polar(va, LOWER.aIn / C8, roofY(LOWER, LOWER.aIn) - 0.7), polar(va, (LOWER.aOut + 0.4) / C8, roofY(LOWER, LOWER.aOut + 0.4) - 0.7), {
				Width = 1.0,
				Thickness = 1.3,
				Material = M.Wood,
				Color = vary(COL.timber),
				decor = true,
			})
			-- Purlins running round the lower roof.
			for _, a in { 44, 58 } do
				part({
					Size = Vector3.new(2 * a * T8, 0.8, 0.8),
					CFrame = f * CFrame.new(0, roofY(LOWER, a) - 1.55, a),
					Material = M.Wood,
					Color = vary(COL.oak),
					decor = true,
				})
			end
			-- Rafter tails under the eave.
			for i = -3, 3 do
				local lat = i * 2 * LOWER.aOut * T8 / 7.6
				part({
					Size = Vector3.new(0.6, 0.7, 1.6),
					CFrame = f * CFrame.new(lat, LOWER.yOut - 0.65, LOWER.aOut - 0.5) * CFrame.Angles(LOWER.pitch, 0, 0),
					Material = M.Wood,
					Color = vary(COL.timber),
					decor = true,
				})
			end
			-- Copper flashing where the lower roof meets the drum.
			part({
				Size = Vector3.new(2 * (DRUM_APO + 0.6) * T8 + 0.4, 0.15, 1.6),
				CFrame = f * CFrame.new(0, roofY(LOWER, DRUM_APO + 0.6) + 0.6, DRUM_APO + 0.6) * CFrame.Angles(math.rad(10), 0, 0),
				Material = M.Metal,
				Color = vary(COL.copper),
				decor = true,
			})
		end

		-- Clerestory drum between the two roofs.
		local yLow = DRUM_BASE
		local yWin0 = roofY(LOWER, DRUM_APO) + 1.4
		local yWin1 = DRUM_TOP - 2.6
		for k = 1, 8 do
			local f = bayCF(k)
			local side = 2 * DRUM_APO * T8
			part({ Size = Vector3.new(side + 0.3, yWin0 - yLow, 0.8), CFrame = f * CFrame.new(0, (yLow + yWin0) / 2, DRUM_APO), Material = M.Plaster, Color = vary(COL.plaster) })
			part({ Size = Vector3.new(side + 0.4, 0.45, 1.3), CFrame = f * CFrame.new(0, yWin0, DRUM_APO + 0.1), Material = M.Wood, Color = vary(COL.oak), decor = true })
			part({ Size = Vector3.new(side + 0.3, yWin1 - yWin0, 0.2), CFrame = f * CFrame.new(0, (yWin0 + yWin1) / 2, DRUM_APO), Material = M.Glass, Color = COL.glass, Transparency = 0.45, Reflectance = 0.08, decor = true })
			for i = -2, 2 do
				local x = i * side / 6
				if i == -2 or i == 2 then
					x = math.sign(i) * side / 2
				end
				part({ Size = Vector3.new(0.7, yWin1 - yWin0, 0.9), CFrame = f * CFrame.new(x, (yWin0 + yWin1) / 2, DRUM_APO), Material = M.Wood, Color = vary(COL.timber), decor = true })
			end
			part({ Size = Vector3.new(side, 0.25, 0.5), CFrame = f * CFrame.new(0, yWin0 + (yWin1 - yWin0) * 0.62, DRUM_APO), Material = M.Wood, Color = vary(COL.timber), decor = true })
			part({ Size = Vector3.new(side + 0.4, 0.7, 1.1), CFrame = f * CFrame.new(0, yWin1 + 0.35, DRUM_APO), Material = M.Wood, Color = vary(COL.timber) })
			part({ Size = Vector3.new(side + 0.3, DRUM_TOP - yWin1 - 0.7, 0.7), CFrame = f * CFrame.new(0, (yWin1 + 0.7 + DRUM_TOP) / 2, DRUM_APO), Material = M.Plaster, Color = vary(COL.plaster) })
		end

		-- Rafters radiating from the centre under the upper roof.
		for i = 0, 15 do
			local a = i * PI / 8 - PI / 16
			local rIn, rOut = 9.5, DRUM_APO - 0.5
			beam(polar(a, rIn, roofY(UPPER, rIn) - 0.8), polar(a, rOut, roofY(UPPER, rOut) - 0.8), { Width = 0.7, Thickness = 1.0, Material = M.Wood, Color = vary(COL.timber), decor = true })
		end
		for k = 1, 8 do
			local f = bayCF(k)
			part({ Size = Vector3.new(2 * 22 * T8, 0.7, 0.7), CFrame = f * CFrame.new(0, roofY(UPPER, 22) - 1.4, 22), Material = M.Wood, Color = vary(COL.oak), decor = true })
		end

		-- Lantern / cupola with clerestory windows.
		octSlab(11.6, CUPOLA_BASE - 1.0, CUPOLA_BASE, { Material = M.Wood, Color = COL.timber, CanCollide = false })
		octSlab(11.2, CUPOLA_TOP, CUPOLA_TOP + 0.9, { Material = M.Wood, Color = COL.timber, CanCollide = false })
		local cside = 2 * CUPOLA_APO * T8
		local glow
		for k = 1, 8 do
			local f = bayCF(k)
			local va = vertexAngle(k)
			part({ Size = Vector3.new(0.9, CUPOLA_TOP - CUPOLA_BASE, 0.9), CFrame = CFrame.new(polar(va, CUPOLA_APO / C8, (CUPOLA_BASE + CUPOLA_TOP) / 2)) * CFrame.Angles(0, va, 0), Material = M.Wood, Color = vary(COL.cream), decor = true })
			local pane = part({ Size = Vector3.new(cside, CUPOLA_TOP - CUPOLA_BASE, 0.15), CFrame = f * CFrame.new(0, (CUPOLA_BASE + CUPOLA_TOP) / 2, CUPOLA_APO), Material = M.Glass, Color = COL.glassWarm, Transparency = 0.4, decor = true })
			part({ Size = Vector3.new(0.35, CUPOLA_TOP - CUPOLA_BASE, 0.35), CFrame = f * CFrame.new(0, (CUPOLA_BASE + CUPOLA_TOP) / 2, CUPOLA_APO), Material = M.Wood, Color = vary(COL.cream), decor = true })
			part({ Size = Vector3.new(cside, 0.3, 0.35), CFrame = f * CFrame.new(0, CUPOLA_BASE + 4.6, CUPOLA_APO), Material = M.Wood, Color = vary(COL.cream), decor = true })
			glow = glow or pane
		end
		-- A warm light inside the cupola so the clerestory glows at dusk.
		local core = part({ Name = "CupolaGlow", Size = Vector3.new(1, 1, 1), CFrame = CFrame.new(0, CUPOLA_BASE + 3.5, 0), Transparency = 1, decor = true })
		pointLight(core, 16, 0.9)

		-- Gilded finial.
		local top = roofY(CAP, CAP.aIn) + CAP.thick
		octSlab(1.6, top - 0.6, top + 0.2, { Material = M.Metal, Color = COL.copper, decor = true })
		cyl({ Height = 1.0, Diameter = 1.6, CFrame = CFrame.new(0, top + 0.7, 0), Material = M.Metal, Color = COL.gold, decor = true })
		ball({ Diameter = 2.6, CFrame = CFrame.new(0, top + 2.3, 0), Material = M.Foil, Color = COL.gold, decor = true })
		cyl({ Height = 0.5, Diameter = 1.3, CFrame = CFrame.new(0, top + 3.7, 0), Material = M.Metal, Color = COL.gold, decor = true })
		ball({ Diameter = 1.4, CFrame = CFrame.new(0, top + 4.6, 0), Material = M.Foil, Color = COL.gold, decor = true })
		cyl({ Height = 4.5, Diameter = 0.4, CFrame = CFrame.new(0, top + 7.4, 0), Material = M.Metal, Color = COL.gold, decor = true })
		ball({ Diameter = 0.7, CFrame = CFrame.new(0, top + 9.8, 0), Material = M.Foil, Color = COL.gold, decor = true })
	end)
end

-- Lanterns, festoon lights and the chandelier.
local function buildLights(model: Model)
	local g = group("Lights", model)
	into(g, function()
		for k = 1, 8 do
			local f = bayCF(k)
			-- Lantern hanging under the eave in front of each stall.
			local a = COL_APO + 3.2
			local yTop = roofY(LOWER, a) - 1.2
			local yLant = PLATE_Y - 4.6
			cylBetween((f * CFrame.new(0, yTop, a)).Position, (f * CFrame.new(0, yLant, a)).Position, 0.15, { Material = M.Metal, Color = COL.iron, decor = true })
			lantern(f * CFrame.new(0, yLant, a), 1.1, true)
			-- Festoon between the outer columns.
			local va0, va1 = vertexAngle(k - 1), vertexAngle(k)
			festoon(polar(va0, COL_R + 1.6, PLATE_Y - 2.6), polar(va1, COL_R + 1.6, PLATE_Y - 2.6), 3.2, 7)
			-- Festoon from each inner column to the chandelier.
			festoon(polar(va1, INNER_R - 1.4, DRUM_BASE - 2.2), polar(va1, 4.2, DRUM_BASE - 4.5), 3.0, 5)
		end
		-- Wrought-iron chandelier on a long chain from the cupola.
		local cy = DRUM_BASE - 5
		cyl({ Height = CUPOLA_BASE - 1 - cy, Diameter = 0.25, CFrame = CFrame.new(0, (CUPOLA_BASE - 1 + cy) / 2, 0), Material = M.Metal, Color = COL.iron, decor = true })
		for i = 0, 11 do
			local a = i * PI / 6
			part({ Size = Vector3.new(2.3, 0.3, 0.3), CFrame = CFrame.new(polar(a, 4.2, cy)) * CFrame.Angles(0, a + PI / 2, 0), Material = M.Metal, Color = COL.iron, decor = true })
			if i % 2 == 0 then
				cyl({ Height = 0.9, Diameter = 0.35, CFrame = CFrame.new(polar(a, 4.2, cy + 0.6)), Material = M.SmoothPlastic, Color = COL.cream, decor = true })
				ball({ Diameter = 0.35, CFrame = CFrame.new(polar(a, 4.2, cy + 1.2)), Material = M.Neon, Color = COL.bulb, decor = true })
			end
		end
		for i = 0, 3 do
			local a = i * PI / 2 + PI / 4
			beam(Vector3.new(0, cy + 4, 0), polar(a, 4.2, cy), { Width = 0.2, Thickness = 0.2, Material = M.Metal, Color = COL.iron, decor = true })
		end
		local hub = ball({ Name = "ChandelierHub", Diameter = 1.2, CFrame = CFrame.new(0, cy + 0.2, 0), Material = M.Metal, Color = COL.gold, decor = true })
		pointLight(hub, 22, 1.4)
	end)
end

-------------------------------------------------------------------------------
-- Fountain (centre of the pavilion)
-------------------------------------------------------------------------------

local function waterDisc(y: number, d: number, h: number?)
	cyl({ Name = "Water", Height = h or 0.3, Diameter = d, CFrame = CFrame.new(0, y, 0), Material = M.Glass, Color = COL.water, Transparency = 0.35, Reflectance = 0.12, decor = true })
end

local function waterCurtain(r: number, yTop: number, yBottom: number, count: number)
	for i = 0, count - 1 do
		local a = i * 2 * PI / count
		part({
			Name = "Spill",
			Size = Vector3.new(2 * PI * r / count * 0.85, yTop - yBottom, 0.08),
			CFrame = CFrame.new(polar(a, r, (yTop + yBottom) / 2)) * CFrame.Angles(0, a, 0),
			Material = M.Glass,
			Color = COL.waterLight,
			Transparency = 0.62,
			decor = true,
		})
	end
end

local function buildFountain(model: Model)
	local g = group("Fountain", model)
	into(g, function()
		local y0 = PLAT_TOP
		-- Basin: tiled floor, stone wall ring and a wide coping to sit on.
		cyl({ Height = 0.3, Diameter = 23.4, CFrame = CFrame.new(0, y0 + 0.1, 0), Material = M.CeramicTiles, Color = rgb(58, 96, 104) })
		local segs = 24
		for i = 0, segs - 1 do
			local a = i * 2 * PI / segs
			part({ Size = Vector3.new(3.4, 2.2, 1.3), CFrame = CFrame.new(polar(a, 12.2, y0 + 1.1)) * CFrame.Angles(0, a, 0), Material = M.Limestone, Color = vary(COL.lime, 0.01, 0.04, 0.05) })
			part({ Size = Vector3.new(3.6, 0.45, 2.1), CFrame = CFrame.new(polar(a, 12.35, y0 + 2.42)) * CFrame.Angles(0, a, 0), Material = M.Marble, Color = vary(COL.marble, 0.01, 0.03, 0.04) })
		end
		waterDisc(y0 + 1.45, 23.0, 1.3)
		-- Lily pads and a few blooms in the basin.
		for i = 1, 6 do
			local a = rng:NextNumber(0, 2 * PI)
			local r = rng:NextNumber(7.5, 10.2)
			cyl({ Height = 0.06, Diameter = rng:NextNumber(1.2, 1.8), CFrame = CFrame.new(polar(a, r, y0 + 2.12)), Material = M.LeafyGrass, Color = vary(COL.leafLight), decor = true })
			if i % 2 == 0 then
				ball({ Diameter = 0.5, CFrame = CFrame.new(polar(a, r, y0 + 2.3)), Material = M.SmoothPlastic, Color = vary(FLOWER_COLORS[7]), decor = true })
			end
		end
		-- Pedestal and lower bowl.
		cyl({ Height = 0.9, Diameter = 5.6, CFrame = CFrame.new(0, y0 + 2.4, 0), Material = M.Limestone, Color = vary(COL.lime) })
		cyl({ Height = 5.0, Diameter = 3.6, CFrame = CFrame.new(0, y0 + 5.3, 0), Material = M.Limestone, Color = vary(COL.lime) })
		for _, y in { 3.4, 6.2, 7.4 } do
			cyl({ Height = 0.35, Diameter = 4.1, CFrame = CFrame.new(0, y0 + y, 0), Material = M.Marble, Color = vary(COL.marble), decor = true })
		end
		cyl({ Height = 0.7, Diameter = 7.0, CFrame = CFrame.new(0, y0 + 7.9, 0), Material = M.Marble, Color = vary(COL.marble) })
		cyl({ Height = 1.0, Diameter = 11.0, CFrame = CFrame.new(0, y0 + 8.7, 0), Material = M.Marble, Color = vary(COL.marble) })
		cyl({ Height = 0.3, Diameter = 11.5, CFrame = CFrame.new(0, y0 + 9.25, 0), Material = M.Marble, Color = vary(COL.marble), decor = true })
		waterDisc(y0 + 9.35, 10.2, 0.2)
		waterCurtain(5.55, y0 + 9.3, y0 + 2.1, 14)
		-- Upper pedestal and bowl.
		cyl({ Height = 3.0, Diameter = 2.0, CFrame = CFrame.new(0, y0 + 10.9, 0), Material = M.Limestone, Color = vary(COL.lime) })
		cyl({ Height = 0.3, Diameter = 2.5, CFrame = CFrame.new(0, y0 + 11.3, 0), Material = M.Marble, Color = vary(COL.marble), decor = true })
		cyl({ Height = 0.5, Diameter = 3.6, CFrame = CFrame.new(0, y0 + 12.4, 0), Material = M.Marble, Color = vary(COL.marble), decor = true })
		cyl({ Height = 0.7, Diameter = 5.6, CFrame = CFrame.new(0, y0 + 12.9, 0), Material = M.Marble, Color = vary(COL.marble) })
		waterDisc(y0 + 13.3, 5.0, 0.15)
		waterCurtain(2.85, y0 + 13.2, y0 + 9.4, 8)
		-- Finial spout with a soft spray.
		cyl({ Height = 1.0, Diameter = 0.9, CFrame = CFrame.new(0, y0 + 13.8, 0), Material = M.Marble, Color = vary(COL.marble), decor = true })
		local spout = ball({ Name = "Spout", Diameter = 1.2, CFrame = CFrame.new(0, y0 + 14.6, 0), Material = M.Metal, Color = COL.gold, decor = true })
		local spray = Instance.new("ParticleEmitter")
		spray.Name = "Spray"
		spray.Texture = "rbxasset://textures/particles/sparkles_main.dds"
		spray.Rate = 14
		spray.Lifetime = NumberRange.new(0.9, 1.4)
		spray.Speed = NumberRange.new(6, 9)
		spray.SpreadAngle = Vector2.new(16, 16)
		spray.Acceleration = Vector3.new(0, -24, 0)
		spray.EmissionDirection = Enum.NormalId.Top
		spray.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35), NumberSequenceKeypoint.new(1, 0.12) })
		spray.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.25), NumberSequenceKeypoint.new(1, 1) })
		spray.Color = ColorSequence.new(rgb(220, 240, 250))
		spray.LightEmission = 0.35
		spray.Parent = spout
		-- Gentle mist where the lower curtain lands.
		local mistPart = part({ Name = "Mist", Size = Vector3.new(10, 0.2, 10), CFrame = CFrame.new(0, y0 + 2.2, 0), Transparency = 1, decor = true })
		local mist = Instance.new("ParticleEmitter")
		mist.Name = "Mist"
		mist.Texture = "rbxasset://textures/particles/sparkles_main.dds"
		mist.Rate = 6
		mist.Lifetime = NumberRange.new(0.6, 1.0)
		mist.Speed = NumberRange.new(0.5, 1.5)
		mist.EmissionDirection = Enum.NormalId.Top
		mist.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.25), NumberSequenceKeypoint.new(1, 0.5) })
		mist.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.5), NumberSequenceKeypoint.new(1, 1) })
		mist.Color = ColorSequence.new(rgb(230, 244, 250))
		mist.LightEmission = 0.2
		mist.Parent = mistPart
	end)
end

-------------------------------------------------------------------------------
-- Stalls
-------------------------------------------------------------------------------

local COUNTER_Z = 44
local COUNTER_W = 18
local COUNTER_TOP = PLAT_TOP + 3.0
local NPC_Z = 40.8
local SHELF_Z = 37.8
local FRONT_POST_Z = 46.4
local BACK_POST_Z = 37.0

local function mixColor(a: Color3, b: Color3, t: number): Color3
	return a:Lerp(b, t)
end

local function stallCounter(L: (number, number, number) -> CFrame, accent: Color3)
	local y = PLAT_TOP
	part({ Size = Vector3.new(COUNTER_W, 0.5, 2.5), CFrame = L(0, y + 0.25, COUNTER_Z), Material = M.Wood, Color = vary(COL.timber) })
	part({ Size = Vector3.new(COUNTER_W - 0.4, COUNTER_TOP - y - 0.85, 2.2), CFrame = L(0, (y + 0.5 + COUNTER_TOP - 0.35) / 2, COUNTER_Z), Material = M.WoodPlanks, Color = vary(COL.oak) })
	part({ Size = Vector3.new(COUNTER_W + 0.8, 0.35, 3.2), CFrame = L(0, COUNTER_TOP - 0.175, COUNTER_Z + 0.3), Material = M.Wood, Color = vary(COL.oakLight) })
	-- Panelled front: stiles, rails, painted recessed panels, raised mouldings.
	local fz = COUNTER_Z + 1.1
	local h = COUNTER_TOP - y - 0.85
	local cy = (y + 0.5 + COUNTER_TOP - 0.35) / 2
	for _, x in { -8.8, -2.95, 2.95, 8.8 } do
		part({ Size = Vector3.new(0.7, h, 0.25), CFrame = L(x, cy, fz + 0.12), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	for _, yy in { cy + h / 2 - 0.2, cy - h / 2 + 0.2 } do
		part({ Size = Vector3.new(COUNTER_W - 0.2, 0.4, 0.25), CFrame = L(0, yy, fz + 0.12), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	local panel = mixColor(accent, COL.oak, 0.45)
	for _, x in { -5.87, 0, 5.87 } do
		part({ Size = Vector3.new(5.0, h - 0.8, 0.1), CFrame = L(x, cy, fz + 0.06), Material = M.Wood, Color = vary(panel, 0.01, 0.05, 0.05), decor = true })
		part({ Size = Vector3.new(3.6, h - 1.5, 0.12), CFrame = L(x, cy, fz + 0.14), Material = M.Wood, Color = vary(mixColor(panel, COL.cream, 0.25), 0.01, 0.04, 0.04), decor = true })
	end
	-- End panels.
	for _, x in { -1, 1 } do
		part({ Size = Vector3.new(0.3, h, 2.4), CFrame = L(x * (COUNTER_W / 2 - 0.05), cy, COUNTER_Z), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
end

local function stallFrame(L: (number, number, number) -> CFrame, accent: Color3, open: boolean)
	local y = PLAT_TOP
	local frontTop = y + 14.2
	local backTop = y + 12.4
	for _, x in { -9.6, 9.6 } do
		for _, z in { FRONT_POST_Z, BACK_POST_Z } do
			local top = z == FRONT_POST_Z and frontTop or backTop
			part({ Size = Vector3.new(1.4, 0.5, 1.4), CFrame = L(x, y + 0.25, z), Material = M.Granite, Color = vary(COL.granite) })
			part({ Size = Vector3.new(0.9, top - y - 0.5, 0.9), CFrame = L(x, (y + 0.5 + top) / 2, z) * CFrame.Angles(jit(0.6), 0, jit(0.6)), Material = M.Wood, Color = vary(COL.oak) })
		end
		-- Finial on the front post.
		part({ Size = Vector3.new(1.15, 0.3, 1.15), CFrame = L(x, frontTop + 0.15, FRONT_POST_Z), Material = M.Wood, Color = vary(COL.timber), decor = true })
		ball({ Diameter = 0.8, CFrame = L(x, frontTop + 0.65, FRONT_POST_Z), Material = M.Wood, Color = vary(COL.timber), decor = true })
		-- Side rail under the awning.
		beam(L(x, backTop - 0.3, BACK_POST_Z).Position, L(x, y + 11.6, FRONT_POST_Z).Position, { Width = 0.6, Thickness = 0.6, Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	-- Sign bar across the front posts.
	part({ Size = Vector3.new(20.4, 0.6, 0.6), CFrame = L(0, frontTop - 0.4, FRONT_POST_Z), Material = M.Wood, Color = vary(COL.timber), decor = true })

	-- Striped awning (or a furled one for closed stalls).
	local zBack, yBack = BACK_POST_Z - 0.4, backTop + 0.4
	local zFront, yFront = 48.6, y + 9.0
	local stripes = 9
	local sw = 20 / stripes
	if open then
		local run = Vector3.new(0, yFront - yBack, zFront - zBack)
		local len = run.Magnitude
		local pitch = math.atan((yBack - yFront) / (zFront - zBack))
		for i = 1, stripes do
			local x = -10 + (i - 0.5) * sw
			local c = (i % 2 == 1) and accent or COL.cream
			part({
				Size = Vector3.new(sw, 0.15, len),
				CFrame = L(x, (yBack + yFront) / 2, (zBack + zFront) / 2) * CFrame.Angles(pitch, 0, 0),
				Material = M.Fabric,
				Color = vary(c, 0.008, 0.04, 0.04),
				CanCollide = false,
				CanQuery = false,
			})
			-- Scalloped valance flap with a pointed end.
			part({ Size = Vector3.new(sw, 0.9, 0.1), CFrame = L(x, yFront - 0.45, zFront + 0.02), Material = M.Fabric, Color = vary(c, 0.008, 0.04, 0.04), decor = true })
			part({ Size = Vector3.new(sw * 0.7, sw * 0.7, 0.1), CFrame = L(x, yFront - 0.9, zFront + 0.03) * CFrame.Angles(0, 0, PI / 4), Material = M.Fabric, Color = vary(c, 0.008, 0.04, 0.04), decor = true })
		end
		-- Front spreader bar and iron stays.
		cyl({ Height = 20.4, Diameter = 0.35, CFrame = L(0, yFront + 0.1, zFront - 0.1) * CFrame.Angles(0, 0, PI / 2), Material = M.Metal, Color = COL.iron, decor = true })
		for _, x in { -9.6, 9.6 } do
			cylBetween(L(x, y + 11.2, FRONT_POST_Z).Position, L(x, yFront + 0.1, zFront - 0.1).Position, 0.15, { Material = M.Metal, Color = COL.iron, decor = true })
		end
	else
		for i = 1, stripes do
			local x = -10 + (i - 0.5) * sw
			local c = (i % 2 == 1) and accent or COL.cream
			cyl({ Height = sw, Diameter = 1.3, CFrame = L(x, yBack - 0.4, zBack + 0.9) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = vary(c, 0.008, 0.04, 0.04), decor = true })
		end
		for _, x in { -6, 0, 6 } do
			cyl({ Height = 0.3, Diameter = 1.42, CFrame = L(x, yBack - 0.4, zBack + 0.9) * CFrame.Angles(0, 0, PI / 2), Material = M.Leather, Color = rgb(90, 64, 44), decor = true })
		end
	end
	return frontTop
end

local function stallSign(L: (number, number, number) -> CFrame, frontTop: number, title: string, accent: Color3)
	local barY = frontTop - 0.4
	local cy = barY - 2.6
	for _, x in { -5.2, 5.2 } do
		cylBetween(L(x, barY - 0.2, FRONT_POST_Z + 0.35).Position, L(x, cy + 1.45, FRONT_POST_Z + 0.4).Position, 0.12, { Material = M.Metal, Color = COL.iron, decor = true })
	end
	local back = part({ Name = "SignBoard", Size = Vector3.new(14, 2.9, 0.3), CFrame = L(0, cy, FRONT_POST_Z + 0.45), Material = M.Wood, Color = vary(COL.timber), decor = true })
	local face = part({ Name = "SignFace", Size = Vector3.new(13.2, 2.25, 0.12), CFrame = L(0, cy, FRONT_POST_Z + 0.66), Material = M.Wood, Color = mixColor(accent, COL.timber, 0.35), decor = true })
	-- Bay frames look inward (-Z), so the outward face of a sign is its Back face.
	surfaceText(face, Enum.NormalId.Back, title, { maxSize = 80 })
	surfaceText(back, Enum.NormalId.Front, title, { maxSize = 80 })
	-- Gilded carved border and end scrolls.
	for _, yy in { 1.18, -1.18 } do
		part({ Size = Vector3.new(13.6, 0.16, 0.16), CFrame = L(0, cy + yy, FRONT_POST_Z + 0.7), Material = M.Metal, Color = COL.gold, decor = true })
	end
	for _, x in { -6.7, 6.7 } do
		part({ Size = Vector3.new(0.16, 2.5, 0.16), CFrame = L(x, cy, FRONT_POST_Z + 0.7), Material = M.Metal, Color = COL.gold, decor = true })
		cyl({ Height = 0.5, Diameter = 1.2, CFrame = L(x * 1.07, cy, FRONT_POST_Z + 0.45) * CFrame.Angles(PI / 2, 0, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
end

local function stallShelf(L: (number, number, number) -> CFrame)
	local y = PLAT_TOP
	part({ Size = Vector3.new(18, 8.4, 0.2), CFrame = L(0, y + 4.2, SHELF_Z - 0.75), Material = M.WoodPlanks, Color = vary(COL.timber) })
	part({ Size = Vector3.new(18, 1.6, 1.5), CFrame = L(0, y + 0.8, SHELF_Z), Material = M.Wood, Color = vary(COL.oak) })
	for _, x in { -9, 9 } do
		part({ Size = Vector3.new(0.3, 8.4, 1.6), CFrame = L(x, y + 4.2, SHELF_Z), Material = M.Wood, Color = vary(COL.oak), decor = true })
	end
	for _, yy in { 3.8, 6.0, 8.3 } do
		part({ Size = Vector3.new(17.7, 0.2, 1.4), CFrame = L(0, y + yy, SHELF_Z), Material = M.Wood, Color = vary(COL.oakLight), decor = true })
	end
end

-- Heights of the shelf surfaces (above platform) for props.
local SHELF_LEVELS = { 1.6, 3.9, 6.1, 8.4 }

local function shelfJars(L: (number, number, number) -> CFrame, colors: { Color3 }, count: number, level: number)
	for i = 1, count do
		local x = -8 + (i - 0.5) * 16 / count
		local h = rng:NextNumber(0.8, 1.3)
		local c = pick(colors)
		cyl({ Height = h, Diameter = 0.8, CFrame = L(x, PLAT_TOP + SHELF_LEVELS[level] + h / 2, SHELF_Z + 0.1), Material = M.Glass, Color = vary(c, 0.01, 0.05, 0.05), Transparency = 0.2, decor = true })
	end
end

local function shelfBoxes(L: (number, number, number) -> CFrame, colors: { Color3 }, count: number, level: number, mat: Enum.Material?)
	for i = 1, count do
		local x = -8 + (i - 0.5) * 16 / count
		local s = Vector3.new(rng:NextNumber(1.0, 1.8), rng:NextNumber(0.6, 1.3), 1.0)
		part({ Size = s, CFrame = L(x, PLAT_TOP + SHELF_LEVELS[level] + s.Y / 2, SHELF_Z + 0.1) * CFrame.Angles(0, jit(6), 0), Material = mat or M.Cardboard, Color = vary(pick(colors), 0.01, 0.06, 0.06), decor = true })
	end
end

-- Themed props for each shop.
local PROPS: { [string]: (L: (number, number, number) -> CFrame, shop: any) -> () } = {}

PROPS.decor = function(L, shop)
	local top = COUNTER_TOP
	pottedPlant(L(-7.2, top, COUNTER_Z + 0.2), 1.0, FLOWER_COLORS[1])
	pottedPlant(L(-4.8, top, COUNTER_Z + 0.5), 0.8, FLOWER_COLORS[3])
	pottedPlant(L(6.9, top, COUNTER_Z + 0.3), 1.1, FLOWER_COLORS[2])
	-- Little table lamps.
	for _, x in { -1.8, 3.6 } do
		cyl({ Height = 0.2, Diameter = 0.8, CFrame = L(x, top + 0.1, COUNTER_Z), Material = M.Metal, Color = COL.gold, decor = true })
		cyl({ Height = 1.2, Diameter = 0.14, CFrame = L(x, top + 0.8, COUNTER_Z), Material = M.Metal, Color = COL.gold, decor = true })
		cyl({ Height = 0.3, Diameter = 0.35, CFrame = L(x, top + 1.4, COUNTER_Z), Material = M.Neon, Color = COL.bulb, decor = true })
		cyl({ Height = 0.7, Diameter = 1.1, CFrame = L(x, top + 1.65, COUNTER_Z), Material = M.Fabric, Color = mixColor(shop.accent, COL.cream, 0.55), Transparency = 0.1, decor = true })
	end
	-- A small framed mirror and a vase.
	part({ Size = Vector3.new(1.6, 2.0, 0.2), CFrame = L(1.0, top + 1.0, COUNTER_Z - 0.6) * CFrame.Angles(math.rad(-8), 0, 0), Material = M.Metal, Color = COL.gold, decor = true })
	part({ Size = Vector3.new(1.3, 1.7, 0.1), CFrame = L(1.0, top + 1.0, COUNTER_Z - 0.48) * CFrame.Angles(math.rad(-8), 0, 0), Material = M.Glass, Color = rgb(190, 210, 220), Reflectance = 0.35, decor = true })
	-- Stack of colourful crates beside the counter (crate rarities).
	local rarity = { rgb(120, 160, 90), rgb(84, 120, 176), rgb(130, 84, 170), COL.gold, rgb(200, 90, 160) }
	local stack = {
		{ -13.2, 1.0, 44.0, 2.0 },
		{ -15.6, 1.0, 44.6, 2.0 },
		{ -14.4, 3.0, 44.3, 2.0 },
		{ -13.6, 1.0, 47.0, 2.0 },
		{ -14.3, 4.75, 44.3, 1.5 },
	}
	for i, c in stack do
		crate(L(c[1], PLAT_TOP + c[2], c[3]) * CFrame.Angles(0, jit(8), 0), Vector3.new(c[4], c[4], c[4]), rarity[i])
	end
	-- Planter of flowers on the other side.
	part({ Size = Vector3.new(3.4, 1.4, 1.8), CFrame = L(13.6, PLAT_TOP + 0.7, 45.0), Material = M.WoodPlanks, Color = vary(COL.oak) })
	for i = 1, 4 do
		flowerCluster(L(12.4 + (i - 1) * 0.8, PLAT_TOP + 1.3, 45.0).Position, FLOWER_COLORS[(i % #FLOWER_COLORS) + 1], 0.8)
	end
	-- Shelves: vases, candles, trinket boxes.
	shelfJars(L, { rgb(196, 88, 120), rgb(110, 150, 190), rgb(200, 180, 110) }, 6, 2)
	shelfBoxes(L, { rgb(196, 88, 120), COL.cream, rgb(130, 84, 170) }, 5, 3, M.Wood)
	for i = 1, 4 do
		pottedPlant(L(-6 + (i - 1) * 4, PLAT_TOP + SHELF_LEVELS[4], SHELF_Z + 0.1), 0.6, pick(FLOWER_COLORS))
	end
end

-- A short sample fence panel. base = CFrame at the panel's bottom centre.
local function fenceSample(base: CFrame, style: string)
	if style == "picket" then
		for i = -2, 2 do
			part({ Size = Vector3.new(0.4, 3.0, 0.15), CFrame = base * CFrame.new(i * 0.7, 1.5, 0), Material = M.Wood, Color = vary(COL.cream, 0.01, 0.03, 0.04), decor = true })
			wedge({ Size = Vector3.new(0.15, 0.3, 0.4), CFrame = base * CFrame.new(i * 0.7, 3.15, 0) * CFrame.Angles(0, PI / 2, 0), Material = M.Wood, Color = vary(COL.cream, 0.01, 0.03, 0.04), decor = true })
		end
		for _, y in { 0.9, 2.2 } do
			part({ Size = Vector3.new(3.6, 0.3, 0.15), CFrame = base * CFrame.new(0, y, 0.15), Material = M.Wood, Color = vary(COL.cream), decor = true })
		end
	elseif style == "rail" then
		for _, x in { -1.8, 1.8 } do
			part({ Size = Vector3.new(0.5, 3.4, 0.5), CFrame = base * CFrame.new(x, 1.7, 0) * CFrame.Angles(0, 0, jit(2)), Material = M.Wood, Color = vary(COL.oak), decor = true })
		end
		for _, y in { 1.2, 2.5 } do
			part({ Size = Vector3.new(4.2, 0.35, 0.3), CFrame = base * CFrame.new(0, y, 0) * CFrame.Angles(0, 0, jit(3)), Material = M.Wood, Color = vary(COL.oakLight), decor = true })
		end
	else -- iron
		for i = -3, 3 do
			part({ Size = Vector3.new(0.12, 3.2, 0.12), CFrame = base * CFrame.new(i * 0.55, 1.6, 0), Material = M.Metal, Color = COL.iron, decor = true })
			ball({ Diameter = 0.25, CFrame = base * CFrame.new(i * 0.55, 3.25, 0), Material = M.Metal, Color = COL.gold, decor = true })
		end
		for _, y in { 0.4, 2.8 } do
			part({ Size = Vector3.new(3.8, 0.15, 0.15), CFrame = base * CFrame.new(0, y, 0), Material = M.Metal, Color = COL.iron, decor = true })
		end
	end
end

PROPS.fences = function(L, _shop)
	local top = COUNTER_TOP
	fenceSample(L(-13.6, PLAT_TOP, 44.5) * CFrame.Angles(0, math.rad(80), 0), "picket")
	fenceSample(L(13.8, PLAT_TOP, 44.5) * CFrame.Angles(0, math.rad(-80), 0), "rail")
	fenceSample(L(-11.4, PLAT_TOP, 48.2) * CFrame.Angles(0, math.rad(20), 0), "iron")
	-- Bundle of posts leaning on the counter end.
	for i = 0, 3 do
		part({ Size = Vector3.new(0.5, 4.2, 0.5), CFrame = L(10.2 + i * 0.35, PLAT_TOP + 2.0, 46.0 + (i % 2) * 0.4) * CFrame.Angles(math.rad(-10), 0, math.rad(8 + i * 2)), Material = M.Wood, Color = vary(COL.oak), decor = true })
	end
	-- On the counter: post caps, a coil of wire, a mallet.
	for i = 0, 2 do
		local x = -6 + i * 1.5
		part({ Size = Vector3.new(0.9, 0.5, 0.9), CFrame = L(x, top + 0.25, COUNTER_Z), Material = M.Wood, Color = vary(COL.oak), decor = true })
		wedge({ Size = Vector3.new(0.9, 0.4, 0.45), CFrame = L(x, top + 0.7, COUNTER_Z - 0.225), Material = M.Wood, Color = vary(COL.oak), decor = true })
		wedge({ Size = Vector3.new(0.9, 0.4, 0.45), CFrame = L(x, top + 0.7, COUNTER_Z + 0.225) * CFrame.Angles(0, PI, 0), Material = M.Wood, Color = vary(COL.oak), decor = true })
	end
	cyl({ Height = 0.5, Diameter = 2.0, CFrame = L(2.5, top + 0.25, COUNTER_Z), Material = M.CorrodedMetal, Color = rgb(120, 110, 100), decor = true })
	cyl({ Height = 0.52, Diameter = 1.1, CFrame = L(2.5, top + 0.25, COUNTER_Z), Material = M.Wood, Color = vary(COL.timber), decor = true })
	part({ Size = Vector3.new(0.25, 0.25, 2.2), CFrame = L(5.8, top + 0.2, COUNTER_Z) * CFrame.Angles(0, math.rad(30), 0), Material = M.Wood, Color = vary(COL.oakLight), decor = true })
	cyl({ Height = 1.3, Diameter = 0.75, CFrame = L(6.3, top + 0.4, COUNTER_Z - 0.9) * CFrame.Angles(0, math.rad(30), PI / 2), Material = M.Wood, Color = vary(COL.timber), decor = true })
	shelfBoxes(L, { COL.oak, COL.oakLight, COL.timber }, 4, 1, M.WoodPlanks)
	shelfJars(L, { rgb(120, 110, 100), rgb(90, 90, 96) }, 6, 2)
	shelfBoxes(L, { COL.cream, rgb(120, 140, 90) }, 5, 3, M.Wood)
end

local function bucket(base: CFrame, s: number, waterTop: boolean)
	cyl({ Height = 1.4 * s, Diameter = 1.3 * s, CFrame = base * CFrame.new(0, 0.7 * s, 0), Material = M.WoodPlanks, Color = vary(COL.oak), decor = true })
	for _, y in { 0.25, 1.15 } do
		cyl({ Height = 0.12 * s, Diameter = 1.36 * s, CFrame = base * CFrame.new(0, y * s, 0), Material = M.Metal, Color = COL.iron, decor = true })
	end
	if waterTop then
		cyl({ Height = 0.05, Diameter = 1.15 * s, CFrame = base * CFrame.new(0, 1.3 * s, 0), Material = M.Glass, Color = COL.water, Transparency = 0.3, Reflectance = 0.15, decor = true })
	end
	local a = (base * CFrame.new(-0.65 * s, 1.35 * s, 0)).Position
	local m = (base * CFrame.new(0, 2.1 * s, 0)).Position
	local b = (base * CFrame.new(0.65 * s, 1.35 * s, 0)).Position
	cylBetween(a, m, 0.08, { Material = M.Metal, Color = COL.iron, decor = true })
	cylBetween(m, b, 0.08, { Material = M.Metal, Color = COL.iron, decor = true })
end

PROPS.water = function(L, _shop)
	local top = COUNTER_TOP
	bucket(L(-6.5, top, COUNTER_Z), 0.9, true)
	bucket(L(-4.6, top, COUNTER_Z + 0.4), 0.7, false)
	-- Hand pump on the counter.
	part({ Size = Vector3.new(1.0, 0.3, 1.0), CFrame = L(1.5, top + 0.15, COUNTER_Z), Material = M.Metal, Color = rgb(70, 110, 130), decor = true })
	cyl({ Height = 2.6, Diameter = 0.6, CFrame = L(1.5, top + 1.6, COUNTER_Z), Material = M.Metal, Color = rgb(70, 110, 130), decor = true })
	cylBetween(L(1.5, top + 2.3, COUNTER_Z).Position, L(1.5, top + 2.0, COUNTER_Z + 1.2).Position, 0.25, { Material = M.Metal, Color = rgb(70, 110, 130), decor = true })
	cylBetween(L(1.5, top + 2.8, COUNTER_Z).Position, L(1.5, top + 3.4, COUNTER_Z - 1.4).Position, 0.15, { Material = M.Metal, Color = COL.iron, decor = true })
	-- Watering can.
	cyl({ Height = 1.0, Diameter = 1.0, CFrame = L(5.5, top + 0.5, COUNTER_Z), Material = M.Metal, Color = rgb(96, 140, 110), decor = true })
	cylBetween(L(5.9, top + 0.4, COUNTER_Z).Position, L(7.0, top + 1.2, COUNTER_Z).Position, 0.18, { Material = M.Metal, Color = rgb(96, 140, 110), decor = true })
	-- A small trough beside the counter, full of water.
	local tb = L(13.2, PLAT_TOP, 45.0) * CFrame.Angles(0, PI / 2, 0)
	part({ Size = Vector3.new(4.6, 1.5, 2.0), CFrame = tb * CFrame.new(0, 0.95, 0), Material = M.WoodPlanks, Color = vary(COL.oak) })
	part({ Size = Vector3.new(4.2, 0.1, 1.6), CFrame = tb * CFrame.new(0, 1.66, 0), Material = M.Glass, Color = COL.water, Transparency = 0.3, Reflectance = 0.15, decor = true })
	for _, x in { -2.0, 2.0 } do
		part({ Size = Vector3.new(0.4, 0.4, 2.3), CFrame = tb * CFrame.new(x, 0.2, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	for _, x in { -1.3, 1.3 } do
		part({ Size = Vector3.new(0.15, 1.55, 2.06), CFrame = tb * CFrame.new(x, 0.95, 0), Material = M.Metal, Color = COL.iron, decor = true })
	end
	-- Stacked buckets and a barrel of water.
	bucket(L(-13.0, PLAT_TOP, 44.2), 1.1, true)
	bucket(L(-14.6, PLAT_TOP, 46.0), 1.0, false)
	barrel(L(-15.2, PLAT_TOP, 43.2), 0.9)
	shelfJars(L, { rgb(90, 150, 190), rgb(140, 190, 210), rgb(70, 110, 130) }, 7, 2)
	shelfBoxes(L, { rgb(70, 130, 180), COL.cream }, 4, 3, M.Wood)
	for i = 1, 3 do
		bucket(L(-6 + (i - 1) * 5, PLAT_TOP + SHELF_LEVELS[1], SHELF_Z + 0.1), 0.6, false)
	end
end

local function sack(base: CFrame, s: number, color: Color3)
	part({ Size = Vector3.new(1.6, 1.8, 1.1) * s, CFrame = base * CFrame.new(0, 0.9 * s, 0), Material = M.Fabric, Color = vary(color, 0.01, 0.05, 0.06), decor = true })
	ball({ Diameter = 1.25 * s, CFrame = base * CFrame.new(0, 1.85 * s, 0), Material = M.Fabric, Color = vary(color, 0.01, 0.05, 0.06), decor = true })
	cyl({ Height = 0.15 * s, Diameter = 0.6 * s, CFrame = base * CFrame.new(0, 2.35 * s, 0), Material = M.Fabric, Color = rgb(120, 90, 60), decor = true })
end

local function hayBale(cf: CFrame)
	part({ Size = Vector3.new(3.2, 1.6, 1.8), CFrame = cf, Material = M.Grass, Color = vary(COL.straw, 0.01, 0.06, 0.06) })
	for _, x in { -0.8, 0.8 } do
		part({ Size = Vector3.new(0.12, 1.65, 1.85), CFrame = cf * CFrame.new(x, 0, 0), Material = M.Fabric, Color = rgb(150, 110, 70), decor = true })
	end
end

PROPS.feed = function(L, _shop)
	local top = COUNTER_TOP
	-- Grain bowls and a scoop.
	for i, c in { rgb(214, 180, 90), rgb(190, 140, 80), rgb(150, 170, 90) } do
		local x = -6.5 + (i - 1) * 2.0
		cyl({ Height = 0.5, Diameter = 1.5, CFrame = L(x, top + 0.25, COUNTER_Z), Material = M.Wood, Color = vary(COL.oak), decor = true })
		ball({ Diameter = 1.2, CFrame = L(x, top + 0.45, COUNTER_Z), Material = M.Sand, Color = vary(c), decor = true })
	end
	cyl({ Height = 0.7, Diameter = 0.8, CFrame = L(1.0, top + 0.35, COUNTER_Z) * CFrame.Angles(0, 0, math.rad(70)), Material = M.Metal, Color = rgb(160, 160, 160), decor = true })
	sack(L(4.5, top, COUNTER_Z - 0.2), 0.6, COL.burlap)
	sack(L(6.5, top, COUNTER_Z), 0.55, rgb(196, 170, 120))
	-- Sacks and bales around the stall.
	sack(L(-12.6, PLAT_TOP, 44.0) * CFrame.Angles(0, jit(15), 0), 1.0, COL.burlap)
	sack(L(-14.4, PLAT_TOP, 45.3) * CFrame.Angles(0, jit(15), 0), 1.0, rgb(196, 170, 120))
	sack(L(-12.9, PLAT_TOP, 46.8) * CFrame.Angles(0, jit(15), 0), 0.9, rgb(160, 130, 90))
	hayBale(L(13.6, PLAT_TOP + 0.8, 44.6) * CFrame.Angles(0, PI / 2 + jit(4), 0))
	hayBale(L(15.6, PLAT_TOP + 0.8, 44.6) * CFrame.Angles(0, PI / 2 + jit(4), 0))
	hayBale(L(14.6, PLAT_TOP + 2.4, 44.6) * CFrame.Angles(0, PI / 2 + jit(6), 0))
	hayBale(L(13.4, PLAT_TOP + 0.8, 47.6) * CFrame.Angles(0, jit(8), 0))
	-- Loose straw at the bale bases.
	for _ = 1, 3 do
		part({ Size = Vector3.new(rng:NextNumber(1, 2), 0.1, rng:NextNumber(0.8, 1.6)), CFrame = L(rng:NextNumber(11.5, 16), PLAT_TOP + 0.08, rng:NextNumber(43, 49)) * CFrame.Angles(0, jit(40), 0), Material = M.Grass, Color = vary(COL.straw), decor = true })
	end
	for i = 1, 4 do
		sack(L(-6.5 + (i - 1) * 4.3, PLAT_TOP + SHELF_LEVELS[1], SHELF_Z + 0.1), 0.55, pick({ COL.burlap, rgb(196, 170, 120), rgb(170, 140, 100) }))
	end
	shelfJars(L, { rgb(214, 180, 90), rgb(150, 170, 90), rgb(196, 120, 70) }, 7, 2)
	shelfBoxes(L, { rgb(214, 164, 60), COL.cream, rgb(140, 100, 60) }, 5, 3)
end

PROPS.builder = function(L, _shop)
	local top = COUNTER_TOP
	-- Hammer, saw and chisel on the counter.
	part({ Size = Vector3.new(0.25, 0.25, 2.0), CFrame = L(-5.5, top + 0.15, COUNTER_Z) * CFrame.Angles(0, math.rad(25), 0), Material = M.Wood, Color = vary(COL.oakLight), decor = true })
	part({ Size = Vector3.new(1.0, 0.4, 0.4), CFrame = L(-5.1, top + 0.22, COUNTER_Z - 0.9) * CFrame.Angles(0, math.rad(25), 0), Material = M.Metal, Color = rgb(90, 92, 96), decor = true })
	wedge({ Size = Vector3.new(0.05, 1.0, 3.0), CFrame = L(-1.0, top + 0.05, COUNTER_Z) * CFrame.Angles(0, math.rad(-15), PI / 2), Material = M.Metal, Color = rgb(170, 172, 176), decor = true })
	part({ Size = Vector3.new(0.4, 0.3, 0.9), CFrame = L(-0.6, top + 0.15, COUNTER_Z + 1.6) * CFrame.Angles(0, math.rad(-15), 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	-- Sample stones on the counter.
	for i, c in { { COL.lime, M.Limestone }, { COL.granite, M.Granite }, { COL.sand, M.Sandstone }, { rgb(150, 70, 56), M.Brick } } do
		part({ Size = Vector3.new(1.1, 0.7, 1.1), CFrame = L(2 + (i - 1) * 1.5, top + 0.35, COUNTER_Z) * CFrame.Angles(0, jit(10), 0), Material = c[2], Color = vary(c[1]), decor = true })
	end
	-- Stone blocks stacked beside the stall.
	local blocks = { { -13.0, 0.9, 44.0 }, { -15.1, 0.9, 44.2 }, { -14.0, 2.7, 44.1 }, { -13.4, 0.9, 46.5 } }
	for _, b in blocks do
		part({ Size = Vector3.new(2.0, 1.8, 2.0), CFrame = L(b[1], PLAT_TOP + b[2], b[3]) * CFrame.Angles(0, jit(6), 0), Material = M.Limestone, Color = vary(COL.lime) })
	end
	-- Stack of planks with a pickaxe leaning on them.
	for i = 0, 5 do
		part({ Size = Vector3.new(5.0, 0.3, 0.9), CFrame = L(14.0, PLAT_TOP + 0.15 + i * 0.31, 44.0 + (i % 3) * 0.95) * CFrame.Angles(0, PI / 2 + jit(3), 0), Material = M.WoodPlanks, Color = vary(COL.oakLight), decor = true })
	end
	part({ Size = Vector3.new(0.3, 4.0, 0.3), CFrame = L(12.0, PLAT_TOP + 1.9, 47.4) * CFrame.Angles(math.rad(-14), 0, math.rad(-12)), Material = M.Wood, Color = vary(COL.oakLight), decor = true })
	part({ Size = Vector3.new(2.6, 0.35, 0.35), CFrame = L(12.4, PLAT_TOP + 3.8, 47.0) * CFrame.Angles(math.rad(-14), 0, math.rad(-12)), Material = M.Metal, Color = rgb(90, 92, 96), decor = true })
	-- Wheelbarrow of gravel.
	local wb = L(-11.5, PLAT_TOP, 48.6) * CFrame.Angles(0, math.rad(15), 0)
	part({ Size = Vector3.new(2.2, 1.0, 3.0), CFrame = wb * CFrame.new(0, 1.4, 0), Material = M.Metal, Color = rgb(170, 70, 50) })
	part({ Size = Vector3.new(2.0, 0.3, 2.8), CFrame = wb * CFrame.new(0, 1.85, 0), Material = M.Pebble, Color = vary(COL.cobble), decor = true })
	cyl({ Height = 0.3, Diameter = 1.1, CFrame = wb * CFrame.new(0, 0.55, -1.8) * CFrame.Angles(0, 0, PI / 2), Material = M.Rubber, Color = COL.dark, decor = true })
	for _, x in { -0.8, 0.8 } do
		part({ Size = Vector3.new(0.2, 0.2, 2.4), CFrame = wb * CFrame.new(x, 1.0, 1.9) * CFrame.Angles(math.rad(-10), 0, 0), Material = M.Wood, Color = vary(COL.oak), decor = true })
	end
	shelfBoxes(L, { COL.lime, COL.granite, COL.sand }, 5, 1, M.Limestone)
	shelfJars(L, { rgb(110, 110, 116), rgb(160, 150, 130) }, 6, 2)
	shelfBoxes(L, { rgb(220, 120, 50), COL.cream, COL.oak }, 5, 3, M.Wood)
end

PROPS.land = function(L, shop)
	local top = COUNTER_TOP
	-- Scrolls, an inkwell with quill and a brass bell on the counter "desk".
	for i = 0, 3 do
		cyl({ Height = 2.2, Diameter = 0.45, CFrame = L(-7 + (i % 2) * 0.3, top + 0.23 + math.floor(i / 2) * 0.45, COUNTER_Z - 0.4 + (i % 2) * 0.5) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = vary(COL.cream), decor = true })
		cyl({ Height = 0.1, Diameter = 0.5, CFrame = L(-7 + (i % 2) * 0.3, top + 0.23 + math.floor(i / 2) * 0.45, COUNTER_Z - 0.4 + (i % 2) * 0.5) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = rgb(150, 40, 40), decor = true })
	end
	part({ Size = Vector3.new(2.2, 0.05, 1.6), CFrame = L(-3.6, top + 0.03, COUNTER_Z + 0.4) * CFrame.Angles(0, jit(8), 0), Material = M.Fabric, Color = COL.cream, decor = true })
	cyl({ Height = 0.4, Diameter = 0.5, CFrame = L(-2.2, top + 0.2, COUNTER_Z - 0.6), Material = M.Glass, Color = COL.dark, decor = true })
	part({ Size = Vector3.new(0.08, 1.4, 0.25), CFrame = L(-2.1, top + 0.8, COUNTER_Z - 0.6) * CFrame.Angles(0, 0, math.rad(-15)), Material = M.Fabric, Color = COL.cream, decor = true })
	cyl({ Height = 0.15, Diameter = 0.8, CFrame = L(-0.4, top + 0.08, COUNTER_Z), Material = M.Wood, Color = vary(COL.timber), decor = true })
	ball({ Diameter = 0.65, CFrame = L(-0.4, top + 0.4, COUNTER_Z), Material = M.Metal, Color = COL.gold, decor = true })
	-- Model barn.
	local mb = L(4.2, top, COUNTER_Z) * CFrame.Angles(0, math.rad(-20), 0)
	part({ Size = Vector3.new(3.0, 0.2, 2.4), CFrame = mb * CFrame.new(0, 0.1, 0), Material = M.Grass, Color = vary(COL.leafLight), decor = true })
	part({ Size = Vector3.new(2.0, 1.2, 1.5), CFrame = mb * CFrame.new(0, 0.8, 0), Material = M.WoodPlanks, Color = COL.barnRed, decor = true })
	for _, s in { -1, 1 } do
		wedge({ Size = Vector3.new(2.2, 0.8, 0.85), CFrame = mb * CFrame.new(0, 1.8, s * 0.42) * CFrame.Angles(0, s == 1 and 0 or PI, 0), Material = M.Slate, Color = COL.slate, decor = true })
	end
	part({ Size = Vector3.new(0.6, 0.75, 0.05), CFrame = mb * CFrame.new(0, 0.6, -0.77), Material = M.Wood, Color = COL.cream, decor = true })
	-- Map board on an easel beside the counter.
	-- Easel turned so its front (-Z) faces the visitors outside the stall.
	local eb = L(13.4, PLAT_TOP, 45.6) * CFrame.Angles(0, math.rad(-35) + PI, 0)
	for _, x in { -1.6, 1.6 } do
		part({ Size = Vector3.new(0.3, 6.6, 0.3), CFrame = eb * CFrame.new(x, 3.2, 0) * CFrame.Angles(math.rad(8), 0, 0), Material = M.Wood, Color = vary(COL.oak), decor = true })
	end
	part({ Size = Vector3.new(0.3, 6.2, 0.3), CFrame = eb * CFrame.new(0, 3.0, 1.2) * CFrame.Angles(math.rad(-18), 0, 0), Material = M.Wood, Color = vary(COL.oak), decor = true })
	local board = part({ Size = Vector3.new(4.4, 3.6, 0.2), CFrame = eb * CFrame.new(0, 4.4, -0.35) * CFrame.Angles(math.rad(8), 0, 0), Material = M.Wood, Color = rgb(220, 206, 170) })
	local bcf = board.CFrame
	part({ Size = Vector3.new(4.7, 0.2, 0.3), CFrame = bcf * CFrame.new(0, 1.9, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	part({ Size = Vector3.new(4.7, 0.2, 0.3), CFrame = bcf * CFrame.new(0, -1.9, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	-- Miniature village map: plaza in gold, 12 plots in green.
	for gx = 0, 3 do
		for gz = 0, 3 do
			local plaza = (gx == 1 or gx == 2) and (gz == 1 or gz == 2)
			if not plaza then
				part({ Size = Vector3.new(0.75, 0.6, 0.05), CFrame = bcf * CFrame.new(-1.35 + gx * 0.9, 0.95 - gz * 0.72, -0.12), Material = M.SmoothPlastic, Color = vary(rgb(110, 150, 80)), decor = true })
			end
		end
	end
	part({ Size = Vector3.new(1.6, 1.3, 0.05), CFrame = bcf * CFrame.new(0, -0.13, -0.12), Material = M.SmoothPlastic, Color = mixColor(COL.gold, COL.cream, 0.3), decor = true })
	local title = part({ Size = Vector3.new(4.0, 0.55, 0.05), CFrame = bcf * CFrame.new(0, 1.5, -0.12), Material = M.Wood, Color = rgb(220, 206, 170), decor = true })
	surfaceText(title, Enum.NormalId.Front, "Plots of Farmerville", { color = rgb(60, 44, 30), strokeT = 1, maxSize = 40, padY = 0.05 })
	-- Filing crates and a chair-side globe of rolled deeds.
	crate(L(-13.4, PLAT_TOP + 1.0, 44.4) * CFrame.Angles(0, jit(6), 0), Vector3.new(2, 2, 2), shop.accent)
	crate(L(-13.6, PLAT_TOP + 2.75, 44.4) * CFrame.Angles(0, jit(10), 0), Vector3.new(1.5, 1.5, 1.5), nil)
	pottedPlant(L(-14.6, PLAT_TOP, 47.2), 1.6, FLOWER_COLORS[4])
	shelfBoxes(L, { rgb(64, 96, 70), rgb(120, 40, 40), rgb(52, 64, 90), COL.cream }, 8, 1, M.Leather)
	shelfBoxes(L, { rgb(64, 96, 70), rgb(120, 40, 40), rgb(52, 64, 90) }, 8, 2, M.Leather)
	for i = 0, 5 do
		cyl({ Height = 1.6, Diameter = 0.4, CFrame = L(-6 + i * 2.2, PLAT_TOP + SHELF_LEVELS[3] + 0.2, SHELF_Z + 0.1) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = vary(COL.cream), decor = true })
	end
end

-- Closed stalls: boarded-up counter, tarp, dust sheet and a chalkboard.
local function comingSoonProps(L: (number, number, number) -> CFrame, shop: any)
	local y = PLAT_TOP
	local fz = COUNTER_Z + 1.4
	for i, a in { 9, -7, 6 } do
		part({ Size = Vector3.new(COUNTER_W + 0.6, 0.6, 0.15), CFrame = L((i - 2) * 0.4, y + 0.9 + i * 0.75, fz) * CFrame.Angles(0, 0, math.rad(a)), Material = M.WoodPlanks, Color = vary(COL.oakLight, 0.01, 0.06, 0.1), decor = true })
	end
	-- Tarp over the counter top with a front drape.
	part({ Size = Vector3.new(COUNTER_W + 1.2, 0.2, 3.6), CFrame = L(0, COUNTER_TOP + 0.1, COUNTER_Z + 0.3), Material = M.Fabric, Color = vary(rgb(176, 160, 128)), decor = true })
	part({ Size = Vector3.new(COUNTER_W + 1.2, 0.9, 0.12), CFrame = L(0, COUNTER_TOP - 0.35, COUNTER_Z + 2.12) * CFrame.Angles(math.rad(4), 0, 0), Material = M.Fabric, Color = vary(rgb(176, 160, 128)), decor = true })
	-- Dust sheet over the shelving.
	part({ Size = Vector3.new(18.6, 8.6, 1.9), CFrame = L(0, y + 4.35, SHELF_Z), Material = M.Fabric, Color = vary(rgb(200, 190, 168)), decor = true })
	part({ Size = Vector3.new(19.2, 0.4, 2.4), CFrame = L(0, y + 0.2, SHELF_Z + 0.1), Material = M.Fabric, Color = vary(rgb(190, 178, 152)), decor = true })
	-- Unopened delivery crates.
	crate(L(-13.4, y + 1.0, 44.2) * CFrame.Angles(0, jit(10), 0), Vector3.new(2, 2, 2), nil)
	crate(L(-13.0, y + 2.75, 44.0) * CFrame.Angles(0, jit(14), 0), Vector3.new(1.5, 1.5, 1.5), nil)
	crate(L(13.6, y + 1.0, 44.6) * CFrame.Angles(0, jit(10), 0), Vector3.new(2, 2, 2), shop.accent)
	-- Chalkboard A-frame in front of the stall.
	local cb = L(-6.0, y, 49.6) * CFrame.Angles(0, math.rad(12), 0)
	for _, s in { -1, 1 } do
		local leg = cb * CFrame.new(0, 2.0, s * 0.45) * CFrame.Angles(-s * math.rad(12), 0, 0)
		for _, x in { -1.45, 1.45 } do
			part({ Size = Vector3.new(0.25, 4.2, 0.25), CFrame = leg * CFrame.new(x, 0, 0), Material = M.Wood, Color = vary(COL.oak), decor = true })
		end
		local slate = part({ Name = "Chalkboard", Size = Vector3.new(2.7, 3.0, 0.1), CFrame = leg * CFrame.new(0, 0.3, 0), Material = M.Slate, Color = COL.chalk, decor = true })
		part({ Size = Vector3.new(2.9, 0.2, 0.18), CFrame = leg * CFrame.new(0, 1.85, 0), Material = M.Wood, Color = vary(COL.oak), decor = true })
		part({ Size = Vector3.new(2.9, 0.2, 0.18), CFrame = leg * CFrame.new(0, -1.25, 0), Material = M.Wood, Color = vary(COL.oak), decor = true })
		local face = s == 1 and Enum.NormalId.Back or Enum.NormalId.Front
		surfaceText(slate, face, "Coming Soon!\n" .. shop.title, { font = CHALK_FONT, color = rgb(236, 236, 226), strokeT = 1, maxSize = 70, padY = 0.08, lightInfluence = 1 })
	end
end

local function buildStall(k: number, shop: any, parent: Instance): Model
	local stall = group(string.format("Stall_%d_%s", k, shop.id), parent)
	stall:SetAttribute("ShopId", shop.id)
	stall:SetAttribute("Stall", k)
	local frame = bayCF(k)
	local function L(x: number, y: number, z: number): CFrame
		return frame * CFrame.new(x, y, z)
	end
	into(stall, function()
		stallCounter(L, shop.accent)
		local frontTop = stallFrame(L, shop.accent, shop.open)
		stallSign(L, frontTop, shop.title, shop.accent)
		stallShelf(L)
		if shop.open then
			local fn = PROPS[shop.id]
			if fn then
				fn(L, shop)
			end
		else
			comingSoonProps(L, shop)
		end
	end)
	stall.WorldPivot = L(0, PLAT_TOP, COUNTER_Z)
	return stall
end

-------------------------------------------------------------------------------
-- NPCs
-------------------------------------------------------------------------------

local function hatPart(model: Model, props: { [string]: any })
	props.Parent = model
	props.decor = true
	return props
end

-- Headwear per shop, positioned from the head's CFrame and size.
local function addHeadwear(model: Model, shopId: string, accent: Color3, head: BasePart)
	local hs = head.Size
	local top = head.CFrame * CFrame.new(0, hs.Y / 2, 0)
	local w = math.max(hs.X, hs.Z)
	if shopId == "feed" then -- straw hat
		cyl(hatPart(model, { Height = 0.12, Diameter = w * 2.6, CFrame = top * CFrame.new(0, -0.1, 0), Material = M.Fabric, Color = COL.straw }))
		cyl(hatPart(model, { Height = 0.75, Diameter = w * 1.2, CFrame = top * CFrame.new(0, 0.25, 0), Material = M.Fabric, Color = vary(COL.straw) }))
		cyl(hatPart(model, { Height = 0.2, Diameter = w * 1.24, CFrame = top * CFrame.new(0, 0.05, 0), Material = M.Fabric, Color = rgb(150, 50, 40) }))
	elseif shopId == "builder" then -- flat cap
		cyl(hatPart(model, { Height = 0.4, Diameter = w * 1.18, CFrame = top * CFrame.new(0, 0.05, 0.05), Material = M.Fabric, Color = rgb(96, 86, 74) }))
		part(hatPart(model, { Size = Vector3.new(w * 0.9, 0.1, 0.55), CFrame = top * CFrame.new(0, -0.08, -w * 0.62) * CFrame.Angles(math.rad(8), 0, 0), Material = M.Fabric, Color = rgb(84, 76, 66) }))
	elseif shopId == "decor" then -- sun bonnet with a flower
		cyl(hatPart(model, { Height = 0.1, Diameter = w * 2.0, CFrame = top * CFrame.new(0, -0.12, 0) * CFrame.Angles(math.rad(-8), 0, 0), Material = M.Fabric, Color = COL.cream }))
		cyl(hatPart(model, { Height = 0.5, Diameter = w * 1.12, CFrame = top * CFrame.new(0, 0.15, 0), Material = M.Fabric, Color = COL.cream }))
		cyl(hatPart(model, { Height = 0.18, Diameter = w * 1.15, CFrame = top * CFrame.new(0, 0.0, 0), Material = M.Fabric, Color = accent }))
		local fc = top * CFrame.new(w * 0.55, 0.1, -w * 0.2)
		for i = 0, 4 do
			local a = i * 2 * PI / 5
			ball(hatPart(model, { Diameter = 0.28, CFrame = fc * CFrame.new(0, math.cos(a) * 0.16, math.sin(a) * 0.16), Material = M.SmoothPlastic, Color = rgb(240, 160, 190) }))
		end
		ball(hatPart(model, { Diameter = 0.18, CFrame = fc * CFrame.new(0.05, 0, 0), Material = M.SmoothPlastic, Color = rgb(250, 210, 90) }))
	elseif shopId == "land" then -- top hat
		cyl(hatPart(model, { Height = 0.12, Diameter = w * 1.7, CFrame = top * CFrame.new(0, -0.05, 0), Material = M.Fabric, Color = rgb(40, 38, 44) }))
		cyl(hatPart(model, { Height = 1.5, Diameter = w * 1.05, CFrame = top * CFrame.new(0, 0.75, 0), Material = M.Fabric, Color = rgb(44, 42, 48) }))
		cyl(hatPart(model, { Height = 0.25, Diameter = w * 1.08, CFrame = top * CFrame.new(0, 0.25, 0), Material = M.Fabric, Color = rgb(120, 36, 40) }))
	elseif shopId == "fences" then -- wide leather hat
		cyl(hatPart(model, { Height = 0.12, Diameter = w * 2.3, CFrame = top * CFrame.new(0, -0.08, 0), Material = M.Leather, Color = rgb(110, 76, 50) }))
		cyl(hatPart(model, { Height = 0.65, Diameter = w * 1.15, CFrame = top * CFrame.new(0, 0.25, 0), Material = M.Leather, Color = rgb(116, 82, 54) }))
		cyl(hatPart(model, { Height = 0.15, Diameter = w * 1.18, CFrame = top * CFrame.new(0, 0.0, 0), Material = M.Leather, Color = rgb(60, 44, 32) }))
	elseif shopId == "water" then -- headscarf
		cyl(hatPart(model, { Height = 0.38, Diameter = w * 1.1, CFrame = top * CFrame.new(0, 0.0, 0.05), Material = M.Fabric, Color = accent }))
		ball(hatPart(model, { Diameter = 0.45, CFrame = top * CFrame.new(0, -0.25, w * 0.55), Material = M.Fabric, Color = accent }))
		part(hatPart(model, { Size = Vector3.new(0.3, 0.6, 0.08), CFrame = top * CFrame.new(0.12, -0.6, w * 0.6) * CFrame.Angles(0, 0, math.rad(15)), Material = M.Fabric, Color = accent }))
	else -- coming soon: canvas work cap
		cyl(hatPart(model, { Height = 0.35, Diameter = w * 1.15, CFrame = top * CFrame.new(0, 0.05, 0), Material = M.Fabric, Color = mixColor(accent, COL.cream, 0.3) }))
		part(hatPart(model, { Size = Vector3.new(w * 0.85, 0.1, 0.5), CFrame = top * CFrame.new(0, -0.08, -w * 0.6), Material = M.Fabric, Color = accent }))
	end
end

-- Aprons for some shopkeepers (relative to the root part).
local APRONS: { [string]: { color: Color3, material: Enum.Material } } = {
	feed = { color = COL.burlap, material = M.Fabric },
	builder = { color = rgb(110, 76, 50), material = M.Leather },
	decor = { color = COL.cream, material = M.Fabric },
	water = { color = rgb(60, 80, 96), material = M.Rubber },
}

local function fallbackFigure(shop: any): Model
	local m = Instance.new("Model")
	local o = shop.outfit
	local function limb(name: string, size: Vector3, pos: Vector3, color: Color3, mat: Enum.Material?)
		return Build.part({ Name = name, Size = size, CFrame = CFrame.new(pos), Material = mat or M.Fabric, Color = color, Parent = m })
	end
	local hrp = limb("HumanoidRootPart", Vector3.new(2, 2, 1), Vector3.new(0, 3, 0), o.shirt)
	hrp.Transparency = 1
	hrp.CanCollide = false
	limb("LeftLeg", Vector3.new(0.95, 2, 1), Vector3.new(-0.5, 1, 0), o.pants)
	limb("RightLeg", Vector3.new(0.95, 2, 1), Vector3.new(0.5, 1, 0), o.pants)
	limb("Torso", Vector3.new(2, 2, 1), Vector3.new(0, 3, 0), o.shirt)
	limb("LeftArm", Vector3.new(0.95, 2, 1), Vector3.new(-1.5, 3, 0), o.shirt)
	limb("RightArm", Vector3.new(0.95, 2, 1), Vector3.new(1.5, 3, 0), o.shirt)
	limb("Head", Vector3.new(1.2, 1.2, 1.2), Vector3.new(0, 4.6, 0), o.skin, M.SmoothPlastic)
	local hum = Instance.new("Humanoid")
	hum.HipHeight = 2
	hum.Parent = m
	m.PrimaryPart = hrp
	return m
end

local function makeRig(shop: any): Model
	local ok, rig = pcall(function()
		local desc = Instance.new("HumanoidDescription")
		local o = shop.outfit
		desc.HeadColor = o.skin
		desc.TorsoColor = o.shirt
		desc.LeftArmColor = o.shirt
		desc.RightArmColor = o.shirt
		desc.LeftLegColor = o.pants
		desc.RightLegColor = o.pants
		return Players:CreateHumanoidModelFromDescription(desc, Enum.HumanoidRigType.R15)
	end)
	if ok and typeof(rig) == "Instance" and rig:IsA("Model") and rig:FindFirstChild("HumanoidRootPart") then
		return rig
	end
	if not ok then
		warn("[Pavilion] NPC rig fallback for", shop.id, rig)
	end
	return fallbackFigure(shop)
end

local function buildNPC(k: number, shop: any, parent: Instance): Model
	local rig = makeRig(shop)
	rig.Name = shop.npcName
	rig:SetAttribute("ShopId", shop.id)
	rig:SetAttribute("Stall", k)
	local hrp = rig:FindFirstChild("HumanoidRootPart") :: BasePart
	local hum = rig:FindFirstChildOfClass("Humanoid")
	rig.PrimaryPart = hrp
	hrp.Anchored = true
	for _, d in rig:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanTouch = false
		end
	end
	local hip = 2
	if hum then
		hum.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
		hum.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
		if hum.HipHeight > 0.5 then
			hip = hum.HipHeight
		end
	end
	local frame = bayCF(k)
	local pos = (frame * CFrame.new(0, PLAT_TOP + hip + hrp.Size.Y / 2, NPC_Z)).Position
	local outward = frame.LookVector * -1 -- frame's local +Z
	rig:PivotTo(CFrame.lookAt(pos, pos + outward))
	rig.Parent = parent

	local head = rig:FindFirstChild("Head") :: BasePart?
	if head then
		addHeadwear(rig, shop.id, shop.accent, head)
	end
	local apron = APRONS[shop.id]
	if apron then
		local base = hrp.CFrame
		Build.part({ Name = "Apron", Size = Vector3.new(1.6, 2.4, 0.08), CFrame = base * CFrame.new(0, -0.55, -0.62), Material = apron.material, Color = apron.color, decor = true, Parent = rig })
		Build.part({ Name = "ApronBib", Size = Vector3.new(1.1, 1.0, 0.08), CFrame = base * CFrame.new(0, 1.1, -0.66), Material = apron.material, Color = apron.color, decor = true, Parent = rig })
	end

	-- Floating name tag.
	local tag = Instance.new("BillboardGui")
	tag.Name = "NameTag"
	tag.Size = UDim2.new(8, 0, 2, 0)
	tag.StudsOffset = Vector3.new(0, 3.1, 0)
	tag.MaxDistance = 60
	tag.AlwaysOnTop = false
	tag.LightInfluence = 0
	tag.Adornee = head or hrp
	local nameLabel = Instance.new("TextLabel")
	nameLabel.Name = "NpcName"
	nameLabel.BackgroundTransparency = 1
	nameLabel.Size = UDim2.fromScale(1, 0.6)
	nameLabel.Font = SIGN_FONT
	nameLabel.TextScaled = true
	nameLabel.Text = shop.npcName
	nameLabel.TextColor3 = SIGN_TEXT
	nameLabel.TextStrokeColor3 = SIGN_STROKE
	nameLabel.TextStrokeTransparency = 0.2
	nameLabel.Parent = tag
	local titleLabel = Instance.new("TextLabel")
	titleLabel.Name = "ShopTitle"
	titleLabel.BackgroundTransparency = 1
	titleLabel.Position = UDim2.fromScale(0, 0.6)
	titleLabel.Size = UDim2.fromScale(1, 0.4)
	titleLabel.Font = SIGN_FONT
	titleLabel.TextScaled = true
	titleLabel.Text = shop.title
	titleLabel.TextColor3 = mixColor(shop.accent, COL.cream, 0.6)
	titleLabel.TextStrokeColor3 = SIGN_STROKE
	titleLabel.TextStrokeTransparency = 0.3
	titleLabel.Parent = tag
	tag.Parent = head or hrp

	-- Shop prompt.
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "ShopPrompt"
	prompt.ActionText = shop.open and "Shop" or "Coming soon"
	prompt.ObjectText = shop.title
	prompt.HoldDuration = 0
	prompt.MaxActivationDistance = 12
	prompt.RequiresLineOfSight = false
	prompt:SetAttribute("ShopId", shop.id)
	prompt.Parent = hrp
	return rig
end

-------------------------------------------------------------------------------
-- Plaza
-------------------------------------------------------------------------------

local HALF = WorldLayout.PLAZA_HALF -- 307
local RING_IN = 72
local RING_OUT = 112
local AVENUE_HALF = 17
local GARDEN_MIN = 128
local GARDEN_MAX = 288
local GARDEN_C = (GARDEN_MIN + GARDEN_MAX) / 2 -- 208

local function terrainFill(terrain: Terrain?, fn: (Terrain) -> ())
	if terrain then
		local ok, err = pcall(fn, terrain)
		if not ok then
			warn("[Pavilion] terrain fill failed:", err)
		end
	end
end

local function paveTerrain()
	local terrain = workspace:FindFirstChildOfClass("Terrain")
	terrainFill(terrain, function(t)
		local W = HALF * 2
		t:FillBlock(CFrame.new(0, -2, 0), Vector3.new(W, 4, W), M.Pavement)
		-- Cobbled avenues, matching the village paths they continue.
		for _, axis in { Vector3.xAxis, Vector3.zAxis } do
			for _, s in { -1, 1 } do
				local mid = axis * s * (RING_OUT + HALF) / 2
				local len = HALF - RING_OUT + 4
				local size = axis == Vector3.xAxis and Vector3.new(len, 4, 32) or Vector3.new(32, 4, len)
				t:FillBlock(CFrame.new(mid.X, -2, mid.Z), size, M.Cobblestone)
			end
		end
		-- Garden lawns with gravel cross paths and round courts.
		for _, sx in { -1, 1 } do
			for _, sz in { -1, 1 } do
				local cx, cz = sx * GARDEN_C, sz * GARDEN_C
				local size = GARDEN_MAX - GARDEN_MIN
				t:FillBlock(CFrame.new(cx, -2, cz), Vector3.new(size, 4, size), M.Grass)
				t:FillBlock(CFrame.new(cx, -2, cz), Vector3.new(8, 4, size), M.Pebble)
				t:FillBlock(CFrame.new(cx, -2, cz), Vector3.new(size, 4, 8), M.Pebble)
				t:FillCylinder(CFrame.new(cx, -2, cz), 4, 18, M.Pebble)
			end
		end
	end)
end

-- Radial flagstone ring around the pavilion.
local function buildPavingRing()
	local sectors = 16
	local step = 2 * PI / sectors
	local rings = { { 74, 86 }, { 86, 98 }, { 98, 110 } }
	local tones = { COL.lime, COL.sand, rgb(176, 168, 150) }
	for ri, r in rings do
		local mid = (r[1] + r[2]) / 2
		local width = 2 * mid * math.tan(step / 2) - 0.4
		for i = 0, sectors - 1 do
			local a = (i + 0.5) * step
			local tone = tones[((ri + i) % #tones) + 1]
			part({
				Size = Vector3.new(width, 0.4, r[2] - r[1] - 0.4),
				CFrame = CFrame.new(polar(a, mid, -0.1)) * CFrame.Angles(0, a, 0),
				Material = tone == COL.sand and M.Sandstone or M.Limestone,
				Color = vary(tone, 0.01, 0.05, 0.06),
				CastShadow = false,
			})
		end
	end
	-- Granite spokes between the sectors.
	for i = 0, sectors - 1 do
		local a = i * step
		beam(polar(a, RING_IN + 1, 0.12), polar(a, RING_OUT - 1, 0.12), { Width = 2.8, Thickness = 0.24, Material = M.Granite, Color = vary(COL.granite), CastShadow = false, CanCollide = false })
	end
	-- Border bands (inner and outer).
	for _, b in { { RING_IN + 1, 32 }, { RING_OUT - 1, 48 } } do
		local r, n = b[1], b[2]
		for i = 0, n - 1 do
			local a = (i + 0.5) * 2 * PI / n
			part({
				Size = Vector3.new(2 * r * math.tan(PI / n) + 0.3, 0.42, 2.2),
				CFrame = CFrame.new(polar(a, r, -0.08 + (i % 2) * 0.01)) * CFrame.Angles(0, a, 0),
				Material = M.Granite,
				Color = vary(rgb(104, 100, 96), 0.01, 0.04, 0.05),
				CastShadow = false,
			})
		end
	end
end

-- Kerb bands along the avenues and the plaza perimeter.
local function buildBands()
	for _, axis in { "x", "z" } do
		for _, s in { -1, 1 } do
			for _, side in { -1, 1 } do
				local a0, a1 = RING_OUT, HALF - 6
				local n = math.floor((a1 - a0) / 16)
				local seg = (a1 - a0) / n
				for i = 0, n - 1 do
					local along = s * (a0 + (i + 0.5) * seg)
					local lat = side * (AVENUE_HALF - 0.8)
					local pos = axis == "x" and Vector3.new(along, -0.06, lat) or Vector3.new(lat, -0.06, along)
					local size = axis == "x" and Vector3.new(seg - 0.15, 0.36, 1.6) or Vector3.new(1.6, 0.36, seg - 0.15)
					part({ Size = size, CFrame = CFrame.new(pos), Material = M.Granite, Color = vary(rgb(110, 106, 100), 0.01, 0.04, 0.06), CastShadow = false })
				end
			end
		end
	end
	-- Perimeter band (two tones) just inside the plaza edge.
	local edge = HALF - 3
	local n = 16
	local seg = (2 * edge) / n
	for side = 1, 4 do
		for i = 0, n - 1 do
			local t = -edge + (i + 0.5) * seg
			local pos, size
			if side == 1 then
				pos, size = Vector3.new(t, -0.06, edge), Vector3.new(seg - 0.2, 0.36, 3.2)
			elseif side == 2 then
				pos, size = Vector3.new(t, -0.06, -edge), Vector3.new(seg - 0.2, 0.36, 3.2)
			elseif side == 3 then
				pos, size = Vector3.new(edge, -0.06, t), Vector3.new(3.2, 0.36, seg - 0.2)
			else
				pos, size = Vector3.new(-edge, -0.06, t), Vector3.new(3.2, 0.36, seg - 0.2)
			end
			part({ Size = size, CFrame = CFrame.new(pos), Material = M.Granite, Color = vary(rgb(112, 108, 102), 0.01, 0.04, 0.06), CastShadow = false })
		end
	end
end

-- Ornamental tree: tapered trunk and layered leafy canopy.
local function ornamentalTree(pos: Vector3, scale: number, blossom: boolean, planter: boolean)
	local s = scale
	local g = group("OrnamentalTree")
	into(g, function()
		local base = pos
		if planter then
			cyl({ Height = 1.3, Diameter = 6.4 * s, CFrame = CFrame.new(base + Vector3.new(0, 0.65, 0)), Material = M.Limestone, Color = vary(COL.lime) })
			cyl({ Height = 0.25, Diameter = 7.0 * s, CFrame = CFrame.new(base + Vector3.new(0, 1.3, 0)), Material = M.Limestone, Color = vary(COL.lime), decor = true })
			cyl({ Height = 0.2, Diameter = 5.8 * s, CFrame = CFrame.new(base + Vector3.new(0, 1.35, 0)), Material = M.Ground, Color = vary(COL.soil), decor = true })
			base += Vector3.new(0, 1.3, 0)
		else
			for i = 1, 3 do
				local a = i * 2.1 + rng:NextNumber(0, 1)
				ball({ Diameter = 1.4 * s, CFrame = CFrame.new(base + Vector3.new(math.cos(a) * 0.9 * s, 0.1, math.sin(a) * 0.9 * s)), Material = M.Grass, Color = vary(COL.leafDeep, 0.02, 0.1, 0.1), decor = true })
			end
		end
		local p0 = base
		local lean = Vector3.new(rng:NextNumber(-0.25, 0.25), 0, rng:NextNumber(-0.25, 0.25))
		local p1 = p0 + Vector3.new(0, 4.2 * s, 0) + lean * s
		local p2 = p1 + Vector3.new(0, 3.6 * s, 0) - lean * 0.6 * s
		local p3 = p2 + Vector3.new(0, 2.6 * s, 0) + lean * 0.4 * s
		cylBetween(p0 - Vector3.new(0, 0.3, 0), p1, 1.5 * s, { Material = M.Wood, Color = vary(COL.bark) })
		cylBetween(p1, p2, 1.1 * s, { Material = M.Wood, Color = vary(COL.bark), decor = true })
		cylBetween(p2, p3, 0.75 * s, { Material = M.Wood, Color = vary(COL.bark), decor = true })
		for i = 1, 3 do
			local a = i * 2.1 + rng:NextNumber(-0.3, 0.3)
			local tip = p1 + Vector3.new(math.cos(a) * 3.2 * s, 3.0 * s, math.sin(a) * 3.2 * s)
			cylBetween(p1 + Vector3.new(0, 1.2 * s, 0), tip, 0.5 * s, { Material = M.Wood, Color = vary(COL.bark), decor = true })
		end
		local canopy = p2 + Vector3.new(0, 1.2 * s, 0)
		ball({ Diameter = 8.0 * s, CFrame = CFrame.new(canopy + Vector3.new(0, 1.0 * s, 0)), Material = M.LeafyGrass, Color = vary(COL.leafDeep, 0.02, 0.08, 0.08), CanCollide = false, CanQuery = false })
		local n = blossom and 9 or 7
		for i = 1, n do
			local a = i * 2 * PI / n + rng:NextNumber(-0.3, 0.3)
			local r = rng:NextNumber(2.6, 3.6) * s
			local d = rng:NextNumber(4.2, 5.6) * s
			local c
			if blossom and i % 3 ~= 0 then
				c = vary(rgb(240, 182, 200), 0.015, 0.08, 0.06)
			else
				c = vary(i % 2 == 0 and COL.leafLight or COL.leafDeep, 0.02, 0.08, 0.1)
			end
			ball({ Diameter = d, CFrame = CFrame.new(canopy + Vector3.new(math.cos(a) * r, rng:NextNumber(-0.6, 2.2) * s, math.sin(a) * r)), Material = M.LeafyGrass, Color = c, CanCollide = false, CanQuery = false })
		end
		ball({ Diameter = 4.6 * s, CFrame = CFrame.new(canopy + Vector3.new(0, 4.0 * s, 0)), Material = M.LeafyGrass, Color = blossom and vary(rgb(246, 200, 214)) or vary(COL.leafLight), decor = true })
	end)
end

local function bench(cf: CFrame)
	-- cf: ground centre, LookVector = direction the sitter faces.
	local g = group("Bench")
	into(g, function()
		for _, x in { -2.7, 2.7 } do
			part({ Size = Vector3.new(0.3, 1.8, 1.9), CFrame = cf * CFrame.new(x, 0.9, 0), Material = M.Metal, Color = COL.iron })
			part({ Size = Vector3.new(0.3, 0.25, 2.0), CFrame = cf * CFrame.new(x, 2.55, -0.05), Material = M.Metal, Color = COL.iron, decor = true })
			part({ Size = Vector3.new(0.3, 0.8, 0.3), CFrame = cf * CFrame.new(x, 2.1, -0.8), Material = M.Metal, Color = COL.iron, decor = true })
			part({ Size = Vector3.new(0.3, 2.4, 0.3), CFrame = cf * CFrame.new(x, 2.6, 0.85) * CFrame.Angles(math.rad(-10), 0, 0), Material = M.Metal, Color = COL.iron, decor = true })
		end
		for i = 0, 3 do
			part({ Size = Vector3.new(5.9, 0.2, 0.42), CFrame = cf * CFrame.new(0, 1.85, -0.75 + i * 0.48), Material = M.Wood, Color = vary(COL.oakLight), decor = true })
		end
		for i = 0, 2 do
			part({ Size = Vector3.new(5.9, 0.42, 0.16), CFrame = cf * CFrame.new(0, 2.45 + i * 0.55, 0.88 + i * 0.1) * CFrame.Angles(math.rad(-10), 0, 0), Material = M.Wood, Color = vary(COL.oakLight), decor = true })
		end
		local seat = Instance.new("Seat")
		seat.Name = "Seat"
		seat.Size = Vector3.new(5.4, 0.3, 1.6)
		seat.CFrame = cf * CFrame.new(0, 1.85, -0.1)
		seat.Anchored = true
		seat.Transparency = 1
		seat.CanTouch = true
		seat.CastShadow = false
		seat.TopSurface = Enum.SurfaceType.Smooth
		seat.BottomSurface = Enum.SurfaceType.Smooth
		seat.Parent = g
	end)
end

local function lampPost(pos: Vector3, basket: boolean)
	local g = group("LampPost")
	into(g, function()
		local b = CFrame.new(pos)
		cyl({ Height = 0.8, Diameter = 1.7, CFrame = b * CFrame.new(0, 0.4, 0), Material = M.Metal, Color = COL.iron })
		cyl({ Height = 1.4, Diameter = 1.15, CFrame = b * CFrame.new(0, 1.5, 0), Material = M.Metal, Color = COL.iron })
		cyl({ Height = 8.4, Diameter = 0.5, CFrame = b * CFrame.new(0, 6.4, 0), Material = M.Metal, Color = COL.iron })
		cyl({ Height = 0.25, Diameter = 1.4, CFrame = b * CFrame.new(0, 10.9, 0), Material = M.Metal, Color = COL.iron, decor = true })
		part({ Size = Vector3.new(1.15, 1.6, 1.15), CFrame = b * CFrame.new(0, 11.8, 0), Material = M.Glass, Color = COL.glassWarm, Transparency = 0.3, decor = true })
		for _, c in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
			part({ Size = Vector3.new(0.12, 1.7, 0.12), CFrame = b * CFrame.new(c[1] * 0.6, 11.8, c[2] * 0.6), Material = M.Metal, Color = COL.iron, decor = true })
		end
		cyl({ Height = 0.25, Diameter = 1.7, CFrame = b * CFrame.new(0, 12.7, 0), Material = M.Metal, Color = COL.iron, decor = true })
		ball({ Diameter = 0.5, CFrame = b * CFrame.new(0, 12.95, 0), Material = M.Metal, Color = COL.gold, decor = true })
		local flame = cyl({ Name = "Filament", Height = 0.6, Diameter = 0.3, CFrame = b * CFrame.new(0, 11.7, 0), Material = M.Neon, Color = COL.bulb, decor = true })
		pointLight(flame, LAMP_RANGE, 1.2)
		if basket then
			part({ Size = Vector3.new(1.8, 0.15, 0.15), CFrame = b * CFrame.new(0.9, 9.4, 0), Material = M.Metal, Color = COL.iron, decor = true })
			cyl({ Height = 1.2, Diameter = 0.05, CFrame = b * CFrame.new(1.7, 8.8, 0), Material = M.Metal, Color = COL.iron, decor = true })
			ball({ Diameter = 1.6, CFrame = b * CFrame.new(1.7, 7.8, 0), Material = M.LeafyGrass, Color = vary(COL.leafLight), decor = true })
			for i = 1, 3 do
				local a = i * 2.1
				ball({ Diameter = 0.5, CFrame = b * CFrame.new(1.7 + math.cos(a) * 0.6, 8.2, math.sin(a) * 0.6), Material = M.SmoothPlastic, Color = vary(pick(FLOWER_COLORS)), decor = true })
			end
		end
	end)
end

local function urnPlanter(pos: Vector3)
	local g = group("Urn")
	into(g, function()
		local b = CFrame.new(pos)
		part({ Size = Vector3.new(2.6, 1.6, 2.6), CFrame = b * CFrame.new(0, 0.8, 0), Material = M.Limestone, Color = vary(COL.lime) })
		part({ Size = Vector3.new(2.9, 0.25, 2.9), CFrame = b * CFrame.new(0, 1.7, 0), Material = M.Limestone, Color = vary(COL.lime), decor = true })
		cyl({ Height = 0.8, Diameter = 1.2, CFrame = b * CFrame.new(0, 2.2, 0), Material = M.Limestone, Color = vary(COL.lime), decor = true })
		cyl({ Height = 1.3, Diameter = 3.0, CFrame = b * CFrame.new(0, 3.2, 0), Material = M.Limestone, Color = vary(COL.lime) })
		cyl({ Height = 0.25, Diameter = 3.4, CFrame = b * CFrame.new(0, 3.9, 0), Material = M.Limestone, Color = vary(COL.lime), decor = true })
		for i = 1, 3 do
			local a = i * 2.1
			ball({ Diameter = 1.6, CFrame = b * CFrame.new(math.cos(a) * 0.6, 4.4, math.sin(a) * 0.6), Material = M.LeafyGrass, Color = vary(COL.leafLight), decor = true })
		end
		local c = pick(FLOWER_COLORS)
		for i = 1, 4 do
			local a = i * PI / 2 + 0.4
			ball({ Diameter = 0.6, CFrame = b * CFrame.new(math.cos(a) * 1.0, 4.9, math.sin(a) * 1.0), Material = M.SmoothPlastic, Color = vary(c), decor = true })
		end
	end)
end

local function flowerBed(center: Vector3, size: number, colors: { Color3 })
	local g = group("FlowerBed")
	into(g, function()
		local b = CFrame.new(center)
		local h = 1.0
		for _, s in { -1, 1 } do
			part({ Size = Vector3.new(size + 1.2, h, 0.6), CFrame = b * CFrame.new(0, h / 2, s * (size / 2 + 0.3)), Material = M.Limestone, Color = vary(COL.lime) })
			part({ Size = Vector3.new(0.6, h, size), CFrame = b * CFrame.new(s * (size / 2 + 0.3), h / 2, 0), Material = M.Limestone, Color = vary(COL.lime) })
		end
		part({ Size = Vector3.new(size, h - 0.15, size), CFrame = b * CFrame.new(0, (h - 0.15) / 2, 0), Material = M.Ground, Color = vary(COL.soil) })
		-- Topiary centrepiece.
		cyl({ Height = 1.6, Diameter = 0.4, CFrame = b * CFrame.new(0, h + 0.6, 0), Material = M.Wood, Color = vary(COL.bark), decor = true })
		ball({ Diameter = 3.2, CFrame = b * CFrame.new(0, h + 2.4, 0), Material = M.LeafyGrass, Color = vary(COL.hedge), CanCollide = false, CanQuery = false })
		-- Rings of flower clusters.
		local inner = size / 2 - 1.3
		local count = 8
		for i = 0, count - 1 do
			local t = i / count
			local x, z
			local per = t * 4
			local side = math.floor(per)
			local f = (per - side) * 2 - 1
			if side == 0 then
				x, z = f * inner, -inner
			elseif side == 1 then
				x, z = inner, f * inner
			elseif side == 2 then
				x, z = -f * inner, inner
			else
				x, z = -inner, -f * inner
			end
			flowerCluster((b * CFrame.new(x, h - 0.1, z)).Position, colors[(i % #colors) + 1], 1.1)
		end
		for i = 0, 3 do
			local a = i * PI / 2 + PI / 4
			flowerCluster((b * CFrame.new(math.cos(a) * inner * 0.5, h - 0.1, math.sin(a) * inner * 0.5)).Position, colors[1], 0.9)
		end
	end)
end

-- A clipped hedge between two ground points with a rounded top.
local function hedgeRun(a: Vector3, b: Vector3, thick: number, height: number)
	local len = (b - a).Magnitude
	local n = math.max(1, math.floor(len / 16 + 0.5))
	local dir = (b - a).Unit
	for i = 0, n - 1 do
		local p0 = a + dir * (len * i / n)
		local p1 = a + dir * (len * (i + 1) / n)
		local mid = (p0 + p1) / 2
		local cf = CFrame.lookAt(mid, mid + dir)
		local c = vary(COL.hedge, 0.015, 0.06, 0.06)
		part({ Size = Vector3.new(thick, height - thick / 2, len / n + 0.1), CFrame = cf * CFrame.new(0, (height - thick / 2) / 2, 0), Material = M.LeafyGrass, Color = c })
		cyl({ Height = len / n + 0.1, Diameter = thick, CFrame = cf * CFrame.new(0, height - thick / 2, 0) * CFrame.Angles(PI / 2, 0, 0), Material = M.LeafyGrass, Color = c, CanCollide = false, CanQuery = false })
	end
end

local function topiaryPost(pos: Vector3)
	part({ Size = Vector3.new(2.2, 1.6, 2.2), CFrame = CFrame.new(pos + Vector3.new(0, 0.8, 0)), Material = M.Limestone, Color = vary(COL.lime) })
	ball({ Diameter = 2.6, CFrame = CFrame.new(pos + Vector3.new(0, 2.8, 0)), Material = M.LeafyGrass, Color = vary(COL.hedge), CanCollide = false, CanQuery = false })
end

local function well(pos: Vector3)
	local g = group("Well")
	into(g, function()
		local b = CFrame.new(pos)
		cyl({ Height = 0.4, Diameter = 13, CFrame = b * CFrame.new(0, 0.05, 0), Material = M.Cobblestone, Color = vary(COL.cobble) })
		local n = 14
		for i = 0, n - 1 do
			local a = i * 2 * PI / n
			part({ Size = Vector3.new(1.75, 2.6, 1.1), CFrame = b * CFrame.new(polar(a, 3.6, 1.3)) * CFrame.Angles(0, a, jit(2)), Material = M.Cobblestone, Color = vary(COL.stone, 0.01, 0.05, 0.08) })
			part({ Size = Vector3.new(1.9, 0.4, 1.5), CFrame = b * CFrame.new(polar(a, 3.65, 2.8)) * CFrame.Angles(0, a, 0), Material = M.Limestone, Color = vary(COL.lime) })
		end
		cyl({ Height = 0.2, Diameter = 6.2, CFrame = b * CFrame.new(0, 1.2, 0), Material = M.Glass, Color = rgb(30, 60, 70), Transparency = 0.2, Reflectance = 0.2, decor = true })
		for _, x in { -4.3, 4.3 } do
			part({ Size = Vector3.new(0.8, 7.4, 0.8), CFrame = b * CFrame.new(x, 3.7, 0) * CFrame.Angles(0, 0, jit(1)), Material = M.Wood, Color = vary(COL.timber) })
		end
		cyl({ Height = 9.6, Diameter = 0.6, CFrame = b * CFrame.new(0, 5.6, 0) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = vary(COL.oak), decor = true })
		cyl({ Height = 2.2, Diameter = 1.0, CFrame = b * CFrame.new(0, 5.6, 0) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = COL.burlap, decor = true })
		part({ Size = Vector3.new(0.25, 1.5, 0.25), CFrame = b * CFrame.new(5.0, 5.0, 0), Material = M.Metal, Color = COL.iron, decor = true })
		part({ Size = Vector3.new(0.25, 0.25, 1.0), CFrame = b * CFrame.new(5.0, 4.3, 0.45), Material = M.Wood, Color = COL.timber, decor = true })
		cyl({ Height = 2.6, Diameter = 0.12, CFrame = b * CFrame.new(0, 3.9, 0), Material = M.Fabric, Color = COL.burlap, decor = true })
		bucket(b * CFrame.new(0, 1.6, 0), 0.8, true)
		-- Gabled shingle roof.
		local roofPitch = math.rad(35)
		for _, s in { -1, 1 } do
			part({ Size = Vector3.new(11, 0.35, 5.4), CFrame = b * CFrame.new(0, 8.75, s * 2.15) * CFrame.Angles(s * roofPitch, 0, 0), Material = M.RoofShingles, Color = vary(rgb(112, 78, 58)), CanCollide = false })
		end
		part({ Size = Vector3.new(11.4, 0.5, 0.6), CFrame = b * CFrame.new(0, 10.35, 0), Material = M.Metal, Color = COL.copper, decor = true })
		for _, x in { -4.3, 4.3 } do
			wedge({ Size = Vector3.new(0.3, 2.6, 3.6), CFrame = b * CFrame.new(x, 8.5, -1.8), Material = M.Wood, Color = vary(COL.oak), decor = true })
			wedge({ Size = Vector3.new(0.3, 2.6, 3.6), CFrame = b * CFrame.new(x, 8.5, 1.8) * CFrame.Angles(0, PI, 0), Material = M.Wood, Color = vary(COL.oak), decor = true })
		end
		barrel(b * CFrame.new(6.0, 0.25, 3.2), 0.9)
		barrel(b * CFrame.new(-5.8, 0.25, -3.6), 0.85)
	end)
end

local function noticeBoard(cf: CFrame)
	-- cf: ground centre, LookVector = direction the board's face looks.
	local g = group("NoticeBoard")
	into(g, function()
		for _, x in { -3.4, 3.4 } do
			part({ Size = Vector3.new(0.6, 8.0, 0.6), CFrame = cf * CFrame.new(x, 4.0, 0), Material = M.Wood, Color = vary(COL.timber) })
			part({ Size = Vector3.new(1.2, 0.5, 1.2), CFrame = cf * CFrame.new(x, 0.25, 0), Material = M.Granite, Color = vary(COL.granite), decor = true })
		end
		part({ Size = Vector3.new(6.4, 4.0, 0.3), CFrame = cf * CFrame.new(0, 4.6, 0), Material = M.Fabric, Color = rgb(170, 130, 90) })
		for _, y in { 2.5, 6.7 } do
			part({ Size = Vector3.new(7.0, 0.3, 0.45), CFrame = cf * CFrame.new(0, y, 0), Material = M.Wood, Color = vary(COL.oak), decor = true })
		end
		local header = part({ Size = Vector3.new(6.4, 0.9, 0.2), CFrame = cf * CFrame.new(0, 7.3, -0.05), Material = M.Wood, Color = vary(COL.timber), decor = true })
		surfaceText(header, Enum.NormalId.Front, "Village Notices", { maxSize = 50, padY = 0.08 })
		for _, s in { -1, 1 } do
			part({ Size = Vector3.new(7.6, 0.25, 1.4), CFrame = cf * CFrame.new(0, 8.2, s * 0.55) * CFrame.Angles(s * math.rad(30), 0, 0), Material = M.RoofShingles, Color = vary(rgb(112, 78, 58)), decor = true })
		end
		local papers = {
			{ -1.6, 5.2, 2.2, 2.6, "Welcome to Farmerville!\nClaim a plot, raise a barn, and make it home." },
			{ 1.2, 5.6, 1.8, 1.4, "Fresh decorations at Rosie's every 30 minutes!" },
			{ 1.4, 3.9, 2.0, 1.4, "Fences: match the tier to your animal!" },
			{ -2.4, 3.3, 1.0, 0.9, "" },
		}
		for _, p in papers do
			local paper = part({ Size = Vector3.new(p[3], p[4], 0.05), CFrame = cf * CFrame.new(p[1], p[2], -0.18) * CFrame.Angles(0, 0, jit(4)), Material = M.Fabric, Color = vary(COL.cream, 0.01, 0.03, 0.04), decor = true })
			if p[5] ~= "" then
				surfaceText(paper, Enum.NormalId.Front, p[5], { font = Enum.Font.Garamond, color = rgb(50, 40, 32), strokeT = 1, maxSize = 30, padY = 0.08, ppu = 80 })
			end
			ball({ Diameter = 0.18, CFrame = cf * CFrame.new(p[1], p[2] + p[4] / 2 - 0.15, -0.22), Material = M.SmoothPlastic, Color = rgb(180, 40, 40), decor = true })
		end
		barrel(cf * CFrame.new(5.2, 0, 0.8), 0.9)
		crate(cf * CFrame.new(-5.0, 1.0, 0.6) * CFrame.Angles(0, jit(10), 0), Vector3.new(2, 2, 2), nil)
	end)
end

-- Entrance arch on one side of the plaza. frame: at the gate centre on the
-- ground, LookVector pointing into the plaza.
local function entrance(frame: CFrame)
	local g = group("Entrance")
	into(g, function()
		for _, x in { -20, 20 } do
			local b = frame * CFrame.new(x, 0, 0)
			part({ Size = Vector3.new(5.2, 0.9, 5.2), CFrame = b * CFrame.new(0, 0.45, 0), Material = M.Granite, Color = vary(COL.granite) })
			part({ Size = Vector3.new(4.0, 9.6, 4.0), CFrame = b * CFrame.new(0, 5.7, 0), Material = M.Cobblestone, Color = vary(COL.stone, 0.01, 0.05, 0.06) })
			part({ Size = Vector3.new(4.2, 0.5, 4.2), CFrame = b * CFrame.new(0, 3.2, 0), Material = M.Limestone, Color = vary(COL.lime), decor = true })
			part({ Size = Vector3.new(4.8, 0.8, 4.8), CFrame = b * CFrame.new(0, 10.9, 0), Material = M.Limestone, Color = vary(COL.lime) })
			-- Timber post rising from the pier.
			part({ Size = Vector3.new(1.4, 7.4, 1.4), CFrame = b * CFrame.new(0, 15.0, 0), Material = M.Wood, Color = vary(COL.timber) })
			-- Flower trough outside the pier.
			local tb = b * CFrame.new(x > 0 and 5.2 or -5.2, 0, 0)
			part({ Size = Vector3.new(4.0, 1.4, 2.0), CFrame = tb * CFrame.new(0, 0.7, 0), Material = M.WoodPlanks, Color = vary(COL.oak) })
			for i = 1, 2 do
				flowerCluster((tb * CFrame.new(-1.0 + (i - 1) * 2, 1.3, 0)).Position, FLOWER_COLORS[((i + (x > 0 and 2 or 0)) % #FLOWER_COLORS) + 1], 0.9)
			end
		end
		-- Top beam, braces and a little copper-capped roof.
		part({ Size = Vector3.new(46, 1.6, 1.8), CFrame = frame * CFrame.new(0, 19.4, 0), Material = M.Wood, Color = vary(COL.timber) })
		part({ Size = Vector3.new(42, 0.8, 1.2), CFrame = frame * CFrame.new(0, 17.6, 0), Material = M.Wood, Color = vary(COL.oak), decor = true })
		for _, s in { -1, 1 } do
			beam((frame * CFrame.new(s * 20, 15.4, 0)).Position, (frame * CFrame.new(s * 16.6, 18.8, 0)).Position, { Width = 0.8, Thickness = 0.8, Material = M.Wood, Color = vary(COL.oak), decor = true })
			part({ Size = Vector3.new(48, 0.35, 2.4), CFrame = frame * CFrame.new(0, 20.7, s * 1.0) * CFrame.Angles(s * math.rad(30), 0, 0), Material = M.Slate, Color = vary(COL.slate), decor = true })
		end
		part({ Size = Vector3.new(48.4, 0.5, 0.6), CFrame = frame * CFrame.new(0, 21.35, 0), Material = M.Metal, Color = COL.copper, decor = true })
		-- Hanging sign.
		for _, x in { -4.5, 4.5 } do
			cyl({ Height = 1.6, Diameter = 0.12, CFrame = frame * CFrame.new(x, 17.4, 0), Material = M.Metal, Color = COL.iron, decor = true })
		end
		local sign = part({ Name = "GateSign", Size = Vector3.new(12, 2.8, 0.35), CFrame = frame * CFrame.new(0, 15.2, 0), Material = M.Wood, Color = rgb(64, 96, 70), decor = true })
		surfaceText(sign, Enum.NormalId.Front, "Farmerville Square", { maxSize = 80 })
		surfaceText(sign, Enum.NormalId.Back, "Farmerville Square", { maxSize = 80 })
		for _, y in { 1.3, -1.3 } do
			part({ Size = Vector3.new(12.2, 0.18, 0.45), CFrame = frame * CFrame.new(0, 15.2 + y, 0), Material = M.Metal, Color = COL.gold, decor = true })
		end
		-- One lantern hanging from the beam beside the sign.
		lantern(frame * CFrame.new(9.5, 18.4, 0), 0.9, true)
		cyl({ Height = 0.8, Diameter = 0.12, CFrame = frame * CFrame.new(9.5, 18.6, 0), Material = M.Metal, Color = COL.iron, decor = true })
	end)
end

-- Clock tower landmark. pos = ground centre.
local function clockTower(pos: Vector3)
	local g = group("ClockTower")
	into(g, function()
		local b = CFrame.new(pos)
		part({ Size = Vector3.new(17, 2, 17), CFrame = b * CFrame.new(0, 1, 0), Material = M.Granite, Color = vary(COL.granite) })
		part({ Size = Vector3.new(13, 30, 13), CFrame = b * CFrame.new(0, 17, 0), Material = M.Cobblestone, Color = vary(COL.stone) })
		-- Limestone quoins up the corners.
		for _, c in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
			for i = 0, 6 do
				local long = i % 2 == 0
				local size = long and Vector3.new(2.6, 1.8, 1.4) or Vector3.new(1.4, 1.8, 2.6)
				local off = long and Vector3.new(c[1] * 5.6, 0, c[2] * 6.15) or Vector3.new(c[1] * 6.15, 0, c[2] * 5.6)
				part({ Size = size, CFrame = b * CFrame.new(off.X, 3.4 + i * 4.2, off.Z), Material = M.Limestone, Color = vary(COL.lime), decor = true })
			end
		end
		-- Arched door facing the pavilion side (+X / +Z faces get doors).
		for _, face in { { 0, 1 }, { 1, 0 } } do
			local fcf = b * CFrame.lookAt(Vector3.zero, Vector3.new(face[1], 0, face[2]))
			part({ Size = Vector3.new(4.0, 6.0, 0.3), CFrame = fcf * CFrame.new(0, 5.0, -6.6), Material = M.WoodPlanks, Color = vary(COL.timber) })
			cyl({ Height = 0.3, Diameter = 4.0, CFrame = fcf * CFrame.new(0, 8.0, -6.6) * CFrame.Angles(PI / 2, 0, 0), Material = M.WoodPlanks, Color = vary(COL.timber), decor = true })
			part({ Size = Vector3.new(5.0, 0.5, 0.6), CFrame = fcf * CFrame.new(0, 1.85, -6.7), Material = M.Limestone, Color = vary(COL.lime), decor = true })
			part({ Size = Vector3.new(0.2, 0.6, 0.2), CFrame = fcf * CFrame.new(1.2, 5.0, -6.8), Material = M.Metal, Color = COL.iron, decor = true })
		end
		part({ Size = Vector3.new(14.4, 0.9, 14.4), CFrame = b * CFrame.new(0, 32.4, 0), Material = M.Limestone, Color = vary(COL.lime) })
		-- Timber-framed clock stage.
		part({ Size = Vector3.new(12, 10, 12), CFrame = b * CFrame.new(0, 37.9, 0), Material = M.Plaster, Color = vary(COL.plaster) })
		for _, c in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
			part({ Size = Vector3.new(1.0, 10, 1.0), CFrame = b * CFrame.new(c[1] * 5.8, 37.9, c[2] * 5.8), Material = M.Wood, Color = vary(COL.timber), decor = true })
		end
		for f = 0, 3 do
			local a = f * PI / 2
			local fcf = b * CFrame.Angles(0, a, 0)
			-- fcf local +Z is this face's outward normal.
			part({ Size = Vector3.new(11.6, 0.6, 0.4), CFrame = fcf * CFrame.new(0, 33.4, 6.05), Material = M.Wood, Color = vary(COL.timber), decor = true })
			part({ Size = Vector3.new(11.6, 0.6, 0.4), CFrame = fcf * CFrame.new(0, 42.4, 6.05), Material = M.Wood, Color = vary(COL.timber), decor = true })
			local center = fcf * CFrame.new(0, 37.9, 6.1)
			cyl({ Height = 0.3, Diameter = 8.8, CFrame = center * CFrame.Angles(PI / 2, 0, 0), Material = M.Metal, Color = COL.gold, decor = true })
			cyl({ Height = 0.3, Diameter = 8.0, CFrame = center * CFrame.new(0, 0, 0.12) * CFrame.Angles(PI / 2, 0, 0), Material = M.SmoothPlastic, Color = rgb(244, 236, 216), decor = true })
			for h = 0, 11 do
				local ha = h * PI / 6
				local long = h % 3 == 0
				part({
					Size = Vector3.new(0.25, long and 1.0 or 0.6, 0.08),
					CFrame = center * CFrame.new(math.sin(ha) * 3.4, math.cos(ha) * 3.4, 0.3) * CFrame.Angles(0, 0, -ha),
					Material = M.Metal,
					Color = COL.iron,
					decor = true,
				})
			end
			-- Hands at ten past ten.
			local hh, mh = math.rad(-305), math.rad(-60)
			part({ Size = Vector3.new(0.3, 2.2, 0.08), CFrame = center * CFrame.new(0, 0, 0.36) * CFrame.Angles(0, 0, hh) * CFrame.new(0, 1.0, 0), Material = M.Metal, Color = COL.iron, decor = true })
			part({ Size = Vector3.new(0.2, 3.1, 0.08), CFrame = center * CFrame.new(0, 0, 0.4) * CFrame.Angles(0, 0, mh) * CFrame.new(0, 1.4, 0), Material = M.Metal, Color = COL.iron, decor = true })
			cyl({ Height = 0.2, Diameter = 0.5, CFrame = center * CFrame.new(0, 0, 0.45) * CFrame.Angles(PI / 2, 0, 0), Material = M.Metal, Color = COL.gold, decor = true })
		end
		part({ Size = Vector3.new(13.8, 0.9, 13.8), CFrame = b * CFrame.new(0, 43.35, 0), Material = M.Wood, Color = vary(COL.timber) })
		-- Open belfry with a bronze bell.
		for _, c in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
			part({ Size = Vector3.new(1.4, 8.6, 1.4), CFrame = b * CFrame.new(c[1] * 5.6, 48.1, c[2] * 5.6), Material = M.Wood, Color = vary(COL.timber) })
		end
		for f = 0, 3 do
			local fcf = b * CFrame.Angles(0, f * PI / 2, 0)
			part({ Size = Vector3.new(10, 0.4, 0.4), CFrame = fcf * CFrame.new(0, 46.0, 5.6), Material = M.Wood, Color = vary(COL.oak), decor = true })
			for i = -2, 2 do
				part({ Size = Vector3.new(0.3, 2.0, 0.3), CFrame = fcf * CFrame.new(i * 1.9, 44.9, 5.6), Material = M.Wood, Color = vary(COL.oak), decor = true })
			end
			beam((fcf * CFrame.new(-4.9, 50.2, 5.6)).Position, (fcf * CFrame.new(-2.8, 52.2, 5.6)).Position, { Width = 0.6, Thickness = 0.6, Material = M.Wood, Color = vary(COL.oak), decor = true })
			beam((fcf * CFrame.new(4.9, 50.2, 5.6)).Position, (fcf * CFrame.new(2.8, 52.2, 5.6)).Position, { Width = 0.6, Thickness = 0.6, Material = M.Wood, Color = vary(COL.oak), decor = true })
		end
		part({ Size = Vector3.new(10, 0.6, 0.8), CFrame = b * CFrame.new(0, 51.6, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
		ball({ Diameter = 3.4, CFrame = b * CFrame.new(0, 49.6, 0), Material = M.Metal, Color = rgb(176, 132, 70), decor = true })
		cyl({ Height = 1.0, Diameter = 3.9, CFrame = b * CFrame.new(0, 48.4, 0), Material = M.Metal, Color = rgb(168, 124, 64), decor = true })
		local bellGlow = part({ Name = "BelfryGlow", Size = Vector3.new(1, 1, 1), CFrame = b * CFrame.new(0, 46.5, 0), Transparency = 1, decor = true })
		pointLight(bellGlow, 16, 0.8)
		part({ Size = Vector3.new(14.2, 0.9, 14.2), CFrame = b * CFrame.new(0, 52.85, 0), Material = M.Wood, Color = vary(COL.timber) })
		-- Steep slate spire with copper hips and a weathervane.
		polyRoof({
			n = 4,
			center = pos,
			angle0 = 0,
			aOut = 7.6,
			aIn = 0.6,
			yOut = 53.3,
			pitch = math.rad(64),
			spacing = 2.0,
			thick = 0.35,
			color = COL.slate,
			material = M.Slate,
			hipWidth = 1.5,
			fascia = true,
			hipEnds = true,
		})
		local spireTop = 53.3 + 7.0 * math.tan(math.rad(64))
		ball({ Diameter = 1.4, CFrame = b * CFrame.new(0, spireTop + 0.6, 0), Material = M.Foil, Color = COL.gold, decor = true })
		cyl({ Height = 4.0, Diameter = 0.25, CFrame = b * CFrame.new(0, spireTop + 2.6, 0), Material = M.Metal, Color = COL.gold, decor = true })
		part({ Size = Vector3.new(3.2, 0.12, 0.12), CFrame = b * CFrame.new(0, spireTop + 3.4, 0), Material = M.Metal, Color = COL.gold, decor = true })
		part({ Size = Vector3.new(0.12, 0.12, 3.2), CFrame = b * CFrame.new(0, spireTop + 3.4, 0), Material = M.Metal, Color = COL.gold, decor = true })
		wedge({ Size = Vector3.new(0.08, 1.0, 1.8), CFrame = b * CFrame.new(0, spireTop + 4.2, 0.4), Material = M.Metal, Color = COL.gold, decor = true })
	end)
end

local function buildGarden(sx: number, sz: number, feature: string)
	local g = group(string.format("Garden_%s%s", sz < 0 and "N" or "S", sx < 0 and "W" or "E"))
	into(g, function()
		local function W(u: number, v: number, y: number?): Vector3
			return Vector3.new(sx * u, y or 0, sz * v)
		end
		-- Hedge border with gaps for the gravel cross paths.
		local lo, hi = GARDEN_MIN + 1.6, GARDEN_MAX - 1.6
		local gap0, gap1 = GARDEN_C - 6, GARDEN_C + 6
		for _, fixed in { lo, hi } do
			hedgeRun(W(lo, fixed), W(gap0, fixed), 3.0, 4.2)
			hedgeRun(W(gap1, fixed), W(hi, fixed), 3.0, 4.2)
			hedgeRun(W(fixed, lo), W(fixed, gap0), 3.0, 4.2)
			hedgeRun(W(fixed, gap1), W(fixed, hi), 3.0, 4.2)
			for _, gp in { gap0 - 1.2, gap1 + 1.2 } do
				topiaryPost(W(gp, fixed))
				topiaryPost(W(fixed, gp))
			end
		end
		-- Four flowerbeds, one in each sub-square.
		local palettes = {
			{ FLOWER_COLORS[1], FLOWER_COLORS[4], FLOWER_COLORS[7] },
			{ FLOWER_COLORS[3], FLOWER_COLORS[6], FLOWER_COLORS[4] },
			{ FLOWER_COLORS[2], FLOWER_COLORS[5], FLOWER_COLORS[1] },
			{ FLOWER_COLORS[7], FLOWER_COLORS[3], FLOWER_COLORS[2] },
		}
		local i = 0
		for _, du in { -1, 1 } do
			for _, dv in { -1, 1 } do
				i += 1
				flowerBed(W(GARDEN_C + du * 40, GARDEN_C + dv * 40), 18, palettes[i])
			end
		end
		-- Centre feature on the gravel court.
		local c = W(GARDEN_C, GARDEN_C)
		if feature == "clock" then
			clockTower(c)
		elseif feature == "well" then
			well(c)
		else
			ornamentalTree(c, 1.5, true, true)
		end
		-- Two benches on the court, facing the feature.
		for _, d in { { 1, 0 }, { 0, 1 } } do
			local p = W(GARDEN_C - d[1] * 14, GARDEN_C - d[2] * 14)
			if feature == "clock" then
				p = W(GARDEN_C - d[1] * 15, GARDEN_C - d[2] * 15)
			end
			-- Offset sideways so the cross path stays clear.
			local side = Vector3.new(d[2] * sx, 0, d[1] * sz) * 7
			bench(CFrame.lookAt(p + side, c + side))
		end
	end)
end

local function buildPlaza(model: Model)
	local plaza = group("Plaza", model)
	into(plaza, function()
		paveTerrain()

		local paving = group("Paving")
		into(paving, function()
			buildPavingRing()
			buildBands()
			-- Welcome medallion around the spawn point.
			local sp = WorldLayout.SPAWN_CFRAME.Position
			local spawnC = Vector3.new(sp.X, 0, sp.Z)
			local n = 20
			for i = 0, n - 1 do
				local a = (i + 0.5) * 2 * PI / n
				part({ Size = Vector3.new(2 * 9 * math.tan(PI / n) + 0.2, 0.36, 1.6), CFrame = CFrame.new(spawnC + polar(a, 9, -0.06)) * CFrame.Angles(0, a, 0), Material = M.Granite, Color = vary(rgb(104, 100, 96)), CastShadow = false })
			end
			for i = 0, 3 do
				local a = i * PI / 2
				part({ Size = Vector3.new(1.0, 0.36, 3.2), CFrame = CFrame.new(spawnC + polar(a, 11.4, -0.04)) * CFrame.Angles(0, a, 0), Material = M.Metal, Color = COL.gold, CastShadow = false })
			end
		end)

		-- Urn planters at the pavilion's outer corners.
		local furniture = group("Furniture")
		into(furniture, function()
			for k = 1, 8 do
				urnPlanter(polar(vertexAngle(k), 77, 0))
			end
			-- Benches on the flagstone ring facing the pavilion, and a tree on each diagonal.
			for q = 0, 3 do
				local base = q * PI / 2
				for _, off in { 0.6, 0.97 } do
					local a = base + off
					local p = polar(a, 120, 0)
					bench(CFrame.lookAt(p, Vector3.new(0, 0, 0)))
				end
				ornamentalTree(polar(base + PI / 4, 126, 0), 1.15, false, true)
			end
			-- Notice board beside the south avenue, facing the walkway near spawn.
			noticeBoard(CFrame.lookAt(Vector3.new(-26, 0, 122), Vector3.new(0, 0, 122)))
			-- Barrels and crates by the stalls' outside corners.
			barrel(CFrame.new(polar(vertexAngle(4), 82, 0) + Vector3.new(3, 0, 0)), 1)
			barrel(CFrame.new(polar(vertexAngle(6), 82, 0) + Vector3.new(-3, 0, 0)), 1)
		end)

		-- Lamp posts: ring around the pavilion and along the avenues.
		local lamps = group("Lamps")
		into(lamps, function()
			for k = 1, 8 do
				lampPost(polar(vertexAngle(k), 114, 0), false)
			end
			for _, axis in { "x", "z" } do
				for _, s in { -1, 1 } do
					for _, side in { -1, 1 } do
						for _, d in { 180, 250 } do
							local pos = axis == "x" and Vector3.new(s * d, 0, side * (AVENUE_HALF + 3)) or Vector3.new(side * (AVENUE_HALF + 3), 0, s * d)
							lampPost(pos, true)
						end
					end
				end
			end
		end)

		-- Trees lining the avenues.
		local trees = group("Trees")
		into(trees, function()
			for _, axis in { "x", "z" } do
				for _, s in { -1, 1 } do
					for _, side in { -1, 1 } do
						for _, d in { 148, 212, 276 } do
							local lat = side * (AVENUE_HALF + 12)
							local pos = axis == "x" and Vector3.new(s * d, 0, lat) or Vector3.new(lat, 0, s * d)
							ornamentalTree(pos, 1.0, false, true)
						end
					end
				end
			end
		end)

		-- Four walled gardens.
		buildGarden(-1, -1, "clock") -- NW: clock tower
		buildGarden(1, -1, "tree") -- NE: blossom tree
		buildGarden(1, 1, "well") -- SE: well
		buildGarden(-1, 1, "tree") -- SW: blossom tree

		-- Decorative entrances where the village paths enter.
		local ent = group("Entrances")
		into(ent, function()
			local d = HALF - 7
			for _, p in { Vector3.new(0, 0, d), Vector3.new(0, 0, -d), Vector3.new(d, 0, 0), Vector3.new(-d, 0, 0) } do
				entrance(CFrame.lookAt(p, Vector3.zero))
			end
		end)
	end)
end

-------------------------------------------------------------------------------
-- Entry point
-------------------------------------------------------------------------------

function Pavilion.build(parent: Instance): Model
	lightCount = 0
	local model = Build.model("Pavilion")
	model:SetAttribute("BayFacing", "1=S,2=SW,3=W,4=NW,5=N,6=NE,7=E,8=SE")

	local structure = group("Structure", model)
	buildPlatform(structure)
	buildColumns(structure)
	buildRoof(structure)
	buildLights(structure)
	buildFountain(model)

	local stalls = Build.folder("Stalls", model)
	local npcs = Build.folder("NPCs", model)
	for _, shop in Shops do
		local k = shop.stall
		into(model, function()
			buildStall(k, shop, stalls)
		end)
		local ok, err = pcall(buildNPC, k, shop, npcs)
		if not ok then
			warn("[Pavilion] NPC failed for", shop.id, err)
		end
	end

	buildPlaza(model)

	-- The pavilion is built around the origin; move it if the layout says otherwise.
	local c = WorldLayout.PAVILION_CENTER
	model.WorldPivot = CFrame.new(0, 0, 0)
	if c.Magnitude > 0.01 then
		model:PivotTo(CFrame.new(c))
	end
	model:SetAttribute("LightCount", lightCount)
	model.Parent = parent
	return model
end

return Pavilion
