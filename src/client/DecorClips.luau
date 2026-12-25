--!strict
-- Plays the clips of the decorations that move (Shared/Models/DecorRig.luau), as ordinary
-- AnimationTracks on this player's screen.
--   DecorClips.start()               the placed ones near you, slowing to a stop far away
--   DecorClips.play(model, clip?)    a model's idle clip or another one; nil if it can't play
--
-- A decoration can answer whoever stands on it (rig.step: the clip runs faster), and a clip's
-- markers do what a clip can't: Hide and Show for parts that come and go, and Burst, which lets
-- the particles called Burst out once.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local DecorRigs = require(Shared.Config.DecorRigs)
local DecorRig = require(Shared.Models.DecorRig)
local ClipBuilder = require(Shared.Chase.ClipBuilder)
local AnimationLibrary = require(script.Parent.Chase.AnimationLibrary)

local DecorClips = {}

local NEAR, FAR = 150, 170 -- studs: starts nearer than NEAR, stops beyond FAR
local EVERY = 0.2 -- seconds between looks
local BURST = 14 -- particles

local animations: { [string]: Animation } = {}
local rng = Random.new()

local function show(model: Model, rig: any, on: boolean)
	for _, name in rig.hides or {} do
		local part = model:FindFirstChild(name)
		if part and part:IsA("BasePart") then
			part.Transparency = if on then 0 else 1
		end
	end
end

local function burst(model: Model)
	for _, d in model:GetDescendants() do
		if d:IsA("Attachment") and d.Name == "Burst" then
			for _, e in d:GetChildren() do
				if e:IsA("ParticleEmitter") then
					e:Emit(BURST)
				end
			end
		end
	end
end

function DecorClips.play(model: Model, clip: string?): AnimationTrack?
	local name = clip or model:GetAttribute("Idle")
	local animator = model:FindFirstChildWhichIsA("Animator", true)
	if type(name) ~= "string" or not animator then
		return nil
	end
	local id, info = AnimationLibrary.contentId(name), ClipBuilder.info(name)
	if not (id and info) then
		return nil
	end
	local animation = animations[name] or Instance.new("Animation")
	animation.AnimationId = id
	animations[name] = animation
	local ok, track = pcall(function()
		return animator:LoadAnimation(animation)
	end)
	if not ok then
		return nil
	end
	track.Looped, track.Priority = info.loop, info.priority
	local rig = DecorRigs[model:GetAttribute("Rig") :: any]
	if rig and rig.hides then
		show(model, rig, false)
		track:GetMarkerReachedSignal("Show"):Connect(function()
			show(model, rig, true)
		end)
		track:GetMarkerReachedSignal("Hide"):Connect(function()
			show(model, rig, false)
		end)
	end
	track:GetMarkerReachedSignal("Burst"):Connect(function()
		burst(model)
	end)
	track:Play(0)
	return track
end

-------------------------------------------------------------------------------
-- In the world
-------------------------------------------------------------------------------
type Entry = { track: AnimationTrack?, speed: number }
local entries: { [Model]: Entry } = {}
local started = false

-- Is anybody standing on it?
local function steppedOn(model: Model): boolean
	local base = model.PrimaryPart
	if not base then
		return false
	end
	local half = base.Size / 2
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local root = character and character.PrimaryPart
		if root then
			local p = base.CFrame:PointToObjectSpace(root.Position)
			if math.abs(p.X) < half.X and math.abs(p.Z) < half.Z and p.Y > 0 and p.Y < 6 then
				return true
			end
		end
	end
	return false
end

local function look(model: Model, entry: Entry, eye: Vector3)
	local distance = (model:GetPivot().Position - eye).Magnitude
	local track = entry.track
	if not track then
		if distance < NEAR then
			track = DecorClips.play(model)
			entry.track = track
			if track and track.Length > 0 and not (DecorRigs[model:GetAttribute("Rig") :: any] or {} :: any).hides then
				track.TimePosition = rng:NextNumber() * track.Length -- not all in step
			end
		end
		return
	end
	if distance > FAR then
		track:Stop(0)
		track:Destroy()
		entry.track, entry.speed = nil, 1
		return
	end
	local rig = DecorRigs[model:GetAttribute("Rig") :: any]
	if rig and rig.step then
		local want = if steppedOn(model) then rig.step else 1
		if math.abs(want - entry.speed) > 0.01 then
			entry.speed += (want - entry.speed) * 0.35
			track:AdjustSpeed(entry.speed)
		end
	end
end

function DecorClips.start()
	if started then
		return
	end
	started = true
	local function add(inst: Instance)
		if inst:IsA("Model") and inst:IsDescendantOf(workspace) then
			entries[inst] = { track = nil, speed = 1 }
		end
	end
	CollectionService:GetInstanceAddedSignal(DecorRig.TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(DecorRig.TAG):Connect(function(inst)
		entries[inst :: any] = nil
	end)
	for _, inst in CollectionService:GetTagged(DecorRig.TAG) do
		add(inst)
	end
	task.spawn(function()
		while true do
			local camera = workspace.CurrentCamera
			if camera then
				for model, entry in entries do
					look(model, entry, camera.CFrame.Position)
				end
			end
			task.wait(EVERY)
		end
	end)
end

return DecorClips
