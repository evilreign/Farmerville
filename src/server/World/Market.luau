-- Market.luau
-- Builds the farmers market in the middle of Farmerville: a cosy open-air
-- square paved in soft warm brick (terrain Brick, painted by Terrain.luau in
-- its voxel pass, flush with the meadow; the pale Cobblestone lane round it
-- fades into the dirt paths), a stone fountain,
-- five market stalls (one per shop in Config/Shops.luau), shopkeepers with
-- shop prompts, garlands of string lights and bunting, cafe tables, a produce
-- cart, hay and crates. There is NO nature in the market (no trees, bushes,
-- flowers, grass tufts or rocks); lamps come from imported assets.
--
-- Imported assets (docs/ASSETS.md) replace the part-built versions when they
-- exist in ReplicatedStorage.Assets: Stalls/Stall_<Shop> (title written on
-- its "Sign" part), NPCs/NPC_<Shop> (static figures; an invisible
-- HumanoidRootPart carries the shop prompt), Props/Market_Fountain (its
-- "Water" part is made to look like water) and Props/Prop_* (benches, carts,
-- crates, barrels, sacks, baskets, planters, notice board, bunting poles, a
-- market sign), scattered round the stalls and the plaza edge. Assets import
-- facing +Z and are turned so their fronts face the market centre.
--
-- Usage (server):  require(script.Parent.Market).build(workspace)
--
-- Layout (top view, +X east, +Z south, origin = market centre):
--   * Everything lives inside WorldLayout.MARKET_INNER_RADIUS (58).
--   * Fountain at the centre (rim radius 8..11.5), flagstones round it,
--     benches at r 17.5.
--   * Five stalls on a ring of radius 34, each facing the centre. Stall k sits
--     at angle 36 - (k - 1) * 72 degrees, where angle = atan2(x, z) (0 = south,
--     towards spawn).
--   * Five open walkways at the multiples of 72 degrees (between the stalls)
--     lead from the lane to the fountain; the south one has the entrance arch
--     (r 55) and lamps at its mouth.
--   * Behind each stall (r 44..54) a themed cluster of props.
--
-- Output (Studio-editable: every container is a Folder, every object is one
-- Model; part-built ones have a PrimaryPart "Root" whose pivot sits on the
-- ground):
--   Market (Folder)
--     Stalls     Models "Stall_<shopId>" (attribute ShopId)
--     NPCs       NPC Models (attribute ShopId; HumanoidRootPart has a
--                ProximityPrompt "ShopPrompt" with attribute ShopId)
--     ShopSpots  invisible Parts named by shop id (attribute ShopId), on the
--                ground ~8 studs in front of each counter, LookVector pointing
--                at the NPC. Used for teleporting players to shops.
--     Decor      fountain, arch, benches, cafe sets, carts, crates, garlands,
--                props... one Model each
--     Lamps      imported lamp assets
--     Paving     loose flagstone Parts (a pale ring round the fountain)

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Build = require(Shared.Util.Build)
local Assets = require(Shared.Util.Assets)
local WorldLayout = require(Shared.Config.WorldLayout)
local Shops = require(Shared.Config.Shops)

local Market = {}

-------------------------------------------------------------------------------
-- Constants and palette (docs/ART_STYLE.md)
-------------------------------------------------------------------------------

local PI = math.pi
local M = Enum.Material

local STALL_R = 34
local STALL_COUNT = 5
local STEP_DEG = 360 / STALL_COUNT
local MAX_LIGHTS = 16
local PLAZA_FLOOR_TOP = 0.15 -- the brick floor part sits this far above the terrain
-- Everything in the market stands on the brick floor part, not the terrain.
local GY = WorldLayout.GROUND_Y + PLAZA_FLOOR_TOP

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

local COL = {
	leafLight = rgb(150, 205, 80),
	leafMid = rgb(104, 172, 64),
	leafDeep = rgb(62, 124, 52),
	blossom = rgb(246, 186, 206),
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

local BLOOMS = {
	rgb(246, 150, 170),
	rgb(250, 214, 96),
	rgb(186, 150, 226),
	rgb(250, 246, 236),
	rgb(250, 170, 110),
	rgb(140, 170, 236),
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

local function cyl(props: { [string]: any }): Part
	return Build.cylinder(prep(props))
end

local function cylBetween(a: Vector3, b: Vector3, d: number, props: { [string]: any }): Part
	return Build.cylinderBetween(a, b, d, prep(props))
end

local function beam(a: Vector3, b: Vector3, props: { [string]: any }, up: Vector3?): Part
	return Build.beam(a, b, prep(props), up)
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
	return Vector3.new(math.sin(angle) * r, y or GY, math.cos(angle) * r)
end

-- Upright CFrame at pos facing a target (horizontal).
local function facing(pos: Vector3, target: Vector3): CFrame
	local t = Vector3.new(target.X, pos.Y, target.Z)
	return CFrame.lookAt(pos, t)
end

local CENTER = Vector3.new(0, GY, 0)

local function pastel(c: Color3): Color3
	return c:Lerp(COL.cream, 0.42)
end

-- Gives a finished object Model an invisible "Root" PrimaryPart that spans
-- its footprint, bottom on the ground, with the pivot exactly at `base` (on
-- the ground), so it can be moved as one piece in Studio and snaps flush.
local function finishObject(m: Model, base: CFrame)
	local minX, minZ, maxX, maxY, maxZ = math.huge, math.huge, -math.huge, 0.5, -math.huge
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			local cf = base:ToObjectSpace(d.CFrame)
			local s = d.Size / 2
			local r, u, l = cf.RightVector, cf.UpVector, cf.LookVector
			local ex = math.abs(r.X) * s.X + math.abs(u.X) * s.Y + math.abs(l.X) * s.Z
			local ey = math.abs(r.Y) * s.X + math.abs(u.Y) * s.Y + math.abs(l.Y) * s.Z
			local ez = math.abs(r.Z) * s.X + math.abs(u.Z) * s.Y + math.abs(l.Z) * s.Z
			local p = cf.Position
			minX, maxX = math.min(minX, p.X - ex), math.max(maxX, p.X + ex)
			minZ, maxZ = math.min(minZ, p.Z - ez), math.max(maxZ, p.Z + ez)
			maxY = math.max(maxY, p.Y + ey)
		end
	end
	if minX > maxX then
		minX, maxX, minZ, maxZ = -0.5, 0.5, -0.5, 0.5
	end
	local size = Vector3.new(math.max(maxX - minX, 0.5), maxY, math.max(maxZ - minZ, 0.5))
	local root = Build.part({
		Name = "Root",
		Size = size,
		CFrame = base * CFrame.new((minX + maxX) / 2, maxY / 2, (minZ + maxZ) / 2),
		Transparency = 1,
		CanCollide = false,
		CanQuery = false,
		CastShadow = false,
		Parent = m,
	})
	root.PivotOffset = root.CFrame:ToObjectSpace(base)
	m.PrimaryPart = root
end

-- Builds one object: a Model in `folder` whose parts fn creates (into cur).
local function object(name: string, folder: Instance, base: CFrame, fn: () -> ()): Model
	local m = Instance.new("Model")
	m.Name = name
	into(m, fn)
	finishObject(m, base)
	m.Parent = folder
	return m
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
-- Imported assets. The market is a brick plaza: NO nature assets (trees,
-- bushes, flowers, grass, rocks) are placed anywhere in it. Lamps, and the
-- market's own building/prop assets (Stalls, NPCs, Props; see docs/ASSETS.md)
-- are used when they have been imported, otherwise the part-built versions.
-------------------------------------------------------------------------------

local folders: { [string]: Instance } = {}

-- Shop id -> imported asset names.
Market.STALL_ASSETS = { decor = "Stall_Decor", fences = "Stall_Fences", water = "Stall_Water", feed = "Stall_Food", builder = "Stall_Builder" }
Market.NPC_ASSETS = { decor = "NPC_Decor", fences = "NPC_Fences", water = "NPC_Water", feed = "NPC_Food", builder = "NPC_Builder" }

local function templateSize(template: Instance): Vector3
	if template:IsA("Model") then
		local _, size = template:GetBoundingBox()
		return size
	elseif template:IsA("BasePart") then
		return template.Size
	end
	return Vector3.zero
end

-- Scale that brings a template to roughly `want` studs (its widest horizontal
-- side, or its height when byHeight). Assets made at the right size keep
-- scale 1; only ones that are far off (outside 0.5x..2x) are rescaled.
local function fitScale(template: Instance, want: number?, byHeight: boolean?): number
	if not want then
		return 1
	end
	local size = templateSize(template)
	local have = if byHeight then size.Y else math.max(size.X, size.Z)
	if have <= 0 then
		return 1
	end
	local ratio = want / have
	if ratio > 2 or ratio < 0.5 then
		return ratio
	end
	return 1
end

-- Places an imported asset with its base on the ground CFrame `base`, its
-- front facing base.LookVector (assets import facing +Z, so they are turned
-- half a turn). Returns the new Model (its own object in `folder`).
local function spawnAsset(template: Instance, base: CFrame, folder: Instance, name: string?, want: number?, byHeight: boolean?): Model
	local m = Assets.spawn(template, base * CFrame.Angles(0, PI, 0), fitScale(template, want, byHeight), folder)
	if name then
		m.Name = name
	end
	return m
end

-- An imported market prop by name (category Props), or nil.
local function propTemplate(name: string): Instance?
	return Assets.get("Props", name)
end

-- Places prop `name` at `base` if it has been imported; otherwise builds the
-- part version with `fallback` (an object() builder) when one is given.
local function propOr(name: string, base: CFrame, objName: string, fallback: (() -> ())?, want: number?): Model?
	local t = propTemplate(name)
	if t then
		return spawnAsset(t, base, folders.Decor, objName, want)
	end
	if fallback then
		return object(objName, folders.Decor, base, fallback)
	end
	return nil
end

-- Lamps: picks a template matching `contains`, sizes it by its kind (a garden
-- lamp is short, a post is tall) and faces it along `look`.
local function lamp(contains: string, pos: Vector3, look: Vector3?)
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
	local dir = look or Vector3.new(0, 0, -1)
	local yaw = math.atan2(-dir.X, -dir.Z)
	return Assets.spawn(template, CFrame.new(pos) * CFrame.Angles(0, yaw, 0), scale, folders.Lamps)
end

-------------------------------------------------------------------------------
-- Small props (all build into `cur`; base = ground CFrame unless noted)
-------------------------------------------------------------------------------

-- Produce heaped in a container opening. cf = centre of the opening (Y up).
local PRODUCE = {
	apples = rgb(214, 72, 60),
	greenApples = rgb(170, 206, 96),
	carrots = rgb(240, 132, 48),
	cabbages = rgb(160, 206, 110),
	pumpkins = rgb(236, 132, 52),
	corn = rgb(246, 206, 92),
	potatoes = rgb(206, 176, 124),
	grain = rgb(232, 196, 110),
	turnips = rgb(236, 220, 214),
}

local function produceTop(cf: CFrame, w: number, d: number, kind: string)
	local c = PRODUCE[kind] or PRODUCE.apples
	-- Heap: a level fill so the container reads as full.
	part({ Size = Vector3.new(w * 0.96, 0.24, d * 0.96), CFrame = cf * CFrame.new(0, -0.06, 0), Material = M.SmoothPlastic, Color = vary(c:Lerp(COL.soil, 0.18)), decor = true })
	if kind == "carrots" or kind == "corn" then
		local n = math.clamp(math.floor(d / 0.5), 2, 4)
		for i = 1, n do
			local z = (i - (n + 1) / 2) * (d * 0.9 / n)
			local len = w * rng:NextNumber(0.62, 0.78)
			local dia = if kind == "corn" then 0.42 else 0.3
			local x = rng:NextNumber(-0.1, 0.1) * w
			cyl({ Height = len, Diameter = dia, CFrame = cf * CFrame.new(x, 0.14, z) * CFrame.Angles(0, jit(10), PI / 2), Color = vary(c, 0.01, 0.05, 0.05), decor = true })
			-- Leafy top / husk at one end.
			wedge({ Size = Vector3.new(0.1, 0.42, 0.5), CFrame = cf * CFrame.new(x + len / 2 + 0.18, 0.24, z) * CFrame.Angles(0, PI / 2, 0), Color = vary(COL.leafMid), decor = true })
		end
	elseif kind == "pumpkins" then
		local n = math.max(1, math.floor(w / 1.2))
		for i = 1, n do
			local x = (i - (n + 1) / 2) * (w / n)
			local dia = math.min(w / n, d) * 0.9
			cyl({ Height = dia * 0.62, Diameter = dia, CFrame = cf * CFrame.new(x, dia * 0.24, 0), Color = vary(c, 0.01, 0.05, 0.05), decor = true })
			cyl({ Height = 0.32, Diameter = 0.16, CFrame = cf * CFrame.new(x, dia * 0.55 + 0.1, 0), Color = rgb(120, 140, 70), decor = true })
		end
	elseif kind == "cabbages" then
		local n = math.max(1, math.floor(w / 0.9))
		for i = 1, n do
			local x = (i - (n + 1) / 2) * (w / n)
			local dia = math.min(w / n, d) * 0.88
			cyl({ Height = dia * 0.55, Diameter = dia, CFrame = cf * CFrame.new(x, dia * 0.2, 0), Color = vary(c), decor = true })
			cyl({ Height = dia * 0.5, Diameter = dia * 1.15, CFrame = cf * CFrame.new(x, dia * 0.12, 0) * CFrame.Angles(0, jit(40), 0), Color = vary(COL.leafMid), decor = true })
		end
	elseif kind == "grain" then
		wedge({ Size = Vector3.new(w * 0.8, 0.35, d * 0.45), CFrame = cf * CFrame.new(0, 0.22, -d * 0.22), Color = vary(c), decor = true })
		wedge({ Size = Vector3.new(w * 0.8, 0.35, d * 0.45), CFrame = cf * CFrame.new(0, 0.22, d * 0.22) * CFrame.Angles(0, PI, 0), Color = vary(c), decor = true })
	else -- apples, potatoes, turnips: little upright rounds in a grid
		local nx = math.clamp(math.floor(w / 0.68), 1, 4)
		local nz = math.clamp(math.floor(d / 0.68), 1, 3)
		for ix = 1, nx do
			for iz = 1, nz do
				local x = (ix - (nx + 1) / 2) * (w / nx)
				local z = (iz - (nz + 1) / 2) * (d / nz)
				cyl({ Height = 0.4, Diameter = math.min(w / nx, d / nz) * 0.86, CFrame = cf * CFrame.new(x, 0.12, z), Color = vary(c, 0.01, 0.06, 0.07), decor = true })
			end
		end
	end
end

-- Wooden crate centred at cf (Y up), optionally full of produce.
local function crate(cf: CFrame, size: Vector3, kind: string?)
	part({ Size = size, CFrame = cf, Material = M.Wood, Color = vary(COL.timber, 0.01, 0.04, 0.05) })
	for _, z in { -1, 1 } do
		part({ Size = Vector3.new(size.X * 1.02, size.Y * 0.2, 0.12), CFrame = cf * CFrame.new(0, size.Y * 0.3, z * (size.Z / 2 + 0.02)), Material = M.Wood, Color = vary(COL.timberLight, 0.01, 0.04, 0.05), decor = true })
		part({ Size = Vector3.new(size.X * 1.02, size.Y * 0.2, 0.12), CFrame = cf * CFrame.new(0, -size.Y * 0.25, z * (size.Z / 2 + 0.02)), Material = M.Wood, Color = vary(COL.timberLight, 0.01, 0.04, 0.05), decor = true })
	end
	if kind then
		produceTop(cf * CFrame.new(0, size.Y / 2, 0), size.X * 0.9, size.Z * 0.9, kind)
	end
end

local function basket(base: CFrame, d: number, kind: string?)
	cyl({ Height = d * 0.5, Diameter = d, CFrame = base * CFrame.new(0, d * 0.25, 0), Material = M.Fabric, Color = vary(COL.straw, 0.01, 0.05, 0.05), decor = true })
	cyl({ Height = d * 0.1, Diameter = d * 1.08, CFrame = base * CFrame.new(0, d * 0.5, 0), Material = M.Fabric, Color = vary(COL.timberLight), decor = true })
	if kind then
		local c = PRODUCE[kind] or PRODUCE.apples
		cyl({ Height = 0.12, Diameter = d * 0.9, CFrame = base * CFrame.new(0, d * 0.5, 0), Color = vary(c:Lerp(COL.soil, 0.15)), decor = true })
		for i = 0, 2 do
			local a = i * 2 * PI / 3
			cyl({ Height = d * 0.24, Diameter = d * 0.34, CFrame = base * CFrame.new(math.cos(a) * d * 0.2, d * 0.6, math.sin(a) * d * 0.2), Color = vary(c, 0.02, 0.06, 0.06), decor = true })
		end
	end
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

local function barrel(base: CFrame, s: number, top: string?)
	cyl({ Height = 2.4 * s, Diameter = 1.9 * s, CFrame = base * CFrame.new(0, 1.2 * s, 0), Material = M.Wood, Color = vary(COL.timber) })
	cyl({ Height = 1.2 * s, Diameter = 2.1 * s, CFrame = base * CFrame.new(0, 1.2 * s, 0), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	for _, y in { 0.35, 2.05 } do
		cyl({ Height = 0.18 * s, Diameter = 2.0 * s, CFrame = base * CFrame.new(0, y * s, 0), Material = M.Metal, Color = COL.metalDark, decor = true })
	end
	if top == "water" then
		cyl({ Height = 0.06, Diameter = 1.7 * s, CFrame = base * CFrame.new(0, 2.34 * s, 0), Material = M.Glass, Color = COL.water, Transparency = 0.25, decor = true })
	elseif top then
		local c = PRODUCE[top] or PRODUCE.apples
		cyl({ Height = 0.12, Diameter = 1.75 * s, CFrame = base * CFrame.new(0, 2.38 * s, 0), Color = vary(c:Lerp(COL.soil, 0.15)), decor = true })
		for i = 0, 3 do
			local a = i * PI / 2 + 0.4
			cyl({ Height = 0.36 * s, Diameter = 0.55 * s, CFrame = base * CFrame.new(math.cos(a) * 0.42 * s, 2.5 * s, math.sin(a) * 0.42 * s), Color = vary(c, 0.02, 0.06, 0.06), decor = true })
		end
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

-- Tied grain sack (no spheres: a soft body, a tapered neck and a tuft).
local function sack(base: CFrame, s: number, color: Color3)
	cyl({ Height = 1.7 * s, Diameter = 1.5 * s, CFrame = base * CFrame.new(0, 0.85 * s, 0), Material = M.Fabric, Color = vary(color, 0.01, 0.05, 0.05) })
	cyl({ Height = 0.45 * s, Diameter = 1.15 * s, CFrame = base * CFrame.new(0, 1.85 * s, 0), Material = M.Fabric, Color = vary(color, 0.01, 0.05, 0.05), decor = true })
	cyl({ Height = 0.2 * s, Diameter = 0.55 * s, CFrame = base * CFrame.new(0, 2.15 * s, 0), Material = M.Fabric, Color = COL.timberDark, decor = true })
	cyl({ Height = 0.35 * s, Diameter = 0.75 * s, CFrame = base * CFrame.new(0, 2.42 * s, 0), Material = M.Fabric, Color = vary(color), decor = true })
	part({ Size = Vector3.new(0.9 * s, 0.5 * s, 0.05), CFrame = base * CFrame.new(0, 1.0 * s, -0.76 * s), Material = M.Fabric, Color = COL.cream, decor = true })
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

-- Square hay bale (base on the ground, long axis along X).
local function squareBale(base: CFrame)
	part({ Size = Vector3.new(3.0, 1.5, 1.7), CFrame = base * CFrame.new(0, 0.75, 0), Material = M.Fabric, Color = vary(COL.straw, 0.01, 0.05, 0.05) })
	for _, x in { -0.75, 0.75 } do
		part({ Size = Vector3.new(0.12, 1.54, 1.74), CFrame = base * CFrame.new(x, 0.75, 0), Material = M.Fabric, Color = COL.timberLight, decor = true })
	end
end

-- Hanging lantern: cap, warm glass body, base. top = hook point.
local function lanternAt(top: CFrame, s: number, withLight: boolean): BasePart
	cylBetween(top.Position, (top * CFrame.new(0, -0.6 * s, 0)).Position, 0.06 * s, { Material = M.Metal, Color = COL.metalDark, decor = true })
	cyl({ Height = 0.25 * s, Diameter = 0.9 * s, CFrame = top * CFrame.new(0, -0.7 * s, 0), Material = M.Metal, Color = COL.metalDark, decor = true })
	local glow = cyl({ Height = 1.0 * s, Diameter = 0.7 * s, CFrame = top * CFrame.new(0, -1.3 * s, 0), Material = M.Neon, Color = COL.lamp, Transparency = 0.1, decor = true })
	cyl({ Height = 0.2 * s, Diameter = 0.85 * s, CFrame = top * CFrame.new(0, -1.9 * s, 0), Material = M.Metal, Color = COL.metalDark, decor = true })
	if withLight then
		pointLight(glow, 14, 0.8)
	end
	return glow
end

-- A wooden bench. base = ground CFrame, the sitter faces base.LookVector.
local function bench(base: CFrame, len: number?)
	local L = len or 6
	for _, x in { -L / 2 + 0.6, L / 2 - 0.6 } do
		part({ Size = Vector3.new(0.7, 1.5, 1.6), CFrame = base * CFrame.new(x, 0.75, 0), Material = M.Limestone, Color = vary(COL.rockLight) })
	end
	for i = 0, 2 do
		part({ Size = Vector3.new(L, 0.22, 0.55), CFrame = base * CFrame.new(0, 1.6, -0.6 + i * 0.6), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	for _, x in { -L / 2 + 0.6, L / 2 - 0.6 } do
		beam((base * CFrame.new(x, 1.6, 0.85)).Position, (base * CFrame.new(x, 3.2, 1.05)).Position, { Width = 0.3, Thickness = 0.3, Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	end
	for _, y in { 2.3, 2.9 } do
		part({ Size = Vector3.new(L, 0.42, 0.16), CFrame = base * CFrame.new(0, y, 0.9 + (y - 1.6) * 0.12) * CFrame.Angles(math.rad(-7), 0, 0), Material = M.Wood, Color = vary(COL.timber), decor = true })
	end
	part({ Name = "Seat", Size = Vector3.new(L, 1.7, 1.6), CFrame = base * CFrame.new(0, 0.85, 0), Transparency = 1, CanQuery = false, CastShadow = false })
end

-- Terracotta pot with soil (a plant asset is placed on top separately).
local function pot(base: CFrame, s: number)
	cyl({ Height = 0.9 * s, Diameter = 1.0 * s, CFrame = base * CFrame.new(0, 0.45 * s, 0), Material = M.Plaster, Color = vary(COL.terracotta) })
	cyl({ Height = 0.22 * s, Diameter = 1.2 * s, CFrame = base * CFrame.new(0, 0.86 * s, 0), Material = M.Plaster, Color = vary(COL.terracotta), decor = true })
	cyl({ Height = 0.06, Diameter = 0.9 * s, CFrame = base * CFrame.new(0, 0.95 * s, 0), Material = M.Sand, Color = vary(COL.soil), decor = true })
end

-------------------------------------------------------------------------------
-- Fountain (centre)
-------------------------------------------------------------------------------

-- Fountain water: a light, clear blue-green Glass sheet. (The old darker
-- teal with reflectance read as a dark disc from most angles.)
local WATER_LOOK = { Material = M.Glass, Color = rgb(150, 214, 220), Transparency = 0.35, Reflectance = 0.04 }
Market.WATER_LOOK = WATER_LOOK

local function waterDisc(y: number, d: number, h: number?)
	cyl({ Name = "Water", Height = h or 0.2, Diameter = d, CFrame = CFrame.new(0, y, 0), Material = WATER_LOOK.Material, Color = WATER_LOOK.Color, Transparency = WATER_LOOK.Transparency, Reflectance = WATER_LOOK.Reflectance, decor = true })
end

local function waterCurtain(r: number, yTop: number, yBottom: number, count: number)
	for i = 0, count - 1 do
		local a = i * 2 * PI / count
		part({
			Name = "Spill",
			Size = Vector3.new(2 * PI * r / count * 0.98, yTop - yBottom, 0.08),
			CFrame = CFrame.new(polar(a, r, GY + (yTop + yBottom) / 2)) * CFrame.Angles(0, a, 0),
			Material = M.Glass,
			Color = rgb(196, 234, 240),
			Transparency = 0.5,
			decor = true,
		})
	end
end

local function buildFountain()
	-- Low stone step and an octagonal-ish basin wall with a coping ring.
	cyl({ Height = 0.5, Diameter = 23, CFrame = CFrame.new(0, GY + 0.25, 0), Material = M.Limestone, Color = vary(COL.stoneCream) })
	cyl({ Height = 1.9, Diameter = 20, CFrame = CFrame.new(0, GY + 1.2, 0), Material = M.Limestone, Color = vary(COL.rock) })
	local segs = 20
	for i = 0, segs - 1 do
		local a0 = i * 2 * PI / segs
		local a1 = (i + 1) * 2 * PI / segs
		beam(polar(a0, 9.7, GY + 2.2), polar(a1, 9.7, GY + 2.2), { Width = 1.5, Thickness = 0.5, Material = M.Limestone, Color = vary(COL.rockLight, 0.01, 0.03, 0.04), decor = true })
	end
	waterDisc(GY + 1.95, 18.6, 0.3)
	-- Lily pads floating on the basin.
	for _ = 1, 6 do
		local a = rng:NextNumber(0, 2 * PI)
		local r = rng:NextNumber(5.2, 8.2)
		cyl({ Height = 0.06, Diameter = rng:NextNumber(1.1, 1.7), CFrame = CFrame.new(polar(a, r, GY + 2.13)), Color = vary(COL.leafMid), decor = true })
	end
	-- Pedestal and lower bowl.
	cyl({ Height = 1.0, Diameter = 4.6, CFrame = CFrame.new(0, GY + 2.4, 0), Material = M.Limestone, Color = vary(COL.rock) })
	cyl({ Height = 3.6, Diameter = 2.6, CFrame = CFrame.new(0, GY + 4.6, 0), Material = M.Limestone, Color = vary(COL.stoneCream) })
	cyl({ Height = 0.5, Diameter = 3.2, CFrame = CFrame.new(0, GY + 3.2, 0), Material = M.Limestone, Color = vary(COL.rockLight), decor = true })
	cyl({ Height = 0.6, Diameter = 4.2, CFrame = CFrame.new(0, GY + 6.5, 0), Material = M.Limestone, Color = vary(COL.rockLight) })
	cyl({ Height = 0.8, Diameter = 8.6, CFrame = CFrame.new(0, GY + 7.1, 0), Material = M.Limestone, Color = vary(COL.rockLight) })
	cyl({ Height = 0.3, Diameter = 9.0, CFrame = CFrame.new(0, GY + 7.55, 0), Material = M.Limestone, Color = vary(COL.stoneCream), decor = true })
	waterDisc(GY + 7.6, 8.0, 0.12)
	waterCurtain(4.62, 7.5, 2.0, 14)
	-- Upper pedestal and bowl.
	cyl({ Height = 2.6, Diameter = 1.4, CFrame = CFrame.new(0, GY + 8.8, 0), Material = M.Limestone, Color = vary(COL.stoneCream) })
	cyl({ Height = 0.4, Diameter = 1.9, CFrame = CFrame.new(0, GY + 8.0, 0), Material = M.Limestone, Color = vary(COL.rockLight), decor = true })
	cyl({ Height = 0.6, Diameter = 4.6, CFrame = CFrame.new(0, GY + 10.3, 0), Material = M.Limestone, Color = vary(COL.rockLight) })
	waterDisc(GY + 10.62, 4.1, 0.08)
	waterCurtain(2.42, 10.55, 7.6, 10)
	-- Finial with a soft upward spray.
	cyl({ Height = 0.9, Diameter = 0.8, CFrame = CFrame.new(0, GY + 11.0, 0), Material = M.Limestone, Color = vary(COL.stoneCream), decor = true })
	-- (No particle sprays: the built-in sparkle texture showed as small dark
	-- squares in play tests. The water curtains carry the look.)
	cyl({ Name = "Spout", Height = 0.5, Diameter = 1.1, CFrame = CFrame.new(0, GY + 11.6, 0), Material = M.Limestone, Color = vary(COL.stoneCream), decor = true })
	local glow = part({ Name = "UnderGlow", Size = Vector3.new(1, 1, 1), CFrame = CFrame.new(0, GY + 2.6, 0), Transparency = 1, decor = true })
	pointLight(glow, 16, 0.6)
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
	part({ Size = Vector3.new(13.8, 0.45, 0.45), CFrame = L(0, 0.22, -2.2), Material = M.Wood, Color = vary(COL.timberDark), decor = true })

	-- Square timber posts on stone footings with simple caps.
	for _, x in { -POST_X, POST_X } do
		for _, z in { FRONT_POST_Z, BACK_POST_Z } do
			local h = canopyY(z) - 0.15
			part({ Size = Vector3.new(1.3, 0.55, 1.3), CFrame = L(x, 0.27, z), Material = M.Limestone, Color = vary(COL.rock) })
			part({ Size = Vector3.new(0.7, h, 0.7), CFrame = L(x, h / 2, z), Material = M.Wood, Color = vary(wood) })
			part({ Size = Vector3.new(0.9, 0.3, 0.9), CFrame = L(x, h - 0.1, z), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
		end
		beam(L(x, canopyY(FRONT_POST_Z) - 0.5, FRONT_POST_Z).Position, L(x, canopyY(BACK_POST_Z) - 0.5, BACK_POST_Z).Position, { Width = 0.5, Thickness = 0.5, Material = M.Wood, Color = vary(wood), decor = true })
	end
	for _, z in { FRONT_POST_Z, BACK_POST_Z } do
		part({ Size = Vector3.new(POST_X * 2, 0.55, 0.55), CFrame = L(0, canopyY(z) - 0.45, z), Material = M.Wood, Color = vary(wood), decor = true })
	end
	-- Corner braces at the front.
	for _, sx in { -1, 1 } do
		local x = sx * POST_X
		local y = canopyY(FRONT_POST_Z) - 0.45
		beam(L(x, y - 1.6, FRONT_POST_Z).Position, L(x - sx * 1.6, y, FRONT_POST_Z).Position, { Width = 0.3, Thickness = 0.3, Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	end

	-- Back wall: cream plaster panel framed in timber.
	part({ Size = Vector3.new(12.4, 7.4, 0.35), CFrame = L(0, DECK_TOP + 3.7, 4.65), Material = M.Plaster, Color = vary(COL.cream, 0.005, 0.02, 0.03) })
	part({ Size = Vector3.new(12.8, 0.5, 0.55), CFrame = L(0, DECK_TOP + 7.45, 4.65), Material = M.Wood, Color = vary(wood), decor = true })
	part({ Size = Vector3.new(12.6, 0.5, 0.5), CFrame = L(0, DECK_TOP + 0.25, 4.65), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	for _, x in { -3.2, 3.2 } do
		part({ Size = Vector3.new(0.4, 7.2, 0.5), CFrame = L(x, DECK_TOP + 3.7, 4.65), Material = M.Wood, Color = vary(wood), decor = true })
	end

	-- Shelves on the inside of the back wall.
	for _, y in SHELF_LEVELS do
		part({ Size = Vector3.new(11.6, 0.22, 1.1), CFrame = L(0, DECK_TOP + y, SHELF_Z + 0.15), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	end

	-- Counter: timber body, pastel painted front with cream stripes, a thick top.
	local accentSoft = pastel(shop.accent)
	part({ Size = Vector3.new(11.4, 3.1, 1.4), CFrame = L(0, 1.55, COUNTER_Z), Material = M.Wood, Color = vary(wood) })
	part({ Size = Vector3.new(10.4, 2.3, 0.1), CFrame = L(0, 1.65, COUNTER_Z - 0.72), Material = M.SmoothPlastic, Color = accentSoft })
	for i = -2, 2 do
		part({ Size = Vector3.new(0.75, 2.3, 0.12), CFrame = L(i * 2.1, 1.65, COUNTER_Z - 0.73), Material = M.SmoothPlastic, Color = COL.cream, decor = true })
	end
	part({ Size = Vector3.new(11.8, 0.45, 1.7), CFrame = L(0, 0.22, COUNTER_Z), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	part({ Size = Vector3.new(12.0, 0.3, 2.0), CFrame = L(0, COUNTER_TOP - 0.15, COUNTER_Z), Material = M.Wood, Color = vary(COL.timberLight) })
	for _, x in { -5.75, 5.75 } do
		part({ Size = Vector3.new(0.6, 3.1, 0.6), CFrame = L(x, 1.55, COUNTER_Z - 0.7), Material = M.Wood, Color = vary(wood), decor = true })
	end
end

-- Striped fabric canopy: two-slope stripes, rolled edges and a scalloped valance.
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
	for j = 1, 3 do
		local z, y = CANOPY[j][1], CANOPY[j][2]
		cyl({ Height = HALF_W * 2 + 0.8, Diameter = j == 2 and 0.34 or 0.42, CFrame = L(0, y + 0.02, z) * CFrame.Angles(0, 0, PI / 2), Material = M.Fabric, Color = j == 2 and accentSoft or COL.cream, decor = true })
	end
	for _, x in { -HALF_W - 0.3, HALF_W + 0.3 } do
		for j = 1, 2 do
			cylBetween(L(x, CANOPY[j][2], CANOPY[j][1]).Position, L(x, CANOPY[j + 1][2], CANOPY[j + 1][1]).Position, 0.38, { Material = M.Fabric, Color = accentSoft, decor = true })
		end
	end
	local fz, fy = CANOPY[3][1], CANOPY[3][2]
	part({ Size = Vector3.new(HALF_W * 2 + 0.6, 0.7, 0.12), CFrame = L(0, fy - 0.4, fz), Material = M.Fabric, Color = accentSoft, decor = true })
	local n = 10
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
end

-- Hanging sign board under the canopy front, and a sign on the back wall.
local function stallSigns(L: LFn, shop: any)
	local y = 6.75
	local z = FRONT_POST_Z - 0.05
	local board = part({ Name = "Sign", Size = Vector3.new(8.4, 1.7, 0.22), CFrame = L(0, y, z), Material = M.SmoothPlastic, Color = COL.cream, CanCollide = false })
	surfaceText(board, Enum.NormalId.Front, shop.title, COL.signText)
	surfaceText(board, Enum.NormalId.Back, shop.title, COL.signText)
	for _, dy in { -0.92, 0.92 } do
		part({ Size = Vector3.new(8.7, 0.28, 0.3), CFrame = L(0, y + dy, z), Material = M.Wood, Color = COL.signGreen, decor = true })
	end
	for _, dx in { -4.35, 4.35 } do
		part({ Size = Vector3.new(0.28, 2.1, 0.3), CFrame = L(dx, y, z), Material = M.Wood, Color = COL.signGreen, decor = true })
	end
	for _, dx in { -3.2, 3.2 } do
		cylBetween(L(dx, y + 0.95, z).Position, L(dx, canopyY(FRONT_POST_Z) - 0.5, FRONT_POST_Z).Position, 0.1, { Material = M.Metal, Color = COL.metalDark, decor = true })
	end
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
		part({ Size = Vector3.new(8.3, 0.24, 0.26), CFrame = L(0, DECK_TOP + 5.6 + dy, 4.98), Material = M.Wood, Color = COL.timberLight, decor = true })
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
			part({ Size = Vector3.new(0.45, 2.6, 0.18), CFrame = base * CFrame.new(i * 0.75, 1.3, 0), Material = M.Wood, Color = vary(COL.cream, 0.005, 0.02, 0.03) })
			-- Pointed picket tip (two thin wedges).
			wedge({ Size = Vector3.new(0.18, 0.35, 0.225), CFrame = base * CFrame.new(i * 0.75 - 0.1125, 2.775, 0) * CFrame.Angles(0, PI / 2, 0), Material = M.Wood, Color = COL.cream, decor = true })
			wedge({ Size = Vector3.new(0.18, 0.35, 0.225), CFrame = base * CFrame.new(i * 0.75 + 0.1125, 2.775, 0) * CFrame.Angles(0, -PI / 2, 0), Material = M.Wood, Color = COL.cream, decor = true })
		end
		for _, y in { 0.8, 2.0 } do
			part({ Size = Vector3.new(3.8, 0.26, 0.14), CFrame = base * CFrame.new(0, y, 0.16), Material = M.Wood, Color = vary(COL.cream), decor = true })
		end
	elseif style == "rail" then
		for _, x in { -1.9, 1.9 } do
			part({ Size = Vector3.new(0.55, 3.2, 0.55), CFrame = base * CFrame.new(x, 1.6, 0), Material = M.Wood, Color = vary(COL.timberDark) })
		end
		for _, y in { 1.1, 2.3 } do
			cyl({ Height = 3.8, Diameter = 0.34, CFrame = base * CFrame.new(0, y, 0) * CFrame.Angles(0, 0, PI / 2 + jit(2)), Material = M.Wood, Color = vary(COL.timber), decor = true })
		end
	else -- stone posts and rope
		for _, x in { -1.9, 1.9 } do
			part({ Size = Vector3.new(0.8, 2.6, 0.8), CFrame = base * CFrame.new(x, 1.3, 0), Material = M.Limestone, Color = vary(COL.rock) })
			part({ Size = Vector3.new(1.0, 0.3, 1.0), CFrame = base * CFrame.new(x, 2.7, 0), Material = M.Limestone, Color = vary(COL.rockLight), decor = true })
		end
		local a = base * CFrame.new(-1.9, 2.2, 0)
		local m = base * CFrame.new(0, 1.6, 0)
		local b = base * CFrame.new(1.9, 2.2, 0)
		cylBetween(a.Position, m.Position, 0.2, { Material = M.Fabric, Color = COL.burlap, decor = true })
		cylBetween(m.Position, b.Position, 0.2, { Material = M.Fabric, Color = COL.burlap, decor = true })
	end
end

local function giftCrate(cf: CFrame, s: number, color: Color3)
	part({ Size = Vector3.new(s, s, s), CFrame = cf, Material = M.SmoothPlastic, Color = vary(color, 0.01, 0.04, 0.04) })
	part({ Size = Vector3.new(s * 1.02, s * 1.02, s * 0.18), CFrame = cf, Material = M.Fabric, Color = COL.cream, decor = true })
	part({ Size = Vector3.new(s * 0.18, s * 1.02, s * 1.02), CFrame = cf, Material = M.Fabric, Color = COL.cream, decor = true })
	-- Bow: two small flat loops.
	for _, dx in { -1, 1 } do
		wedge({ Size = Vector3.new(0.08, s * 0.22, s * 0.3), CFrame = cf * CFrame.new(dx * s * 0.15, s * 0.62, 0) * CFrame.Angles(0, dx * PI / 2, 0), Material = M.Fabric, Color = COL.cream, decor = true })
	end
end

local function trough(base: CFrame, len: number, withWater: boolean)
	part({ Size = Vector3.new(len, 1.2, 1.8), CFrame = base * CFrame.new(0, 0.85, 0), Material = M.Wood, Color = vary(COL.timber) })
	for _, z in { -0.9, 0.9 } do
		part({ Size = Vector3.new(len + 0.1, 0.3, 0.3), CFrame = base * CFrame.new(0, 1.45, z), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	end
	for _, x in { -len / 2 + 0.4, len / 2 - 0.4 } do
		part({ Size = Vector3.new(0.4, 0.3, 2.1), CFrame = base * CFrame.new(x, 0.15, 0), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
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
	for _, x in { -0.75, 0.75 } do
		cylBetween((base * CFrame.new(x, 1.2, -1.6)).Position, (base * CFrame.new(x, 1.9, 2.6)).Position, 0.2, { Material = M.Wood, Color = vary(COL.timber), decor = true })
		cylBetween((base * CFrame.new(x, 1.3, 0.8)).Position, (base * CFrame.new(x, 0.05, 1.0)).Position, 0.18, { Material = M.Metal, Color = COL.metalDark, decor = true })
	end
end

-- Chalkboard A-frame sign. base faces customers along base.LookVector.
local function chalkboard(base: CFrame, text: string)
	for _, s in { -1, 1 } do
		local tilt = base * CFrame.new(0, 1.9, s * 0.45) * CFrame.Angles(s * math.rad(-12), 0, 0)
		local b = part({ Name = if s == -1 then "Chalkboard" else "ChalkboardBack", Size = Vector3.new(2.4, 3.0, 0.15), CFrame = tilt, Material = M.SmoothPlastic, Color = COL.signGreen, CanCollide = false })
		if s == -1 then
			surfaceText(b, Enum.NormalId.Front, text, COL.cream, { ppu = 60, padY = 0.1 })
		end
		for _, dy in { -1.55, 1.55 } do
			part({ Size = Vector3.new(2.6, 0.22, 0.22), CFrame = tilt * CFrame.new(0, dy, 0), Material = M.Wood, Color = COL.timberLight, decor = true })
		end
		for _, dx in { -1.25, 1.25 } do
			part({ Size = Vector3.new(0.22, 3.3, 0.22), CFrame = tilt * CFrame.new(dx, -0.05, 0), Material = M.Wood, Color = COL.timberLight, decor = true })
		end
	end
end

-------------------------------------------------------------------------------
-- Per-shop themed props. Counter and shelf goods belong to the stall model;
-- floor displays beside the stall are their own Decor objects (floor()).
-------------------------------------------------------------------------------

local function floor(name: string, base: CFrame, fn: () -> ())
	object(name, folders.Decor, base, fn)
end

local PROPS: { [string]: (LFn, any) -> () } = {}

PROPS.decor = function(L, shop)
	local top = COUNTER_TOP
	-- Painted vases, candles and a lantern on the counter.
	for i, c in { rgb(140, 190, 236), COL.gold, rgb(246, 170, 196), rgb(196, 160, 226) } do
		local x = -4.6 + (i - 1) * 1.3
		local h = rng:NextNumber(0.8, 1.3)
		cyl({ Height = h, Diameter = 0.6, CFrame = L(x, top + h / 2, COUNTER_Z), Material = M.SmoothPlastic, Color = vary(c), decor = true })
		cyl({ Height = 0.18, Diameter = 0.42, CFrame = L(x, top + h + 0.09, COUNTER_Z), Material = M.SmoothPlastic, Color = vary(c), decor = true })
	end
	for i = 0, 2 do
		cyl({ Height = 0.7 + i * 0.25, Diameter = 0.35, CFrame = L(0.6 + i * 0.6, top + (0.7 + i * 0.25) / 2, COUNTER_Z + 0.2), Material = M.SmoothPlastic, Color = COL.cream, decor = true })
	end
	lanternAt(L(2.9, top + 1.6, COUNTER_Z + 0.2), 0.6, false)
	giftCrate(L(4.6, top + 0.5, COUNTER_Z) * CFrame.Angles(0, jit(10), 0), 1.0, rgb(170, 214, 140))
	for _, x in { -4.6, 4.6 } do
		lanternAt(L(x, canopyY(FRONT_POST_Z) - 0.7, FRONT_POST_Z), 0.7, false)
	end
	shelfJars(L, { rgb(246, 170, 196), rgb(140, 190, 236), rgb(250, 214, 110), rgb(196, 160, 226) }, 7, 1)
	shelfBoxes(L, { rgb(246, 170, 196), rgb(140, 190, 236), rgb(250, 214, 110) }, 5, 2, M.SmoothPlastic)
	shelfBoxes(L, { rgb(170, 214, 140), rgb(196, 160, 226), COL.cream }, 6, 3, M.SmoothPlastic)
	-- Floor: a stack of themed crates and a tiered pot stand.
	local colors = { rgb(246, 170, 196), rgb(140, 190, 236), rgb(250, 214, 110), rgb(170, 214, 140), rgb(196, 160, 226) }
	local cratesBase = L(-9.2, 0, -4.8)
	floor("GiftCrates", cratesBase, function()
		giftCrate(cratesBase * CFrame.new(0.8, 0.8, -0.4) * CFrame.Angles(0, jit(6), 0), 1.6, colors[1])
		giftCrate(cratesBase * CFrame.new(-0.8, 0.8, 0.4) * CFrame.Angles(0, jit(6), 0), 1.6, colors[2])
		giftCrate(cratesBase * CFrame.new(0.1, 2.35, 0) * CFrame.Angles(0, jit(10), 0), 1.5, colors[3])
		giftCrate(cratesBase * CFrame.new(-1.0, 0.6, -1.5) * CFrame.Angles(0, jit(14), 0), 1.2, colors[5])
	end)
	local standBase = L(9.0, 0, -4.6) * CFrame.Angles(0, math.rad(-15), 0)
	floor("PotStand", standBase, function()
		for i = 0, 2 do
			local w = 3.2 - i * 0.9
			part({ Size = Vector3.new(w, 0.25, 1.1), CFrame = standBase * CFrame.new(0, 0.9 + i * 1.1, i * 0.5), Material = M.Wood, Color = vary(COL.timberLight) })
			pot(standBase * CFrame.new((i - 1) * 0.3, 1.02 + i * 1.1, i * 0.5), 0.6)
		end
		for _, x in { -0.8, 0.8 } do
			part({ Size = Vector3.new(0.3, 3.4, 0.3), CFrame = standBase * CFrame.new(x, 1.7, 0.9), Material = M.Wood, Color = vary(COL.timber), decor = true })
		end
	end)
	local _ = shop
end

PROPS.fences = function(L, _shop)
	local top = COUNTER_TOP
	-- On the counter: post caps, a coil of rope and a mallet.
	for i = 0, 2 do
		local x = -4.8 + i * 1.4
		part({ Size = Vector3.new(0.8, 0.6, 0.8), CFrame = L(x, top + 0.3, COUNTER_Z), Material = M.Wood, Color = vary(COL.timber), decor = true })
		wedge({ Size = Vector3.new(0.8, 0.35, 0.4), CFrame = L(x, top + 0.775, COUNTER_Z - 0.2), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
		wedge({ Size = Vector3.new(0.8, 0.35, 0.4), CFrame = L(x, top + 0.775, COUNTER_Z + 0.2) * CFrame.Angles(0, PI, 0), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	end
	cyl({ Height = 0.5, Diameter = 1.8, CFrame = L(1.4, top + 0.25, COUNTER_Z), Material = M.Fabric, Color = COL.burlap, decor = true })
	cyl({ Height = 0.52, Diameter = 0.9, CFrame = L(1.4, top + 0.26, COUNTER_Z), Material = M.Wood, Color = COL.timberDark, decor = true })
	cylBetween(L(3.4, top + 0.2, COUNTER_Z + 0.4).Position, L(5.2, top + 0.2, COUNTER_Z - 0.4).Position, 0.22, { Material = M.Wood, Color = vary(COL.timberLight), decor = true })
	part({ Size = Vector3.new(1.2, 0.7, 0.7), CFrame = L(5.3, top + 0.35, COUNTER_Z - 0.45) * CFrame.Angles(0, math.rad(-24), 0), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	shelfBoxes(L, { COL.timber, COL.timberLight, COL.timberDark }, 5, 1, M.Wood)
	shelfJars(L, { COL.metal, COL.rockLight }, 6, 2)
	shelfBoxes(L, { COL.cream, COL.timberLight }, 5, 3, M.Wood)
	-- Floor samples of the three fence styles, and a bundle of posts.
	local f1 = L(-9.4, 0, -4.6) * CFrame.Angles(0, math.rad(70), 0)
	floor("FenceSample_Picket", f1, function()
		fenceSample(f1, "picket")
	end)
	local f2 = L(9.4, 0, -4.6) * CFrame.Angles(0, math.rad(-70), 0)
	floor("FenceSample_Rail", f2, function()
		fenceSample(f2, "rail")
	end)
	local f3 = L(-9.6, 0, 0.6) * CFrame.Angles(0, math.rad(95), 0)
	floor("FenceSample_Stone", f3, function()
		fenceSample(f3, "stone")
	end)
	local pb = L(8.6, 0, -1.2)
	floor("PostBundle", pb, function()
		for i = 0, 3 do
			part({ Size = Vector3.new(0.45, 4.0, 0.45), CFrame = pb * CFrame.new(i * 0.45 - 0.7, 1.98, (i % 2) * 0.4) * CFrame.Angles(math.rad(-6), 0, math.rad(6 + i * 2)), Material = M.Wood, Color = vary(COL.timber), decor = i > 0 })
		end
		part({ Size = Vector3.new(2.4, 0.3, 1.2), CFrame = pb * CFrame.new(0, 0.15, 0.2), Material = M.Wood, Color = vary(COL.timberDark) })
	end)
end

PROPS.water = function(L, _shop)
	local top = COUNTER_TOP
	bucket(L(-4.6, top, COUNTER_Z), 0.75, true)
	bucket(L(-3.0, top, COUNTER_Z + 0.3), 0.6, false)
	-- Watering can.
	cyl({ Height = 1.0, Diameter = 1.0, CFrame = L(3.8, top + 0.5, COUNTER_Z), Material = M.Metal, Color = rgb(130, 180, 170), decor = true })
	cylBetween(L(4.2, top + 0.4, COUNTER_Z).Position, L(5.3, top + 1.2, COUNTER_Z).Position, 0.18, { Material = M.Metal, Color = rgb(130, 180, 170), decor = true })
	cylBetween(L(3.3, top + 1.0, COUNTER_Z).Position, L(3.8, top + 1.4, COUNTER_Z).Position, 0.12, { Material = M.Metal, Color = rgb(130, 180, 170), decor = true })
	for i = 0, 2 do
		jar(L(-0.6 + i * 1.0, top, COUNTER_Z), 0.9, rgb(130, 190, 220))
	end
	shelfJars(L, { rgb(130, 190, 220), rgb(170, 220, 236), rgb(92, 150, 190) }, 7, 2)
	for i = 0, 2 do
		bucket(L(-4.5 + i * 4.5, DECK_TOP + SHELF_LEVELS[1] + 0.11, SHELF_Z + 0.15), 0.6, false)
	end
	shelfBoxes(L, { rgb(92, 150, 190), COL.cream }, 5, 3, M.Wood)
	-- Floor: a water trough, buckets and a water butt.
	local tb = L(9.0, 0, -4.8) * CFrame.Angles(0, math.rad(75), 0)
	floor("WaterTrough", tb, function()
		trough(tb, 4.0, true)
	end)
	local bb = L(-9.2, 0, -3.8)
	floor("WaterButt", bb, function()
		barrel(bb * CFrame.new(-0.2, 0, 2.0), 0.9, "water")
		bucket(bb * CFrame.new(0.8, 0, -1.6), 1.0, true)
		bucket(bb * CFrame.new(-0.7, 0, -0.6), 0.9, false)
	end)
end

-- Golden Grain Food Co.: an all-round animal food shop (carrots, apples,
-- hay, grain sacks and vegetables).
PROPS.feed = function(L, shop)
	local top = COUNTER_TOP
	crate(L(-4.4, top + 0.5, COUNTER_Z) * CFrame.Angles(0, jit(4), 0), Vector3.new(2.0, 1.0, 1.4), "carrots")
	crate(L(-2.1, top + 0.5, COUNTER_Z) * CFrame.Angles(0, jit(4), 0), Vector3.new(2.0, 1.0, 1.4), "apples")
	basket(L(0.2, top, COUNTER_Z), 1.3, "corn")
	-- A brass scale.
	part({ Size = Vector3.new(1.0, 0.3, 0.8), CFrame = L(2.2, top + 0.15, COUNTER_Z), Material = M.Metal, Color = COL.gold, decor = true })
	cyl({ Height = 1.0, Diameter = 0.2, CFrame = L(2.2, top + 0.8, COUNTER_Z), Material = M.Metal, Color = COL.gold, decor = true })
	cyl({ Height = 0.15, Diameter = 1.3, CFrame = L(2.2, top + 1.35, COUNTER_Z), Material = M.Metal, Color = COL.gold, decor = true })
	sack(L(4.4, top, COUNTER_Z), 0.45, COL.burlap)
	-- Shelves: jars of seed mixes, small sacks, tins.
	for i = 0, 3 do
		sack(L(-4.8 + i * 3.2, DECK_TOP + SHELF_LEVELS[1] + 0.11, SHELF_Z + 0.15), 0.42, pick({ COL.burlap, rgb(222, 196, 150), rgb(190, 160, 120) }))
	end
	shelfJars(L, { rgb(236, 200, 110), rgb(170, 196, 110), rgb(220, 150, 90), rgb(214, 72, 60) }, 7, 2)
	shelfBoxes(L, { pastel(shop.accent), COL.cream, rgb(150, 190, 120) }, 5, 3)
	-- Floor, left: grain and feed sacks with a scoop.
	local sb = L(-9.2, 0, -4.2)
	floor("FeedSacks", sb, function()
		sack(sb * CFrame.new(0.8, 0, -0.8) * CFrame.Angles(0, jit(15), 0), 0.9, COL.burlap)
		sack(sb * CFrame.new(-0.7, 0, 0.2) * CFrame.Angles(0, jit(15), 0), 0.9, rgb(222, 196, 150))
		sack(sb * CFrame.new(0.3, 0, 1.6) * CFrame.Angles(0, jit(15), 0), 0.85, rgb(190, 160, 120))
		sack(sb * CFrame.new(-1.0, 0, -1.8) * CFrame.Angles(0, jit(15), 0), 0.8, COL.burlap)
		barrel(sb * CFrame.new(1.4, 0, 3.4), 0.8, "grain")
	end)
	-- Floor, right: crates of vegetables and fruit, and hay.
	local pb = L(9.2, 0, -4.0) * CFrame.Angles(0, math.rad(-20), 0)
	floor("ProduceCrates", pb, function()
		crate(pb * CFrame.new(-0.2, 0.7, -1.2), Vector3.new(2.4, 1.4, 1.6), "pumpkins")
		crate(pb * CFrame.new(0.2, 0.7, 0.6), Vector3.new(2.4, 1.4, 1.6), "cabbages")
		crate(pb * CFrame.new(0, 2.1, -0.3) * CFrame.Angles(0, jit(8), 0), Vector3.new(2.2, 1.2, 1.5), "greenApples")
		crate(pb * CFrame.new(1.8, 0.6, 2.2) * CFrame.Angles(0, jit(12), 0), Vector3.new(1.8, 1.2, 1.4), "turnips")
	end)
	local hb = L(8.6, 0, 1.6) * CFrame.Angles(0, math.rad(80), 0)
	floor("HayBales", hb, function()
		squareBale(hb)
		squareBale(hb * CFrame.new(0, 1.5, 0) * CFrame.Angles(0, jit(10), 0))
		for _ = 1, 3 do
			part({ Size = Vector3.new(rng:NextNumber(1, 1.8), 0.08, rng:NextNumber(0.8, 1.4)), CFrame = hb * CFrame.new(rng:NextNumber(-2.5, 2.5), 0.04, rng:NextNumber(-2, 2)) * CFrame.Angles(0, jit(40), 0), Material = M.Fabric, Color = vary(COL.straw), decor = true })
		end
	end)
end

PROPS.builder = function(L, _shop)
	local top = COUNTER_TOP
	for i, c in { COL.stoneCream, COL.rock, COL.sand, COL.terracotta } do
		part({ Size = Vector3.new(1.1, 0.7, 1.1), CFrame = L(-4.8 + (i - 1) * 1.5, top + 0.35, COUNTER_Z) * CFrame.Angles(0, jit(10), 0), Material = M.Limestone, Color = vary(c), decor = true })
	end
	part({ Size = Vector3.new(1.2, 0.06, 0.8), CFrame = L(2.2, top + 0.05, COUNTER_Z) * CFrame.Angles(0, math.rad(20), 0), Material = M.Metal, Color = COL.metal, decor = true })
	cyl({ Height = 0.9, Diameter = 0.25, CFrame = L(2.9, top + 0.2, COUNTER_Z - 0.4) * CFrame.Angles(0, math.rad(20), PI / 2), Material = M.Wood, Color = COL.timberDark, decor = true })
	basket(L(4.6, top, COUNTER_Z), 1.2, "potatoes")
	shelfBoxes(L, { COL.stoneCream, COL.rock, COL.sand }, 5, 1, M.Limestone)
	for i = 0, 5 do
		cyl({ Height = 0.8, Diameter = 0.8, CFrame = L(-5 + i * 2, DECK_TOP + SHELF_LEVELS[2] + 0.51, SHELF_Z + 0.15), Material = M.Metal, Color = vary(pick({ COL.roofBlue, COL.terracotta, COL.cream, COL.leafMid })), decor = true })
	end
	shelfBoxes(L, { rgb(236, 150, 90), COL.cream, COL.timber }, 5, 3, M.Wood)
	-- Floor: cut stone blocks (left), plank stack and wheelbarrow (right).
	local sb = L(-9.4, 0, -4.4)
	floor("StoneBlocks", sb, function()
		part({ Size = Vector3.new(2.0, 1.6, 1.8), CFrame = sb * CFrame.new(0.8, 0.8, -0.4) * CFrame.Angles(0, jit(8), 0), Material = M.Limestone, Color = vary(COL.stoneCream) })
		part({ Size = Vector3.new(1.8, 1.6, 1.8), CFrame = sb * CFrame.new(-1.0, 0.8, 0.3) * CFrame.Angles(0, jit(8), 0), Material = M.Limestone, Color = vary(COL.stoneCream) })
		part({ Size = Vector3.new(1.8, 1.4, 1.6), CFrame = sb * CFrame.new(0, 2.3, -0.1) * CFrame.Angles(0, jit(12), 0), Material = M.Limestone, Color = vary(COL.rockLight) })
		part({ Size = Vector3.new(1.4, 0.8, 1.2), CFrame = sb * CFrame.new(0.4, 0.4, -2.2) * CFrame.Angles(0, jit(20), 0), Material = M.Limestone, Color = vary(COL.rock) })
	end)
	local pb = L(9.3, 0, -2.0)
	floor("PlankStack", pb, function()
		for i = 0, 4 do
			part({ Size = Vector3.new(0.9, 0.28, 4.4), CFrame = pb * CFrame.new(-0.5 + (i % 2) * 0.95, 0.15 + math.floor(i / 2) * 0.3, 0) * CFrame.Angles(0, jit(3), 0), Material = M.Wood, Color = vary(COL.timberLight), decor = i > 1 })
		end
	end)
	local wb = L(9.3, 0, -6.0) * CFrame.Angles(0, math.rad(200), 0)
	floor("Wheelbarrow", wb, function()
		wheelbarrow(wb)
	end)
end

-- The same dressing behind every imported stall (owner's request: the backs
-- were bare): Prop_Stall_Back, a trellis with roses, planters, a crate and
-- two lanterns, against the stall's back, facing away from the plaza.
local function stallBack(stall: Model, frame: CFrame, parent: Instance)
	local template = propTemplate("Prop_Stall_Back")
	if not template then
		return
	end
	local ok, bcf, bsize = pcall(function()
		return stall:GetBoundingBox()
	end)
	if not ok then
		return
	end
	-- Deepest point of the stall behind its spot, in the frame's +Z (away
	-- from the plaza).
	local back = 0
	for _, x in { -0.5, 0.5 } do
		for _, z in { -0.5, 0.5 } do
			for _, y in { -0.5, 0.5 } do
				local p = frame:PointToObjectSpace(bcf:PointToWorldSpace(bsize * Vector3.new(x, y, z)))
				back = math.max(back, p.Z)
			end
		end
	end
	local base = frame * CFrame.new(0, 0, back + 1.2) * CFrame.Angles(0, PI, 0)
	local m = spawnAsset(template, base, parent, "StallBack", 12.5)
	m:SetAttribute("FV_NoSnap", true)
end

-- Imported stall (Stall_<Shop>): same spot and facing as the part-built one,
-- with the shop title on the front face of its "Sign" MeshPart. A few market
-- props (when imported) stand beside it. Returns nil if not imported.
local function assetStall(k: number, shop: any, parent: Instance, frame: CFrame): Model?
	local template = Assets.get("Stalls", Market.STALL_ASSETS[shop.id] or "")
	if not template then
		return nil
	end
	local m = spawnAsset(template, frame, parent, "Stall_" .. shop.id, HALF_W * 2 + 1)
	Market.styleFountainWater(m) -- e.g. the water stall's trough
	m:SetAttribute("ShopId", shop.id)
	m:SetAttribute("Stall", k)
	m:SetAttribute("FromAsset", true)
	local sign = m:FindFirstChild("Sign", true)
	if sign and sign:IsA("BasePart") then
		-- The sign board hangs over the stall's front. If it ended up behind
		-- the stall (an import can come in turned around: Diana's stall
		-- faced away from the plaza), turn the stall about its spot.
		if frame:PointToObjectSpace(sign.Position).Z > 0 then
			m:PivotTo(frame * CFrame.Angles(0, PI, 0) * frame:ToObjectSpace(m:GetPivot()))
		end
		-- Title on whichever face of the board looks at the plaza. (A fixed
		-- face put the titles on the backs of the boards.)
		surfaceText(sign, Market.faceToward(sign, frame.LookVector), shop.title, COL.signText, { ppu = 40, maxSize = 90, padY = 0.12 })
	end
	stallBack(m, frame, parent)
	return m
end

-- The face of `part` whose outward normal points most along `dir`.
function Market.faceToward(part: BasePart, dir: Vector3): Enum.NormalId
	local best, bestDot = Enum.NormalId.Front, -math.huge
	for _, id in Enum.NormalId:GetEnumItems() do
		local n = part.CFrame:VectorToWorldSpace(Vector3.FromNormalId(id))
		local d = n:Dot(dir)
		if d > bestDot then
			best, bestDot = id, d
		end
	end
	return best
end

-- Market props beside a stall's front corners (only the imported ones).
local STALL_SIDE_PROPS = {
	decor = { "Prop_Basket_Produce", "Prop_Crate_A" },
	fences = { "Prop_Crate_Stack", "Prop_Barrel" },
	water = { "Prop_Barrel", "Prop_Crate_A" },
	feed = { "Prop_Sack_Pile", "Prop_Basket_Produce" },
	builder = { "Prop_Crate_Stack", "Prop_Sack_Pile" },
}
local function stallSideProps(shop: any, frame: CFrame)
	local list = STALL_SIDE_PROPS[shop.id] or { "Prop_Crate_A", "Prop_Barrel" }
	for i, name in list do
		local t = propTemplate(name)
		if t then
			local sx = if i == 1 then 1 else -1
			local base = frame * CFrame.new(sx * (HALF_W + 2.6), 0, -2.4) * CFrame.Angles(0, math.rad(sx * -20 + rng:NextNumber(-8, 8)), 0)
			spawnAsset(t, base, folders.Decor, string.gsub(name, "^Prop_", ""), nil)
		end
	end
end

local function buildStall(k: number, shop: any, parent: Instance, frame: CFrame): Model
	local function L(x: number, y: number, z: number): CFrame
		return frame * CFrame.new(x, y, z)
	end
	local fromAsset = assetStall(k, shop, parent, frame)
	if fromAsset then
		-- (The part-built stall has its own floor displays at these spots.)
		stallSideProps(shop, frame)
		return fromAsset
	end
	local m = object("Stall_" .. shop.id, parent, frame, function()
		stallFrame(L, shop)
		stallCanopy(L, shop)
		stallSigns(L, shop)
		if PROPS[shop.id] then
			PROPS[shop.id](L, shop)
		else
			chalkboard(L(4.0, 0, -6.6) * CFrame.Angles(0, math.rad(-12), 0), shop.title)
		end
		-- Lantern under the canopy front, lit.
		lanternAt(L(0, canopyY(-2.6) - 0.3, -2.6), 0.9, true)
	end)
	m:SetAttribute("ShopId", shop.id)
	m:SetAttribute("Stall", k)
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
		cyl(hat(model, { Name = "HatBrim", Height = 0.12, Diameter = w * 2.6, CFrame = top * CFrame.new(0, -0.1, 0), Material = M.Fabric, Color = COL.straw }))
		cyl(hat(model, { Name = "HatCrown", Height = 0.7, Diameter = w * 1.2, CFrame = top * CFrame.new(0, 0.25, 0), Material = M.Fabric, Color = vary(COL.straw) }))
		cyl(hat(model, { Name = "HatBand", Height = 0.2, Diameter = w * 1.24, CFrame = top * CFrame.new(0, 0.05, 0), Material = M.Fabric, Color = COL.barnRed }))
	elseif shopId == "builder" then -- flat cap
		cyl(hat(model, { Name = "HatCrown", Height = 0.4, Diameter = w * 1.18, CFrame = top * CFrame.new(0, 0.05, 0.05), Material = M.Fabric, Color = rgb(130, 124, 116) }))
		part(hat(model, { Name = "HatPeak", Size = Vector3.new(w * 0.9, 0.1, 0.55), CFrame = top * CFrame.new(0, -0.08, -w * 0.62) * CFrame.Angles(math.rad(8), 0, 0), Material = M.Fabric, Color = rgb(118, 112, 104) }))
	elseif shopId == "decor" then -- sun bonnet with a flat fabric flower
		cyl(hat(model, { Name = "HatBrim", Height = 0.1, Diameter = w * 2.0, CFrame = top * CFrame.new(0, -0.12, 0) * CFrame.Angles(math.rad(-8), 0, 0), Material = M.Fabric, Color = COL.cream }))
		cyl(hat(model, { Name = "HatCrown", Height = 0.5, Diameter = w * 1.12, CFrame = top * CFrame.new(0, 0.15, 0), Material = M.Fabric, Color = COL.cream }))
		cyl(hat(model, { Name = "HatBand", Height = 0.18, Diameter = w * 1.15, CFrame = top * CFrame.new(0, 0.0, 0), Material = M.Fabric, Color = pastel(accent) }))
		local fc = top * CFrame.new(w * 0.6, 0.1, -w * 0.2) * CFrame.Angles(0, 0, PI / 2)
		cyl(hat(model, { Name = "HatFlower", Height = 0.06, Diameter = 0.55, CFrame = fc, Material = M.Fabric, Color = BLOOMS[1] }))
		cyl(hat(model, { Name = "HatFlowerHeart", Height = 0.08, Diameter = 0.2, CFrame = fc * CFrame.new(0, 0.04, 0), Material = M.Fabric, Color = BLOOMS[2] }))
	elseif shopId == "fences" then -- wide brimmed hat
		cyl(hat(model, { Name = "HatBrim", Height = 0.12, Diameter = w * 2.3, CFrame = top * CFrame.new(0, -0.08, 0), Material = M.Fabric, Color = rgb(150, 112, 80) }))
		cyl(hat(model, { Name = "HatCrown", Height = 0.65, Diameter = w * 1.15, CFrame = top * CFrame.new(0, 0.25, 0), Material = M.Fabric, Color = rgb(156, 118, 84) }))
		cyl(hat(model, { Name = "HatBand", Height = 0.15, Diameter = w * 1.18, CFrame = top * CFrame.new(0, 0.0, 0), Material = M.Fabric, Color = rgb(110, 84, 62) }))
	elseif shopId == "water" then -- headscarf with a knot
		cyl(hat(model, { Name = "Scarf", Height = 0.38, Diameter = w * 1.1, CFrame = top * CFrame.new(0, 0.0, 0.05), Material = M.Fabric, Color = pastel(accent) }))
		cyl(hat(model, { Name = "ScarfKnot", Height = 0.35, Diameter = 0.4, CFrame = top * CFrame.new(0, -0.25, w * 0.55) * CFrame.Angles(PI / 2, 0, 0), Material = M.Fabric, Color = pastel(accent) }))
	else -- canvas work cap
		cyl(hat(model, { Name = "HatCrown", Height = 0.35, Diameter = w * 1.15, CFrame = top * CFrame.new(0, 0.05, 0), Material = M.Fabric, Color = pastel(accent) }))
		part(hat(model, { Name = "HatPeak", Size = Vector3.new(w * 0.85, 0.1, 0.5), CFrame = top * CFrame.new(0, -0.08, -w * 0.6), Material = M.Fabric, Color = accent:Lerp(COL.cream, 0.2) }))
	end
end

local APRONS: { [string]: Color3 } = {
	feed = COL.burlap,
	builder = rgb(176, 140, 100),
	decor = COL.cream,
	water = rgb(120, 150, 176),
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

-- Name tag and the shop ProximityPrompt ("ShopPrompt", attribute ShopId) on
-- the NPC's HumanoidRootPart: ShopWindow opens from the prompt and measures
-- the distance to its parent part, so both NPC kinds work the same way.
local function shopUI(rig: Model, shop: any, hrp: BasePart, head: BasePart?, tagOffset: number)
	local tag = Instance.new("BillboardGui")
	tag.Name = "NameTag"
	tag.Size = UDim2.new(8, 0, 2, 0)
	tag.StudsOffset = Vector3.new(0, tagOffset, 0)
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

end

-- Imported shopkeeper figure (NPC_<Shop>), standing behind the counter and
-- facing the customers. An invisible anchored "HumanoidRootPart" carries the
-- prompt, so shops open exactly like with the part-built rigs. nil if the
-- asset was not imported.
local function assetNPC(k: number, shop: any, parent: Instance, frame: CFrame, floorY: number): Model?
	local template = Assets.get("NPCs", Market.NPC_ASSETS[shop.id] or "")
	if not template then
		return nil
	end
	local base = CFrame.new((frame * CFrame.new(0, 0, NPC_Z)).Position.X, floorY, (frame * CFrame.new(0, 0, NPC_Z)).Position.Z) * frame.Rotation
	local m = spawnAsset(template, base, parent, shop.npcName, 5.4, true)
	m:SetAttribute("ShopId", shop.id)
	m:SetAttribute("Stall", k)
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanTouch = false
		end
	end
	local cf, size = m:GetBoundingBox()
	local bottom = cf.Position.Y - size.Y / 2
	local hrp = Build.part({
		Name = "HumanoidRootPart",
		Size = Vector3.new(2, 2, 1),
		CFrame = CFrame.new(cf.Position.X, bottom + 3, cf.Position.Z) * frame.Rotation,
		Transparency = 1,
		CanCollide = false,
		CanQuery = false,
		CastShadow = false,
		Parent = m,
	})
	hrp.Anchored = true
	m.PrimaryPart = hrp
	local head = m:FindFirstChild("Head", true)
	local headPart = if head and head:IsA("BasePart") then head else nil
	local top = cf.Position.Y + size.Y / 2
	shopUI(m, shop, hrp, headPart, if headPart then 2.8 else (top - hrp.Position.Y) + 1.2)
	return m
end

local function buildNPC(k: number, shop: any, parent: Instance, frame: CFrame, stallFromAsset: boolean?): Model
	local deckY = frame.Position.Y + DECK_TOP
	local fromAsset = assetNPC(k, shop, parent, frame, if stallFromAsset then frame.Position.Y else deckY)
	if fromAsset then
		return fromAsset
	end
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

	shopUI(rig, shop, hrp, head, 2.8)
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
		local p = catenary(a, b, sag, t) - Vector3.new(0, 0.3, 0)
		local bulb = cyl({ Name = "Bulb", Height = 0.45, Diameter = 0.32, CFrame = CFrame.new(p), Material = M.Neon, Color = COL.lamp, decor = true })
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
	cyl({ Height = 0.5, Diameter = 0.35, CFrame = CFrame.new(center + Vector3.new(0.3, 2.95, 0.2)), Material = M.Glass, Color = COL.waterLight, Transparency = 0.2, decor = true })
	for i = 0, 2 do
		local a = i * 2 * PI / 3 + jit(15)
		local s = center + Vector3.new(math.cos(a) * 2.6, 0, math.sin(a) * 2.6)
		cyl({ Height = 0.3, Diameter = 1.3, CFrame = CFrame.new(s + Vector3.new(0, 1.7, 0)), Material = M.Wood, Color = vary(COL.timberLight) })
		cyl({ Height = 1.6, Diameter = 0.3, CFrame = CFrame.new(s + Vector3.new(0, 0.8, 0)), Material = M.Metal, Color = COL.metalDark, decor = true })
		cyl({ Height = 0.15, Diameter = 0.9, CFrame = CFrame.new(s + Vector3.new(0, 0.07, 0)), Material = M.Metal, Color = COL.metalDark, decor = true })
	end
	if withUmbrella then
		cyl({ Height = 5.2, Diameter = 0.22, CFrame = CFrame.new(center + Vector3.new(0, 5.2, 0)), Material = M.Wood, Color = COL.timberLight, decor = true })
		local cols = { pastel(umbrellaColor), COL.cream, pastel(umbrellaColor) }
		for i, d in { 6.4, 4.6, 2.6 } do
			cyl({ Height = 0.35, Diameter = d, CFrame = CFrame.new(center + Vector3.new(0, 7.2 + i * 0.35, 0)), Material = M.Fabric, Color = cols[i], decor = i > 1, CanCollide = false, CanQuery = false })
		end
		cyl({ Height = 0.5, Diameter = 0.4, CFrame = CFrame.new(center + Vector3.new(0, 8.5, 0)), Material = M.Wood, Color = COL.timberLight, decor = true })
		-- Scalloped fringe: small upright fabric discs round the rim.
		for i = 0, 11 do
			local a = i * 2 * PI / 12
			cyl({
				Height = 0.06,
				Diameter = 0.9,
				CFrame = CFrame.new(center + Vector3.new(math.sin(a) * 3.15, 7.25, math.cos(a) * 3.15)) * CFrame.Angles(0, a, 0) * CFrame.Angles(PI / 2, 0, 0),
				Material = M.Fabric,
				Color = (i % 2 == 0) and COL.cream or pastel(umbrellaColor),
				decor = true,
			})
		end
	end
end

-- A farmer's produce cart: crates of vegetables and fruit on a painted cart.
local function produceCart(base: CFrame)
	local bed = base * CFrame.new(0, 2.2, 0)
	part({ Size = Vector3.new(5.0, 0.3, 2.6), CFrame = bed, Material = M.Wood, Color = vary(COL.timber) })
	for _, z in { -1.3, 1.3 } do
		part({ Size = Vector3.new(5.0, 0.9, 0.2), CFrame = bed * CFrame.new(0, 0.5, z), Material = M.Wood, Color = vary(rgb(150, 200, 190)) })
		part({ Size = Vector3.new(5.1, 0.22, 0.3), CFrame = bed * CFrame.new(0, 0.98, z), Material = M.Wood, Color = COL.cream, decor = true })
	end
	for _, x in { -2.5, 2.5 } do
		part({ Size = Vector3.new(0.2, 0.9, 2.6), CFrame = bed * CFrame.new(x, 0.5, 0), Material = M.Wood, Color = vary(rgb(150, 200, 190)) })
	end
	for _, z in { -1.55, 1.55 } do
		cyl({ Height = 0.25, Diameter = 2.6, CFrame = base * CFrame.new(0.6, 1.3, z) * CFrame.Angles(PI / 2, 0, 0), Material = M.Wood, Color = vary(COL.timberDark), decor = true })
		cyl({ Height = 0.35, Diameter = 0.6, CFrame = base * CFrame.new(0.6, 1.3, z) * CFrame.Angles(PI / 2, 0, 0), Material = M.Metal, Color = COL.metal, decor = true })
	end
	part({ Size = Vector3.new(0.3, 1.9, 0.3), CFrame = base * CFrame.new(-2.0, 1.05, 0), Material = M.Wood, Color = COL.timberDark, decor = true })
	for _, z in { -0.9, 0.9 } do
		cylBetween((bed * CFrame.new(-2.5, 0.2, z)).Position, (bed * CFrame.new(-4.6, -0.4, z)).Position, 0.22, { Material = M.Wood, Color = COL.timber, decor = true })
	end
	local kinds = { "carrots", "apples", "cabbages", "pumpkins", "corn", "potatoes" }
	for i = 0, 2 do
		for j = 0, 1 do
			crate(bed * CFrame.new(-1.6 + i * 1.6, 0.6, -0.6 + j * 1.2) * CFrame.Angles(0, jit(5), 0), Vector3.new(1.45, 0.9, 1.1), kinds[(i * 2 + j) % #kinds + 1])
		end
	end
	-- Canvas awning on two poles.
	for _, x in { -2.3, 2.3 } do
		part({ Size = Vector3.new(0.22, 3.6, 0.22), CFrame = bed * CFrame.new(x, 1.95, 1.2), Material = M.Wood, Color = COL.timberLight, decor = true })
	end
	beam((bed * CFrame.new(0, 3.75, 1.3)).Position, (bed * CFrame.new(0, 3.1, -1.6)).Position, { Width = 5.2, Thickness = 0.12, Material = M.Fabric, Color = rgb(246, 226, 180), decor = true })
end

-- Welcome arch over the south entrance (towards spawn). Built into cur.
local function entranceArch(frame: CFrame)
	local function L(x: number, y: number, z: number): CFrame
		return frame * CFrame.new(x, y, z)
	end
	local half = 8.5
	for _, x in { -half, half } do
		part({ Size = Vector3.new(2.0, 0.8, 2.0), CFrame = L(x, 0.4, 0), Material = M.Limestone, Color = vary(COL.rock) })
		part({ Size = Vector3.new(1.0, 11.5, 1.0), CFrame = L(x, 6.4, 0), Material = M.Wood, Color = vary(COL.timber) })
		part({ Size = Vector3.new(1.3, 0.4, 1.3), CFrame = L(x, 12.3, 0), Material = M.Wood, Color = vary(COL.timberLight), decor = true })
		-- Knee braces under the top beam.
		beam(L(x, 9.0, 0).Position, L(x - math.sign(x) * 2.2, 11.3, 0).Position, { Width = 0.45, Thickness = 0.45, Material = M.Wood, Color = vary(COL.timberDark), decor = true })
	end
	-- Top beam with a shallow gable cap.
	part({ Size = Vector3.new(half * 2 + 3, 0.9, 1.1), CFrame = L(0, 11.7, 0), Material = M.Wood, Color = vary(COL.timber) })
	for _, s in { -1, 1 } do
		wedge({ Size = Vector3.new(half * 2 + 3.4, 0.9, 1.0), CFrame = L(0, 12.6, s * 0.5) * CFrame.Angles(0, s == 1 and PI or 0, 0), Material = M.SmoothPlastic, Color = vary(COL.roofBlue), decor = true })
	end
	local board = part({ Name = "ArchSign", Size = Vector3.new(11, 2.0, 0.25), CFrame = L(0, 10.0, 0), Material = M.SmoothPlastic, Color = COL.cream, CanCollide = false })
	surfaceText(board, Enum.NormalId.Front, "Farmerville Market", COL.signText)
	surfaceText(board, Enum.NormalId.Back, "Farmerville Market", COL.signText)
	for _, dy in { -1.05, 1.05 } do
		part({ Size = Vector3.new(11.3, 0.3, 0.32), CFrame = L(0, 10.0 + dy, 0), Material = M.Wood, Color = COL.signGreen, decor = true })
	end
	for _, dx in { -3.5, 3.5 } do
		cylBetween(L(dx, 11.05, 0).Position, L(dx, 11.25, 0).Position, 0.12, { Material = M.Metal, Color = COL.metalDark, decor = true })
	end
end

-- Rounded pale flagstones inlaid in the brick: a soft ring around the
-- fountain (loose parts).
local function flagstones(folder: Instance)
	local function stone(p: Vector3, d: number)
		cyl({ Name = "Flagstone", Height = 0.3, Diameter = d, CFrame = CFrame.new(p.X, GY, p.Z), Material = M.Limestone, Color = vary(COL.stoneCream:Lerp(COL.rockLight, rng:NextNumber(0, 0.6)), 0.01, 0.03, 0.04), decor = true, Parent = folder })
	end
	for i = 0, 23 do
		local a = i * 2 * PI / 24 + jit(3)
		stone(polar(a, 13.3 + rng:NextNumber(-0.4, 0.4)), rng:NextNumber(2.2, 2.8))
		if i % 2 == 0 then
			stone(polar(a + 0.13, 15.4 + rng:NextNumber(-0.4, 0.4)), rng:NextNumber(1.6, 2.2))
		end
	end
end

-- Makes an imported asset's "Water" part(s) (the fountain's basin, the water
-- stall's trough) read as clear water.
function Market.styleFountainWater(fountain: Instance)
	for _, d in fountain:GetDescendants() do
		if d:IsA("BasePart") and string.find(string.lower(d.Name), "water", 1, true) then
			local sa = d:FindFirstChildOfClass("SurfaceAppearance")
			if sa then
				sa:Destroy()
			end
			if d:IsA("MeshPart") then
				pcall(function()
					d.TextureID = ""
				end)
			end
			d.Material = WATER_LOOK.Material
			d.Color = WATER_LOOK.Color
			d.Transparency = WATER_LOOK.Transparency
			d.Reflectance = WATER_LOOK.Reflectance
			d.CanCollide = false
			d.CastShadow = false
			d:SetAttribute("FV_Styled", true) -- keep this exact look (Style skips it)
		end
	end
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------

local function stallAngle(k: number): number
	return math.rad(STEP_DEG / 2 - (k - 1) * STEP_DEG)
end

local function gapAngle(g: number): number
	return math.rad(g * STEP_DEG)
end

local function stallFrameCF(k: number): CFrame
	local pos = polar(stallAngle(k), STALL_R)
	return facing(pos, CENTER)
end

-- Ground CFrame at a polar point, facing the market centre (or away).
local function polarCF(angle: number, r: number, away: boolean?): CFrame
	local p = polar(angle, r)
	local f = facing(p, CENTER)
	return if away then f * CFrame.Angles(0, PI, 0) else f
end

-- A themed cluster behind stall k (r 44..54, between the stall back and the lane),
-- clear of the walkways at the gap angles (+-36 degrees from the stall).
-- No plants: the market is a brick plaza. Imported props replace the part
-- builds where they exist (bench, barrel, cart, crate stack, notice board).
local function backCluster(k: number, shop: any)
	local angle = stallAngle(k)
	local D = folders.Decor
	local function at(dAngleDeg: number, r: number): Vector3
		return polar(angle + math.rad(dAngleDeg), r)
	end
	local function atCF(dAngleDeg: number, r: number, away: boolean?): CFrame
		return polarCF(angle + math.rad(dAngleDeg), r, away)
	end
	local function benchAt(b: CFrame)
		propOr("Prop_Bench", b, "Bench", function()
			bench(b, 5)
		end, 5.5)
	end
	local kind = (k - 1) % 5 + 1
	if kind == 1 then
		-- A bench and a cafe table.
		benchAt(atCF(13, 45, true))
		local c = at(-14, 49.6)
		object("CafeTable", D, CFrame.new(c), function()
			cafeSet(c, true, BUNTING[1])
		end)
	elseif kind == 2 then
		-- Cafe corner: two tables with umbrellas and a barrel.
		for i, spot in { { -10, 45.7 }, { 9, 48.8 } } do
			local c = at(spot[1], spot[2])
			object("CafeTable", D, CFrame.new(c), function()
				cafeSet(c, true, BUNTING[(k + i) % #BUNTING + 1])
			end)
		end
		local bc = CFrame.new(at(-1, 49.5))
		propOr("Prop_Barrel", bc, "Barrel", function()
			barrel(bc, 0.9, "apples")
		end)
	elseif kind == 3 then
		-- Produce cart and a water trough.
		local cc = atCF(-8, 46.5) * CFrame.Angles(0, PI / 2, 0)
		propOr("Prop_Cart", cc, "ProduceCart", function()
			produceCart(cc)
		end, 9)
		local tb = atCF(6, 45, true)
		object("WaterTrough", D, tb, function()
			trough(tb, 4.0, true)
		end)
	elseif kind == 4 then
		-- Hay bales, barrels and crates of produce.
		local hb = atCF(-7, 46.5) * CFrame.Angles(0, 0.3, 0)
		object("RoundBales", D, hb, function()
			roundBale(hb, 3.2)
			roundBale(hb * CFrame.new(0, 0, 3.4) * CFrame.Angles(0, -0.5, 0), 3.0)
		end)
		local bb = CFrame.new(at(7, 46.1))
		propOr("Prop_Barrel", bb, "Barrels", function()
			barrel(bb, 1.0, "carrots")
			barrel(bb * CFrame.new(2.1, 0, 1.0), 0.9, "water")
		end)
		local cb = atCF(11, 50)
		propOr("Prop_Crate_Stack", cb, "ProduceCrates", function()
			crate(cb * CFrame.new(0, 0.8, 0), Vector3.new(2.6, 1.6, 1.8), "carrots")
			crate(cb * CFrame.new(2.8, 0.8, 0.4) * CFrame.Angles(0, jit(10), 0), Vector3.new(2.6, 1.6, 1.8), "apples")
			crate(cb * CFrame.new(1.4, 2.4, 0.2) * CFrame.Angles(0, jit(10), 0), Vector3.new(2.4, 1.4, 1.6), "potatoes")
		end)
		benchAt(atCF(-15, 50.4, true))
	else
		-- A bench, a cafe table and a board of the week's news.
		benchAt(atCF(8, 45.7, true))
		local c = at(16, 50.4)
		object("CafeTable", D, CFrame.new(c), function()
			cafeSet(c, true, BUNTING[3])
		end)
		local cbd = atCF(-14, 45.7, true)
		propOr("Prop_NoticeBoard", cbd, "Chalkboard", function()
			chalkboard(cbd, "Fresh stock\nevery day!")
		end)
	end
	-- Extra imported props along the back of the cluster, if any.
	local extras = { "Prop_Crate_A", "Prop_Sack_Pile", "Prop_Basket_Produce", "Prop_Barrel", "Prop_Planter" }
	local name = extras[(k - 1) % #extras + 1]
	if propTemplate(name) then
		propOr(name, atCF(-2 + rng:NextNumber(-3, 3), 53.5, true) * CFrame.Angles(0, jit(25), 0), string.gsub(name, "^Prop_", ""), nil)
	end
	local _ = shop
end

function Market.build(parent: Instance?): Folder
	local root = parent or workspace
	lightCount = 0
	rng = Random.new(20261220)
	local model = Build.folder("Market", nil)
	cur = model

	local stalls = Build.folder("Stalls", model)
	local npcs = Build.folder("NPCs", model)
	local spots = Build.folder("ShopSpots", model)
	folders.Decor = Build.folder("Decor", model)
	folders.Lamps = Build.folder("Lamps", model)
	local paving = Build.folder("Paving", model)
	local D = folders.Decor

	-- The market floor is one Brick-material part laid just over the terrain.
	-- In Studio the terrain Brick showed irregular grey slab patches even when
	-- every voxel was Brick, so the visible floor is a part, not terrain.
	do
		local R = WorldLayout.MARKET_OUTER_RADIUS + 2
		local floorModel = Instance.new("Model")
		floorModel.Name = "PlazaFloor"
		local floorPart = Instance.new("Part")
		floorPart.Name = "Floor"
		floorPart.Shape = Enum.PartType.Cylinder
		floorPart.Size = Vector3.new(1, R * 2, R * 2)
		-- Top face 0.15 studs above the terrain surface (Y = 0): no z-fighting,
		-- and too low to trip over.
		floorPart.CFrame = CFrame.new(CENTER.X, GY - 0.5, CENTER.Z) * CFrame.Angles(0, 0, math.rad(90))
		floorPart.Material = Enum.Material.Brick
		floorPart.Color = Color3.fromRGB(214, 168, 136)
		floorPart.Anchored = true
		floorPart.CastShadow = false
		floorPart.TopSurface = Enum.SurfaceType.Smooth
		floorPart.BottomSurface = Enum.SurfaceType.Smooth
		floorPart:SetAttribute("FV_Styled", true) -- keep real Brick (Style would remap it)
		floorPart.Parent = floorModel
		floorModel.PrimaryPart = floorPart
		floorModel:SetAttribute("FV_NoSnap", true)
		floorModel.Parent = paving
	end

	-- Fountain: the imported Market_Fountain if there is one, else the part build.
	local base0 = CFrame.new(CENTER)
	local fountainT = propTemplate("Market_Fountain")
	if fountainT then
		-- Front towards the entrance arch (south, +Z).
		local f = spawnAsset(fountainT, CFrame.lookAt(CENTER, CENTER + Vector3.new(0, 0, 1)), D, "Fountain", 21)
		Market.styleFountainWater(f)
	else
		object("Fountain", D, base0, buildFountain)
	end

	local stallFromAsset: { [number]: boolean } = {}
	for _, shop in Shops do
		local k = shop.stall
		local frame = stallFrameCF(k)
		local stall = buildStall(k, shop, stalls, frame)
		stallFromAsset[k] = stall:GetAttribute("FromAsset") == true
		local npc = buildNPC(k, shop, npcs, frame, stallFromAsset[k])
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
		backCluster(k, shop)
	end

	-- Garlands across each walkway between neighbouring part-built stalls'
	-- front posts (imported stalls have their own shapes, so bunting poles
	-- mark their walkways instead).
	local used: { [number]: boolean } = {}
	for _, shop in Shops do
		used[shop.stall] = true
	end
	for k = 1, STALL_COUNT do
		local k2 = k % STALL_COUNT + 1
		if used[k] and used[k2] and not stallFromAsset[k] and not stallFromAsset[k2] then
			local f1 = stallFrameCF(k)
			local f2 = stallFrameCF(k2)
			-- Stall k's left post (x = -POST_X) neighbours stall k+1's right post (x = +POST_X).
			local a = (f1 * CFrame.new(-POST_X, canopyY(FRONT_POST_Z) - 0.4, FRONT_POST_Z)).Position
			local b = (f2 * CFrame.new(POST_X, canopyY(FRONT_POST_Z) - 0.4, FRONT_POST_Z)).Position
			local a2 = (f1 * CFrame.new(-POST_X, canopyY(BACK_POST_Z) - 0.6, BACK_POST_Z)).Position
			local b2 = (f2 * CFrame.new(POST_X, canopyY(BACK_POST_Z) - 0.6, BACK_POST_Z)).Position
			local mid = (a + b) / 2
			object("Garland", D, CFrame.new(mid.X, GY, mid.Z), function()
				stringLights(a, b, 1.3, 9, true)
				bunting(a2, b2, 1.8, 9)
			end)
		end
	end

	-- Benches round the fountain at the stall angles (the walkway ends stay
	-- open); imported planters (no plants of their own) alternate with them.
	for k = 1, STALL_COUNT do
		local a = stallAngle(k)
		local b = polarCF(a, 17.5)
		if k % 2 == 0 and propTemplate("Prop_Planter") then
			propOr("Prop_Planter", b, "Planter", nil)
		else
			propOr("Prop_Bench", b, "Bench", function()
				bench(b, 6)
			end, 6.5)
		end
	end

	-- Lamps at the inner walkway mouths and either side of the entrance arch.
	local gaps = {}
	for g = 0, STALL_COUNT - 1 do
		table.insert(gaps, gapAngle(g))
	end
	for _, a in gaps do
		local side = Vector3.new(math.cos(a), 0, -math.sin(a))
		lamp("Post", polar(a, 22) + side * 5.5, -side)
	end
	local archFrame = polarCF(0, 55)
	object("EntranceArch", D, archFrame, function()
		entranceArch(archFrame)
	end)
	for _, sx in { -1, 1 } do
		local p = (archFrame * CFrame.new(sx * 11, 0, 0)).Position
		lamp("Garden", p, archFrame.LookVector)
	end
	-- A market sign just inside the arch, greeting arrivals.
	local signT = propTemplate("Prop_Market_Sign")
	if signT then
		local ms = spawnAsset(signT, polarCF(math.rad(12), 47, true), D, "MarketSign", nil)
		local board = ms:FindFirstChild("Sign", true)
		if board and board:IsA("BasePart") then
			surfaceText(board, Enum.NormalId.Back, "Farmerville Market", COL.signText, { ppu = 40, maxSize = 90, padY = 0.12 })
		end
	end

	flagstones(paving)

	-- At each walkway mouth on the plaza edge: imported bunting poles and
	-- planters either side (nothing when they are not imported).
	for g, a in gaps do
		if g ~= 1 then
			for _, side in { -1, 1 } do
				local p = polar(a, 55.5) + Vector3.new(math.cos(a), 0, -math.sin(a)) * side * 7.5
				local name = if side == 1 then "Prop_Bunting_Pole" else "Prop_Planter"
				if propTemplate(name) then
					propOr(name, facing(p, CENTER), string.gsub(name, "^Prop_", ""), nil)
				end
			end
		end
	end

	model.Parent = root
	cur = workspace
	return model
end

return Market
