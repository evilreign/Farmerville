--!strict
-- The look of the rooster race for the tier this player owns. Only on their own
-- screen: everyone else sees their own tier's course in the same place.
--
--   RaceLook.apply(tier, animate)   returns at once; the change takes about 4 seconds
--   RaceLook.showBird(on)           the rooster that waits by the start
--   RaceLook.buildBird(tier) -> Model?
--
-- Tier 1 is what the server built into the world, tagged FV_RaceLook. For any other
-- tier that is hidden here, and the fence, gate, ground and scenery of the theme
-- (Shared/Training/RaceThemes) stand in its place.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared.Animals)
local AnimalNav = require(Shared.AnimalNav)
local Ground = require(Shared.Util.Ground)
local Layout = require(Shared.Config.TrainingLayout)
local Models = require(Shared.Training.Models)
local RaceSigns = require(Shared.Training.RaceSigns)
local Themes = require(Shared.Training.RaceThemes)

local Session = require(script.Parent.Session)

local RaceLook = {}

local TAG = "FV_RaceLook"
local WAVE = 2.8 -- seconds for the change to run round the track
local RISE = 0.55 -- and for each piece to come up
local DEPTH = 7 -- studs underground it starts from
local SEE = 220 -- closer than this you get the camera flight too
local SEGMENTS = 76 -- pieces of track surface
local VERGE = Layout.VERGE
local VERGE_TOP = 0.415 -- how high its surface is above the real ground
-- The themed ground starts where the track ends, so no farm grass shows under the fence.
local TRACK_EDGE = Layout.TRACK_WIDTH / 2 - 0.1

-- One thing on the ground. `turn` is how far round the track it is, 0 to 1.
type Piece = { model: Model, at: CFrame, turn: number }

local shownTier = 1
local pieces: { Piece } = {}
local folder: Folder? = nil
local bird: Model? = nil
local courseY = 0 -- the ground the pieces stand on
local run = 0 -- a newer apply() stops the one before

local function turnOf(position: Vector3): number
	local p = Layout.TRACK_CFRAME:PointToObjectSpace(position)
	-- The start is in the middle of the near side (-Z), and you run towards +X.
	return (math.atan2(p.X, -p.Z) / (2 * math.pi)) % 1
end

-------------------------------------------------------------------------------
-- The farm look, built by the server
-------------------------------------------------------------------------------
local hidden = false
local solid: { [BasePart]: boolean } = {} -- the hidden parts you could bump into
local watched: { [Instance]: boolean } = {}

local function hidePart(d: Instance)
	if d:IsA("BasePart") then
		d.LocalTransparencyModifier = 1
		if d.CanCollide then
			solid[d] = true
			d.CanCollide = false
		end
	elseif d:IsA("SurfaceGui") then
		d.Enabled = false
	end
end

local function hideModel(model: Instance)
	hidePart(model)
	for _, d in model:GetDescendants() do
		hidePart(d)
	end
	if not watched[model] then
		watched[model] = true
		-- The rest of it streaming in.
		model.DescendantAdded:Connect(function(d)
			if hidden then
				hidePart(d)
			end
		end)
	end
end

local function showFarm()
	for _, model in CollectionService:GetTagged(TAG) do
		local all = model:GetDescendants()
		table.insert(all, model)
		for _, d in all do
			if d:IsA("BasePart") then
				d.LocalTransparencyModifier = 0
				d.CanCollide = solid[d] == true
			elseif d:IsA("SurfaceGui") then
				d.Enabled = true
			end
		end
	end
	table.clear(solid)
end

CollectionService:GetInstanceAddedSignal(TAG):Connect(function(model)
	if hidden then
		hideModel(model)
	end
end)
CollectionService:GetInstanceRemovedSignal(TAG):Connect(function(model)
	watched[model] = nil
end)

-------------------------------------------------------------------------------
-- Building a theme
-------------------------------------------------------------------------------
local function slab(name: string, size: Vector3, material: Enum.Material, color: Color3, parent: Instance): (Model, Part)
	local model = Instance.new("Model")
	model.Name = name
	local part = Instance.new("Part")
	part.Name = name
	part.Anchored = true
	part.CanCollide = false
	part.CanTouch = false
	part.CanQuery = false
	part.CastShadow = false
	part.Size = size
	part.Material = material
	part.Color = color
	part.TopSurface = Enum.SurfaceType.Smooth
	part.Parent = model
	model.PrimaryPart = part
	model.Parent = parent
	return model, part
end

local function build(tier: number, parent: Instance): { Piece }
	local theme = Themes[tier]
	local out: { Piece } = {}
	local centre = Layout.TRACK_CFRAME.Position
	local groundY = AnimalNav.ground(centre.X, centre.Z, 0)
	courseY = groundY
	local function ground(cf: CFrame): CFrame
		return cf + Vector3.new(0, groundY - cf.Position.Y, 0)
	end
	local function add(model: Model?, at: CFrame)
		if model then
			-- Where it stands now, so that moving it keeps its own pivot.
			table.insert(out, { model = model, at = model:GetPivot(), turn = turnOf(at.Position) })
		end
	end
	local function piece(name: string, at: CFrame)
		add(Models.race(tier, name, ground(at), parent), at)
	end

	local archAt = Layout.trackAt(0) * CFrame.Angles(0, math.pi, 0)
	local arch = Models.race(tier, "Arch", ground(archAt), parent)
	if arch then
		RaceSigns.write(arch, theme.sign, theme.signColor)
		add(arch, archAt)
	end
	piece("DecorA", Layout.COOP)
	for _, rail in Layout.rails() do
		piece("Rail", rail)
	end

	local track = theme.track
	if track then
		local length = Layout.TRACK_LENGTH / SEGMENTS
		for i = 0, SEGMENTS - 1 do
			local at = ground(Layout.trackAt((i + 0.5) * length))
			-- Longer than its share, so the outside of a bend has no gaps; every other
			-- one a hair higher, so the overlaps don't flicker.
			local model, part = slab("Track", Vector3.new(Layout.TRACK_WIDTH, 0.2, length * 1.42), track.material, track.colors[i % #track.colors + 1], parent)
			part.CFrame = at * CFrame.new(0, -0.04 + (i % 2) * 0.015, 0)
			add(model, at)
		end
		for _, lane in { 0.5, 1.5, 2.5 } do
			for i = 0, 49 do
				local at = ground(Layout.trackAt(i / 50 * Layout.TRACK_LENGTH, Layout.laneOffset(lane)))
				local model, part = slab("Line", Vector3.new(0.24, 0.06, 3), Enum.Material.Neon, theme.glow, parent)
				part.Transparency = 0.35
				part.CFrame = at * CFrame.new(0, 0.1, 0)
				add(model, at)
			end
		end
		local at = ground(Layout.trackAt(0))
		local model, part = slab("Start", Vector3.new(Layout.TRACK_WIDTH, 0.06, 0.8), Enum.Material.Neon, Color3.fromRGB(250, 246, 236), parent)
		part.CFrame = at * CFrame.new(0, 0.12, 0)
		add(model, at)
	end

	local infield = theme.infield
	if infield then
		local radius = Layout.TURN_RADIUS - TRACK_EDGE
		local mid = ground(Layout.TRACK_CFRAME)
		local model, part = slab("Infield", Vector3.new(Layout.STRAIGHT, 0.7, radius * 2), infield.material, infield.color, parent)
		part.CFrame = mid * CFrame.new(0, 0.2, 0)
		add(model, mid)
		for _, side in { -1, 1 } do
			local at = mid * CFrame.new(side * Layout.STRAIGHT / 2, 0.195, 0)
			local cap, disc = slab("Infield", Vector3.new(0.7, radius * 2, radius * 2), infield.material, infield.color, parent)
			disc.Shape = Enum.PartType.Cylinder
			disc.CFrame = at * CFrame.Angles(0, 0, math.pi / 2)
			add(cap, at)
		end
	end

	if infield then
		-- And a strip of the same outside the fence.
		local width = Layout.RAIL_OFFSET + VERGE - TRACK_EDGE
		local offset = TRACK_EDGE + width / 2
		for i = 0, SEGMENTS - 1 do
			local s = (i + 0.5) / SEGMENTS * Layout.TRACK_LENGTH
			local at = ground(Layout.trackAt(s, offset))
			local length = Layout.TRACK_LENGTH / SEGMENTS * (1 + (offset + width / 2) / Layout.TURN_RADIUS) + 0.4
			local model, part = slab("Verge", Vector3.new(width, 0.6, length), infield.material, infield.color, parent)
			part.CFrame = at * CFrame.new(0, 0.1 + (i % 2) * 0.015, 0)
			add(model, at)
		end
	end

	-- Scenery: big things down the middle, small ones scattered and outside the bends.
	local rng = Random.new(400 + tier)
	for i = -2, 2 do
		local spot = Vector3.new(i * 15 + rng:NextNumber(-2, 2), 0, rng:NextNumber(-3.5, 3.5))
		piece(if i % 2 == 0 then "DecorA" else "DecorB", Layout.TRACK_CFRAME * CFrame.new(spot) * CFrame.Angles(0, rng:NextNumber(-0.5, 0.5), 0))
	end
	for i = 1, 10 do
		local spot = Vector3.new(rng:NextNumber(-36, 36), 0, (if i % 2 == 0 then 1 else -1) * rng:NextNumber(8, 12))
		piece("DecorB", Layout.TRACK_CFRAME * CFrame.new(spot) * CFrame.Angles(0, rng:NextNumber(0, 6.2), 0))
	end
	for i = 0, 11 do
		local s = Layout.STRAIGHT / 2 + (i % 6 + 0.5) / 6 * math.pi * Layout.TURN_RADIUS
		if i >= 6 then
			s += Layout.TRACK_LENGTH / 2
		end
		piece(if i % 3 == 1 then "DecorA" else "DecorB", Layout.trackAt(s, Layout.RAIL_OFFSET + 5) * CFrame.Angles(0, -math.pi / 2, 0))
	end
	return out
end

-------------------------------------------------------------------------------
-- The rooster by the start
-------------------------------------------------------------------------------
function RaceLook.buildBird(tier: number): Model?
	local theme = Themes[tier]
	local name = theme.chicken
	local f = Animals.folder()
	if tier > 1 and not (f and f:FindFirstChild(name)) then
		name = Themes[1].chicken -- not imported yet
	end
	local model = Animals.build(name, theme.size)
	if model then
		for _, d in model:GetDescendants() do
			if d:IsA("BasePart") then
				d.CanQuery = false
			end
		end
	end
	return model
end

-- Where the rooster's feet go. An upgraded course has its own ground over the real one.
local function birdSpot(): CFrame
	local at = Layout.BIRD_SPOT
	local y = AnimalNav.ground(at.X, at.Z, 0) + (if shownTier > 1 then VERGE_TOP else 0)
	return at + Vector3.new(0, y - at.Y, 0)
end

local birdShown = true
local function placeBird()
	if bird then
		bird:Destroy()
		bird = nil
	end
	local model = if birdShown then RaceLook.buildBird(shownTier) else nil
	if model then
		model.Name = "WaitingRooster"
		model:PivotTo(birdSpot())
		model.Parent = workspace
		model:AddTag(Animals.TAG)
		bird = model
	end
end

function RaceLook.showBird(on: boolean)
	birdShown = on
	placeBird()
end

-- When you join, the course is dressed before the ground there has streamed in, and
-- from far off it is only roughly right. So keep looking, and stand things on what is
-- really there.
local function settle()
	local centre = Layout.TRACK_CFRAME.Position
	if folder and Ground.terrainY(centre.X, centre.Z) then
		local off = AnimalNav.ground(centre.X, centre.Z, courseY) - courseY
		if math.abs(off) > 0.02 then
			courseY += off
			for _, p in pieces do
				p.at += Vector3.new(0, off, 0)
				if p.model.Parent then
					p.model:PivotTo(p.model:GetPivot() + Vector3.new(0, off, 0))
				end
			end
		end
	end
	local at = Layout.BIRD_SPOT.Position
	if bird and Ground.terrainY(at.X, at.Z) then
		local spot = birdSpot()
		if math.abs(bird:GetPivot().Y - spot.Y) > 0.02 then
			bird:PivotTo(spot)
		end
	end
end
task.spawn(function()
	while true do
		task.wait(1)
		settle()
	end
end)

-------------------------------------------------------------------------------
-- The change
-------------------------------------------------------------------------------
local function sparkle(at: Vector3, color: Color3, size: number, parent: Instance)
	local part = Instance.new("Part")
	part.Anchored, part.CanCollide, part.CanQuery, part.CanTouch = true, false, false, false
	part.Transparency = 1
	part.Size = Vector3.new(size, 0.2, size)
	part.Position = at
	local e = Instance.new("ParticleEmitter")
	e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	e.Color = ColorSequence.new(Color3.new(1, 1, 1), color)
	e.LightEmission = 0.7
	e.Size = NumberSequence.new(1.6, 0)
	e.Lifetime = NumberRange.new(0.5, 1.1)
	e.Speed = NumberRange.new(6, 16)
	e.SpreadAngle = Vector2.new(55, 55)
	e.Enabled = false
	e.Parent = part
	part.Parent = parent
	e:Emit(14)
	task.delay(1.4, function()
		part:Destroy()
	end)
end

-- 0 to 1 with a little hop past the end.
local function pop(t: number): number
	local u = math.clamp(t, 0, 1) - 1
	return 1 + 2.4 * u * u * u + 1.4 * u * u
end

-- The camera rises over the course and swings along while the wave goes round.
local function flyCamera(mine: number, tier: number)
	local player = Players.LocalPlayer
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local camera = workspace.CurrentCamera
	if not camera or not root or not root:IsA("BasePart") or (root.Position - Layout.TRACK_CFRAME.Position).Magnitude > SEE then
		return
	end
	if camera.CameraType == Enum.CameraType.Scriptable then
		return -- something else has it
	end
	local before = camera.CFrame
	camera.CameraType = Enum.CameraType.Scriptable
	local clock = 0
	local total = WAVE + RISE + 0.9
	local connection: RBXScriptConnection
	connection = RunService.RenderStepped:Connect(function(dt)
		clock += dt
		if Session.active > 0 then
			connection:Disconnect() -- a round took the camera, and gives it back
			return
		end
		if clock >= total or run ~= mine or shownTier ~= tier then
			connection:Disconnect()
			camera.CameraType = Enum.CameraType.Custom
			return
		end
		local swing = (clock / total - 0.5) * 0.9
		local eye = Layout.TRACK_CFRAME * CFrame.Angles(0, swing, 0) * Vector3.new(0, 52, -88)
		local goal = CFrame.lookAt(eye, Layout.TRACK_CFRAME.Position + Vector3.new(0, 2, 0))
		local ease = math.min(clock / 0.8, 1, (total - clock) / 0.7)
		ease = ease * ease * (3 - 2 * ease)
		camera.CFrame = before:Lerp(goal, ease)
	end)
end

function RaceLook.apply(tier: number, animate: boolean)
	run += 1
	local mine = run
	-- A change that was still running: its old pieces go now.
	local oldFolder, old = folder, pieces
	shownTier = tier
	folder = nil
	pieces = {}
	if tier > 1 then
		local new = Instance.new("Folder")
		new.Name = "RaceLook"
		folder = new
		pieces = build(tier, new)
		new.Parent = workspace
	end
	local newFolder, new = folder, pieces
	local wasHidden = hidden
	hidden = tier > 1

	if not animate or not newFolder then
		if oldFolder then
			oldFolder:Destroy()
		end
		if hidden then
			for _, model in CollectionService:GetTagged(TAG) do
				hideModel(model)
			end
		elseif wasHidden then
			showFarm()
		end
		placeBird()
		return
	end

	-- The farm's own pieces can't be moved here, only hidden as the wave passes.
	local farm: { { model: Instance, turn: number } } = {}
	if not wasHidden then
		for _, model in CollectionService:GetTagged(TAG) do
			table.insert(farm, { model = model, turn = turnOf((model :: any):GetPivot().Position) })
		end
	end
	for _, p in new do
		p.model:PivotTo(p.at - Vector3.new(0, DEPTH * 3, 0))
	end
	flyCamera(mine, tier)
	local theme = Themes[tier]
	local settled: { [Piece]: boolean } = {}
	local lastSpark = 0
	local birdDone = false
	local clock = 0
	local connection: RBXScriptConnection
	connection = RunService.Heartbeat:Connect(function(dt)
		clock += dt
		local stopNow = run ~= mine
		local wave = if stopNow then 2 else (clock - 0.5) / WAVE
		for i = #farm, 1, -1 do
			if wave >= farm[i].turn then
				hideModel(farm[i].model)
				table.remove(farm, i)
			end
		end
		for _, p in old do
			-- Down it goes, just ahead of the new one.
			local t = math.clamp((wave - p.turn) * WAVE / 0.25 + 1, 0, 1)
			if t > 0 and not settled[p] then
				p.model:PivotTo(p.at - Vector3.new(0, DEPTH * t * t, 0))
				if t >= 1 then
					settled[p] = true
					p.model:Destroy()
				end
			end
		end
		for _, p in new do
			local t = (wave - p.turn) * WAVE / RISE
			if t > 0 and not settled[p] and p.model.Parent then
				p.model:PivotTo(p.at - Vector3.new(0, DEPTH * (1 - pop(t)), 0))
				if t >= 1 then
					settled[p] = true
				end
			end
		end
		if wave > 0 and wave < 1 and clock - lastSpark > 0.09 then
			lastSpark = clock
			for _, offset in { -Layout.RAIL_OFFSET, 0, Layout.RAIL_OFFSET } do
				-- `turn` is an angle, so walk the oval by angle too.
				local at = Layout.trackAt(Layout.distanceAtTurn(wave), offset).Position
				sparkle(at + Vector3.new(0, 1, 0), theme.glow, 4, newFolder)
			end
		end
		if wave > 0.12 and not birdDone then
			birdDone = true
			if not stopNow then
				placeBird()
				sparkle(Layout.BIRD_SPOT.Position + Vector3.new(0, 3, 0), theme.glow, 5, newFolder)
			end
		end
		if stopNow or wave * WAVE > WAVE + RISE then
			connection:Disconnect()
			if oldFolder then
				oldFolder:Destroy()
			end
			for _, f in farm do
				hideModel(f.model)
			end
		end
	end)
end

return RaceLook
