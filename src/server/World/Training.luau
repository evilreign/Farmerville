-- Training.luau
-- Builds the training grounds in the farm world: the strength yard with its
-- three stump pits, and the race track (Shared/Config/TrainingLayout.luau).
--
--   Training.build(world)   called by WorldBuilder (part of the bake)
--   Training.ensure()       server start: adds them to an older baked world
--
-- Output, all in the Folder World.Training. The invisible parts tagged
-- FV_TrainingStation carry the ProximityPrompt that starts a minigame, with
-- the attributes Kind ("strength" or "speed") and Station (which pit). A pit's
-- stump is a Model tagged FV_TrainingStump with the attribute Station.
-- The minigames themselves are in client/Training.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Ground = require(Shared.Util.Ground)
local Layout = require(Shared.Config.TrainingLayout)
local Models = require(Shared.Training.Models)
local RaceSigns = require(Shared.Training.RaceSigns)
local Themes = require(Shared.Training.RaceThemes)

local Training = {}

Training.STATION_TAG = "FV_TrainingStation"
Training.STUMP_TAG = "FV_TrainingStump"
-- What a player with a better race course doesn't see (client/Training/RaceLook).
Training.RACE_LOOK_TAG = "FV_RaceLook"

-- What stands in each pit while nobody is pulling: model and studs of root.
local DISPLAY = { { "StumpA", 2 }, { "StumpC", 3.6 }, { "StumpB", 2.8 } }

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
	RaceSigns.write(place(folder, "ArchStrength", Layout.STRENGTH_ARCH), "HEAVE-HO HOLLOW", Color3.fromRGB(74, 44, 28))
	for i, pit in Layout.PITS do
		place(folder, "Crater", pit.stump, 3)
		-- The brace's plank is on its front, between the player and the stump.
		place(folder, "Brace", pit.stand)
		local shown = DISPLAY[i]
		local stump = place(folder, shown[1], pit.stump * CFrame.new(0, -shown[2], 0))
		-- `place` put its root ends on the ground, or left it: sink it to the soil line.
		local ground = onGround(pit.stump)
		stump:PivotTo(stump:GetPivot() + Vector3.new(0, ground.Position.Y - shown[2] - Ground.bottomOf(stump), 0))
		stump:SetAttribute("Station", i)
		stump:AddTag(Training.STUMP_TAG)
		station(folder, "strength", i, pit.stand, "Pull the stump", "Strength training")
	end
	place(folder, "RopeStand", Layout.YARD_CFRAME * CFrame.new(-17, 0, -11) * CFrame.Angles(0, math.rad(-60), 0))
	place(folder, "RopeStand", Layout.YARD_CFRAME * CFrame.new(17, 0, -11) * CFrame.Angles(0, math.rad(60), 0))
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

function Training.build(world: Instance): Folder
	local folder = Build.folder("Training", world)
	buildYard(folder)
	buildTrack(folder)
	return folder
end

-- Trees, houses and props that an older bake put where the training grounds go.
local function clearOldThings(world: Instance)
	for _, name in { "Nature", "Village" } do
		local container = world:FindFirstChild(name)
		if container then
			local doomed = {}
			for _, d in container:GetDescendants() do
				if d:IsA("Model") or d:IsA("BasePart") then
					local parent = d.Parent
					if parent and parent:IsA("Folder") then
						local p = d:GetPivot().Position
						for _, area in { { Layout.YARD_CFRAME.Position, Layout.YARD_RADIUS }, { Layout.TRACK_CFRAME.Position, Layout.TRACK_RADIUS - 4 } } do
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
	if world and not world:FindFirstChild("Training") then
		clearOldThings(world)
		Training.build(world)
	end
end

return Training
