-- Training.luau
-- Builds the training grounds in the farm world: the strength yard with its
-- three mechanical bulls, and the race track (Shared/Config/TrainingLayout.luau).
--
--   Training.build(world)   called by WorldBuilder (part of the bake)
--   Training.ensure()       server start: adds them (and the ring round the bulls and the arena
--                           round the track) to an older baked world, takes the grass blades
--                           off the ground they stand on, and makes the ring's floor and the
--                           path to the arena dirt
--
-- Output, all in the Folder World.Training. The invisible parts tagged
-- FV_TrainingStation carry the ProximityPrompt that starts a minigame, with
-- the attributes Kind ("strength" or "speed") and Station (which bull). The bulls
-- themselves are built on each player's own screen (client/Training/BullLook),
-- because each player sees the look they own; only their control boxes are here.
-- The minigames themselves are in client/Training.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local BullModels = require(Shared.Training.BullModels)
local BullRing = require(script.Parent.BullRing)
local ChickenArena = require(script.Parent.ChickenArena)
local Ground = require(Shared.Util.Ground)
local Layout = require(Shared.Config.TrainingLayout)
local LongCourse = require(Shared.Training.LongCourse)
local Models = require(Shared.Training.Models)
local RaceSigns = require(Shared.Training.RaceSigns)
local Themes = require(Shared.Training.RaceThemes)

local Training = {}

type Area = { any } -- middle, radius

Training.STATION_TAG = "FV_TrainingStation"
-- What a player with a better race course doesn't see (client/Training/RaceLook).
Training.RACE_LOOK_TAG = "FV_RaceLook"

local function onGround(cf: CFrame, radius: number?): CFrame
	local y = Ground.footprintY(cf, Vector3.zero, radius or 0)
	if y and math.abs(y - cf.Position.Y) < 6 then
		return cf + Vector3.new(0, y - cf.Position.Y, 0)
	end
	return cf
end

local function place(folder: Instance, name: string, cf: CFrame, radius: number?): Model
	local model = Models.spawn(name, onGround(cf, radius), nil, folder)
	model:SetAttribute("FV_NoSnap", true)
	model:SetAttribute("FV_Object", true)
	return model
end

local function station(folder: Instance, kind: string, index: number, cf: CFrame, action: string, object: string)
	local part = Build.part({
		Name = "Station_" .. kind .. "_" .. index,
		Size = Vector3.new(4, 4, 4),
		CFrame = onGround(cf) * CFrame.new(0, 2.5, 0),
		Transparency = 1,
		decor = true,
	})
	part:SetAttribute("Kind", kind)
	part:SetAttribute("Station", index)
	part:SetAttribute("FV_NoSnap", true)
	part:AddTag(Training.STATION_TAG)
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "TrainingPrompt"
	prompt.ActionText = action
	prompt.ObjectText = object
	prompt.MaxActivationDistance = 10
	prompt.RequiresLineOfSight = false
	prompt.Parent = part
	part.Parent = folder
end

local function buildYard(folder: Instance)
	local function put(name: string, cf: CFrame): Model
		local model = BullModels.spawn(name, onGround(cf), nil, folder)
		model:SetAttribute("FV_NoSnap", true)
		model:SetAttribute("FV_Object", true)
		return model
	end
	RaceSigns.write(put("Arch", Layout.STRENGTH_ARCH), "BUCKING BULLS", Color3.fromRGB(74, 44, 28))
	for i, bull in Layout.BULLS do
		put("Console", bull.console)
		station(folder, "strength", i, bull.signUp, "Ride the bull", "Strength training")
	end
	BullRing.build(folder)
end

-- The race course as built here is the first tier's look.
local function raceLook(model: Instance)
	model:AddTag(Training.RACE_LOOK_TAG)
end

local function buildTrack(folder: Instance)
	local arch = place(folder, "ArchSpeed", Layout.trackAt(0) * CFrame.Angles(0, math.pi, 0))
	RaceSigns.write(arch, Themes[1].sign, Themes[1].signColor)
	raceLook(arch)
	local rails = Build.folder("Rails", folder)
	for _, rail in Layout.rails() do
		raceLook(place(rails, "Rail", rail))
	end
	-- Chalk lines between the lanes, and across the start.
	local chalk = Build.model("Chalk", folder)
	chalk:SetAttribute("FV_NoSnap", true)
	chalk:SetAttribute("FV_Object", true)
	raceLook(chalk)
	local function line(cf: CFrame, width: number, length: number)
		Build.part({
			Name = "Chalk",
			Size = Vector3.new(width, 0.06, length),
			CFrame = onGround(cf) + Vector3.new(0, 0.04, 0),
			Color = Color3.fromRGB(240, 232, 212),
			Transparency = 0.25,
			decor = true,
			Parent = chalk,
		})
	end
	for _, lane in { 0.5, 1.5, 2.5 } do
		local count = 50
		for i = 0, count - 1 do
			line(Layout.trackAt(i / count * Layout.TRACK_LENGTH, Layout.laneOffset(lane)), 0.22, 3)
		end
	end
	line(Layout.trackAt(0), Layout.TRACK_WIDTH, 0.8)
	raceLook(place(folder, "Coop", Layout.COOP, 3))
	station(folder, "speed", 1, Layout.RACE_SIGN_UP, "Race the rooster", "Speed training")
	-- Something to look at in the middle.
	local rng = Random.new(77)
	for _ = 1, 26 do
		local spot = Layout.TRACK_CFRAME * Vector3.new(rng:NextNumber(-38, 38), 0, rng:NextNumber(-11, 11))
		local model = Assets.place("Flowers", rng, onGround(CFrame.new(spot)).Position, { scaleRange = NumberRange.new(0.9, 1.3), parent = folder })
		if model then
			raceLook(model)
			model:SetAttribute("FV_NoSnap", true)
		end
	end
end

-- Only the Grass material grows blades, and they stick up through the ground of the
-- upgraded race courses, the bulls' mats and the track round Farmerville that a racer
-- sees. LeafyGrass has the same colour and none. The margin is for the blades at the edge, which lean over.
local BLADE_MARGIN = 6
local ROUTE_MARGIN = 2 -- less beside the racer's track: the farms' own grass goes on there
local ROUTE_PIECE = 48 -- studs of that track looked at together
local VOXEL = 4

local function bladeFree(x: number, z: number): boolean
	if Layout.nearArena(x, z) then
		return true
	end
	local yard = Layout.YARD_CFRAME.Position
	if Vector3.new(x - yard.X, 0, z - yard.Z).Magnitude < Layout.YARD_RADIUS + BLADE_MARGIN then
		return true
	end
	local _, offset = LongCourse.nearest(x, z)
	return math.abs(offset) < Layout.TRACK_WIDTH / 2 + ROUTE_MARGIN
end

-- The floor of the bulls' ring is the same dirt as the paths, and so is the way to the chicken run. It stops a little inside
-- the fence, because the edge of a voxel's material is soft.
local function ringFloor(x: number, z: number): boolean
	local p = Layout.YARD_CFRAME:PointToObjectSpace(Vector3.new(x, 0, z))
	return math.sqrt(p.X * p.X + p.Z * p.Z) < Layout.RING_RADIUS - 1.5 and p.Z > Layout.RING_FRONT - 1
end

-- Returns how many voxels it changed. Works on a baked world too, so no new bake is needed.
function Training.clearBlades(): number
	local terrain = Workspace.Terrain
	local changed = 0
	local areas: { Area } = { { Layout.TRACK_CFRAME.Position, Layout.TRACK_RADIUS + 24 }, { Layout.TRACK_CFRAME * Vector3.new(Layout.ARENA_GATE_X, 0, -92), 24 }, { Layout.YARD_CFRAME.Position, Layout.YARD_RADIUS + 12 } }
	for s = 0, LongCourse.LOOP, ROUTE_PIECE do
		table.insert(areas, { LongCourse.at(s).Position, ROUTE_PIECE / 2 + Layout.TRACK_WIDTH / 2 + ROUTE_MARGIN })
	end
	for _, area in areas do
		local at, reach = area[1] :: Vector3, area[2] :: number
		local x0 = math.floor((at.X - reach) / VOXEL) * VOXEL
		local z0 = math.floor((at.Z - reach) / VOXEL) * VOXEL
		local side = math.ceil(reach * 2 / VOXEL + 1) * VOXEL
		local region = Region3.new(Vector3.new(x0, -8, z0), Vector3.new(x0 + side, 8, z0 + side))
		local mats, occupancy = terrain:ReadVoxels(region, VOXEL)
		local before = changed
		-- ipairs: the array ReadVoxels returns also holds a Size field.
		for i, plane in ipairs(mats) do
			for _, row in ipairs(plane) do
				for k, material in ipairs(row) do
					if material ~= Enum.Material.Grass and material ~= Enum.Material.LeafyGrass then
						continue
					end
					local x, z = x0 + (i - 0.5) * VOXEL, z0 + (k - 0.5) * VOXEL
					if ringFloor(x, z) or Layout.onArenaPath(x, z) then
						row[k] = Enum.Material.Ground
						changed += 1
					elseif material == Enum.Material.Grass and bladeFree(x, z) then
						row[k] = Enum.Material.LeafyGrass
						changed += 1
					end
				end
			end
		end
		if changed > before then
			terrain:WriteVoxels(region, VOXEL, mats, occupancy)
		end
	end
	return changed
end

function Training.build(world: Instance): Folder
	local folder = Build.folder("Training", world)
	buildYard(folder)
	buildTrack(folder)
	ChickenArena.ensure(world)
	return folder
end

-- The bull yard, and what stands outside its fence.
local function yardAreas(): { Area }
	local areas: { Area } = { { Layout.YARD_CFRAME.Position, Layout.YARD_RADIUS } }
	for _, c in Layout.RING_CIRCLES do
		table.insert(areas, { Layout.YARD_CFRAME:PointToWorldSpace(Vector3.new(c[1], 0, c[2])), c[3] })
	end
	return areas
end

local function trackAreas(): { Area }
	local areas: { Area } = {}
	for _, c in Layout.TRACK_CIRCLES do
		table.insert(areas, { Layout.TRACK_CFRAME:PointToWorldSpace(Vector3.new(c[1], 0, c[2])), c[3] - 4 })
	end
	return areas
end

-- Trees, houses and props that an older bake put where the training grounds go.
local function clearOldThings(world: Instance, areas: { Area })
	for _, name in { "Nature", "Village" } do
		local container = world:FindFirstChild(name)
		if container then
			local doomed = {}
			for _, d in container:GetDescendants() do
				if d:IsA("Model") or d:IsA("BasePart") then
					local parent = d.Parent
					if parent and parent:IsA("Folder") then
						local p = d:GetPivot().Position
						for _, area in areas do
							local at, radius = area[1] :: Vector3, area[2] :: number
							if Vector3.new(p.X - at.X, 0, p.Z - at.Z).Magnitude < radius then
								table.insert(doomed, d)
								break
							end
						end
					end
				end
			end
			for _, d in doomed do
				d:Destroy()
			end
		end
	end
end

function Training.ensure()
	local world = Workspace:FindFirstChild("World")
	if not world then
		return
	end
	local folder = world:FindFirstChild("Training")
	if not folder then
		clearOldThings(world, yardAreas())
		clearOldThings(world, trackAreas())
		Training.build(world)
	elseif BullRing.missing(folder) then
		-- Baked before the bulls had a ring.
		clearOldThings(world, yardAreas())
		BullRing.build(folder)
	end
	ChickenArena.ensure(world)
	Training.clearBlades()
end

return Training
