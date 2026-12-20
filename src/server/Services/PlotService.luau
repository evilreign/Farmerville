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
local Style = require(Shared.Util.Style)
local Catalog = require(Config.Catalog)
local Progression = require(Config.Progression)
local WorldLayout = require(Config.WorldLayout)
local Shops = require(Config.Shops)
local Models = require(Shared.Models)
local FenceGraph = require(Shared.FenceGraph)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local PlotService = {}

PlotService.TOLERANCE = 0.25
PlotService.SNAP_DIST = 0.75
PlotService.FENCE_DEPTH = 1.2
PlotService.BARN_BACK_GAP = 6
PlotService.GROUND_SNAP = 0.15 -- requested heights within this of the ground snap flush to it
PlotService.debugFills = nil :: { any }?
local CLAIM = WorldLayout.PLOT_MAX_SIZE
local CLAIM_HALF = CLAIM / 2
local SECTION = Catalog.FENCE_SECTION_LENGTH

-- Palette (docs/ART_STYLE.md v2: soft and painterly)
local TRUNK = Color3.fromRGB(120, 86, 64)
local TIMBER = Color3.fromRGB(176, 128, 86)
local CUT_WOOD = Color3.fromRGB(222, 190, 140)
local CREAM = Color3.fromRGB(244, 236, 214)
local ROCK = Color3.fromRGB(150, 150, 176)
local MOSS = Color3.fromRGB(120, 180, 70)
local LEAF_LIGHT = Color3.fromRGB(150, 205, 80)
local LEAF_MID = Color3.fromRGB(104, 172, 64)
local LEAF_DEEP = Color3.fromRGB(62, 124, 52)
local BLOSSOM = Color3.fromRGB(246, 186, 206)
local LAMP = Color3.fromRGB(255, 214, 150)
local LAMP_GLASS = Color3.fromRGB(255, 238, 206)
local LANTERN_METAL = Color3.fromRGB(84, 102, 106) -- soft teal-grey, never black
local SIGN_TEXT = Color3.fromRGB(44, 58, 68) -- dark slate on cream
local SIGN_SUBTEXT = Color3.fromRGB(46, 110, 76) -- deep green on cream
local FLOWER_COLORS = {
	Color3.fromRGB(246, 186, 206),
	Color3.fromRGB(250, 222, 110),
	Color3.fromRGB(250, 248, 240),
	Color3.fromRGB(186, 160, 232),
	Color3.fromRGB(244, 150, 120),
}
local FLAG_COLORS = {
	Color3.fromRGB(240, 150, 110),
	Color3.fromRGB(246, 206, 96),
	Color3.fromRGB(120, 176, 214),
	Color3.fromRGB(246, 186, 206),
}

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

-- Tests set PlotService.debugFills = {} to record every terrain fill.
local function fillBlock(state: PlotState, cf: CFrame, size: Vector3, material: Enum.Material)
	Workspace.Terrain:FillBlock(cf, size, material)
	local log = PlotService.debugFills
	if log then
		table.insert(log, { plot = state.info.id, kind = "Block", cframe = cf, size = size, material = material })
	end
end

local function fillCylinder(state: PlotState, cf: CFrame, height: number, radius: number, material: Enum.Material)
	Workspace.Terrain:FillCylinder(cf, height, radius, material)
	local log = PlotService.debugFills
	if log then
		table.insert(log, { plot = state.info.id, kind = "Cylinder", cframe = cf, height = height, radius = radius, material = material })
	end
end

-- Repaints the whole claim flat at Y = 0, aligned with the (rotated) plot:
-- anything above the ground is cleared, the locked remainder is LeafyGrass
-- with a few soft bare patches, and the unlocked land is Grass (the material
-- that grows grass blades, tinted by the terrain builder).
local function paintTerrain(state: PlotState, tier: number)
	local cf = state.info.cframe
	local size = Progression.LAND_TIERS[tier].size
	local half = size / 2
	-- Clear gentle meadow swells that would poke up into the plot.
	fillBlock(state, cf * CFrame.new(0, 15, 0), Vector3.new(CLAIM + 4, 30, CLAIM + 4), Enum.Material.Air)
	-- Locked remainder: a 4-stud slab with its top exactly at Y = 0.
	fillBlock(state, cf * CFrame.new(0, -2, 0), Vector3.new(CLAIM, 4, CLAIM), Enum.Material.LeafyGrass)
	local rng = Random.new(state.info.id * 977 + 3)
	local placed = 0
	for _ = 1, 80 do
		if placed >= 7 then
			break
		end
		local x = rng:NextNumber(-CLAIM_HALF + 10, CLAIM_HALF - 10)
		local z = rng:NextNumber(-CLAIM_HALF + 10, CLAIM_HALF - 10)
		local r = rng:NextNumber(3, 6)
		if math.abs(x) > half + r + 3 or math.abs(z) > half + r + 3 then
			placed += 1
			fillCylinder(state, cf * CFrame.new(x, -2, z), 4, r, Enum.Material.Ground)
		end
	end
	-- Unlocked land.
	fillBlock(state, cf * CFrame.new(0, -2, 0), Vector3.new(size, 4, size), Enum.Material.Grass)
end

-------------------------------------------------------------------------------
-- Small soft props (everything rounded, see docs/ART_STYLE.md)
-------------------------------------------------------------------------------
local UPRIGHT_X = CFrame.Angles(0, 0, math.rad(90)) -- cylinder axis Y -> X
local UPRIGHT_Z = CFrame.Angles(math.rad(90), 0, 0) -- cylinder axis Y -> Z

local function leafColor(rng: Random): Color3
	local r = rng:NextNumber()
	local base = if r < 0.34 then LEAF_LIGHT elseif r < 0.72 then LEAF_MID else LEAF_DEEP
	return Build.vary(base, rng, 0.015, 0.05, 0.06)
end

-- A round bush: a few overlapping balls, deeper at the bottom, sunlit on top.
local function bush(parent: Instance, at: CFrame, rng: Random, scale: number)
	local d0 = rng:NextNumber(1.5, 2.0) * scale
	Build.ball({ Name = "Bush", Diameter = d0, CFrame = at * CFrame.new(0, d0 * 0.38, 0), Color = Build.vary(LEAF_DEEP, rng, 0.015, 0.05, 0.05), decor = true, Parent = parent })
	local n = rng:NextInteger(2, 3)
	for i = 1, n do
		local a = (i / n) * math.pi * 2 + rng:NextNumber(-0.5, 0.5)
		local d = d0 * rng:NextNumber(0.6, 0.8)
		local off = d0 * 0.36
		Build.ball({
			Name = "Bush",
			Diameter = d,
			CFrame = at * CFrame.new(math.cos(a) * off, d * 0.42, math.sin(a) * off),
			Color = Build.vary(LEAF_MID, rng, 0.015, 0.05, 0.06),
			decor = true,
			Parent = parent,
		})
	end
	local dt = d0 * 0.62
	Build.ball({ Name = "BushTop", Diameter = dt, CFrame = at * CFrame.new(d0 * 0.08, d0 * 0.62, -d0 * 0.05), Color = Build.vary(LEAF_LIGHT, rng, 0.015, 0.05, 0.05), decor = true, Parent = parent })
end

-- A little clump of wildflowers: a leafy ball with a few round blossoms.
local function flowers(parent: Instance, at: CFrame, rng: Random, scale: number?)
	local s = scale or 1
	Build.ball({ Name = "FlowerLeaves", Diameter = 0.75 * s, CFrame = at * CFrame.new(0, 0.22 * s, 0), Color = leafColor(rng), decor = true, Parent = parent })
	local col = FLOWER_COLORS[rng:NextInteger(1, #FLOWER_COLORS)]
	for i = 1, 3 do
		local a = (i / 3) * math.pi * 2 + rng:NextNumber(-0.4, 0.4)
		Build.ball({
			Name = "Blossom",
			Diameter = rng:NextNumber(0.26, 0.36) * s,
			CFrame = at * CFrame.new(math.cos(a) * 0.26 * s, rng:NextNumber(0.42, 0.6) * s, math.sin(a) * 0.26 * s),
			Color = Build.vary(col, rng, 0.01, 0.05, 0.05),
			decor = true,
			Parent = parent,
		})
	end
end

-- A rounded lilac-grey boulder with a soft moss cap.
local function boulder(parent: Instance, at: CFrame, rng: Random, d: number)
	Build.ball({ Name = "Boulder", Diameter = d, CFrame = at * CFrame.new(0, d * 0.3, 0), Material = Enum.Material.Limestone, Color = Build.vary(ROCK, rng, 0.01, 0.04, 0.06), decor = true, Parent = parent })
	if rng:NextNumber() < 0.6 then
		local d2 = d * rng:NextNumber(0.55, 0.7)
		Build.ball({
			Name = "Boulder",
			Diameter = d2,
			CFrame = at * CFrame.new(d * 0.45, d2 * 0.28, d * 0.2),
			Material = Enum.Material.Limestone,
			Color = Build.vary(ROCK, rng, 0.01, 0.04, 0.06),
			decor = true,
			Parent = parent,
		})
	end
	Build.ball({ Name = "Moss", Diameter = d * 0.62, CFrame = at * CFrame.new(-d * 0.06, d * 0.58, -d * 0.04), Color = Build.vary(MOSS, rng, 0.015, 0.05, 0.05), decor = true, Parent = parent })
end

-- A small soft lantern (base at `base`): rounded cap, glass drum and a warm glow.
local function lantern(parent: Instance, base: CFrame, rng: Random, range: number)
	local metal = Build.vary(LANTERN_METAL, rng, 0.005, 0.03, 0.04)
	local function cyl(name: string, y: number, h: number, d: number, props: { [string]: any }?)
		local p: { [string]: any } = { Name = name, Height = h, Diameter = d, CFrame = base * CFrame.new(0, y, 0), Material = Enum.Material.Metal, Color = metal, decor = true, Parent = parent }
		if props then
			for k, v in props do
				p[k] = v
			end
		end
		return Build.cylinder(p)
	end
	cyl("LanternBase", 0.08, 0.16, 0.82)
	cyl("LanternRing", 0.2, 0.08, 0.74)
	cyl("LanternGlass", 0.58, 0.72, 0.62, { Material = Enum.Material.Glass, Color = LAMP_GLASS, Transparency = 0.35 })
	cyl("LanternRing", 0.96, 0.08, 0.74)
	cyl("LanternRoof", 1.06, 0.12, 0.96)
	Build.ball({ Name = "LanternDome", Diameter = 0.64, CFrame = base * CFrame.new(0, 1.12, 0), Material = Enum.Material.Metal, Color = metal, decor = true, Parent = parent })
	Build.ball({ Name = "LanternKnob", Diameter = 0.22, CFrame = base * CFrame.new(0, 1.5, 0), Material = Enum.Material.Metal, Color = metal, decor = true, Parent = parent })
	local flame = Build.ball({ Name = "Flame", Diameter = 0.3, CFrame = base * CFrame.new(0, 0.55, 0), Material = Enum.Material.Neon, Color = LAMP, decor = true, Parent = parent })
	Build.light(flame, "Point", { Range = range, Brightness = 0.9, Color = LAMP, Shadows = false })
end

-- A round timber corner post on a stone footing, topped with a lantern.
local function cornerPost(parent: Instance, state: PlotState, x: number, z: number, rng: Random)
	local base = worldCF(state, x, 0, z, rng:NextNumber(0, math.pi * 2))
	Build.cylinder({ Name = "PostFooting", Height = 0.4, Diameter = 2.0, CFrame = base * CFrame.new(0, 0.2, 0), Material = Enum.Material.Limestone, Color = Build.vary(ROCK, rng, 0.01, 0.04, 0.05), Parent = parent })
	Build.cylinder({ Name = "Post", Height = 3.6, Diameter = 1.0, CFrame = base * CFrame.new(0, 0.4 + 1.8, 0), Material = Enum.Material.Wood, Color = Build.vary(TIMBER, rng, 0.01, 0.04, 0.05), Parent = parent })
	Build.cylinder({ Name = "PostCollar", Height = 0.2, Diameter = 1.18, CFrame = base * CFrame.new(0, 3.55, 0), Material = Enum.Material.Wood, Color = Build.vary(TRUNK, rng, 0.01, 0.04, 0.05), decor = true, Parent = parent })
	Build.cylinder({ Name = "PostCap", Height = 0.22, Diameter = 1.3, CFrame = base * CFrame.new(0, 4.11, 0), Material = Enum.Material.Wood, Color = Build.vary(TRUNK, rng, 0.01, 0.04, 0.05), decor = true, Parent = parent })
	lantern(parent, base * CFrame.new(0, 4.22, 0), rng, 14)
	bush(parent, base * CFrame.new(1.4, 0, 0.9), rng, 0.6)
	flowers(parent, base * CFrame.new(-1.2, 0, 1.1), rng, 1)
	Build.ball({ Name = "Pebble", Diameter = 0.6, CFrame = base * CFrame.new(0.3, 0.2, -1.25), Material = Enum.Material.Limestone, Color = Build.vary(ROCK, rng, 0.01, 0.04, 0.06), decor = true, Parent = parent })
end

-- The unlocked land: invisible build pad, rounded log edging and corner posts.
local function buildLand(state: PlotState, tier: number)
	state.land:ClearAllChildren()
	local size = Progression.LAND_TIERS[tier].size
	local half = size / 2
	local rng = Random.new(state.info.id * 131 + tier)

	local pad = Build.part({
		Name = "Pad",
		Size = Vector3.new(size, 1, size),
		CFrame = worldCF(state, 0, -0.5, 0), -- top face exactly at ground level
		Transparency = 1,
		CanCollide = false,
		CanQuery = true,
		CastShadow = false,
	})
	pad:SetAttribute("BuildSurface", true)
	pad.Parent = state.land

	-- Log edging: round timber logs resting on the ground just outside the land,
	-- with lighter cut ends where they meet, and the odd flower clump.
	local edging = Build.folder("Edging", state.land)
	local logD = 0.8
	local count = math.max(1, math.floor(size / 16 + 0.5))
	local pieceLen = size / count
	for side = 0, 3 do
		local sideCF = state.info.cframe * CFrame.Angles(0, side * math.pi / 2, 0)
		for i = 1, count do
			local along = -half + (i - 0.5) * pieceLen
			local cf = sideCF * CFrame.new(along, logD / 2, -half - logD / 2 - 0.05)
			local len = pieceLen - 0.25
			Build.cylinder({
				Name = "Log",
				Height = len,
				Diameter = logD * rng:NextNumber(0.94, 1.04),
				CFrame = cf * CFrame.Angles(0, math.rad(rng:NextNumber(-0.3, 0.3)), 0) * UPRIGHT_X,
				Material = Enum.Material.Wood,
				Color = Build.vary(TIMBER, rng, 0.01, 0.05, 0.06),
				decor = true,
				Parent = edging,
			})
			for _, e in { -1, 1 } do
				Build.cylinder({
					Name = "LogEnd",
					Height = 0.06,
					Diameter = logD * 0.78,
					CFrame = cf * CFrame.new(e * (len / 2 + 0.01), 0, 0) * UPRIGHT_X,
					Material = Enum.Material.Wood,
					Color = Build.vary(CUT_WOOD, rng, 0.01, 0.04, 0.04),
					decor = true,
					Parent = edging,
				})
			end
			if i % 3 == 2 then
				flowers(edging, sideCF * CFrame.new(along + rng:NextNumber(-4, 4), 0, -half - 1.6), rng, 0.9)
			end
		end
	end

	local posts = Build.folder("CornerPosts", state.land)
	for _, c in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
		cornerPost(posts, state, c[1] * (half + 0.6), c[2] * (half + 0.6), rng)
	end
end

-- A slim stake with a little triangular pennant and a ball finial.
local function flagStake(parent: Instance, state: PlotState, x: number, z: number, rng: Random, tall: number)
	local base = worldCF(state, x, 0, z, rng:NextNumber(0, math.pi * 2))
	local tilt = CFrame.Angles(math.rad(rng:NextNumber(-3, 3)), 0, math.rad(rng:NextNumber(-3, 3)))
	Build.cylinder({ Name = "Stake", Height = tall, Diameter = 0.3, CFrame = base * tilt * CFrame.new(0, tall / 2, 0), Material = Enum.Material.Wood, Color = Build.vary(CUT_WOOD, rng, 0.01, 0.04, 0.05), Parent = parent })
	Build.ball({ Name = "Finial", Diameter = 0.42, CFrame = base * tilt * CFrame.new(0, tall + 0.1, 0), Color = Build.vary(CREAM, rng, 0.01, 0.03, 0.03), decor = true, Parent = parent })
	local col = FLAG_COLORS[rng:NextInteger(1, #FLAG_COLORS)]
	-- Right-triangle pennant: the full-height edge against the stake.
	Build.wedge({
		Name = "Pennant",
		Size = Vector3.new(0.05, 0.75, 1.15),
		CFrame = base * tilt * CFrame.new(0, tall - 0.5, -0.15 - 0.575) * CFrame.Angles(0, 0, math.rad(rng:NextNumber(-4, 4))),
		Material = Enum.Material.Fabric,
		Color = Build.vary(col, rng, 0.01, 0.04, 0.04),
		decor = true,
		Parent = parent,
	})
	flowers(parent, base * CFrame.new(0.6, 0, 0.45), rng, 0.8)
end

-- Flag stakes and a soft string line around the full claim (built once per
-- plot). The front edge leaves a gap for the village's farm gate.
local GATE_GAP = 12
local function buildClaimMarkers(state: PlotState)
	local markers = Build.folder("ClaimMarkers", state.locked)
	local rng = Random.new(state.info.id * 53 + 11)
	local e = CLAIM_HALF - 1.5
	local function stringLine(p: { number }, q: { number })
		local a = state.info.cframe:PointToWorldSpace(Vector3.new(p[1], 1.9, p[2]))
		local b = state.info.cframe:PointToWorldSpace(Vector3.new(q[1], 1.9, q[2]))
		Build.cylinderBetween(a, b, 0.06, { Name = "ClaimString", Material = Enum.Material.Fabric, Color = CREAM, decor = true, Parent = markers })
	end
	-- Corners (front = -Z) going round: front-left, front-right, back-right, back-left.
	local fl, fr, br, bl = { -e, -e }, { e, -e }, { e, e }, { -e, e }
	for _, p in { fl, fr, br, bl } do
		flagStake(markers, state, p[1], p[2], rng, 3.4)
	end
	-- Gate posts either side of the front opening, and mid stakes on the other sides.
	local gl, gr = { -GATE_GAP, -e }, { GATE_GAP, -e }
	flagStake(markers, state, gl[1], gl[2], rng, 2.6)
	flagStake(markers, state, gr[1], gr[2], rng, 2.6)
	stringLine(fl, gl)
	stringLine(gr, fr)
	for _, pair in { { fr, br }, { br, bl }, { bl, fl } } do
		local p, q = pair[1], pair[2]
		local m = { (p[1] + q[1]) / 2, (p[2] + q[2]) / 2 }
		flagStake(markers, state, m[1], m[2], rng, 2.4)
		stringLine(p, m)
		stringLine(m, q)
	end
end

-- Boulders, bushes and wildflowers in the still-locked ring (rebuilt on land upgrades).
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
	for _ = 1, 240 do
		if placed >= 26 then
			break
		end
		local x = rng:NextNumber(-CLAIM_HALF + 5, CLAIM_HALF - 5)
		local z = rng:NextNumber(-CLAIM_HALF + 5, CLAIM_HALF - 5)
		local clearOfGate = math.abs(x) > GATE_GAP + 6 or z > -CLAIM_HALF + 30
		if (math.abs(x) > half + 5 or math.abs(z) > half + 5) and clearOfGate then
			placed += 1
			local at = worldCF(state, x, 0, z, rng:NextNumber(0, math.pi * 2))
			local roll = rng:NextNumber()
			if roll < 0.28 then
				boulder(folder, at, rng, rng:NextNumber(1.4, 2.8))
				flowers(folder, at * CFrame.new(-1.6, 0, 0.6), rng, 0.9)
			elseif roll < 0.62 then
				bush(folder, at, rng, rng:NextNumber(0.8, 1.3))
			else
				flowers(folder, at, rng, rng:NextNumber(0.9, 1.2))
				flowers(folder, at * CFrame.new(rng:NextNumber(0.8, 1.6), 0, rng:NextNumber(-1, 1)), rng, 0.8)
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
	gui.LightInfluence = 0.4
	gui.MaxDistance = 300
	local titleLabel = Instance.new("TextLabel")
	titleLabel.Name = "Title"
	titleLabel.BackgroundTransparency = 1
	titleLabel.Size = UDim2.fromScale(0.92, 0.5)
	titleLabel.Position = UDim2.fromScale(0.04, 0.1)
	titleLabel.Font = Enum.Font.FredokaOne
	titleLabel.TextScaled = true
	titleLabel.TextColor3 = SIGN_TEXT
	titleLabel.TextStrokeTransparency = 1
	titleLabel.Text = title
	titleLabel.Parent = gui
	local sub = Instance.new("TextLabel")
	sub.Name = "Subtitle"
	sub.BackgroundTransparency = 1
	sub.Size = UDim2.fromScale(0.8, 0.24)
	sub.Position = UDim2.fromScale(0.1, 0.64)
	sub.Font = Enum.Font.GothamMedium
	sub.TextScaled = true
	sub.TextColor3 = SIGN_SUBTEXT
	sub.TextStrokeTransparency = 1
	sub.Text = subtitle
	sub.Parent = gui
	gui.Parent = board
end

-- The owner sign: a rounded cream board framed in timber on two round posts,
-- inside the claim near its front, beside the village's farm gate.
PlotService.SIGN_X = 19
PlotService.SIGN_Z = -CLAIM_HALF + 5
local function buildSign(state: PlotState)
	if state.sign then
		state.sign:Destroy()
	end
	local base = worldCF(state, PlotService.SIGN_X, 0, PlotService.SIGN_Z)
	local rng = Random.new(state.info.id * 17 + 1)
	local sign = Build.model("Sign")
	local boardY = 3.7
	local boardW, boardH = 6.0, 2.6
	local timber = Build.vary(TIMBER, rng, 0.01, 0.03, 0.04)
	-- Posts (behind the board) on stone footings, with ball finials.
	for _, sx in { -3.3, 3.3 } do
		Build.cylinder({ Name = "Footing", Height = 0.3, Diameter = 1.2, CFrame = base * CFrame.new(sx, 0.15, 0.45), Material = Enum.Material.Limestone, Color = Build.vary(ROCK, rng, 0.01, 0.04, 0.05), decor = true, Parent = sign })
		local post = Build.cylinder({ Name = "SignPost", Height = 5.2, Diameter = 0.6, CFrame = base * CFrame.new(sx, 2.6, 0.45), Material = Enum.Material.Wood, Color = Build.vary(TIMBER, rng, 0.01, 0.03, 0.04), Parent = sign })
		post.CanQuery = false -- never blocks build-mode raycasts
		Build.ball({ Name = "Finial", Diameter = 0.82, CFrame = base * CFrame.new(sx, 5.35, 0.45), Material = Enum.Material.Wood, Color = Build.vary(CUT_WOOD, rng, 0.01, 0.03, 0.04), decor = true, Parent = sign })
		bush(sign, base * CFrame.new(sx + (if sx > 0 then 0.9 else -0.9), 0, 0.2), rng, 0.65)
	end
	-- Timber backing (a rounded "pill" one rim wider than the board).
	Build.part({ Name = "Backing", Size = Vector3.new(boardW, boardH + 0.36, 0.2), CFrame = base * CFrame.new(0, boardY, 0.22), Material = Enum.Material.Wood, Color = timber, decor = true, Parent = sign })
	for _, e in { -1, 1 } do
		Build.cylinder({ Name = "BackingEnd", Height = 0.2, Diameter = boardH + 0.36, CFrame = base * CFrame.new(e * boardW / 2, boardY, 0.22) * UPRIGHT_Z, Material = Enum.Material.Wood, Color = timber, decor = true, Parent = sign })
	end
	-- The cream board itself, with rounded ends.
	local board = Build.part({ Name = "Board", Size = Vector3.new(boardW, boardH, 0.3), CFrame = base * CFrame.new(0, boardY, 0), Color = CREAM, Parent = sign })
	board.CanQuery = false
	for _, e in { -1, 1 } do
		Build.cylinder({ Name = "BoardEnd", Height = 0.3, Diameter = boardH, CFrame = base * CFrame.new(e * boardW / 2, boardY, 0) * UPRIGHT_Z, Color = CREAM, decor = true, Parent = sign })
	end
	local title, subtitle = signText(state)
	addSignGui(board, Enum.NormalId.Front, title, subtitle)
	local backing = sign:FindFirstChild("Backing") :: BasePart
	addSignGui(backing, Enum.NormalId.Back, title, subtitle)
	-- A leafy garland with a few blossoms along the top.
	for i = 0, 6 do
		local gx = -boardW / 2 - 0.4 + i * (boardW + 0.8) / 6
		local gy = boardY + boardH / 2 + 0.12 - math.sin(i / 6 * math.pi) * 0.05
		Build.ball({ Name = "Garland", Diameter = rng:NextNumber(0.5, 0.66), CFrame = base * CFrame.new(gx, gy, 0.05), Color = leafColor(rng), decor = true, Parent = sign })
		if i % 2 == 1 then
			Build.ball({ Name = "GarlandBlossom", Diameter = 0.3, CFrame = base * CFrame.new(gx + 0.15, gy + 0.18, -0.2), Color = Build.vary(BLOSSOM, rng, 0.01, 0.04, 0.04), decor = true, Parent = sign })
		end
	end
	-- Wildflowers at the foot.
	for _, fx in { -1.6, 0.2, 1.8 } do
		flowers(sign, base * CFrame.new(fx + rng:NextNumber(-0.3, 0.3), 0, rng:NextNumber(-0.9, -0.5)), rng, 0.9)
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
	-- Share the world's soft finish (Style skips parts it has already styled).
	Style.apply(state.land)
	Style.apply(state.locked)
	if state.sign then
		Style.apply(state.sign)
	end
	setAttributes(state)
end

-------------------------------------------------------------------------------
-- Barn and item models
-------------------------------------------------------------------------------
-- Models from Build.root have their pivot at the base of their Root, so a
-- pivot at plot-local Y puts the model's bottom exactly at that height. The
-- barn always stands on the ground (Y = 0).
local function barnCF(state: PlotState, barn: any): CFrame
	return worldCF(state, barn.x, WorldLayout.GROUND_Y, barn.z, barn.yaw)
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
	local pos = state.info.cframe:PointToWorldSpace(Vector3.new(0, WorldLayout.GROUND_Y + 3, z))
	local inward = -state.info.cframe.LookVector
	return CFrame.lookAt(pos, pos + inward)
end
PlotService.frontSpawnCFrame = function(plotId: number)
	return frontSpawnCFrame(plots[plotId])
end

local function moveCharacter(player: any, cf: CFrame): boolean
	local character = player.Character
	if typeof(character) ~= "Instance" or not character:IsA("Model") then
		return false
	end
	character:PivotTo(cf)
	return true
end

local function moveCharacterHome(player: any)
	local state = plotOf[player]
	if not state then
		return false
	end
	return moveCharacter(player, frontSpawnCFrame(state))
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
-- Heights just above or below the ground snap to it, so bases sit flush and
-- nothing is ever sunk (heights further below are rejected by recordValid).
local function snapHeight(y: number): number
	if y < PlotService.GROUND_SNAP and y >= -1 then
		return 0
	end
	return y
end
PlotService.snapHeight = snapHeight

-- Converts a world CFrame (model pivot = model base) to plot-local x, y, z, yaw.
local function toLocal(state: PlotState, cf: CFrame): (number, number, number, number)
	local l = state.info.cframe:ToObjectSpace(cf)
	return l.X, snapHeight(l.Y), l.Z, normYaw(yawOf(l))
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

-- Where TeleportToShop puts a player (CFrame of the character pivot, 3 studs
-- above the ground, facing the shop), or nil for an unknown shop id.
function PlotService.shopTeleportCFrame(shopId: string): CFrame?
	local up = Vector3.new(0, 3, 0)
	if shopId == "square" then
		local spawn = WorldLayout.SPAWN_CFRAME
		local p = spawn.Position
		local ground = Vector3.new(p.X, WorldLayout.GROUND_Y, p.Z)
		local look = Vector3.new(spawn.LookVector.X, 0, spawn.LookVector.Z)
		if look.Magnitude < 1e-3 then
			look = Vector3.new(0, 0, -1)
		end
		return CFrame.lookAt(ground + up, ground + up + look.Unit)
	end
	local index = nil
	for i, shop in Shops do
		if shop.id == shopId then
			index = i
			break
		end
	end
	if not index then
		return nil
	end
	local market = Workspace:FindFirstChild("Market")
	local spots = market and market:FindFirstChild("ShopSpots")
	local spot = spots and spots:FindFirstChild(shopId)
	if spot and (spot:IsA("BasePart") or spot:IsA("Model")) then
		-- The spot rests on the ground in front of the stall, facing the NPC.
		local spotCF: CFrame, ground: Vector3
		if spot:IsA("BasePart") then
			spotCF = spot.CFrame
			ground = spot.CFrame.Position - Vector3.new(0, spot.Size.Y / 2, 0)
		else
			spotCF = (spot :: Model):GetPivot()
			ground = spotCF.Position
		end
		local look = Vector3.new(spotCF.LookVector.X, 0, spotCF.LookVector.Z)
		if look.Magnitude < 1e-3 then
			look = Vector3.new(-ground.X, 0, -ground.Z)
		end
		if look.Magnitude < 1e-3 then
			look = Vector3.new(0, 0, -1)
		end
		return CFrame.lookAt(ground + up, ground + up + look.Unit)
	end
	-- Fallback: a point on the market lane, spread round the ring by shop order,
	-- facing the middle of the market.
	local angle = (index - 1) / #Shops * math.pi * 2
	local c = WorldLayout.MARKET_CENTER
	local r = WorldLayout.MARKET_RADIUS
	local ground = Vector3.new(c.X + math.sin(angle) * r, WorldLayout.GROUND_Y, c.Z + math.cos(angle) * r)
	local target = Vector3.new(c.X, ground.Y, c.Z)
	return CFrame.lookAt(ground + up, target + up)
end

Net.register("TeleportToShop", function(player, payload)
	local shopId = Net.check.string(payload.shopId, 32)
	if not shopId then
		return Net.fail("Bad request.")
	end
	local cf = PlotService.shopTeleportCFrame(shopId)
	if not cf then
		return Net.fail("That shop doesn't exist.")
	end
	if not moveCharacter(player, cf) then
		return Net.fail("You can't travel right now.")
	end
	return { ok = true, noStateChange = true }
end)

return PlotService
