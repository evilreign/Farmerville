--!strict
-- Farm animals (horses, cows, and any species added later).
--
-- The models are skinned meshes made in Blender (assets/blender/horse.py,
-- cow.py, spec in assets/blender/ANIMAL_SPEC.md) and imported once into
--
--   ReplicatedStorage.Assets.Animals          (Folder)
--     Horse_Bay, Cow_Holstein, ...            (rigged Models, one per colour)
--
-- See docs/ANIMALS.md for the import steps. The animations are NOT imported
-- into Studio: they are baked into Luau data (Shared.AnimalClips.<Species>,
-- made by assets/blender/clips_to_luau.py) and the client poses the bones
-- itself, so there is no Animation Editor step and nothing to publish.
--
-- How it stays cheap with many animals:
--   * The server never moves an animal every frame. To walk somewhere it sets
--     a few attributes once per leg (from, to, start time, speed, gait) and
--     snaps the model to the end point when the leg is over.
--   * Each client slides the animals near it along that leg and poses their
--     bones from the clip data (src/client/AnimalAnimator.luau). Animals far
--     from the camera are not animated at all.
--   * One mesh and one texture per animal. No Animator, no physics, no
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
}

export type ClipData = {
	fps: number,
	rest: { [string]: { number } },
	clips: { [string]: { frames: number, tracks: { [string]: { number } } } },
}

-- Speeds come from the Blender generators (printed at the end of each run).
Animals.SPECIES = {
	Horse = {
		walkSpeed = 3.4,
		runSpeed = 16,
	},
	Cow = {
		walkSpeed = 2.0,
		runSpeed = 8.36,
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

-- The baked clips of a species (Shared.AnimalClips.<Species>), or nil.
local clipCache: { [string]: ClipData | false } = {}
function Animals.clipData(species: string): ClipData?
	local cached = clipCache[species]
	if cached == nil then
		local mod = script.Parent:FindFirstChild("AnimalClips")
		local m = mod and mod:FindFirstChild(species)
		if m and m:IsA("ModuleScript") then
			local data = (require(m) :: any) :: ClipData
			clipCache[species] = data
			return data
		end
		clipCache[species] = false
		return nil
	end
	return if cached == false then nil else cached :: ClipData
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
		if d:IsA("Animator") or d:IsA("AnimationController") or d:IsA("Humanoid") then
			-- The client poses the bones itself; an Animator would fight it.
			d:Destroy()
		elseif d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanTouch = false
			d.CanQuery = true -- keep clicks/raycasts working for later (feeding, riding)
		end
	end
	if not model.PrimaryPart then
		model.PrimaryPart = model:FindFirstChildWhichIsA("BasePart", true)
	end
	-- Normalise the pivot to the hooves (ground centre of the bounding box),
	-- facing where the head is. Studio may turn or mirror an imported rig, so
	-- the facing comes from the bones rather than the file's axes.
	local bbCf, bbSize = model:GetBoundingBox()
	local pivot = model:GetPivot()
	local ground = Vector3.new(bbCf.Position.X, bbCf.Position.Y - bbSize.Y / 2, bbCf.Position.Z)
	local head = model:FindFirstChild("Head", true)
	local hips = model:FindFirstChild("Hips", true)
	local forward: Vector3? = nil
	if head and hips and head:IsA("Bone") and hips:IsA("Bone") then
		local d = head.WorldPosition - hips.WorldPosition
		d = Vector3.new(d.X, 0, d.Z)
		if d.Magnitude > 0.1 then
			forward = d.Unit
		end
	end
	if forward then
		model.WorldPivot = CFrame.lookAt(ground, ground + forward)
	else
		model.WorldPivot = CFrame.new(ground) * (pivot - pivot.Position)
	end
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
-- you (or `position`) and lets them wander, to check the rig, the clips and
-- the speeds. Works from the server or the client side of the Command Bar
-- (from the client the animals exist only on your screen). Returns the models.
function Animals.demo(position: Vector3?): { Model }
	local variants = Animals.list()
	if #variants == 0 then
		warn(
			"[Farmerville] Animal demo: no animals in ReplicatedStorage.Assets.Animals. "
				.. "Import the .glb files from assets/Animals, run Animals.sortImported() in Edit mode, save, then Play."
		)
		return {}
	end
	local Players = game:GetService("Players")
	local player = if RunService:IsClient() then Players.LocalPlayer else Players:GetPlayers()[1]
	local centre = position
	if not centre then
		local char = player and player.Character
		local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
		centre = if root then root.Position + root.CFrame.LookVector * 45 else Vector3.new(0, 0, 0)
	end
	local c = centre :: Vector3
	local folder = workspace:FindFirstChild("AnimalDemo") or Instance.new("Folder")
	folder.Name = "AnimalDemo"
	folder.Parent = workspace
	local ignore: { Instance } = { folder }
	for _, p in Players:GetPlayers() do
		if p.Character then
			table.insert(ignore, p.Character)
		end
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	params.RespectCanCollide = true -- skip leaves, grass and other see-through decor
	params.IgnoreWater = true
	local function groundAt(x: number, z: number): number
		local hit = workspace:Raycast(Vector3.new(x, c.Y + 40, z), Vector3.new(0, -120, 0), params)
		return if hit then hit.Position.Y else c.Y - 3
	end
	local out = {}
	for i, t in variants do
		local a = (i / #variants) * math.pi * 2
		local x, z = c.X + math.cos(a) * 20, c.Z + math.sin(a) * 20
		local m = Animals.spawn(t, CFrame.new(x, groundAt(x, z), z) * CFrame.Angles(0, -a, 0), folder)
		if m then
			Animals.wander(m, Vector3.new(c.X, groundAt(c.X, c.Z), c.Z), 60, groundAt)
			table.insert(out, m)
		end
	end
	print(string.format(
		"[Farmerville] Animal demo (%s): %d animals in Workspace.AnimalDemo near %s",
		if RunService:IsServer() then "server" else "client",
		#out,
		tostring(Vector3.new(math.round(c.X), math.round(c.Y), math.round(c.Z)))
	))
	return out
end

-- Command bar (Edit mode) after importing: moves Horse_*/Cow_* models from
-- Workspace into ReplicatedStorage.Assets.Animals. A file that came in as a
-- lone MeshPart is wrapped in a Model. Returns how many it moved.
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
	local moved = 0
	local bones = 0
	for _, child in workspace:GetChildren() do
		if (child:IsA("Model") or child:IsA("MeshPart")) and Animals.SPECIES[Animals.speciesOf(child.Name)] then
			local model: Model
			if child:IsA("Model") then
				model = child
			else
				model = Instance.new("Model")
				model.Name = child.Name
				child.Parent = model
				model.PrimaryPart = child :: BasePart
			end
			local old = (f :: Instance):FindFirstChild(model.Name)
			if old and old ~= model then
				old:Destroy()
			end
			for _, d in model:GetDescendants() do
				if d:IsA("Bone") then
					bones += 1
				end
			end
			model.Parent = f
			moved += 1
		end
	end
	local unnamed = 0
	for _, child in workspace:GetChildren() do
		if (child.Name == "Armature" or child.Name == "Scene") and child:IsA("Model") then
			unnamed += 1
		end
	end
	if unnamed > 0 then
		warn(string.format(
			"[Farmerville] %d model(s) named 'Scene' or 'Armature' in Workspace: animals imported from old files. Delete them, git pull, and import assets/Animals again.",
			unnamed
		))
	end
	print(string.format(
		"[Farmerville] Moved %d animal models into ReplicatedStorage.Assets.Animals (%d bones found%s)",
		moved,
		bones,
		if moved > 0 and bones == 0 then ": NO BONES, re-import with the rig kept, see docs/ANIMALS.md" else ""
	))
	return moved
end

return Animals
