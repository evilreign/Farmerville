--!strict
-- Farm animals (horses, cows, and any species added later).
--
-- The models are skinned meshes made in Blender (assets/blender/horse.py,
-- cow.py, spec in assets/blender/ANIMAL_SPEC.md) and imported once into
--
--   ReplicatedStorage.Assets.Animals          (Folder)
--     Horse_Bay, Cow_Holstein, ...            (rigged Models, one per colour)
--     Clips                                   (Folder, optional)
--       Horse_Walk, Cow_Run, ...              (KeyframeSequence / CurveAnimation)
--
-- See docs/ANIMALS.md for the import steps.
--
-- How it stays cheap with many animals:
--   * The server never moves an animal every frame. To walk somewhere it sets
--     a few attributes once per leg (from, to, start time, speed, gait) and
--     snaps the model to the end point when the leg is over.
--   * Each client slides the animals near it along that leg and plays the
--     clips locally (src/client/AnimalAnimator.luau). Animals far from the
--     camera are not animated at all.
--   * One mesh, one texture and one Animator per animal. No physics, no
--     Humanoid, no collisions.
--
-- Command bar while playing (server side), to see them move:
--   require(game.ReplicatedStorage.Shared.Animals).demo()

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Animals = {}

Animals.TAG = "FV_Animal"
Animals.CLIPS = { "Idle", "Walk", "Run", "Graze" }

export type Species = {
	-- Ground speed (studs/s) of the Walk and Run clips at playback speed 1.
	-- The client scales playback by actualSpeed / clipSpeed so hooves don't slide.
	walkSpeed: number,
	runSpeed: number,
	-- Published animation ids (rbxassetid://...) by clip name. Optional: when a
	-- clip has no id, the client uses the KeyframeSequence in Assets.Animals.Clips.
	clipIds: { [string]: string },
}

-- Speeds come from the Blender generators (printed at the end of each run).
Animals.SPECIES = {
	Horse = {
		walkSpeed = 1.5,
		runSpeed = 7.5,
		clipIds = {
			-- Idle = "rbxassetid://...",
		},
	},
	Cow = {
		walkSpeed = 1.02,
		runSpeed = 4.29,
		clipIds = {},
	},
} :: { [string]: Species }

-- "Horse_Bay" -> "Horse"
function Animals.speciesOf(name: string): string
	return (string.match(name, "^([^_]+)")) or name
end

function Animals.folder(): Folder?
	local root = ReplicatedStorage:FindFirstChild("Assets")
	local f = root and root:FindFirstChild("Animals")
	return if f and f:IsA("Folder") then f else nil
end

-- All imported variants, optionally of one species.
function Animals.list(species: string?): { Model }
	local out = {}
	local f = Animals.folder()
	if f then
		for _, m in f:GetChildren() do
			if m:IsA("Model") and (species == nil or Animals.speciesOf(m.Name) == species) then
				table.insert(out, m)
			end
		end
	end
	return out
end

-- The clip source for species/clip: a published id string, or a
-- KeyframeSequence/CurveAnimation instance, or nil if it isn't imported.
function Animals.clipSource(species: string, clip: string): (string | Instance)?
	local spec = Animals.SPECIES[species]
	if spec and spec.clipIds[clip] then
		return spec.clipIds[clip]
	end
	local f = Animals.folder()
	local clips = f and f:FindFirstChild("Clips")
	local inst = clips and clips:FindFirstChild(species .. "_" .. clip)
	return inst
end

-- Clones a variant and stands it on the ground at `cframe` (its hooves at
-- cframe.Y, facing cframe.LookVector).
function Animals.spawn(variant: string | Model, cframe: CFrame, parent: Instance?): Model?
	local template: Model? = nil
	if typeof(variant) == "Instance" then
		template = variant
	else
		local f = Animals.folder()
		local found = f and f:FindFirstChild(variant :: string)
		template = if found and found:IsA("Model") then found else nil
	end
	if not template then
		warn("[Farmerville] Animal not imported: " .. tostring(variant) .. " (see docs/ANIMALS.md)")
		return nil
	end
	local model = template:Clone()
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanTouch = false
			d.CanQuery = true -- keep clicks/raycasts working for later (feeding, riding)
		end
	end
	if not model.PrimaryPart then
		model.PrimaryPart = model:FindFirstChildWhichIsA("BasePart", true)
	end
	-- Normalise the pivot to the hooves: ground centre of the bounding box,
	-- facing the model's own forward (the Blender files face -Z here).
	local bbCf, bbSize = model:GetBoundingBox()
	local pivot = model:GetPivot()
	local ground = Vector3.new(bbCf.Position.X, bbCf.Position.Y - bbSize.Y / 2, bbCf.Position.Z)
	model.WorldPivot = CFrame.new(ground) * (pivot - pivot.Position)
	model:PivotTo(cframe)
	model:SetAttribute("Species", Animals.speciesOf(template.Name))
	model:SetAttribute("AnimalState", "Idle")
	CollectionService:AddTag(model, Animals.TAG)
	model.Parent = parent or workspace
	return model
end

-- Server: set what the animal does while standing still ("Idle" or "Graze").
function Animals.setState(model: Model, state: string)
	model:SetAttribute("MoveStart", nil)
	model:SetAttribute("AnimalState", state)
end

local function flatYaw(from: Vector3, to: Vector3): CFrame
	local d = Vector3.new(to.X - from.X, 0, to.Z - from.Z)
	if d.Magnitude < 1e-3 then
		return CFrame.new()
	end
	return CFrame.lookAt(Vector3.zero, d)
end
Animals.flatYaw = flatYaw

-- Server: walk or run in a straight line to `target` (Y is the ground height
-- there). The animal turns to face it, the clients animate the leg, and the
-- server snaps the model to the target when it arrives. Returns the travel
-- time in seconds. `speed` defaults to the species' natural speed for `gait`.
function Animals.moveTo(model: Model, target: Vector3, gait: "Walk" | "Run", speed: number?): number
	local species = Animals.SPECIES[model:GetAttribute("Species") :: string] or Animals.SPECIES.Horse
	local v = speed or (if gait == "Run" then species.runSpeed else species.walkSpeed)
	local from = model:GetPivot().Position
	local dist = (Vector3.new(target.X, 0, target.Z) - Vector3.new(from.X, 0, from.Z)).Magnitude
	local duration = dist / math.max(v, 0.01)
	local yaw = flatYaw(from, target)
	model:PivotTo(CFrame.new(from) * yaw)
	model:SetAttribute("MoveFrom", from)
	model:SetAttribute("MoveTo", target)
	model:SetAttribute("MoveSpeed", v)
	model:SetAttribute("MoveStart", workspace:GetServerTimeNow())
	model:SetAttribute("AnimalState", gait)
	local token = (model:GetAttribute("MoveToken") :: number? or 0) + 1
	model:SetAttribute("MoveToken", token)
	task.delay(duration, function()
		if model.Parent and model:GetAttribute("MoveToken") == token then
			model:PivotTo(CFrame.new(target) * yaw)
			Animals.setState(model, "Idle")
		end
	end)
	return duration
end

-- Server: a calm wander inside a circle (radius in studs, centre on the
-- ground). Mostly grazing and walking, with the odd run. One task per animal
-- that sleeps between legs, so it costs nothing per frame. `groundAt` can
-- return the ground height for an XZ point (defaults to the centre's height).
-- Returns a function that stops the wander.
function Animals.wander(
	model: Model,
	centre: Vector3,
	radius: number,
	groundAt: ((x: number, z: number) -> number)?
): () -> ()
	local rng = Random.new()
	local running = true
	task.spawn(function()
		task.wait(rng:NextNumber(0, 3))
		while running and model.Parent do
			local roll = rng:NextNumber()
			if roll < 0.45 then
				Animals.setState(model, if rng:NextNumber() < 0.6 then "Graze" else "Idle")
				task.wait(rng:NextNumber(4, 10))
			else
				local a = rng:NextNumber(0, math.pi * 2)
				local r = radius * math.sqrt(rng:NextNumber())
				local x, z = centre.X + math.cos(a) * r, centre.Z + math.sin(a) * r
				local g = groundAt
				local y = if g then g(x, z) else centre.Y
				local gait: "Walk" | "Run" = if roll > 0.88 then "Run" else "Walk"
				task.wait(Animals.moveTo(model, Vector3.new(x, y, z), gait) + 0.05)
			end
		end
	end)
	return function()
		running = false
	end
end

-- Command bar (while playing): spawns every imported variant in a ring near
-- the first player (or `position`) and lets them wander, to check the rig,
-- the clips and the speeds. Returns the models.
function Animals.demo(position: Vector3?): { Model }
	assert(RunService:IsServer(), "Run Animals.demo() on the server (Command Bar during Play)")
	local centre = position
	if not centre then
		local Players = game:GetService("Players")
		local p = Players:GetPlayers()[1]
		local char = p and p.Character
		local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
		centre = if root then root.Position + root.CFrame.LookVector * 30 - Vector3.new(0, 3, 0) else Vector3.new(0, 0, 0)
	end
	local c = centre :: Vector3
	local folder = workspace:FindFirstChild("AnimalDemo") or Instance.new("Folder")
	folder.Name = "AnimalDemo"
	folder.Parent = workspace
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { folder }
	local function groundAt(x: number, z: number): number
		local hit = workspace:Raycast(Vector3.new(x, c.Y + 60, z), Vector3.new(0, -200, 0), params)
		return if hit then hit.Position.Y else c.Y
	end
	local out = {}
	local variants = Animals.list()
	for i, t in variants do
		local a = (i / math.max(#variants, 1)) * math.pi * 2
		local x, z = c.X + math.cos(a) * 12, c.Z + math.sin(a) * 12
		local m = Animals.spawn(t, CFrame.new(x, groundAt(x, z), z) * CFrame.Angles(0, -a, 0), folder)
		if m then
			Animals.wander(m, c, 40, groundAt)
			table.insert(out, m)
		end
	end
	print(string.format("[Farmerville] Animal demo: %d animals in Workspace.AnimalDemo", #out))
	return out
end

-- Command bar (Edit mode) after importing: moves Horse_*/Cow_* models from
-- Workspace into ReplicatedStorage.Assets.Animals, and copies animation clips
-- saved by the Animation Editor (ServerStorage.RBX_ANIMSAVES) whose names are
-- <Species>_<Clip> into ReplicatedStorage.Assets.Animals.Clips.
function Animals.sortImported(): number
	local root = ReplicatedStorage:FindFirstChild("Assets")
	if not root then
		root = Instance.new("Folder")
		;(root :: Instance).Name = "Assets"
		;(root :: Instance).Parent = ReplicatedStorage
	end
	local f = (root :: Instance):FindFirstChild("Animals")
	if not f then
		f = Instance.new("Folder")
		;(f :: Instance).Name = "Animals"
		;(f :: Instance).Parent = root
	end
	local clips = (f :: Instance):FindFirstChild("Clips")
	if not clips then
		clips = Instance.new("Folder")
		;(clips :: Instance).Name = "Clips"
		;(clips :: Instance).Parent = f
	end

	local function isClipName(name: string): boolean
		local species, clip = string.match(name, "^([^_]+)_(.+)$")
		if species == nil or clip == nil then
			return false
		end
		return Animals.SPECIES[species] ~= nil and table.find(Animals.CLIPS, clip) ~= nil
	end

	local moved, clipCount = 0, 0
	for _, child in workspace:GetChildren() do
		if child:IsA("Model") and Animals.SPECIES[Animals.speciesOf(child.Name)] and not isClipName(child.Name) then
			local old = (f :: Instance):FindFirstChild(child.Name)
			if old and old ~= child then
				old:Destroy()
			end
			child.Parent = f
			moved += 1
		end
	end
	local saves = game:GetService("ServerStorage"):FindFirstChild("RBX_ANIMSAVES")
	if saves then
		for _, d in saves:GetDescendants() do
			if (d:IsA("KeyframeSequence") or d:IsA("CurveAnimation")) and isClipName(d.Name) then
				local old = (clips :: Instance):FindFirstChild(d.Name)
				if old then
					old:Destroy()
				end
				d:Clone().Parent = clips
				clipCount += 1
			end
		end
	end
	local have = {}
	for species in Animals.SPECIES do
		for _, clip in Animals.CLIPS do
			if Animals.clipSource(species, clip) then
				table.insert(have, species .. "_" .. clip)
			end
		end
	end
	print(string.format(
		"[Farmerville] Moved %d animal models and %d clips into ReplicatedStorage.Assets.Animals. Clips ready: %s",
		moved,
		clipCount,
		if #have > 0 then table.concat(have, ", ") else "none yet"
	))
	return moved
end

return Animals
