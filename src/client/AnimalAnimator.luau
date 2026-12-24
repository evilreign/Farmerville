--!strict
-- Plays the animals' animations (models tagged FV_Animal, see
-- src/shared/Animals.luau) through each model's Animator, and slides moving
-- animals along the leg the server set, so the server never has to move them
-- every frame.
--
-- Clips come from Animals.clipSource: a published id when there is one, or
-- the animation Studio imported (ReplicatedStorage.Assets.Animals.Clips),
-- registered with AnimationClipProvider (that only works in Studio; publish
-- the clips before going live, docs/ANIMALS.md).
--
-- Animals pass straight through each other: they have no collisions, and
-- AnimalNav leaves them out of what is in the way.
--
-- Workspace.ClientAnimatorThrottling is Disabled in default.project.json:
-- with it on, Roblox updates the poses of animals that are small on screen
-- less often when many are near, while this script still slides them every
-- frame, so they seem to glide.
--
-- Cost control:
--   * Animals further than ANIMATE_DISTANCE from the camera are skipped and
--     their tracks stopped. They still end up in the right spot because the
--     server snaps them at the end of every leg.
--   * Tracks load the first time an animal comes close, not on spawn, and
--     Animation objects are shared per clip.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local PenWalk = require(Shared:WaitForChild("PenWalk"))

local AnimalAnimator = {}

local ANIMATE_DISTANCE = 200
local CHECK_INTERVAL = 0.5 -- seconds between distance checks per animal
local TURN_RATE = PenWalk.TURN_RATE -- how quickly a walking animal swings round to a new heading
local FADE = 0.25 -- seconds to blend from one clip to the next

-- What to play when a species' clip is missing, best first.
local FALLBACKS: { [string]: { string } } = {
	Walk = { "Run", "Flee" },
	Run = { "Flee", "Walk" },
	Flee = { "Run", "Walk" },
	Struggle = { "Flee", "Run", "Walk", "Idle" },
	Graze = { "Idle" },
	Startle = { "Idle" },
	Exhausted = { "Idle" },
}
local GAITS = { Walk = true, Run = true, Flee = true }
local MAX_FALLBACK_RATE = 3

type Entry = {
	model: Model,
	species: string,
	animator: Animator?,
	tracks: { [string]: AnimationTrack },
	current: string?,
	oneShotDone: string?, -- a one-shot state whose clip has finished
	active: boolean,
	nextCheck: number,
	faded: number?, -- how see-through it is now, going through a portal
	yaw: number?, -- which way it faces while walking (it turns, not snaps)
}

local entries: { [Model]: Entry } = {}

-- Client-side takeover of one animal (the chase cinematic): `fn(dt)` returns
-- the clip to play and its playback rate. The caller moves the model itself;
-- the server's movement attributes are ignored while an override is set.
-- Any clip in Animals.CLIPS works (Startle plays once and then holds Idle
-- unless the override switches clip).
export type Override = (dt: number) -> (string, number)
local overrides: { [Model]: Override } = {}
function AnimalAnimator.setOverride(model: Model, fn: Override?)
	overrides[model] = fn
end

local RETRY = 3 -- seconds before looking again for a clip that wasn't there
local animationCache: { [string]: Animation } = {}
local retryAt: { [string]: number } = {} -- it may just not have replicated yet
local warned: { [string]: boolean } = {}

-- Shared Animation object for species/clip, or nil if the clip isn't available.
local function animationFor(species: string, clip: string): Animation?
	local key = species .. "_" .. clip
	local cached = animationCache[key]
	if cached then
		return cached
	elseif os.clock() < (retryAt[key] or 0) then
		return nil
	end
	local source = Animals.clipSource(species, clip)
	local id: string? = nil
	if typeof(source) == "string" then
		id = source
	elseif typeof(source) == "Instance" then
		local ok, result = pcall(function()
			return game:GetService("AnimationClipProvider"):RegisterAnimationClip(source :: any)
		end)
		if ok then
			id = result
		elseif not warned[key] then
			warned[key] = true
			warn("[Farmerville] Can't play " .. key .. " here until it is published (docs/ANIMALS.md): " .. tostring(result))
		end
	end
	if not id then
		retryAt[key] = os.clock() + RETRY
		if not warned[key] then
			warned[key] = true
			warn("[Farmerville] No animation for " .. key .. " (docs/ANIMALS.md, import steps)")
		end
		return nil
	end
	local anim = Instance.new("Animation")
	anim.Name = key
	anim.AnimationId = id
	animationCache[key] = anim
	return anim
end

local function findAnimator(model: Model): Animator
	local controller = model:FindFirstChildOfClass("AnimationController")
	if not controller then
		controller = Instance.new("AnimationController")
		;(controller :: Instance).Parent = model
	end
	local animator = (controller :: Instance):FindFirstChildOfClass("Animator")
	if not animator then
		animator = Instance.new("Animator")
		;(animator :: Instance).Parent = controller
	end
	return animator :: Animator
end

local function track(e: Entry, clip: string): AnimationTrack?
	local t = e.tracks[clip]
	if t then
		return t
	end
	local animator = e.animator
	if not animator then
		return nil
	end
	local anim = animationFor(e.species, clip)
	if not anim then
		return nil
	end
	local ok, loaded = pcall(function()
		return animator:LoadAnimation(anim)
	end)
	if not ok then
		return nil
	end
	loaded.Looped = not Animals.ONE_SHOT[clip]
	loaded.Priority = Enum.AnimationPriority.Core
	e.tracks[clip] = loaded
	return loaded
end

local function play(e: Entry, clip: string, rate: number)
	if e.current == clip then
		local t = e.tracks[clip]
		if t and not t.IsPlaying and not Animals.ONE_SHOT[clip] then
			t:Play(FADE, 1, rate) -- a loop that something else stopped
		elseif t and math.abs(t.Speed - rate) > 0.02 then
			t:AdjustSpeed(rate)
		end
		return
	end
	local t = track(e, clip)
	if not t then
		-- Missing clip (not imported): play the nearest clip that exists, so a
		-- moving animal still moves its legs instead of gliding. A gait stands
		-- in for another at the speed that keeps its feet planted.
		for _, alt in FALLBACKS[clip] or { "Idle" } do
			if track(e, alt) then
				local ratio = 1
				if GAITS[clip] and GAITS[alt] then
					ratio = Animals.speed(e.species, clip) / math.max(Animals.speed(e.species, alt), 0.1)
				end
				play(e, alt, math.min(rate * ratio, MAX_FALLBACK_RATE))
				return
			end
		end
		return
	end
	local old = if e.current then e.tracks[e.current] else nil
	if old then
		old:Stop(FADE)
	end
	t:Play(FADE, 1, rate)
	-- Start idle-type loops at a random point so herds don't move in sync.
	if clip == "Idle" or clip == "Graze" or clip == "Exhausted" then
		t.TimePosition = math.random() * math.max(t.Length, 0.1)
	end
	e.current = clip
end

local function stopAll(e: Entry)
	for _, t in e.tracks do
		t:Stop(FADE)
	end
	e.current = nil
end

-- The AnimationTrack an animal uses for `clip` (loaded on demand), e.g. to
-- read its Length or listen for markers. Nil if the clip isn't available.
function AnimalAnimator.track(model: Model, clip: string): AnimationTrack?
	local e = entries[model]
	if not e then
		return nil
	end
	e.animator = e.animator or findAnimator(model)
	return track(e, clip)
end

local function add(model: Instance)
	if not model:IsA("Model") or entries[model] then
		return
	end
	local species = (model:GetAttribute("Species") :: string?) or Animals.speciesOf(model.Name)
	entries[model] = {
		model = model,
		species = species,
		animator = nil,
		tracks = {},
		current = nil,
		oneShotDone = nil,
		active = false,
		nextCheck = 0,
	}
end

local function remove(model: Instance)
	local e = entries[model :: Model]
	if e then
		stopAll(e)
		entries[model :: Model] = nil
	end
	overrides[model :: Model] = nil
end

-- A one-shot clip plays once; after that the animal stands (Idle) until the
-- clip is asked for again.
local function oneShot(e: Entry, clip: string): string
	if not Animals.ONE_SHOT[clip] then
		e.oneShotDone = nil
		return clip
	end
	if e.oneShotDone == clip then
		return "Idle"
	end
	local t = e.tracks[clip]
	if e.current == clip and t and not t.IsPlaying then
		e.oneShotDone = clip
		return "Idle"
	end
	return clip
end

-- An animal too big for the tunnel opening fades as it goes through
-- (Animals.enterPortal): fully there until its nose touches the dark, and gone
-- once its middle does.
local function fade(e: Entry)
	local model = e.model
	local at = model:GetAttribute("PortalAt")
	local facing = model:GetAttribute("PortalFacing")
	local reach = model:GetAttribute("PortalReach")
	local hidden = 0
	if typeof(at) == "Vector3" and typeof(facing) == "Vector3" and type(reach) == "number" then
		local out = (model:GetPivot().Position - at):Dot(facing)
		hidden = math.round(math.clamp(1 - out / math.max(reach, 0.1), 0, 1) * 50) / 50
	end
	if hidden == (e.faded or 0) then
		return
	end
	e.faded = hidden
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = hidden
		end
	end
end

local function step(dt: number)
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	local camPos = camera.CFrame.Position
	local now = os.clock()
	for model, e in entries do
		local override = overrides[model]
		if now >= e.nextCheck or (override and not e.active) then
			e.nextCheck = now + CHECK_INTERVAL * (0.8 + math.random() * 0.4)
			local near = override ~= nil or (model:GetPivot().Position - camPos).Magnitude < ANIMATE_DISTANCE
			if near and not e.active and model:FindFirstChildWhichIsA("Bone", true) then
				e.active = true
				e.animator = e.animator or findAnimator(model)
			elseif not near and e.active then
				e.active = false
				stopAll(e)
			end
		end
		fade(e)
		if not e.active or not Animals.SPECIES[e.species] then
			continue
		end

		-- Which clip, how fast, and where the model is along its leg.
		local state = (model:GetAttribute("AnimalState") :: string?) or "Idle"
		local clip = state
		local rate = 1
		if override then
			clip, rate = override(dt)
			e.yaw = nil
		elseif state == "Walk" or state == "Run" or state == "Flee" then
			clip = "Idle"
			local start = model:GetAttribute("MoveStart") :: number?
			local from = model:GetAttribute("MoveFrom") :: Vector3?
			local to = model:GetAttribute("MoveTo") :: Vector3?
			local natural = Animals.speed(e.species, state, Animals.sizeOf(model))
			local v = (model:GetAttribute("MoveSpeed") :: number?) or natural
			if start and from and to then
				local here, alpha = Animals.along(from, to, v, start)
				local flatLeg = Vector3.new(to.X - from.X, 0, to.Z - from.Z)
				if flatLeg.Magnitude > 1e-3 then
					local want = math.atan2(-flatLeg.X, -flatLeg.Z)
					local look = model:GetPivot().LookVector
					local yaw = e.yaw or math.atan2(-look.X, -look.Z)
					local off = (want - yaw + math.pi) % (2 * math.pi) - math.pi
					yaw += off * (1 - math.exp(-TURN_RATE * dt))
					e.yaw = yaw
					model:PivotTo(CFrame.new(here) * CFrame.Angles(0, yaw, 0))
				end
				if alpha < 1 then
					clip = state
					rate = v / natural
				end
			end
		else
			local look = model:GetPivot().LookVector
			e.yaw = math.atan2(-look.X, -look.Z)
		end
		play(e, oneShot(e, clip), rate)
	end
end

local started = false
function AnimalAnimator.start()
	if started then
		return
	end
	started = true
	for _, m in CollectionService:GetTagged(Animals.TAG) do
		add(m)
	end
	CollectionService:GetInstanceAddedSignal(Animals.TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(Animals.TAG):Connect(remove)
	RunService.Heartbeat:Connect(step)
end

return AnimalAnimator
