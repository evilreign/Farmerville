-- PlotService: the 12 farm plots, their visuals, ownership and every build
-- action (place, fence, move, store, upgrades, enclosure queries).
-- Contract: docs/NETWORK_API.md ("Plots in the workspace" and Actions).
--
-- Plot-local space: plot.cframe from WorldLayout (centre of the claim on the
-- ground, LookVector = out of the plot's front towards its path). Local -Z is
-- the front, +Z the back. Items are saved in this space:
--   { uid, id, x, y, z, yaw, len? }   barn: { x, z, yaw }
-- The core logic works on a data table + a player key, so it can be tested
-- with plain tables standing in for Player objects.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Config = Shared.Config
local Build = require(Shared.Util.Build)
local Catalog = require(Config.Catalog)
local Progression = require(Config.Progression)
local WorldLayout = require(Config.WorldLayout)
local Models = require(Shared.Models)
local FenceGraph = require(Shared.FenceGraph)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local PlotService = {}

PlotService.TOLERANCE = 0.25
PlotService.SNAP_DIST = 0.75
PlotService.FENCE_DEPTH = 1.2
PlotService.BARN_BACK_GAP = 6
local CLAIM = WorldLayout.PLOT_MAX_SIZE
local CLAIM_HALF = CLAIM / 2
local SECTION = Catalog.FENCE_SECTION_LENGTH

-- Palette (docs/ART_STYLE.md)
local OAK = Color3.fromRGB(139, 104, 72)
local TIMBER = Color3.fromRGB(86, 62, 44)
local STONE = Color3.fromRGB(150, 144, 132)
local SLATE = Color3.fromRGB(74, 80, 88)
local IRON = Color3.fromRGB(46, 46, 50)
local BRASS = Color3.fromRGB(212, 168, 78)
local CREAM = Color3.fromRGB(236, 226, 204)
local LAMP = Color3.fromRGB(255, 196, 128)
local MEADOW = Color3.fromRGB(104, 140, 60)
local LEAF = Color3.fromRGB(62, 102, 46)
local SOIL = Color3.fromRGB(92, 72, 52)
local FLAG = Color3.fromRGB(206, 92, 52)

type PlotState = {
	info: any,
	model: Model,
	land: Folder,
	locked: Folder,
	items: Folder,
	sign: Model?,
	barn: Model?,
	owner: any?,
	data: any?,
	records: { [string]: any },
	models: { [string]: Model },
	visualTier: number,
}

local plots: { PlotState } = {}
local plotOf: { [any]: PlotState } = {}
local plotsFolder: Folder? = nil

-------------------------------------------------------------------------------
-- Math helpers
-------------------------------------------------------------------------------
local function normYaw(yaw: number): number
	yaw = yaw % (2 * math.pi)
	if yaw > math.pi then
		yaw -= 2 * math.pi
	end
	return yaw
end

-- Rotation around Y of a CFrame (only the yaw of client CFrames is kept).
local function yawOf(cf: CFrame): number
	local look = cf.LookVector
	if math.abs(look.Y) < 0.99 then
		return math.atan2(-look.X, -look.Z)
	end
	local right = cf.RightVector
	return math.atan2(-right.Z, right.X)
end
PlotService.yawOf = yawOf

local function localCFrame(x: number, y: number, z: number, yaw: number): CFrame
	return CFrame.new(x, y, z) * CFrame.Angles(0, yaw, 0)
end

local function landHalf(tier: number): number
	return Progression.LAND_TIERS[tier].size / 2
end

-- Does a rectangle of size sx (along its local X) by sz, centred at x, z and
-- turned by yaw, lie inside the land square of half size `half`?
local function footprintInside(half: number, x: number, z: number, yaw: number, sx: number, sz: number): boolean
	local c, s = math.abs(math.cos(yaw)), math.abs(math.sin(yaw))
	local ex = c * sx / 2 + s * sz / 2
	local ez = s * sx / 2 + c * sz / 2
	local lim = half + PlotService.TOLERANCE
	return math.abs(x) + ex <= lim and math.abs(z) + ez <= lim
end
PlotService.footprintInside = footprintInside

local function itemFootprint(rec: any): (number, number)
	local item = Catalog.get(rec.id)
	if item.category == "Fence" then
		return rec.len or SECTION, PlotService.FENCE_DEPTH
	end
	return item.size.X, item.size.Z
end

local function recordValid(rec: any, half: number): boolean
	if rec.y < -1 or rec.y > Progression.MAX_BUILD_HEIGHT then
		return false
	end
	local sx, sz = itemFootprint(rec)
	return footprintInside(half, rec.x, rec.z, rec.yaw, sx, sz)
end

local function barnTierInfo(data: any)
	return Progression.BARN_TIERS[data.barnTier]
end

local function barnFits(barn: any, tierInfo: any, half: number): boolean
	local fp = Progression.barnFootprint(tierInfo)
	return footprintInside(half, barn.x, barn.z, barn.yaw, fp.X, fp.Y)
end

-- Default barn spot: centred left-right, back edge 6 studs from the land's back.
function PlotService.defaultBarn(data: any)
	local tierInfo = barnTierInfo(data)
	local half = landHalf(data.landTier)
	local fp = Progression.barnFootprint(tierInfo)
	return { x = 0, z = half - PlotService.BARN_BACK_GAP - fp.Y / 2, yaw = 0 }
end

-- Is a plot-local point inside the barn's footprint box (any height)?
local function insideBarn(barn: any, tierInfo: any, x: number, z: number): boolean
	local fp = Progression.barnFootprint(tierInfo)
	local dx, dz = x - barn.x, z - barn.z
	local c, s = math.cos(barn.yaw), math.sin(barn.yaw)
	local lx = dx * c - dz * s
	local lz = dx * s + dz * c
	return math.abs(lx) <= fp.X / 2 + 1e-6 and math.abs(lz) <= fp.Y / 2 + 1e-6
end

-- Fence section ends in plot-local XZ (Vector2 x, z).
local function fenceEnds(rec: any): (Vector2, Vector2)
	local half = (rec.len or SECTION) / 2
	local dx, dz = math.cos(rec.yaw) * half, -math.sin(rec.yaw) * half
	return Vector2.new(rec.x - dx, rec.z - dz), Vector2.new(rec.x + dx, rec.z + dz)
end
PlotService.fenceEnds = fenceEnds

local function newUid(state: PlotState): string
	for _ = 1, 20 do
		local uid = string.sub(string.gsub(HttpService:GenerateGUID(false), "-", ""), 1, 10)
		if not state.records[uid] and uid ~= "barn" then
			return uid
		end
	end
	return tostring(os.clock()) .. tostring(math.random(1, 1e9))
end

-------------------------------------------------------------------------------
-- Visuals
-------------------------------------------------------------------------------
local function worldCF(state: PlotState, x: number, y: number, z: number, yaw: number?): CFrame
	return state.info.cframe * localCFrame(x, y, z, yaw or 0)
end

local function paintTerrain(state: PlotState, tier: number)
	local terrain = Workspace.Terrain
	local center = state.info.center
	local size = Progression.LAND_TIERS[tier].size
	local half = size / 2
	-- Locked remainder: grass with scattered bare ground.
	terrain:FillBlock(CFrame.new(center.X, -2, center.Z), Vector3.new(CLAIM, 4, CLAIM), Enum.Material.Grass)
	local rng = Random.new(state.info.id * 977 + 3)
	local placed = 0
	for _ = 1, 120 do
		if placed >= 26 then
			break
		end
		local x = rng:NextNumber(-CLAIM_HALF + 8, CLAIM_HALF - 8)
		local z = rng:NextNumber(-CLAIM_HALF + 8, CLAIM_HALF - 8)
		local r = rng:NextNumber(3, 7)
		if math.abs(x) > half + r + 2 or math.abs(z) > half + r + 2 then
			placed += 1
			local p = state.info.cframe:PointToWorldSpace(Vector3.new(x, 0, z))
			terrain:FillCylinder(CFrame.new(p.X, -2, p.Z), 4, r, Enum.Material.Ground)
		end
	end
	-- Unlocked land: lush leafy grass, top surface at Y = 0.
	terrain:FillBlock(CFrame.new(center.X, -2, center.Z), Vector3.new(size, 4, size), Enum.Material.LeafyGrass)
end

-- A small iron lantern with a glowing filament, base centred at `base`.
local function lantern(parent: Instance, base: CFrame, rng: Random, range: number)
	local glassColor = Color3.fromRGB(255, 232, 190)
	Build.part({ Name = "LanternBase", Size = Vector3.new(0.9, 0.14, 0.9), CFrame = base * CFrame.new(0, 0.07, 0), Material = Enum.Material.Metal, Color = IRON, decor = true, Parent = parent })
	Build.part({
		Name = "LanternGlass",
		Size = Vector3.new(0.62, 0.9, 0.62),
		CFrame = base * CFrame.new(0, 0.59, 0),
		Material = Enum.Material.Glass,
		Color = glassColor,
		Transparency = 0.45,
		decor = true,
		Parent = parent,
	})
	for _, c in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
		Build.part({
			Name = "LanternBar",
			Size = Vector3.new(0.1, 1.0, 0.1),
			CFrame = base * CFrame.new(c[1] * 0.36, 0.6, c[2] * 0.36),
			Material = Enum.Material.Metal,
			Color = IRON,
			decor = true,
			Parent = parent,
		})
	end
	Build.part({ Name = "LanternRoof", Size = Vector3.new(1.0, 0.14, 1.0), CFrame = base * CFrame.new(0, 1.15, 0) * CFrame.Angles(0, math.rad(45), 0), Material = Enum.Material.Metal, Color = IRON, decor = true, Parent = parent })
	Build.part({ Name = "LanternCap", Size = Vector3.new(0.42, 0.3, 0.42), CFrame = base * CFrame.new(0, 1.36, 0), Material = Enum.Material.CorrodedMetal, Color = Build.vary(IRON, rng, 0, 0.05, 0.05), decor = true, Parent = parent })
	local flame = Build.part({
		Name = "Flame",
		Size = Vector3.new(0.16, 0.32, 0.16),
		CFrame = base * CFrame.new(0, 0.5, 0),
		Material = Enum.Material.Neon,
		Color = LAMP,
		decor = true,
		Parent = parent,
	})
	Build.light(flame, "Point", { Range = range, Brightness = 1.1, Color = LAMP, Shadows = false })
end

-- A tuft of grass blades (2 to 3 thin wedges) at a world CFrame on the ground.
local function tuft(parent: Instance, at: CFrame, rng: Random, scale: number)
	local blades = rng:NextInteger(2, 3)
	for i = 1, blades do
		local h = rng:NextNumber(0.7, 1.3) * scale
		Build.wedge({
			Name = "Tuft",
			Size = Vector3.new(0.06, h, rng:NextNumber(0.4, 0.7) * scale),
			CFrame = at * CFrame.Angles(0, (i / blades) * math.pi * 2 + rng:NextNumber(-0.4, 0.4), 0) * CFrame.new(0, h / 2 - 0.05, 0.12) * CFrame.Angles(math.rad(rng:NextNumber(-8, 8)), 0, 0),
			Material = Enum.Material.Grass,
			Color = Build.vary(if rng:NextNumber() < 0.5 then MEADOW else LEAF, rng, 0.02, 0.08, 0.1),
			decor = true,
			Parent = parent,
		})
	end
end

local function cornerPost(parent: Instance, state: PlotState, x: number, z: number, rng: Random)
	local base = worldCF(state, x, 0, z, math.rad(rng:NextNumber(-3, 3)))
	Build.part({
		Name = "PostFooting",
		Size = Vector3.new(2.4, 0.7, 2.4),
		CFrame = base * CFrame.new(0, 0.1, 0) * CFrame.Angles(math.rad(rng:NextNumber(-1.5, 1.5)), math.rad(rng:NextNumber(-6, 6)), 0),
		Material = Enum.Material.Cobblestone,
		Color = Build.vary(STONE, rng, 0.01, 0.04, 0.07),
		Parent = parent,
	})
	Build.part({
		Name = "Post",
		Size = Vector3.new(1.5, 3.2, 1.5),
		CFrame = base * CFrame.new(0, 0.45 + 1.6, 0),
		Material = Enum.Material.Limestone,
		Color = Build.vary(Color3.fromRGB(178, 170, 154), rng, 0.01, 0.04, 0.06),
		Parent = parent,
	})
	Build.part({
		Name = "PostCap",
		Size = Vector3.new(1.95, 0.35, 1.95),
		CFrame = base * CFrame.new(0, 3.65 + 0.175, 0),
		Material = Enum.Material.Slate,
		Color = Build.vary(SLATE, rng, 0.01, 0.04, 0.06),
		Parent = parent,
	})
	Build.part({
		Name = "Moss",
		Size = Vector3.new(1.3, 0.12, 0.7),
		CFrame = base * CFrame.new(0.4, 0.5, 0.75) * CFrame.Angles(0, math.rad(rng:NextNumber(-20, 20)), 0),
		Material = Enum.Material.Grass,
		Color = Build.vary(Color3.fromRGB(84, 112, 52), rng),
		decor = true,
		Parent = parent,
	})
	tuft(parent, base * CFrame.new(-1.3, 0, -1.1), rng, 1)
	lantern(parent, base * CFrame.new(0, 4.0, 0), rng, 12)
end

-- The unlocked land: invisible build pad, timber edging and corner posts.
local function buildLand(state: PlotState, tier: number)
	state.land:ClearAllChildren()
	local size = Progression.LAND_TIERS[tier].size
	local half = size / 2
	local rng = Random.new(state.info.id * 131 + tier)

	local pad = Build.part({
		Name = "Pad",
		Size = Vector3.new(size, 1, size),
		CFrame = worldCF(state, 0, -0.5, 0),
		Transparency = 1,
		CanCollide = false,
		CanQuery = true,
		CastShadow = false,
		Material = Enum.Material.Grass,
	})
	pad:SetAttribute("BuildSurface", true)
	pad.Parent = state.land

	-- Timber edging: low beams sunk flush with the ground, sun-bleached caps.
	local edging = Build.folder("Edging", state.land)
	local pieceLen = 16
	local count = math.max(1, math.floor(size / pieceLen + 0.5))
	pieceLen = size / count
	for side = 0, 3 do
		local yaw = side * math.pi / 2
		local sideCF = state.info.cframe * CFrame.Angles(0, yaw, 0)
		for i = 1, count do
			local along = -half + (i - 0.5) * pieceLen
			local cf = sideCF * CFrame.new(along, 0, -half - 0.5)
			Build.part({
				Name = "Beam",
				Size = Vector3.new(pieceLen - 0.08, 0.55, 1.0),
				CFrame = cf * CFrame.new(0, -0.1, 0) * CFrame.Angles(0, math.rad(rng:NextNumber(-0.25, 0.25)), 0),
				Material = Enum.Material.Wood,
				Color = Build.vary(TIMBER, rng, 0.01, 0.05, 0.08),
				decor = true,
				Parent = edging,
			})
			Build.part({
				Name = "BeamCap",
				Size = Vector3.new(pieceLen - 0.3, 0.08, 0.62),
				CFrame = cf * CFrame.new(0, 0.2, 0),
				Material = Enum.Material.WoodPlanks,
				Color = Build.vary(Color3.fromRGB(168, 134, 98), rng, 0.01, 0.05, 0.07),
				decor = true,
				Parent = edging,
			})
		end
	end

	local posts = Build.folder("CornerPosts", state.land)
	for _, c in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
		cornerPost(posts, state, c[1] * (half + 0.6), c[2] * (half + 0.6), rng)
	end
end

local function surveyStake(parent: Instance, state: PlotState, x: number, z: number, rng: Random, tall: number)
	local base = worldCF(state, x, 0, z, rng:NextNumber(0, math.pi * 2))
	local tilt = CFrame.Angles(math.rad(rng:NextNumber(-4, 4)), 0, math.rad(rng:NextNumber(-4, 4)))
	Build.part({ Name = "Mound", Size = Vector3.new(1.0, 0.2, 1.0), CFrame = base * CFrame.new(0, 0.02, 0) * CFrame.Angles(0, 0.6, 0), Material = Enum.Material.Ground, Color = Build.vary(SOIL, rng), decor = true, Parent = parent })
	Build.part({
		Name = "Stake",
		Size = Vector3.new(0.32, tall, 0.32),
		CFrame = base * tilt * CFrame.new(0, tall / 2 - 0.2, 0),
		Material = Enum.Material.Wood,
		Color = Build.vary(Color3.fromRGB(176, 140, 100), rng),
		Parent = parent,
	})
	Build.part({ Name = "PaintMark", Size = Vector3.new(0.34, 0.3, 0.34), CFrame = base * tilt * CFrame.new(0, tall - 0.35, 0), Material = Enum.Material.SmoothPlastic, Color = FLAG, decor = true, Parent = parent })
	Build.part({
		Name = "Flag",
		Size = Vector3.new(0.04, 0.6, 1.0),
		CFrame = base * tilt * CFrame.new(0, tall - 0.75, 0.52) * CFrame.Angles(math.rad(rng:NextNumber(-6, 6)), 0, 0),
		Material = Enum.Material.Fabric,
		Color = Build.vary(FLAG, rng, 0.01, 0.06, 0.06),
		decor = true,
		Parent = parent,
	})
	Build.part({
		Name = "Ribbon",
		Size = Vector3.new(0.03, 0.12, 0.7),
		CFrame = base * tilt * CFrame.new(0, tall - 1.3, 0.3) * CFrame.Angles(math.rad(-25), 0, 0),
		Material = Enum.Material.Fabric,
		Color = CREAM,
		decor = true,
		Parent = parent,
	})
end

-- Survey stakes, string line around the full claim (built once per plot).
local function buildClaimMarkers(state: PlotState)
	local markers = Build.folder("ClaimMarkers", state.locked)
	local rng = Random.new(state.info.id * 53 + 11)
	local e = CLAIM_HALF - 1.5
	local pts = { { -e, -e }, { e, -e }, { e, e }, { -e, e } }
	for i, p in pts do
		surveyStake(markers, state, p[1], p[2], rng, 3.4)
		local q = pts[i % 4 + 1]
		-- a smaller stake halfway along each edge
		surveyStake(markers, state, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2, rng, 2.4)
		-- survey string, sagging very slightly between stakes
		local a = state.info.cframe:PointToWorldSpace(Vector3.new(p[1], 1.9, p[2]))
		local b = state.info.cframe:PointToWorldSpace(Vector3.new(q[1], 1.9, q[2]))
		Build.beam(a, b, { Name = "SurveyString", Width = 0.05, Thickness = 0.05, Material = Enum.Material.Fabric, Color = Color3.fromRGB(226, 214, 184), decor = true, Parent = markers })
	end
end

-- Stones and grass tufts in the still-locked ring (rebuilt on land upgrades).
local function buildLockedScatter(state: PlotState, tier: number)
	local old = state.locked:FindFirstChild("Scatter")
	if old then
		old:Destroy()
	end
	local folder = Build.folder("Scatter", state.locked)
	local half = landHalf(tier)
	if half >= CLAIM_HALF - 6 then
		return
	end
	local rng = Random.new(state.info.id * 7 + 5)
	local placed = 0
	for _ = 1, 200 do
		if placed >= 22 then
			break
		end
		local x = rng:NextNumber(-CLAIM_HALF + 4, CLAIM_HALF - 4)
		local z = rng:NextNumber(-CLAIM_HALF + 4, CLAIM_HALF - 4)
		if math.abs(x) > half + 4 or math.abs(z) > half + 4 then
			placed += 1
			local at = worldCF(state, x, 0, z, rng:NextNumber(0, math.pi * 2))
			if rng:NextNumber() < 0.45 then
				local s = rng:NextNumber(0.8, 1.8)
				Build.part({
					Name = "Stone",
					Size = Vector3.new(s * 1.3, s * 0.7, s),
					CFrame = at * CFrame.new(0, s * 0.12, 0) * CFrame.Angles(math.rad(rng:NextNumber(-12, 12)), 0, math.rad(rng:NextNumber(-12, 12))),
					Material = Enum.Material.Rock,
					Color = Build.vary(STONE, rng, 0.01, 0.05, 0.1),
					decor = true,
					Parent = folder,
				})
				tuft(folder, at * CFrame.new(s * 0.7, 0, 0), rng, 0.8)
			else
				tuft(folder, at, rng, rng:NextNumber(0.9, 1.4))
			end
		end
	end
end

local function signText(state: PlotState): (string, string)
	local id = state.info.id
	if state.owner then
		local size = Progression.LAND_TIERS[state.visualTier].size
		return tostring(state.owner.Name) .. "'s Farm", string.format("Plot %d  ·  %d × %d", id, size, size)
	end
	return string.format("Plot %d — Available", id), "Unclaimed meadow land"
end

local function addSignGui(board: BasePart, face: Enum.NormalId, title: string, subtitle: string)
	local gui = Instance.new("SurfaceGui")
	gui.Name = "SignGui_" .. face.Name
	gui.Face = face
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = 60
	gui.LightInfluence = 0.6
	gui.MaxDistance = 300
	local titleLabel = Instance.new("TextLabel")
	titleLabel.Name = "Title"
	titleLabel.BackgroundTransparency = 1
	titleLabel.Size = UDim2.fromScale(0.9, 0.52)
	titleLabel.Position = UDim2.fromScale(0.05, 0.1)
	titleLabel.Font = Enum.Font.Merriweather
	titleLabel.TextScaled = true
	titleLabel.TextColor3 = CREAM
	titleLabel.TextStrokeColor3 = Color3.fromRGB(40, 28, 20)
	titleLabel.TextStrokeTransparency = 0.6
	titleLabel.Text = title
	titleLabel.Parent = gui
	local sub = Instance.new("TextLabel")
	sub.Name = "Subtitle"
	sub.BackgroundTransparency = 1
	sub.Size = UDim2.fromScale(0.8, 0.22)
	sub.Position = UDim2.fromScale(0.1, 0.66)
	sub.Font = Enum.Font.Merriweather
	sub.TextScaled = true
	sub.TextColor3 = BRASS
	sub.Text = subtitle
	sub.Parent = gui
	gui.Parent = board
end

-- The owner sign at the front of the land, facing the path.
local function buildSign(state: PlotState)
	if state.sign then
		state.sign:Destroy()
	end
	local half = landHalf(state.visualTier)
	local z = math.max(-half - 4, -CLAIM_HALF + 1.5)
	local base = worldCF(state, 16, 0, z)
	local rng = Random.new(state.info.id * 17 + 1)
	local sign = Build.model("Sign")
	-- Posts with stone footings
	for _, sx in { -3, 3 } do
		Build.part({
			Name = "Footing",
			Size = Vector3.new(1.4, 0.5, 1.4),
			CFrame = base * CFrame.new(sx, 0.1, 0) * CFrame.Angles(0, math.rad(rng:NextNumber(-8, 8)), 0),
			Material = Enum.Material.Cobblestone,
			Color = Build.vary(STONE, rng),
			Parent = sign,
		})
		Build.part({
			Name = "SignPost",
			Size = Vector3.new(0.7, 7.4, 0.7),
			CFrame = base * CFrame.new(sx, 3.7, 0) * CFrame.Angles(0, 0, math.rad(rng:NextNumber(-0.8, 0.8))),
			Material = Enum.Material.Wood,
			Color = Build.vary(TIMBER, rng),
			Parent = sign,
		})
		tuft(sign, base * CFrame.new(sx + 0.6, 0, -0.7), rng, 1.1)
	end
	-- Crossbeam and a little shingle roof
	Build.part({ Name = "Crossbeam", Size = Vector3.new(8.4, 0.6, 0.8), CFrame = base * CFrame.new(0, 7.1, 0), Material = Enum.Material.Wood, Color = Build.vary(TIMBER, rng), Parent = sign })
	for _, dir in { -1, 1 } do
		Build.part({
			Name = "Roof",
			Size = Vector3.new(9.2, 0.18, 1.0),
			CFrame = base * CFrame.new(0, 7.62, dir * 0.4) * CFrame.Angles(math.rad(dir * 28), 0, 0),
			Material = Enum.Material.RoofShingles,
			Color = Build.vary(Color3.fromRGB(112, 78, 58), rng),
			decor = true,
			Parent = sign,
		})
	end
	Build.part({ Name = "RoofRidge", Size = Vector3.new(9.4, 0.22, 0.3), CFrame = base * CFrame.new(0, 7.88, 0), Material = Enum.Material.Wood, Color = TIMBER, decor = true, Parent = sign })
	-- Chains and the hanging board
	for _, cx in { -2.2, 2.2 } do
		Build.part({ Name = "Chain", Size = Vector3.new(0.08, 0.95, 0.08), CFrame = base * CFrame.new(cx, 6.3, 0), Material = Enum.Material.Metal, Color = IRON, decor = true, Parent = sign })
	end
	local board = Build.part({
		Name = "Board",
		Size = Vector3.new(5.6, 2.6, 0.3),
		CFrame = base * CFrame.new(0, 4.55, 0),
		Material = Enum.Material.WoodPlanks,
		Color = Color3.fromRGB(70, 50, 36),
		Parent = sign,
	})
	local trimColor = Build.vary(OAK, rng)
	for _, t in { { 0, 1.36, 5.9, 0.2 }, { 0, -1.36, 5.9, 0.2 }, { 2.9, 0, 0.2, 2.9 }, { -2.9, 0, 0.2, 2.9 } } do
		Build.part({
			Name = "Trim",
			Size = Vector3.new(t[3], t[4], 0.42),
			CFrame = base * CFrame.new(t[1], 4.55 + t[2], 0),
			Material = Enum.Material.Wood,
			Color = trimColor,
			decor = true,
			Parent = sign,
		})
	end
	local title, subtitle = signText(state)
	addSignGui(board, Enum.NormalId.Front, title, subtitle)
	addSignGui(board, Enum.NormalId.Back, title, subtitle)
	-- Bracket arm with a hanging lantern off the right post
	Build.part({ Name = "Bracket", Size = Vector3.new(1.8, 0.16, 0.16), CFrame = base * CFrame.new(3.35 + 0.9, 6.4, 0), Material = Enum.Material.Metal, Color = IRON, decor = true, Parent = sign })
	Build.part({ Name = "BracketBrace", Size = Vector3.new(1.3, 0.12, 0.12), CFrame = base * CFrame.new(3.35 + 0.55, 5.95, 0) * CFrame.Angles(0, 0, math.rad(38)), Material = Enum.Material.Metal, Color = IRON, decor = true, Parent = sign })
	Build.part({ Name = "Hook", Size = Vector3.new(0.06, 0.5, 0.06), CFrame = base * CFrame.new(4.95, 6.1, 0), Material = Enum.Material.Metal, Color = IRON, decor = true, Parent = sign })
	lantern(sign, base * CFrame.new(4.95, 4.4, 0), rng, 10)
	-- A few wildflowers at the foot
	for i = 1, 4 do
		local fx = rng:NextNumber(-2.4, 2.4)
		local col = ({ Color3.fromRGB(236, 196, 72), Color3.fromRGB(226, 226, 214), Color3.fromRGB(176, 120, 196), Color3.fromRGB(214, 96, 86) })[i]
		Build.ball({ Name = "Flower", Diameter = 0.35, CFrame = base * CFrame.new(fx, 0.55, rng:NextNumber(-0.9, -0.5)), Material = Enum.Material.SmoothPlastic, Color = Build.vary(col, rng), decor = true, Parent = sign })
	end
	sign.WorldPivot = base
	sign.Parent = state.model
	state.sign = sign
end

local function setAttributes(state: PlotState)
	local m = state.model
	m:SetAttribute("PlotId", state.info.id)
	m:SetAttribute("OwnerUserId", state.owner and state.owner.UserId or 0)
	m:SetAttribute("OwnerName", state.owner and tostring(state.owner.Name) or "")
	m:SetAttribute("LandTier", state.visualTier)
	m:SetAttribute("LandSize", Progression.LAND_TIERS[state.visualTier].size)
end

local function refreshLand(state: PlotState, tier: number)
	state.visualTier = tier
	paintTerrain(state, tier)
	buildLand(state, tier)
	buildLockedScatter(state, tier)
	buildSign(state)
	setAttributes(state)
end

-------------------------------------------------------------------------------
-- Barn and item models
-------------------------------------------------------------------------------
local function barnCF(state: PlotState, barn: any): CFrame
	return worldCF(state, barn.x, 0, barn.z, barn.yaw)
end

local function spawnBarn(state: PlotState)
	if state.barn then
		state.barn:Destroy()
		state.barn = nil
	end
	local data = state.data
	local model = Models.buildBarn(data.barnTier)
	model.Name = "Barn"
	model:SetAttribute("Uid", "barn")
	model:PivotTo(barnCF(state, data.barn))
	model.Parent = state.model
	state.barn = model
end

local function recordCF(state: PlotState, rec: any): CFrame
	return worldCF(state, rec.x, rec.y, rec.z, rec.yaw)
end

local function spawnItem(state: PlotState, rec: any)
	state.records[rec.uid] = rec
	local item = Catalog.get(rec.id)
	local model
	if item.category == "Fence" then
		model = Models.buildFence(rec.id, rec.len or SECTION)
	else
		model = Models.build(rec.id)
	end
	model.Name = rec.id
	model:SetAttribute("Uid", rec.uid)
	model:PivotTo(recordCF(state, rec))
	model.Parent = state.items
	state.models[rec.uid] = model
end

local function despawnItem(state: PlotState, uid: string)
	local m = state.models[uid]
	if m then
		m:Destroy()
	end
	state.models[uid] = nil
	state.records[uid] = nil
end

local function syncModel(state: PlotState, rec: any)
	local m = state.models[rec.uid]
	if m then
		m:PivotTo(recordCF(state, rec))
	end
end

-------------------------------------------------------------------------------
-- Plot lifecycle
-------------------------------------------------------------------------------
function PlotService.init()
	local folder = Workspace:FindFirstChild("Plots")
	if folder then
		folder:Destroy()
	end
	folder = Build.folder("Plots")
	plotsFolder = folder
	for _, info in WorldLayout.PLOTS do
		local model = Build.model("Plot_" .. info.id)
		model.WorldPivot = info.cframe
		local state: PlotState = {
			info = info,
			model = model,
			land = Build.folder("Land", model),
			locked = Build.folder("Locked", model),
			items = Build.folder("Items", model),
			sign = nil,
			barn = nil,
			owner = nil,
			data = nil,
			records = {},
			models = {},
			visualTier = 1,
		}
		plots[info.id] = state
		buildClaimMarkers(state)
		refreshLand(state, 1)
		model.Parent = folder
		task.wait()
	end
	folder.Parent = Workspace

	Net.addStateProvider(function(player, s)
		local st = plotOf[player]
		s.plotId = st and st.info.id or nil
	end)
end

local function frontSpawnCFrame(state: PlotState): CFrame
	local half = landHalf(state.visualTier)
	local z = math.max(-half - 10, -CLAIM_HALF + 4)
	local pos = state.info.cframe:PointToWorldSpace(Vector3.new(0, 4, z))
	local inward = -state.info.cframe.LookVector
	return CFrame.lookAt(pos, pos + inward)
end
PlotService.frontSpawnCFrame = function(plotId: number)
	return frontSpawnCFrame(plots[plotId])
end

local function moveCharacterHome(player: any)
	local state = plotOf[player]
	if not state then
		return false
	end
	local character = player.Character
	if typeof(character) ~= "Instance" or not character:IsA("Model") then
		return false
	end
	character:PivotTo(frontSpawnCFrame(state))
	return true
end

local function hookCharacter(player: any)
	if typeof(player) ~= "Instance" or not player:IsA("Player") then
		return
	end
	player.CharacterAdded:Connect(function(character)
		character:WaitForChild("HumanoidRootPart", 10)
		task.wait()
		if plotOf[player] and player.Character == character then
			moveCharacterHome(player)
		end
	end)
	if player.Character then
		task.defer(moveCharacterHome, player)
	end
end

-- Gives the player the first free plot. Returns the plot id or nil.
function PlotService.claim(player: any): number?
	if plotOf[player] then
		return plotOf[player].info.id
	end
	local data = PlayerData.get(player)
	if not data then
		return nil
	end
	local state: PlotState? = nil
	for _, s in plots do
		if not s.owner then
			state = s
			break
		end
	end
	if not state then
		Net.notify(player, "All plots are taken — you can still explore!", "info")
		return nil
	end
	state.owner = player
	state.data = data
	plotOf[player] = state
	if not data.barn then
		data.barn = PlotService.defaultBarn(data)
	end
	refreshLand(state, data.landTier)
	spawnBarn(state)
	for _, rec in data.items do
		local ok, err = pcall(spawnItem, state, rec)
		if not ok then
			warn("[PlotService] could not place saved item", rec.id, err)
		end
	end
	hookCharacter(player)
	Net.notify(player, string.format("Welcome to your farm on plot %d!", state.info.id), "success")
	return state.info.id
end

-- Frees the player's plot (their data stays with PlayerData for saving).
function PlotService.release(player: any)
	local state = plotOf[player]
	if not state then
		return
	end
	plotOf[player] = nil
	for uid in state.models do
		local m = state.models[uid]
		if m then
			m:Destroy()
		end
	end
	state.items:ClearAllChildren()
	state.models = {}
	state.records = {}
	if state.barn then
		state.barn:Destroy()
		state.barn = nil
	end
	state.owner = nil
	state.data = nil
	refreshLand(state, 1)
end

function PlotService.getPlotId(player: any): number?
	local s = plotOf[player]
	return s and s.info.id or nil
end

function PlotService.getPlotState(plotId: number)
	return plots[plotId]
end

function PlotService.getPlotsFolder()
	return plotsFolder
end

-------------------------------------------------------------------------------
-- Actions
-------------------------------------------------------------------------------
local function ownPlot(player: any): (PlotState?, string?)
	local state = plotOf[player]
	if not state then
		return nil, "You don't have a plot right now."
	end
	return state, nil
end

local function removeRecordFromData(data: any, uid: string)
	for i, rec in data.items do
		if rec.uid == uid then
			table.remove(data.items, i)
			return
		end
	end
end

-- Converts a world CFrame to plot-local x, y, z, yaw.
local function toLocal(state: PlotState, cf: CFrame): (number, number, number, number)
	local l = state.info.cframe:ToObjectSpace(cf)
	return l.X, l.Y, l.Z, normYaw(yawOf(l))
end

Net.register("Place", function(player, payload)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local itemId = Net.check.string(payload.itemId)
	local cf = Net.check.cframe(payload.cframe)
	local item = itemId and Catalog.get(itemId)
	if not item or not cf then
		return Net.fail("Bad placement request.")
	end
	if not item.placeable then
		return Net.fail("That item can't be placed.")
	end
	local data = state.data
	if (data.inventory[item.id] or 0) < 1 then
		return Net.fail("You don't have any " .. item.name .. " left.")
	end
	local x, y, z, yaw = toLocal(state, cf)
	local rec = { uid = newUid(state), id = item.id, x = x, y = y, z = z, yaw = yaw, len = item.category == "Fence" and SECTION or nil }
	if not recordValid(rec, landHalf(data.landTier)) then
		return Net.fail("That spot is outside your land.")
	end
	data.inventory[item.id] -= 1
	if data.inventory[item.id] <= 0 then
		data.inventory[item.id] = nil
	end
	table.insert(data.items, rec)
	spawnItem(state, rec)
	return { ok = true, uid = rec.uid }
end)

-- Snaps a plot-local point to an existing fence end (or onto a fence) nearby.
local function snapFencePoint(state: PlotState, p: Vector2): Vector2
	local best, bestD = nil, PlotService.SNAP_DIST
	local ends = {}
	for _, rec in state.records do
		if Catalog.get(rec.id).category == "Fence" then
			local a, b = fenceEnds(rec)
			table.insert(ends, { a, b })
			for _, e in { a, b } do
				local d = (e - p).Magnitude
				if d <= bestD then
					best, bestD = e, d
				end
			end
		end
	end
	if best then
		return best
	end
	-- Otherwise onto the nearest fence body (T-junction).
	bestD = PlotService.SNAP_DIST
	for _, pair in ends do
		local a, b = pair[1], pair[2]
		local ab = b - a
		local len2 = ab:Dot(ab)
		if len2 > 1e-9 then
			local t = math.clamp((p - a):Dot(ab) / len2, 0, 1)
			local q = a + ab * t
			local d = (q - p).Magnitude
			if d <= bestD then
				best, bestD = q, d
			end
		end
	end
	return best or p
end

Net.register("PlaceFence", function(player, payload)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local itemId = Net.check.string(payload.itemId)
	local item = itemId and Catalog.get(itemId)
	local wa, wb = Net.check.vector3(payload.a), Net.check.vector3(payload.b)
	if not item or item.category ~= "Fence" or not wa or not wb then
		return Net.fail("Bad fence request.")
	end
	local data = state.data
	local half = landHalf(data.landTier)
	local la = state.info.cframe:PointToObjectSpace(wa)
	local lb = state.info.cframe:PointToObjectSpace(wb)
	local lim = half + PlotService.TOLERANCE
	if math.abs(la.X) > lim or math.abs(la.Z) > lim or math.abs(lb.X) > lim or math.abs(lb.Z) > lim then
		return Net.fail("Fences must start and end inside your land.")
	end
	-- Keep the fence's thickness inside the land, then join nearby fences.
	local inner = half - PlotService.FENCE_DEPTH / 2
	local a = Vector2.new(math.clamp(la.X, -inner, inner), math.clamp(la.Z, -inner, inner))
	local b = Vector2.new(math.clamp(lb.X, -inner, inner), math.clamp(lb.Z, -inner, inner))
	a = snapFencePoint(state, a)
	b = snapFencePoint(state, b)
	local length = (b - a).Magnitude
	if length < 1 then
		return Net.fail("That fence is too short.")
	end
	local n = math.ceil(length / SECTION - 1e-6)
	local have = data.inventory[item.id] or 0
	if have < n then
		return Net.fail(string.format("You need %d %s sections (you have %d).", n, item.name, have))
	end
	local dir = (b - a) / length
	local yaw = normYaw(math.atan2(-dir.Y, dir.X))
	local secLen = length / n
	local recs = {}
	for k = 1, n do
		local c = a + dir * (secLen * (k - 0.5))
		local rec = { uid = "", id = item.id, x = c.X, y = 0, z = c.Y, yaw = yaw, len = secLen }
		if not recordValid(rec, half) then
			return Net.fail("Fences must stay inside your land.")
		end
		table.insert(recs, rec)
	end
	local uids = {}
	for _, rec in recs do
		rec.uid = newUid(state)
		state.records[rec.uid] = rec -- reserve the uid
		table.insert(data.items, rec)
		spawnItem(state, rec)
		table.insert(uids, rec.uid)
	end
	data.inventory[item.id] = have - n
	if data.inventory[item.id] <= 0 then
		data.inventory[item.id] = nil
	end
	return { ok = true, uids = uids }
end)

local function moveBarn(state: PlotState, cf: CFrame)
	local data = state.data
	local tierInfo = barnTierInfo(data)
	local half = landHalf(data.landTier)
	local x, _, z, yaw = toLocal(state, cf)
	local old = data.barn
	local new = { x = x, z = z, yaw = yaw }
	if not barnFits(new, tierInfo, half) then
		return Net.fail("The barn must fit inside your land.")
	end
	-- Everything inside the barn's footprint moves with it.
	local oldCF = localCFrame(old.x, 0, old.z, old.yaw)
	local delta = localCFrame(new.x, 0, new.z, new.yaw) * oldCF:Inverse()
	local moves = {}
	for _, rec in state.records do
		if insideBarn(old, tierInfo, rec.x, rec.z) then
			local p = delta * Vector3.new(rec.x, rec.y, rec.z)
			local moved = { uid = rec.uid, id = rec.id, x = p.X, y = p.Y, z = p.Z, yaw = normYaw(rec.yaw + (new.yaw - old.yaw)), len = rec.len }
			if not recordValid(moved, half) then
				return Net.fail("Something inside the barn would end up outside your land.")
			end
			table.insert(moves, { rec = rec, to = moved })
		end
	end
	data.barn = new
	for _, m in moves do
		m.rec.x, m.rec.y, m.rec.z, m.rec.yaw = m.to.x, m.to.y, m.to.z, m.to.yaw
		syncModel(state, m.rec)
	end
	if state.barn then
		state.barn:PivotTo(barnCF(state, new))
	end
	return { ok = true, moved = #moves }
end

Net.register("Move", function(player, payload)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local uid = Net.check.string(payload.uid)
	local cf = Net.check.cframe(payload.cframe)
	if not uid or not cf then
		return Net.fail("Bad move request.")
	end
	if uid == "barn" then
		return moveBarn(state, cf)
	end
	local rec = state.records[uid]
	if not rec then
		return Net.fail("That item isn't on your plot.")
	end
	local x, y, z, yaw = toLocal(state, cf)
	local moved = { uid = rec.uid, id = rec.id, x = x, y = y, z = z, yaw = yaw, len = rec.len }
	if not recordValid(moved, landHalf(state.data.landTier)) then
		return Net.fail("That spot is outside your land.")
	end
	rec.x, rec.y, rec.z, rec.yaw = x, y, z, yaw
	syncModel(state, rec)
	return { ok = true }
end)

Net.register("Store", function(player, payload)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local uid = Net.check.string(payload.uid)
	if not uid then
		return Net.fail("Bad request.")
	end
	if uid == "barn" then
		return Net.fail("The barn can't be stored, but you can move it.")
	end
	local rec = state.records[uid]
	if not rec then
		return Net.fail("That item isn't on your plot.")
	end
	local data = state.data
	removeRecordFromData(data, uid)
	despawnItem(state, uid)
	data.inventory[rec.id] = (data.inventory[rec.id] or 0) + 1
	return { ok = true }
end)

Net.register("UpgradeLand", function(player)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local data = state.data
	local nextTier = Progression.LAND_TIERS[data.landTier + 1]
	if not nextTier then
		return Net.fail("Your land is already at its full size.")
	end
	if data.coins < nextTier.cost then
		return Net.fail("You need " .. nextTier.cost - data.coins .. " more coins.")
	end
	data.coins -= nextTier.cost
	data.landTier = nextTier.tier
	refreshLand(state, data.landTier)
	return { ok = true }
end)

-- Pulls the barn inward so its footprint fits, keeping `margin` from the edge.
local function nudgeInside(barn: any, tierInfo: any, half: number, margin: number)
	local fp = Progression.barnFootprint(tierInfo)
	local c, s = math.abs(math.cos(barn.yaw)), math.abs(math.sin(barn.yaw))
	local ex = c * fp.X / 2 + s * fp.Y / 2
	local ez = s * fp.X / 2 + c * fp.Y / 2
	local limX = half - margin - ex
	local limZ = half - margin - ez
	if limX < 0 or limZ < 0 then
		return nil
	end
	return { x = math.clamp(barn.x, -limX, limX), z = math.clamp(barn.z, -limZ, limZ), yaw = barn.yaw }
end

Net.register("UpgradeBarn", function(player)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local data = state.data
	local current = Progression.BARN_TIERS[data.barnTier]
	local nextTier = Progression.BARN_TIERS[data.barnTier + 1]
	if not nextTier then
		return Net.fail("Your barn is already the biggest it can be.")
	end
	if data.coins < nextTier.cost then
		return Net.fail("You need " .. nextTier.cost - data.coins .. " more coins.")
	end
	if data.landTier < nextTier.minLandTier then
		local size = Progression.LAND_TIERS[nextTier.minLandTier].size
		return Net.fail(string.format("Expand your land to %dx%d first", size, size))
	end
	local half = landHalf(data.landTier)
	local barn = data.barn
	local target = barn
	if not barnFits(barn, nextTier, half) then
		target = nudgeInside(barn, nextTier, half, PlotService.BARN_BACK_GAP)
		if not target or not barnFits(target, nextTier, half) then
			target = nudgeInside(barn, nextTier, half, 0)
		end
		if not target or not barnFits(target, nextTier, half) then
			return Net.fail("There isn't room for a bigger barn here. Move the barn or expand your land.")
		end
	end
	-- Items inside the old barn shift with it if it had to be nudged.
	local dx, dz = target.x - barn.x, target.z - barn.z
	local moves = {}
	if math.abs(dx) > 1e-6 or math.abs(dz) > 1e-6 then
		for _, rec in state.records do
			if insideBarn(barn, current, rec.x, rec.z) then
				local moved = { uid = rec.uid, id = rec.id, x = rec.x + dx, y = rec.y, z = rec.z + dz, yaw = rec.yaw, len = rec.len }
				if not recordValid(moved, half) then
					return Net.fail("There isn't room for a bigger barn here. Move the barn or expand your land.")
				end
				table.insert(moves, { rec = rec, to = moved })
			end
		end
	end
	data.coins -= nextTier.cost
	data.barnTier = nextTier.tier
	data.barn = { x = target.x, z = target.z, yaw = target.yaw }
	for _, m in moves do
		m.rec.x, m.rec.z = m.to.x, m.to.z
		syncModel(state, m.rec)
	end
	spawnBarn(state)
	return { ok = true }
end)

-- Enclosure info for any fence section in any plot.
function PlotService.getEnclosure(uid: string)
	local state, rec = nil, nil
	for _, s in plots do
		if s.records[uid] then
			state, rec = s, s.records[uid]
			break
		end
	end
	if not state or Catalog.get(rec.id).category ~= "Fence" then
		return nil
	end
	local segments = {}
	for _, r in state.records do
		if Catalog.get(r.id).category == "Fence" then
			local a, b = fenceEnds(r)
			table.insert(segments, { id = r.uid, a = a, b = b })
		end
	end
	local result = FenceGraph.findEnclosure(segments, uid)
	local lowest = Catalog.get(rec.id)
	if result.enclosed then
		lowest = nil
		for _, id in result.boundaryIds do
			local item = Catalog.get(state.records[id].id)
			if not lowest or item.stats.tier < lowest.stats.tier then
				lowest = item
			end
		end
		lowest = lowest or Catalog.get(rec.id)
	end
	local area = result.enclosed and result.area or 0
	return {
		ok = true,
		enclosed = result.enclosed,
		units = Progression.areaToUnits(area),
		areaStuds = math.floor(area * 10 + 0.5) / 10,
		sections = #result.boundaryIds,
		tier = lowest.stats.tier,
		fenceName = lowest.name,
		supportsRarity = lowest.stats.supportsRarity,
		noStateChange = true,
	}
end

Net.register("GetEnclosure", function(_player, payload)
	local uid = Net.check.string(payload.uid)
	if not uid then
		return Net.fail("Bad request.")
	end
	local result = PlotService.getEnclosure(uid)
	if not result then
		return Net.fail("That isn't a fence.")
	end
	return result
end)

Net.register("TeleportHome", function(player)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	if not moveCharacterHome(player) then
		return Net.fail("You can't travel right now.")
	end
	return { ok = true, noStateChange = true }
end)

return PlotService
