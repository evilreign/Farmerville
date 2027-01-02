-- PlotService: the farm plots (WorldLayout.PLOTS, 7 of them), their visuals, ownership and every build
-- action (place, fence, move, store, upgrades, enclosure queries).
-- Contract: docs/NETWORK_API.md ("Plots in the workspace" and Actions).
--
-- Plot-local space: plot.cframe from WorldLayout (centre of the claim on the
-- ground, LookVector = out of the plot's front towards its path). Local -Z is
-- the front, +Z the back. Items are saved in this space:
--   { uid, id, x, y, z, yaw, len?, gate? }   barn: { x, z, yaw }
-- gate (fences only) is 1 or -1: the section is a gate and opens towards its +Z or -Z.
-- The core logic works on a data table + a player key, so it can be tested
-- with plain tables standing in for Player objects.

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Config = Shared.Config
local Build = require(Shared.Util.Build)
local Style = require(Shared.Util.Style)
local Ground = require(Shared.Util.Ground)
local Sitting = require(Shared.Util.Sitting)
local Catalog = require(Config.Catalog)
local Feed = require(Config.Feed)
local Places = require(Config.Places)
local Progression = require(Config.Progression)
local WorldLayout = require(Config.WorldLayout)
local Worlds = require(Config.Worlds)
local Shops = require(Config.Shops)
local Models = require(Shared.Models)
local FenceGraph = require(Shared.FenceGraph)
local PenGates = require(Shared.PenGates)
local FarmPens = require(Shared.FarmPens)
local PenWalk = require(Shared.PenWalk)
local PathFaces = require(Shared.PathFaces)
local PathGroup = require(Shared.PathGroup)
local PathLayers = require(Shared.PathLayers)
local PathShape = require(Shared.PathShape)
local PathSurface = require(Shared.Models.PathSurface)
local AnimalNav = require(Shared.AnimalNav)
local BarnGate = require(Shared.BarnGate)
local BarnGrowth = require(Shared.BarnGrowth)
local BarnWalls = require(Shared.BarnWalls)
local TroughSpace = require(Shared.TroughSpace)
local PenGroup = require(Shared.PenGroup)

local LevelService = require(script.Parent.LevelService)
local Net = require(script.Parent.Net)
local PlaceTravel = require(script.Parent.PlaceTravel)
local PlayerData = require(script.Parent.PlayerData)
local TravelService = require(script.Parent.TravelService)
local RideService = require(script.Parent.RideService)
local PlotSign = require(script.Parent.Parent.World.PlotSign)

local PlotService = {}

PlotService.TOLERANCE = 0.25
PlotService.SNAP_DIST = 0.75
PlotService.FENCE_DEPTH = 1.2
PlotService.MIN_GATE = 3 -- the shortest section a player can walk through as a gate
PlotService.BARN_BACK_GAP = 6
PlotService.GROUND_SNAP = 0.15 -- requested heights within this of the ground snap flush to it
PlotService.debugFills = nil :: { any }?
-- Fires (player) whenever something on that player's plot is placed, moved,
-- stored or upgraded, after the change is made.
-- Called with (player, group, motion) when a whole pen moves, after its things and before
-- LayoutChanged: whoever keeps something in a pen takes it along (see PenGroup).
PlotService.penMovers = {} :: { (any, PenGroup.Group, PenGroup.Motion) -> () }
-- Asked with (player) before fences are stored: who lives on that farm, and where?
PlotService.penResidents = {} :: { (any) -> { FarmPens.Resident } }
-- Called with (player) just before a barn grows. The answer is called when the new barn
-- stands there, before LayoutChanged. The saved spots of the animals went along in between.
PlotService.barnGrowers = {} :: { (any) -> () -> () }
PlotService.LayoutChanged = Instance.new("BindableEvent")
local CLAIM = WorldLayout.PLOT_MAX_SIZE
local CLAIM_HALF = CLAIM / 2
local SECTION = Catalog.FENCE_SECTION_LENGTH

-- Palette (docs/ART_STYLE.md v2: soft and painterly)
local TRUNK = Color3.fromRGB(120, 86, 64)
local TIMBER = Color3.fromRGB(176, 128, 86)
local CUT_WOOD = Color3.fromRGB(222, 190, 140)
local CREAM = Color3.fromRGB(244, 236, 214)
local ROCK = Color3.fromRGB(150, 150, 176)
local LAMP = Color3.fromRGB(255, 214, 150)
local LAMP_GLASS = Color3.fromRGB(255, 238, 206)
local LANTERN_METAL = Color3.fromRGB(84, 102, 106) -- soft teal-grey, never black
local FLAG_COLORS = {
	Color3.fromRGB(240, 150, 110),
	Color3.fromRGB(246, 206, 96),
	Color3.fromRGB(120, 176, 214),
	Color3.fromRGB(246, 186, 206),
}

-- The shapes of the paths on the ground, and of those on the barn's loft, in plot-local XZ.
export type Paved = { low: { PathShape.Face }, loft: { PathShape.Face } }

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
	pens: FarmPens.Farm?, -- cached, nil after a change
	laid: { [string]: PathLayers.Laid }?, -- where the paths lay after the last change
	rounded: { [string]: boolean }?, -- the paths with a corner that is round now
	joined: PathShape.Known?, -- what PathShape keeps between changes
	paved: Paved?, -- where paths show, a new table after every change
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

-- Barns always face their plot's gate, which faces the market in the middle.
-- Saves from before this rule can hold a turned barn: turn it back (around its
-- own centre, or onto the default spot if it no longer fits) and carry every
-- saved item inside its footprint along, so pens and troughs stay in place
-- relative to the barn. Returns true if the save was changed.
function PlotService.straightenBarn(data: any): boolean
	local old = data.barn
	if not old or math.abs(normYaw(old.yaw)) < 1e-3 then
		if old then
			old.yaw = 0
		end
		return false
	end
	local tierInfo = barnTierInfo(data)
	local half = landHalf(data.landTier)
	local oldCF = localCFrame(old.x, 0, old.z, old.yaw)
	local function try(new: any): { any }?
		if not barnFits(new, tierInfo, half) then
			return nil
		end
		local delta = localCFrame(new.x, 0, new.z, 0) * oldCF:Inverse()
		local moves = {}
		for _, rec in data.items do
			if insideBarn(old, tierInfo, rec.x, rec.z) then
				local p = delta * Vector3.new(rec.x, rec.y, rec.z)
				local moved = { id = rec.id, x = p.X, y = p.Y, z = p.Z, yaw = normYaw(rec.yaw - old.yaw), len = rec.len }
				if not recordValid(moved, half) then
					return nil
				end
				table.insert(moves, { rec = rec, to = moved })
			end
		end
		return moves
	end
	local target = { x = old.x, z = old.z, yaw = 0 }
	local moves = try(target)
	if not moves then
		target = PlotService.defaultBarn(data)
		moves = try(target)
	end
	if not moves then
		warn("[PlotService] could not straighten a saved barn; leaving it turned")
		return false
	end
	for _, m in moves do
		m.rec.x, m.rec.y, m.rec.z, m.rec.yaw = m.to.x, m.to.y, m.to.z, m.to.yaw
	end
	data.barn = target
	return true
end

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

local function freshUid(taken: (string) -> boolean): string
	for _ = 1, 20 do
		local uid = string.sub(string.gsub(HttpService:GenerateGUID(false), "-", ""), 1, 10)
		if not taken(uid) and uid ~= "barn" then
			return uid
		end
	end
	return tostring(os.clock()) .. tostring(math.random(1, 1e9))
end

-- What changed on a farm when its barn grew: records that went elsewhere, those of them that
-- need a new model, new ones, and the ones that are in the inventory now.
type Growth = { moved: { any }, redrawn: { any }, added: { any }, stored: { any } }

-- Puts everything where the plan says, in the save. What has no room any more goes into the
-- inventory. Never yields, so a save has all of it or nothing.
local function carryOut(data: any, plan: BarnGrowth.Plan): Growth
	local growth: Growth = { moved = {}, redrawn = {}, added = {}, stored = {} }
	local uids: { [string]: boolean } = {}
	for _, rec in data.items do
		uids[rec.uid] = true
	end
	local more: { [string]: { any } } = {}
	for _, new in plan.more do
		local rec = { id = new.id, x = new.x, y = new.y, z = new.z, yaw = normYaw(new.yaw), len = new.len } :: any
		rec.uid = freshUid(function(uid)
			return uids[uid] == true
		end)
		uids[rec.uid] = true
		more[new.after] = more[new.after] or {}
		table.insert(more[new.after], rec)
		table.insert(growth.added, rec)
	end
	local items = {}
	for _, rec in data.items do
		local spot = plan.spots[rec.uid]
		if spot then
			if rec.x ~= spot.x or rec.y ~= spot.y or rec.z ~= spot.z or rec.yaw ~= spot.yaw or rec.len ~= spot.len then
				table.insert(if rec.len ~= spot.len then growth.redrawn else growth.moved, rec)
				rec.x, rec.y, rec.z, rec.yaw, rec.len = spot.x, spot.y, spot.z, normYaw(spot.yaw), spot.len
			end
			table.insert(items, rec)
		else
			table.insert(growth.stored, rec)
			data.inventory[rec.id] = (data.inventory[rec.id] or 0) + 1
			Feed.giveBack(data, rec.feed)
		end
		table.move(more[rec.uid] or {}, 1, #(more[rec.uid] or {}), #items + 1, items)
	end
	data.items = items
	for _, animal in data.animals or {} do
		local placed = animal.placed
		if placed and not placed.loose then
			placed.x, placed.z = plan.carry(placed.x, placed.z, placed.up)
		end
	end
	return growth
end

-- A plan changes nothing yet. If one can't be made the farm still has to load, so then
-- everything stays where it is.
local function planned(make: (...any) -> BarnGrowth.Plan?, ...: any): BarnGrowth.Plan?
	local ok, result = pcall(make, ...)
	if not ok then
		warn("[PlotService] could not work out where things go with the barn:", result)
		return nil
	end
	return result
end

-- Puts a bigger barn in the save where the old one is, pulled inward if it wouldn't
-- fit the land there. What stands in and around the old one goes with its walls, animals
-- too (BarnGrowth). Nil, and nothing changes, if there is no room for the barn.
local function growBarn(data: any, nextTier: any): Growth?
	local half = landHalf(data.landTier)
	local barn = data.barn
	local target = barn
	if not barnFits(barn, nextTier, half) then
		target = nudgeInside(barn, nextTier, half, PlotService.BARN_BACK_GAP)
		if not target or not barnFits(target, nextTier, half) then
			target = nudgeInside(barn, nextTier, half, 0)
		end
		if not target or not barnFits(target, nextTier, half) then
			return nil
		end
	end
	local plan = planned(BarnGrowth.plan, data.items, barn, barnTierInfo(data), target, nextTier, half)
	local growth: Growth = if plan then carryOut(data, plan) else { moved = {}, redrawn = {}, added = {}, stored = {} }
	data.barnTier = nextTier.tier
	data.barn = { x = target.x, z = target.z, yaw = target.yaw }
	return growth
end

-- Barns used to grow over what stood around them, and what was on the loft stayed at the height
-- of the old one. Puts that right in a save. Returns whether anything changed, how many things
-- came out of the barn's way, and how many of those are in the inventory now.
function PlotService.repairBarn(data: any): (boolean, number, number)
	local tierInfo = barnTierInfo(data)
	local sunken = BarnGrowth.sunken(data.items, data.barn, tierInfo)
	for rec, up in sunken do
		rec.y += up
	end
	local plan = planned(BarnGrowth.repair, data.items, data.barn, tierInfo, landHalf(data.landTier))
	local growth = if plan then carryOut(data, plan) else nil
	if not growth then
		return next(sunken) ~= nil, 0, 0
	end
	return true, #growth.moved + #growth.redrawn + #growth.stored, #growth.stored
end

-- Gives a save the land and barn of its rebirths (Progression.tiersAt), if that is
-- more than it has. Returns whether the land grew, and what changed if the barn did.
function PlotService.growForRebirths(data: any): (boolean, Growth?)
	local landTier, barnTier = Progression.tiersAt(data.rebirths, data.landTier, data.barnTier)
	local landGrew = landTier > data.landTier
	data.landTier = landTier
	if barnTier == data.barnTier then
		return landGrew, nil
	end
	local growth = growBarn(data, Progression.BARN_TIERS[barnTier])
	if not growth then
		warn("[PlotService] no room for the barn of", data.rebirths, "rebirths")
	end
	return landGrew, growth
end

-- Fence section ends in plot-local XZ (Vector2 x, z).
local function fenceEnds(rec: any): (Vector2, Vector2)
	local half = (rec.len or SECTION) / 2
	local dx, dz = math.cos(rec.yaw) * half, -math.sin(rec.yaw) * half
	return Vector2.new(rec.x - dx, rec.z - dz), Vector2.new(rec.x + dx, rec.z + dz)
end
PlotService.fenceEnds = fenceEnds

local function newUid(state: PlotState): string
	return freshUid(function(uid)
		return state.records[uid] ~= nil
	end)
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
-- anything above the ground is cleared, the locked remainder is wild Grass
-- (the material that grows blades) with a few soft bare patches, and the
-- unlocked land is LeafyGrass: a mown, blade-free build surface, so grass
-- blades never hide the bottom of a barn, fence or item standing on it.
-- Every slab is one full 4-stud voxel layer (Y -4..0) on the voxel grid, so
-- the rendered surface sits exactly at Y = 0.
local function paintTerrain(state: PlotState, tier: number)
	local cf = state.info.cframe
	local size = Progression.LAND_TIERS[tier].size
	local half = size / 2
	-- Clear gentle meadow swells that would poke up into the plot.
	fillBlock(state, cf * CFrame.new(0, 15, 0), Vector3.new(CLAIM + 4, 30, CLAIM + 4), Enum.Material.Air)
	-- Locked remainder: a 4-stud slab with its top exactly at Y = 0.
	fillBlock(state, cf * CFrame.new(0, -2, 0), Vector3.new(CLAIM, 4, CLAIM), Enum.Material.Grass)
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
	-- Unlocked land: mown, blade-free.
	fillBlock(state, cf * CFrame.new(0, -2, 0), Vector3.new(size, 4, size), Enum.Material.LeafyGrass)
end

-------------------------------------------------------------------------------
-- Small soft props (everything rounded, see docs/ART_STYLE.md)
-------------------------------------------------------------------------------
local UPRIGHT_X = CFrame.Angles(0, 0, math.rad(90)) -- cylinder axis Y -> X
local UPRIGHT_Z = CFrame.Angles(math.rad(90), 0, 0) -- cylinder axis Y -> Z

-- No vegetation, rocks or other assets are placed inside a plot claim: the
-- whole 256 x 256 claim is the owner's (current and future) land.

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
	cyl("LanternCap", 1.2, 0.12, 0.62)
	cyl("LanternCap", 1.3, 0.1, 0.38)
	cyl("LanternKnob", 1.42, 0.14, 0.16)
	local flame = cyl("Flame", 0.55, 0.32, 0.2, { Material = Enum.Material.Neon, Color = LAMP })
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
		end
	end

	local posts = Build.folder("CornerPosts", state.land)
	for _, c in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
		cornerPost(posts, state, c[1] * (half + 0.6), c[2] * (half + 0.6), rng)
	end
end

-- A slim stake with a little triangular pennant and a turned cap.
local function flagStake(parent: Instance, state: PlotState, x: number, z: number, rng: Random, tall: number)
	local base = worldCF(state, x, 0, z, rng:NextNumber(0, math.pi * 2))
	local tilt = CFrame.Angles(math.rad(rng:NextNumber(-3, 3)), 0, math.rad(rng:NextNumber(-3, 3)))
	Build.cylinder({ Name = "Stake", Height = tall, Diameter = 0.3, CFrame = base * tilt * CFrame.new(0, tall / 2, 0), Material = Enum.Material.Wood, Color = Build.vary(CUT_WOOD, rng, 0.01, 0.04, 0.05), Parent = parent })
	Build.cylinder({ Name = "Finial", Height = 0.16, Diameter = 0.42, CFrame = base * tilt * CFrame.new(0, tall + 0.08, 0), Color = Build.vary(CREAM, rng, 0.01, 0.03, 0.03), decor = true, Parent = parent })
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

-- The still-locked ring of the claim stays EMPTY: it is land the owner will
-- expand into, so no bushes, flowers or rocks are scattered there any more
-- (vegetation lives between the plots, see Nature.luau). This only removes a
-- Scatter folder left by older versions.
local function buildLockedScatter(state: PlotState, _tier: number)
	local old = state.locked:FindFirstChild("Scatter")
	if old then
		old:Destroy()
	end
end

-- The plot's name lives on the sign board of its gate (Village builds the
-- gate, "PlotGate_<id>", and writes "Plot <id>" on both faces). Once a player
-- has the plot it says "<name>'s Farm", and goes back to "Plot <id>" when they
-- leave. (The separate owner sign inside the claim is gone, owner's request.)
local function gateSignText(state: PlotState): string
	if state.owner then
		return tostring(state.owner.Name) .. "'s Farm"
	end
	return "Plot " .. state.info.id
end

-- The new gates have carved letters (World/PlotSign.luau). This is for the older ones.
-- Western lettering: "Special Elite", an old printed slab serif. Its numbers are
-- as tall as its capitals and stand on the same line. (Roblox's Antique and
-- Merriweather have old-style numbers, where the 5 in "PLOT 5" hangs below the
-- word.) Dark brown on the cream board with a light inline. A claimed plot reads
-- "<NAME>'S" big on top and "FARM" under it; a free one "PLOT <id>" filling
-- the board. TextScaled keeps the longest names (20 letters) on the board.
local SIGN_FONT = Font.fromEnum(Enum.Font.SpecialElite)
local SIGN_INK = Color3.fromRGB(78, 42, 22)
local SIGN_INLINE = Color3.fromRGB(255, 236, 196)
local SIGN_ACCENT = Color3.fromRGB(150, 52, 32)

local function signLabel(gui: SurfaceGui, name: string, text: string, y: number, h: number, color: Color3)
	local t = Instance.new("TextLabel")
	t.Name = name
	t.BackgroundTransparency = 1
	t.Position = UDim2.fromScale(0, y)
	t.Size = UDim2.fromScale(1, h)
	t.FontFace = SIGN_FONT
	t.Text = text
	t.TextScaled = true -- keep TextWrapped alone: turning it off turns this off too, and the text drops to 8 pixels
	t.TextColor3 = color
	t.TextStrokeColor3 = SIGN_INLINE
	t.TextStrokeTransparency = 0.35
	t.Parent = gui
end

local function writeSign(gui: SurfaceGui, state: PlotState)
	gui:ClearAllChildren()
	-- TextScaled never draws text taller than 100 pixels, so the pixel
	-- density has to stay low for the letters to fill the board: at 24 a
	-- stud, 100 pixels is just over 4 studs, more than the board's height
	-- (at 80 the letters stopped at 1.25 studs, which read as tiny).
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = 24
	gui.MaxDistance = 0 -- always drawn, so it reads from down the path
	local pad = Instance.new("UIPadding")
	pad.PaddingLeft = UDim.new(0.035, 0)
	pad.PaddingRight = UDim.new(0.035, 0)
	pad.PaddingTop = UDim.new(0.05, 0)
	pad.PaddingBottom = UDim.new(0.05, 0)
	pad.Parent = gui
	if state.owner then
		signLabel(gui, "Owner", string.upper(tostring(state.owner.Name)) .. "'S", 0, 0.6, SIGN_INK)
		signLabel(gui, "Farm", "FARM", 0.6, 0.4, SIGN_ACCENT)
	else
		-- a no-break space, so scaling never splits "PLOT" and the number onto two lines
		signLabel(gui, "Plot", "PLOT\u{00A0}" .. state.info.id, 0.04, 0.92, SIGN_INK)
	end
end

local gateBoards: { [number]: BasePart } = {}
local function gateBoard(id: number): BasePart?
	local cached = gateBoards[id]
	if cached and cached.Parent then
		return cached
	end
	local gate = workspace:FindFirstChild("PlotGate_" .. id, true)
	local board = gate and gate:FindFirstChild("PlotSign", true)
	if board and board:IsA("BasePart") then
		gateBoards[id] = board
		return board
	end
	return nil
end

local function updateSign(state: PlotState)
	if state.sign then -- an owner sign left by older versions
		state.sign:Destroy()
		state.sign = nil
	end
	local board = gateBoard(state.info.id)
	if not board then
		return
	end
	board:SetAttribute("SignText", gateSignText(state))
	local gate = board:FindFirstAncestorWhichIsA("Model")
	if gate and PlotSign.write(gate, if state.owner then PlotSign.farm(tostring(state.owner.Name)) else PlotSign.plot(state.info.id)) then
		return -- carved letters
	end
	for _, gui in board:GetChildren() do
		if gui:IsA("SurfaceGui") then
			writeSign(gui, state)
		end
	end
end
PlotService.gateSignText = gateSignText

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
	updateSign(state)
	-- Share the world's soft finish (Style skips parts it has already styled).
	Style.apply(state.land)
	Style.apply(state.locked)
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

-- How far to raise a barn whose pivot is `cf` so that its floors sit on the
-- drawn terrain. The plot is painted flat at Y = 0, but smooth terrain is not
-- drawn exactly on that plane, and a barn left at 0 showed grass through its
-- 0.4-stud floor. Samples a 5 x 5 grid over the footprint and takes the
-- highest surface, so no ground pokes through anywhere; the floors and the
-- foundation reach down below the pivot to close any gap on the low side.
-- 0 when nothing can be measured (offline tests), never more than 3 studs.
PlotService.BARN_MAX_LIFT = 3
function PlotService.barnLift(cf: CFrame, footprint: Vector2): number
	if not Ground.available() then
		return 0
	end
	local top: number? = nil
	for i = 0, 4 do
		for j = 0, 4 do
			local p = cf:PointToWorldSpace(Vector3.new((i / 4 - 0.5) * (footprint.X - 1), 0, (j / 4 - 0.5) * (footprint.Y - 1)))
			local y = Ground.terrainY(p.X, p.Z)
			if y and (top == nil or y > top) then
				top = y
			end
		end
	end
	if top == nil then
		return 0
	end
	return math.clamp((top :: number) - cf.Position.Y, 0, PlotService.BARN_MAX_LIFT)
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
	local cf = barnCF(state, data.barn)
	-- Lift the barn so its floors sit on the ground Roblox actually draws.
	local lift = PlotService.barnLift(cf, Progression.barnFootprint(barnTierInfo(data)))
	model:SetAttribute("GroundLift", lift)
	model:PivotTo(cf + Vector3.new(0, lift, 0))
	for _, d in model:GetDescendants() do
		if d:GetAttribute("FloorLevel") == "Ground" then
			CollectionService:AddTag(d, AnimalNav.FLOOR_TAG)
		elseif d:GetAttribute("FloorLevel") == "Upper" then
			CollectionService:AddTag(d, AnimalNav.UPPER_TAG)
		elseif d.Name == BarnGate.MODEL_NAME and d:IsA("Model") then
			CollectionService:AddTag(d, BarnGate.TAG)
		end
	end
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
		model = Models.buildFence(rec.id, rec.len or SECTION, rec.gate)
		local gate = model:FindFirstChild(BarnGate.MODEL_NAME)
		if gate then
			CollectionService:AddTag(gate, BarnGate.TAG)
		end
	else
		model = Models.build(rec.id)
	end
	model.Name = rec.id
	model:SetAttribute("Uid", rec.uid)
	model:SetAttribute("Curved", rec.curved)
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
		Sitting.clear(m)
		m:PivotTo(recordCF(state, rec))
	end
end

-- Paths of one kind that touch are drawn as one (see PathShape). Where different
-- kinds overlap, the new one shows and the others are cut to fit round it. One that is all
-- covered is lowered out of sight, but only its model: the records keep the ground they were laid on.
-- What stands on a path goes up and down with it, and that is in its record.
local function settlePaths(state: PlotState)
	if not state.data then
		state.laid = nil
		state.paved = nil
		return
	end
	local items = state.data.items
	-- At first the things stand where they were saved.
	local laid, changed
	if state.laid then
		laid, changed = PathLayers.settle(items, state.laid, state.data.barn, barnTierInfo(state.data))
	else
		laid, changed = PathLayers.lay(items, state.data.barn, barnTierInfo(state.data)), {}
	end
	for _, rec in changed do
		syncModel(state, rec)
	end
	local paths, lifts = {}, {}
	for _, rec in items do
		local p, model = laid[rec.uid], state.models[rec.uid]
		if p and model then
			local cf = recordCF(state, rec) + Vector3.new(0, p.lift, 0)
			if (model:GetPivot().Position - cf.Position).Magnitude > 1e-3 then
				model:PivotTo(cf)
			end
			table.insert(paths, rec)
			table.insert(lifts, p.lift)
		end
	end
	state.joined = state.joined or {}
	local shapes = PathShape.join(paths, lifts, state.joined)
	state.rounded = {}
	local paved: Paved = { low = {}, loft = {} }
	for i, rec in paths do
		local shape = shapes[i]
		if shape then
			local size = PathShape.sizeOf(rec.id)
			local list = if laid[rec.uid].floor == "loft" then paved.loft else paved.low
			for _, face in shape.faces or { PathFaces.square(rec.x, rec.z, rec.yaw, size, size) } do
				table.insert(list, face)
			end
			local model = state.models[rec.uid]
			PathSurface.apply(model, rec.id, shape, rec, model:GetPivot())
			state.rounded[rec.uid] = shape.curved ~= nil
		else
			PathSurface.covered(state.models[rec.uid])
		end
	end
	state.laid = laid
	state.paved = paved
end

-- Moved together with what stands on them, as with the barn: settlePaths then only looks at
-- how high they are.
local function pathsMovedAlong(state: PlotState, recs: { any })
	for _, rec in recs do
		local p = state.laid and state.laid[rec.uid]
		if p then
			p.x, p.y, p.z, p.yaw = rec.x, rec.y, rec.z, rec.yaw
		end
	end
end

-- A plot's pens, the barn included (see FarmPens), in plot-local XZ. Worked out
-- once and kept until something on the plot changes.
local function pensOf(state: PlotState): FarmPens.Farm
	local pens = state.pens
	if not pens then
		local segments = {}
		for _, r in state.records do
			local item = Catalog.get(r.id)
			if item.category == "Fence" then
				local a, b = fenceEnds(r)
				table.insert(segments, { id = r.uid, a = a, b = b, tier = item.stats.tier })
			end
		end
		pens = FarmPens.build(segments, state.data and state.data.barn, if state.data then barnTierInfo(state.data) else nil)
		state.pens = pens
	end
	return pens :: FarmPens.Farm
end

-- Turns a fence section into a gate that opens to `side` (1 or -1, see PenGates),
-- or back into plain fence (nil).
local function setGate(state: PlotState, rec: any, side: number?)
	rec.gate = side
	local old = state.models[rec.uid]
	if old then
		old:Destroy()
	end
	spawnItem(state, rec)
end

-- Is there something at this plot-local point that would block a gate?
local function standsAt(state: PlotState, p: Vector2): boolean
	local barn = state.data.barn
	if barn and insideBarn(barn, barnTierInfo(state.data), p.X, p.Y) then
		return true
	end
	for _, rec in state.records do
		local item = Catalog.get(rec.id)
		if item.category ~= "Fence" and item.size.Y > 0.8 and rec.y < 5 then
			if PenWalk.inRectangle(p, rec.x, rec.z, rec.yaw, item.size.X, item.size.Z) then
				return true
			end
		end
	end
	return false
end

-- The gates this plot's closed pens still need, given which sections are gates.
local function missingGates(state: PlotState, isGate: { [string]: any })
	local pens = pensOf(state)
	local options = {
		entrance = Vector2.new(0, -landHalf(state.data.landTier)),
		blocked = function(p: Vector2)
			return standsAt(state, p)
		end,
		fixed = pens.fixed,
		skip = pens.barnFace,
	}
	local missing = PenGates.missing(pens.fences, pens.graph, isGate, options)
	if #pens.inside > 0 then
		-- Fences put up in the barn itself.
		options.skip = nil
		for _, new in PenGates.missing(pens.inside, FenceGraph.build(pens.inside), isGate, options) do
			table.insert(missing, new)
		end
	end
	return missing
end

local function gatesOf(state: PlotState): { [string]: any }
	local gates = {}
	for uid, rec in state.records do
		gates[uid] = rec.gate
	end
	return gates
end

-- The barn's gates that a pen covers stand open for the animals (BarnGateService).
local function holdBarnGates(state: PlotState)
	local open = pensOf(state).open
	for _, gate in (if state.barn then state.barn:GetChildren() else {}) do
		if gate.Name == BarnGate.MODEL_NAME then
			gate:SetAttribute(BarnGate.HELD, open[gate:GetAttribute("Door") :: string] == true)
		end
	end
end

-- Call after any change to what stands on a plot. Every closed pen without a way in
-- gets a gate, which also covers farms from before there were gates.
local function layoutChanged(state: PlotState)
	state.pens = nil
	settlePaths(state)
	if state.owner then
		for _, new in missingGates(state, gatesOf(state)) do
			setGate(state, state.records[new.id], new.side)
		end
		holdBarnGates(state)
		PlotService.LayoutChanged:Fire(state.owner)
	end
end

-- Runs `grow` and then puts the bigger barn on the plot, with all that went along.
local function growOnPlot(state: PlotState, grow: () -> Growth?): Growth?
	local after = {}
	for _, grower in PlotService.barnGrowers do
		table.insert(after, grower(state.owner))
	end
	local growth = grow()
	if not growth then
		return nil
	end
	for _, rec in growth.moved do
		syncModel(state, rec)
	end
	for _, rec in growth.stored do
		despawnItem(state, rec.uid)
	end
	for _, rec in growth.redrawn do
		despawnItem(state, rec.uid)
		spawnItem(state, rec)
	end
	for _, rec in growth.added do
		spawnItem(state, rec)
	end
	state.pens = nil
	state.laid = nil -- everything is at its new height already
	spawnBarn(state)
	for _, done in after do
		done()
	end
	return growth
end

local function tellGrown(player: any, data: any, landGrew: boolean, growth: Growth?)
	local barnGrew = growth ~= nil
	local barn = Progression.BARN_TIERS[data.barnTier].name
	if landGrew and barnGrew then
		Net.notify(player, string.format("Your farm grew with your rebirths! You have more land and a new barn, the %s.", barn), "success")
	elseif landGrew then
		Net.notify(player, "Your farm grew with your rebirths! You have more land.", "success")
	elseif barnGrew then
		Net.notify(player, string.format("Your farm grew with your rebirths! You have a new barn, the %s.", barn), "success")
	end
	local stored = if growth then #growth.stored else 0
	if stored > 0 then
		Net.notify(player, (if stored == 1 then "1 item" else stored .. " items") .. " didn't fit next to your new barn and went back to your inventory.", "info")
	end
end

-- Without a plot nothing happens yet: claim() does it when they get one.
local function rebirthed(player: any)
	local state = plotOf[player]
	if not state then
		return
	end
	local data = state.data
	local landGrew = false
	local growth = growOnPlot(state, function()
		local more, grown = PlotService.growForRebirths(data)
		landGrew = more
		if landGrew then
			refreshLand(state, data.landTier) -- the barn stands on it
		end
		return grown
	end)
	if not landGrew and not growth then
		return
	end
	layoutChanged(state)
	PlayerData.markDirty(player)
	Net.pushState(player)
	tellGrown(player, data, landGrew, growth)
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
	if not Places.holds(Worlds.HOME) then
		folder.Parent = Workspace -- no farms in this place: everyone is without a plot
		return
	end
	-- The sandy strip that used to run under each gate, and the rocks along
	-- it, are gone (owner's request); a world baked before that still has
	-- them, so clear them here.
	for _, d in Workspace:GetDescendants() do
		if (d.Name:match("^Connector_%d+$") and d:IsA("BasePart"))
			or (d.Name == "EdgeRock" and d:GetAttribute("PlotId") ~= nil) then
			d:Destroy()
		end
	end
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
	LevelService.Rebirthed.Event:Connect(rebirthed)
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

-- Teleport CFrames are "3 studs above the intended ground point". The
-- character is stood on the REAL ground there instead: a downward raycast
-- against the terrain finds the visible surface, and the pivot height comes
-- from the character's own rig (HipHeight), so no avatar ends up in the
-- ground. Without a terrain hit (offline tests) the intended point is used.
local function moveCharacter(player: any, cf: CFrame): boolean
	local character = player.Character
	if typeof(character) ~= "Instance" or not character:IsA("Model") then
		return false
	end
	local groundPoint = cf.Position - Vector3.new(0, 3, 0)
	-- Within the farm world a rider stays on, so TravelService.onTeleport, which ends the ride, isn't
	-- told. Animals can't leave it, so from elsewhere nobody rides.
	if TravelService.worldOf(player) == Worlds.HOME and RideService.travel(player, cf.Rotation + groundPoint) then
		return true
	end
	TravelService.leaving(player, Worlds.HOME) -- every spot below is in the farm world
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if humanoid then
		Sitting.standUp(humanoid)
	end
	character:PivotTo(Ground.characterCFrame(character, groundPoint, cf.LookVector))
	return true
end

-- TravelService.loadAhead, also for who sits behind this player on their animal.
local function loadAhead(player: any, position: Vector3): (boolean, string?)
	for _, guest in RideService.guestsOf(player) do
		task.spawn(pcall, function()
			(guest :: any):RequestStreamAroundAsync(position, TravelService.STREAM_TIMEOUT)
		end)
	end
	return TravelService.loadAhead(player, position)
end

-- Who comes from another place for a shop (TeleportToShop) stands there first, not on their farm.
local toShop: { [any]: string } = setmetatable({}, { __mode = "k" }) :: any
local SHOP_SPOT = "shop_"

local function moveCharacterHome(player: any)
	local state = plotOf[player]
	if not state then
		return false
	end
	local shopId = toShop[player]
	toShop[player] = nil
	local shop = if shopId then PlotService.shopTeleportCFrame(shopId) else nil
	if shop then
		return moveCharacter(player, shop)
	end
	return moveCharacter(player, frontSpawnCFrame(state))
end

-- The portal to the farm world brings you to your own farm too.
TravelService.setFarmSpot(function(player: any): CFrame?
	local state = plotOf[player]
	return if state then frontSpawnCFrame(state) - Vector3.new(0, 3, 0) else nil
end)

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
	if not state and not Places.holds(Worlds.HOME) then
		return nil
	elseif not state then
		Net.notify(player, "All farms are taken, but you can still explore!", "info")
		return nil
	end
	local trip = PlaceTravel.arrival(player)
	toShop[player] = if trip and trip.spot then string.match(trip.spot, "^" .. SHOP_SPOT .. "(.+)$") else nil
	state.owner = player
	state.data = data
	plotOf[player] = state
	if not data.barn then
		data.barn = PlotService.defaultBarn(data)
	end
	PlotService.straightenBarn(data)
	local repaired, freed, putAway = PlotService.repairBarn(data)
	if repaired then
		PlayerData.markDirty(player)
	end
	-- For rebirths from before they gave land and barns.
	local landGrew, growth = PlotService.growForRebirths(data)
	if landGrew or growth then
		PlayerData.markDirty(player)
	end
	refreshLand(state, data.landTier)
	spawnBarn(state)
	for _, rec in data.items do
		local ok, err = pcall(spawnItem, state, rec)
		if not ok then
			warn("[PlotService] could not place saved item", rec.id, err)
		end
	end
	layoutChanged(state)
	hookCharacter(player)
	Net.notify(player, string.format("Welcome to your farm on plot %d!", state.info.id), "success")
	if freed > 0 then
		local stored = if putAway == 0 then "" else string.format(" %s to your inventory.", if putAway == 1 then "1 item that didn't fit went back" else putAway .. " items that didn't fit went back")
		Net.notify(player, "Your barn had grown over some of your things, so they were moved out to its walls." .. stored, "info")
	end
	tellGrown(player, data, landGrew, growth)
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
	state.laid = nil
	if state.barn then
		state.barn:Destroy()
		state.barn = nil
	end
	state.owner = nil
	state.data = nil
	state.pens = nil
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
		return nil, "You don't have a farm right now."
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

-- The height of a thing put down at `cf`. The surface of a path is so low that snapHeight takes
-- it for the ground.
local function heightOnPath(state: PlotState, rec: any, cf: CFrame): number
	if rec.y == 0 and state.laid then
		local y = state.info.cframe:PointToObjectSpace(cf.Position).Y
		if PathLayers.standsOn({ id = rec.id, x = rec.x, y = y, z = rec.z, yaw = rec.yaw }, state.laid, state.data.barn, barnTierInfo(state.data)) then
			return y
		end
	end
	return rec.y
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
	if BarnWalls.blocks(data.barn, barnTierInfo(data), rec) then
		return Net.fail(BarnWalls.MESSAGE)
	end
	if TroughSpace.blocks(rec, state.records) then
		return Net.fail(TroughSpace.MESSAGE)
	end
	data.inventory[item.id] -= 1
	if data.inventory[item.id] <= 0 then
		data.inventory[item.id] = nil
	end
	if PathLayers.isPath(rec.id) then
		rec.y = PathLayers.ground(rec, data.items, data.barn, barnTierInfo(data))
		rec.curved = if payload.curved == true then true else nil
	else
		rec.y = heightOnPath(state, rec, cf)
	end
	table.insert(data.items, rec)
	spawnItem(state, rec)
	layoutChanged(state)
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
	-- Otherwise onto the barn's wall (the fence tool aims for it, see FarmPens.snap).
	local barn = state.data.barn
	local wall = if barn then FarmPens.snap(barn, barnTierInfo(state.data), p, PlotService.SNAP_DIST) else nil
	if wall then
		return wall
	end
	-- Or onto the nearest fence body (T-junction).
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
	if data.barn and BarnWalls.blocksRun(data.barn, barnTierInfo(data), a, b) then
		return Net.fail(BarnWalls.MESSAGE)
	end
	local n = math.ceil(length / SECTION - 1e-3)
	local have = data.inventory[item.id] or 0
	if have < n then
		return Net.fail(string.format("You need %d pieces of %s, but you only have %d.", n, item.name, have))
	end
	local dir = (b - a) / length
	local yaw = normYaw(math.atan2(-dir.Y, dir.X))
	local secLen = length / n
	-- Section heights: the client sends the ground height it previewed each
	-- section at (ys, world Y), so the placed fence lands exactly where the
	-- ghost stood. Without them, slope between the two end heights.
	local ys = if type(payload.ys) == "table" and #payload.ys == n then payload.ys else nil
	local plotY = state.info.cframe.Position.Y
	local function sectionY(k: number): number
		local y
		local given = ys and tonumber(ys[k])
		if given and given == given then
			y = given - plotY
		else
			y = la.Y + (lb.Y - la.Y) * ((k - 0.5) / n)
		end
		if y ~= y then
			y = 0
		end
		return math.clamp(y, -1, 6)
	end
	local recs = {}
	for k = 1, n do
		local c = a + dir * (secLen * (k - 0.5))
		local rec = { uid = "", id = item.id, x = c.X, y = sectionY(k), z = c.Y, yaw = yaw, len = secLen }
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
	local before = pensOf(state).yard
	layoutChanged(state)
	return { ok = true, uids = uids, joinedBarn = pensOf(state).yard > before }
end)

local function moveBarn(state: PlotState, cf: CFrame)
	local data = state.data
	local tierInfo = barnTierInfo(data)
	local half = landHalf(data.landTier)
	-- The barn can be moved but never turned: it always faces the gate.
	local x, _, z = toLocal(state, cf)
	local old = data.barn
	local new = { x = x, z = z, yaw = 0 }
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
		elseif BarnWalls.blocks(new, tierInfo, rec) and not BarnWalls.blocks(old, tierInfo, rec) then
			return Net.fail("Something stands where the barn would go. Move it first.")
		end
	end
	data.barn = new
	for _, m in moves do
		m.rec.x, m.rec.y, m.rec.z, m.rec.yaw = m.to.x, m.to.y, m.to.z, m.to.yaw
		syncModel(state, m.rec)
		pathsMovedAlong(state, { m.rec })
	end
	if state.barn then
		local target = barnCF(state, new)
		local lift = PlotService.barnLift(target, Progression.barnFootprint(tierInfo))
		state.barn:SetAttribute("GroundLift", lift)
		state.barn:PivotTo(target + Vector3.new(0, lift, 0))
	end
	layoutChanged(state)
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
		if not Progression.BARN_MOVES then
			return Net.fail("The barn can't be moved.")
		end
		return moveBarn(state, cf)
	end
	local rec = state.records[uid]
	if not rec then
		return Net.fail("That item isn't on your farm.")
	end
	local x, y, z, yaw = toLocal(state, cf)
	local isPath = PathLayers.isPath(rec.id)
	-- Turned where it lies, it keeps its ground (the height it has now is its layer) and its place in the pile.
	local turned = isPath and math.abs(x - rec.x) < 0.01 and math.abs(z - rec.z) < 0.01
	if turned then
		y = rec.y
	end
	local moved = { uid = rec.uid, id = rec.id, x = x, y = y, z = z, yaw = yaw, len = rec.len }
	if not recordValid(moved, landHalf(state.data.landTier)) then
		return Net.fail("That spot is outside your land.")
	end
	if BarnWalls.blocks(state.data.barn, barnTierInfo(state.data), moved) then
		return Net.fail(BarnWalls.MESSAGE)
	end
	if TroughSpace.blocks(moved, state.records, { [uid] = true }) then
		return Net.fail(TroughSpace.MESSAGE)
	end
	rec.x, rec.y, rec.z, rec.yaw = x, y, z, yaw
	if not isPath then
		rec.y = heightOnPath(state, rec, cf)
	elseif not turned then
		-- It goes over other kinds, like a new one.
		removeRecordFromData(state.data, rec.uid)
		rec.y = PathLayers.ground(rec, state.data.items, state.data.barn, barnTierInfo(state.data))
		table.insert(state.data.items, rec)
	end
	syncModel(state, rec)
	layoutChanged(state)
	return { ok = true }
end)

-- Payload { uid, on = boolean }: round corners and bends for one path (PathCurves). `round` in the answer:
-- is there anything to round now? In the middle of a straight path nothing is.
Net.register("SetCurvedPath", function(player, payload)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local uid = Net.check.string(payload.uid)
	local rec = uid and state.records[uid]
	if not rec or type(payload.on) ~= "boolean" or not PathLayers.isPath(rec.id) then
		return Net.fail("Pick one of your path tiles first.")
	end
	if (rec.curved == true) ~= payload.on then
		rec.curved = if payload.on then true else nil
		state.models[rec.uid]:SetAttribute("Curved", rec.curved)
		settlePaths(state)
		PlayerData.markDirty(player)
	end
	return { ok = true, round = state.rounded ~= nil and state.rounded[rec.uid] == true }
end)

-- "Move all": the closed pen that fence `uid` belongs to, with all that is in it. `cframe` is
-- where that fence goes, and the rest goes along. Either all of it moves or nothing.
Net.register("MovePen", function(player, payload)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local uid = Net.check.string(payload.uid)
	local cf = Net.check.cframe(payload.cframe)
	local fence = uid and state.records[uid]
	if not fence or not cf or Catalog.get(fence.id).category ~= "Fence" then
		return Net.fail("That isn't a fence.")
	end
	local group, why = PenGroup.of(pensOf(state), uid)
	if not group then
		return Net.fail(PenGroup.WHY[why])
	end
	local data = state.data
	local barn, tierInfo = data.barn, barnTierInfo(data)
	local x, _, z, yaw = toLocal(state, cf)
	local motion = PenGroup.motion(fence, { x = x, z = z, yaw = yaw })
	local members = PenGroup.members(group, state.records)
	local problem = PenGroup.problem(group, state.records, members, motion, barn, tierInfo, landHalf(data.landTier))
	if problem then
		return Net.fail(problem)
	end
	-- From here on nothing can fail, and nothing waits.
	local heights = PenGroup.heights(members, state.laid or {}, motion, barn, tierInfo)
	local paths, others = {}, {}
	for _, rec in data.items do
		table.insert(if members[rec.uid] and PathLayers.isPath(rec.id) then paths else others, rec)
	end
	data.items = table.move(paths, 1, #paths, #others + 1, others) -- over the ones that are there
	local moved = {}
	for _, rec in members do
		rec.x, rec.z = PenGroup.moved(motion, rec.x, rec.z)
		rec.y, rec.yaw = heights[rec.uid] or rec.y, normYaw(rec.yaw + motion.turn)
		syncModel(state, rec)
		table.insert(moved, rec)
	end
	pathsMovedAlong(state, moved)
	for _, mover in PlotService.penMovers do
		mover(player, group, motion)
	end
	layoutChanged(state)
	return { ok = true, moved = #moved }
end)

-- "Move all" on a path: every tile that hangs together with tile `uid`. `cframe` is where that
-- one goes, and the rest goes along. What stands on them stays. Either all of it moves or nothing.
Net.register("MovePath", function(player, payload)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local uid = Net.check.string(payload.uid)
	local cf = Net.check.cframe(payload.cframe)
	local tile = uid and state.records[uid]
	if not tile or not cf or not PathLayers.isPath(tile.id) then
		return Net.fail("Pick one of your path tiles first.")
	end
	local data = state.data
	local barn, tierInfo = data.barn, barnTierInfo(data)
	local x, _, z, yaw = toLocal(state, cf)
	local motion = PenGroup.motion(tile, { x = x, z = z, yaw = yaw })
	local members = PathGroup.members(state.records, uid)
	local problem = PathGroup.problem(members, motion, barn, tierInfo, landHalf(data.landTier))
	if problem then
		return Net.fail(problem)
	end
	-- They go over the ones that are there, in the order they lay in.
	local paths, others = {}, {}
	for _, rec in data.items do
		table.insert(if members[rec.uid] then paths else others, rec)
	end
	data.items = table.move(paths, 1, #paths, #others + 1, others)
	for _, rec in paths do
		local toX, toZ = PenGroup.moved(motion, rec.x, rec.z)
		rec.y = PathGroup.height(rec, toX, toZ, barn, tierInfo)
		rec.x, rec.z, rec.yaw = toX, toZ, normYaw(rec.yaw + motion.turn)
		syncModel(state, rec)
	end
	layoutChanged(state)
	return { ok = true, moved = #paths }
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
		return Net.fail("The barn can't be stored.")
	end
	local rec = state.records[uid]
	if not rec then
		return Net.fail("That item isn't on your farm.")
	end
	local data = state.data
	removeRecordFromData(data, uid)
	despawnItem(state, uid)
	data.inventory[rec.id] = (data.inventory[rec.id] or 0) + 1
	Feed.giveBack(data, rec.feed)
	layoutChanged(state)
	return { ok = true }
end)

local function residentsOf(player: any): { FarmPens.Resident }
	local all = {}
	for _, ask in PlotService.penResidents do
		for _, one in ask(player) do
			table.insert(all, one)
		end
	end
	return all
end

-- The animals that could get out if fence `uid` was stored, that can't now. Nil when it isn't a
-- fence on this player's farm.
function PlotService.heldBy(player: any, uid: string): { FarmPens.Resident }?
	local state = plotOf[player]
	local fence = state and state.records[uid]
	if not state or not fence or Catalog.get(fence.id).category ~= "Fence" then
		return nil
	end
	local _, free = FarmPens.storable(pensOf(state), uid, residentsOf(player))
	return free
end

-- "Store all": fence `uid` and every fence it hangs together with, gates too. What stands in the
-- pen stays, and so do the fences that still have to hold an animal. Refused when `uid` itself
-- has to. `check`: only says which ones would go. `count`: how many the player was shown.
Net.register("StoreFences", function(player, payload)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local uid = Net.check.string(payload.uid)
	local fence = uid and state.records[uid]
	if not fence or Catalog.get(fence.id).category ~= "Fence" then
		return Net.fail("That isn't a fence.")
	end
	local data = state.data
	local pens, residents = pensOf(state), residentsOf(player)
	local uids, free = FarmPens.storable(pens, uid, residents)
	local group = {}
	for _, one in uids do
		group[one] = true
	end
	local rest, kept = {}, 0
	local hanging = FarmPens.joined(pens.segments, uid)
	for _, segment in pens.segments do
		if not group[segment.id] then
			table.insert(rest, segment)
			kept += if hanging[segment.id] then 1 else 0
		end
	end
	if #free == 0 then
		-- The pens as they will really be.
		local after = FarmPens.build(rest, data.barn, barnTierInfo(data))
		for _, one in residents do
			if FarmPens.strengthAt(pens, one.x, one.z) >= one.tier and FarmPens.strengthAt(after, one.x, one.z) < one.tier then
				table.insert(free, one)
			end
		end
	end
	if #free > 0 then
		local refusal: any = Net.fail(if #free == 1 then "An animal lives in there and could run away. Move it or pick it up first." else string.format("%d animals live in there and could run away. Move them or pick them up first.", #free))
		refusal.animals = #free
		return refusal
	end
	if payload.check == true then
		return { ok = true, noStateChange = true, uids = uids, kept = kept }
	end
	if payload.count ~= nil and payload.count ~= #uids then
		return Net.fail("The fences or animals have changed. Try again.")
	end
	local left = {}
	for _, rec in data.items do
		if group[rec.uid] then
			despawnItem(state, rec.uid)
			data.inventory[rec.id] = (data.inventory[rec.id] or 0) + 1
		else
			table.insert(left, rec)
		end
	end
	data.items = left
	layoutChanged(state)
	return { ok = true, stored = #uids }
end)

-- Land and barns for coins, only while Progression.BY_REBIRTH is false.
local COMES_WITH_REBIRTH = "Your land and barn grow when you rebirth."

Net.register("UpgradeLand", function(player)
	if Progression.BY_REBIRTH then
		return Net.fail(COMES_WITH_REBIRTH)
	end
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
		return Net.needCoins(nextTier.cost - data.coins)
	end
	data.coins -= nextTier.cost
	data.landTier = nextTier.tier
	refreshLand(state, data.landTier)
	layoutChanged(state)
	return { ok = true }
end)

-- The full land size at once, for free (the admin panel). Nil and why if it can't.
function PlotService.maxLand(player: any): (number?, string?)
	local state, err = ownPlot(player)
	if not state then
		return nil, err
	end
	local top = Progression.LAND_TIERS[#Progression.LAND_TIERS]
	if state.data.landTier >= top.tier then
		return nil, "Your land is already at its full size."
	end
	state.data.landTier = top.tier
	refreshLand(state, top.tier)
	layoutChanged(state)
	return top.size, nil
end

Net.register("UpgradeBarn", function(player)
	if Progression.BY_REBIRTH then
		return Net.fail(COMES_WITH_REBIRTH)
	end
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local data = state.data
	local nextTier = Progression.BARN_TIERS[data.barnTier + 1]
	if not nextTier then
		return Net.fail("Your barn is already the biggest it can be.")
	end
	if data.coins < nextTier.cost then
		return Net.needCoins(nextTier.cost - data.coins)
	end
	if data.landTier < nextTier.minLandTier then
		local size = Progression.LAND_TIERS[nextTier.minLandTier].size
		return Net.fail(string.format("Your land has to be %d x %d Ft first.", size / Progression.STUDS_PER_UNIT_SIDE, size / Progression.STUDS_PER_UNIT_SIDE))
	end
	local growth = growOnPlot(state, function()
		return growBarn(data, nextTier)
	end)
	if not growth then
		return Net.fail("There isn't room for a bigger barn here. Move the barn or expand your land.")
	end
	data.coins -= nextTier.cost
	layoutChanged(state)
	tellGrown(player, data, false, growth)
	return { ok = true }
end)

-- All pens on the player's plot (see FarmPens), or nil without a plot.
function PlotService.pensOf(player: any): FarmPens.Farm?
	local state = plotOf[player]
	return if state then pensOf(state) else nil
end

-- Where the paths on the player's plot show, or nil without a plot. The same table until they change.
function PlotService.pathsOf(player: any): Paved?
	local state = plotOf[player]
	return if state then state.paved else nil
end

-- The player's fences { id, a, b }, or an empty list without a plot.
function PlotService.fencesOf(player: any): { any }
	local pens = PlotService.pensOf(player)
	if not pens then
		return {}
	end
	local all = table.clone(pens.fences)
	for _, s in pens.inside do
		table.insert(all, s)
	end
	return all
end

-- The pen around a plot-local point on the player's plot: the barn and the pens
-- joined to it (key BarnPen.KEY), or another closed fence (see FarmPens.at). Nil
-- when the point is in neither. up: the point is on the barn's loft, which goes over its porch.
function PlotService.penAt(player: any, x: number, z: number, up: boolean?): any
	local pens = PlotService.pensOf(player)
	return if pens then FarmPens.at(pens, x, z, up) else nil
end

-- Enclosure info for any fence section in any plot, the plot's player, and the
-- key PlotService.penAt gives that pen (nil when the fence isn't closed).
-- FarmAnimalService adds the space its animals use and answers GetEnclosure.
function PlotService.getEnclosure(uid: string): (any, any, string?)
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
	local result = FarmPens.ofFence(pensOf(state), uid)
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
		if result.strength and result.strength < math.huge then
			lowest = Catalog.fenceOfTier(result.strength) -- a weak fence to a stronger pen lets nothing out
		end
	end
	local area = result.enclosed and result.area or 0
	return {
		ok = true,
		enclosed = result.enclosed,
		units = Progression.areaToUnits(area),
		yardUnits = Progression.areaToUnits(result.yard), -- above 0: joined to the barn, and `units` is all of it
		sections = #result.boundaryIds,
		tier = lowest.stats.tier,
		fenceName = lowest.name,
		supportsRarity = lowest.stats.supportsRarity,
		noStateChange = true,
	}, state.owner, result.key
end

-- Makes a fence section a gate, or a gate plain fence again. A closed pen always
-- keeps at least one way in.
Net.register("SetGate", function(player, payload)
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local uid = Net.check.string(payload.uid)
	local rec = uid and state.records[uid]
	if not rec or Catalog.get(rec.id).category ~= "Fence" or type(payload.gate) ~= "boolean" then
		return Net.fail("That isn't a fence.")
	end
	if payload.gate == (rec.gate ~= nil) then
		return { ok = true }
	end
	if payload.gate then
		if (rec.len or SECTION) < PlotService.MIN_GATE then
			return Net.fail("That piece of fence is too short for a gate.")
		end
		-- Open away from the pen, like the gates that come by themselves.
		local yaw = rec.yaw
		local front = FarmPens.at(pensOf(state), rec.x + math.sin(yaw) * 0.5, rec.z + math.cos(yaw) * 0.5)
		setGate(state, rec, if front then -1 else 1)
	else
		local gates = gatesOf(state)
		gates[uid] = nil
		if #missingGates(state, gates) > 0 then
			return Net.fail("Every pen needs a gate. Add one somewhere else first.")
		end
		setGate(state, rec, nil)
	end
	layoutChanged(state)
	return { ok = true }
end)

-- My Farm and Market from a world in a place of its own.
local function toFarmPlace(player: any, spot: string?): any
	local ok, message = TravelService.travel(player, Worlds.HOME, spot)
	return if ok then { ok = true, noStateChange = true } else Net.fail(message :: string)
end

Net.register("TeleportHome", function(player)
	if not Places.holds(Worlds.HOME) then
		return toFarmPlace(player)
	end
	local state, err = ownPlot(player)
	if not state then
		return Net.fail(err :: string)
	end
	local why = TravelService.blocked(player)
	if why then
		return Net.fail(why)
	end
	local ok, message = loadAhead(player, frontSpawnCFrame(state).Position)
	if not ok then
		return Net.fail(message :: string)
	end
	if not moveCharacterHome(player) then
		return Net.fail("You can't travel right now.")
	end
	return { ok = true, noStateChange = true }
end)

-- "market" lands this far south of the market centre (on the walkway).
PlotService.MARKET_TELEPORT_RADIUS = WorldLayout.MARKET_INNER_RADIUS - 14 -- 44: just inside the entrance arch

-- Where TeleportToShop puts a player (CFrame of the character pivot, 3 studs
-- above the ground, facing the shop), or nil for an unknown shop id.
function PlotService.shopTeleportCFrame(shopId: string): CFrame?
	local up = Vector3.new(0, 3, 0)
	if shopId == "market" then
		-- Straight into the market square: on the south walkway inside the
		-- entrance arch, facing the fountain.
		local c = WorldLayout.MARKET_CENTER
		local ground = Vector3.new(c.X, WorldLayout.GROUND_Y, c.Z + PlotService.MARKET_TELEPORT_RADIUS)
		local target = Vector3.new(c.X, ground.Y, c.Z)
		return CFrame.lookAt(ground + up, target + up)
	end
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
	-- The market lives in workspace.World (built or baked by WorldBuilder);
	-- older layouts put it straight in the workspace.
	local world = Workspace:FindFirstChild("World")
	local market = (world and world:FindFirstChild("Market")) or Workspace:FindFirstChild("Market")
	local spots = market and (market:FindFirstChild("ShopSpots") or market:FindFirstChild("ShopSpots", true))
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
	if not Places.holds(Worlds.HOME) then
		return toFarmPlace(player, SHOP_SPOT .. shopId)
	end
	local cf = PlotService.shopTeleportCFrame(shopId)
	if not cf then
		return Net.fail("That shop doesn't exist.")
	end
	local why = TravelService.blocked(player)
	if why then
		return Net.fail(why)
	end
	local ok, message = loadAhead(player, cf.Position)
	if not ok then
		return Net.fail(message :: string)
	end
	if not moveCharacter(player, cf) then
		return Net.fail("You can't travel right now.")
	end
	return { ok = true, noStateChange = true }
end)

return PlotService
