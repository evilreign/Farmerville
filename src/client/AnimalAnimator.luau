--!strict
-- Animates farm animals (models tagged FV_Animal, see src/shared/Animals.luau):
-- poses their bones from the baked clip data (Shared.AnimalClips.<Species>)
-- and slides moving animals along the leg the server set, so the server never
-- has to move them every frame. No Animator or uploaded animations involved.
--
-- Cost control:
--   * Animals further than ANIMATE_DISTANCE from the camera are skipped
--     entirely. They still end up in the right spot because the server snaps
--     them at the end of every leg.
--   * Animals beyond FULL_RATE_DISTANCE are posed FAR_RATE times a second
--     instead of every frame.
--   * Clip data is turned into CFrames once per species, on first use.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Animals = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Animals"))

local AnimalAnimator = {}

local ANIMATE_DISTANCE = 160
local FULL_RATE_DISTANCE = 60
local FAR_RATE = 15 -- poses per second beyond FULL_RATE_DISTANCE
local CHECK_INTERVAL = 0.5 -- seconds between distance checks per animal
local FADE = 0.25 -- seconds to blend from one clip to the next

type Clip = { frames: number, fps: number, tracks: { [string]: { CFrame } } }
type SpeciesClips = { clips: { [string]: Clip }, bones: { string } }

type Entry = {
	model: Model,
	species: string,
	bones: { [string]: Bone }?,
	clip: string?,
	time: number, -- seconds into the current clip (already scaled by speed)
	prevClip: string?,
	prevTime: number,
	fade: number, -- 0..1, weight of the current clip over prevClip
	active: boolean,
	nextCheck: number,
	interval: number,
	sinceUpdate: number,
}

local entries: { [Model]: Entry } = {}

-- Client-side takeover of one animal (the chase cinematic): `fn(dt)` returns
-- the clip to play and its playback rate. The caller moves the model itself;
-- the server's movement attributes are ignored while an override is set.
export type Override = (dt: number) -> (string, number)
local overrides: { [Model]: Override } = {}
function AnimalAnimator.setOverride(model: Model, fn: Override?)
	overrides[model] = fn
end
local speciesCache: { [string]: SpeciesClips | false } = {}
local warned: { [string]: boolean } = {}

local function speciesClips(species: string): SpeciesClips?
	local cached = speciesCache[species]
	if cached ~= nil then
		return if cached then cached else nil
	end
	local data = Animals.clipData(species)
	if not data then
		speciesCache[species] = false
		if not warned[species] then
			warned[species] = true
			warn("[Farmerville] No clip data for " .. species .. " (Shared.AnimalClips." .. species .. ")")
		end
		return nil
	end
	local out: SpeciesClips = { clips = {}, bones = {} }
	local seen: { [string]: boolean } = {}
	for name, c in data.clips do
		local tracks: { [string]: { CFrame } } = {}
		for bone, flat in c.tracks do
			local list: { CFrame } = {}
			for i = 1, #flat, 7 do
				table.insert(list, CFrame.new(flat[i], flat[i + 1], flat[i + 2], flat[i + 3], flat[i + 4], flat[i + 5], flat[i + 6]))
			end
			tracks[bone] = list
			if not seen[bone] then
				seen[bone] = true
				table.insert(out.bones, bone)
			end
		end
		out.clips[name] = { frames = c.frames, fps = data.fps, tracks = tracks }
	end
	speciesCache[species] = out
	return out
end

local function findBones(model: Model): { [string]: Bone }
	local bones = {}
	for _, d in model:GetDescendants() do
		if d:IsA("Bone") then
			bones[d.Name] = d
		end
	end
	return bones
end

-- Pose of one bone in a clip at `t` seconds (looping), or nil = rest pose.
local function sample(clip: Clip, bone: string, t: number): CFrame?
	local list = clip.tracks[bone]
	if not list then
		return nil
	end
	local n = #list
	if n == 1 then
		return list[1]
	end
	local f = (t * clip.fps) % clip.frames
	local i = math.floor(f)
	local a = list[i + 1]
	local b = list[math.min(i + 2, n)]
	return a:Lerp(b, f - i)
end

local IDENTITY = CFrame.identity

local function pose(e: Entry, sc: SpeciesClips)
	local bones = e.bones
	if not bones then
		return
	end
	local cur = if e.clip then sc.clips[e.clip] else nil
	local prev = if e.fade < 1 and e.prevClip then sc.clips[e.prevClip] else nil
	for _, name in sc.bones do
		local bone = bones[name]
		if bone then
			local cf = (if cur then sample(cur, name, e.time) else nil) or IDENTITY
			if prev then
				local pcf = sample(prev, name, e.prevTime) or IDENTITY
				cf = pcf:Lerp(cf, e.fade)
			end
			bone.Transform = cf
		end
	end
end

local function setClip(e: Entry, clip: string)
	if e.clip == clip then
		return
	end
	e.prevClip = e.clip
	e.prevTime = e.time
	e.fade = if e.prevClip then 0 else 1
	e.clip = clip
	-- Start idle-type clips at a random point so herds don't move in sync.
	e.time = if clip == "Idle" or clip == "Graze" then math.random() * 10 else 0
end

local function add(model: Instance)
	if not model:IsA("Model") or entries[model] then
		return
	end
	local species = (model:GetAttribute("Species") :: string?) or Animals.speciesOf(model.Name)
	entries[model] = {
		model = model,
		species = species,
		bones = nil,
		clip = nil,
		time = 0,
		prevClip = nil,
		prevTime = 0,
		fade = 1,
		active = false,
		nextCheck = 0,
		interval = 0,
		sinceUpdate = 0,
	}
end

local function remove(model: Instance)
	entries[model :: Model] = nil
	overrides[model :: Model] = nil
end

local function step(dt: number)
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
			local dist = (model:GetPivot().Position - camPos).Magnitude
			e.interval = if dist < FULL_RATE_DISTANCE then 0 else 1 / FAR_RATE
			e.active = dist < ANIMATE_DISTANCE
			if e.active and not e.bones then
				e.bones = findBones(model)
			end
		end
		local override = overrides[model]
		if override then
			e.active = true
			e.interval = 0
			if not e.bones then
				e.bones = findBones(model)
			end
		end
		if not e.active then
			continue
		end
		local sc = speciesClips(e.species)
		local spec = Animals.SPECIES[e.species]
		if not sc or not spec then
			continue
		end

		-- Which clip, how fast, and where the model is along its leg.
		local state = (model:GetAttribute("AnimalState") :: string?) or "Idle"
		local clip = if state == "Graze" then "Graze" else "Idle"
		local rate = 1
		local start = model:GetAttribute("MoveStart") :: number?
		if override then
			clip, rate = override(dt)
		elseif start and (state == "Walk" or state == "Run") then
			local from = model:GetAttribute("MoveFrom") :: Vector3?
			local to = model:GetAttribute("MoveTo") :: Vector3?
			local v = (model:GetAttribute("MoveSpeed") :: number?) or spec.walkSpeed
			if from and to then
				local dur = (to - from).Magnitude / math.max(v, 0.01)
				local alpha = if dur > 0 then math.clamp((serverNow - start) / dur, 0, 1) else 1
				model:PivotTo(CFrame.new(from:Lerp(to, alpha)) * Animals.flatYaw(from, to))
				if alpha < 1 then
					clip = state
					rate = v / (if state == "Run" then spec.runSpeed else spec.walkSpeed)
				end
			end
		end
		setClip(e, clip)

		e.time += dt * rate
		e.prevTime += dt
		if e.fade < 1 then
			e.fade = math.min(1, e.fade + dt / FADE)
		end
		e.sinceUpdate += dt
		if e.sinceUpdate >= e.interval then
			e.sinceUpdate = 0
			pose(e, sc)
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
	-- Heartbeat is the last step before the frame renders.
	RunService.Heartbeat:Connect(step)
end

return AnimalAnimator
