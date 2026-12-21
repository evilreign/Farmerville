--!strict
-- Plays the walk/run/idle/graze clips on farm animals (models tagged
-- FV_Animal, see src/shared/Animals.luau) and slides moving animals along the
-- leg the server set, so the server never has to move them every frame.
--
-- Cost control:
--   * Animals further than ANIMATE_DISTANCE from the camera are skipped
--     entirely (tracks stopped, no movement updates). They still pop to the
--     right spot because the server snaps them at the end of every leg.
--   * Tracks load the first time an animal comes close, not on spawn.
--   * Only nearby animals that are walking or running are re-positioned
--     each frame (one PivotTo each). Standing animals cost a table lookup.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Animals = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Animals"))

local AnimalAnimator = {}

local ANIMATE_DISTANCE = 160
local CHECK_INTERVAL = 0.5 -- seconds between distance checks per animal
local FADE = 0.25

type Entry = {
	model: Model,
	species: string,
	animator: Animator?,
	tracks: { [string]: AnimationTrack },
	current: string?,
	active: boolean,
	nextCheck: number,
}

local entries: { [Model]: Entry } = {}
local animationCache: { [string]: Animation } = {}
local warned: { [string]: boolean } = {}

-- Animation object for species/clip (published id, or a registered clip).
local function animationFor(species: string, clip: string): Animation?
	local key = species .. "_" .. clip
	local cached = animationCache[key]
	if cached then
		return cached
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
		end
	end
	if not id then
		if not warned[key] then
			warned[key] = true
			warn("[Farmerville] No animation for " .. key .. " (see docs/ANIMALS.md, step 3)")
		end
		return nil
	end
	local anim = Instance.new("Animation")
	anim.AnimationId = id
	animationCache[key] = anim
	return anim
end

local function ensureAnimator(model: Model): Animator?
	local controller = model:FindFirstChildOfClass("AnimationController")
	if not controller then
		-- A Humanoid would also work but is far more expensive.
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
	loaded.Looped = true
	loaded.Priority = Enum.AnimationPriority.Core
	e.tracks[clip] = loaded
	return loaded
end

local function play(e: Entry, clip: string, speed: number)
	if e.current ~= clip then
		local old = e.current and e.tracks[e.current]
		if old then
			old:Stop(FADE)
		end
		local t = track(e, clip)
		if t then
			-- Start idle-type clips at a random point so herds don't move in sync.
			t:Play(FADE, 1, speed)
			if clip == "Idle" or clip == "Graze" then
				t.TimePosition = math.random() * math.max(t.Length, 0.1)
			end
		end
		e.current = clip
	else
		local t = e.tracks[clip]
		if t and math.abs(t.Speed - speed) > 0.02 then
			t:AdjustSpeed(speed)
		end
	end
end

local function stopAll(e: Entry)
	for _, t in e.tracks do
		t:Stop(0)
	end
	e.current = nil
end

local function add(model: Instance)
	if not model:IsA("Model") or entries[model] then
		return
	end
	local species = model:GetAttribute("Species") :: string? or Animals.speciesOf(model.Name)
	entries[model] = {
		model = model,
		species = species,
		animator = nil,
		tracks = {},
		current = nil,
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
end

local function step()
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	local camPos = camera.CFrame.Position
	local now = os.clock()
	local serverNow = workspace:GetServerTimeNow()
	for model, e in entries do
		if now >= e.nextCheck then
			e.nextCheck = now + CHECK_INTERVAL * (0.8 + math.random() * 0.4)
			local near = (model:GetPivot().Position - camPos).Magnitude < ANIMATE_DISTANCE
			if near and not e.active then
				e.active = true
				e.animator = e.animator or ensureAnimator(model)
			elseif not near and e.active then
				e.active = false
				stopAll(e)
			end
		end
		if not e.active then
			continue
		end
		local state = (model:GetAttribute("AnimalState") :: string?) or "Idle"
		local spec = Animals.SPECIES[e.species]
		local start = model:GetAttribute("MoveStart") :: number?
		if start and (state == "Walk" or state == "Run") and spec then
			local from = model:GetAttribute("MoveFrom") :: Vector3?
			local to = model:GetAttribute("MoveTo") :: Vector3?
			local v = (model:GetAttribute("MoveSpeed") :: number?) or spec.walkSpeed
			if from and to then
				local dist = (to - from).Magnitude
				local dur = dist / math.max(v, 0.01)
				local alpha = if dur > 0 then math.clamp((serverNow - start) / dur, 0, 1) else 1
				local pos = from:Lerp(to, alpha)
				model:PivotTo(CFrame.new(pos) * Animals.flatYaw(from, to))
				if alpha < 1 then
					local clipSpeed = if state == "Run" then spec.runSpeed else spec.walkSpeed
					play(e, state, v / clipSpeed)
				else
					play(e, "Idle", 1)
				end
			end
		else
			play(e, if state == "Graze" then "Graze" else "Idle", 1)
		end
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
	RunService.RenderStepped:Connect(step)
end

return AnimalAnimator
