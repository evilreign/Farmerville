-- Market.luau
-- Builds the farmers market in the middle of Farmerville: a cosy open-air
-- square with a soft stone fountain, eight timber market stalls with striped
-- canopies (one per shop in Config/Shops.luau, two of them "coming soon"),
-- shopkeeper NPCs with shop prompts, string lights and bunting across the
-- walkways, cafe tables, flower carts, hay bales and a few blossom trees.
--
-- Usage (server):  require(script.Parent.Market).build(workspace)
--
-- Layout (top view, +X east, +Z south, origin = market centre):
--   * Everything lives inside WorldLayout.MARKET_INNER_RADIUS (87) except the
--     terrain lane ring painted by the terrain worker.
--   * Fountain at the centre (rim radius ~10), benches and flower tubs at r ~17.
--   * Eight stalls on a ring of radius 48, each facing the centre. Stall k sits
--     at angle 22.5 - (k - 1) * 45 degrees, where angle = atan2(x, z) (0 = south,
--     towards spawn; -90 = west). Stall 1 is just right of the south entrance
--     as seen from spawn, then clockwise seen from above.
--   * Eight open walkways at the multiples of 45 degrees (between the stalls)
--     lead from the lane to the fountain; string lights and bunting hang
--     across each walkway between the neighbouring stalls' front posts.
--   * Behind each stall (r 56..86) a themed cluster: trees, cafe tables,
--     flower carts, hay bales, barrels, bushes and flower beds.
--
-- Output instances (inside Model "Market"):
--   Stalls     Folder of Models "Stall_<shopId>" (attribute ShopId)
--   NPCs       Folder of NPC Models (attribute ShopId; HumanoidRootPart has a
--              ProximityPrompt "ShopPrompt" with attribute ShopId)
--   ShopSpots  Folder of invisible Parts named by shop id (attribute ShopId),
--              on the ground ~8 studs in front of each counter, LookVector
--              pointing at the NPC. Used for teleporting players to shops.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Build = require(Shared.Util.Build)
local WorldLayout = require(Shared.Config.WorldLayout)
local Shops = require(Shared.Config.Shops)

local Market = {}

-------------------------------------------------------------------------------
-- Constants and palette (docs/ART_STYLE.md)
-------------------------------------------------------------------------------

local PI = math.pi
local M = Enum.Material

local INNER_R = WorldLayout.MARKET_INNER_RADIUS -- 87
local STALL_R = 48
local MAX_LIGHTS = 22

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

local COL = {
	leafLight = rgb(150, 205, 80),
	leafMid = rgb(104, 172, 64),
	leafDeep = rgb(62, 124, 52),
	autumn = rgb(240, 150, 50),
	autumnDeep = rgb(226, 110, 40),
	blossom = rgb(246, 186, 206),
	blossomDeep = rgb(226, 150, 182),
	trunk = rgb(120, 86, 64),
	timber = rgb(176, 128, 86),
	timberDark = rgb(146, 104, 70),
	timberLight = rgb(198, 156, 112),
	cream = rgb(244, 236, 214),
	barnRed = rgb(196, 82, 64),
	roofBlue = rgb(104, 120, 150),
	terracotta = rgb(214, 120, 82),
	rock = rgb(150, 150, 176),
	rockLight = rgb(186, 184, 204),
	stoneCream = rgb(222, 214, 200),
	moss = rgb(120, 180, 70),
	sand = rgb(214, 190, 146),
	water = rgb(92, 170, 196),
	waterLight = rgb(170, 220, 236),
	lamp = rgb(255, 214, 150),
	straw = rgb(230, 198, 120),
	burlap = rgb(200, 172, 128),
	metal = rgb(120, 128, 140),
	metalDark = rgb(92, 98, 110),
	signGreen = rgb(60, 104, 76),
	signText = rgb(46, 66, 52),
	soil = rgb(128, 96, 70),
	gold = rgb(226, 186, 96),
}

local FLOWERS = {
	rgb(246, 150, 170), -- rose pink
	rgb(250, 214, 96), -- buttercup
	rgb(186, 150, 226), -- lavender
	rgb(250, 246, 236), -- white
	rgb(250, 170, 110), -- apricot
	rgb(140, 170, 236), -- cornflower
	rgb(236, 110, 110), -- poppy
}

local SIGN_FONT = Enum.Font.FredokaOne

-------------------------------------------------------------------------------
-- Build helpers. Parts go into `cur` unless props.Parent is given.
-------------------------------------------------------------------------------

local rng = Random.new(20261220)
local cur: Instance = workspace
local lightCount = 0

local function vary(c: Color3, h: number?, s: number?, v: number?): Color3
	return Build.vary(c, rng, h or 0.012, s or 0.05, v or 0.06)
end

local function jit(deg: number): number
	return math.rad(rng:NextNumber(-deg, deg))
end

local function pick<T>(list: { T }): T
	return list[rng:NextInteger(1, #list)]
end

local function prep(props: { [string]: any }): { [string]: any }
	if props.Parent == nil then
		props.Parent = cur
	end
	Build.throttle(300)
	return props
end

local function part(props: { [string]: any }): Part
	return Build.part(prep(props))
end

local function wedge(props: { [string]: any }): WedgePart
	return Build.wedge(prep(props))
end

local function ball(props: { [string]: any }): Part
	return Build.ball(prep(props))
end

local function cyl(props: { [string]: any }): Part
	return Build.cylinder(prep(props))
end

local function cylBetween(a: Vector3, b: Vector3, d: number, props: { [string]: any }): Part
	return Build.cylinderBetween(a, b, d, prep(props))
end

local function beam(a: Vector3, b: Vector3, props: { [string]: any }, up: Vector3?): Part
	return Build.beam(a, b, prep(props), up)
end

local function group(name: string, parent: Instance?): Model
	return Build.model(name, parent or cur)
end

-- Runs fn with `cur` set to container.
local function into(container: Instance, fn: () -> ())
	local prev = cur
	cur = container
	fn()
	cur = prev
end

local function pointLight(p: BasePart, range: number, brightness: number)
	if lightCount >= MAX_LIGHTS then
		return
	end
	lightCount += 1
	Build.light(p, "Point", { Range = range, Brightness = brightness, Color = COL.lamp, Shadows = false })
end

-- Point on the ground at a polar angle (radians, atan2(x, z) convention).
local function polar(angle: number, r: number, y: number?): Vector3
	return Vector3.new(math.sin(angle) * r, y or 0, math.cos(angle) * r)
end

-- Upright CFrame at pos facing a target (horizontal).
local function facing(pos: Vector3, target: Vector3): CFrame
	local t = Vector3.new(target.X, pos.Y, target.Z)
	return CFrame.lookAt(pos, t)
end

local function pastel(c: Color3): Color3
	return c:Lerp(COL.cream, 0.42)
end

local function surfaceText(p: BasePart, face: Enum.NormalId, text: string, color: Color3, opts: { [string]: any }?)
	local o = opts or {}
	local gui = Instance.new("SurfaceGui")
	gui.Name = "Text_" .. face.Name
	gui.Face = face
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = o.ppu or 50
	gui.LightInfluence = 0.6
	gui.MaxDistance = 140
	gui.ClipsDescendants = true
	local label = Instance.new("TextLabel")
	label.Name = "Label"
	label.BackgroundTransparency = 1
	label.Size = UDim2.fromScale(1, 1)
	label.FontFace = Font.fromEnum(o.font or SIGN_FONT)
	label.Text = text
	label.TextScaled = true
	label.TextWrapped = true
	label.TextColor3 = color
	label.TextStrokeTransparency = 1
	label.TextXAlignment = Enum.TextXAlignment.Center
	label.TextYAlignment = Enum.TextYAlignment.Center
	local pad = Instance.new("UIPadding")
	pad.PaddingLeft = UDim.new(0.06, 0)
	pad.PaddingRight = UDim.new(0.06, 0)
	pad.PaddingTop = UDim.new(o.padY or 0.14, 0)
	pad.PaddingBottom = UDim.new(o.padY or 0.14, 0)
	pad.Parent = label
	local limit = Instance.new("UITextSizeConstraint")
	limit.MaxTextSize = o.maxSize or 80
	limit.Parent = label
	label.Parent = gui
	gui.Parent = p
	return gui
end

-------------------------------------------------------------------------------
-- Small soft props (all take a ground CFrame `base` unless noted)
-------------------------------------------------------------------------------

-- A round bush made of overlapping balls.
local function bush(base: Vector3, s: number, tint: Color3?)
	local n = rng:NextInteger(3, 5)
	for i = 1, n do
		local a = rng:NextNumber(0, 2 * PI)
		local r = rng:NextNumber(0, 0.7) * s
		local d = rng:NextNumber(1.4, 2.1) * s
		local y = d * 0.36 + (i == n and 0.5 * s or 0)
		local c = i == n and COL.leafLight or (i == 1 and COL.leafDeep or COL.leafMid)
		if tint then
			c = c:Lerp(tint, 0.35)
		end
		ball({ Diameter = d, CFrame = CFrame.new(base + Vector3.new(math.cos(a) * r, y, math.sin(a) * r)), Color = vary(c), decor = true })
	end
end

-- A low leafy mound with a few blooms.
local function flowerClump(base: Vector3, color: Color3, s: number?)
	local k = s or 1
	ball({ Diameter = 1.3 * k, CFrame = CFrame.new(base + Vector3.new(0, 0.3 * k, 0)), Color = vary(COL.leafMid), decor = true })
	for i = 1, 3 do
		local a = i * 2 * PI / 3 + jit(30)
		ball({
			Diameter = 0.46 * k,
			CFrame = CFrame.new(base + Vector3.new(math.cos(a) * 0.45 * k, 0.75 * k, math.sin(a) * 0.45 * k)),
			Color = vary(color, 0.01, 0.06, 0.05),
			decor = true,
		})
	end
end

local function flowerPatch(center: Vector3, radius: number, count: number)
	for _ = 1, count do
		local a = rng:NextNumber(0, 2 * PI)
		local r = math.sqrt(rng:NextNumber()) * radius
		flowerClump(center + Vector3.new(math.cos(a) * r, 0, math.sin(a) * r), pick(FLOWERS), rng:NextNumber(0.8, 1.15))
	end
end

-- Terracotta pot with a leafy top and blooms.
local function pottedFlowers(base: CFrame, s: number, color: Color3?)
	cyl({ Height = 0.9 * s, Diameter = 1.0 * s, CFrame = base * CFrame.new(0, 0.45 * s, 0), Material = M.Plaster, Color = vary(COL.terracotta), decor = true })
	cyl({ Height = 0.22 * s, Diameter = 1.2 * s, CFrame = base * CFrame.new(0, 0.86 * s, 0), Material = M.Plaster, Color = vary(COL.terracotta), decor = true })
	ball({ Diameter = 1.15 * s, CFrame = base * CFrame.new(0, 1.25 * s, 0), Color = vary(COL.leafMid), decor = true })
	local c = color or pick(FLOWERS)
	for i = 1, 4 do
		local a = i * PI / 2 + 0.4
		ball({ Diameter = 0.42 * s, CFrame = base * CFrame.new(math.cos(a) * 0.38 * s, 1.6 * s, math.sin(a) * 0.38 * s), Color = vary(c, 0.01, 0.05, 0.05), decor = true })
	end
end

local function crate(cf: CFrame, size: Vector3, tint: Color3?, produce: Color3?)
	local wood = tint or COL.timber
	part({ Size = size, CFrame = cf, Material = M.Wood, Color = vary(wood, 0.01, 0.04, 0.05), decor = true })
	-- Rounded slat rails on the two long faces.
	for _, z in { -1, 1 } do
		cyl({
			Height = size.X * 0.98,
			Diameter = size.Y * 0.22,
			CFrame = cf * CFrame.new(0, size.Y * 0.32, z * size.Z / 2) * CFrame.Angles(0, 0, PI / 2),
			Material = M.Wood,
			Color = vary(COL.timberLight, 0.01, 0.04, 0.05),
			decor = true,
		})
	end
	if produce then
		for i = -1, 1 do
			ball({
				Diameter = math.min(size.X / 3, size.Z) * 0.85,
				CFrame = cf * CFrame.new(i * size.X / 3.2, size.Y * 0.45, 0),
				Color = vary(produce, 0.02, 0.06, 0.06),
				decor = true,
			})
		end
	end
end

local function basket(base: CFrame, d: number, fill: Color3?)
	cyl({ Height = d * 0.5, Diameter = d, CFrame = base * CFrame.new(0, d * 0.25, 0), Material = M.Fabric, Color = vary(COL.straw, 0.01, 0.05, 0.05), decor = true })
	cyl({ Height = d * 0.1, Diameter = d * 1.08, CFrame = base * CFrame.new(0, d * 0.5, 0), Material = M.Fabric, Color = vary(COL.timberLight), decor = true })
	if fill then
		for i = 0, 2 do
			local a = i * 2 * PI / 3
			ball({ Diameter = d * 0.42, CFrame = base * CFrame.new(math.cos(a) * d * 0.18, d * 0.58, math.sin(a) * d * 0.18), Color = vary(fill, 0.02, 0.06, 0.06), decor = true })
		end
	end
	-- Arched handle.
	local p0 = (base * CFrame.new(-d * 0.45, d * 0.5, 0)).Position
	local p1 = (base * CFrame.new(-d * 0.25, d * 1.0, 0)).Position
	local p2 = (base * CFrame.new(d * 0.25, d * 1.0, 0)).Position
	local p3 = (base * CFrame.new(d * 0.45, d * 0.5, 0)).Position
	for _, seg in { { p0, p1 }, { p1, p2 }, { p2, p3 } } do
		cylBetween(seg[1], seg[2], d * 0.08, { Material = M.Fabric, Color = vary(COL.timberLight), decor = true })
	end
end

local function jar(base: CFrame, s: number, color: Color3)
	cyl({ Height = 0.8 * s, Diameter = 0.6 * s, CFrame = base * CFrame.new(0, 0.4 * s, 0), Material = M.Glass, Color = color, Transparency = 0.15, decor = true })
	cyl({ Height = 0.16 * s, Diameter = 0.64 * s, CFrame = base * CFrame.new(0, 0.86 * s, 0), Material = M.Fabric, Color = vary(COL.cream), decor = true })
end

local function barrel(base: CFrame, s: number, waterTop: boolean?)
	cyl({ Height = 2.4 * s, Diameter = 1.9 * s, CFrame = base * CFrame.new(0, 1.2 * s, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	cyl({ Height = 1.2 * s, Diameter = 2.1 * s, CFrame = base * CFrame.new(0, 1.2 * s, 0), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	for _, y in { 0.35, 2.05 } do
		cyl({ Height = 0.18 * s, Diameter = 2.0 * s, CFrame = base * CFrame.new(0, y * s, 0), Material = M.Metal, Color = COL.metalDark, decor = true })
	end
	if waterTop then
		cyl({ Height = 0.06, Diameter = 1.7 * s, CFrame = base * CFrame.new(0, 2.34 * s, 0), Material = M.Glass, Color = COL.water, Transparency = 0.25, decor = true })
	end
end

local function bucket(base: CFrame, s: number, waterTop: boolean)
	cyl({ Height = 1.2 * s, Diameter = 1.2 * s, CFrame = base * CFrame.new(0, 0.6 * s, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	cyl({ Height = 0.12 * s, Diameter = 1.28 * s, CFrame = base * CFrame.new(0, 1.0 * s, 0), Material = M.Metal, Color = COL.metal, decor = true })
	if waterTop then
		cyl({ Height = 0.05, Diameter = 1.05 * s, CFrame = base * CFrame.new(0, 1.12 * s, 0), Material = M.Glass, Color = COL.water, Transparency = 0.25, decor = true })
	end
	local a = (base * CFrame.new(-0.6 * s, 1.15 * s, 0)).Position
	local m = (base * CFrame.new(0, 1.85 * s, 0)).Position
	local b = (base * CFrame.new(0.6 * s, 1.15 * s, 0)).Position
	cylBetween(a, m, 0.08 * s, { Material = M.Metal, Color = COL.metal, decor = true })
	cylBetween(m, b, 0.08 * s, { Material = M.Metal, Color = COL.metal, decor = true })
end

local function sack(base: CFrame, s: number, color: Color3)
	cyl({ Height = 1.6 * s, Diameter = 1.5 * s, CFrame = base * CFrame.new(0, 0.8 * s, 0), Material = M.Fabric, Color = vary(color, 0.01, 0.05, 0.05), decor = true })
	ball({ Diameter = 1.5 * s, CFrame = base * CFrame.new(0, 1.55 * s, 0), Material = M.Fabric, Color = vary(color, 0.01, 0.05, 0.05), decor = true })
	cyl({ Height = 0.18 * s, Diameter = 0.55 * s, CFrame = base * CFrame.new(0, 2.25 * s, 0), Material = M.Fabric, Color = COL.timberDark, decor = true })
	ball({ Diameter = 0.6 * s, CFrame = base * CFrame.new(0, 2.45 * s, 0), Material = M.Fabric, Color = vary(color), decor = true })
end

-- Round hay bale lying on its side. base = ground point, axis along base's X.
local function roundBale(base: CFrame, d: number)
	local c = base * CFrame.new(0, d / 2, 0)
	cyl({ Height = d * 0.85, Diameter = d, CFrame = c * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = vary(COL.straw, 0.01, 0.05, 0.05) })
	for _, x in { -0.25, 0.25 } do
		cyl({ Height = d * 0.05, Diameter = d * 1.01, CFrame = c * CFrame.new(x * d, 0, 0) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = COL.timberLight, decor = true })
	end
	for _, x in { -1, 1 } do
		cyl({ Height = 0.06, Diameter = d * 0.6, CFrame = c * CFrame.new(x * d * 0.43, 0, 0) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = vary(COL.straw:Lerp(COL.cream, 0.3)), decor = true })
	end
end

local function lanternAt(top: CFrame, s: number, withLight: boolean): BasePart
	cylBetween(top.Position, (top * CFrame.new(0, -0.6 * s, 0)).Position, 0.06 * s, { Material = M.Metal, Color = COL.metalDark, decor = true })
	cyl({ Height = 0.25 * s, Diameter = 0.9 * s, CFrame = top * CFrame.new(0, -0.7 * s, 0), Material = M.Metal, Color = COL.metalDark, decor = true })
	ball({ Diameter = 0.45 * s, CFrame = top * CFrame.new(0, -0.55 * s, 0), Material = M.Metal, Color = COL.metalDark, decor = true })
	local glow = cyl({ Height = 1.0 * s, Diameter = 0.7 * s, CFrame = top * CFrame.new(0, -1.3 * s, 0), Material = M.Neon, Color = COL.lamp, Transparency = 0.1, decor = true })
	cyl({ Height = 0.2 * s, Diameter = 0.85 * s, CFrame = top * CFrame.new(0, -1.9 * s, 0), Material = M.Metal, Color = COL.metalDark, decor = true })
	if withLight then
		pointLight(glow, 14, 0.8)
	end
	return glow
end

-- A soft wooden bench. base = ground CFrame, bench faces base.LookVector.
local function bench(base: CFrame, len: number?)
	local L = len or 6
	for _, x in { -L / 2 + 0.6, L / 2 - 0.6 } do
		cyl({ Height = 1.5, Diameter = 0.75, CFrame = base * CFrame.new(x, 0.75, 0), Material = M.Limestone, Color = vary(COL.rockLight), decor = true })
	end
	for i = 0, 2 do
		part({ Size = Vector3.new(L, 0.22, 0.55), CFrame = base * CFrame.new(0, 1.6, -0.6 + i * 0.6), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	cyl({ Height = L, Diameter = 0.32, CFrame = base * CFrame.new(0, 1.6, -0.95) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	for _, x in { -L / 2 + 0.6, L / 2 - 0.6 } do
		cylBetween((base * CFrame.new(x, 1.6, 0.85)).Position, (base * CFrame.new(x, 3.2, 1.05)).Position, 0.3, { Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	end
	for _, y in { 2.3, 2.9 } do
		part({ Size = Vector3.new(L, 0.42, 0.16), CFrame = base * CFrame.new(0, y, 0.9 + (y - 1.6) * 0.12) * CFrame.Angles(math.rad(-7), 0, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	cyl({ Height = L + 0.2, Diameter = 0.3, CFrame = base * CFrame.new(0, 3.25, 1.07) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	part({ Name = "Seat", Size = Vector3.new(L, 1.7, 1.6), CFrame = base * CFrame.new(0, 0.85, 0), Transparency = 1, CanQuery = false, CastShadow = false })
end

-- A painterly tree: slender multi-stem trunk and a canopy of soft clumps.
local function tree(base: Vector3, s: number, kind: string)
	local g = group("Tree")
	into(g, function()
		local lightC, midC, deepC = COL.leafLight, COL.leafMid, COL.leafDeep
		if kind == "blossom" then
			lightC, midC, deepC = rgb(252, 210, 224), COL.blossom, COL.blossomDeep
		elseif kind == "autumn" then
			lightC, midC, deepC = rgb(250, 186, 80), COL.autumn, COL.autumnDeep
		end
		local crownC = base + Vector3.new(0, 12.5 * s, 0)
		-- Root flare.
		ball({ Diameter = 2.4 * s, CFrame = CFrame.new(base + Vector3.new(0, 0.2 * s, 0)), Color = vary(COL.trunk), Material = M.Wood, decor = true })
		local stems = rng:NextInteger(2, 3)
		local tops = {}
		local a0 = rng:NextNumber(0, 2 * PI)
		for i = 1, stems do
			local a = a0 + i * 2 * PI / stems + jit(20)
			local lean = Vector3.new(math.cos(a), 0, math.sin(a))
			local p = base + lean * 0.25 * s
			local pts = { p }
			local heights = { 3.5, 7, 10 }
			local spreads = { 0.6, 1.6, 2.9 }
			for j = 1, 3 do
				local bend = Vector3.new(math.cos(a + j * 0.35), 0, math.sin(a + j * 0.35))
				table.insert(pts, base + bend * spreads[j] * s + Vector3.new(0, heights[j] * s, 0))
			end
			local diam = { 1.15, 0.85, 0.6 }
			for j = 1, 3 do
				local seg = cylBetween(pts[j], pts[j + 1], diam[j] * s, { Material = M.Wood, Color = vary(COL.trunk), CanCollide = j == 1, CanQuery = false })
				seg.CastShadow = true
				ball({ Diameter = diam[j] * s * 1.02, CFrame = CFrame.new(pts[j + 1]), Material = M.Wood, Color = vary(COL.trunk), decor = true })
			end
			table.insert(tops, pts[4])
			-- Two thin branches reaching into the canopy.
			for b = 1, 2 do
				local ba = a + (b == 1 and 0.9 or -0.9)
				local tip = crownC + Vector3.new(math.cos(ba) * 5.2 * s, rng:NextNumber(-1.5, 1.5) * s, math.sin(ba) * 5.2 * s)
				cylBetween(pts[3], tip, 0.32 * s, { Material = M.Wood, Color = vary(COL.trunk), decor = true })
			end
		end
		-- Canopy: deep undersides, mid body, light sunlit tops.
		local clumps = 17
		for i = 1, clumps do
			local u = rng:NextNumber(0, 2 * PI)
			local v = rng:NextNumber(-0.55, 1)
			local rr = math.sqrt(1 - v * v)
			local off = Vector3.new(math.cos(u) * rr * 6.5 * s, v * 4.2 * s, math.sin(u) * rr * 6.5 * s)
			local d = rng:NextNumber(4.2, 6.4) * s
			local c = v < -0.1 and deepC or (v > 0.45 and lightC or midC)
			local clump = ball({ Diameter = d, CFrame = CFrame.new(crownC + off), Color = vary(c, 0.015, 0.05, 0.05), decor = true })
			if v > 0.2 then
				clump.CastShadow = true
			end
		end
		-- Inner core so there are no see-through holes, plus bright crown tops.
		ball({ Diameter = 10 * s, CFrame = CFrame.new(crownC), Color = vary(midC:Lerp(deepC, 0.5)), decor = true })
		for i = 1, 4 do
			local a = i * PI / 2 + jit(25)
			local top = ball({ Diameter = rng:NextNumber(3.6, 4.6) * s, CFrame = CFrame.new(crownC + Vector3.new(math.cos(a) * 2.6 * s, 4.4 * s, math.sin(a) * 2.6 * s)), Color = vary(lightC), decor = true })
			top.CastShadow = true
		end
	end)
	return g
end

-- Round stone planter (rim ring of soft segments) with a soil top.
local function roundPlanter(center: Vector3, radius: number, height: number)
	cyl({ Height = height, Diameter = radius * 2, CFrame = CFrame.new(center + Vector3.new(0, height / 2, 0)), Material = M.Limestone, Color = vary(COL.rock) })
	cyl({ Height = 0.1, Diameter = radius * 2 - 0.8, CFrame = CFrame.new(center + Vector3.new(0, height + 0.02, 0)), Material = M.Sand, Color = vary(COL.soil), decor = true })
	local segs = 14
	for i = 0, segs - 1 do
		local a0 = i * 2 * PI / segs
		local a1 = (i + 1) * 2 * PI / segs
		cylBetween(center + polar(a0, radius - 0.2, height), center + polar(a1, radius - 0.2, height), 0.75, { Material = M.Limestone, Color = vary(COL.rockLight, 0.01, 0.03, 0.04), decor = true })
	end
end

-------------------------------------------------------------------------------
-- Fountain (centre)
-------------------------------------------------------------------------------

local function waterDisc(y: number, d: number, h: number?)
	cyl({ Name = "Water", Height = h or 0.2, Diameter = d, CFrame = CFrame.new(0, y, 0), Material = M.Glass, Color = COL.water, Transparency = 0.3, Reflectance = 0.08, decor = true })
end

local function waterCurtain(r: number, yTop: number, yBottom: number, count: number)
	for i = 0, count - 1 do
		local a = i * 2 * PI / count
		part({
			Name = "Spill",
			Size = Vector3.new(2 * PI * r / count * 0.98, yTop - yBottom, 0.08),
			CFrame = CFrame.new(polar(a, r, (yTop + yBottom) / 2)) * CFrame.Angles(0, a, 0),
			Material = M.Glass,
			Color = COL.waterLight,
			Transparency = 0.55,
			decor = true,
		})
	end
end

-- Falling droplets around a bowl's rim (a cylinder-surface emitter).
local function dripRing(y: number, diameter: number, fall: number, rate: number)
	local p = cyl({ Name = "DripRing", Height = 0.2, Diameter = diameter, CFrame = CFrame.new(0, y, 0), Transparency = 1, decor = true })
	local e = Instance.new("ParticleEmitter")
	e.Name = "Drips"
	e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	e.Shape = Enum.ParticleEmitterShape.Cylinder
	e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Surface
	e.ShapeInOut = Enum.ParticleEmitterShapeInOut.Outward
	e.Rate = rate
	e.Lifetime = NumberRange.new(fall * 0.12, fall * 0.16)
	e.Speed = NumberRange.new(0.3, 0.6)
	e.Acceleration = Vector3.new(0, -18, 0)
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.22), NumberSequenceKeypoint.new(1, 0.1) })
	e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35), NumberSequenceKeypoint.new(1, 0.9) })
	e.Color = ColorSequence.new(rgb(225, 245, 252))
	e.LightEmission = 0.3
	e.Parent = p
end

local function buildFountain(model: Model)
	local g = group("Fountain", model)
	into(g, function()
		-- Low stone step ring and basin wall.
		cyl({ Height = 0.5, Diameter = 23, CFrame = CFrame.new(0, 0.25, 0), Material = M.Limestone, Color = vary(COL.stoneCream) })
		cyl({ Height = 1.9, Diameter = 20, CFrame = CFrame.new(0, 1.2, 0), Material = M.Limestone, Color = vary(COL.rock) })
		-- Soft rounded coping (a torus of short cylinders).
		local segs = 26
		for i = 0, segs - 1 do
			local a0 = i * 2 * PI / segs
			local a1 = (i + 1) * 2 * PI / segs
			cylBetween(polar(a0, 9.7, 2.15), polar(a1, 9.7, 2.15), 1.25, { Material = M.Limestone, Color = vary(COL.rockLight, 0.01, 0.03, 0.04), decor = true })
		end
		waterDisc(1.95, 18.6, 0.3)
		-- Lily pads and blossoms floating on the basin.
		for i = 1, 7 do
			local a = rng:NextNumber(0, 2 * PI)
			local r = rng:NextNumber(5.2, 8.2)
			cyl({ Height = 0.06, Diameter = rng:NextNumber(1.1, 1.7), CFrame = CFrame.new(polar(a, r, 2.13)), Color = vary(COL.leafMid), decor = true })
			if i % 2 == 1 then
				ball({ Diameter = 0.45, CFrame = CFrame.new(polar(a, r, 2.3)), Color = vary(COL.blossom), decor = true })
			end
		end
		-- Pedestal and lower bowl.
		cyl({ Height = 1.0, Diameter = 4.6, CFrame = CFrame.new(0, 2.4, 0), Material = M.Limestone, Color = vary(COL.rock) })
		cyl({ Height = 3.6, Diameter = 2.6, CFrame = CFrame.new(0, 4.6, 0), Material = M.Limestone, Color = vary(COL.stoneCream) })
		ball({ Diameter = 3.2, CFrame = CFrame.new(0, 4.0, 0), Material = M.Limestone, Color = vary(COL.stoneCream), decor = true })
		cyl({ Height = 0.6, Diameter = 4.2, CFrame = CFrame.new(0, 6.5, 0), Material = M.Limestone, Color = vary(COL.rockLight) })
		cyl({ Height = 0.8, Diameter = 8.6, CFrame = CFrame.new(0, 7.1, 0), Material = M.Limestone, Color = vary(COL.rockLight) })
		local bowlSegs = 16
		for i = 0, bowlSegs - 1 do
			local a0 = i * 2 * PI / bowlSegs
			local a1 = (i + 1) * 2 * PI / bowlSegs
			cylBetween(polar(a0, 4.3, 7.55), polar(a1, 4.3, 7.55), 0.6, { Material = M.Limestone, Color = vary(COL.rockLight, 0.01, 0.03, 0.04), decor = true })
		end
		waterDisc(7.55, 8.0, 0.12)
		waterCurtain(4.62, 7.5, 2.0, 16)
		dripRing(7.4, 9.4, 5.5, 18)
		-- Upper pedestal and bowl.
		cyl({ Height = 2.6, Diameter = 1.4, CFrame = CFrame.new(0, 8.8, 0), Material = M.Limestone, Color = vary(COL.stoneCream) })
		ball({ Diameter = 1.8, CFrame = CFrame.new(0, 8.4, 0), Material = M.Limestone, Color = vary(COL.stoneCream), decor = true })
		cyl({ Height = 0.6, Diameter = 4.6, CFrame = CFrame.new(0, 10.3, 0), Material = M.Limestone, Color = vary(COL.rockLight) })
		waterDisc(10.62, 4.1, 0.08)
		waterCurtain(2.42, 10.55, 7.6, 10)
		dripRing(10.4, 5.0, 3, 10)
		-- Finial with a soft upward spray.
		cyl({ Height = 0.9, Diameter = 0.8, CFrame = CFrame.new(0, 11.0, 0), Material = M.Limestone, Color = vary(COL.stoneCream), decor = true })
		local spout = ball({ Name = "Spout", Diameter = 1.1, CFrame = CFrame.new(0, 11.7, 0), Material = M.Limestone, Color = vary(COL.stoneCream), decor = true })
		local spray = Instance.new("ParticleEmitter")
		spray.Name = "Spray"
		spray.Texture = "rbxasset://textures/particles/sparkles_main.dds"
		spray.Rate = 16
		spray.Lifetime = NumberRange.new(0.8, 1.2)
		spray.Speed = NumberRange.new(5, 7)
		spray.SpreadAngle = Vector2.new(14, 14)
		spray.Acceleration = Vector3.new(0, -20, 0)
		spray.EmissionDirection = Enum.NormalId.Top
		spray.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.3), NumberSequenceKeypoint.new(1, 0.12) })
		spray.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.25), NumberSequenceKeypoint.new(1, 1) })
		spray.Color = ColorSequence.new(rgb(225, 245, 252))
		spray.LightEmission = 0.35
		spray.Parent = spout
		-- Gentle sparkle over the basin.
		local mistPart = part({ Name = "Sparkle", Size = Vector3.new(16, 0.2, 16), CFrame = CFrame.new(0, 2.3, 0), Transparency = 1, decor = true })
		local mist = Instance.new("ParticleEmitter")
		mist.Name = "Sparkle"
		mist.Texture = "rbxasset://textures/particles/sparkles_main.dds"
		mist.Rate = 5
		mist.Lifetime = NumberRange.new(0.8, 1.4)
		mist.Speed = NumberRange.new(0.3, 1.0)
		mist.EmissionDirection = Enum.NormalId.Top
		mist.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.15), NumberSequenceKeypoint.new(0.5, 0.35), NumberSequenceKeypoint.new(1, 0) })
		mist.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.4), NumberSequenceKeypoint.new(1, 1) })
		mist.Color = ColorSequence.new(rgb(240, 250, 255))
		mist.LightEmission = 0.5
		mist.Parent = mistPart
		local glow = part({ Name = "UnderGlow", Size = Vector3.new(1, 1, 1), CFrame = CFrame.new(0, 2.6, 0), Transparency = 1, decor = true })
		pointLight(glow, 16, 0.6)
		-- Soft planting ring around the step: small bushes and flowers.
		for i = 0, 11 do
			local a = i * 2 * PI / 12 + jit(6)
			if i % 2 == 0 then
				bush(polar(a, 12.3), 0.7)
			else
				flowerClump(polar(a, 12.2), pick(FLOWERS), 1.0)
			end
		end
	end)
end

-------------------------------------------------------------------------------
-- Stalls. Local frame: origin on the ground at the stall centre, -Z (the
-- frame's LookVector) faces the market centre (the customer side).
-------------------------------------------------------------------------------

local HALF_W = 7 -- stall half width (14 studs)
local POST_X = 6.6
local FRONT_POST_Z = -4.6
local BACK_POST_Z = 4.4
local COUNTER_Z = -3.0
local COUNTER_TOP = 3.4
local DECK_TOP = 0.4
local NPC_Z = -0.8
local SHELF_Z = 3.75
local SHELF_LEVELS = { 2.6, 4.5, 6.3 }

-- Canopy profile (z, y): back edge, crease, front edge.
local CANOPY = { { 5.2, 11.0 }, { -0.8, 10.35 }, { -5.8, 8.7 } }

local function canopyY(z: number): number
	if z >= CANOPY[2][1] then
		local t = (z - CANOPY[2][1]) / (CANOPY[1][1] - CANOPY[2][1])
		return CANOPY[2][2] + (CANOPY[1][2] - CANOPY[2][2]) * t
	end
	local t = (z - CANOPY[3][1]) / (CANOPY[2][1] - CANOPY[3][1])
	return CANOPY[3][2] + (CANOPY[2][2] - CANOPY[3][2]) * t
end

type LFn = (number, number, number) -> CFrame

local function stallFrame(L: LFn, shop: any)
	local wood = COL.timber
	-- Raised plank deck behind the counter for the shopkeeper.
	for i = 0, 4 do
		local z = -2.2 + i * 1.4
		part({ Size = Vector3.new(13.6, DECK_TOP, 1.36), CFrame = L(0, DECK_TOP / 2, z + 0.7), Material = M.Wood, Color = vary(COL.timberLight, 0.01, 0.04, 0.05) })
	end
	cyl({ Height = 13.8, Diameter = 0.5, CFrame = L(0, 0.22, -2.2) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = vary(COL.timberDark), decor = true })

	-- Rounded posts on stone footings with ball caps.
	for _, x in { -POST_X, POST_X } do
		for _, z in { FRONT_POST_Z, BACK_POST_Z } do
			local h = canopyY(z) - 0.15
			cyl({ Height = 0.55, Diameter = 1.35, CFrame = L(x, 0.27, z), Material = M.Limestone, Color = vary(COL.rock) })
			cyl({ Height = h, Diameter = 0.75, CFrame = L(x, h / 2, z), Material = M.Wood, Color = vary(wood) })
			ball({ Diameter = 0.95, CFrame = L(x, h, z), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
		end
		-- Side rails: a rounded beam from front to back post tops.
		cylBetween(L(x, canopyY(FRONT_POST_Z) - 0.5, FRONT_POST_Z).Position, L(x, canopyY(BACK_POST_Z) - 0.5, BACK_POST_Z).Position, 0.5, { Material = M.Wood, Color = vary(wood), decor = true })
	end
	-- Front and back rounded cross beams.
	for _, z in { FRONT_POST_Z, BACK_POST_Z } do
		cyl({ Height = POST_X * 2, Diameter = 0.55, CFrame = L(0, canopyY(z) - 0.45, z) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = vary(wood), decor = true })
	end

	-- Back wall: cream plaster panel framed in timber with a rounded top rail.
	part({ Size = Vector3.new(12.4, 7.4, 0.35), CFrame = L(0, DECK_TOP + 3.7, 4.65), Material = M.Plaster, Color = vary(COL.cream, 0.005, 0.02, 0.03) })
	cyl({ Height = 12.8, Diameter = 0.55, CFrame = L(0, DECK_TOP + 7.45, 4.65) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = vary(wood), decor = true })
	part({ Size = Vector3.new(12.6, 0.5, 0.5), CFrame = L(0, DECK_TOP + 0.25, 4.65), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	for _, x in { -3.2, 3.2 } do
		part({ Size = Vector3.new(0.4, 7.2, 0.5), CFrame = L(x, DECK_TOP + 3.7, 4.65), Material = M.Wood, Color = vary(wood), decor = true })
	end

	-- Shelves on the inside of the back wall.
	for _, y in SHELF_LEVELS do
		part({ Size = Vector3.new(11.6, 0.22, 1.1), CFrame = L(0, DECK_TOP + y, SHELF_Z + 0.15), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
		cyl({ Height = 11.6, Diameter = 0.24, CFrame = L(0, DECK_TOP + y, SHELF_Z - 0.4) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = vary(wood), decor = true })
	end

	-- Counter: timber body, pastel painted front with cream stripes, a thick
	-- top with a rounded front edge and rounded corner posts.
	local accentSoft = pastel(shop.accent)
	part({ Size = Vector3.new(11.4, 3.1, 1.4), CFrame = L(0, 1.55, COUNTER_Z), Material = M.Wood, Color = vary(wood) })
	part({ Size = Vector3.new(10.4, 2.3, 0.1), CFrame = L(0, 1.65, COUNTER_Z - 0.72), Material = M.SmoothPlastic, Color = accentSoft })
	for i = -2, 2 do
		part({ Size = Vector3.new(0.75, 2.3, 0.12), CFrame = L(i * 2.1, 1.65, COUNTER_Z - 0.73), Material = M.SmoothPlastic, Color = COL.cream, decor = true })
	end
	part({ Size = Vector3.new(11.8, 0.45, 1.7), CFrame = L(0, 0.22, COUNTER_Z), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	part({ Size = Vector3.new(12.0, 0.3, 2.0), CFrame = L(0, COUNTER_TOP - 0.15, COUNTER_Z), Material = M.Wood, Color = vary(COL.timberLight) })
	cyl({ Height = 12.0, Diameter = 0.42, CFrame = L(0, COUNTER_TOP - 0.17, COUNTER_Z - 1.0) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	for _, x in { -5.75, 5.75 } do
		cyl({ Height = 3.1, Diameter = 0.6, CFrame = L(x, 1.55, COUNTER_Z - 0.7), Material = M.Wood, Color = vary(wood), decor = true })
		ball({ Diameter = 0.55, CFrame = L(x, 3.1, COUNTER_Z - 0.7), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	end
end

-- Striped fabric canopy: curved (two-slope) stripes, soft rolled edges and a
-- scalloped valance along the front and sides.
local function stallCanopy(L: LFn, shop: any)
	local accentSoft = pastel(shop.accent)
	local stripes = 7
	local stripeW = (HALF_W * 2 + 0.6) / stripes
	for i = 0, stripes - 1 do
		local x = -HALF_W - 0.3 + stripeW * (i + 0.5)
		local c = (i % 2 == 0) and accentSoft or COL.cream
		local p0 = L(x, CANOPY[1][2], CANOPY[1][1]).Position
		local p1 = L(x, CANOPY[2][2], CANOPY[2][1]).Position
		local p2 = L(x, CANOPY[3][2], CANOPY[3][1]).Position
		local up = L(0, 0, 0).UpVector
		beam(p0, p1, { Width = stripeW + 0.02, Thickness = 0.2, Material = M.Fabric, Color = c, CanCollide = false, CanQuery = false }, up)
		beam(p1, p2, { Width = stripeW + 0.02, Thickness = 0.2, Material = M.Fabric, Color = c, CanCollide = false, CanQuery = false }, up)
	end
	-- Soft rolls along the back edge, the crease and the front edge.
	for j = 1, 3 do
		local z, y = CANOPY[j][1], CANOPY[j][2]
		cyl({ Height = HALF_W * 2 + 0.8, Diameter = j == 2 and 0.34 or 0.42, CFrame = L(0, y + 0.02, z) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = j == 2 and accentSoft or COL.cream, decor = true })
	end
	-- Rolled side edges.
	for _, x in { -HALF_W - 0.3, HALF_W + 0.3 } do
		for j = 1, 2 do
			cylBetween(L(x, CANOPY[j][2], CANOPY[j][1]).Position, L(x, CANOPY[j + 1][2], CANOPY[j + 1][1]).Position, 0.38, { Material = M.Fabric, Color = accentSoft, decor = true })
		end
	end
	-- Front valance strip with scallops.
	local fz, fy = CANOPY[3][1], CANOPY[3][2]
	part({ Size = Vector3.new(HALF_W * 2 + 0.6, 0.7, 0.12), CFrame = L(0, fy - 0.4, fz), Material = M.Fabric, Color = accentSoft, decor = true })
	local n = 14
	local step = (HALF_W * 2 + 0.6) / n
	for i = 0, n - 1 do
		local x = -HALF_W - 0.3 + step * (i + 0.5)
		cyl({
			Height = 0.08,
			Diameter = step * 0.98,
			CFrame = L(x, fy - 0.75, fz + 0.03) * CFrame.Angles(PI / 2, 0, 0),
			Material = M.Fabric,
			Color = (i % 2 == 0) and COL.cream or accentSoft,
			decor = true,
		})
	end
	-- Short side valances near the front.
	for _, x in { -HALF_W - 0.3, HALF_W + 0.3 } do
		for i = 0, 2 do
			local z = fz + 0.55 + i * 1.05
			local y = canopyY(z)
			cyl({
				Height = 0.08,
				Diameter = 1.0,
				CFrame = L(x, y - 0.35, z) * CFrame.Angles(0, 0, PI / 2),
				Material = M.Fabric,
				Color = (i % 2 == 0) and accentSoft or COL.cream,
				decor = true,
			})
		end
	end
end

-- Hanging sign board under the canopy front, and a matching sign on the back
-- wall facing the lane.
local function stallSigns(L: LFn, shop: any)
	local y = 6.75
	local z = FRONT_POST_Z - 0.05
	local board = part({ Name = "Sign", Size = Vector3.new(8.4, 1.7, 0.22), CFrame = L(0, y, z), Material = M.SmoothPlastic, Color = COL.cream, CanCollide = false })
	surfaceText(board, Enum.NormalId.Front, shop.title, COL.signText)
	surfaceText(board, Enum.NormalId.Back, shop.title, COL.signText)
	-- Deep green rounded frame.
	for _, dy in { -0.92, 0.92 } do
		cyl({ Height = 8.7, Diameter = 0.28, CFrame = L(0, y + dy, z) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = COL.signGreen, decor = true })
	end
	for _, dx in { -4.35, 4.35 } do
		cyl({ Height = 2.1, Diameter = 0.28, CFrame = L(dx, y, z), Material = M.Wood, Color = COL.signGreen, decor = true })
	end
	-- Short hangers up to the front beam.
	for _, dx in { -3.2, 3.2 } do
		cylBetween(L(dx, y + 0.95, z).Position, L(dx, canopyY(FRONT_POST_Z) - 0.5, FRONT_POST_Z).Position, 0.1, { Material = M.Metal, Color = COL.metalDark, decor = true })
	end

	-- Back sign (faces outwards, towards the lane).
	local back = part({
		Name = "BackSign",
		Size = Vector3.new(8.0, 1.6, 0.2),
		CFrame = L(0, DECK_TOP + 5.6, 4.95) * CFrame.Angles(0, PI, 0),
		Material = M.SmoothPlastic,
		Color = COL.signGreen,
		CanCollide = false,
	})
	surfaceText(back, Enum.NormalId.Front, shop.title, COL.cream)
	for _, dy in { -0.85, 0.85 } do
		cyl({ Height = 8.3, Diameter = 0.24, CFrame = L(0, DECK_TOP + 5.6 + dy, 4.98) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = COL.timberLight, decor = true })
	end
	-- Window box of flowers under the back sign.
	part({ Size = Vector3.new(7.0, 0.9, 1.0), CFrame = L(0, DECK_TOP + 2.2, 5.35), Material = M.Wood, Color = vary(pastel(shop.accent)) })
	for i = 0, 6 do
		local x = -3.0 + i
		ball({ Diameter = 1.0, CFrame = L(x, DECK_TOP + 2.85, 5.35), Color = vary(COL.leafMid), decor = true })
		ball({ Diameter = 0.45, CFrame = L(x + 0.2, DECK_TOP + 3.25, 5.2), Color = vary(FLOWERS[(i % #FLOWERS) + 1]), decor = true })
	end
end

local function shelfJars(L: LFn, colors: { Color3 }, count: number, level: number)
	local y = DECK_TOP + SHELF_LEVELS[level] + 0.11
	for i = 0, count - 1 do
		local x = -5.0 + i * (10.0 / math.max(count - 1, 1))
		jar(L(x, y, SHELF_Z + 0.15), rng:NextNumber(0.85, 1.15), vary(colors[(i % #colors) + 1]))
	end
end

local function shelfBoxes(L: LFn, colors: { Color3 }, count: number, level: number, mat: Enum.Material?)
	local y = DECK_TOP + SHELF_LEVELS[level] + 0.11
	for i = 0, count - 1 do
		local x = -5.0 + i * (10.0 / math.max(count - 1, 1))
		local h = rng:NextNumber(0.6, 1.1)
		part({ Size = Vector3.new(rng:NextNumber(0.8, 1.3), h, 0.8), CFrame = L(x, y + h / 2, SHELF_Z + 0.15) * CFrame.Angles(0, jit(8), 0), Material = mat or M.Wood, Color = vary(colors[(i % #colors) + 1]), decor = true })
	end
end

local function fenceSample(base: CFrame, style: string)
	if style == "picket" then
		for i = -2, 2 do
			part({ Size = Vector3.new(0.45, 2.8, 0.18), CFrame = base * CFrame.new(i * 0.75, 1.4, 0), Material = M.Wood, Color = vary(COL.cream, 0.005, 0.02, 0.03), decor = true })
			ball({ Diameter = 0.45, CFrame = base * CFrame.new(i * 0.75, 2.8, 0), Material = M.Wood, Color = vary(COL.cream, 0.005, 0.02, 0.03), decor = true })
		end
		for _, y in { 0.8, 2.0 } do
			cyl({ Height = 3.8, Diameter = 0.26, CFrame = base * CFrame.new(0, y, 0.16) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = vary(COL.cream), decor = true })
		end
	elseif style == "rail" then
		for _, x in { -1.9, 1.9 } do
			cyl({ Height = 3.2, Diameter = 0.55, CFrame = base * CFrame.new(x, 1.6, 0), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
			ball({ Diameter = 0.6, CFrame = base * CFrame.new(x, 3.2, 0), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
		end
		for _, y in { 1.1, 2.3 } do
			cyl({ Height = 3.8, Diameter = 0.34, CFrame = base * CFrame.new(0, y, 0) * CFrame.Angles(0, 0, PI / 2 + jit(2)), Material = M.Wood, Color = vary(COL.timber), decor = true })
		end
	else -- stone posts and rope
		for _, x in { -1.9, 1.9 } do
			cyl({ Height = 2.6, Diameter = 0.8, CFrame = base * CFrame.new(x, 1.3, 0), Material = M.Limestone, Color = vary(COL.rock), decor = true })
			ball({ Diameter = 0.9, CFrame = base * CFrame.new(x, 2.6, 0), Material = M.Limestone, Color = vary(COL.rockLight), decor = true })
		end
		local a = base * CFrame.new(-1.9, 2.2, 0)
		local m = base * CFrame.new(0, 1.6, 0)
		local b = base * CFrame.new(1.9, 2.2, 0)
		cylBetween(a.Position, m.Position, 0.2, { Material = M.Fabric, Color = COL.burlap, decor = true })
		cylBetween(m.Position, b.Position, 0.2, { Material = M.Fabric, Color = COL.burlap, decor = true })
	end
end

local function giftCrate(cf: CFrame, s: number, color: Color3)
	part({ Size = Vector3.new(s, s, s), CFrame = cf, Material = M.SmoothPlastic, Color = vary(color, 0.01, 0.04, 0.04), decor = true })
	part({ Size = Vector3.new(s * 1.02, s * 1.02, s * 0.18), CFrame = cf, Material = M.Fabric, Color = COL.cream, decor = true })
	part({ Size = Vector3.new(s * 0.18, s * 1.02, s * 1.02), CFrame = cf, Material = M.Fabric, Color = COL.cream, decor = true })
	for _, dx in { -1, 1 } do
		ball({ Diameter = s * 0.28, CFrame = cf * CFrame.new(dx * s * 0.12, s * 0.55, 0), Material = M.Fabric, Color = COL.cream, decor = true })
	end
end

local function trough(base: CFrame, len: number, withWater: boolean)
	part({ Size = Vector3.new(len, 1.2, 1.8), CFrame = base * CFrame.new(0, 0.85, 0), Material = M.Wood, Color = vary(COL.timber) })
	for _, z in { -0.9, 0.9 } do
		cyl({ Height = len + 0.1, Diameter = 0.3, CFrame = base * CFrame.new(0, 1.45, z) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	end
	for _, x in { -len / 2 + 0.4, len / 2 - 0.4 } do
		part({ Size = Vector3.new(0.4, 0.3, 2.1), CFrame = base * CFrame.new(x, 0.15, 0), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
		cyl({ Height = 0.14, Diameter = 1.95, CFrame = base * CFrame.new(x * 0.7, 0.85, 0) * CFrame.Angles(0, 0, PI / 2), Material = M.Metal, Color = COL.metal, decor = true })
	end
	if withWater then
		part({ Size = Vector3.new(len - 0.3, 0.08, 1.45), CFrame = base * CFrame.new(0, 1.42, 0), Material = M.Glass, Color = COL.water, Transparency = 0.25, decor = true })
	end
end

local function wheelbarrow(base: CFrame)
	local tray = base * CFrame.new(0, 1.5, 0)
	part({ Size = Vector3.new(2.0, 0.25, 2.4), CFrame = tray, Material = M.Metal, Color = COL.roofBlue })
	for _, x in { -1, 1 } do
		part({ Size = Vector3.new(0.2, 0.9, 2.4), CFrame = tray * CFrame.new(x * 1.0, 0.4, 0) * CFrame.Angles(0, 0, x * math.rad(12)), Material = M.Metal, Color = COL.roofBlue, decor = true })
	end
	wedge({ Size = Vector3.new(2.0, 0.9, 0.9), CFrame = tray * CFrame.new(0, 0.45, -1.6), Material = M.Metal, Color = COL.roofBlue, decor = true })
	part({ Size = Vector3.new(1.9, 0.2, 2.3), CFrame = tray * CFrame.new(0, 0.7, 0), Material = M.Sand, Color = vary(COL.rockLight), decor = true })
	cyl({ Height = 0.3, Diameter = 1.2, CFrame = base * CFrame.new(0, 0.6, -1.9) * CFrame.Angles(0, 0, PI / 2), Material = M.SmoothPlastic, Color = COL.metalDark, decor = true })
	cyl({ Height = 0.4, Diameter = 0.4, CFrame = base * CFrame.new(0, 0.6, -1.9) * CFrame.Angles(0, 0, PI / 2), Material = M.Metal, Color = COL.metal, decor = true })
	for _, x in { -0.75, 0.75 } do
		cylBetween((base * CFrame.new(x, 1.2, -1.6)).Position, (base * CFrame.new(x, 1.9, 2.6)).Position, 0.2, { Material = M.Wood, Color = vary(COL.timber), decor = true })
		cylBetween((base * CFrame.new(x, 1.3, 0.8)).Position, (base * CFrame.new(x, 0.05, 1.0)).Position, 0.18, { Material = M.Metal, Color = COL.metalDark, decor = true })
	end
end

local function modelBarn(base: CFrame)
	part({ Size = Vector3.new(3.0, 0.2, 2.4), CFrame = base * CFrame.new(0, 0.1, 0), Color = vary(COL.leafLight), decor = true })
	part({ Size = Vector3.new(2.0, 1.2, 1.5), CFrame = base * CFrame.new(0, 0.8, 0), Material = M.Wood, Color = COL.barnRed, decor = true })
	for _, s in { -1, 1 } do
		wedge({ Size = Vector3.new(2.2, 0.75, 0.85), CFrame = base * CFrame.new(0, 1.77, s * 0.42) * CFrame.Angles(0, s == 1 and 0 or PI, 0), Color = COL.roofBlue, decor = true })
	end
	part({ Size = Vector3.new(0.6, 0.75, 0.05), CFrame = base * CFrame.new(0, 0.6, -0.77), Material = M.Wood, Color = COL.cream, decor = true })
	for i = 0, 2 do
		ball({ Diameter = 0.35, CFrame = base * CFrame.new(-1.2 + i * 0.25, 0.35, 0.9), Color = vary(COL.leafMid), decor = true })
	end
end

-- Chalkboard A-frame sign. base faces customers along base.LookVector.
local function chalkboard(base: CFrame, text: string)
	for _, s in { -1, 1 } do
		local tilt = base * CFrame.new(0, 1.9, s * 0.45) * CFrame.Angles(s * math.rad(-12), 0, 0)
		if s == -1 then
			local b = part({ Name = "Chalkboard", Size = Vector3.new(2.4, 3.0, 0.15), CFrame = tilt, Material = M.SmoothPlastic, Color = COL.signGreen, CanCollide = false })
			surfaceText(b, Enum.NormalId.Front, text, COL.cream, { ppu = 60, padY = 0.1 })
		else
			part({ Size = Vector3.new(2.4, 3.0, 0.15), CFrame = tilt, Material = M.SmoothPlastic, Color = COL.signGreen, decor = true })
		end
		for _, dy in { -1.55, 1.55 } do
			cyl({ Height = 2.6, Diameter = 0.22, CFrame = tilt * CFrame.new(0, dy, 0) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = COL.timberLight, decor = true })
		end
		for _, dx in { -1.25, 1.25 } do
			cyl({ Height = 3.3, Diameter = 0.22, CFrame = tilt * CFrame.new(dx, -0.05, 0), Material = M.Wood, Color = COL.timberLight, decor = true })
		end
	end
end

-- Per-shop themed props.
local PROPS: { [string]: (LFn, any) -> () } = {}

PROPS.decor = function(L, shop)
	local top = COUNTER_TOP
	pottedFlowers(L(-4.6, top, COUNTER_Z), 0.8, FLOWERS[1])
	pottedFlowers(L(-2.9, top, COUNTER_Z + 0.2), 0.65, FLOWERS[3])
	pottedFlowers(L(4.6, top, COUNTER_Z), 0.8, FLOWERS[2])
	-- Little ornaments on stands.
	for i, c in { rgb(140, 190, 236), COL.gold, rgb(246, 170, 196) } do
		local x = -0.8 + (i - 1) * 1.3
		cyl({ Height = 0.5, Diameter = 0.35, CFrame = L(x, top + 0.25, COUNTER_Z), Material = M.Wood, Color = COL.timberLight, decor = true })
		ball({ Diameter = 0.75, CFrame = L(x, top + 0.85, COUNTER_Z), Material = M.Glass, Color = c, Reflectance = 0.1, decor = true })
	end
	lanternAt(L(2.9, top + 1.6, COUNTER_Z + 0.2), 0.6, false)
	-- Tidy stack of colourful gift crates (left front) and a tiered flower stand (right front).
	local colors = { rgb(246, 170, 196), rgb(140, 190, 236), rgb(250, 214, 110), rgb(170, 214, 140), rgb(196, 160, 226) }
	giftCrate(L(-8.3, 0.8, -5.2) * CFrame.Angles(0, jit(6), 0), 1.6, colors[1])
	giftCrate(L(-9.9, 0.8, -4.4) * CFrame.Angles(0, jit(6), 0), 1.6, colors[2])
	giftCrate(L(-9.0, 2.4, -4.8) * CFrame.Angles(0, jit(10), 0), 1.5, colors[3])
	giftCrate(L(-8.6, 3.85, -4.9) * CFrame.Angles(0, jit(14), 0), 1.2, colors[4])
	giftCrate(L(-10.2, 0.6, -6.3) * CFrame.Angles(0, jit(14), 0), 1.2, colors[5])
	for i = 0, 2 do
		local w = 3.2 - i * 0.9
		part({ Size = Vector3.new(w, 0.25, 1.1), CFrame = L(8.8, 0.9 + i * 1.1, -5.0 + i * 0.5), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
		pottedFlowers(L(8.8 + (i - 1) * 0.3, 1.02 + i * 1.1, -5.0 + i * 0.5), 0.6, pick(FLOWERS))
	end
	for _, x in { 8.0, 9.6 } do
		cyl({ Height = 3.4, Diameter = 0.3, CFrame = L(x, 1.7, -4.1), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	-- Hanging lanterns along the front beam.
	for _, x in { -4.6, 4.6 } do
		lanternAt(L(x, canopyY(FRONT_POST_Z) - 0.7, FRONT_POST_Z), 0.7, false)
	end
	shelfJars(L, { rgb(246, 170, 196), rgb(140, 190, 236), rgb(250, 214, 110), rgb(196, 160, 226) }, 7, 1)
	for i = 0, 2 do
		pottedFlowers(L(-4.5 + i * 4.5, DECK_TOP + SHELF_LEVELS[2] + 0.11, SHELF_Z + 0.15), 0.6, pick(FLOWERS))
	end
	shelfBoxes(L, colors, 6, 3, M.SmoothPlastic)
	local _ = shop
end

PROPS.fences = function(L, _shop)
	local top = COUNTER_TOP
	fenceSample(L(-9.4, 0, -4.6) * CFrame.Angles(0, math.rad(70), 0), "picket")
	fenceSample(L(9.4, 0, -4.6) * CFrame.Angles(0, math.rad(-70), 0), "rail")
	fenceSample(L(-9.6, 0, 0.6) * CFrame.Angles(0, math.rad(95), 0), "stone")
	-- Bundle of posts leaning against the right post.
	for i = 0, 3 do
		cyl({ Height = 4.0, Diameter = 0.45, CFrame = L(7.5 + i * 0.4, 1.95, -3.4 + (i % 2) * 0.4) * CFrame.Angles(math.rad(-8), 0, math.rad(8 + i * 2)), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	-- On the counter: post caps, a coil of rope and a mallet.
	for i = 0, 2 do
		local x = -4.8 + i * 1.4
		cyl({ Height = 0.6, Diameter = 0.8, CFrame = L(x, top + 0.3, COUNTER_Z), Material = M.Wood, Color = vary(COL.timber), decor = true })
		ball({ Diameter = 0.8, CFrame = L(x, top + 0.65, COUNTER_Z), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	end
	cyl({ Height = 0.5, Diameter = 1.8, CFrame = L(1.4, top + 0.25, COUNTER_Z), Material = M.Fabric, Color = COL.burlap, decor = true })
	cyl({ Height = 0.52, Diameter = 0.9, CFrame = L(1.4, top + 0.26, COUNTER_Z), Material = M.Wood, Color = COL.timberDark, decor = true })
	cylBetween(L(3.4, top + 0.2, COUNTER_Z + 0.4).Position, L(5.2, top + 0.2, COUNTER_Z - 0.4).Position, 0.22, { Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	cyl({ Height = 1.2, Diameter = 0.7, CFrame = L(5.3, top + 0.35, COUNTER_Z - 0.45) * CFrame.Angles(0, math.rad(-24), PI / 2), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	shelfBoxes(L, { COL.timber, COL.timberLight, COL.timberDark }, 5, 1, M.Wood)
	shelfJars(L, { COL.metal, COL.rockLight }, 6, 2)
	for i = 0, 4 do
		ball({ Diameter = 0.7, CFrame = L(-5 + i * 2.5, DECK_TOP + SHELF_LEVELS[3] + 0.45, SHELF_Z + 0.15), Material = M.Wood, Color = vary(COL.cream), decor = true })
	end
end

PROPS.water = function(L, _shop)
	local top = COUNTER_TOP
	bucket(L(-4.6, top, COUNTER_Z), 0.75, true)
	bucket(L(-3.0, top, COUNTER_Z + 0.3), 0.6, false)
	-- Watering can.
	cyl({ Height = 1.0, Diameter = 1.0, CFrame = L(3.8, top + 0.5, COUNTER_Z), Material = M.Metal, Color = rgb(130, 180, 170), decor = true })
	cylBetween(L(4.2, top + 0.4, COUNTER_Z).Position, L(5.3, top + 1.2, COUNTER_Z).Position, 0.18, { Material = M.Metal, Color = rgb(130, 180, 170), decor = true })
	cylBetween(L(3.3, top + 1.0, COUNTER_Z).Position, L(3.8, top + 1.4, COUNTER_Z).Position, 0.12, { Material = M.Metal, Color = rgb(130, 180, 170), decor = true })
	-- Blue glass bottles.
	for i = 0, 2 do
		jar(L(-0.6 + i * 1.0, top, COUNTER_Z), 0.9, rgb(130, 190, 220))
	end
	-- Mini trough of water (right front) and buckets + water butt (left front).
	trough(L(9.0, 0, -4.8) * CFrame.Angles(0, math.rad(75), 0), 4.0, true)
	bucket(L(-8.4, 0, -5.4), 1.0, true)
	bucket(L(-9.9, 0, -4.4), 0.9, false)
	barrel(L(-9.4, 0, -1.8), 0.9, true)
	shelfJars(L, { rgb(130, 190, 220), rgb(170, 220, 236), rgb(92, 150, 190) }, 7, 2)
	for i = 0, 2 do
		bucket(L(-4.5 + i * 4.5, DECK_TOP + SHELF_LEVELS[1] + 0.11, SHELF_Z + 0.15), 0.6, false)
	end
	shelfBoxes(L, { rgb(92, 150, 190), COL.cream }, 5, 3, M.Wood)
end

PROPS.feed = function(L, _shop)
	local top = COUNTER_TOP
	for i, c in { rgb(236, 200, 110), rgb(206, 160, 100), rgb(170, 196, 110) } do
		basket(L(-4.6 + (i - 1) * 1.8, top, COUNTER_Z), 1.3, c)
	end
	-- Scoop.
	cyl({ Height = 0.7, Diameter = 0.7, CFrame = L(1.2, top + 0.35, COUNTER_Z) * CFrame.Angles(0, 0, math.rad(70)), Material = M.Metal, Color = COL.metal, decor = true })
	sack(L(3.2, top, COUNTER_Z - 0.1), 0.45, COL.burlap)
	sack(L(4.7, top, COUNTER_Z + 0.1), 0.42, rgb(222, 196, 150))
	-- Grain sacks (left front), round hay bales (right front).
	sack(L(-8.4, 0, -5.0) * CFrame.Angles(0, jit(15), 0), 0.9, COL.burlap)
	sack(L(-9.9, 0, -4.0) * CFrame.Angles(0, jit(15), 0), 0.9, rgb(222, 196, 150))
	sack(L(-8.9, 0, -2.6) * CFrame.Angles(0, jit(15), 0), 0.85, rgb(190, 160, 120))
	sack(L(-10.2, 0, -5.8) * CFrame.Angles(0, jit(15), 0), 0.8, COL.burlap)
	roundBale(L(9.2, 0, -4.4) * CFrame.Angles(0, math.rad(80), 0), 3.0)
	roundBale(L(9.6, 0, -1.2) * CFrame.Angles(0, math.rad(95), 0), 2.6)
	for _ = 1, 3 do
		part({ Size = Vector3.new(rng:NextNumber(1, 1.8), 0.08, rng:NextNumber(0.8, 1.4)), CFrame = L(rng:NextNumber(7.5, 11), 0.05, rng:NextNumber(-6.5, -2)) * CFrame.Angles(0, jit(40), 0), Material = M.Fabric, Color = vary(COL.straw), decor = true })
	end
	for i = 0, 3 do
		sack(L(-4.8 + i * 3.2, DECK_TOP + SHELF_LEVELS[1] + 0.11, SHELF_Z + 0.15), 0.42, pick({ COL.burlap, rgb(222, 196, 150), rgb(190, 160, 120) }))
	end
	shelfJars(L, { rgb(236, 200, 110), rgb(170, 196, 110), rgb(220, 150, 90) }, 7, 2)
	shelfBoxes(L, { pastel(_shop.accent), COL.cream, COL.timber }, 5, 3)
end

PROPS.builder = function(L, _shop)
	local top = COUNTER_TOP
	-- Sample stones and a trowel on the counter.
	for i, c in { COL.stoneCream, COL.rock, COL.sand, COL.terracotta } do
		part({ Size = Vector3.new(1.1, 0.7, 1.1), CFrame = L(-4.8 + (i - 1) * 1.5, top + 0.35, COUNTER_Z) * CFrame.Angles(0, jit(10), 0), Material = M.Limestone, Color = vary(c), decor = true })
	end
	part({ Size = Vector3.new(1.2, 0.06, 0.8), CFrame = L(2.2, top + 0.05, COUNTER_Z) * CFrame.Angles(0, math.rad(20), 0), Material = M.Metal, Color = COL.metal, decor = true })
	cyl({ Height = 0.9, Diameter = 0.25, CFrame = L(2.9, top + 0.2, COUNTER_Z - 0.4) * CFrame.Angles(0, math.rad(20), PI / 2), Material = M.Wood, Color = COL.timberDark, decor = true })
	basket(L(4.6, top, COUNTER_Z), 1.2, COL.rockLight)
	-- Stone blocks (left front): soft rounded boulders and cut blocks.
	part({ Size = Vector3.new(2.0, 1.6, 1.8), CFrame = L(-8.6, 0.8, -4.8) * CFrame.Angles(0, jit(8), 0), Material = M.Limestone, Color = vary(COL.stoneCream) })
	part({ Size = Vector3.new(1.8, 1.6, 1.8), CFrame = L(-10.4, 0.8, -4.1) * CFrame.Angles(0, jit(8), 0), Material = M.Limestone, Color = vary(COL.stoneCream) })
	part({ Size = Vector3.new(1.8, 1.4, 1.6), CFrame = L(-9.4, 2.3, -4.5) * CFrame.Angles(0, jit(12), 0), Material = M.Limestone, Color = vary(COL.rockLight) })
	ball({ Diameter = 1.6, CFrame = L(-9.0, 0.6, -6.6), Material = M.Limestone, Color = vary(COL.rock), decor = true })
	ball({ Diameter = 0.9, CFrame = L(-10.2, 0.3, -6.2), Material = M.Limestone, Color = vary(COL.rock), decor = true })
	-- Plank stack and wheelbarrow (right front).
	for i = 0, 4 do
		part({ Size = Vector3.new(0.9, 0.28, 4.4), CFrame = L(8.8 + (i % 2) * 0.95, 0.15 + math.floor(i / 2) * 0.3, -2.0) * CFrame.Angles(0, jit(3), 0), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	end
	wheelbarrow(L(9.3, 0, -6.0) * CFrame.Angles(0, math.rad(200), 0))
	shelfBoxes(L, { COL.stoneCream, COL.rock, COL.sand }, 5, 1, M.Limestone)
	for i = 0, 5 do
		cyl({ Height = 0.8, Diameter = 0.8, CFrame = L(-5 + i * 2, DECK_TOP + SHELF_LEVELS[2] + 0.51, SHELF_Z + 0.15), Material = M.Metal, Color = vary(pick({ COL.roofBlue, COL.terracotta, COL.cream, COL.leafMid })), decor = true })
	end
	shelfBoxes(L, { rgb(236, 150, 90), COL.cream, COL.timber }, 5, 3, M.Wood)
end

PROPS.land = function(L, shop)
	local top = COUNTER_TOP
	-- Desk mat, scrolls, an inkpot and a brass bell; the model barn.
	part({ Size = Vector3.new(3.0, 0.05, 1.4), CFrame = L(-3.2, top + 0.03, COUNTER_Z), Material = M.Fabric, Color = pastel(shop.accent), decor = true })
	for i = 0, 2 do
		cyl({ Height = 2.0, Diameter = 0.45, CFrame = L(-3.4 + (i % 2) * 0.3, top + 0.28 + math.floor(i / 2) * 0.42, COUNTER_Z - 0.3 + i * 0.32) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = vary(COL.cream), decor = true })
	end
	cyl({ Height = 0.4, Diameter = 0.5, CFrame = L(-0.9, top + 0.2, COUNTER_Z - 0.4), Material = M.Glass, Color = COL.signText, decor = true })
	part({ Size = Vector3.new(0.08, 1.3, 0.25), CFrame = L(-0.8, top + 0.8, COUNTER_Z - 0.4) * CFrame.Angles(0, 0, math.rad(-15)), Material = M.Fabric, Color = COL.cream, decor = true })
	cyl({ Height = 0.15, Diameter = 0.8, CFrame = L(0.6, top + 0.08, COUNTER_Z), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	ball({ Diameter = 0.65, CFrame = L(0.6, top + 0.4, COUNTER_Z), Material = M.Metal, Color = COL.gold, decor = true })
	modelBarn(L(3.6, top, COUNTER_Z) * CFrame.Angles(0, math.rad(-20), 0))
	-- Small writing desk with a chair beside the counter (left front).
	local desk = L(-9.2, 0, -3.2) * CFrame.Angles(0, math.rad(80), 0)
	part({ Size = Vector3.new(3.6, 0.25, 1.8), CFrame = desk * CFrame.new(0, 2.6, 0), Material = M.Wood, Color = vary(COL.timberLight) })
	for _, x in { -1.6, 1.6 } do
		for _, z in { -0.7, 0.7 } do
			cyl({ Height = 2.5, Diameter = 0.3, CFrame = desk * CFrame.new(x, 1.25, z), Material = M.Wood, Color = vary(COL.timber), decor = true })
		end
	end
	part({ Size = Vector3.new(2.4, 0.04, 1.4), CFrame = desk * CFrame.new(0, 2.75, 0) * CFrame.Angles(0, jit(6), 0), Material = M.Fabric, Color = rgb(236, 226, 196), decor = true })
	for i = 0, 2 do
		part({ Size = Vector3.new(0.5, 0.3, 0.5), CFrame = desk * CFrame.new(-0.6 + i * 0.6, 2.9, 0.1), Color = vary(COL.leafMid), decor = true })
	end
	-- Map board on an easel (right front), front faces visitors.
	local eb = L(9.3, 0, -4.2) * CFrame.Angles(0, math.rad(-30), 0)
	for _, x in { -1.6, 1.6 } do
		part({ Size = Vector3.new(0.3, 6.2, 0.3), CFrame = eb * CFrame.new(x, 3.0, 0) * CFrame.Angles(math.rad(-8), 0, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	part({ Size = Vector3.new(0.3, 5.8, 0.3), CFrame = eb * CFrame.new(0, 2.8, 1.1) * CFrame.Angles(math.rad(18), 0, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	local board = part({ Name = "MapBoard", Size = Vector3.new(4.2, 3.4, 0.2), CFrame = eb * CFrame.new(0, 4.2, -0.3) * CFrame.Angles(math.rad(-8), 0, 0), Material = M.SmoothPlastic, Color = rgb(236, 226, 196), CanCollide = false })
	local bcf = board.CFrame
	for _, dy in { -1.75, 1.75 } do
		cyl({ Height = 4.5, Diameter = 0.24, CFrame = bcf * CFrame.new(0, dy, 0) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = COL.signGreen, decor = true })
	end
	-- Miniature map: a winding creek, the market in the middle, plots around.
	part({ Size = Vector3.new(1.1, 0.9, 0.05), CFrame = bcf * CFrame.new(0, -0.2, -0.12), Color = COL.gold, decor = true })
	for i = 0, 11 do
		local a = i * 2 * PI / 12
		local r = (i % 2 == 0) and 1.0 or 1.5
		part({ Size = Vector3.new(0.45, 0.38, 0.05), CFrame = bcf * CFrame.new(math.cos(a) * r * 1.15, -0.2 + math.sin(a) * r * 0.82, -0.12), Color = vary(COL.leafMid), decor = true })
	end
	cylBetween((bcf * CFrame.new(-2.0, 0.9, -0.11)).Position, (bcf * CFrame.new(2.0, -1.5, -0.11)).Position, 0.12, { Color = COL.water, decor = true })
	local title = part({ Size = Vector3.new(3.8, 0.5, 0.05), CFrame = bcf * CFrame.new(0, 1.35, -0.12), Color = rgb(236, 226, 196), decor = true })
	surfaceText(title, Enum.NormalId.Front, "Plots of Farmerville", COL.signText, { padY = 0.05 })
	-- Ledgers on the shelves.
	shelfBoxes(L, { pastel(shop.accent), COL.barnRed, COL.roofBlue, COL.cream }, 8, 1, M.Fabric)
	shelfBoxes(L, { pastel(shop.accent), COL.barnRed, COL.roofBlue }, 8, 2, M.Fabric)
	for i = 0, 4 do
		cyl({ Height = 1.6, Diameter = 0.4, CFrame = L(-5 + i * 2.5, DECK_TOP + SHELF_LEVELS[3] + 0.32, SHELF_Z + 0.15) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = vary(COL.cream), decor = true })
	end
end

-- Closed stalls: canvas cover over the counter, tarped crates and a chalkboard.
local function comingSoonProps(L: LFn, shop: any)
	local canvas = rgb(232, 222, 198)
	part({ Name = "Cover", Size = Vector3.new(12.2, 0.25, 2.2), CFrame = L(0, COUNTER_TOP + 0.1, COUNTER_Z), Material = M.Fabric, Color = canvas })
	part({ Size = Vector3.new(12.2, 2.8, 0.15), CFrame = L(0, COUNTER_TOP - 1.3, COUNTER_Z - 1.12) * CFrame.Angles(math.rad(-3), 0, 0), Material = M.Fabric, Color = vary(canvas, 0.005, 0.02, 0.03) })
	-- Soft folds along the drape and rope ties.
	for i = -2, 2 do
		cyl({ Height = 2.7, Diameter = 0.3, CFrame = L(i * 2.4 + 1.2, COUNTER_TOP - 1.3, COUNTER_Z - 1.2), Material = M.Fabric, Color = vary(canvas, 0.005, 0.02, 0.04), decor = true })
	end
	for _, x in { -5.0, 5.0 } do
		cyl({ Height = 0.16, Diameter = 2.4, CFrame = L(x, COUNTER_TOP - 0.6, COUNTER_Z) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = COL.burlap, decor = true })
	end
	-- Tarped stack of crates (left front).
	crate(L(-8.6, 0.8, -4.4), Vector3.new(2.2, 1.6, 1.6), nil, nil)
	crate(L(-9.8, 0.8, -2.4), Vector3.new(2.2, 1.6, 1.6), nil, nil)
	part({ Size = Vector3.new(2.6, 1.8, 2.0), CFrame = L(-9.1, 2.45, -3.6) * CFrame.Angles(0, jit(8), 0), Material = M.Fabric, Color = vary(pastel(shop.accent)) })
	ball({ Diameter = 1.4, CFrame = L(-9.1, 3.2, -3.6), Material = M.Fabric, Color = vary(pastel(shop.accent)), decor = true })
	-- Empty baskets and a barrel (right front).
	basket(L(8.6, 0, -5.2), 1.4, nil)
	basket(L(9.8, 0, -3.8), 1.2, nil)
	barrel(L(9.4, 0, -1.6), 0.85, false)
	chalkboard(L(4.0, 0, -6.6) * CFrame.Angles(0, math.rad(-12), 0), "Coming Soon")
	-- Shelves dressed with sheets.
	for _, lvl in { 1, 2, 3 } do
		part({ Size = Vector3.new(11.4, 1.0, 0.1), CFrame = L(0, DECK_TOP + SHELF_LEVELS[lvl] + 0.5, SHELF_Z - 0.45), Material = M.Fabric, Color = vary(canvas, 0.005, 0.02, 0.03), decor = true })
	end
end

local function buildStall(k: number, shop: any, parent: Instance, frame: CFrame): Model
	local m = group("Stall_" .. shop.id, parent)
	m:SetAttribute("ShopId", shop.id)
	m:SetAttribute("Stall", k)
	local function L(x: number, y: number, z: number): CFrame
		return frame * CFrame.new(x, y, z)
	end
	into(m, function()
		stallFrame(L, shop)
		stallCanopy(L, shop)
		stallSigns(L, shop)
		if shop.open and PROPS[shop.id] then
			PROPS[shop.id](L, shop)
		else
			comingSoonProps(L, shop)
		end
		-- Lantern under the canopy front, lit.
		lanternAt(L(0, canopyY(-2.6) - 0.3, -2.6), 0.9, true)
		-- Produce crates and baskets beside the stall's back corners.
		crate(L(-7.9, 0.7, 3.0) * CFrame.Angles(0, jit(10), 0), Vector3.new(2.0, 1.4, 1.5), nil, pick({ rgb(236, 110, 90), rgb(250, 190, 90), rgb(170, 210, 110) }))
		basket(L(7.9, 0, 3.2), 1.4, pick({ rgb(236, 110, 90), rgb(250, 214, 96), rgb(246, 170, 196) }))
		flowerClump(L(8.2, 0, 1.4).Position, pick(FLOWERS), 1.1)
		flowerClump(L(-8.0, 0, 1.2).Position, pick(FLOWERS), 1.1)
	end)
	m.WorldPivot = frame
	return m
end

-------------------------------------------------------------------------------
-- NPCs
-------------------------------------------------------------------------------

local function hat(model: Model, props: { [string]: any })
	props.Parent = model
	props.decor = true
	return props
end

local function addHeadwear(model: Model, shopId: string, accent: Color3, head: BasePart)
	local hs = head.Size
	local top = head.CFrame * CFrame.new(0, hs.Y / 2, 0)
	local w = math.max(hs.X, hs.Z)
	if shopId == "feed" then -- straw hat
		cyl(hat(model, { Height = 0.12, Diameter = w * 2.6, CFrame = top * CFrame.new(0, -0.1, 0), Material = M.Fabric, Color = COL.straw }))
		cyl(hat(model, { Height = 0.7, Diameter = w * 1.2, CFrame = top * CFrame.new(0, 0.25, 0), Material = M.Fabric, Color = vary(COL.straw) }))
		cyl(hat(model, { Height = 0.2, Diameter = w * 1.24, CFrame = top * CFrame.new(0, 0.05, 0), Material = M.Fabric, Color = COL.barnRed }))
	elseif shopId == "builder" then -- flat cap
		cyl(hat(model, { Height = 0.4, Diameter = w * 1.18, CFrame = top * CFrame.new(0, 0.05, 0.05), Material = M.Fabric, Color = rgb(130, 124, 116) }))
		part(hat(model, { Size = Vector3.new(w * 0.9, 0.1, 0.55), CFrame = top * CFrame.new(0, -0.08, -w * 0.62) * CFrame.Angles(math.rad(8), 0, 0), Material = M.Fabric, Color = rgb(118, 112, 104) }))
	elseif shopId == "decor" then -- sun bonnet with a flower
		cyl(hat(model, { Height = 0.1, Diameter = w * 2.0, CFrame = top * CFrame.new(0, -0.12, 0) * CFrame.Angles(math.rad(-8), 0, 0), Material = M.Fabric, Color = COL.cream }))
		cyl(hat(model, { Height = 0.5, Diameter = w * 1.12, CFrame = top * CFrame.new(0, 0.15, 0), Material = M.Fabric, Color = COL.cream }))
		cyl(hat(model, { Height = 0.18, Diameter = w * 1.15, CFrame = top * CFrame.new(0, 0.0, 0), Material = M.Fabric, Color = pastel(accent) }))
		local fc = top * CFrame.new(w * 0.55, 0.1, -w * 0.2)
		for i = 0, 4 do
			local a = i * 2 * PI / 5
			ball(hat(model, { Diameter = 0.28, CFrame = fc * CFrame.new(0, math.cos(a) * 0.16, math.sin(a) * 0.16), Color = FLOWERS[1] }))
		end
		ball(hat(model, { Diameter = 0.18, CFrame = fc * CFrame.new(0.05, 0, 0), Color = FLOWERS[2] }))
	elseif shopId == "land" then -- top hat
		cyl(hat(model, { Height = 0.12, Diameter = w * 1.7, CFrame = top * CFrame.new(0, -0.05, 0), Material = M.Fabric, Color = rgb(70, 72, 84) }))
		cyl(hat(model, { Height = 1.4, Diameter = w * 1.05, CFrame = top * CFrame.new(0, 0.7, 0), Material = M.Fabric, Color = rgb(74, 76, 88) }))
		cyl(hat(model, { Height = 0.25, Diameter = w * 1.08, CFrame = top * CFrame.new(0, 0.25, 0), Material = M.Fabric, Color = COL.signGreen }))
	elseif shopId == "fences" then -- wide brimmed hat
		cyl(hat(model, { Height = 0.12, Diameter = w * 2.3, CFrame = top * CFrame.new(0, -0.08, 0), Material = M.Fabric, Color = rgb(150, 112, 80) }))
		cyl(hat(model, { Height = 0.65, Diameter = w * 1.15, CFrame = top * CFrame.new(0, 0.25, 0), Material = M.Fabric, Color = rgb(156, 118, 84) }))
		cyl(hat(model, { Height = 0.15, Diameter = w * 1.18, CFrame = top * CFrame.new(0, 0.0, 0), Material = M.Fabric, Color = rgb(110, 84, 62) }))
	elseif shopId == "water" then -- headscarf
		cyl(hat(model, { Height = 0.38, Diameter = w * 1.1, CFrame = top * CFrame.new(0, 0.0, 0.05), Material = M.Fabric, Color = pastel(accent) }))
		ball(hat(model, { Diameter = 0.45, CFrame = top * CFrame.new(0, -0.25, w * 0.55), Material = M.Fabric, Color = pastel(accent) }))
	else -- coming soon: canvas work cap
		cyl(hat(model, { Height = 0.35, Diameter = w * 1.15, CFrame = top * CFrame.new(0, 0.05, 0), Material = M.Fabric, Color = pastel(accent) }))
		part(hat(model, { Size = Vector3.new(w * 0.85, 0.1, 0.5), CFrame = top * CFrame.new(0, -0.08, -w * 0.6), Material = M.Fabric, Color = accent:Lerp(COL.cream, 0.2) }))
	end
end

local APRONS: { [string]: Color3 } = {
	feed = COL.burlap,
	builder = rgb(176, 140, 100),
	decor = COL.cream,
	water = rgb(120, 150, 176),
	land = rgb(220, 210, 190),
	fences = rgb(160, 186, 130),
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
		warn("[Market] NPC rig fallback for", shop.id, rig)
	end
	return fallbackFigure(shop)
end

-- Lowest point of the rig's visible body (upright parts only).
local function rigBottom(rig: Model): number?
	local low: number? = nil
	for _, d in rig:GetDescendants() do
		if d:IsA("BasePart") and d.Name ~= "HumanoidRootPart" and d.Transparency < 1 then
			local y = d.CFrame.Position.Y - d.Size.Y / 2
			if low == nil or y < low then
				low = y
			end
		end
	end
	return low
end

local function buildNPC(k: number, shop: any, parent: Instance, frame: CFrame): Model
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
	-- Stand on the deck behind the counter, facing the customers (frame -Z).
	local floorY = frame.Position.Y + DECK_TOP
	local pos = (frame * CFrame.new(0, DECK_TOP + hip + hrp.Size.Y / 2, NPC_Z)).Position
	rig:PivotTo(CFrame.lookAt(pos, pos + frame.LookVector))
	-- Correct any rig whose proportions differ: feet exactly on the deck.
	local bottom = rigBottom(rig)
	if bottom and math.abs(bottom - floorY) > 0.05 and math.abs(bottom - floorY) < 3 then
		rig:PivotTo(rig:GetPivot() + Vector3.new(0, floorY - bottom, 0))
	end
	rig.Parent = parent

	local head = rig:FindFirstChild("Head") :: BasePart?
	if head then
		addHeadwear(rig, shop.id, shop.accent, head)
	end
	local apron = APRONS[shop.id]
	if apron then
		local base = hrp.CFrame
		Build.part({ Name = "Apron", Size = Vector3.new(1.6, 2.2, 0.08), CFrame = base * CFrame.new(0, -0.6, -0.6), Material = M.Fabric, Color = apron, decor = true, Parent = rig })
		Build.part({ Name = "ApronBib", Size = Vector3.new(1.1, 0.9, 0.08), CFrame = base * CFrame.new(0, 0.95, -0.6), Material = M.Fabric, Color = apron, decor = true, Parent = rig })
	end

	-- Floating name tag: cream text with a soft dark outline.
	local tag = Instance.new("BillboardGui")
	tag.Name = "NameTag"
	tag.Size = UDim2.new(8, 0, 2, 0)
	tag.StudsOffset = Vector3.new(0, 2.8, 0)
	tag.MaxDistance = 60
	tag.AlwaysOnTop = false
	tag.LightInfluence = 0
	tag.Adornee = head or hrp
	local nameLabel = Instance.new("TextLabel")
	nameLabel.Name = "NpcName"
	nameLabel.BackgroundTransparency = 1
	nameLabel.Size = UDim2.fromScale(1, 0.58)
	nameLabel.FontFace = Font.fromEnum(SIGN_FONT)
	nameLabel.TextScaled = true
	nameLabel.Text = shop.npcName
	nameLabel.TextColor3 = rgb(255, 252, 240)
	nameLabel.TextStrokeColor3 = rgb(40, 56, 48)
	nameLabel.TextStrokeTransparency = 0.25
	nameLabel.Parent = tag
	local titleLabel = Instance.new("TextLabel")
	titleLabel.Name = "ShopTitle"
	titleLabel.BackgroundTransparency = 1
	titleLabel.Position = UDim2.fromScale(0, 0.6)
	titleLabel.Size = UDim2.fromScale(1, 0.4)
	titleLabel.FontFace = Font.fromEnum(SIGN_FONT)
	titleLabel.TextScaled = true
	titleLabel.Text = shop.open and shop.title or (shop.title .. " (soon)")
	titleLabel.TextColor3 = rgb(236, 248, 226)
	titleLabel.TextStrokeColor3 = rgb(40, 56, 48)
	titleLabel.TextStrokeTransparency = 0.35
	titleLabel.Parent = tag
	tag.Parent = head or hrp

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
-- Garlands across the walkways
-------------------------------------------------------------------------------

local BUNTING = { rgb(246, 170, 196), rgb(250, 214, 110), rgb(150, 206, 236), rgb(176, 220, 140), rgb(250, 246, 236), rgb(206, 176, 236) }

local function catenary(a: Vector3, b: Vector3, sag: number, t: number): Vector3
	return a:Lerp(b, t) - Vector3.new(0, sag * 4 * t * (1 - t), 0)
end

local function stringLights(a: Vector3, b: Vector3, sag: number, bulbs: number, lit: boolean)
	local segs = 4
	local prev = a
	for i = 1, segs do
		local p = catenary(a, b, sag, i / segs)
		cylBetween(prev, p, 0.08, { Material = M.SmoothPlastic, Color = rgb(90, 104, 96), decor = true })
		prev = p
	end
	for i = 1, bulbs do
		local t = i / (bulbs + 1)
		local p = catenary(a, b, sag, t) - Vector3.new(0, 0.25, 0)
		local bulb = ball({ Name = "Bulb", Diameter = 0.38, CFrame = CFrame.new(p), Material = M.Neon, Color = COL.lamp, decor = true })
		if lit and i == math.ceil(bulbs / 2) then
			pointLight(bulb, 14, 0.55)
		end
	end
end

local fromMatrixR = CFrame.fromMatrix(Vector3.zero, Vector3.new(0, 0, -1), Vector3.new(0, -1, 0), Vector3.new(-1, 0, 0))
local fromMatrixL = CFrame.fromMatrix(Vector3.zero, Vector3.new(0, 0, 1), Vector3.new(0, -1, 0), Vector3.new(1, 0, 0))

local function bunting(a: Vector3, b: Vector3, sag: number, flags: number)
	local segs = 4
	local prev = a
	for i = 1, segs do
		local p = catenary(a, b, sag, i / segs)
		cylBetween(prev, p, 0.07, { Material = M.Fabric, Color = COL.cream, decor = true })
		prev = p
	end
	local dir = Vector3.new(b.X - a.X, 0, b.Z - a.Z).Unit
	local normal = dir:Cross(Vector3.yAxis)
	local w, h = 0.9, 1.1
	for i = 1, flags do
		local t = i / (flags + 1)
		local p = catenary(a, b, sag, t)
		local fr = CFrame.fromMatrix(p, dir, Vector3.yAxis, normal)
		local c = BUNTING[(i % #BUNTING) + 1]
		wedge({ Size = Vector3.new(0.06, h, w / 2), CFrame = fr * CFrame.new(w / 4, -h / 2, 0) * fromMatrixR, Material = M.Fabric, Color = c, decor = true })
		wedge({ Size = Vector3.new(0.06, h, w / 2), CFrame = fr * CFrame.new(-w / 4, -h / 2, 0) * fromMatrixL, Material = M.Fabric, Color = c, decor = true })
	end
end

-------------------------------------------------------------------------------
-- Market square dressing
-------------------------------------------------------------------------------

local function cafeSet(center: Vector3, withUmbrella: boolean, umbrellaColor: Color3)
	cyl({ Height = 0.2, Diameter = 3.0, CFrame = CFrame.new(center + Vector3.new(0, 2.6, 0)), Material = M.Wood, Color = vary(COL.timberLight) })
	cyl({ Height = 0.24, Diameter = 3.1, CFrame = CFrame.new(center + Vector3.new(0, 2.48, 0)), Material = M.Wood, Color = vary(COL.timber), decor = true })
	cyl({ Height = 2.5, Diameter = 0.4, CFrame = CFrame.new(center + Vector3.new(0, 1.25, 0)), Material = M.Metal, Color = COL.metalDark, decor = true })
	cyl({ Height = 0.2, Diameter = 1.5, CFrame = CFrame.new(center + Vector3.new(0, 0.1, 0)), Material = M.Metal, Color = COL.metalDark, decor = true })
	-- A tiny vase on the table.
	cyl({ Height = 0.5, Diameter = 0.35, CFrame = CFrame.new(center + Vector3.new(0.3, 2.95, 0.2)), Material = M.Glass, Color = COL.waterLight, Transparency = 0.2, decor = true })
	ball({ Diameter = 0.4, CFrame = CFrame.new(center + Vector3.new(0.3, 3.3, 0.2)), Color = pick(FLOWERS), decor = true })
	for i = 0, 2 do
		local a = i * 2 * PI / 3 + jit(15)
		local s = center + Vector3.new(math.cos(a) * 2.6, 0, math.sin(a) * 2.6)
		cyl({ Height = 0.3, Diameter = 1.3, CFrame = CFrame.new(s + Vector3.new(0, 1.7, 0)), Material = M.Wood, Color = vary(COL.timberLight) })
		cyl({ Height = 1.6, Diameter = 0.3, CFrame = CFrame.new(s + Vector3.new(0, 0.8, 0)), Material = M.Metal, Color = COL.metalDark, decor = true })
		cyl({ Height = 0.15, Diameter = 0.9, CFrame = CFrame.new(s + Vector3.new(0, 0.07, 0)), Material = M.Metal, Color = COL.metalDark, decor = true })
	end
	if withUmbrella then
		cyl({ Height = 5.2, Diameter = 0.22, CFrame = CFrame.new(center + Vector3.new(0, 5.2, 0)), Material = M.Wood, Color = COL.timberLight, decor = true })
		-- Soft stepped dome canopy with a scalloped fringe.
		local cols = { pastel(umbrellaColor), COL.cream, pastel(umbrellaColor) }
		for i, d in { 6.4, 4.6, 2.6 } do
			cyl({ Height = 0.35, Diameter = d, CFrame = CFrame.new(center + Vector3.new(0, 7.2 + i * 0.35, 0)), Material = M.Fabric, Color = cols[i], decor = i > 1, CanCollide = false, CanQuery = false })
		end
		ball({ Diameter = 0.5, CFrame = CFrame.new(center + Vector3.new(0, 8.5, 0)), Material = M.Wood, Color = COL.timberLight, decor = true })
		for i = 0, 11 do
			local a = i * 2 * PI / 12
			ball({ Diameter = 0.7, CFrame = CFrame.new(center + Vector3.new(math.cos(a) * 3.05, 7.3, math.sin(a) * 3.05)), Material = M.Fabric, Color = (i % 2 == 0) and COL.cream or pastel(umbrellaColor), decor = true })
		end
	end
end

local function flowerCart(base: CFrame)
	local bed = base * CFrame.new(0, 2.2, 0)
	part({ Size = Vector3.new(5.0, 0.3, 2.6), CFrame = bed, Material = M.Wood, Color = vary(COL.timber) })
	for _, z in { -1.3, 1.3 } do
		part({ Size = Vector3.new(5.0, 0.9, 0.2), CFrame = bed * CFrame.new(0, 0.5, z), Material = M.Wood, Color = vary(rgb(150, 200, 190)) })
		cyl({ Height = 5.1, Diameter = 0.26, CFrame = bed * CFrame.new(0, 0.98, z) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = COL.cream, decor = true })
	end
	for _, x in { -2.5, 2.5 } do
		part({ Size = Vector3.new(0.2, 0.9, 2.6), CFrame = bed * CFrame.new(x, 0.5, 0), Material = M.Wood, Color = vary(rgb(150, 200, 190)) })
	end
	-- Wheels with hubs.
	for _, z in { -1.55, 1.55 } do
		cyl({ Height = 0.25, Diameter = 2.6, CFrame = base * CFrame.new(0.6, 1.3, z) * CFrame.Angles(PI / 2, 0, 0), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
		cyl({ Height = 0.35, Diameter = 0.6, CFrame = base * CFrame.new(0.6, 1.3, z) * CFrame.Angles(PI / 2, 0, 0), Material = M.Metal, Color = COL.metal, decor = true })
	end
	cyl({ Height = 1.9, Diameter = 0.3, CFrame = base * CFrame.new(-2.0, 1.05, 0), Material = M.Wood, Color = COL.timberDark, decor = true })
	-- Handles.
	for _, z in { -0.9, 0.9 } do
		cylBetween((bed * CFrame.new(-2.5, 0.2, z)).Position, (bed * CFrame.new(-4.6, -0.4, z)).Position, 0.22, { Material = M.Wood, Color = COL.timber, decor = true })
	end
	-- Buckets of flowers.
	for i = 0, 2 do
		for j = 0, 1 do
			local p = bed * CFrame.new(-1.6 + i * 1.6, 0.15, -0.6 + j * 1.2)
			cyl({ Height = 0.9, Diameter = 0.95, CFrame = p * CFrame.new(0, 0.45, 0), Material = M.Metal, Color = COL.metal, decor = true })
			local c = pick(FLOWERS)
			ball({ Diameter = 1.2, CFrame = p * CFrame.new(0, 1.2, 0), Color = vary(COL.leafMid), decor = true })
			for f = 0, 3 do
				local a = f * PI / 2 + jit(20)
				ball({ Diameter = 0.5, CFrame = p * CFrame.new(math.cos(a) * 0.35, 1.65, math.sin(a) * 0.35), Color = vary(c, 0.01, 0.05, 0.05), decor = true })
			end
		end
	end
end

local function lampPost(pos: Vector3)
	cyl({ Height = 0.6, Diameter = 1.3, CFrame = CFrame.new(pos + Vector3.new(0, 0.3, 0)), Material = M.Limestone, Color = vary(COL.rock) })
	cyl({ Height = 8.0, Diameter = 0.45, CFrame = CFrame.new(pos + Vector3.new(0, 4.2, 0)), Material = M.Metal, Color = COL.signGreen })
	ball({ Diameter = 0.6, CFrame = CFrame.new(pos + Vector3.new(0, 1.0, 0)), Material = M.Metal, Color = COL.signGreen, decor = true })
	ball({ Diameter = 0.55, CFrame = CFrame.new(pos + Vector3.new(0, 8.3, 0)), Material = M.Metal, Color = COL.signGreen, decor = true })
	local arm = CFrame.new(pos + Vector3.new(0, 8.0, 0))
	cylBetween(arm.Position, arm.Position + Vector3.new(1.4, 0.3, 0), 0.18, { Material = M.Metal, Color = COL.signGreen, decor = true })
	return lanternAt(CFrame.new(pos + Vector3.new(1.4, 8.3, 0)), 0.9, false)
end

-- Welcome arch over the south entrance (towards spawn).
local function entranceArch(angle: number, r: number)
	local center = polar(angle, r)
	local frame = facing(center, Vector3.zero) -- -Z towards the market
	local function L(x: number, y: number, z: number): CFrame
		return frame * CFrame.new(x, y, z)
	end
	local half = 8.5
	for _, x in { -half, half } do
		cyl({ Height = 0.8, Diameter = 2.0, CFrame = L(x, 0.4, 0), Material = M.Limestone, Color = vary(COL.rock) })
		cyl({ Height = 11.5, Diameter = 1.0, CFrame = L(x, 6.4, 0), Material = M.Wood, Color = vary(COL.timber) })
		ball({ Diameter = 1.3, CFrame = L(x, 12.2, 0), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
		-- Climbing roses up the posts.
		for i = 0, 5 do
			local a = i * 1.3
			ball({ Diameter = 1.0, CFrame = L(x + math.cos(a) * 0.55, 1.2 + i * 1.7, math.sin(a) * 0.55), Color = vary(COL.leafMid), decor = true })
			ball({ Diameter = 0.45, CFrame = L(x + math.cos(a) * 0.8, 1.5 + i * 1.7, math.sin(a) * 0.8), Color = vary(FLOWERS[1]), decor = true })
		end
		bush(L(x, 0, 1.8).Position, 0.9)
		bush(L(x, 0, -1.8).Position, 0.9)
	end
	-- Gently curved top beam from segments.
	local prev: Vector3? = nil
	for i = 0, 8 do
		local t = i / 8
		local x = -half + t * half * 2
		local y = 11.2 + math.sin(t * PI) * 1.4
		local p = L(x, y, 0).Position
		if prev then
			cylBetween(prev, p, 0.8, { Material = M.Wood, Color = vary(COL.timber), decor = true })
		end
		prev = p
	end
	local board = part({ Name = "ArchSign", Size = Vector3.new(11, 2.0, 0.25), CFrame = L(0, 10.3, 0), Material = M.SmoothPlastic, Color = COL.cream, CanCollide = false })
	surfaceText(board, Enum.NormalId.Front, "Farmerville Market", COL.signText)
	surfaceText(board, Enum.NormalId.Back, "Farmerville Market", COL.signText)
	for _, dy in { -1.05, 1.05 } do
		cyl({ Height = 11.3, Diameter = 0.3, CFrame = L(0, 10.3 + dy, 0) * CFrame.Angles(0, 0, PI / 2), Material = M.Wood, Color = COL.signGreen, decor = true })
	end
	for _, dx in { -3.5, 3.5 } do
		cylBetween(L(dx, 11.3, 0).Position, L(dx, 11.2 + math.sin((dx + half) / (2 * half) * PI) * 1.4, 0).Position, 0.12, { Material = M.Metal, Color = COL.metalDark, decor = true })
	end
end

-- A themed cluster behind stall k (in the band between the stall backs and
-- the lane). Keeps clear of the walkways at the gap angles.
local function backCluster(k: number, angle: number, shop: any)
	local function at(dAngleDeg: number, r: number): Vector3
		return polar(angle + math.rad(dAngleDeg), r)
	end
	local kind = k % 4
	if kind == 1 then
		-- Shady blossom or leafy tree with a bench and a cafe table.
		tree(at(0, 70), rng:NextNumber(0.95, 1.08), (k == 1) and "blossom" or "leafy")
		bush(at(-8, 66), 1.1)
		bush(at(7, 74), 1.0)
		bench(facing(at(11, 62), Vector3.zero) * CFrame.Angles(0, PI, 0), 5)
		cafeSet(at(-12, 76), false, shop.accent)
	elseif kind == 2 then
		-- Cafe corner: two tables with umbrellas.
		cafeSet(at(-8, 64), true, BUNTING[(k % #BUNTING) + 1])
		cafeSet(at(8, 72), true, BUNTING[((k + 2) % #BUNTING) + 1])
		barrel(CFrame.new(at(-1, 79)), 0.9, false)
		pottedFlowers(CFrame.new(at(3, 80)), 1.3, pick(FLOWERS))
		pottedFlowers(CFrame.new(at(-13, 72)), 1.2, pick(FLOWERS))
	elseif kind == 3 then
		-- Flower cart and a tree.
		flowerCart(facing(at(-6, 64), Vector3.zero) * CFrame.Angles(0, PI / 2, 0))
		tree(at(8, 74), rng:NextNumber(0.9, 1.0), (k == 7) and "autumn" or "leafy")
		bush(at(2, 79), 1.0)
		flowerPatch(at(-10, 76), 3, 5)
	else
		-- Hay bales, barrels and crates of produce.
		roundBale(facing(at(-6, 64), Vector3.zero) * CFrame.Angles(0, 0.3, 0), 3.2)
		roundBale(facing(at(-1, 66), Vector3.zero) * CFrame.Angles(0, -0.4, 0), 3.0)
		roundBale(facing(at(-3.5, 65), Vector3.zero) * CFrame.new(0, 2.7, 0), 2.8)
		barrel(CFrame.new(at(6, 63)), 1.0, true)
		barrel(CFrame.new(at(8, 66)), 0.9, false)
		crate(facing(at(10, 72), Vector3.zero) * CFrame.new(0, 0.8, 0), Vector3.new(2.6, 1.6, 1.8), nil, rgb(240, 150, 60))
		crate(facing(at(12, 75), Vector3.zero) * CFrame.new(0, 0.8, 0), Vector3.new(2.6, 1.6, 1.8), nil, rgb(236, 110, 90))
		basket(CFrame.new(at(4, 76)), 1.5, rgb(170, 210, 110))
		bench(facing(at(-4, 78), Vector3.zero), 5)
		bush(at(-13, 72), 1.1)
	end
	-- Soft border toward the lane: bushes and flowers, leaving walkways open.
	for _, d in { -14, -5, 5, 14 } do
		local p = at(d + rng:NextNumber(-1.5, 1.5), 83)
		if rng:NextNumber() < 0.6 then
			bush(p, rng:NextNumber(0.8, 1.05))
		else
			flowerClump(p, pick(FLOWERS), 1.1)
			flowerClump(p + Vector3.new(rng:NextNumber(-1.5, 1.5), 0, rng:NextNumber(-1.5, 1.5)), pick(FLOWERS), 0.9)
		end
	end
	-- Flowers along the stall's back.
	flowerPatch(at(-10, 58), 1.4, 2)
	flowerPatch(at(10, 58), 1.4, 2)
end

-- Rounded flagstones: a ring around the fountain plaza and stepping stones
-- along each walkway.
local function flagstones()
	local function stone(p: Vector3, d: number)
		cyl({ Height = 0.3, Diameter = d, CFrame = CFrame.new(p.X, 0.0, p.Z), Material = M.Limestone, Color = vary(COL.stoneCream:Lerp(COL.rockLight, rng:NextNumber(0, 0.6)), 0.01, 0.03, 0.04), decor = true })
	end
	for i = 0, 27 do
		local a = i * 2 * PI / 28 + jit(3)
		stone(polar(a, 15.0 + rng:NextNumber(-0.6, 0.6)), rng:NextNumber(2.4, 3.2))
		if i % 2 == 0 then
			stone(polar(a + 0.11, 18.0 + rng:NextNumber(-0.6, 0.6)), rng:NextNumber(1.8, 2.6))
		end
	end
	for g = 0, 7 do
		local a = math.rad(g * 45)
		local r = 24
		while r < 83.5 do
			local side = (math.floor(r) % 2 == 0) and 1.2 or -1.2
			local p = polar(a, r) + Vector3.new(math.cos(a), 0, -math.sin(a)) * side
			stone(p, rng:NextNumber(2.4, 3.3))
			r += rng:NextNumber(6, 8)
		end
	end
end

local function paveTerrain()
	local terrain = workspace:FindFirstChildOfClass("Terrain")
	if not terrain then
		return
	end
	local ok, err = pcall(function()
		-- Clear anything above the square, then a level sandstone floor (top Y = 0).
		terrain:FillCylinder(CFrame.new(0, 8, 0), 16, INNER_R, Enum.Material.Air)
		terrain:FillCylinder(CFrame.new(0, -2, 0), 4, INNER_R, Enum.Material.Sandstone)
	end)
	if not ok then
		warn("[Market] terrain paving failed:", err)
	end
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------

local function stallAngle(k: number): number
	return math.rad(22.5 - (k - 1) * 45)
end

local function stallFrameCF(k: number): CFrame
	local pos = polar(stallAngle(k), STALL_R, WorldLayout.GROUND_Y)
	return facing(pos, Vector3.new(0, WorldLayout.GROUND_Y, 0))
end

function Market.build(parent: Instance?): Model
	local root = parent or workspace
	lightCount = 0
	paveTerrain()
	local model = Build.model("Market", nil)
	cur = model

	buildFountain(model)

	local stalls = Build.folder("Stalls", model)
	local npcs = Build.folder("NPCs", model)
	local spots = Build.folder("ShopSpots", model)
	local square = group("Square", model)

	for _, shop in Shops do
		local k = shop.stall
		local frame = stallFrameCF(k)
		buildStall(k, shop, stalls, frame)
		local npc = buildNPC(k, shop, npcs, frame)
		-- Teleport spot on the ground ~8 studs in front of the counter, facing the NPC.
		local spotPos = (frame * CFrame.new(0, 0.1, COUNTER_Z - 0.9 - 8)).Position
		local npcPos = (npc.PrimaryPart :: BasePart).CFrame.Position
		local spot = Build.part({
			Name = shop.id,
			Size = Vector3.new(2, 0.2, 2),
			CFrame = facing(spotPos, npcPos),
			Transparency = 1,
			CanCollide = false,
			CanQuery = false,
			CastShadow = false,
			Parent = spots,
		})
		spot:SetAttribute("ShopId", shop.id)
		into(square, function()
			backCluster(k, stallAngle(k), shop)
		end)
	end

	into(square, function()
		-- Garlands across each walkway between neighbouring stalls' front posts.
		for k = 1, 8 do
			local f1 = stallFrameCF(k)
			local f2 = stallFrameCF(k % 8 + 1)
			-- Stall k's left post (x = -POST_X) neighbours stall k+1's right post (x = +POST_X).
			local a = (f1 * CFrame.new(-POST_X, canopyY(FRONT_POST_Z) - 0.4, FRONT_POST_Z)).Position
			local b = (f2 * CFrame.new(POST_X, canopyY(FRONT_POST_Z) - 0.4, FRONT_POST_Z)).Position
			stringLights(a, b, 1.3, 8, k % 2 == 0)
			local a2 = (f1 * CFrame.new(-POST_X, canopyY(BACK_POST_Z) - 0.6, BACK_POST_Z)).Position
			local b2 = (f2 * CFrame.new(POST_X, canopyY(BACK_POST_Z) - 0.6, BACK_POST_Z)).Position
			bunting(a2, b2, 1.8, 7)
		end

		-- Benches and flower tubs around the fountain (at the stall angles,
		-- leaving the walkway ends open).
		for k = 1, 8 do
			local a = stallAngle(k)
			if k % 2 == 1 then
				bench(facing(polar(a, 21), Vector3.zero), 6)
			else
				local c = polar(a, 21)
				roundPlanter(c, 2.2, 1.3)
				bush(c + Vector3.new(0, 1.3, 0), 0.8)
				for i = 0, 2 do
					local fa = i * 2 * PI / 3
					flowerClump(c + Vector3.new(math.cos(fa) * 1.3, 1.3, math.sin(fa) * 1.3), pick(FLOWERS), 0.8)
				end
			end
		end

		-- Four lamp posts at the inner walkway mouths (unlit; garlands give the glow).
		for g = 0, 3 do
			local a = math.rad(45 + g * 90)
			local p = polar(a, 27) + Vector3.new(math.cos(a), 0, -math.sin(a)) * 5
			lampPost(p)
		end

		-- Entrance arch on the south walkway, looking at spawn.
		entranceArch(0, 80)

		flagstones()

		-- Low planters flanking each walkway mouth at the lane edge.
		for g = 0, 7 do
			local a = math.rad(g * 45)
			for _, side in { -1, 1 } do
				local p = polar(a, 83.5) + Vector3.new(math.cos(a), 0, -math.sin(a)) * side * 8
				if g ~= 0 then
					pottedFlowers(CFrame.new(p), 1.4, pick(FLOWERS))
				end
			end
		end
	end)

	model.WorldPivot = CFrame.new(WorldLayout.MARKET_CENTER)
	model.Parent = root
	cur = workspace
	return model
end

return Market
