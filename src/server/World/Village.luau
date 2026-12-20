-- Village: everything between the plots and the plaza.
--   * cobbled path surfaces (terrain) with kerbs, gutters, grates, cart tracks,
--     puddles and paved compass junctions (parts)
--   * the verges: hedges, flower borders, Victorian lamps, benches, bins,
--     plot signs and gateposts, crossroad signposts, crates, pumps, barrows,
--     planters and notice boards
--   * the dry-stone perimeter wall with ivy and four timber gate arches
--   * the four rutted country lanes running out into the meadow
--
-- Runs after the terrain (flat grass top at Y = 0 for |x|,|z| <= 680) and
-- before the plots and pavilion. Never builds inside the plaza square
-- (|x|,|z| < PLAZA_HALF) or inside any plot's maximum claim.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Build = require(Shared.Util.Build)
local WorldLayout = require(Shared.Config.WorldLayout)

local Village = {}

-------------------------------------------------------------------------------
-- Layout numbers (all from WorldLayout)
-------------------------------------------------------------------------------
local H = WorldLayout.VILLAGE_HALF -- 640
local CELL = WorldLayout.CELL_SIZE -- 320
local PW = WorldLayout.PATH_WIDTH -- 26
local HW = PW / 2 -- 13
local VERGE = WorldLayout.VERGE_WIDTH -- 19
local VERGE_OUT = HW + VERGE -- 32: plot claim starts here (distance from path line)
local GY = WorldLayout.GROUND_Y
local LANE_LEN = 260
local LANE_W = 18
local WALL_D = H + HW + 14 -- 667: perimeter wall centre line
local GATE_GAP = 15 -- half-width of the wall opening at each lane

-------------------------------------------------------------------------------
-- Palette (docs/ART_STYLE.md)
-------------------------------------------------------------------------------
local C3 = Color3.fromRGB
local OAK = C3(139, 104, 72)
local TIMBER = C3(86, 62, 44)
local SIGN_WOOD = C3(66, 48, 34)
local CREAM = C3(236, 226, 204)
local FIELDSTONE = C3(150, 144, 132)
local SLATE = C3(74, 80, 88)
local SHINGLE = C3(112, 78, 58)
local TERRACOTTA = C3(186, 98, 62)
local IRON = C3(46, 46, 50)
local BRASS = C3(212, 168, 78)
local MEADOW = C3(104, 140, 60)
local LEAF_DEEP = C3(62, 102, 46)
local LEAF_LIGHT = C3(124, 162, 72)
local LAMP_LIGHT = C3(255, 196, 128)
local SOIL = C3(84, 62, 44)
local MUD = C3(96, 76, 56)
local WATER = C3(62, 86, 92)
local KERB_A = C3(158, 152, 140)
local KERB_B = C3(176, 168, 150)
local BIN_GREEN = C3(46, 62, 50)
local PAPER = { C3(238, 230, 206), C3(232, 220, 176), C3(206, 218, 226), C3(234, 206, 196) }
local FLOWERS = {
	C3(150, 120, 190), -- lavender
	C3(206, 96, 112), -- rose
	C3(232, 196, 82), -- buttercup
	C3(236, 230, 214), -- daisy
	C3(200, 72, 54), -- poppy
	C3(222, 150, 170), -- pink
	C3(112, 132, 204), -- cornflower
	C3(236, 150, 70), -- marigold
}

local M = Enum.Material
local rad = math.rad

-------------------------------------------------------------------------------
-- State shared by the builders (set in build)
-------------------------------------------------------------------------------
local rng: Random = Random.new(1)
local function rr(a: number, b: number): number
	return rng:NextNumber(a, b)
end
local function jit(deg: number): number
	return rad(rng:NextNumber(-deg, deg))
end
local function vary(c: Color3, v: number?): Color3
	return Build.vary(c, rng, 0.012, 0.05, v or 0.07)
end
local function pick<T>(t: { T }): T
	return t[rng:NextInteger(1, #t)]
end

-- Part helpers. `D` = decor detail (no collision, query or shadow).
local function P(props)
	Build.throttle()
	return Build.part(props)
end
local function D(props)
	props.decor = true
	Build.throttle()
	return Build.part(props)
end
local function DCyl(props)
	props.decor = true
	Build.throttle()
	return Build.cylinder(props)
end
local function DBall(props)
	props.decor = true
	Build.throttle()
	return Build.ball(props)
end
local function DWedge(props)
	props.decor = true
	Build.throttle()
	return Build.wedge(props)
end

-- Ground height for things outside the flat village square (country lanes).
local groundParams: any = nil
local function groundY(x: number, z: number): number
	if math.abs(x) <= 676 and math.abs(z) <= 676 then
		return GY
	end
	local ok, y = pcall(function()
		if not groundParams then
			groundParams = RaycastParams.new()
			groundParams.FilterType = Enum.RaycastFilterType.Include
			groundParams.FilterDescendantsInstances = { workspace.Terrain }
		end
		local hit = workspace:Raycast(Vector3.new(x, GY + 300, z), Vector3.new(0, -600, 0), groundParams)
		return hit and hit.Position.Y or GY
	end)
	return ok and y or GY
end

-- Painted/carved text on a part face.
local function addText(part: BasePart, face: Enum.NormalId, text: string, opts: { [string]: any }?)
	local o = opts or {}
	local gui = Instance.new("SurfaceGui")
	gui.Name = "Text" .. face.Name
	gui.Face = face
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = o.ppu or 60
	gui.LightInfluence = 0.8
	gui.MaxDistance = o.maxDistance or 180
	local label = Instance.new("TextLabel")
	label.Name = "Label"
	label.Size = UDim2.fromScale(1, 1)
	label.BackgroundTransparency = 1
	label.Font = o.font or Enum.Font.Merriweather
	label.Text = text
	label.TextColor3 = o.color or CREAM
	label.TextScaled = true
	label.TextWrapped = true
	label.TextStrokeColor3 = o.stroke or C3(38, 26, 18)
	label.TextStrokeTransparency = o.strokeT or 0.5
	local pad = Instance.new("UIPadding")
	pad.PaddingLeft = UDim.new(o.padX or 0.08, 0)
	pad.PaddingRight = UDim.new(o.padX or 0.08, 0)
	pad.PaddingTop = UDim.new(o.padY or 0.12, 0)
	pad.PaddingBottom = UDim.new(o.padY or 0.12, 0)
	pad.Parent = label
	label.Parent = gui
	gui.Parent = part
	return gui
end

-------------------------------------------------------------------------------
-- Small props (each built from a ground CFrame `cf`: origin on the ground,
-- LookVector = the way the prop faces)
-------------------------------------------------------------------------------

local function grassTuft(parent: Instance, pos: Vector3, withFlower: boolean?)
	DBall({
		Name = "Tuft",
		Diameter = 1.4,
		CFrame = CFrame.new(pos + Vector3.new(0, 0.12, 0)),
		Material = M.Grass,
		Color = vary(MEADOW, 0.1),
		Parent = parent,
	})
	if withFlower then
		DBall({
			Name = "Bloom",
			Diameter = 0.5,
			CFrame = CFrame.new(pos + Vector3.new(rr(-0.3, 0.3), 0.92, rr(-0.3, 0.3))),
			Material = M.SmoothPlastic,
			Color = vary(pick(FLOWERS), 0.06),
			Parent = parent,
		})
	end
end

-- Victorian cast-iron street lamp with a glass lantern head (11 parts, 1 light).
local function lamp(parent: Instance, cf: CFrame)
	local m = Build.model("Lamp", parent)
	local iron = vary(IRON, 0.03)
	DCyl({ Name = "Footing", Diameter = 1.9, Height = 0.4, CFrame = cf * CFrame.new(0, 0.2, 0), Material = M.Cobblestone, Color = vary(FIELDSTONE), Parent = m })
	Build.cylinder({ Name = "Base", Diameter = 1.15, Height = 1.6, CFrame = cf * CFrame.new(0, 1.2, 0), Material = M.Metal, Color = iron, noShadow = true, Parent = m })
	Build.cylinder({ Name = "Pole", Diameter = 0.42, Height = 8.6, CFrame = cf * CFrame.new(0, 6.3, 0), Material = M.Metal, Color = iron, Parent = m })
	DCyl({ Name = "Capital", Diameter = 1.25, Height = 0.4, CFrame = cf * CFrame.new(0, 10.8, 0), Material = M.Metal, Color = iron, Parent = m })
	D({
		Name = "Glass",
		Size = Vector3.new(1.05, 1.5, 1.05),
		CFrame = cf * CFrame.new(0, 11.76, 0),
		Material = M.Glass,
		Color = C3(255, 228, 186),
		Transparency = 0.55,
		Reflectance = 0.08,
		Parent = m,
	})
	local filament = D({
		Name = "Filament",
		Size = Vector3.new(0.24, 0.8, 0.24),
		CFrame = cf * CFrame.new(0, 11.7, 0),
		Material = M.Neon,
		Color = C3(255, 204, 146),
		Parent = m,
	})
	Build.light(filament, "Point", { Color = LAMP_LIGHT, Range = 18, Brightness = 1.2, Shadows = false })
	D({ Name = "Roof", Size = Vector3.new(1.6, 0.2, 1.6), CFrame = cf * CFrame.new(0, 12.6, 0), Material = M.Metal, Color = iron, Parent = m })
	D({ Name = "RoofCap", Size = Vector3.new(1.05, 0.45, 1.05), CFrame = cf * CFrame.new(0, 12.9, 0) * CFrame.Angles(0, rad(45), 0), Material = M.Metal, Color = iron, Parent = m })
	DBall({ Name = "Finial", Diameter = 0.42, CFrame = cf * CFrame.new(0, 13.32, 0), Material = M.Metal, Color = vary(BRASS, 0.05), Parent = m })
	return m
end

-- Wooden slatted bench with cast-iron ends. Front (seat side) = LookVector.
local function bench(parent: Instance, cf: CFrame)
	local m = Build.model("Bench", parent)
	local iron = vary(IRON, 0.03)
	for _, x in { -2.45, 2.45 } do
		D({ Name = "End", Size = Vector3.new(0.3, 2.7, 1.9), CFrame = cf * CFrame.new(x, 1.35, 0.1), Material = M.Metal, Color = iron, Parent = m })
	end
	for i, z in { -0.62, 0, 0.62 } do
		-- the middle slat collides so players can stand on the bench
		local slat = Build.part({
			Name = "Seat",
			Size = Vector3.new(5.4, 0.18, 0.5),
			CFrame = cf * CFrame.new(0, 1.55, z) * CFrame.Angles(0, jit(0.6), 0),
			Material = M.WoodPlanks,
			Color = vary(OAK),
			Parent = m,
		})
		if i ~= 2 then
			Build.decor(slat)
		else
			slat.CastShadow = false
		end
	end
	for _, y in { 2.25, 2.85 } do
		D({
			Name = "Back",
			Size = Vector3.new(5.4, 0.45, 0.16),
			CFrame = cf * CFrame.new(0, y, 1.0 + (y - 2.25) * 0.2) * CFrame.Angles(rad(12), 0, 0),
			Material = M.WoodPlanks,
			Color = vary(OAK),
			Parent = m,
		})
	end
	return m
end

-- Cast-iron litter bin.
local function bin(parent: Instance, cf: CFrame)
	local m = Build.model("Bin", parent)
	local c = vary(BIN_GREEN, 0.04)
	Build.cylinder({ Name = "Body", Diameter = 1.6, Height = 2.6, CFrame = cf * CFrame.new(0, 1.3, 0), Material = M.Metal, Color = c, noShadow = true, Parent = m })
	DCyl({ Name = "Rim", Diameter = 1.8, Height = 0.24, CFrame = cf * CFrame.new(0, 2.6, 0), Material = M.Metal, Color = vary(BRASS, 0.06), Parent = m })
	DBall({ Name = "Lid", Diameter = 1.5, CFrame = cf * CFrame.new(0, 2.6, 0), Material = M.Metal, Color = c, Parent = m })
	return m
end

-- Painted plot sign, text facing LookVector.
local function plotSign(parent: Instance, cf: CFrame, plotId: number)
	local m = Build.model("PlotSign" .. plotId, parent)
	m:SetAttribute("PlotId", plotId)
	for _, x in { -2.5, 2.5 } do
		P({ Name = "Post", Size = Vector3.new(0.45, 4.6, 0.45), CFrame = cf * CFrame.new(x, 2.3, 0.05) * CFrame.Angles(0, 0, jit(1.2)), Material = M.Wood, Color = vary(TIMBER), noShadow = true, Parent = m })
	end
	local board = D({ Name = "Board", Size = Vector3.new(5.6, 2.3, 0.3), CFrame = cf * CFrame.new(0, 3.3, 0), Material = M.Wood, Color = vary(SIGN_WOOD, 0.04), Parent = m })
	addText(board, Enum.NormalId.Front, "Plot " .. plotId, { maxDistance = 220 })
	addText(board, Enum.NormalId.Back, "Plot " .. plotId, { maxDistance = 120 })
	D({ Name = "TrimTop", Size = Vector3.new(6.1, 0.26, 0.5), CFrame = cf * CFrame.new(0, 4.56, 0), Material = M.Wood, Color = vary(OAK), Parent = m })
	D({ Name = "TrimBottom", Size = Vector3.new(6.0, 0.2, 0.42), CFrame = cf * CFrame.new(0, 2.08, 0), Material = M.Wood, Color = vary(OAK), Parent = m })
	grassTuft(m, (cf * CFrame.new(-2.5, 0, 0.2)).Position, true)
	return m
end

-- A pair of fieldstone gateposts either side of a plot entrance.
local function gateposts(parent: Instance, cf: CFrame, halfGap: number)
	local m = Build.model("PlotEntrance", parent)
	for _, x in { -halfGap, halfGap } do
		local c = cf * CFrame.new(x, 0, 0) * CFrame.Angles(0, jit(2), 0)
		P({ Name = "Pier", Size = Vector3.new(1.8, 3.0, 1.8), CFrame = c * CFrame.new(0, 1.5, 0), Material = M.Limestone, Color = vary(FIELDSTONE), noShadow = true, Parent = m })
		D({ Name = "Cap", Size = Vector3.new(2.2, 0.4, 2.2), CFrame = c * CFrame.new(0, 3.2, 0), Material = M.Slate, Color = vary(SLATE), Parent = m })
		DBall({ Name = "Ball", Diameter = 1.05, CFrame = c * CFrame.new(0, 3.85, 0), Material = M.Limestone, Color = vary(CREAM, 0.05), Parent = m })
	end
	return m
end

-- A wooden finger post. `arms` = { {dir = Vector3, text = string}, ... }.
local function signpost(parent: Instance, pos: Vector3, arms: { { dir: Vector3, text: string } }, height: number?)
	local m = Build.model("Signpost", parent)
	local h = height or 9
	P({ Name = "Post", Size = Vector3.new(0.6, h, 0.6), CFrame = CFrame.new(pos + Vector3.new(0, h / 2, 0)) * CFrame.Angles(0, jit(4), 0), Material = M.Wood, Color = vary(TIMBER), noShadow = true, Parent = m })
	D({ Name = "Collar", Size = Vector3.new(1.2, 0.6, 1.2), CFrame = CFrame.new(pos + Vector3.new(0, 0.3, 0)) * CFrame.Angles(0, jit(10), 0), Material = M.Cobblestone, Color = vary(FIELDSTONE), Parent = m })
	D({ Name = "Cap", Size = Vector3.new(0.85, 0.3, 0.85), CFrame = CFrame.new(pos + Vector3.new(0, h + 0.15, 0)), Material = M.Wood, Color = vary(OAK), Parent = m })
	DBall({ Name = "Finial", Diameter = 0.55, CFrame = CFrame.new(pos + Vector3.new(0, h + 0.5, 0)), Material = M.Wood, Color = vary(OAK), Parent = m })
	for i, arm in arms do
		local dir = Vector3.new(arm.dir.X, 0, arm.dir.Z).Unit
		local y = h - 1.3 - (i - 1) * 1.25
		local center = pos + Vector3.new(0, y, 0) + dir * 2.85
		local frame = CFrame.fromMatrix(center, dir, Vector3.yAxis) * CFrame.Angles(0, 0, jit(1.5))
		local board = D({ Name = "Arm", Size = Vector3.new(4.9, 1.0, 0.24), CFrame = frame, Material = M.Wood, Color = vary(SIGN_WOOD, 0.04), Parent = m })
		D({ Name = "Tip", Size = Vector3.new(0.71, 0.71, 0.24), CFrame = frame * CFrame.new(2.45, 0, 0) * CFrame.Angles(0, 0, rad(45)), Material = M.Wood, Color = board.Color, Parent = m })
		addText(board, Enum.NormalId.Front, arm.text, { padY = 0.1, maxDistance = 120 })
		addText(board, Enum.NormalId.Back, arm.text, { padY = 0.1, maxDistance = 120 })
	end
	return m
end

-- Stacked crates and banded barrels.
local function crates(parent: Instance, cf: CFrame)
	local m = Build.model("Crates", parent)
	local function crate(c: CFrame)
		P({ Name = "Crate", Size = Vector3.new(2.4, 2.4, 2.4), CFrame = c, Material = M.WoodPlanks, Color = vary(OAK, 0.1), noShadow = true, Parent = m })
	end
	crate(cf * CFrame.new(0, 1.2, 0) * CFrame.Angles(0, jit(6), 0))
	crate(cf * CFrame.new(2.5, 1.2, 0.5) * CFrame.Angles(0, rad(12) + jit(4), 0))
	crate(cf * CFrame.new(1.2, 3.6, 0.2) * CFrame.Angles(0, jit(10), 0))
	for _, off in { Vector3.new(-2.6, 0, 1.0), Vector3.new(-1.5, 0, -1.9) } do
		local c = cf * CFrame.new(off)
		Build.cylinder({ Name = "Barrel", Diameter = 2.1, Height = 2.9, CFrame = c * CFrame.new(0, 1.45, 0), Material = M.Wood, Color = vary(C3(122, 86, 56)), noShadow = true, Parent = m })
		for _, y in { 0.55, 2.35 } do
			DCyl({ Name = "Hoop", Diameter = 2.2, Height = 0.18, CFrame = c * CFrame.new(0, y, 0), Material = M.CorrodedMetal, Color = vary(IRON, 0.04), Parent = m })
		end
	end
	DBall({ Name = "Apples", Diameter = 1.6, CFrame = cf * CFrame.new(-2.6, 2.75, 1.0), Material = M.SmoothPlastic, Color = vary(C3(168, 52, 40), 0.05), Parent = m })
	grassTuft(m, (cf * CFrame.new(1.4, 0, -1.6)).Position, false)
	return m
end

-- Cast-iron hand pump over a stone trough.
local function pump(parent: Instance, cf: CFrame)
	local m = Build.model("WaterPump", parent)
	P({ Name = "Trough", Size = Vector3.new(4.2, 1.5, 2.1), CFrame = cf * CFrame.new(0, 0.75, -0.6), Material = M.Granite, Color = vary(FIELDSTONE), noShadow = true, Parent = m })
	D({ Name = "Water", Size = Vector3.new(3.6, 0.1, 1.5), CFrame = cf * CFrame.new(0, 1.42, -0.6), Material = M.Glass, Color = WATER, Transparency = 0.25, Reflectance = 0.2, Parent = m })
	D({ Name = "Plinth", Size = Vector3.new(1.5, 0.6, 1.5), CFrame = cf * CFrame.new(0, 0.3, 1.2), Material = M.Cobblestone, Color = vary(FIELDSTONE), Parent = m })
	Build.cylinder({ Name = "Barrel", Diameter = 0.8, Height = 3.6, CFrame = cf * CFrame.new(0, 2.4, 1.2), Material = M.Metal, Color = vary(C3(52, 70, 60), 0.04), noShadow = true, Parent = m })
	D({ Name = "Spout", Size = Vector3.new(0.3, 0.3, 1.1), CFrame = cf * CFrame.new(0, 3.3, 0.55) * CFrame.Angles(rad(-15), 0, 0), Material = M.Metal, Color = vary(IRON), Parent = m })
	DBall({ Name = "Cap", Diameter = 0.95, CFrame = cf * CFrame.new(0, 4.25, 1.2), Material = M.Metal, Color = vary(C3(52, 70, 60), 0.04), Parent = m })
	Build.beam(
		(cf * CFrame.new(0, 4.1, 1.4)).Position,
		(cf * CFrame.new(0, 4.9, 3.6)).Position,
		{ Name = "Handle", Width = 0.22, Thickness = 0.22, Material = M.Metal, Color = vary(IRON), decor = true, Parent = m }
	)
	D({ Name = "Puddle", Size = Vector3.new(3.4, 0.05, 1.6), CFrame = cf * CFrame.new(0.6, 0.03, -2.4) * CFrame.Angles(0, jit(20), 0), Material = M.Glass, Color = WATER, Transparency = 0.4, Reflectance = 0.25, Parent = m })
	return m
end

-- Wooden barrow loaded with flower pots.
local function flowerBarrow(parent: Instance, cf: CFrame)
	local m = Build.model("FlowerBarrow", parent)
	local wood = vary(C3(120, 140, 110), 0.05) -- sage-painted wood
	P({ Name = "Tray", Size = Vector3.new(2.4, 1.0, 3.8), CFrame = cf * CFrame.new(0, 1.7, 0) * CFrame.Angles(rad(-4), 0, 0), Material = M.WoodPlanks, Color = wood, noShadow = true, Parent = m })
	DCyl({ Name = "Wheel", Diameter = 1.7, Height = 0.3, CFrame = cf * CFrame.new(0, 0.85, -2.1) * CFrame.Angles(0, 0, rad(90)), Material = M.Wood, Color = vary(TIMBER), Parent = m })
	for _, x in { -0.9, 0.9 } do
		Build.beam(
			(cf * CFrame.new(x, 1.5, 1.2)).Position,
			(cf * CFrame.new(x * 1.2, 2.0, 3.7)).Position,
			{ Name = "Handle", Width = 0.25, Thickness = 0.25, Material = M.Wood, Color = vary(TIMBER), decor = true, Parent = m }
		)
		D({ Name = "Leg", Size = Vector3.new(0.25, 1.2, 0.25), CFrame = cf * CFrame.new(x, 0.6, 1.4), Material = M.Wood, Color = vary(TIMBER), Parent = m })
	end
	for i, z in { -1.1, 0, 1.1 } do
		local x = (i % 2 == 0) and 0.35 or -0.35
		DCyl({ Name = "Pot", Diameter = 0.95, Height = 0.8, CFrame = cf * CFrame.new(x, 2.55, z), Material = M.Concrete, Color = vary(TERRACOTTA), Parent = m })
		DBall({ Name = "Foliage", Diameter = 1.15, CFrame = cf * CFrame.new(x, 3.1, z), Material = M.LeafyGrass, Color = vary(LEAF_DEEP), Parent = m })
		DBall({ Name = "Blooms", Diameter = 0.8, CFrame = cf * CFrame.new(x + 0.15, 3.45, z - 0.1), Material = M.SmoothPlastic, Color = vary(pick(FLOWERS), 0.05), Parent = m })
	end
	return m
end

-- Small handcart of parcels for the village post.
local function mailCart(parent: Instance, cf: CFrame)
	local m = Build.model("MailCart", parent)
	local red = vary(C3(142, 52, 40), 0.05)
	P({ Name = "Box", Size = Vector3.new(3.0, 1.4, 2.0), CFrame = cf * CFrame.new(0, 1.9, 0), Material = M.WoodPlanks, Color = red, noShadow = true, Parent = m })
	D({ Name = "Trim", Size = Vector3.new(3.2, 0.2, 2.2), CFrame = cf * CFrame.new(0, 2.65, 0), Material = M.Wood, Color = vary(CREAM, 0.04), Parent = m })
	for _, x in { -1.65, 1.65 } do
		DCyl({ Name = "Wheel", Diameter = 1.9, Height = 0.25, CFrame = cf * CFrame.new(x, 0.95, 0) * CFrame.Angles(0, 0, rad(90)), Material = M.Wood, Color = vary(TIMBER), Parent = m })
	end
	Build.beam((cf * CFrame.new(0, 1.9, -1.0)).Position, (cf * CFrame.new(0, 1.2, -3.4)).Position, { Name = "Shaft", Width = 0.25, Thickness = 0.25, Material = M.Wood, Color = vary(TIMBER), decor = true, Parent = m })
	D({ Name = "Parcel", Size = Vector3.new(1.3, 0.9, 1.0), CFrame = cf * CFrame.new(-0.6, 3.1, 0.2) * CFrame.Angles(0, jit(14), 0), Material = M.Cardboard, Color = vary(C3(176, 140, 98)), Parent = m })
	D({ Name = "Parcel", Size = Vector3.new(0.9, 0.7, 0.8), CFrame = cf * CFrame.new(0.7, 3.0, -0.1) * CFrame.Angles(0, jit(20), 0), Material = M.Cardboard, Color = vary(C3(190, 156, 110)), Parent = m })
	DBall({ Name = "Sack", Diameter = 1.4, CFrame = cf * CFrame.new(0.5, 3.0, 0.6), Material = M.Fabric, Color = vary(C3(196, 176, 136)), Parent = m })
	return m
end

-- Half-barrel planter with a clipped topiary.
local function planter(parent: Instance, cf: CFrame)
	local m = Build.model("Planter", parent)
	Build.cylinder({ Name = "Tub", Diameter = 3.2, Height = 1.7, CFrame = cf * CFrame.new(0, 0.85, 0), Material = M.Wood, Color = vary(C3(122, 86, 56)), noShadow = true, Parent = m })
	DCyl({ Name = "Hoop", Diameter = 3.3, Height = 0.2, CFrame = cf * CFrame.new(0, 1.3, 0), Material = M.CorrodedMetal, Color = vary(IRON), Parent = m })
	DCyl({ Name = "Soil", Diameter = 2.9, Height = 0.1, CFrame = cf * CFrame.new(0, 1.66, 0), Material = M.Ground, Color = vary(SOIL), Parent = m })
	DCyl({ Name = "Trunk", Diameter = 0.35, Height = 2.6, CFrame = cf * CFrame.new(0, 2.9, 0), Material = M.Wood, Color = vary(TIMBER), Parent = m })
	DBall({ Name = "Topiary", Diameter = 2.8, CFrame = cf * CFrame.new(0, 4.6, 0), Material = M.LeafyGrass, Color = vary(LEAF_DEEP), Parent = m })
	DBall({ Name = "TopiaryTop", Diameter = 1.7, CFrame = cf * CFrame.new(0, 6.25, 0), Material = M.LeafyGrass, Color = vary(LEAF_LIGHT), Parent = m })
	return m
end

-- Village notice board with a little shingle roof and pinned notes. Faces LookVector.
local NOTES = {
	"Barn upgrades now at the Pavilion!",
	"Mind your fences: big animals need big pens.",
	"Market every day at dawn.",
	"Lost: one very fluffy sheep. Answers to Biscuit.",
	"Fresh water troughs at the Pavilion shops.",
	"Decor crates restocked often!",
}
local function noticeBoard(parent: Instance, cf: CFrame)
	local m = Build.model("NoticeBoard", parent)
	for _, x in { -3.2, 3.2 } do
		P({ Name = "Post", Size = Vector3.new(0.55, 7.4, 0.55), CFrame = cf * CFrame.new(x, 3.7, 0), Material = M.Wood, Color = vary(TIMBER), noShadow = true, Parent = m })
		D({ Name = "Footing", Size = Vector3.new(1.1, 0.5, 1.1), CFrame = cf * CFrame.new(x, 0.25, 0) * CFrame.Angles(0, jit(8), 0), Material = M.Cobblestone, Color = vary(FIELDSTONE), Parent = m })
	end
	D({ Name = "Frame", Size = Vector3.new(6.2, 3.8, 0.3), CFrame = cf * CFrame.new(0, 4.0, 0), Material = M.Wood, Color = vary(OAK), Parent = m })
	D({ Name = "Cork", Size = Vector3.new(5.6, 3.2, 0.1), CFrame = cf * CFrame.new(0, 4.0, -0.18), Material = M.Cardboard, Color = vary(C3(170, 128, 88)), Parent = m })
	local title = D({ Name = "Title", Size = Vector3.new(6.6, 0.9, 0.3), CFrame = cf * CFrame.new(0, 6.4, -0.05), Material = M.Wood, Color = vary(SIGN_WOOD, 0.04), Parent = m })
	addText(title, Enum.NormalId.Front, "Welcome to Farmerville", { padY = 0.1, maxDistance = 160 })
	-- shingle roof (two wedges meeting at a ridge)
	DWedge({ Name = "RoofFront", Size = Vector3.new(7.6, 0.9, 1.0), CFrame = cf * CFrame.new(0, 7.35, -0.5), Material = M.RoofShingles, Color = vary(SHINGLE), Parent = m })
	DWedge({ Name = "RoofBack", Size = Vector3.new(7.6, 0.9, 1.0), CFrame = cf * CFrame.new(0, 7.35, 0.5) * CFrame.Angles(0, math.pi, 0), Material = M.RoofShingles, Color = vary(SHINGLE), Parent = m })
	-- pinned notes
	local spots = { Vector2.new(-1.9, 4.6), Vector2.new(-0.4, 4.9), Vector2.new(1.4, 4.5), Vector2.new(-1.3, 3.2), Vector2.new(0.9, 3.1) }
	for i, s in spots do
		local note = D({
			Name = "Note",
			Size = Vector3.new(1.35, 1.2, 0.04),
			CFrame = cf * CFrame.new(s.X, s.Y, -0.25) * CFrame.Angles(0, 0, jit(7)),
			Material = M.SmoothPlastic,
			Color = vary(PAPER[(i - 1) % #PAPER + 1], 0.03),
			Parent = m,
		})
		addText(note, Enum.NormalId.Front, NOTES[(i - 1) % #NOTES + 1], {
			color = C3(58, 46, 38),
			strokeT = 1,
			font = Enum.Font.IndieFlower,
			ppu = 80,
			padX = 0.06,
			padY = 0.06,
			maxDistance = 40,
		})
		DBall({ Name = "Pin", Diameter = 0.16, CFrame = cf * CFrame.new(s.X, s.Y + 0.48, -0.3), Material = M.SmoothPlastic, Color = vary(C3(176, 52, 44), 0.04), Parent = m })
	end
	grassTuft(m, (cf * CFrame.new(-3.2, 0, 0.6)).Position, true)
	grassTuft(m, (cf * CFrame.new(3.4, 0, -0.5)).Position, true)
	return m
end

-------------------------------------------------------------------------------
-- Planting (hedges, flower borders) along a verge
-------------------------------------------------------------------------------

-- A clipped boxwood hedge run from a to b (ground points), split into pieces.
local function hedge(parent: Instance, a: Vector3, b: Vector3)
	local len = (b - a).Magnitude
	if len < 3 then
		return
	end
	local dir = (b - a).Unit
	local n = math.max(1, math.ceil(len / 30))
	local pl = len / n
	for i = 1, n do
		local mid = a + dir * (pl * (i - 0.5))
		local hgt = 2.3 + rr(-0.15, 0.2)
		local cf = CFrame.lookAt(mid, mid + dir) * CFrame.Angles(0, jit(1.2), 0)
		P({ Name = "Hedge", Size = Vector3.new(2.4, hgt, pl + 0.3), CFrame = cf * CFrame.new(0, hgt / 2, 0), Material = M.LeafyGrass, Color = vary(LEAF_DEEP, 0.08), noShadow = false, Parent = parent })
		D({ Name = "HedgeTop", Size = Vector3.new(2.0, 0.5, pl - 0.2), CFrame = cf * CFrame.new(0, hgt + 0.2, 0), Material = M.LeafyGrass, Color = vary(LEAF_LIGHT, 0.08), Parent = parent })
	end
	-- clipped topiary balls on some run ends
	for _, endPos in { a, b } do
		if rng:NextNumber() < 0.16 then
			DBall({ Name = "HedgeBall", Diameter = 2.2, CFrame = CFrame.new(endPos + Vector3.new(0, 3.1, 0)), Material = M.LeafyGrass, Color = vary(LEAF_DEEP, 0.08), Parent = parent })
		end
	end
end

-- A flower border from a to b: soil edge, leafy mound and a row of blooms.
local function flowerBed(parent: Instance, a: Vector3, b: Vector3)
	local len = (b - a).Magnitude
	if len < 3 then
		return
	end
	local dir = (b - a).Unit
	local mid = (a + b) / 2
	local cf = CFrame.lookAt(mid, mid + dir)
	D({ Name = "BedSoil", Size = Vector3.new(2.6, 0.3, len), CFrame = cf * CFrame.new(0, 0.12, 0), Material = M.Ground, Color = vary(SOIL), Parent = parent })
	D({ Name = "BedFoliage", Size = Vector3.new(1.9, 0.75, len - 0.5), CFrame = cf * CFrame.new(0, 0.55, 0) * CFrame.Angles(0, 0, jit(1)), Material = M.LeafyGrass, Color = vary(LEAF_DEEP, 0.08), Parent = parent })
	local c1, c2 = pick(FLOWERS), pick(FLOWERS)
	local count = math.max(1, math.floor(len / 3.6))
	local step = len / count
	for i = 1, count do
		local z = -len / 2 + step * (i - 0.5) + rr(-0.3, 0.3)
		DBall({
			Name = "Bloom",
			Diameter = 1.2,
			CFrame = cf * CFrame.new(((i % 2) * 2 - 1) * rr(0.15, 0.45), rr(1.05, 1.3), z),
			Material = M.SmoothPlastic,
			Color = vary(i % 3 == 0 and c2 or c1, 0.06),
			Parent = parent,
		})
	end
end

-------------------------------------------------------------------------------
-- Grid helpers
-------------------------------------------------------------------------------

export type Seg = {
	axis: string, -- "Z": runs along Z at x = L; "X": runs along X at z = L
	L: number,
	a0: number,
	a1: number,
	along: Vector3,
	across: Vector3,
}

local function world(seg: Seg, s: number, d: number, y: number?): Vector3
	if seg.axis == "Z" then
		return Vector3.new(seg.L + d, y or GY, s)
	end
	return Vector3.new(s, y or GY, seg.L + d)
end

local plotByCell: { [string]: any } = {}
local function cellKey(x: number, z: number): string
	return string.format("%d,%d", math.floor(x + 0.5), math.floor(z + 0.5))
end

-- "plot" (with info), "plaza" or "outside" for the cell whose centre is (x, z).
local function cellAt(x: number, z: number): (string, any)
	if math.abs(x) > H or math.abs(z) > H then
		return "outside", nil
	end
	if math.abs(x) < CELL and math.abs(z) < CELL then
		return "plaza", nil
	end
	return "plot", plotByCell[cellKey(x, z)]
end

-- The main (26 wide) path entries from WorldLayout.
local function mainPaths()
	local out = {}
	for _, p in WorldLayout.PATHS do
		if p.width == PW then
			table.insert(out, p)
		end
	end
	return out
end

-- Splits every main path into per-cell spans between crossings.
local function segments(): { Seg }
	local segs = {}
	for _, p in mainPaths() do
		local axis = (math.abs(p.a.X - p.b.X) < 0.01) and "Z" or "X"
		local L = axis == "Z" and p.a.X or p.a.Z
		local lo = axis == "Z" and math.min(p.a.Z, p.b.Z) or math.min(p.a.X, p.b.X)
		local hi = axis == "Z" and math.max(p.a.Z, p.b.Z) or math.max(p.a.X, p.b.X)
		local t = lo
		while t < hi - 1 do
			local t1 = math.min(t + CELL, hi)
			table.insert(segs, {
				axis = axis,
				L = L,
				a0 = t,
				a1 = t1,
				along = axis == "Z" and Vector3.zAxis or Vector3.xAxis,
				across = axis == "Z" and Vector3.xAxis or Vector3.zAxis,
			})
			t = t1
		end
	end
	return segs
end

local function onPath(axis: string, L: number, s: number): boolean
	for _, p in mainPaths() do
		local pAxis = (math.abs(p.a.X - p.b.X) < 0.01) and "Z" or "X"
		local pL = pAxis == "Z" and p.a.X or p.a.Z
		if pAxis == axis and math.abs(pL - L) < 0.01 then
			local lo = pAxis == "Z" and math.min(p.a.Z, p.b.Z) or math.min(p.a.X, p.b.X)
			local hi = pAxis == "Z" and math.max(p.a.Z, p.b.Z) or math.max(p.a.X, p.b.X)
			if s >= lo - 0.01 and s <= hi + 0.01 then
				return true
			end
		end
	end
	return false
end

-------------------------------------------------------------------------------
-- 1. Path surfaces
-------------------------------------------------------------------------------

local function paintPaths()
	local terrain = workspace.Terrain
	for _, p in mainPaths() do
		local mid = (p.a + p.b) / 2
		local len = (p.b - p.a).Magnitude + PW
		local isZ = math.abs(p.a.X - p.b.X) < 0.01
		local size = isZ and Vector3.new(PW, 4, len) or Vector3.new(len, 4, PW)
		terrain:FillBlock(CFrame.new(mid.X, GY - 2, mid.Z), size, Enum.Material.Cobblestone)
	end
end

local function pathDetail(parent: Instance, seg: Seg, index: number)
	local s0, s1 = seg.a0 + HW, seg.a1 - HW
	local span = s1 - s0
	-- Kerb stones along both edges.
	local KL = 13.4
	local n = math.floor(span / (KL + 0.12))
	local step = span / n
	for _, side in { -1, 1 } do
		for i = 1, n do
			local s = s0 + step * (i - 0.5)
			local pos = world(seg, s, side * (HW - 0.7), GY + 0.24)
			D({
				Name = "Kerb",
				Size = Vector3.new(1.1, 0.5, KL),
				CFrame = CFrame.lookAt(pos, pos + seg.along) * CFrame.Angles(jit(0.4), jit(0.25), 0),
				Material = (i + index) % 3 == 0 and M.Limestone or M.Granite,
				Color = vary((i + index) % 2 == 0 and KERB_A or KERB_B, 0.06),
				Parent = parent,
			})
		end
	end
	-- Drainage gutter on one side, with iron grates.
	local gside = (index % 2 == 0) and 1 or -1
	local gpos = world(seg, (s0 + s1) / 2, gside * (HW - 1.75), GY + 0.05)
	D({ Name = "Gutter", Size = Vector3.new(1.0, 0.1, span), CFrame = CFrame.lookAt(gpos, gpos + seg.along), Material = M.Slate, Color = vary(C3(92, 94, 96), 0.04), Parent = parent })
	local s = s0 + 36 + rr(-6, 6)
	while s < s1 - 20 do
		local p = world(seg, s, gside * (HW - 1.75), GY + 0.1)
		D({ Name = "Grate", Size = Vector3.new(1.3, 0.06, 1.8), CFrame = CFrame.lookAt(p, p + seg.along), Material = M.DiamondPlate, Color = vary(IRON, 0.03), Parent = parent })
		s += 95 + rr(-8, 8)
	end
	-- Worn cart tracks (on about half the spans).
	if rng:NextNumber() < 0.28 then
		for _, lat in { -3.6, 3.6 } do
			local t = s0 + rr(4, 30)
			while t < s1 - 12 do
				local len = rr(14, 40)
				local te = math.min(t + len, s1 - 6)
				local p = world(seg, (t + te) / 2, lat + rr(-0.3, 0.3), GY + 0.03)
				D({ Name = "CartTrack", Size = Vector3.new(1.7, 0.05, te - t), CFrame = CFrame.lookAt(p, p + seg.along) * CFrame.Angles(0, jit(0.5), 0), Material = M.Cobblestone, Color = vary(C3(98, 90, 80), 0.05), Parent = parent })
				t = te + rr(12, 40)
			end
		end
	end
	-- Puddles
	for _ = 1, rng:NextInteger(0, 2) do
		local p = world(seg, rr(s0 + 20, s1 - 20), rr(-8, 8), GY + 0.04)
		local base = CFrame.new(p) * CFrame.Angles(0, rr(0, math.pi), 0)
		local d1 = rr(3, 5.5)
		DCyl({ Name = "Puddle", Diameter = d1, Height = 0.05, CFrame = base, Material = M.Glass, Color = WATER, Transparency = 0.35, Reflectance = 0.3, Parent = parent })
		DCyl({ Name = "Puddle", Diameter = d1 * 0.7, Height = 0.05, CFrame = base * CFrame.new(d1 * 0.45, 0.005, 0), Material = M.Glass, Color = WATER, Transparency = 0.35, Reflectance = 0.3, Parent = parent })
	end
end

-- Paved compass-rose junction at a crossroad.
local function junction(parent: Instance, c: Vector3)
	local m = Build.model("Junction", parent)
	local base = CFrame.new(c.X, GY, c.Z)
	DCyl({ Name = "Ring", Diameter = 22, Height = 0.1, CFrame = base * CFrame.new(0, 0.05, 0), Material = M.Cobblestone, Color = vary(C3(108, 102, 94), 0.04), Parent = m })
	DCyl({ Name = "Field", Diameter = 19, Height = 0.1, CFrame = base * CFrame.new(0, 0.07, 0), Material = M.Cobblestone, Color = vary(C3(150, 140, 124), 0.04), Parent = m })
	for i = 0, 3 do
		local len = (i % 2 == 0) and 13 or 9
		D({
			Name = "StarArm",
			Size = Vector3.new(0.9, 0.05, len),
			CFrame = base * CFrame.Angles(0, rad(45 * i), 0) * CFrame.new(0, 0.12, 0),
			Material = M.Slate,
			Color = vary(SLATE, 0.04),
			Parent = m,
		})
	end
	DCyl({ Name = "BrassRing", Diameter = 5.8, Height = 0.1, CFrame = base * CFrame.new(0, 0.14, 0), Material = M.Metal, Color = vary(BRASS, 0.04), Parent = m })
	DCyl({ Name = "CentreStone", Diameter = 5, Height = 0.1, CFrame = base * CFrame.new(0, 0.17, 0), Material = M.Marble, Color = vary(CREAM, 0.03), Parent = m })
	DCyl({ Name = "Boss", Diameter = 1.4, Height = 0.06, CFrame = base * CFrame.new(0, 0.21, 0), Material = M.Metal, Color = vary(BRASS, 0.04), Parent = m })
	return m
end

-------------------------------------------------------------------------------
-- 2. Verges
-------------------------------------------------------------------------------

local LAMP_D = HW + 2.2 -- lamp line, close to the kerb
local FURN_D = HW + 4.0 -- benches/bins
local BED_FRONT_D = HW + 11.5 -- flower border in front of a hedge
local HEDGE_D = HW + 15.6 -- hedge line, back of the verge
local BED_BACK_D = HW + 15.4

local function vergeStrip(parent: Instance, seg: Seg, side: number, plot: any, lampSlots: { number })
	local s0, s1 = seg.a0 + HW, seg.a1 - HW
	local mid = (seg.a0 + seg.a1) / 2
	local facePath = seg.across * -side -- direction from verge towards the path
	local facesThisPath = plot and plot.cframe.LookVector:Dot(facePath) > 0.9

	-- Exclusion zones along s.
	local excl = {}
	if facesThisPath then
		table.insert(excl, { mid - 16, mid + 16 })
	end

	local function free(a: number, b: number): boolean
		for _, e in excl do
			if b > e[1] and a < e[2] then
				return false
			end
		end
		return true
	end

	local function at(s: number, d: number): Vector3
		return world(seg, s, side * d)
	end
	local function faceCF(s: number, d: number): CFrame
		local p = at(s, d)
		return CFrame.lookAt(p, p + facePath)
	end

	-- Lamps (positions decided by the caller so they alternate sides).
	for _, s in lampSlots do
		lamp(parent, faceCF(s, LAMP_D))
		if rng:NextNumber() < 0.25 then
			grassTuft(parent, at(s + 1.1, LAMP_D + 0.9), true)
		end
	end

	if facesThisPath then
		-- Entrance: cobbled apron, gateposts, plot sign.
		local apron = at(mid, (HW + VERGE_OUT - 1) / 2)
		local apronSize = seg.axis == "Z" and Vector3.new(VERGE - 1, 4, 24) or Vector3.new(24, 4, VERGE - 1)
		workspace.Terrain:FillBlock(CFrame.new(apron.X, GY - 2, apron.Z), apronSize, Enum.Material.Cobblestone)
		for _, e in { -1, 1 } do
			local a = at(mid + e * 12.4, HW + 0.6)
			local b = at(mid + e * 12.4, VERGE_OUT - 2.8)
			local cmid = (a + b) / 2 + Vector3.new(0, 0.2, 0)
			D({ Name = "ApronEdge", Size = Vector3.new(0.9, 0.4, (b - a).Magnitude), CFrame = CFrame.lookAt(cmid, cmid + facePath) * CFrame.Angles(0, jit(0.6), 0), Material = M.Granite, Color = vary(KERB_A), Parent = parent })
		end
		gateposts(parent, faceCF(mid, VERGE_OUT - 1.8), 13.6)
		plotSign(parent, faceCF(mid + 18.5, HW + 6.5), plot.id)
	elseif plot and rng:NextNumber() < 0.8 then
		-- A bench nook in the middle of the hedge line.
		table.insert(excl, { mid - 7, mid + 7 })
		bench(parent, faceCF(mid, FURN_D))
		bin(parent, faceCF(mid + 4.4, FURN_D - 0.6))
		flowerBed(parent, at(mid - 5, BED_BACK_D - 2), at(mid + 5, BED_BACK_D - 2))
	end

	-- Occasional barrow or mail cart standing on the verge.
	if rng:NextNumber() < 0.25 then
		local s = mid + (rng:NextNumber() < 0.5 and -1 or 1) * rr(50, 90)
		if free(s - 4, s + 4) then
			table.insert(excl, { s - 4, s + 4 })
			local cf = faceCF(s, HW + 8) * CFrame.Angles(0, rad(90) + jit(15), 0)
			if rng:NextNumber() < 0.5 then
				flowerBarrow(parent, cf)
			else
				mailCart(parent, cf)
			end
		end
	end

	-- Hedges and flower borders broken by gaps.
	local cursor = s0 + 21 + rr(0, 4)
	local stop = s1 - 21
	while cursor < stop do
		local isHedge = rng:NextNumber() < 0.62
		local len = isHedge and rr(16, 28) or rr(9, 15)
		local e = math.min(cursor + len, stop)
		-- clip at exclusions
		for _, z in excl do
			if cursor < z[1] and e > z[1] then
				e = z[1]
			end
		end
		local blocked = false
		for _, z in excl do
			if cursor >= z[1] and cursor < z[2] then
				cursor = z[2] + 1
				blocked = true
			end
		end
		if not blocked and e - cursor >= 4 then
			if isHedge then
				hedge(parent, at(cursor, HEDGE_D), at(e, HEDGE_D))
				if e - cursor > 10 and rng:NextNumber() < 0.22 then
					flowerBed(parent, at(cursor + 2, BED_FRONT_D), at(e - 2, BED_FRONT_D))
				end
			else
				flowerBed(parent, at(cursor, BED_BACK_D), at(e, BED_BACK_D))
			end
			cursor = e + rr(4, 9)
		elseif not blocked then
			cursor = e + 1
		end
	end

	-- Wildflower tufts scattered through the grass.
	for _ = 1, 4 do
		local s = rr(s0 + 4, s1 - 4)
		local d = rr(HW + 5, HW + 10)
		if free(s - 1, s + 1) then
			grassTuft(parent, at(s, d), rng:NextNumber() < 0.75)
		end
	end
end

-- Lamp-only strip on the outside of the ring path (between path and wall).
local function outerStrip(parent: Instance, seg: Seg, side: number, lampSlots: { number })
	for _, s in lampSlots do
		local p = world(seg, s, side * LAMP_D)
		lamp(parent, CFrame.lookAt(p, p - seg.across * side))
	end
end

-- Corner squares at crossroads: signposts, crates, pumps, barrows, planters.
local function crossroads(parent: Instance, lines: { number })
	local details = Build.model("Crossroads", parent)
	local kinds = { "crates", "pump", "planter", "barrow", "planter", "mailcart", "crates", "none" }
	local k = 0
	for _, lx in lines do
		for _, lz in lines do
			if onPath("Z", lx, lz) and onPath("X", lz, lx) then
				junction(details, Vector3.new(lx, GY, lz))
				Build.throttle()
				-- Valid corner quadrants (cells that are plots).
				local quads = {}
				for _, qx in { -1, 1 } do
					for _, qz in { -1, 1 } do
						local kind = cellAt(lx + qx * CELL / 2, lz + qz * CELL / 2)
						if kind == "plot" then
							table.insert(quads, Vector2.new(qx, qz))
						end
					end
				end
				-- Direction to the pavilion along the paths.
				local toC: Vector3
				if math.abs(lx) >= math.abs(lz) and lx ~= 0 then
					toC = Vector3.new(-math.sign(lx), 0, 0)
				else
					toC = Vector3.new(0, 0, -math.sign(lz))
				end
				local isPlazaEdge = (lx == 0 and math.abs(lz) == CELL) or (lz == 0 and math.abs(lx) == CELL)
				-- Signpost quadrant: the one nearest the centre.
				table.sort(quads, function(a, b)
					local da = math.abs(lx + a.X * 20) + math.abs(lz + a.Y * 20)
					local db = math.abs(lx + b.X * 20) + math.abs(lz + b.Y * 20)
					return da < db
				end)
				for qi, q in quads do
					local corner = Vector3.new(lx + q.X * 22.5, GY, lz + q.Y * 22.5)
					local cf = CFrame.lookAt(corner, Vector3.new(lx, GY, lz)) * CFrame.Angles(0, jit(20), 0)
					if qi == 1 and #quads > 0 then
						local p = Vector3.new(lx + q.X * 16, GY, lz + q.Y * 16)
						local arms = { { dir = toC, text = "Pavilion" } }
						if isPlazaEdge then
							-- the other way leads out to the nearest village gate
							table.insert(arms, { dir = -toC, text = "Village Gate" })
						end
						signpost(details, p, arms)
						grassTuft(details, p + Vector3.new(0.9, 0, 0.6), true)
					elseif qi == 2 and isPlazaEdge then
						-- Notice board facing the plaza, by the path edge.
						local p = Vector3.new(lx + q.X * 20, GY, lz + q.Y * 20)
						local inward = (lx == 0) and Vector3.new(0, 0, -math.sign(lz)) or Vector3.new(-math.sign(lx), 0, 0)
						-- sit it beside the path that leads into the plaza
						noticeBoard(details, CFrame.lookAt(p, p + inward))
					else
						k += 1
						local kind = kinds[(k - 1) % #kinds + 1]
						if rng:NextNumber() < 0.25 then
							kind = pick(kinds)
						end
						if kind == "crates" then
							crates(details, cf)
						elseif kind == "pump" then
							pump(details, cf)
						elseif kind == "planter" then
							planter(details, cf)
						elseif kind == "barrow" then
							flowerBarrow(details, cf)
						elseif kind == "mailcart" then
							mailCart(details, cf)
						end
						for _ = 1, 2 do
							grassTuft(details, corner + Vector3.new(rr(-6, 6), 0, rr(-6, 6)), true)
						end
					end
				end
			end
		end
	end
end

-------------------------------------------------------------------------------
-- 3. Perimeter wall and gates
-------------------------------------------------------------------------------

-- Dry-stone wall run from a to b (ground points), inner face towards `inward`.
local function wallRun(parent: Instance, a: Vector3, b: Vector3, inward: Vector3)
	local len = (b - a).Magnitude
	local dir = (b - a).Unit
	local n = math.max(1, math.ceil(len / 16))
	local bl = len / n
	local frame = CFrame.lookAt(a, b)
	for i = 1, n do
		local z = -(bl * (i - 0.5))
		P({
			Name = "WallBase",
			Size = Vector3.new(2.8, 1.8, bl + 0.05),
			CFrame = frame * CFrame.new(rr(-0.06, 0.06), 0.88, z) * CFrame.Angles(0, jit(0.4), 0),
			Material = M.Rock,
			Color = vary(FIELDSTONE, 0.09),
			noShadow = false,
			Parent = parent,
		})
		D({
			Name = "WallCope",
			Size = Vector3.new(2.9, 0.55, bl - 0.1),
			CFrame = frame * CFrame.new(rr(-0.05, 0.05), 3.3, z) * CFrame.Angles(jit(1), 0, jit(1.5)),
			Material = M.Slate,
			Color = vary(C3(120, 118, 110), 0.07),
			Parent = parent,
		})
		-- ivy, moss and flowers
		local roll = rng:NextNumber()
		if roll < 0.35 then
			local face = rng:NextNumber() < 0.6 and 1 or -1
			local ivyW = rr(3, 7)
			local ivyH = rr(1.4, 3.2)
			local ivyFrame = CFrame.lookAt(a + dir * (bl * (i - 0.5) + rr(-2, 2)), a + dir * (bl * i))
			local outward = inward * face
			local p = ivyFrame.Position + outward * 1.45 + Vector3.new(0, 3.5 - ivyH / 2, 0)
			D({ Name = "Ivy", Size = Vector3.new(0.3, ivyH, ivyW), CFrame = CFrame.lookAt(p, p + dir), Material = M.LeafyGrass, Color = vary(LEAF_DEEP, 0.08), Parent = parent })
			if rng:NextNumber() < 0.6 then
				DBall({ Name = "IvyBloom", Diameter = 0.6, CFrame = CFrame.new(p + outward * 0.2 + Vector3.new(0, rr(-0.5, 0.5), 0) + dir * rr(-1, 1)), Material = M.SmoothPlastic, Color = vary(pick(FLOWERS), 0.05), Parent = parent })
			end
		elseif roll < 0.6 then
			local p = a + dir * (bl * (i - 0.5) + rr(-4, 4)) + inward * 2.1
			grassTuft(parent, p, true)
		end
	end
end

local function wallPier(parent: Instance, pos: Vector3, size: number?, h: number?)
	local s = size or 3.8
	local hh = h or 4.6
	P({ Name = "Pier", Size = Vector3.new(s, hh, s), CFrame = CFrame.new(pos + Vector3.new(0, hh / 2, 0)) * CFrame.Angles(0, jit(1.5), 0), Material = M.Rock, Color = vary(FIELDSTONE), noShadow = false, Parent = parent })
	D({ Name = "PierCap", Size = Vector3.new(s + 0.5, 0.6, s + 0.5), CFrame = CFrame.new(pos + Vector3.new(0, hh + 0.3, 0)), Material = M.Slate, Color = vary(C3(120, 118, 110)), Parent = parent })
	DBall({ Name = "PierBall", Diameter = 1.5, CFrame = CFrame.new(pos + Vector3.new(0, hh + 1.2, 0)), Material = M.Limestone, Color = vary(CREAM, 0.05), Parent = parent })
end

-- Hanging lantern on a bracket from a gate post. `out` = direction of the bracket.
local function hangingLantern(parent: Instance, anchor: Vector3, out: Vector3)
	local iron = vary(IRON, 0.03)
	Build.beam(anchor, anchor + out * 1.6, { Name = "Bracket", Width = 0.2, Thickness = 0.25, Material = M.Metal, Color = iron, decor = true, Parent = parent })
	local hang = anchor + out * 1.4 - Vector3.new(0, 1.3, 0)
	D({ Name = "Chain", Size = Vector3.new(0.08, 0.5, 0.08), CFrame = CFrame.new(hang + Vector3.new(0, 1.05, 0)), Material = M.Metal, Color = iron, Parent = parent })
	D({ Name = "LanternCap", Size = Vector3.new(1.0, 0.3, 1.0), CFrame = CFrame.new(hang + Vector3.new(0, 0.7, 0)) * CFrame.Angles(0, rad(45), 0), Material = M.Metal, Color = iron, Parent = parent })
	D({ Name = "LanternGlass", Size = Vector3.new(0.8, 1.1, 0.8), CFrame = CFrame.new(hang), Material = M.Glass, Color = C3(255, 228, 186), Transparency = 0.55, Parent = parent })
	local f = D({ Name = "Filament", Size = Vector3.new(0.2, 0.55, 0.2), CFrame = CFrame.new(hang), Material = M.Neon, Color = C3(255, 204, 146), Parent = parent })
	Build.light(f, "Point", { Color = LAMP_LIGHT, Range = 18, Brightness = 1.2, Shadows = false })
	D({ Name = "LanternBase", Size = Vector3.new(0.9, 0.2, 0.9), CFrame = CFrame.new(hang - Vector3.new(0, 0.62, 0)), Material = M.Metal, Color = iron, Parent = parent })
end

-- Flower box at the foot of a gate post.
local function flowerBox(parent: Instance, cf: CFrame)
	D({ Name = "FlowerBox", Size = Vector3.new(3.6, 1.2, 1.4), CFrame = cf * CFrame.new(0, 0.6, 0), Material = M.WoodPlanks, Color = vary(OAK), Parent = parent })
	D({ Name = "BoxSoil", Size = Vector3.new(3.3, 0.2, 1.1), CFrame = cf * CFrame.new(0, 1.15, 0), Material = M.Ground, Color = vary(SOIL), Parent = parent })
	D({ Name = "BoxLeaves", Size = Vector3.new(3.2, 0.6, 1.0), CFrame = cf * CFrame.new(0, 1.45, 0), Material = M.LeafyGrass, Color = vary(LEAF_DEEP), Parent = parent })
	local col = pick(FLOWERS)
	for i = -1, 1 do
		DBall({ Name = "Bloom", Diameter = 0.9, CFrame = cf * CFrame.new(i * 1.05 + rr(-0.15, 0.15), 1.85, rr(-0.2, 0.2)), Material = M.SmoothPlastic, Color = vary(i == 0 and pick(FLOWERS) or col, 0.05), Parent = parent })
	end
end

-- Grand timber gate arch over a lane. cf: centred on the lane at the wall
-- line, LookVector pointing out of the village.
local function villageGate(parent: Instance, cf: CFrame, name: string)
	local m = Build.model("VillageGate" .. name, parent)
	local halfW = 12.5
	local postH = 16
	for _, x in { -halfW, halfW } do
		local base = cf * CFrame.new(x, 0, 0)
		P({ Name = "Plinth", Size = Vector3.new(3.2, 2.6, 3.2), CFrame = base * CFrame.new(0, 1.3, 0) * CFrame.Angles(0, jit(1), 0), Material = M.Rock, Color = vary(FIELDSTONE), Parent = m })
		D({ Name = "PlinthCap", Size = Vector3.new(3.5, 0.4, 3.5), CFrame = base * CFrame.new(0, 2.8, 0), Material = M.Slate, Color = vary(SLATE), Parent = m })
		P({ Name = "Post", Size = Vector3.new(1.7, postH, 1.7), CFrame = base * CFrame.new(0, 2.6 + postH / 2, 0) * CFrame.Angles(0, 0, jit(0.4)), Material = M.Wood, Color = vary(TIMBER), Parent = m })
		-- knee brace from post to lintel
		local sgn = -math.sign(x)
		Build.beam(
			(base * CFrame.new(sgn * 0.6, 2.6 + postH - 4.2, 0)).Position,
			(base * CFrame.new(sgn * 4.0, 2.6 + postH - 0.9, 0)).Position,
			{ Name = "Brace", Width = 0.8, Thickness = 0.8, Material = M.Wood, Color = vary(TIMBER), decor = true, Parent = m }
		)
		-- flower boxes in front of (inside) and behind (outside) each post
		flowerBox(m, base * CFrame.new(sgn * -2.9, 0, 0) * CFrame.Angles(0, rad(90), 0))
		hangingLantern(m, (base * CFrame.new(sgn * 0.85, 10.5, 0)).Position, cf.RightVector * sgn)
		grassTuft(m, (base * CFrame.new(-sgn * 2.6, 0, 2.4)).Position, true)
		grassTuft(m, (base * CFrame.new(-sgn * 2.3, 0, -2.6)).Position, true)
	end
	local topY = 2.6 + postH
	P({ Name = "Lintel", Size = Vector3.new(2 * halfW + 6, 1.4, 1.9), CFrame = cf * CFrame.new(0, topY + 0.7, 0), Material = M.Wood, Color = vary(TIMBER), Parent = m })
	D({ Name = "LowerBeam", Size = Vector3.new(2 * halfW - 1.6, 0.9, 1.3), CFrame = cf * CFrame.new(0, topY - 1.4, 0), Material = M.Wood, Color = vary(OAK), Parent = m })
	-- gable roof with shingles
	for _, sgn in { -1, 1 } do
		DWedge({
			Name = "Roof",
			Size = Vector3.new(2 * halfW + 8, 2.2, 2.4),
			CFrame = cf * CFrame.new(0, topY + 2.5, sgn * 1.2) * CFrame.Angles(0, sgn > 0 and math.pi or 0, 0),
			Material = M.RoofShingles,
			Color = vary(SHINGLE),
			Parent = m,
		})
		D({ Name = "Fascia", Size = Vector3.new(2 * halfW + 8.2, 0.35, 0.25), CFrame = cf * CFrame.new(0, topY + 1.45, sgn * 2.45), Material = M.Wood, Color = vary(CREAM, 0.04), Parent = m })
	end
	D({ Name = "Ridge", Size = Vector3.new(2 * halfW + 8.4, 0.4, 0.6), CFrame = cf * CFrame.new(0, topY + 3.65, 0), Material = M.Wood, Color = vary(TIMBER), Parent = m })
	-- hanging carved sign
	for _, x in { -4.5, 4.5 } do
		D({ Name = "Chain", Size = Vector3.new(0.12, 1.4, 0.12), CFrame = cf * CFrame.new(x, topY - 2.55, 0), Material = M.Metal, Color = vary(IRON), Parent = m })
	end
	local sign = D({ Name = "GateSign", Size = Vector3.new(12, 2.8, 0.4), CFrame = cf * CFrame.new(0, topY - 4.6, 0), Material = M.Wood, Color = vary(SIGN_WOOD, 0.04), Parent = m })
	D({ Name = "SignFrame", Size = Vector3.new(12.6, 3.3, 0.3), CFrame = cf * CFrame.new(0, topY - 4.6, 0), Material = M.Wood, Color = vary(OAK), Parent = m })
	addText(sign, Enum.NormalId.Front, "Farmerville", { ppu = 50, maxDistance = 400, color = C3(232, 204, 140) })
	addText(sign, Enum.NormalId.Back, "Farmerville", { ppu = 50, maxDistance = 400, color = C3(232, 204, 140) })
	return m
end

local function perimeter(parent: Instance)
	local wall = Build.model("PerimeterWall", parent)
	local W = WALL_D
	-- sides: { start, end, inward }
	local sides = {
		{ Vector3.new(-W, GY, -W), Vector3.new(W, GY, -W), Vector3.new(0, 0, 1) }, -- north
		{ Vector3.new(W, GY, -W), Vector3.new(W, GY, W), Vector3.new(-1, 0, 0) }, -- east
		{ Vector3.new(W, GY, W), Vector3.new(-W, GY, W), Vector3.new(0, 0, -1) }, -- south
		{ Vector3.new(-W, GY, W), Vector3.new(-W, GY, -W), Vector3.new(1, 0, 0) }, -- west
	}
	for _, sd in sides do
		local a, b, inward = sd[1], sd[2], sd[3]
		local dir = (b - a).Unit
		local mid = (a + b) / 2
		local pierInset = 2.2
		wallRun(wall, a + dir * pierInset, mid - dir * (GATE_GAP + 2.6), inward)
		wallRun(wall, mid + dir * (GATE_GAP + 2.6), b - dir * pierInset, inward)
		wallPier(wall, a)
		wallPier(wall, mid - dir * (GATE_GAP + 1.0), 3.2, 4.0)
		wallPier(wall, mid + dir * (GATE_GAP + 1.0), 3.2, 4.0)
	end
	-- gates
	local gates = Build.model("Gates", parent)
	villageGate(gates, CFrame.lookAt(Vector3.new(0, GY, -W), Vector3.new(0, GY, -W - 10)), "North")
	villageGate(gates, CFrame.lookAt(Vector3.new(0, GY, W), Vector3.new(0, GY, W + 10)), "South")
	villageGate(gates, CFrame.lookAt(Vector3.new(W, GY, 0), Vector3.new(W + 10, GY, 0)), "East")
	villageGate(gates, CFrame.lookAt(Vector3.new(-W, GY, 0), Vector3.new(-W - 10, GY, 0)), "West")
end

-------------------------------------------------------------------------------
-- 4. Country lanes
-------------------------------------------------------------------------------

local function railFence(parent: Instance, a: Vector3, b: Vector3)
	local len = (b - a).Magnitude
	local dir = (b - a).Unit
	local n = math.max(1, math.ceil(len / 10))
	local bay = len / n
	local posts = {}
	for i = 0, n do
		local p = a + dir * (bay * i)
		p = Vector3.new(p.X, groundY(p.X, p.Z), p.Z)
		posts[i] = p
		P({ Name = "FencePost", Size = Vector3.new(0.7, 4.2, 0.7), CFrame = CFrame.new(p + Vector3.new(0, 1.9, 0)) * CFrame.Angles(jit(2.5), jit(20), jit(2.5)), Material = M.Wood, Color = vary(C3(118, 94, 70), 0.09), noShadow = true, Parent = parent })
	end
	for i = 1, n do
		for _, y in { 1.6, 3.2 } do
			local pa = posts[i - 1] + Vector3.new(0, y + rr(-0.12, 0.12), 0)
			local pb = posts[i] + Vector3.new(0, y + rr(-0.12, 0.12), 0)
			local rail = Build.cylinderBetween(pa, pb, 0.42, { Name = "Rail", Material = M.Wood, Color = vary(C3(150, 124, 96), 0.09), Parent = parent })
			Build.decor(rail)
			Build.throttle()
		end
	end
end

local function hedgerow(parent: Instance, a: Vector3, b: Vector3)
	local len = (b - a).Magnitude
	local dir = (b - a).Unit
	local n = math.max(1, math.ceil(len / 11))
	local pl = len / n
	for i = 1, n do
		local mid = a + dir * (pl * (i - 0.5))
		local gy = groundY(mid.X, mid.Z)
		local h = rr(3.2, 4.4)
		local cf = CFrame.lookAt(Vector3.new(mid.X, gy, mid.Z), Vector3.new(mid.X, gy, mid.Z) + dir) * CFrame.Angles(0, jit(3), 0)
		P({ Name = "Hedgerow", Size = Vector3.new(3.4, h, pl + 0.6), CFrame = cf * CFrame.new(rr(-0.3, 0.3), h / 2 - 0.2, 0), Material = M.LeafyGrass, Color = vary(LEAF_DEEP, 0.1), Parent = parent })
		DBall({ Name = "HedgerowCrown", Diameter = rr(3.2, 4.2), CFrame = cf * CFrame.new(rr(-0.4, 0.4), h - 0.2, rr(-pl / 3, pl / 3)), Material = M.LeafyGrass, Color = vary(LEAF_LIGHT, 0.1), Parent = parent })
		if rng:NextNumber() < 0.5 then
			DBall({ Name = "Blossom", Diameter = 0.7, CFrame = cf * CFrame.new(rr(-1.6, 1.6), h * rr(0.5, 0.9), rr(-pl / 2, pl / 2)), Material = M.SmoothPlastic, Color = vary(pick({ C3(236, 230, 214), C3(222, 150, 170) }), 0.05), Parent = parent })
		end
	end
end

local function milestone(parent: Instance, cf: CFrame, text: string)
	local m = Build.model("Milestone", parent)
	local body = P({ Name = "Stone", Size = Vector3.new(1.8, 2.4, 0.9), CFrame = cf * CFrame.new(0, 1.1, 0) * CFrame.Angles(0, 0, jit(2)), Material = M.Limestone, Color = vary(C3(176, 170, 152)), noShadow = true, Parent = m })
	DCyl({ Name = "Top", Diameter = 1.8, Height = 0.9, CFrame = body.CFrame * CFrame.new(0, 1.2, 0) * CFrame.Angles(rad(90), 0, 0), Material = M.Limestone, Color = body.Color, Parent = m })
	addText(body, Enum.NormalId.Front, text, { color = C3(70, 60, 50), stroke = C3(220, 212, 190), strokeT = 0.7, ppu = 80, maxDistance = 60 })
	D({ Name = "Moss", Size = Vector3.new(1.9, 0.35, 1.0), CFrame = cf * CFrame.new(0, 0.12, 0), Material = M.Grass, Color = vary(C3(86, 110, 52)), Parent = m })
	grassTuft(m, (cf * CFrame.new(0.9, 0, 0.4)).Position, true)
	grassTuft(m, (cf * CFrame.new(-1.0, 0, 0.2)).Position, false)
	return m
end

local function lanes(parent: Instance)
	local terrain = workspace.Terrain
	local defs = {
		{ dir = Vector3.new(0, 0, -1), name = "North" },
		{ dir = Vector3.new(0, 0, 1), name = "South" },
		{ dir = Vector3.new(1, 0, 0), name = "East" },
		{ dir = Vector3.new(-1, 0, 0), name = "West" },
	}
	local startD = H + HW -- 653, outer edge of the ring path
	local endD = H + LANE_LEN -- 900
	for li, def in defs do
		local m = Build.model("Lane" .. def.name, parent)
		local u: Vector3 = def.dir
		local r = Vector3.new(-u.Z, 0, u.X) -- lateral
		local function lp(dist: number, lat: number): Vector3
			local p = u * dist + r * lat
			return Vector3.new(p.X, groundY(p.X, p.Z), p.Z)
		end

		-- Terrain: the flat stretch inside the village square is painted;
		-- out in the meadow the existing grass is swapped for dirt so the
		-- lane follows whatever the ground does.
		local flatMid = u * ((startD + 680) / 2)
		local flatSize = Vector3.new(math.abs(u.X) * (680 - startD) + math.abs(r.X) * LANE_W, 4, math.abs(u.Z) * (680 - startD) + math.abs(r.Z) * LANE_W)
		terrain:FillBlock(CFrame.new(flatMid.X, GY - 2, flatMid.Z), flatSize, Enum.Material.Ground)
		pcall(function()
			local c0 = u * 680 + r * (-LANE_W / 2)
			local c1 = u * endD + r * (LANE_W / 2)
			local lo = Vector3.new(math.min(c0.X, c1.X), GY - 60, math.min(c0.Z, c1.Z))
			local hi = Vector3.new(math.max(c0.X, c1.X), GY + 140, math.max(c0.Z, c1.Z))
			local region = Region3.new(lo, hi):ExpandToGrid(4)
			terrain:ReplaceMaterial(region, 4, Enum.Material.Grass, Enum.Material.Ground)
			terrain:ReplaceMaterial(region, 4, Enum.Material.LeafyGrass, Enum.Material.Ground)
			-- ragged edges and a fading end: scattered dirt patches
			for _ = 1, 14 do
				local dist = rr(680, endD + 12)
				local lat = (rng:NextNumber() < 0.5 and -1 or 1) * rr(LANE_W / 2, LANE_W / 2 + 6)
				local c = u * dist + r * lat
				local pr = Region3.new(Vector3.new(c.X - 4, GY - 60, c.Z - 4), Vector3.new(c.X + 4, GY + 140, c.Z + 4)):ExpandToGrid(4)
				terrain:ReplaceMaterial(pr, 4, Enum.Material.Grass, Enum.Material.Ground)
			end
		end)

		-- Ruts (mud) and the grass strip down the middle, laid in pitched pieces.
		local PIECE = 22
		local dist = startD + 0.5
		while dist < endD - 2 do
			local d1 = math.min(dist + PIECE, endD - 2)
			for _, spec in { { -4.3, 2.4, M.Mud, MUD }, { 4.3, 2.4, M.Mud, MUD }, { 0, 2.2, M.LeafyGrass, MEADOW } } do
				local lat = spec[1] + rr(-0.15, 0.15)
				local a, b = lp(dist, lat), lp(d1, lat)
				local mid = (a + b) / 2 + Vector3.new(0, 0.05, 0)
				D({
					Name = spec[3] == M.Mud and "Rut" or "CentreGrass",
					Size = Vector3.new(spec[2], 0.12, (b - a).Magnitude + 0.4),
					CFrame = CFrame.lookAt(mid, mid + (b - a).Unit),
					Material = spec[3],
					Color = vary(spec[4], 0.08),
					Parent = m,
				})
			end
			dist = d1 + rr(0.3, 1.6)
		end
		for _ = 1, 2 do
			local p = lp(rr(700, 880), (rng:NextNumber() < 0.5 and -1 or 1) * 4.3)
			DCyl({ Name = "Puddle", Diameter = rr(2.4, 3.6), Height = 0.05, CFrame = CFrame.new(p + Vector3.new(0, 0.13, 0)), Material = M.Glass, Color = WATER, Transparency = 0.35, Reflectance = 0.3, Parent = m })
		end

		-- Fences and hedgerows on some stretches.
		local fenceSide = (li % 2 == 0) and 1 or -1
		railFence(m, lp(688, 11.5), lp(770, 11.5))
		railFence(m, lp(688, -11.5), lp(770, -11.5))
		hedgerow(m, lp(800, fenceSide * 12.5), lp(884, fenceSide * 12.5))

		-- Milestone and lane-end signpost.
		local ms = lp(785, -fenceSide * 10.6)
		milestone(m, CFrame.lookAt(ms, ms + r * fenceSide), "FARMERVILLE\n1/4 mile")
		local sp = lp(895, fenceSide * 10.5)
		signpost(m, sp, {
			{ dir = -u, text = "Farmerville" },
			{ dir = u, text = "Whispering Woods" },
		})
		-- wildflowers along the lane edges
		for _ = 1, 10 do
			local lat = (rng:NextNumber() < 0.5 and -1 or 1) * rr(9.5, 13)
			grassTuft(m, lp(rr(672, endD), lat), rng:NextNumber() < 0.7)
		end
	end
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------

function Village.build(parent: Instance)
	rng = Random.new(20261220)
	plotByCell = {}
	for _, p in WorldLayout.PLOTS do
		plotByCell[cellKey(p.center.X, p.center.Z)] = p
	end

	local village = Build.model("Village", parent)
	local pathsModel = Build.model("PathDetail", village)
	local vergeModel = Build.model("Verges", village)
	local perimeterModel = Build.model("Perimeter", village)
	local lanesModel = Build.model("Lanes", village)

	-- 1. paths
	paintPaths()
	local segs = segments()
	for i, seg in segs do
		pathDetail(pathsModel, seg, i)
	end

	-- grid line coordinates for crossroads
	local lines = {}
	for i = 0, WorldLayout.GRID_COUNT do
		table.insert(lines, -H + i * CELL)
	end

	-- 2. verges (lamps alternate sides along each span)
	for i, seg in segs do
		local s0 = seg.a0 + HW
		local mid = (seg.a0 + seg.a1) / 2
		local sideInfo = {}
		for _, side in { -1, 1 } do
			local cx = seg.L + side * CELL / 2
			local cz = (seg.a0 + seg.a1) / 2
			local kind, plot
			if seg.axis == "Z" then
				kind, plot = cellAt(cx, cz)
			else
				kind, plot = cellAt(cz, cx)
			end
			sideInfo[side] = { kind = kind, plot = plot, lamps = {} }
		end
		-- lamp slots every 60 studs, alternating sides; the middle one shifts
		-- off the plot entrance
		for k = 0, 4 do
			local s = s0 + 27 + 60 * k
			if math.abs(s - mid) < 14 then
				s = mid - 20
			end
			local side = ((k + i) % 2 == 0) and 1 or -1
			if sideInfo[side].kind == "plaza" then
				side = -side
			end
			if sideInfo[side].kind ~= "plaza" then
				table.insert(sideInfo[side].lamps, s)
			end
		end
		for _, side in { -1, 1 } do
			local info = sideInfo[side]
			if info.kind == "plot" then
				vergeStrip(vergeModel, seg, side, info.plot, info.lamps)
			elseif info.kind == "outside" then
				outerStrip(vergeModel, seg, side, info.lamps)
			end
		end
	end
	crossroads(vergeModel, lines)

	-- 3. perimeter wall and gates
	perimeter(perimeterModel)

	-- 4. country lanes
	lanes(lanesModel)

	return village
end

return Village
