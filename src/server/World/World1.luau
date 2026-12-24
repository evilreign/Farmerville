-- World 1: the hub and the valley, three zones of meadow and three of jungle (shape in
-- Shared/Config/World1Layout.luau, assets in assets/World1). What makes each
-- zone look different is in SCENERY.
--
--   World1.build(parent)  -> writes the terrain and builds parent.World1:
--     Cliffs, Tunnels, Trees, Plants, Rocks, Props, Hub, Gate, Boundary
--
-- WorldBuilder calls this last (it is part of the bake). If a place was baked
-- before World 1 existed, the server builds only this part when it starts.
--
-- Assets that aren't imported yet are left out. The things the game needs to
-- work (the barrier, the edges, a dark opening for every tunnel) are parts and
-- are always there.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Ground = require(Shared.Util.Ground)
local Layout = require(Shared.Config.World1Layout)

local World1 = {}

World1.NAME = "World1"
World1.stats = {} :: { [string]: number }

local SEED = 90417
local TAU = math.pi * 2
local M = Enum.Material
local VOXEL = 4
local CHUNK = 128
local FLOOR_Y = -16

local folders: { [string]: Folder } = {}
local missing: { [string]: boolean } = {}

-------------------------------------------------------------------------------
-- Scenery: one accent per zone on the same meadow or jungle. Asset names are from
-- category World1 unless a category is given. Numbers are how often (trees,
-- bushes) or how many (the rest).
-------------------------------------------------------------------------------
type Prop = {
	name: string,
	count: number,
	r: number, -- room it takes, studs from its middle
	near: number?, -- only this close to the valley's edge, so the middle stays open to run in
	inward: boolean?, -- its front faces the trail
	row: number?, -- built as a run of this many pieces side by side...
	step: number?, -- ...this far apart
	scale: NumberRange?,
}
type Scenery = {
	trees: { [string]: number }, -- on the hills
	shade: { string }, -- single trees on the valley floor
	shadeCount: number,
	bushes: { [string]: number },
	tufts: { [string]: number }, -- low plants all over the floor
	flowers: { string }, -- its own kinds; the rest are the farm world's
	flowerCount: number, -- drifts of flowers
	rocks: { [string]: number },
	rockCount: number,
	props: { Prop },
	acrossTrail: { { name: string, along: number, r: number? } }?, -- stands over the trail, `along` studs in
	paved: boolean?,
}
local SCENERY: { Scenery } = {
	{ -- Clover Meadow: the sunny edge of the farmland
		trees = { W1_Tree_Clover_A = 5, W1_Tree_Clover_B = 4, W1_Tree_Apple = 2, W1_Tree_Sapling = 1 },
		shade = { "W1_Tree_Apple", "W1_Tree_Clover_A" },
		shadeCount = 5,
		bushes = { W1_Bush_Clover = 1 },
		tufts = { W1_CloverPatch = 3, W1_TallGrass = 1, ["Grass/"] = 1 },
		flowers = { "W1_Flowers_Sunflower", "W1_Flowers_CloverBloom", "W1_Flowers_Heather" },
		flowerCount = 25,
		rocks = { W1_RockCluster_A = 1, W1_RockCluster_B = 1 },
		rockCount = 4,
		props = {
			{ name = "W1_Windpump", count = 1, r = 9, near = 30, inward = true },
			{ name = "W1_StoneWall", count = 4, r = 15, near = 40, row = 3, step = 11.6 },
			{ name = "W1_Stile", count = 1, r = 5, near = 40 },
			{ name = "W1_Beehives", count = 3, r = 6, near = 30, inward = true },
			{ name = "W1_HayRick", count = 3, r = 7, near = 40 },
			{ name = "W1_RoundBales", count = 3, r = 7, near = 46 },
			{ name = "W1_Scarecrow", count = 1, r = 5, near = 46, inward = true },
			{ name = "W1_PumpkinPatch", count = 2, r = 7, near = 40 },
			{ name = "W1_WindPennants", count = 2, r = 7, near = 40, inward = true },
			{ name = "W1_Stump", count = 1, r = 5, near = 34 },
		},
	},
	{ -- Willow Brook: ponds, reeds and willows
		trees = { W1_Tree_Willow = 3, W1_Tree_Alder = 5, W1_Tree_Fern = 2, W1_Tree_Clover_B = 1 },
		shade = { "W1_Tree_Willow", "W1_Tree_Alder", "W1_Tree_Fern" },
		shadeCount = 7,
		bushes = { W1_Bush_Fern = 3, W1_Bush_Clover = 1 },
		tufts = { W1_Reeds = 1, ["Grass/"] = 3, W1_CloverPatch = 1 },
		flowers = { "W1_Flowers_Iris", "W1_Flowers_Marigold" },
		flowerCount = 26,
		rocks = { W1_RockCluster_A = 1, W1_RockCluster_B = 1 },
		rockCount = 4,
		props = {
			{ name = "W1_MossyLog", count = 4, r = 8, near = 40 },
			{ name = "W1_HollowLog", count = 1, r = 8, near = 34 },
			{ name = "W1_Stump", count = 1, r = 5, near = 34 },
			{ name = "W1_Snag", count = 2, r = 6, near = 40 },
			{ name = "W1_BigBoulders", count = 1, r = 10, near = 40 },
			{ name = "W1_Mushrooms", count = 1, r = 7, near = 26 },
		},
		acrossTrail = { { name = "W1_WillowArch", along = 200 } },
	},
	{ -- Mossy Ruins: what is left of an old village
		trees = { W1_Tree_Ancient = 3, W1_Tree_Cypress = 4, W1_Tree_Twisted = 3, W1_Tree_Windswept = 1 },
		shade = { "W1_Tree_Ancient", "W1_Tree_Twisted", "W1_Tree_Cypress" },
		shadeCount = 5,
		bushes = { W1_Bush_Ivy = 3, W1_Bush_Fern = 1 },
		tufts = { ["Grass/"] = 3, W1_CloverPatch = 1 },
		flowers = { "W1_Flowers_Foxglove", "W1_Flowers_Windflower", "W1_Flowers_Thistle" },
		flowerCount = 24,
		rocks = { W1_RockCluster_A = 1, W1_RockCluster_B = 1 },
		rockCount = 5,
		props = {
			{ name = "W1_Watchtower", count = 1, r = 14, near = 36, inward = true, scale = NumberRange.new(1, 1) },
			{ name = "W1_StandingStones", count = 2, r = 9, near = 44 },
			{ name = "W1_Column", count = 5, r = 4, near = 44 },
			{ name = "W1_ColumnFallen", count = 3, r = 8, near = 46 },
			{ name = "W1_BalancedRock", count = 1, r = 8, near = 44 },
			{ name = "W1_Cairn", count = 2, r = 5, near = 60 },
			{ name = "W1_RuinSteps", count = 2, r = 9, near = 24, inward = true },
			{ name = "W1_StoneWell", count = 1, r = 7, near = 50 },
			{ name = "W1_Urn", count = 4, r = 3.5, near = 40 },
			{ name = "W1_Mushrooms", count = 1, r = 7, near = 26 },
		},
		acrossTrail = { { name = "W1_RuinArch", along = 190 } },
		paved = true,
	},
	{ -- Palm Thicket: palms and bananas around an explorers' camp
		trees = { W1_Tree_Palm_A = 5, W1_Tree_Palm_B = 3, W1_Tree_Banana = 3, W1_Tree_JungleSapling = 1, W1_Tree_Rubber = 1 },
		shade = { "W1_Tree_Palm_A", "W1_Tree_Palm_B", "W1_Tree_Banana" },
		shadeCount = 7,
		bushes = { W1_Bush_BigLeaf = 3, W1_Bush_JungleFern = 1 },
		tufts = { W1_FernPatch = 2, W1_JungleGrass = 3, ["Grass/"] = 1 },
		flowers = { "W1_Flowers_Hibiscus", "W1_Flowers_BirdOfParadise" },
		flowerCount = 25,
		rocks = { W1_JungleRock_A = 1, W1_JungleRock_B = 1 },
		rockCount = 4,
		props = {
			{ name = "W1_StiltHut", count = 1, r = 13, near = 34, inward = true, scale = NumberRange.new(1, 1) },
			{ name = "W1_BambooFence", count = 4, r = 15, near = 40, row = 3, step = 11.6 },
			{ name = "W1_ExplorerTent", count = 2, r = 9, near = 40, inward = true },
			{ name = "W1_SupplyCrates", count = 3, r = 6, near = 44 },
			{ name = "W1_Hammock", count = 2, r = 8, near = 36, inward = true },
			{ name = "W1_BananaPile", count = 3, r = 5, near = 44 },
			{ name = "W1_VineLog", count = 3, r = 8, near = 40 },
			{ name = "W1_TikiTorch", count = 5, r = 2.5, near = 60 },
		},
	},
	{ -- Lost Lagoon: mangroves, bamboo and still water
		trees = { W1_Tree_Mangrove = 3, W1_Tree_Bamboo = 5, W1_Tree_BambooShort = 2, W1_Tree_Rubber = 3, W1_Tree_JungleSapling = 1 },
		shade = { "W1_Tree_Mangrove", "W1_Tree_Bamboo", "W1_Tree_BambooShort" },
		shadeCount = 6,
		bushes = { W1_Bush_Monstera = 3, W1_Bush_JungleFern = 1, W1_Bush_Bromeliad = 1 },
		tufts = { W1_JungleGrass = 3, W1_FernPatch = 1, ["Grass/"] = 1 },
		flowers = { "W1_Flowers_Heliconia", "W1_Flowers_Ginger", "W1_Flowers_PitcherPlant" },
		flowerCount = 25,
		rocks = { W1_JungleRock_A = 1, W1_JungleRock_B = 1 },
		rockCount = 4,
		props = {
			{ name = "W1_MangroveRoots", count = 5, r = 7, near = 40 },
			{ name = "W1_BambooPipe", count = 2, r = 6, near = 36, inward = true },
			{ name = "W1_VineLog", count = 2, r = 8, near = 40 },
			{ name = "W1_DugoutCanoe", count = 1, r = 8, near = 44 },
			{ name = "W1_TikiTorch", count = 3, r = 2.5, near = 60 },
		},
		acrossTrail = { { name = "W1_VineArch", along = 200, r = 12 } },
	},
	{ -- Sunken Temple: old stone under giant roots
		trees = { W1_Tree_Kapok = 3, W1_Tree_Strangler = 3, W1_Tree_Umbrella = 4, W1_Tree_Flame = 2, W1_Tree_JungleSapling = 1 },
		shade = { "W1_Tree_Umbrella", "W1_Tree_Flame", "W1_Tree_Strangler" },
		shadeCount = 5,
		bushes = { W1_Bush_Croton = 3, W1_Bush_JungleFern = 1, W1_Bush_Bromeliad = 1 },
		tufts = { W1_FernPatch = 3, W1_JungleGrass = 2, ["Grass/"] = 1 },
		flowers = { "W1_Flowers_Orchid", "W1_Flowers_Torch", "W1_Flowers_GiantBloom" },
		flowerCount = 24,
		rocks = { W1_JungleRock_A = 1, W1_JungleRock_B = 1 },
		rockCount = 5,
		props = {
			{ name = "W1_StoneHead", count = 2, r = 8, near = 40, inward = true },
			{ name = "W1_SnakeStatue", count = 2, r = 7, near = 46, inward = true },
			{ name = "W1_StoneIdol", count = 3, r = 5, near = 46, inward = true },
			{ name = "W1_TempleWall", count = 2, r = 15, near = 40, row = 2, step = 13.6 },
			{ name = "W1_TempleColumn", count = 5, r = 4.5, near = 46 },
			{ name = "W1_TempleRubble", count = 3, r = 8, near = 46 },
			{ name = "W1_Brazier", count = 4, r = 3.5, near = 60 },
		},
		acrossTrail = { { name = "W1_TempleArch", along = 190 } },
		paved = true,
	},
}

local function zoneIndex(z: number): number
	for i = #Layout.ZONES, 2, -1 do
		if z < Layout.ZONES[i].top then
			return i
		end
	end
	return 1
end

local function scenery(z: number): Scenery
	return SCENERY[zoneIndex(z)]
end

local function jungle(z: number): boolean
	return Layout.ZONES[zoneIndex(z)].theme == "jungle"
end

-------------------------------------------------------------------------------
-- Terrain (one voxel pass, like World/Terrain.luau)
-------------------------------------------------------------------------------
local function materialAt(x: number, z: number, d: number): Enum.Material
	local r = math.sqrt(x * x + z * z)
	if r < Layout.HUB_PAVED_RADIUS then
		return M.Cobblestone
	end
	local edge = math.noise(x / 9, z / 9, 4.4) * 3
	if z > Layout.BARRIER_Z then
		-- From the paving out to the barrier and back to the portal.
		if math.abs(x) + edge < 8 and z < Layout.PORTAL_CLEAR_RADIUS + 22 then
			return M.Ground
		end
	elseif math.abs(x - Layout.trailX(z)) + edge < 7 and z > Layout.VALLEY_END_Z + 60 then
		-- An old paved road, half grown over, runs through the ruins.
		if scenery(z).paved and math.noise(x / 7, z / 7, 8.8) > -0.18 then
			return M.Cobblestone
		end
		if jungle(z) and math.noise(x / 11, z / 11, 5.5) > 0.1 then
			return M.Mud
		end
		return M.Ground
	end
	if jungle(z) and d < 8 and math.noise(x / 19, z / 19, 6.6) > 0.36 then
		return M.Mud -- bare damp patches under the trees
	end
	if d < -3 and z < Layout.BARRIER_Z and math.noise(x / 38 + 2.2, z / 38, 1.3) > 0.02 then
		return M.Grass -- the only material that grows blades
	end
	return M.LeafyGrass
end

local function buildTerrain()
	local terrain = workspace:FindFirstChildOfClass("Terrain") or (workspace :: any).Terrain
	local reach = Layout.EDGE_WIDTH
	local function down(v: number): number
		return math.floor(v / CHUNK) * CHUNK
	end
	local x0, x1 = down(-Layout.VALLEY_HALF_WIDTH - reach), Layout.VALLEY_HALF_WIDTH + reach
	local z0, z1 = down(Layout.VALLEY_END_Z - reach), Layout.HUB_RADIUS + reach
	local n = CHUNK // VOXEL
	local lastYield = os.clock()
	for cx = x0, x1, CHUNK do
		for cz = z0, z1, CHUNK do
			local heights, mats = {}, {}
			local top = -math.huge
			for i = 1, n do
				for k = 1, n do
					local x, z = cx + (i - 0.5) * VOXEL, cz + (k - 0.5) * VOXEL
					local d = Layout.floorDistance(x, z)
					local idx = (i - 1) * n + k
					if d < reach then
						heights[idx] = Layout.groundHeight(x, z)
						mats[idx] = materialAt(x, z, d)
						top = math.max(top, heights[idx])
					else
						heights[idx] = false
					end
				end
			end
			if top > -math.huge then
				local ceiling = math.ceil((top + 0.01) / VOXEL) * VOXEL + VOXEL
				local ny = (ceiling - FLOOR_Y) // VOXEL
				local mat, occ = table.create(n), table.create(n)
				for i = 1, n do
					mat[i], occ[i] = table.create(ny), table.create(ny)
					for j = 1, ny do
						local mr, or_ = table.create(n, M.Air), table.create(n, 0)
						local y = FLOOR_Y + (j - 1) * VOXEL
						for k = 1, n do
							local h = heights[(i - 1) * n + k]
							if h and y < h then
								mr[k] = mats[(i - 1) * n + k]
								or_[k] = math.clamp((h - y) / VOXEL, 0, 1)
							end
						end
						mat[i][j], occ[i][j] = mr, or_
					end
				end
				local from = Layout.toWorld(cx, FLOOR_Y, cz)
				terrain:WriteVoxels(Region3.new(from, from + Vector3.new(CHUNK, ceiling - FLOOR_Y, CHUNK)), VOXEL, mat, occ)
			end
			if os.clock() - lastYield > 0.2 then
				task.wait()
				lastYield = os.clock()
			end
		end
	end
end

-------------------------------------------------------------------------------
-- Placing things
-------------------------------------------------------------------------------
-- What stands where, so nothing is planted inside something else.
local taken: { { x: number, z: number, r: number } } = {}

local function free(x: number, z: number, r: number): boolean
	for _, t in taken do
		local dx, dz = x - t.x, z - t.z
		if dx * dx + dz * dz < (r + t.r) * (r + t.r) then
			return false
		end
	end
	return true
end

local function take(x: number, z: number, r: number)
	table.insert(taken, { x = x, z = z, r = r })
end

local function groundY(x: number, z: number): number
	local p = Layout.toWorld(x, 0, z)
	return Ground.terrainY(p.X, p.Z) or Layout.groundHeight(x, z)
end

-- Studio can turn a model half round as it imports it. How far this template is
-- turned (radians): measured on the tunnel, whose black opening is in front of
-- its throat, and the same for everything that was imported with it. Models
-- split from a pack are already put right (attribute FrontFixed).
local function importTurn(template: Instance): number
	if template:GetAttribute("FrontFixed") or not (template.Parent and template.Parent.Name == "World1") then
		return 0
	end
	local measure = Assets.get("World1", "W1_CaveMouth")
	local void = measure and measure:FindFirstChild("Void", true)
	local throat = measure and measure:FindFirstChild("Throat", true)
	if not (measure and measure:IsA("Model") and void and throat and void:IsA("BasePart") and throat:IsA("BasePart")) then
		return 0
	end
	local ahead = measure:GetPivot():VectorToObjectSpace(void.Position - throat.Position)
	return -math.round(math.atan2(ahead.X, ahead.Z) / (math.pi / 2)) * (math.pi / 2)
end

-- Models whose Glow part is a fire, and how many flames stand in it.
local FIRES: { [string]: number } = { W1_TikiTorch = 1, W1_Brazier = 1, W1_JungleTemple = 2 }

-- Puts one asset at a local point, turned so its front (+Z) faces `yaw`.
local bringToLife: (Model) -> ()
local lightFires: (Model, number) -> ()

local function put(template: Instance?, folder: string, x: number, z: number, yaw: number, scale: number?, sink: number?): Model?
	if not template then
		return nil
	end
	local at = Layout.toWorld(x, groundY(x, z) - (sink or 0), z)
	local model = Assets.spawn(template, CFrame.new(at) * CFrame.Angles(0, yaw + importTurn(template), 0), scale, folders[folder])
	World1.stats[folder] = (World1.stats[folder] or 0) + 1
	if FIRES[template.Name] then
		lightFires(model, FIRES[template.Name])
	elseif folder == "Props" then
		bringToLife(model)
	end
	return model
end

local SMOKE = "rbxasset://textures/particles/smoke_main.dds"
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local FIRE = "rbxasset://textures/particles/fire_main.dds"

local function lamp(part: BasePart, color: Color3, range: number, brightness: number?)
	local light = Instance.new("PointLight")
	light.Color = color
	light.Range = range
	light.Brightness = brightness or 1
	light.Shadows = false
	light.Parent = part
end

-- Props with moving or glowing parts: the windpump's fan turns, lanterns light up.
function bringToLife(model: Model)
	for _, d in model:GetDescendants() do
		if not d:IsA("BasePart") then
			continue
		end
		if d.Name == "Glow" then
			lamp(d, Color3.fromRGB(255, 206, 134), 16)
		elseif d.Name == "Fan" then
			local fan = Build.model("FanSpin")
			fan.WorldPivot = CFrame.new(d.Position) * model:GetPivot().Rotation
			fan:SetAttribute("SpinAxis", Vector3.zAxis)
			fan:SetAttribute("SpinSpeed", 40)
			fan:AddTag("FV_Spin")
			d.CanCollide = false
			d.Parent = fan
			fan.Parent = model
		end
	end
end

-- Fades in, holds and fades out.
local function fade(shown: number): NumberSequence
	return NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.2, shown),
		NumberSequenceKeypoint.new(0.6, shown),
		NumberSequenceKeypoint.new(1, 1),
	})
end

-- A burning fire: tongues of flame, embers and a little smoke rise from the
-- modelled flame, which the client keeps licking and flickering (tag W1_Fire,
-- client World1.luau).
function lightFires(model: Model, flames: number)
	local glow = model:FindFirstChild("Glow", true)
	if not (glow and glow:IsA("BasePart")) then
		return
	end
	Build.decor(glow)
	-- The part's own axes, tallest-standing first: importers turn meshes round.
	local cf, size = glow.CFrame, glow.Size
	local axes = {
		{ dir = cf.RightVector, length = size.X },
		{ dir = cf.UpVector, length = size.Y },
		{ dir = cf.LookVector, length = size.Z },
	}
	table.sort(axes, function(a, b)
		return math.abs(a.dir.Y) > math.abs(b.dir.Y)
	end)
	local tall = axes[1].length
	local long, short = axes[2], axes[3]
	if long.length < short.length then
		long, short = short, long
	end
	local wide = short.length
	local bottom = glow.Position - Vector3.new(0, tall / 2, 0)
	-- Two flames stand at the two ends of the part.
	local across, out = long.dir, (long.length - wide) / 2
	for i = 1, flames do
		local side = if flames == 1 then 0 else i * 2 - 3
		local source = Build.part({
			Name = "Fire",
			Size = Vector3.new(wide * 0.45, tall * 0.2, wide * 0.45),
			CFrame = CFrame.new(bottom + across * out * side + Vector3.new(0, tall * 0.3, 0)),
			Transparency = 1,
			decor = true,
			Parent = model,
		})
		local fire = Instance.new("ParticleEmitter")
		fire.Name = "Flames"
		fire.Texture = FIRE
		fire.Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, Color3.fromRGB(255, 226, 120)),
			ColorSequenceKeypoint.new(0.5, Color3.fromRGB(255, 148, 44)),
			ColorSequenceKeypoint.new(1, Color3.fromRGB(214, 62, 24)),
		})
		fire.Transparency = fade(0.25)
		fire.Size = NumberSequence.new(wide * 0.75, wide * 0.15)
		fire.Lifetime = NumberRange.new(0.45, 0.85)
		fire.Speed = NumberRange.new(tall * 1.1, tall * 1.7)
		fire.SpreadAngle = Vector2.new(9, 9)
		fire.Rotation = NumberRange.new(-15, 15)
		fire.RotSpeed = NumberRange.new(-50, 50)
		fire.Rate = 16
		fire.LightEmission = 0.8
		fire.LightInfluence = 0
		fire.Parent = source
		local embers = Instance.new("ParticleEmitter")
		embers.Name = "Embers"
		embers.Texture = SPARKLE
		embers.Color = ColorSequence.new(Color3.fromRGB(255, 206, 110), Color3.fromRGB(255, 96, 32))
		embers.Transparency = fade(0)
		embers.Size = NumberSequence.new(0.22, 0.05)
		embers.Lifetime = NumberRange.new(1.2, 2.4)
		embers.Speed = NumberRange.new(2, 4)
		embers.SpreadAngle = Vector2.new(22, 22)
		embers.Acceleration = Vector3.new(0.4, 1, 0)
		embers.Rate = 3
		embers.LightEmission = 1
		embers.LightInfluence = 0
		embers.Parent = source
		local smoke = Instance.new("ParticleEmitter")
		smoke.Name = "Smoke"
		smoke.Texture = SMOKE
		smoke.Color = ColorSequence.new(Color3.fromRGB(120, 112, 108))
		smoke.Transparency = fade(0.86)
		smoke.Size = NumberSequence.new(wide * 0.6, wide * 1.6)
		smoke.Lifetime = NumberRange.new(1.8, 2.8)
		smoke.Speed = NumberRange.new(2.5, 3.5)
		smoke.SpreadAngle = Vector2.new(8, 8)
		smoke.RotSpeed = NumberRange.new(-25, 25)
		smoke.Rate = 2
		smoke.Parent = source
		lamp(source, Color3.fromRGB(255, 160, 70), 18, 1.6)
	end
	glow:AddTag("W1_Fire")
end

local function new(name: string): Instance?
	local t = Assets.get("World1", name)
	if not t then
		missing[name] = true
	end
	return t
end

-- A weighted pick. A name ending in "/" is any asset of that category.
local function choose(from: { [string]: number }, rng: Random): Instance?
	local names, total = {}, 0
	for name, weight in from do
		table.insert(names, name)
		total += weight
	end
	table.sort(names) -- the same every time for the same seed
	local roll = rng:NextNumber() * total
	for i, name in names do
		roll -= from[name]
		if roll <= 0 or i == #names then
			return if string.sub(name, -1) == "/" then Assets.pick(string.sub(name, 1, -2), rng) else new(name)
		end
	end
	return nil
end

-- Yaw that turns an asset's front towards the local direction (dx, dz).
local function facing(dx: number, dz: number): number
	return math.atan2(dx, dz)
end

-------------------------------------------------------------------------------
-- Tunnels
-------------------------------------------------------------------------------

-- The four looks: model, and the colours of its lamps, mist and sparks.
local TUNNEL_LOOKS = {
	A = {
		model = "W1_CaveMouth",
		lamp = Color3.fromRGB(140, 200, 255),
		mist = { Color3.fromRGB(24, 16, 40), Color3.fromRGB(58, 44, 92) },
		motes = Color3.fromRGB(176, 150, 255),
	},
	B = {
		model = "W1_CaveMouth_B",
		lamp = Color3.fromRGB(255, 190, 110),
		mist = { Color3.fromRGB(12, 32, 22), Color3.fromRGB(40, 88, 60) },
		motes = Color3.fromRGB(170, 255, 170),
	},
	C = {
		model = "W1_CaveMouth_C",
		lamp = Color3.fromRGB(255, 176, 84),
		mist = { Color3.fromRGB(8, 34, 36), Color3.fromRGB(30, 96, 92) },
		motes = Color3.fromRGB(120, 255, 226),
	},
	D = {
		model = "W1_CaveMouth_D",
		lamp = Color3.fromRGB(186, 255, 130),
		mist = { Color3.fromRGB(14, 30, 12), Color3.fromRGB(56, 92, 34) },
		motes = Color3.fromRGB(214, 255, 130),
	},
}

local function voidEffects(tunnel: Layout.Tunnel, parent: Instance, rng: Random)
	local look = TUNNEL_LOOKS[tunnel.kind]
	local at = tunnel.void + Vector3.new(0, 7, 0)
	local frame = CFrame.lookAt(at, at + tunnel.inward)
	local source = Build.part({
		Name = "VoidMist",
		Size = Vector3.new(13, 12, 0.4),
		CFrame = frame,
		Transparency = 1,
		decor = true,
		Parent = parent,
	})
	local mist = Instance.new("ParticleEmitter")
	mist.Name = "Mist"
	mist.Texture = SMOKE
	mist.Color = ColorSequence.new(look.mist[1], look.mist[2])
	mist.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.3, 0.72),
		NumberSequenceKeypoint.new(1, 1),
	})
	mist.Size = NumberSequence.new(3, 6)
	mist.Lifetime = NumberRange.new(3, 5)
	mist.Speed = NumberRange.new(0.8, 2)
	mist.RotSpeed = NumberRange.new(-20, 20)
	mist.Rate = 5
	mist.LightInfluence = 0.4
	mist.EmissionDirection = Enum.NormalId.Front
	mist.Parent = source
	local motes = Instance.new("ParticleEmitter")
	motes.Name = "Motes"
	motes.Texture = SPARKLE
	motes.Color = ColorSequence.new(look.motes)
	motes.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.4, 0.25),
		NumberSequenceKeypoint.new(1, 1),
	})
	motes.Size = NumberSequence.new(0.28)
	motes.Lifetime = NumberRange.new(3, 6)
	motes.Speed = NumberRange.new(0.4, 1.4)
	motes.SpreadAngle = Vector2.new(35, 35)
	motes.Rate = 3
	motes.LightEmission = 1
	motes.EmissionDirection = Enum.NormalId.Front
	motes.Parent = source
	-- Two pairs of eyes that blink in the dark (client World1.luau).
	for _ = 1, 2 do
		local eyes = Build.model("Eyes")
		local c = frame * CFrame.new(rng:NextNumber(-4.5, 4.5), rng:NextNumber(-4.5, -1), -0.35)
		for s = -1, 1, 2 do
			Build.cylinder({
				Name = "Eye",
				Height = 0.08,
				Diameter = 0.42,
				CFrame = c * CFrame.new(s * 0.5, 0, 0) * CFrame.Angles(math.pi / 2, 0, 0),
				Material = M.Neon,
				Color = Color3.fromRGB(255, 226, 140),
				Transparency = 1,
				decor = true,
				Parent = eyes,
			})
		end
		eyes:AddTag("W1_Eyes")
		eyes.Parent = parent
	end
end

-- Degrees a second. Negative: the arms trail behind, as if it pulls things in.
local SWIRL_SPEED = -50

local function buildTunnels(rng: Random)
	for _, t in Layout.TUNNELS do
		take(t.x, t.z, 24)
		local template = new(TUNNEL_LOOKS[t.kind].model) or new("W1_CaveMouth")
		local holder: Instance
		local yaw = facing(t.inward.X, t.inward.Z)
		if template then
			local model = put(template, "Tunnels", t.x, t.z, yaw) :: Model
			model.Name = "Tunnel_" .. t.id
			-- Line the opening up with the spot the animals come out of.
			local void = model:FindFirstChild("Void", true)
			if void and void:IsA("BasePart") then
				local off = t.void - void.Position
				model:PivotTo(model:GetPivot() + Vector3.new(off.X, 0, off.Z))
				void.CastShadow = false
			end
			for _, d in model:GetDescendants() do
				if d:IsA("BasePart") and d.Name == "SwirlGlow" then
					Build.decor(d)
					d.Transparency = 0.05 -- above 0 so its soft alpha blends instead of cutting out
					-- A smaller, faster swirl in front of it gives the hole depth.
					local inner = d:Clone()
					inner.Size *= 0.6
					inner.CFrame += t.inward * 0.12
					for _, layer in { { part = d, speed = SWIRL_SPEED }, { part = inner, speed = SWIRL_SPEED * 1.8 } } do
						local spin = Build.model("Swirl")
						spin.WorldPivot = CFrame.new(layer.part.Position)
						layer.part.Parent = spin
						spin:SetAttribute("SpinAxis", t.inward)
						spin:SetAttribute("SpinSpeed", layer.speed)
						spin:AddTag("FV_Spin")
						spin.Parent = model
					end
				elseif d:IsA("BasePart") and d.Name == "Glow" then
					lamp(d, TUNNEL_LOOKS[t.kind].lamp, 14, 0.8)
				end
			end
			holder = model
		else
			local model = Build.model("Tunnel_" .. t.id)
			model:SetAttribute("FV_Object", true)
			local c = CFrame.lookAt(t.void, t.void + t.inward)
			Build.part({ Name = "Void", Size = Vector3.new(16, 16, 1), CFrame = c * CFrame.new(0, 8, 0), Material = M.Neon, Color = Color3.new(0, 0, 0), noShadow = true, Parent = model })
			for s = -1, 1, 2 do
				Build.part({ Name = "Post", Size = Vector3.new(5, 18, 8), CFrame = c * CFrame.new(s * 10.5, 9, 0), Material = M.Limestone, Color = Color3.fromRGB(150, 150, 176), Parent = model })
			end
			Build.part({ Name = "Lintel", Size = Vector3.new(26, 5, 8), CFrame = c * CFrame.new(0, 18.5, 0), Material = M.Limestone, Color = Color3.fromRGB(150, 150, 176), Parent = model })
			model.Parent = folders.Tunnels
			holder = model
		end
		voidEffects(t, holder, rng)
	end
end

-------------------------------------------------------------------------------
-- The walls: cliffs and outcrops, with planted gaps between them
-------------------------------------------------------------------------------
local CLIFFS = { -- the last of each list is the narrowest, for filling up
	meadow = {
		{ name = "W1_Cliff_A", width = 40 },
		{ name = "W1_Cliff_D", width = 36 },
		{ name = "W1_Cliff_B", width = 31 },
		{ name = "W1_Cliff_E", width = 30 },
		{ name = "W1_Cliff_C", width = 48 },
		{ name = "W1_Cliff_F", width = 46 },
		{ name = "W1_Outcrop", width = 23 },
	},
	jungle = {
		{ name = "W1_JungleCliff_A", width = 36 },
		{ name = "W1_JungleCliff_C", width = 46 },
		{ name = "W1_JungleCliff_B", width = 30 },
	},
}
-- Waterfalls in the side walls, where no tunnel is near.
local FALLS = {
	{ name = "W1_WaterfallCliff", zone = 2, side = -1, along = 207, room = 20 },
	{ name = "W1_JungleFalls", zone = 5, side = 1, along = 209, room = 20 },
}

-- One line of cliffs along a run of the edge. `at(s)` gives the local point on
-- the floor's edge at s studs along it and the direction into the open.
local function cliffLine(rng: Random, length: number, at: (number) -> (number, number, number, number), blocked: (number) -> boolean)
	local s = 0
	local last = 0
	while s < length do
		local _, startZ = at(s)
		local list = if jungle(startZ) then CLIFFS.jungle else CLIFFS.meadow
		local pick = rng:NextInteger(1, #list)
		if pick == last then
			pick = pick % #list + 1
		end
		local cliff = list[pick]
		local scale = rng:NextNumber(0.85, 1.1)
		local w = cliff.width * scale
		if s + w > length + 6 then
			cliff = list[#list]
			w = cliff.width * scale
		end
		local mid = s + w / 2
		if blocked(s) or blocked(mid) or blocked(s + w) then
			s += 5
			continue
		end
		last = pick
		local x, z, ix, iz = at(mid)
		local back = if cliff.name == "W1_Outcrop" then 5 else 9
		local cx, cz = x - ix * back, z - iz * back
		-- Sits at floor level: its back is buried in the hill.
		local template = new(cliff.name)
		if template then
			local p = Layout.toWorld(cx, -0.4, cz)
			Assets.spawn(template, CFrame.new(p) * CFrame.Angles(0, facing(ix, iz) + importTurn(template) + rng:NextNumber(-0.12, 0.12), 0), scale, folders.Cliffs)
			World1.stats.Cliffs = (World1.stats.Cliffs or 0) + 1
		end
		take(cx, cz, 9)
		take(cx + iz * w * 0.3, cz - ix * w * 0.3, 8)
		take(cx - iz * w * 0.3, cz + ix * w * 0.3, 8)
		s += w + rng:NextNumber(-2, 5)
	end
end

local function buildCliffs(rng: Random)
	local startZ = Layout.BARRIER_Z - 14
	for side = -1, 1, 2 do
		cliffLine(rng, startZ - Layout.VALLEY_END_Z, function(s)
			local z = startZ - s
			local e = 6
			local slope = (Layout.halfWidth(z - e, side) - Layout.halfWidth(z + e, side)) / (2 * e)
			local n = Vector3.new(-side, 0, -slope).Unit
			return side * Layout.halfWidth(z, side), z, n.X, n.Z
		end, function(s)
			for i = 2, #Layout.ZONES do
				if math.abs(startZ - s - Layout.ZONES[i].top) < 12 then
					return true -- the gate's own rocks stand here
				end
			end
			for _, f in FALLS do
				if f.side == side and math.abs(startZ - s - (Layout.ZONES[f.zone].top - f.along)) < f.room then
					return true
				end
			end
			for _, t in Layout.TUNNELS do
				if t.inward.X == -side and math.abs(startZ - s - t.z) < Layout.TUNNEL_HALF_WIDTH - 1 then
					return true
				end
			end
			return false
		end)
	end
	for _, f in FALLS do
		local z = Layout.ZONES[f.zone].top - f.along
		local x = f.side * (Layout.halfWidth(z, f.side) + 7)
		put(new(f.name), "Cliffs", x, z, facing(-f.side, 0), nil, 0.4)
		take(x, z, 20)
	end
	-- The far end, where the trail comes out at the temple.
	local templeX = Layout.trailX(Layout.VALLEY_END_Z + 60)
	cliffLine(rng, Layout.VALLEY_HALF_WIDTH * 2 - 10, function(s)
		return s - Layout.VALLEY_HALF_WIDTH + 5, Layout.VALLEY_END_Z, 0, 1
	end, function(s)
		return math.abs(s - Layout.VALLEY_HALF_WIDTH + 5 - templeX) < 29
	end)
	put(new("W1_JungleTemple"), "Cliffs", templeX, Layout.VALLEY_END_Z + 2, 0, nil, 0.2)
	take(templeX, Layout.VALLEY_END_Z + 2, 32)
	-- Round the hub, leaving the barrier's side open.
	local gap = 0.62 -- radians each side of north
	local arc = TAU - gap * 2
	cliffLine(rng, arc * Layout.HUB_RADIUS, function(s)
		local a = math.pi + gap + s / Layout.HUB_RADIUS -- 0 = south (+Z), pi = north
		local x, z = math.sin(a), math.cos(a)
		return x * Layout.HUB_RADIUS, z * Layout.HUB_RADIUS, -x, -z
	end, function()
		return false
	end)
end

-------------------------------------------------------------------------------
-- The hub
-------------------------------------------------------------------------------
local function buildHub(rng: Random)
	take(0, 30, Layout.PORTAL_CLEAR_RADIUS)
	take(18, 27, Layout.SELLER_CLEAR_RADIUS)
	take(0, 14, 8)
	take(0, -8, Layout.HUB_PAVED_RADIUS - 6)
	take(0, -34, 14)
	-- Buildings face the middle.
	local function building(name: string, x: number, z: number, scale: number, r: number)
		put(new(name), "Hub", x, z, facing(-x, -z), scale, 0.15)
		take(x, z, r)
	end
	building("W1_Lodge", -31, 5, 1.1, 14)
	building("W1_Lookout", 31, -15, 1, 9)
	put(new("W1_Wagon"), "Hub", 32, 9, 1.25, 1)
	take(32, 9, 9)
	local function old(category: string, name: string, x: number, z: number, yaw: number, scale: number?)
		if free(x, z, 1.5) then
			put(Assets.get(category, name), "Hub", x, z, yaw, scale)
			take(x, z, 2)
		end
	end
	for s = -1, 1, 2 do
		old("Lamps", "Lamp_Post_A", s * 13, -17, 0)
		old("Lamps", "Lamp_Post_A", s * 14, 17, 0)
	end
	old("Props", "Prop_Bench", -17.5, -9, facing(17, 9))
	put(new("W1_Signpost"), "Hub", -14, -31, facing(14, 31))
	take(-14, -31, 3)
	old("Props", "Prop_NoticeBoard", 15, -29, facing(-15, 29))
	old("Props", "Prop_Barrel", -22, -13, 0)
	old("Props", "Prop_Crate_Stack", 24, 3, 0.4)
	for i = 0, 1 do
		put(new("W1_RailFence"), "Hub", -26 + i * 1.5, -22 - i * 10, 1.35)
		take(-26 + i * 1.5, -22 - i * 10, 4)
	end
	for _ = 1, 60 do
		local a, r = rng:NextNumber(0, TAU), rng:NextNumber(22, 43)
		local x, z = math.sin(a) * r, math.cos(a) * r
		if free(x, z, 1.6) and math.abs(x) > 9 then
			local soft = rng:NextNumber() < 0.75
			local t = if soft then Assets.pick("Flowers", rng) else choose(SCENERY[1].bushes, rng)
			if t then
				put(t, "Plants", x, z, rng:NextNumber(0, TAU), if soft then rng:NextNumber(1, 1.4) else rng:NextNumber(0.7, 1))
			end
			take(x, z, if soft then 1.2 else 2.5)
		end
	end
end

-------------------------------------------------------------------------------
-- The barrier and its gate
-------------------------------------------------------------------------------
local function label(face: Enum.NormalId, parent: BasePart, big: string, small: string?, ink: Color3)
	local gui = Instance.new("SurfaceGui")
	gui.Name = "Sign_" .. face.Name
	gui.Face = face
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = 25
	gui.LightInfluence = 0
	local function line(name: string, text: string, y: number, h: number)
		local t = Instance.new("TextLabel")
		t.Name = name
		t.BackgroundTransparency = 1
		t.Position = UDim2.fromScale(0.03, y)
		t.Size = UDim2.fromScale(0.94, h)
		t.Font = Enum.Font.FredokaOne
		t.Text = text
		t.TextScaled = true
		t.TextColor3 = ink
		t.Parent = gui
	end
	line("Title", big, if small then 0.06 else 0.1, if small then 0.56 else 0.8)
	if small then
		line("Subtitle", small, 0.64, 0.28)
	end
	gui.Parent = parent
end

local function buildGate(zone: Layout.Zone)
	local z = zone.top
	local title = "ZONE " .. zone.id
	local gate = put((if zone.theme == "jungle" then new("W1_JungleGate") else nil) or new("W1_ZoneGate"), "Gate", 0, z, 0)
	take(-30, z, 9)
	take(30, z, 9)
	local board = gate and gate:FindFirstChild("Sign", true)
	if gate and board and board:IsA("BasePart") then
		gate.Name = "Gate_" .. zone.id
		for _, d in gate:GetDescendants() do
			if d:IsA("BasePart") and d.Name == "Glow" then
				lamp(d, Color3.fromRGB(255, 214, 150), 18)
			end
		end
		-- The board's front, whatever way the importer turned the mesh: a thin
		-- clear plate just in front of it carries the name.
		local plate = Build.part({
			Name = "NamePlate",
			Size = Vector3.new(15.6, 4, 0.05),
			CFrame = CFrame.new(Layout.toWorld(0, board.Position.Y, z + 1.1)),
			Transparency = 1,
			decor = true,
			Parent = gate,
		})
		label(Enum.NormalId.Back, plate, title, zone.name, Color3.fromRGB(58, 38, 24))
	end

	-- The barrier itself. Solid by default; each player's own client opens it
	-- for them when they may pass, and World1Service checks on the server.
	local holder = Build.model("Barrier")
	holder:SetAttribute("FV_Object", true)
	-- Between zones it reaches into the invisible walls, so there is no gap.
	local width = Layout.BARRIER_WIDTH + (if zone.id > 1 then 4 else 0)
	local barrier = Build.part({
		Name = "Zone" .. zone.id .. "Barrier",
		Size = Vector3.new(width, Layout.BARRIER_HEIGHT, 1),
		CFrame = CFrame.new(Layout.toWorld(0, Layout.BARRIER_HEIGHT / 2, z)),
		Material = M.Glass,
		Color = Color3.fromRGB(176, 226, 255),
		Transparency = 0.82,
		noShadow = true,
		Parent = holder,
	})
	barrier:SetAttribute("Zone", zone.id)
	barrier:AddTag("W1_Barrier")
	-- Clear plates carry the words, so they stay crisp whatever the glass does.
	local function words(side: number, big: string, small: string?)
		local plate = Build.part({
			Name = "Words",
			Size = Vector3.new(24, 7, 0.05),
			CFrame = CFrame.new(Layout.toWorld(0, 6.8, z + side * 0.6)),
			Transparency = 1,
			decor = true,
			Parent = holder,
		})
		label(if side == 1 then Enum.NormalId.Back else Enum.NormalId.Front, plate, big, small, Color3.new(1, 1, 1))
	end
	words(1, title)
	if zone.id == 1 then
		words(-1, "MEADOW GATE", "Bring your animal through here to claim it")
	else
		words(-1, "ZONE " .. zone.id - 1, "This way to the Meadow Gate")
	end
	holder.Parent = folders.Gate
end

-------------------------------------------------------------------------------
-- Planting
-------------------------------------------------------------------------------
-- Something at the waterside, if there is room for it.
local function beside(name: string, x: number, z: number, yaw: number, r: number, scale: number?)
	if free(x, z, r) and Layout.floorDistance(x, z) < -2 then
		put(new(name), "Props", x, z, yaw, scale)
		take(x, z, r)
	end
end

-- Willow Brook's ponds, each with its own company.
local function buildPonds(top: number, rng: Random)
	local pond = new("W1_Pond")
	if not pond then
		return
	end
	for i, spot in { { -51, 105 }, { 50, 172 }, { -46, 268 } } do
		local x, z = spot[1], top - spot[2]
		local inward = if x < 0 then 1 else -1
		put(pond, "Props", x, z, 0)
		if i == 1 then
			beside("W1_Jetty", x + inward * 19, z + 3, facing(-inward, 0), 4)
			beside("W1_Rowboat", x + inward * 21, z - 12, 0.5, 5)
		elseif i == 2 then
			beside("W1_SteppingStones", x + inward * 26, z - 6, math.pi / 2, 4)
			beside("W1_Rowboat", x + inward * 21, z + 10, -0.7, 5)
		else
			beside("W1_Footbridge", x + inward * 26, z, math.pi / 2, 7)
		end
		take(x, z, 17)
		for _ = 1, 9 do
			local a = rng:NextNumber(0, TAU)
			beside("W1_Reeds", x + math.cos(a) * 19.5, z + math.sin(a) * 15.5, rng:NextNumber(0, TAU), 1.8, rng:NextNumber(0.9, 1.3))
		end
		for _ = 1, 2 do
			local a = rng:NextNumber(0, TAU)
			beside("W1_Tree_Willow", x + math.cos(a) * 27, z + math.sin(a) * 25, rng:NextNumber(0, TAU), 7, 0.9)
		end
	end
end

-- The Lost Lagoon's pools.
local function buildLagoons(top: number, rng: Random)
	local lagoon = new("W1_Lagoon")
	if not lagoon then
		return
	end
	for i, spot in { { 48, 102 }, { -53, 168 }, { 47, 318 } } do
		local x, z = spot[1], top - spot[2]
		local inward = if x < 0 then 1 else -1
		put(lagoon, "Props", x, z, 0)
		if i == 1 then
			beside("W1_BambooRaft", x + inward * 24, z - 9, 0.5, 6)
		elseif i == 2 then
			beside("W1_RopeBridge", x + inward * 24, z, math.pi / 2, 8)
		else
			beside("W1_DugoutCanoe", x + inward * 25, z + 8, -0.6, 6)
		end
		take(x, z, 19)
		for _ = 1, 9 do
			local a = rng:NextNumber(0, TAU)
			beside("W1_JungleGrass", x + math.cos(a) * 21.5, z + math.sin(a) * 18, rng:NextNumber(0, TAU), 1.8, rng:NextNumber(0.8, 1.1))
		end
		for _ = 1, 2 do
			local a = rng:NextNumber(0, TAU)
			beside("W1_Tree_Mangrove", x + math.cos(a) * 30, z + math.sin(a) * 27, rng:NextNumber(0, TAU), 7, 0.9)
		end
	end
end

local function plant(rng: Random)
	-- Trees on the hills behind the cliffs, thickest near the rim.
	local want, tries = 86 * #Layout.ZONES, 0
	local count = 0
	while count < want and tries < 3000 * #Layout.ZONES do
		tries += 1
		local x = rng:NextNumber(-Layout.VALLEY_HALF_WIDTH - 70, Layout.VALLEY_HALF_WIDTH + 70)
		local z = rng:NextNumber(Layout.VALLEY_END_Z - 66, Layout.HUB_RADIUS + 66)
		local d = Layout.floorDistance(x, z)
		if d > 23 and d < 68 and free(x, z, 7.4) then
			-- The woods of neighbouring zones run into each other.
			local template = choose(scenery(z + rng:NextNumber(-24, 24)).trees, rng)
			put(template, "Trees", x, z, rng:NextNumber(0, TAU), rng:NextNumber(0.85, 1.2), 0.8)
			take(x, z, 7.4)
			count += 1
		end
	end

	-- Undergrowth on the slopes, so the gaps between the cliffs are green banks.
	count, tries = 0, 0
	while count < 52 * #Layout.ZONES and tries < 3000 * #Layout.ZONES do
		tries += 1
		local x = rng:NextNumber(-Layout.VALLEY_HALF_WIDTH - 24, Layout.VALLEY_HALF_WIDTH + 24)
		local z = rng:NextNumber(Layout.VALLEY_END_Z - 22, Layout.HUB_RADIUS + 22)
		local d = Layout.floorDistance(x, z)
		if d > 7 and d < 23 and free(x, z, 3) then
			put(choose(scenery(z).bushes, rng), "Plants", x, z, rng:NextNumber(0, TAU), rng:NextNumber(1, 1.7), 0.5)
			take(x, z, 3)
			count += 1
		end
	end

	local function spin(): number
		return rng:NextNumber(0, TAU)
	end
	for i, zone in Layout.ZONES do
		local look = SCENERY[i]
		-- Room for a prop on the valley floor: off the trail, clear of the gates
		-- and out of the tunnels' way.
		local function open(x: number, z: number, r: number): boolean
			return Layout.zoneDistance(x, z, zone.id) < -r
				and z < zone.top - 24 - r
				and z > zone.bottom + 18
				and math.abs(x - Layout.trailX(z)) > 9 + r
				and not Layout.inTunnelLane(x, z, r)
				and free(x, z, r)
		end
		local function scatter(n: number, r: number, near: number?, fn: (number, number) -> ())
			local placed = 0
			for _ = 1, n * 60 do
				if placed >= n then
					break
				end
				local x = rng:NextNumber(-Layout.VALLEY_HALF_WIDTH, Layout.VALLEY_HALF_WIDTH)
				local z = rng:NextNumber(zone.bottom, zone.top)
				if open(x, z, r) and (not near or Layout.floorDistance(x, z) > -near - r) then
					fn(x, z)
					take(x, z, r)
					placed += 1
				end
			end
		end

		for _, item in look.acrossTrail or {} do
			local z = zone.top - item.along
			local x = Layout.trailX(z)
			local along = Vector2.new(Layout.trailX(z + 4) - Layout.trailX(z - 4), 8)
			put(new(item.name), "Props", x, z, facing(along.X, along.Y))
			take(x, z, item.r or 19)
		end
		if zone.id == 2 then
			buildPonds(zone.top, rng)
		elseif zone.id == 5 then
			buildLagoons(zone.top, rng)
		end
		for _, prop in look.props do
			local range = prop.scale or NumberRange.new(0.9, 1.1)
			scatter(prop.count, prop.r, prop.near, function(x, z)
				local row = prop.row or 1
				-- A run of pieces follows the valley; the rest face any way they like.
				local yaw = if prop.inward then facing(Layout.trailX(z) - x, 0) + rng:NextNumber(-0.35, 0.35)
					elseif row > 1 then math.pi / 2 + rng:NextNumber(-0.5, 0.5)
					else spin()
				local scale = if row > 1 then 1 else rng:NextNumber(range.Min, range.Max)
				for k = 1, row do
					local off = (k - (row + 1) / 2) * (prop.step or 0)
					put(new(prop.name), "Props", x + math.cos(yaw) * off, z - math.sin(yaw) * off, yaw, scale)
				end
			end)
		end
		scatter(look.shadeCount, 9, 42, function(x, z) -- lone trees for shade
			put(new(look.shade[rng:NextInteger(1, #look.shade)]), "Trees", x, z, spin(), rng:NextNumber(0.75, 0.95))
		end)
		scatter(look.rockCount, 7, 26, function(x, z)
			put(choose(look.rocks, rng), "Rocks", x, z, spin(), rng:NextNumber(0.7, 1.1), 0.3)
		end)
		scatter(28, 3.4, 20, function(x, z)
			put(choose(look.bushes, rng), "Plants", x, z, spin(), rng:NextNumber(0.9, 1.3))
		end)
		-- Flowers in drifts of one kind.
		scatter(look.flowerCount, 4, nil, function(cx, cz)
			local own = if zone.theme == "jungle" or rng:NextNumber() < 0.65 then new(look.flowers[rng:NextInteger(1, #look.flowers)]) else nil
			local kind = own or Assets.pick("Flowers", rng)
			for _ = 1, rng:NextInteger(4, 7) do
				local a, r = spin(), rng:NextNumber(0, 7)
				local x, z = cx + math.cos(a) * r, cz + math.sin(a) * r
				if Layout.floorDistance(x, z) < -2 and math.abs(x - Layout.trailX(z)) > 9 then
					put(kind, "Plants", x, z, spin(), rng:NextNumber(1, 1.5))
				end
			end
		end)
		scatter(80, 1.6, nil, function(x, z)
			local kind = choose(look.tufts, rng)
			local size = if kind and kind.Name == "W1_CloverPatch" then 0.65 else 1
			put(kind, "Plants", x, z, spin(), size * rng:NextNumber(0.9, 1.5))
		end)
	end
end

-------------------------------------------------------------------------------
-- Invisible walls: nobody climbs out, and nobody walks into a tunnel. The
-- animals coming out are moved by the server, so walls don't stop them.
-------------------------------------------------------------------------------
local function buildBoundary()
	local HEIGHT, OUT = 120, 1.5
	local points: { Vector2 } = {}
	local half = Layout.BARRIER_WIDTH / 2
	-- Clockwise from the barrier's west post, round the hub to the east post,
	-- then down the east side of the valley and back up the west side.
	table.insert(points, Vector2.new(-half, Layout.BARRIER_Z))
	local a0 = math.asin((half + 6) / (Layout.HUB_RADIUS + OUT))
	for i = 0, 24 do
		local a = a0 + (TAU - 2 * a0) * i / 24 -- from north-west round by the south
		table.insert(points, Vector2.new(-math.sin(a), -math.cos(a)) * (Layout.HUB_RADIUS + OUT))
	end
	table.insert(points, Vector2.new(half, Layout.BARRIER_Z))
	local steps = math.ceil((Layout.BARRIER_Z - Layout.VALLEY_END_Z) / 13)
	for i = 1, steps do
		local z = Layout.BARRIER_Z + (Layout.VALLEY_END_Z - Layout.BARRIER_Z) * i / steps
		table.insert(points, Vector2.new(Layout.halfWidth(z, 1) + OUT, z - (if i == steps then OUT else 0)))
	end
	for i = steps, 1, -1 do
		local z = Layout.BARRIER_Z + (Layout.VALLEY_END_Z - Layout.BARRIER_Z) * i / steps
		table.insert(points, Vector2.new(-Layout.halfWidth(z, -1) - OUT, z - (if i == steps then OUT else 0)))
	end
	for i, a in points do
		local b = points[i % #points + 1]
		local mid = (a + b) / 2
		local along = b - a
		local at = Layout.toWorld(mid.X, HEIGHT / 2 - 4, mid.Y)
		Build.part({
			Name = "Wall",
			Size = Vector3.new(1, HEIGHT, along.Magnitude + 1),
			CFrame = CFrame.lookAt(at, at + Vector3.new(along.X, 0, along.Y)),
			Transparency = 1,
			noShadow = true,
			Parent = folders.Boundary,
		})
	end
end

-------------------------------------------------------------------------------
function World1.build(parent: Instance?): Folder
	local root = parent or workspace
	local old = root:FindFirstChild(World1.NAME)
	if old then
		old:Destroy()
	end
	table.clear(taken)
	table.clear(missing)
	table.clear(World1.stats)
	local world = Build.folder(World1.NAME)
	for _, name in { "Cliffs", "Tunnels", "Trees", "Plants", "Rocks", "Props", "Hub", "Gate", "Boundary" } do
		folders[name] = Build.folder(name, world)
	end
	buildTerrain()
	task.wait() -- let the terrain settle: things are stood on it with raycasts
	buildTunnels(Random.new(SEED + 1))
	for _, zone in Layout.ZONES do
		buildGate(zone)
	end
	buildCliffs(Random.new(SEED + 2))
	buildHub(Random.new(SEED + 3))
	plant(Random.new(SEED + 4))
	buildBoundary()
	world.Parent = root

	local names = {}
	for name in missing do
		table.insert(names, name)
	end
	if #names > 0 then
		table.sort(names)
		warn("[Farmerville] World 1 is missing assets: import these from assets/World1, then bake again (docs/ASSETS.md): " .. table.concat(names, ", "))
	end
	return world
end

return World1
