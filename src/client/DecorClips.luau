--!strict
-- Plays the clips of the decorations that move (Shared/Models/DecorRig.luau), as ordinary
-- AnimationTracks on this player's screen.
--   DecorClips.start()               the placed ones near you, slowing to a stop far away
--   DecorClips.play(model, clip?, fade?)    a model's idle clip or another one; nil if it can't play
--
-- A decoration can answer whoever stands on it: with rig.step its clip runs faster, with rig.awake
-- another clip takes over and the lights and particles called Awake come on.
--
-- Markers in a clip do what a clip can't:
--   Show <part>, Hide <part>   a part comes or goes (rig.hides: gone until its first Show)
--   Glow <part>                a hidden part shines up softly and fades, with the lights of that name
--   Shine <part>               the same, but slower and longer
--   Light <part>, Dim <part>   a part comes up slowly and stays, with the lights of that name, or
--                              its picture shines stronger (rig.shines), until it is dimmed
--   Heat <part>, Cool <part>   a part slowly begins to glow, or stops (rig.heats), with the lights of that name
--   Burst <name>               the emitters in the spots of that name (Models/DecorFx) let go once
--
-- A dragon scale path lights up from one end to the other (Shared/PathMoves): its embers go by the
-- clock instead of by the marker, and the clips of its tiles are in step with them. Its scales only
-- show while they are up; at rest there is the picture of the path.
--
-- With rig.clock a clip goes by the server's clock, so that a row of them is in step. Whatever its markers
-- would have done by then is made up for (settle).
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local DecorRigs = require(Shared.Config.DecorRigs)
local DecorRig = require(Shared.Models.DecorRig)
local PathMoves = require(Shared.PathMoves)
local PathSurface = require(Shared.Models.PathSurface)
local ClipBuilder = require(Shared.Chase.ClipBuilder)
local AnimationLibrary = require(script.Parent.Chase.AnimationLibrary)

local DecorClips = {}

local NEAR, FAR = 150, 170 -- studs: starts nearer than NEAR, stops beyond FAR
local EVERY = 0.2 -- seconds between looks
local GLOW_AFTER = 0.2 -- seconds that dragon scales show before the embers under them do
local WAVE_EVERY = 0.06 -- seconds between looks at the waves of dragon scale paths
-- Seconds the clip of a tile may be off the wave of its path: while its scales are up, so that they never
-- jump, and while nobody sees them.
local OUT_OF_STEP, OUT_AT_REST = 0.3, 0.02
-- How a Glow comes and goes. Gentle on purpose, for players who are sensitive to flashes: keep
-- the Glow markers of a clip at least a second apart.
local GLOW = { into = 0.18, hold = 0.12, out = 0.9 }
local SHINE = { into = 0.6, hold = 1.6, out = 1.2 }
local OFF_CLOCK = 0.4 -- seconds that a clip with rig.clock may be off
local LIGHT, DIM = 1.2, 2 -- seconds a Light and a Dim take

local animations: { [string]: Animation } = {}
local rng = Random.new()

local function rigOf(model: Model): any
	return DecorRigs[model:GetAttribute("Rig") :: any]
end

local function spots(model: Model, name: string): { Instance }
	local out = {}
	for _, d in model:GetDescendants() do
		if d:IsA("Attachment") and d.Name == name then
			for _, inst in d:GetChildren() do
				table.insert(out, inst)
			end
		end
	end
	return out
end

local function fade(inst: Instance, seconds: number, goal: { [string]: any })
	TweenService:Create(inst, TweenInfo.new(seconds, Enum.EasingStyle.Sine), goal):Play()
end

local function glow(model: Model, name: string, pace: typeof(GLOW))
	local part = model:FindFirstChild(name)
	local lights = {}
	for _, inst in spots(model, name) do
		if inst:IsA("Light") then
			local full = inst:GetAttribute("Full") or inst.Brightness
			inst:SetAttribute("Full", full)
			inst.Brightness = 0
			fade(inst, pace.into, { Brightness = full })
			table.insert(lights, inst)
		end
	end
	if part then
		fade(part, pace.into, { Transparency = 0 })
	end
	task.delay(pace.into + pace.hold, function()
		if part and part.Parent then
			fade(part, pace.out, { Transparency = 1 })
		end
		for _, light in lights do
			fade(light, pace.out, { Brightness = 0 })
		end
	end)
end

-- Up and staying, or down again.
local function light(model: Model, name: string, on: boolean, seconds: number)
	local part = model:FindFirstChild(name)
	if not (part and part:IsA("BasePart")) then
		return
	end
	local rig = rigOf(model)
	local shine = rig and rig.shines and rig.shines[name]
	if shine then
		local look = part:FindFirstChildOfClass("SurfaceAppearance")
		if look then
			fade(look, seconds, { EmissiveStrength = if on then shine[2] else shine[1] })
		end
	else
		fade(part, seconds, { Transparency = if on then part:GetAttribute("Lit") or 0 else 1 })
	end
	for _, inst in spots(model, name) do
		if inst:IsA("Light") then
			fade(inst, seconds, { Brightness = if on then inst:GetAttribute("Full") or inst.Brightness else 0 })
		end
	end
end

-- `since`: seconds ago that it began.
local function heat(model: Model, name: string, on: boolean, since: number)
	local part = model:FindFirstChild(name)
	local rig = rigOf(model)
	local how = rig and rig.heats and rig.heats[name]
	if not (part and how) then
		return
	end
	local seconds = if on then how.up else how.down
	local done = math.clamp(since / seconds, 0, 1)
	local left = TweenInfo.new(seconds * (1 - done), Enum.EasingStyle.Sine, if done > 0 then Enum.EasingDirection.Out else Enum.EasingDirection.InOut)
	local share = TweenService:GetValue(done, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut)
	if not on then
		share = 1 - share
	end
	local function go(inst: Instance, property: string, cold: any, hot: any)
		if done > 0 then
			(inst :: any)[property] = if typeof(cold) == "Color3" then cold:Lerp(hot, share) else cold + (hot - cold) * share
		end
		TweenService:Create(inst, left, { [property] = if on then hot else cold }):Play()
	end
	local look = part:FindFirstChildOfClass("SurfaceAppearance")
	if look then
		go(look, "EmissiveStrength", how.cold, how.hot)
		go(look, "Color", Color3.new(1, 1, 1), how.color)
	end
	for _, inst in spots(model, name) do
		if inst:IsA("Light") then
			local full = inst:GetAttribute("Full") or inst.Brightness
			inst:SetAttribute("Full", full)
			go(inst, "Brightness", 0, full)
		end
	end
end

local function marker(model: Model, what: string, name: string)
	if what == "Glow" then
		glow(model, name, GLOW)
	elseif what == "Shine" then
		glow(model, name, SHINE)
	elseif what == "Light" or what == "Dim" then
		light(model, name, what == "Light", if what == "Light" then LIGHT else DIM)
	elseif what == "Heat" or what == "Cool" then
		heat(model, name, what == "Heat", 0)
	elseif what == "Burst" then
		if model:GetAttribute(PathSurface.RUN) ~= nil then
			return -- see waves()
		end
		for _, inst in spots(model, name) do
			if inst:IsA("ParticleEmitter") then
				inst:Emit((inst:GetAttribute("EmitCount") :: number?) or 12)
			end
		end
	else
		local part = model:FindFirstChild(name)
		if part and part:IsA("BasePart") then
			part.Transparency = if what == "Show" then 0 else 1
		end
	end
end

-- Parts that wait for their marker, and the lights that glow with them.
local function hide(model: Model)
	local rig = rigOf(model)
	for name in if rig and rig.shines then rig.shines else {} do
		light(model, name, false, 0)
	end
	for name in if rig and rig.heats then rig.heats else {} do
		heat(model, name, false, math.huge)
	end
	for _, name in if rig and rig.hides then rig.hides else {} do
		marker(model, "Hide", name)
		for _, inst in spots(model, name) do
			if inst:IsA("Light") then
				inst:SetAttribute("Full", inst:GetAttribute("Full") or inst.Brightness)
				inst.Brightness = 0
			end
		end
	end
end

-- Everything that the markers of a loop come and go with, as it is `at` seconds into its clip. The loop before
-- counts too: something may still be cooling down.
local function settle(model: Model, clip: string, at: number)
	local info = ClipBuilder.info(clip)
	if not info then
		return
	end
	local shown: { [string]: string }, heats: { [string]: { on: boolean, since: number } } = {}, {}
	for _, before in { info.length, 0 } do
		for _, mark in ClipBuilder.marks(clip) do
			local since = at + before - mark.t
			local what, whom = string.match(mark.name, "^(%u%l+) (.+)$")
			if since < 0 or not (what and whom) then
				continue
			elseif what == "Show" or what == "Hide" then
				shown[whom] = what
			elseif what == "Heat" or what == "Cool" then
				heats[whom] = { on = what == "Heat", since = since }
			end
		end
	end
	for name, what in shown do
		marker(model, what, name)
	end
	for name, last in heats do
		heat(model, name, last.on, last.since)
	end
end

function DecorClips.play(model: Model, clip: string?, fadeTime: number?): AnimationTrack?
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
	if name == model:GetAttribute("Idle") then
		hide(model)
	end
	for _, full in ClipBuilder.markers(name) do
		local what, whom = string.match(full, "^(%u%l+) (.+)$")
		if what then
			track:GetMarkerReachedSignal(full):Connect(function()
				if model.Parent then
					marker(model, what, whom :: string)
				end
			end)
		end
	end
	track:Play(fadeTime or 0)
	return track
end

-------------------------------------------------------------------------------
-- In the world
-------------------------------------------------------------------------------
type Entry = {
	track: AnimationTrack?,
	clip: string?, -- the idle clip that `track` is
	speed: number,
	awake: AnimationTrack?,
	embers: { Attachment }?,
	up: { BasePart }?, -- the dragon scales and embers that show now
	upUntil: number?,
	quiet: boolean?, -- does the clip not count, as somebody stands on it?
}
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

-- The scales of a dragon path come out of its picture, or go back into it.
-- Nothing here may fade. Flat scales look like the picture, so they come and go at once; half see-through
-- over the picture (a Texture, which is see-through to Roblox too) the square can turn dark for a moment.
-- The embers under them are a bright sheet: half see-through, or without scales over them, they flash orange.
local function lift(model: Model, entry: Entry, up: boolean, atOnce: boolean?)
	local shown = entry.up
	if up == (shown ~= nil) then
		return
	end
	if shown then
		entry.up = nil
		for _, part in shown do
			part.Transparency = 1
		end
		return
	end
	local parts: { BasePart } = {}
	entry.up = parts
	for _, part in model:GetDescendants() do
		local what = part:GetAttribute(PathSurface.LIFTS)
		if not (what and part:IsA("BasePart")) then
			continue
		end
		table.insert(parts, part)
		if what ~= "glow" or atOnce then
			part.Transparency = 0
		else
			task.delay(GLOW_AFTER, function()
				if entry.up == parts then
					part.Transparency = 0
				end
			end)
		end
	end
end

local function look(model: Model, entry: Entry, eye: Vector3)
	local distance = (model:GetPivot().Position - eye).Magnitude
	local track = entry.track
	local idle = model:GetAttribute("Idle")
	if track and entry.clip ~= idle and not entry.up then
		-- The path was laid on, and runs another way here now.
		track:Stop(0)
		track:Destroy()
		track, entry.track = nil, nil
	end
	if not track then
		if distance < NEAR then
			local rig = rigOf(model)
			-- A new clip that isn't uploaded yet: the one that the model has by itself.
			track = DecorClips.play(model) or (if rig and rig.idle ~= idle then DecorClips.play(model, rig.idle) else nil)
			entry.track, entry.clip, entry.quiet = track, idle :: any, nil
			if track and track.Length > 0 and not (rigOf(model) or {}).hides then
				track.TimePosition = rng:NextNumber() * track.Length -- not all in step
			end
		end
		return
	end
	if distance > FAR then
		for _, t in { track, entry.awake } :: { AnimationTrack } do
			t:Stop(0)
			t:Destroy()
		end
		entry.track, entry.awake, entry.speed = nil, nil, 1
		if (rigOf(model) or {}).clock then
			settle(model, idle :: any, 0) -- as it stands without a clip
		end
		lift(model, entry, false)
		return
	end
	local run = model:GetAttribute(PathSurface.RUN)
	if type(run) == "number" and track.Length > 0 then
		local want = PathMoves.clipTime(run, workspace:GetServerTimeNow()) % track.Length
		local off = math.abs(want - track.TimePosition)
		if math.min(off, track.Length - off) > (if entry.up then OUT_OF_STEP else OUT_AT_REST) then
			track.TimePosition = want
		end
	end
	local rig = rigOf(model)
	if rig and rig.clock and track.Length > 0 then
		local want = workspace:GetServerTimeNow() % track.Length
		local off = math.abs(want - track.TimePosition)
		if math.min(off, track.Length - off) > OFF_CLOCK then
			track.TimePosition = want
			settle(model, idle :: any, want)
		end
	end
	if rig and (rig.step or rig.awake) then
		local on = steppedOn(model)
		if rig.step then
			local want = if on then rig.step else 1
			if math.abs(want - entry.speed) > 0.01 then
				entry.speed += (want - entry.speed) * 0.35
				track:AdjustSpeed(entry.speed)
			end
		end
		if rig.awake and on ~= (entry.awake ~= nil) then
			if on then
				entry.awake = DecorClips.play(model, rig.awake, 0.25)
			elseif entry.awake then
				local old = entry.awake
				entry.upUntil = os.clock() + 0.6
				old:Stop(0.6)
				task.delay(0.7, function()
					old:Destroy()
				end)
				entry.awake = nil
			end
			for _, inst in spots(model, "Awake") do
				(inst :: any).Enabled = on
			end
		end
	end
end

-- The embers of the dragon scale paths near you that the wave has come to since the last time.
local function waves(now: number, passed: number)
	for model, entry in entries do
		if entry.track and type(model:GetAttribute(PathSurface.RUN)) == "number" then
			local at = model:GetAttribute(PathSurface.RUN) :: number
			local stepped = entry.awake ~= nil or os.clock() < (entry.upUntil or 0)
			local wave = entry.track.Length > 0 and PathMoves.isUp(at, now)
			-- Between two waves the clip breathes. Without that the scales are flat again when somebody
			-- has stepped off and they go. Never 0, and only then: the wave needs the whole clip.
			local quiet = stepped and not wave
			if quiet ~= (entry.quiet == true) then
				entry.quiet = quiet
				entry.track:AdjustWeight(if quiet then 0.01 else 1, 0)
			end
			lift(model, entry, stepped or wave, stepped)
			local embers = entry.embers
			if not embers then
				embers = {}
				for _, d in model:GetDescendants() do
					if d:IsA("Attachment") and d:GetAttribute(PathSurface.RUN) ~= nil then
						table.insert(embers :: any, d)
					end
				end
				entry.embers = embers
			end
			for _, spot in embers :: { Attachment } do
				local run = spot:GetAttribute(PathSurface.RUN)
				if type(run) == "number" and PathMoves.since(run, now) < passed then
					for _, inst in spot:GetChildren() do
						if inst:IsA("ParticleEmitter") then
							inst:Emit((inst:GetAttribute("EmitCount") :: number?) or 12)
						end
					end
				end
			end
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
			entries[inst] = { track = nil, speed = 1, awake = nil }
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
	task.spawn(function()
		local last = workspace:GetServerTimeNow()
		while true do
			task.wait(WAVE_EVERY)
			local now = workspace:GetServerTimeNow()
			if now > last then
				waves(now, math.min(now - last, 0.5))
				last = now
			end
		end
	end)
end

return DecorClips
