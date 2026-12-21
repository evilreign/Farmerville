--!strict
-- Animates farm animals (models tagged FV_Animal, see src/shared/Animals.luau):
-- poses their bones from the baked clip data (Shared.AnimalClips.<Species>,
-- mapped onto however Studio imported the rig, see solveSpecies)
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

-- Studio can turn, mirror or re-orient bones when it imports a .glb, so the
-- clip data stores each bone's deformation in the file's model space, and the
-- Bone.Transform values are worked out here from the imported bones:
--   1. fit how the file's space maps onto the imported rig (a mirror/turn of
--      X and Z, a uniform scale and an offset) from the bones' rest positions;
--   2. per frame, map each bone's deformation through that, and turn it into
--      the Bone.Transform that gives it, parent bones first.
-- Done once per species (all variants share one rig), then cached.
local SIGNS = { Vector3.new(1, 1, 1), Vector3.new(1, 1, -1), Vector3.new(-1, 1, -1), Vector3.new(-1, 1, 1) }

local function restFrames(model: Model): (BasePart?, { Bone }, { [Bone]: CFrame })
	-- Bones parent-first, and each bone's rest CFrame in its part's space.
	local order: { Bone } = {}
	local rest: { [Bone]: CFrame } = {}
	local part: BasePart? = nil
	local function walk(b: Bone, parentCf: CFrame)
		local cf = parentCf * b.CFrame
		rest[b] = cf
		table.insert(order, b)
		for _, c in b:GetChildren() do
			if c:IsA("Bone") then
				walk(c, cf)
			end
		end
	end
	for _, d in model:GetDescendants() do
		if d:IsA("Bone") and d.Parent and d.Parent:IsA("BasePart") then
			part = part or (d.Parent :: BasePart)
			if d.Parent == part then
				walk(d, CFrame.identity)
			end
		end
	end
	return part, order, rest
end

local function solveSpecies(species: string, model: Model): SpeciesClips?
	local data = Animals.clipData(species)
	if not data then
		return nil
	end
	local _, order, rest = restFrames(model)
	if #order == 0 then
		return nil
	end

	-- 1. Fit file space -> part space: r = k * S * g + o.
	local pairs_: { { g: Vector3, r: Vector3 } } = {}
	for _, b in order do
		local g = data.rest[b.Name]
		if g then
			table.insert(pairs_, { g = Vector3.new(g[1], g[2], g[3]), r = rest[b].Position })
		end
	end
	local n = #pairs_
	if n < 3 then
		return nil
	end
	local gMean, rMean = Vector3.zero, Vector3.zero
	for _, p in pairs_ do
		gMean += p.g / n
		rMean += p.r / n
	end
	local gVar, rVar = 0, 0
	for _, p in pairs_ do
		gVar += (p.g - gMean).Magnitude ^ 2
		rVar += (p.r - rMean).Magnitude ^ 2
	end
	local k = if gVar > 1e-9 then math.sqrt(rVar / gVar) else 1
	local bestS, bestErr = SIGNS[1], math.huge
	for _, S in SIGNS do
		local o = rMean - (gMean * S) * k
		local err = 0
		for _, p in pairs_ do
			err += ((p.g * S) * k + o - p.r).Magnitude ^ 2
		end
		if err < bestErr then
			bestS, bestErr = S, err
		end
	end
	local S = bestS
	local o = rMean - (gMean * S) * k
	local rms = math.sqrt(bestErr / n)
	if rms > 0.05 * k + 0.02 then
		warn(string.format("[Farmerville] %s rig doesn't match its clip data well (%.2f studs off); animations may look wrong", species, rms))
	end
	local oCf, oInv = CFrame.new(o), CFrame.new(-o)

	-- Map a file-space deformation (t, q) into part space.
	local function mapped(flat: { number }, i: number): CFrame
		local d = CFrame.new(flat[i], flat[i + 1], flat[i + 2], flat[i + 3], flat[i + 4], flat[i + 5], flat[i + 6])
		local x, y, z, r00, r01, r02, r10, r11, r12, r20, r21, r22 = d:GetComponents()
		local sx, sy, sz = S.X, S.Y, S.Z
		local rot = CFrame.new(
			0, 0, 0,
			r00, r01 * sx * sy, r02 * sx * sz,
			r10 * sy * sx, r11, r12 * sy * sz,
			r20 * sz * sx, r21 * sz * sy, r22
		)
		return CFrame.new(Vector3.new(x * sx, y * sy, z * sz) * k) * oCf * rot * oInv
	end

	-- 2. Bone.Transform per frame, parent bones first.
	local out: SpeciesClips = { clips = {}, bones = {} }
	for _, b in order do
		table.insert(out.bones, b.Name)
	end
	for name, c in data.clips do
		local tracks: { [string]: { CFrame } } = {}
		for _, b in order do
			tracks[b.Name] = {}
		end
		for f = 0, c.frames do
			local anim: { [Bone]: CFrame } = {}
			for _, b in order do
				local flat = c.tracks[b.Name]
				local w = rest[b]
				if flat then
					local idx = if #flat > 7 then f * 7 + 1 else 1
					w = mapped(flat, idx) * w
				end
				anim[b] = w
				local parent = b.Parent
				local parentAnim = if parent and parent:IsA("Bone") then anim[parent] else CFrame.identity
				table.insert(tracks[b.Name], (parentAnim * b.CFrame):Inverse() * w)
			end
		end
		out.clips[name] = { frames = c.frames, fps = data.fps, tracks = tracks }
	end
	return out
end

local function speciesClips(species: string, model: Model): SpeciesClips?
	local cached = speciesCache[species]
	if cached ~= nil then
		return if cached then cached else nil
	end
	local ok, result = pcall(solveSpecies, species, model)
	if not ok or not result then
		speciesCache[species] = false
		if not warned[species] then
			warned[species] = true
			warn("[Farmerville] Can't animate " .. species .. ": " .. (if ok then "no clip data or no bones (see docs/ANIMALS.md)" else tostring(result)))
		end
		return nil
	end
	speciesCache[species] = result
	return result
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
		local sc = speciesClips(e.species, model)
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
