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
-- One that is being ridden hangs from its rider on the server's welds (RideService): it is
-- never moved here, only its legs go as fast as the rider does.
--
-- Animals have no collisions. The server picks legs on which they stay clear of
-- each other (AnimalHerd); nothing here has to.
--
-- Workspace.ClientAnimatorThrottling is Disabled in default.project.json:
-- with it on, Roblox updates the poses of animals that are small on screen
-- less often when many are near, while this script still slides them every
-- frame, so they seem to glide.
--
-- Cost control:
--   * Animals further than ANIMATE_DISTANCE (times their size) from the camera are skipped and
--     their tracks stopped. They still end up in the right spot because the
--     server snaps them at the end of every leg.
--   * One that is out of view is only moved a few times a second.
--   * The ground under a leg is looked up once per stud or so, not every frame.
--   * Only animals close enough to see their eyes blink.
--   * Tracks load the first time an animal comes close, not on spawn, and
--     Animation objects are shared per clip.
--
-- Clips download like textures do, and on a phone that can take a while or fail.
-- The ones every animal needs are fetched as soon as its species is anywhere
-- around, tried again until they are in (fetch), and one that appears close by
-- stays hidden for a moment until it has them, or it would glide.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ContentProvider = game:GetService("ContentProvider")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local Riding = require(Shared:WaitForChild("Riding"))

local AnimalAnimator = {}

local ANIMATE_DISTANCE = 220 -- for a 1x animal; big ones are seen from further off
local FURTHEST = 1000 -- StreamingTargetRadius: there is nothing beyond it anyway
local CHECK_INTERVAL = 0.5 -- seconds between distance checks per animal
local CATCH_UP = 8 -- how quickly it closes the gap to where the server has it, per second
local JUMP = 16 -- studs (more for big ones): a gap wider than this is a real teleport
local STEADY = 0.25 -- seconds the legs keep going after a leg, as the next one is on its way
local FADE = 0.25 -- seconds to blend from one clip to the next
local RIDDEN_EASE = 10 -- how quickly a ridden one's legs follow its rider's speed, per second
local UNSEEN_INTERVAL = 0.2 -- seconds between moves of one that is out of view
-- Blinks: the Blink clip keys only the eyelids, so it plays over whatever the
-- animal is doing. Squint has a higher priority and wins over it.
local BLINK_DISTANCE = 70 -- studs; further off nobody sees the eyes of a 1x animal
local BLINK_EVERY = { 2.5, 7 } -- seconds from one blink to the next, at random
local BLINK_TWICE = 0.15 -- how often a second one follows right away
local BLINK_AGAIN = 0.45 -- seconds until that one
local GROUND_STEP = 1 -- studs between looks at the ground along a leg (times the animal's size)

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
local GAITS = Animals.GAITS
local MAX_FALLBACK_RATE = 3
local LOAD_WAIT = 2 -- seconds for a clip to download before another gait stands in

type Entry = {
	model: Model,
	species: string,
	clips: string, -- whose clips it plays (Animals.clipsOf)
	animator: Animator?,
	tracks: { [string]: AnimationTrack },
	empty: { [string]: number }, -- since when a clip is in but its track isn't filled
	waiting: { [string]: number }, -- since when a clip has been wanted that isn't there yet
	current: string?,
	oneShotDone: string?, -- a one-shot state whose clip has finished
	active: boolean,
	nextCheck: number,
	nextBlink: number,
	faded: number?, -- how see-through it is now, going through a portal
	loading: boolean?, -- hidden until its texture has downloaded
	shown: CFrame?, -- where this script last put it
	yaw: number, -- which way it faces (it turns, not snaps)
	rest: CFrame?, -- where the server has it while it stands
	leg: number?, -- MoveStart of the leg it is on
	gap: Vector3, -- from where the server has it to where it is shown; shrinks to nothing
	movedAt: number, -- when it was last on its way somewhere
	speed: number, -- of its last leg
	backwards: boolean, -- that one was backing away from a trough
	owed: number, -- seconds since it was last moved, while it is out of view
	heights: { [number]: number }, -- the ground along its leg, by step (Animals.along)
	heightsOf: number?, -- MoveStart of the leg they belong to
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

-- Clips that have downloaded, and those on their way, by animation key.
local FIRST_CLIPS = { "Walk", "Idle", "Run", "Graze" } -- what an animal does all day
local NEEDED = { "Walk", "Idle" } -- without these it isn't shown yet
local FETCH_AGAIN = { 1, 2, 4, 8, 15 } -- seconds before trying again; the last one repeats
local fetched: { [string]: boolean } = {}
local fetching: { [string]: boolean } = {}

-- Downloads a clip, and keeps trying: a phone on a poor connection drops some,
-- and Roblox doesn't ask for them again by itself.
local function fetch(key: string, anim: Animation)
	if fetched[key] or fetching[key] then
		return
	elseif not string.find(anim.AnimationId, "^rbxassetid://") then
		fetched[key] = true -- built in Studio: there is nothing to download
		return
	end
	fetching[key] = true
	task.spawn(function()
		local try = 0
		while true do
			local failed = false
			local ok = pcall(ContentProvider.PreloadAsync, ContentProvider, { anim }, function(_: any, status: any)
				failed = failed or status ~= Enum.AssetFetchStatus.Success
			end)
			if (ok and not failed) or fetched[key] then
				break
			end
			try += 1
			task.wait(FETCH_AGAIN[math.min(try, #FETCH_AGAIN)])
		end
		fetching[key] = nil
		fetched[key] = true
	end)
end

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
	fetch(key, anim)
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
	-- Roblox poses animals less often when frames are slow or many are around, while
	-- they are still slid along every frame: they would glide.
	pcall(function()
		(animator :: any).PreferLodEnabled = false
	end)
	return animator :: Animator
end

-- A track made while its clip couldn't be downloaded stays empty for good. Once
-- the clip is in after all, a new one takes its place.
local EMPTY_FOR = 1 -- seconds a track may take to fill once its clip is in
local function refill(e: Entry, clip: string, t: AnimationTrack): boolean
	if t.Length > 0 then
		fetched[e.clips .. "_" .. clip] = true
		e.empty[clip] = nil
		return false
	elseif not fetched[e.clips .. "_" .. clip] then
		return false
	end
	local since = e.empty[clip] or os.clock()
	e.empty[clip] = since
	if os.clock() - since < EMPTY_FOR then
		return false
	end
	e.empty[clip] = nil
	t:Stop(0)
	t:Destroy()
	e.tracks[clip] = nil
	if e.current == clip then
		e.current = nil
	end
	return true
end

local function track(e: Entry, clip: string): AnimationTrack?
	local t = e.tracks[clip]
	if t and not refill(e, clip, t) then
		return t
	end
	local animator = e.animator
	if not animator then
		return nil
	end
	local anim = animationFor(e.clips, clip)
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
	local held = if e.current == clip then e.tracks[clip] else nil
	if e.current == clip and not (held and refill(e, clip, held)) then
		local t = held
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
	-- A clip whose animation hasn't downloaded yet (Length 0) poses nothing:
	-- switching now would leave the animal in its rest pose until it arrives
	-- (a duck snapped upright as the noose landed). Keep the old clip going
	-- and try again next frame; LoadAnimation has already started the download.
	if t.Length <= 0 and old and old.IsPlaying then
		local since = e.waiting[clip] or os.clock()
		e.waiting[clip] = since
		-- One that never comes would leave it sliding along in its old pose: use the
		-- next best gait until it does.
		if GAITS[clip] and not GAITS[e.current or ""] and os.clock() - since > LOAD_WAIT then
			for _, alt in FALLBACKS[clip] do
				local other = track(e, alt)
				if other and other.Length > 0 then
					local ratio = Animals.speed(e.species, clip) / math.max(Animals.speed(e.species, alt), 0.1)
					play(e, alt, math.clamp(rate * ratio, -MAX_FALLBACK_RATE, MAX_FALLBACK_RATE))
					return
				end
			end
		end
		return
	end
	e.waiting[clip] = nil
	if old then
		old:Stop(FADE)
	end
	t:Play(FADE, 1, rate)
	-- Start idle-type loops at a random point so herds don't move in sync. One that is
	-- held still (the chase's standoff) stays at its start, where the mouth is shut.
	if rate ~= 0 and (clip == "Idle" or clip == "Graze" or clip == "Exhausted") then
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

-- Starts downloading an animal's clips ahead of need (a chase's standoff
-- gives several seconds before Flee, Struggle and Exhausted are wanted).
function AnimalAnimator.preload(model: Model, clips: { string })
	local e = entries[model]
	if not e then
		return
	end
	e.animator = e.animator or findAnimator(model)
	local anims: { Instance } = {}
	for _, clip in clips do
		track(e, clip)
		local anim = animationFor(e.clips, clip)
		if anim then
			table.insert(anims, anim)
		end
	end
	if #anims > 0 then
		task.spawn(function()
			pcall(function()
				game:GetService("ContentProvider"):PreloadAsync(anims)
			end)
		end)
	end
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

-- The clip an animal is playing now, and its track. Nil while it isn't animated.
function AnimalAnimator.playing(model: Model): (string?, AnimationTrack?)
	local e = entries[model]
	local clip = e and e.current
	if not e or not clip then
		return nil, nil
	end
	return clip, e.tracks[clip]
end

-- Every animal that is being animated now, with its species and clip.
function AnimalAnimator.each(fn: (Model, string, string) -> ())
	for model, e in entries do
		if e.active and e.current and not e.loading then
			fn(model, e.species, e.current)
		end
	end
end

-- A colour's texture downloads the first time an animal of that colour
-- reaches this client, and until then Roblox draws the mesh plain grey.
-- Animals stream in up to StreamingTargetRadius away, far beyond where you
-- can make them out, so the texture almost always loads unseen. For one that
-- appears close by before its texture is in (a pen, a chase), it stays hidden
-- until the texture is ready, at most TEXTURE_WAIT seconds. Only the colours
-- that come near are ever loaded, so joining costs nothing extra and zones
-- the player isn't in use no memory.
local TEXTURE_WAIT = 4
local textureReady: { [string]: boolean } = {}
local textureLoading: { [string]: { () -> () } } = {}

local function textureKey(model: Model): string
	local ids = {}
	for _, d in model:GetDescendants() do
		if d:IsA("MeshPart") and d.TextureID ~= "" then
			table.insert(ids, d.TextureID)
		elseif d:IsA("SurfaceAppearance") then
			table.insert(ids, d.ColorMapContent.Uri or "") -- scripts may not read ColorMap itself
		end
	end
	return table.concat(ids, "|")
end

local function clipsIn(species: string): boolean
	for _, clip in NEEDED do
		local key = species .. "_" .. clip
		if animationCache[key] and not fetched[key] then
			return false
		end
	end
	return true
end

local function whenReady(e: Entry)
	local model = e.model
	for _, clip in if Animals.SPECIES[e.species] then FIRST_CLIPS else {} do
		animationFor(e.clips, clip) -- starts its download
	end
	local key = textureKey(model)
	local textured = key == "" or textureReady[key] == true
	if textured and clipsIn(e.clips) then
		return
	end
	local hiddenAt = os.clock()
	local function show()
		if e.loading then
			e.loading = false
			if entries[model] == e then
				for _, d in model:GetDescendants() do
					if d:IsA("BasePart") then
						d.LocalTransparencyModifier = e.faded or 0
					end
				end
			end
		end
	end
	e.loading = true
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = 1
		end
	end
	task.delay(TEXTURE_WAIT, show)
	-- Its texture is in: now its clips, for what is left of the time.
	local function showMoving()
		while not clipsIn(e.clips) and os.clock() - hiddenAt < TEXTURE_WAIT do
			task.wait(0.1)
		end
		show()
	end
	if textured then
		task.spawn(showMoving)
		return
	end
	local waiting = textureLoading[key]
	if waiting then
		table.insert(waiting, showMoving)
		return
	end
	waiting = { showMoving }
	textureLoading[key] = waiting
	task.spawn(function()
		-- A texture Roblox is still processing after an upload reports
		-- Failure for a second or two, then loads: try again a few times.
		for _ = 1, 4 do
			local failed = false
			pcall(ContentProvider.PreloadAsync, ContentProvider, { model }, function(_: any, status: any)
				if status ~= Enum.AssetFetchStatus.Success then
					failed = true
				end
			end)
			if not failed then
				break
			end
			task.wait(1)
		end
		textureReady[key] = true
		textureLoading[key] = nil
		for _, f in waiting :: { () -> () } do
			task.spawn(f)
		end
	end)
end

local function add(model: Instance)
	if not model:IsA("Model") or entries[model] then
		return
	end
	local species = (model:GetAttribute("Species") :: string?) or Animals.speciesOf(model.Name)
	entries[model] = {
		model = model,
		species = species,
		clips = Animals.clipsOf((model:GetAttribute("Variant") :: string?) or model.Name, species),
		animator = nil,
		tracks = {},
		waiting = {},
		empty = {},
		current = nil,
		oneShotDone = nil,
		active = false,
		nextCheck = 0,
		nextBlink = os.clock() + math.random() * BLINK_EVERY[2],
		yaw = 0,
		gap = Vector3.zero,
		movedAt = -math.huge,
		speed = 0,
		backwards = false,
		owed = 0,
		heights = {},
	}
	whenReady(entries[model])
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
-- once its middle does. A giant can be let go with its tail still in the dark:
-- it comes back over FADE_BACK seconds then, not at once.
local FADE_BACK = 0.8
local function fade(e: Entry, dt: number)
	local model = e.model
	local at = model:GetAttribute("PortalAt")
	local facing = model:GetAttribute("PortalFacing")
	local reach = model:GetAttribute("PortalReach")
	local hidden = 0
	if typeof(at) == "Vector3" and typeof(facing) == "Vector3" and type(reach) == "number" then
		local out = (model:GetPivot().Position - at):Dot(facing)
		hidden = math.clamp(1 - out / math.max(reach, 0.1), 0, 1)
	elseif e.faded then
		hidden = math.max(0, e.faded - dt / FADE_BACK)
	end
	local before = math.round((e.faded or 0) * 50) / 50
	e.faded = hidden
	hidden = math.round(hidden * 50) / 50
	if hidden == before then
		return
	end
	if e.loading then
		return -- shown (at this fade) once its texture is in
	end
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = hidden
		end
	end
end

local function yawOf(cf: CFrame): number
	local look = cf.LookVector
	return math.atan2(-look.X, -look.Z)
end

-- The server puts a model at the start or the end of a leg, already turned.
-- Remember that as where it stands, and leave it where it is shown for now.
local function keep(e: Entry)
	local shown = e.shown
	if not shown or e.model:GetAttribute(Riding.RIDER) then
		return
	end
	local pivot = e.model:GetPivot()
	if (pivot.Position - shown.Position).Magnitude > 0.01 or pivot.LookVector:Dot(shown.LookVector) < 0.99999 then
		e.rest = pivot
		e.model:PivotTo(shown)
	end
end

-- Moves an animal along its leg, or to where it stands. It never jumps: what
-- is left of the way to where the server has it is made up in a moment, and it
-- turns at its own rate. Returns the clip and its rate.
local function move(e: Entry, state: string, dt: number, now: number): (string, number)
	local model = e.model
	local size = Animals.sizeOf(model)
	keep(e)
	local shown: CFrame = e.shown or model:GetPivot()
	if not e.shown then
		e.yaw = yawOf(shown)
		e.rest = shown
		e.gap = Vector3.zero
		e.leg = nil
	end

	local start = model:GetAttribute("MoveStart") :: number?
	local from = model:GetAttribute("MoveFrom") :: Vector3?
	local to = model:GetAttribute("MoveTo") :: Vector3?
	local here: Vector3
	local wantYaw = e.yaw
	local leg: number? = nil
	if Animals.GAITS[state] and start and from and to then
		leg = start
		local v = (model:GetAttribute("MoveSpeed") :: number?) or Animals.pace(e.species, state, size)
		local alpha: number
		if e.heightsOf ~= start then
			e.heightsOf = start
			table.clear(e.heights)
		end
		here, alpha = Animals.along(from, to, v, start, e.heights, GROUND_STEP * math.max(1, size))
		if (Vector3.new(to.X - from.X, 0, to.Z - from.Z)).Magnitude > 1e-3 then
			wantYaw = math.atan2(from.X - to.X, from.Z - to.Z)
			e.backwards = model:GetAttribute("MoveBack") == true
			if e.backwards then
				wantYaw += math.pi
			end
		end
		e.rest = CFrame.new(here) * CFrame.Angles(0, wantYaw, 0) -- it stops here if the server says no more
		-- A short leg can be over before word of it gets here: it still counts.
		if alpha < 1 or e.leg ~= start then
			e.movedAt = now
			e.speed = v
		end
	else
		local rest = e.rest or shown
		here = rest.Position
		wantYaw = yawOf(rest)
	end
	if e.leg ~= leg or not leg then
		-- Somewhere else all of a sudden: carry on from where it is shown.
		e.leg = leg
		e.gap = shown.Position - here
		if e.gap.Magnitude > JUMP * math.max(1, size) then
			e.gap = Vector3.zero
			e.yaw = wantYaw
		end
	end
	local caughtUp = e.gap.Magnitude
	e.gap *= math.exp(-CATCH_UP * dt)
	caughtUp = (caughtUp - e.gap.Magnitude) / math.max(dt, 1e-3) -- studs/s
	if e.gap.Magnitude < 0.01 then
		e.gap = Vector3.zero
	end
	here += e.gap

	local off = (wantYaw - e.yaw + math.pi) % (2 * math.pi) - math.pi
	local turned = if math.abs(off) < 0.002 then off else off * (1 - math.exp(-Animals.turnRate(size) * dt))
	e.yaw += turned
	if turned ~= 0 or (here - shown.Position).Magnitude > 0.001 then
		shown = CFrame.new(here) * CFrame.Angles(0, e.yaw, 0)
		model:PivotTo(shown)
	end
	e.shown = shown

	-- Its legs go while it is on its way, between two legs that follow each
	-- other, and while it turns.
	local stride = Animals.speed(e.species, "Walk", size)
	local turning = math.abs(turned) / math.max(dt, 1e-3) * stride * 0.5 -- studs/s at its feet, roughly
	local v = if now - e.movedAt < STEADY then e.speed else 0
	-- Making up what is left of the way is walking too, or it would slide there.
	if caughtUp > stride * 0.25 then
		v = math.max(v, caughtUp)
	end
	if v == 0 and turning < stride * 0.1 then
		return (if Animals.GAITS[state] then "Idle" else state), 1
	end
	if e.backwards and now - e.movedAt < STEADY then
		return "Walk", -math.min(math.max(v, turning) / stride, Animals.MAX_CLIP_RATE)
	end
	return Animals.gaitAt(e.species, math.max(v, turning), size, e.current)
end

-- The clip and rate for one with a rider on its back.
local function carry(e: Entry, userId: any, dt: number): (string, number)
	local model = e.model
	local size = Animals.sizeOf(model)
	local rider = if type(userId) == "number" then Players:GetPlayerByUserId(userId) else nil
	local root = rider and rider.Character and rider.Character:FindFirstChild("HumanoidRootPart")
	local v = 0
	if root and root:IsA("BasePart") then
		local velocity = root.AssemblyLinearVelocity
		v = Vector3.new(velocity.X, 0, velocity.Z).Magnitude
	end
	-- Smoothed: for other players it comes in steps.
	e.speed += (v - e.speed) * (1 - math.exp(-RIDDEN_EASE * dt))
	local yaw = yawOf(model:GetPivot())
	local turned = (yaw - e.yaw + math.pi) % (2 * math.pi) - math.pi
	e.yaw = yaw
	local stride = Animals.speed(e.species, "Walk", size)
	-- Its feet go round when it turns on the spot.
	v = math.max(e.speed, math.min(math.abs(turned) / math.max(dt, 1e-3), 4) * stride * 0.5)
	if v < math.max(0.5, stride * 0.15) then
		return Riding.STILL[e.species] or "Idle", 1
	end
	return Animals.gaitAt(e.species, v, size, e.current)
end

-- Could any of it be on screen? Generous: its shadow and its turn count too.
local function inView(camera: Camera, cf: CFrame, at: Vector3, size: number): boolean
	local p = cf:PointToObjectSpace(at)
	local room = 12 * math.max(1, size)
	local depth = -p.Z
	if depth < -room then
		return false
	end
	local view = camera.ViewportSize
	local up = math.tan(math.rad(camera.FieldOfView) / 2)
	local side = up * view.X / math.max(view.Y, 1)
	local d = math.max(depth, 0)
	return math.abs(p.X) < d * side + room * math.sqrt(1 + side * side) and math.abs(p.Y) < d * up + room * math.sqrt(1 + up * up)
end

-- One blink, if somebody can see it, and when the next one is due.
local function blink(e: Entry, camera: Camera, now: number)
	local soon = math.random() < BLINK_TWICE
	e.nextBlink = now + (if soon then BLINK_AGAIN else BLINK_EVERY[1] + math.random() * (BLINK_EVERY[2] - BLINK_EVERY[1]))
	local size = Animals.sizeOf(e.model)
	local at = e.model:GetPivot().Position
	if e.loading or (at - camera.CFrame.Position).Magnitude > BLINK_DISTANCE * math.max(1, size) or not inView(camera, camera.CFrame, at, size) then
		return
	end
	local t = track(e, "Blink")
	if t and t.Length > 0 and not t.IsPlaying then
		t.Priority = Enum.AnimationPriority.Idle -- over the clips it plays all day
		t:Play(0, 1, math.clamp(size ^ -0.25, 0.6, 1)) -- big ones are slower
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
			local reach = math.min(ANIMATE_DISTANCE * math.max(1, Animals.sizeOf(model)), FURTHEST)
			local near = override ~= nil or (model:GetPivot().Position - camPos).Magnitude < reach
			if near and not e.active and model:FindFirstChildWhichIsA("Bone", true) then
				e.active = true
				e.animator = e.animator or findAnimator(model)
			elseif not near and e.active then
				e.active = false
				e.shown = nil
				stopAll(e)
			end
		end
		fade(e, dt)
		if not e.active or not Animals.SPECIES[e.species] then
			continue
		end
		if now >= e.nextBlink then
			blink(e, camera, now)
		end
		local passed = dt
		if not override then
			e.owed += dt
			local shown = e.shown
			if shown and not model:GetAttribute(Riding.RIDER) and e.owed < UNSEEN_INTERVAL and not inView(camera, camera.CFrame, shown.Position, Animals.sizeOf(model)) then
				continue
			end
			passed = e.owed
		end
		e.owed = 0
		local state = (model:GetAttribute("AnimalState") :: string?) or "Idle"
		local riderId = model:GetAttribute(Riding.RIDER)
		local clip: string, rate: number
		if override then
			clip, rate = override(dt)
			e.shown = nil -- the caller moves it; carry on from there when it lets go
		elseif riderId then
			e.shown = nil
			clip, rate = carry(e, riderId, passed)
		else
			clip, rate = move(e, state, passed, now)
		end
		play(e, oneShot(e, clip), rate)
	end
end

-- For the numbers in the Admin menu (UI/PhoneStats.luau). `gliding`: on its way
-- somewhere with no clip that moves its legs. `held`: Roblox didn't pose it this frame.
export type Counts = { animals: number, active: number, moving: number, gliding: number, held: number, clips: number }
function AnimalAnimator.counts(): Counts
	local c: Counts = { animals = 0, active = 0, moving = 0, gliding = 0, held = 0, clips = 0 }
	local now = os.clock()
	for _, e in entries do
		c.animals += 1
		if e.active then
			c.active += 1
			local ok, held = pcall(function()
				return (e.animator :: any).EvaluationThrottled
			end)
			if ok and held then
				c.held += 1
			end
			if now - e.movedAt < STEADY then
				c.moving += 1
				local t = if e.current then e.tracks[e.current] else nil
				if not t or t.Length <= 0 or not t.IsPlaying or not GAITS[e.current :: string] then
					c.gliding += 1
				end
			end
		end
	end
	for _ in fetching do
		c.clips += 1
	end
	return c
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
	-- What the server sent since then must not show for a frame.
	RunService.PreRender:Connect(function()
		for model, e in entries do
			if e.active and not overrides[model] then
				keep(e)
			end
		end
	end)
end

return AnimalAnimator
