-- World 1: the hub and the valley, three zones of meadow, three of jungle
-- and three of savannah (shape in Shared/Config/World1Layout.luau, assets in assets/World1). What makes each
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
-- Scenery: one accent per zone on the same meadow, jungle or savannah. Asset names are from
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
	acrossTrail: { { name: string, along: number, r: number?, scale: number? } }?, -- stands over the trail, `along` studs in; big enough to lead a giraffe under
	paved: boolean?,
	cliffs: string?, -- which of CLIFFS its walls are made of; the theme's own if not given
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
		acrossTrail = { { name = "W1_WillowArch", along = 200, scale = 1.75 } },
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
		acrossTrail = { { name = "W1_VineArch", along = 200, r = 16, scale = 1.65 } },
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
	{ -- Golden Plains: a thatched village in tall gold grass
		trees = { W1_Tree_Acacia_A = 5, W1_Tree_Acacia_B = 4, W1_Tree_Marula = 3, W1_Tree_SavannahSapling = 1 },
		shade = { "W1_Tree_Acacia_A", "W1_Tree_Acacia_B", "W1_Tree_Marula" },
		shadeCount = 6,
		bushes = { W1_Bush_Golden = 3, W1_Bush_Thorn = 2 },
		tufts = { W1_GoldenGrass = 5, W1_OliveGrass = 1, W1_DryPatch = 2 },
		flowers = { "W1_Flowers_LionsEar", "W1_Flowers_SunDaisy", "W1_Flowers_Everlasting" },
		flowerCount = 25,
		rocks = { W1_SavannahRock_A = 1, W1_SavannahRock_B = 1 },
		rockCount = 4,
		props = {
			{ name = "W1_SafariTower", count = 1, r = 12, near = 36, inward = true, scale = NumberRange.new(1, 1) },
			{ name = "W1_KraalFence", count = 3, r = 18, near = 40, row = 3, step = 11.9 },
			{ name = "W1_RoundHut", count = 3, r = 10, near = 40, inward = true },
			{ name = "W1_GrainStore", count = 2, r = 6, near = 44, inward = true },
			{ name = "W1_AcaciaLog", count = 2, r = 9, near = 40 },
			{ name = "W1_TermiteTowers", count = 2, r = 8, near = 44 },
			{ name = "W1_TermiteMound", count = 3, r = 6, near = 50 },
			{ name = "W1_Drums", count = 2, r = 5, near = 46, inward = true },
			{ name = "W1_Gourds", count = 3, r = 5, near = 46 },
			{ name = "W1_HornPost", count = 4, r = 3.5, near = 60, inward = true },
		},
	},
	{ -- Baobab Springs: water holes, giant trees and a safari camp
		trees = { W1_Tree_Baobab = 4, W1_Tree_Fever = 4, W1_Tree_DoumPalm = 3, W1_Tree_BaobabYoung = 2, W1_Tree_Acacia_A = 1 },
		shade = { "W1_Tree_BaobabYoung", "W1_Tree_Fever", "W1_Tree_DoumPalm" },
		shadeCount = 6,
		bushes = { W1_Bush_Spear = 2, W1_Bush_Thorn = 2, W1_Bush_Aloe = 1 },
		tufts = { W1_OliveGrass = 4, W1_GoldenGrass = 2, W1_DryPatch = 1 },
		flowers = { "W1_Flowers_Agapanthus", "W1_Flowers_Crinum" },
		flowerCount = 25,
		rocks = { W1_SavannahRock_A = 1, W1_SavannahRock_B = 1 },
		rockCount = 4,
		props = {
			{ name = "W1_SafariTent", count = 2, r = 11, near = 40, inward = true },
			{ name = "W1_SafariTruck", count = 1, r = 9, near = 44, scale = NumberRange.new(1, 1) },
			{ name = "W1_Campfire", count = 2, r = 7, near = 50 },
			{ name = "W1_SafariTrunks", count = 3, r = 5, near = 44 },
			{ name = "W1_DriftBranch", count = 3, r = 7, near = 44 },
			{ name = "W1_TermiteMound", count = 2, r = 6, near = 50 },
		},
		acrossTrail = { { name = "W1_BaobabArch", along = 215, r = 26 } },
	},
	{ -- Red Rock Ridge: red stone, old paintings and the lion at the end of the valley
		trees = { W1_Tree_Candelabra = 3, W1_Tree_Quiver = 4, W1_Tree_Acacia_Red = 4, W1_Tree_DeadThorn = 2 },
		shade = { "W1_Tree_Quiver", "W1_Tree_Acacia_Red", "W1_Tree_Candelabra" },
		shadeCount = 5,
		bushes = { W1_Bush_Aloe = 3, W1_Bush_Thorn = 1, W1_Bush_Golden = 1 },
		tufts = { W1_RedGrass = 4, W1_GoldenGrass = 1, W1_DryPatch = 2 },
		flowers = { "W1_Flowers_FireLily", "W1_Flowers_DesertRose", "W1_Flowers_Protea" },
		flowerCount = 24,
		rocks = { W1_RedRock = 1 },
		rockCount = 5,
		props = {
			{ name = "W1_RockPainting", count = 2, r = 10, near = 38, inward = true },
			{ name = "W1_BoneRibs", count = 2, r = 9, near = 46 },
			{ name = "W1_RedSpire", count = 2, r = 8, near = 40 },
			{ name = "W1_BalancedRed", count = 2, r = 7, near = 44 },
			{ name = "W1_LionStatue", count = 2, r = 6.5, near = 46, inward = true },
			{ name = "W1_RedRubble", count = 4, r = 7, near = 46 },
			{ name = "W1_SunTotem", count = 4, r = 4.5, near = 46, inward = true },
			{ name = "W1_FireBowl", count = 5, r = 3.2, near = 60 },
		},
		acrossTrail = { { name = "W1_RockArch", along = 185, r = 26 } },
		cliffs = "red",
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

local function theme(z: number): string
	return Layout.ZONES[zoneIndex(z)].theme
end

-- Zones that begin softly: this many studs before and after the gate, plants, trees
-- and rocks of both sides stand mixed, half and half at the gate itself.
local SOFT_START: { [number]: number } = { [7] = 140, [8] = 50, [9] = 70 }

local SAVANNAH = 7 -- the first zone of savannah

-- The scenery to pick from at z, now and then the neighbour's near a soft border.
local function blended(z: number, rng: Random): Scenery
	local here = zoneIndex(z)
	for gate = here, here + 1 do
		local reach = SOFT_START[gate]
		if reach then
			local away = math.abs(z - Layout.ZONES[gate].top)
			if away < reach and rng:NextNumber() < 0.5 * (1 - away / reach) then
				return SCENERY[if gate == here then here - 1 else gate]
			end
		end
	end
	return SCENERY[here]
end

-- Baobab Springs' water holes: { x, studs in from the zone's barrier }.
local HOLES = { { -50, 108 }, { 48, 168 }, { 48, 266 } }

-- The temple closes Zone 6's west side; the trail runs past its steps.
local TEMPLE = { zone = 6, along = 211, setback = 9, room = 33 }

-------------------------------------------------------------------------------
-- Ground colours of the savannah. The jungle's green doesn't stop at a line: from the
-- far half of Zone 6 on it dries out step by step, green, olive, olive gold, gold, and
-- further on the gold turns to red earth. Each step is a terrain material with its
-- own colour (Atmosphere.MATERIAL_COLORS), and noise frays the steps into each other.
-- None of them is Grass, so no blades grow through anything out here.
-------------------------------------------------------------------------------
local DRY = { M.LeafyGrass, M.Snow, M.Salt, M.Sand, M.Concrete, M.Sandstone }
local DRYNESS = { -- { local z, step in DRY }
	{ -2226, 1 },
	{ -2406, 2.6 },
	{ -2530, 4 },
	{ -2780, 4 },
	{ -2890, 3 }, -- greener round the springs
	{ -3090, 3.3 },
	{ -3206, 4.7 },
	{ -3330, 6 },
}

local function drynessAt(x: number, z: number): number
	if z >= DRYNESS[1][1] + 30 then
		return 1
	end
	local step = DRYNESS[#DRYNESS][2]
	for i = 1, #DRYNESS - 1 do
		local a, b = DRYNESS[i], DRYNESS[i + 1]
		if z > b[1] then
			step = a[2] + (b[2] - a[2]) * math.clamp((a[1] - z) / (a[1] - b[1]), 0, 1)
			break
		end
	end
	return step + math.noise(x / 34, z / 34, 12.7) * 1.1 + math.noise(x / 9, z / 9, 21.3) * 0.7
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
		-- Towards the savannah more and more of its stones are gone.
		local worn = math.clamp((Layout.ZONES[SAVANNAH].top + 110 - z) / 100, 0, 1) * 0.6
		if scenery(z).paved and math.noise(x / 7, z / 7, 8.8) > worn - 0.18 then
			return M.Cobblestone
		end
		if theme(z) == "jungle" and math.noise(x / 11, z / 11, 5.5) > 0.1 then
			return M.Mud
		end
		return M.Ground
	end
	if theme(z) == "savannah" then
		if zoneIndex(z) == 8 then
			for _, hole in HOLES do
				local dx, dz = (x - hole[1]) / 25, (z - (Layout.ZONES[8].top - hole[2])) / 20
				if dx * dx + dz * dz + edge * 0.12 < 1 then
					return M.Mud -- trodden by everything that comes to drink
				end
			end
		end
		if d < -4 and math.noise(x / 21, z / 21, 6.6) > 0.44 then
			return M.Ground -- bare dusty patches
		end
		return DRY[math.clamp(math.round(drynessAt(x, z)), 1, #DRY)]
	end
	if theme(z) == "jungle" and d < 8 and math.noise(x / 19, z / 19, 6.6) > 0.36 then
		return M.Mud -- bare damp patches under the trees
	end
	local dry = math.round(drynessAt(x, z))
	if dry > 1 then
		return DRY[math.min(dry, #DRY)]
	end
	local templeZ = Layout.ZONES[TEMPLE.zone].top - TEMPLE.along
	if x < -40 and math.abs(z - templeZ) < TEMPLE.room then
		return M.LeafyGrass -- no blades through the temple's steps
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
local FIRES: { [string]: number } = {
	W1_TikiTorch = 1, W1_Brazier = 1, W1_JungleTemple = 2,
	W1_Campfire = 1, W1_FireBowl = 1, W1_CaveMouth_F = 2, W1_LionRock = 2,
}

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

-- The six looks: model, and the colours of its lamps, mist and sparks.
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
	E = {
		model = "W1_CaveMouth_E",
		lamp = Color3.fromRGB(255, 190, 104),
		mist = { Color3.fromRGB(40, 24, 8), Color3.fromRGB(118, 74, 30) },
		motes = Color3.fromRGB(255, 214, 120),
	},
	F = {
		model = "W1_CaveMouth_F",
		lamp = Color3.fromRGB(255, 140, 84),
		mist = { Color3.fromRGB(38, 12, 10), Color3.fromRGB(112, 42, 30) },
		motes = Color3.fromRGB(255, 150, 100),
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
	savannah = {
		{ name = "W1_SavannahCliff_A", width = 37 },
		{ name = "W1_SavannahCliff_C", width = 47 },
		{ name = "W1_SavannahCliff_B", width = 30 },
	},
	red = {
		{ name = "W1_RedCliff_A", width = 37 },
		{ name = "W1_RedCliff_C", width = 47 },
		{ name = "W1_RedCliff_B", width = 31 },
	},
}
-- Waterfalls in the side walls, where no tunnel is near.
local FALLS = {
	{ name = "W1_WaterfallCliff", zone = 2, side = -1, along = 207, room = 20 },
	{ name = "W1_JungleFalls", zone = 5, side = 1, along = 209, room = 20 },
	{ name = "W1_SavannahFalls", zone = 8, side = -1, along = 210, room = 22 },
}

-- One line of cliffs along a run of the edge. `at(s)` gives the local point on
-- the floor's edge at s studs along it and the direction into the open.
local function cliffLine(rng: Random, length: number, at: (number) -> (number, number, number, number), blocked: (number) -> boolean)
	local s = 0
	local last = 0
	while s < length do
		local _, startZ = at(s)
		local look = blended(startZ, rng)
		local list = CLIFFS[look.cliffs or Layout.ZONES[table.find(SCENERY, look) :: number].theme]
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
	local templeZ = Layout.ZONES[TEMPLE.zone].top - TEMPLE.along
	local function walls(rng: Random, startZ: number, endZ: number, side: number)
		cliffLine(rng, startZ - endZ, function(s)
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
			if side == -1 and math.abs(startZ - s - templeZ) < TEMPLE.room then
				return true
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
	local savannah = Layout.ZONES[SAVANNAH].top
	for side = -1, 1, 2 do
		walls(rng, Layout.BARRIER_Z - 14, savannah, side)
	end
	for side = -1, 1, 2 do
		walls(rng, savannah, Layout.VALLEY_END_Z, side)
	end
	local templeX = -Layout.halfWidth(templeZ, -1) - TEMPLE.setback
	-- Level with the valley floor, though the hill begins under its back.
	put(new("W1_JungleTemple"), "Cliffs", templeX, templeZ, facing(1, 0), nil, Layout.groundHeight(templeX, templeZ) + 0.2)
	take(templeX, templeZ, 32)
	for _, f in FALLS do
		local z = Layout.ZONES[f.zone].top - f.along
		local x = f.side * (Layout.halfWidth(z, f.side) + 7)
		put(new(f.name), "Cliffs", x, z, facing(-f.side, 0), nil, 0.4)
		take(x, z, 20)
	end
	-- The far end, where the trail comes out at the great lion.
	local endX = Layout.trailX(Layout.VALLEY_END_Z + 60)
	cliffLine(rng, Layout.VALLEY_HALF_WIDTH * 2 - 10, function(s)
		return s - Layout.VALLEY_HALF_WIDTH + 5, Layout.VALLEY_END_Z, 0, 1
	end, function(s)
		return math.abs(s - Layout.VALLEY_HALF_WIDTH + 5 - endX) < 30
	end)
	put(new("W1_LionRock"), "Cliffs", endX, Layout.VALLEY_END_Z + 2, 0, nil, 0.2)
	take(endX, Layout.VALLEY_END_Z + 2, 33)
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
	-- (No notice board here any more: it stood right in front of the Zone 1
	-- ticket booth, owner's request. WorldBuilder.ensureWorld1 clears it from
	-- older bakes.)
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

local GATES: { [string]: string } = { jungle = "W1_JungleGate", savannah = "W1_SavannahGate" }

local function buildGate(zone: Layout.Zone)
	local z = zone.top
	local title = "ZONE " .. zone.id
	local gate = put((GATES[zone.theme] and new(GATES[zone.theme])) or new("W1_ZoneGate"), "Gate", 0, z, 0)
	take(-30, z, 9)
	take(30, z, 9)
	local seller = Layout.SELLERS[zone.id] -- built by Portal.luau
	take(seller.x, seller.z, Layout.SELLER_CLEAR_RADIUS)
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

-- Baobab Springs' water holes, where the animals would come to drink.
local function buildHoles(top: number, rng: Random)
	local water = new("W1_WateringHole")
	if not water then
		return
	end
	local function shore(name: string, x: number, z: number, yaw: number, r: number, scale: number?)
		if math.abs(x - Layout.trailX(z)) > 9 + r then
			beside(name, x, z, yaw, r, scale)
		end
	end
	for i, spot in HOLES do
		local x, z = spot[1], top - spot[2]
		local inward = if x < 0 then 1 else -1
		put(water, "Props", x, z, 0)
		if i == 1 then
			shore("W1_DriftBranch", x, z - 20, 0.6, 6)
		else
			shore("W1_Boardwalk", x, z + (if i == 2 then -20 else 20), if i == 2 then math.pi else 0, 8)
		end
		take(x, z, 19)
		for k = 1, 9 do
			local a = (k + rng:NextNumber(-0.3, 0.3)) * TAU / 9
			shore("W1_Papyrus", x + math.cos(a) * 22, z + math.sin(a) * 18, rng:NextNumber(0, TAU), 1.8, rng:NextNumber(0.7, 1))
		end
		for k = 0, 1 do
			local a = (k + rng:NextNumber(0, 0.6)) * math.pi
			shore("W1_Tree_Fever", x + math.cos(a) * 31, z + math.sin(a) * 27, rng:NextNumber(0, TAU), 7, 0.85)
		end
	end
end

-- The point furthest from everything in `placed`, out of a handful of tries: random,
-- but without the clumps and bald spots that plain chance leaves.
local EVEN_TRIES = 10
type Spots = { { x: number, z: number } }

local function spread(placed: Spots, try: () -> (number?, number?)): (number?, number?)
	local bestX: number?, bestZ: number?
	local best = -1
	for _ = 1, EVEN_TRIES do
		local x, z = try()
		if not (x and z) then
			break
		end
		local nearest = math.huge
		for _, p in placed do
			nearest = math.min(nearest, (p.x - x) ^ 2 + (p.z - z) ^ 2)
		end
		if nearest > best then
			best, bestX, bestZ = nearest, x, z
		end
	end
	if bestX and bestZ then
		table.insert(placed, { x = bestX, z = bestZ })
	end
	return bestX, bestZ
end

-- The hills and slopes on both sides of `zones` zones, from local z `far` up to `near`. Whatever is
-- planted reaches past `far` by the width of its band, so the savannah's begins that much further on.
local function plantHills(rng: Random, zones: number, far: number, near: number, even: boolean)
	local function band(want: number, reach: number, from: number, to: number, r: number, fn: (number, number) -> ())
		local tries = 0
		local placed: Spots = {}
		local function try(): (number?, number?)
			while tries < 3000 * zones * (if even then 6 else 1) do
				tries += 1
				local x = rng:NextNumber(-Layout.VALLEY_HALF_WIDTH - reach - 4, Layout.VALLEY_HALF_WIDTH + reach + 4)
				local z = rng:NextNumber(far - reach, if even then near - reach else near + reach)
				local d = Layout.floorDistance(x, z)
				if d > from and d < to and free(x, z, r) then
					return x, z
				end
			end
			return nil
		end
		for _ = 1, want do
			local x, z
			if even then
				x, z = spread(placed, try)
			else
				x, z = try()
			end
			if not (x and z) then
				break
			end
			fn(x, z)
			take(x, z, r)
		end
	end
	-- Trees behind the cliffs, thickest near the rim. The woods of neighbouring zones run into each other.
	band(86 * zones, 66, 23, 68, 7.4, function(x, z)
		local template = choose(blended(z + rng:NextNumber(-24, 24), rng).trees, rng)
		put(template, "Trees", x, z, rng:NextNumber(0, TAU), rng:NextNumber(0.85, 1.2), 0.8)
	end)
	-- Undergrowth on the slopes, so the gaps between the cliffs are green banks.
	band(52 * zones, 22, 7, 23, 3, function(x, z)
		put(choose(blended(z, rng).bushes, rng), "Plants", x, z, rng:NextNumber(0, TAU), rng:NextNumber(1, 1.7), 0.5)
	end)
end

local function plantZones(rng: Random, first: number, last: number, even: boolean)
	local function spin(): number
		return rng:NextNumber(0, TAU)
	end
	for i = first, last do
		local zone, look = Layout.ZONES[i], SCENERY[i]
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
		local function scatter(n: number, r: number, near: number?, fn: (number, number) -> (), spots: Spots?)
			local tries, limit = 0, n * 60 * (if even then 6 else 1)
			local placed = spots or {}
			local function try(): (number?, number?)
				while tries < limit do
					tries += 1
					local x = rng:NextNumber(-Layout.VALLEY_HALF_WIDTH, Layout.VALLEY_HALF_WIDTH)
					local z = rng:NextNumber(zone.bottom, zone.top)
					if open(x, z, r) and (not near or Layout.floorDistance(x, z) > -near - r) then
						return x, z
					end
				end
				return nil
			end
			for _ = 1, n do
				local x, z
				if even then
					x, z = spread(placed, try)
				else
					x, z = try()
				end
				if not (x and z) then
					break
				end
				fn(x, z)
				take(x, z, r)
			end
		end

		for _, item in look.acrossTrail or {} do
			local z = zone.top - item.along
			local x = Layout.trailX(z)
			local along = Vector2.new(Layout.trailX(z + 4) - Layout.trailX(z - 4), 8)
			put(new(item.name), "Props", x, z, facing(along.X, along.Y), item.scale)
			take(x, z, item.r or 19)
		end
		if zone.id == 2 then
			buildPonds(zone.top, rng)
		elseif zone.id == 5 then
			buildLagoons(zone.top, rng)
		elseif zone.id == 8 then
			buildHoles(zone.top, rng)
		end
		local built: Spots = {} -- props of every kind keep away from each other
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
			end, built)
		end
		scatter(look.shadeCount, 9, 42, function(x, z) -- lone trees for shade
			local shade = blended(z, rng).shade
			put(new(shade[rng:NextInteger(1, #shade)]), "Trees", x, z, spin(), rng:NextNumber(0.75, 0.95))
		end)
		scatter(look.rockCount, 7, 26, function(x, z)
			put(choose(blended(z, rng).rocks, rng), "Rocks", x, z, spin(), rng:NextNumber(0.7, 1.1), 0.3)
		end)
		scatter(28, 3.4, 20, function(x, z)
			put(choose(blended(z, rng).bushes, rng), "Plants", x, z, spin(), rng:NextNumber(0.9, 1.3))
		end)
		-- Flowers in drifts of one kind.
		scatter(look.flowerCount, 4, nil, function(cx, cz)
			local flowers = blended(cz, rng).flowers
			local own = if zone.theme ~= "meadow" or rng:NextNumber() < 0.65 then new(flowers[rng:NextInteger(1, #flowers)]) else nil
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
			local kind = choose(blended(z, rng).tufts, rng)
			local size = if kind and kind.Name == "W1_CloverPatch" then 0.65 else 1
			put(kind, "Plants", x, z, spin(), size * rng:NextNumber(0.9, 1.5))
		end)
	end
end

-- The savannah has its own random numbers, so work on it leaves the zones before it as they are.
local function plant()
	local savannah = Layout.ZONES[SAVANNAH].top
	local rng, rng2 = Random.new(SEED + 4), Random.new(SEED + 5)
	plantHills(rng, SAVANNAH - 1, savannah, Layout.HUB_RADIUS, false)
	plantHills(rng2, #Layout.ZONES - SAVANNAH + 1, Layout.VALLEY_END_Z, savannah, true)
	plantZones(rng, 1, SAVANNAH - 1, false)
	plantZones(rng2, SAVANNAH, #Layout.ZONES, true)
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
	plant()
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
