--!strict
-- What the animals sound like, on each player's own machine: a call now and then, feet and
-- wings when one runs, bites and sips at the troughs, and a louder set for your own chase.
--   AnimalSounds.start()
--   AnimalSounds.chase(model)            your chase of this one begins; nil: it is over
--   AnimalSounds.cue("bolt")             something happens in it: bolt, pull, slip, caught, away
-- One file per species holds all its sounds (Config/AnimalVoices.luau has the places in it), so
-- a species is one upload and one download. Some or all of its sounds can be in Roblox's own store
-- instead, each a small file of its own. A species with neither is silent.
-- Running is one footstep for each foot that lands: it follows the running clip, and knows from
-- Config/Footfalls.luau when in it the feet land. Which step it is differs each time, so it never
-- sounds like a loop. One without feet (a snake) has one sound that goes round and round.
--
-- Cost control: only the feet of the nearest MOST_FEET runners are followed every frame. A few
-- times a second it looks at the animals that are being animated anyway (AnimalAnimator), only those close by can be heard, only MOST sounds
-- play at once, and at most FILES species are in memory: the one unheard for longest makes
-- way for the next, and a species nobody has heard for a while is let go anyway.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local SoundIds = require(Shared.Chase.SoundIds)
local Voices = require(Shared.Config.AnimalVoices)
local Footfalls = require(Shared.Config.Footfalls)
local AnimalAnimator = require(script.Parent.AnimalAnimator)
local SoundMix = require(script.Parent.SoundMix)

local AnimalSounds = {}

local TICK = 0.2 -- seconds between looks
local HEAR = 70 -- studs; further off an animal is silent
local FULL = 10 -- studs within which it is at its loudest
local MOST = 6 -- sounds at once
local MOST_BUSY = 4 -- of those, feet and meals: a running herd leaves room for calls
local MOST_FEET = 3 -- animals heard running at once, the nearest ones
local KEEP_FEET = 6 -- studs that another must be nearer to take over from one that is heard
local FEET_SPEED = { 0.65, 1.45 } -- of the sound: beyond this, steps sound like toys or like giants
local STEP_SOUNDS = 3 -- for the feet of one animal: a step may still ring as the next ones land
local STEP_APART = 0.035 -- seconds: feet that land closer together than this are heard as one
local PER_SPECIES = 3 -- of those, from one species
local CALL_EVERY = { 4, 11 } -- seconds between the calls of one animal, at random
local CALL_GAP = { 0.2, 0.9 } -- seconds between two calls of any animals: a full barn isn't a racket
local WAITED = 1.5 -- studs nearer that an animal counts for each second its call is overdue
local CHASE_CALL = { 0.9, 1.7 } -- seconds between calls in your chase
local FORGET = 45 -- seconds unheard until a species leaves memory
local FILES = 6 -- species in memory at once: opened up, one takes 2 to 4 MB, on small tablets too
local HOLD = 12 -- seconds a species stays at least, so that a mixed farm doesn't load all the time
local VOLUME = { idle = 0.7, run = 0.4, chase = 0.9, struggle = 1, eat = 0.45, drink = 0.45 }
local FADE = 0.25 -- seconds: a store sound is cut out of a longer one, so its end goes soft
local MOVES = { Run = true, Flee = true }

-- round: the last look at which its animal still ran, for a sound that goes round; else nil.
type Voice = { sound: Sound, id: number, at: Attachment, model: Model?, untilT: number, round: number?, fade: Tween?, steps: Steps? }
-- The feet of one that runs. at: where its clip was at the last look, 0 to 1; last: the step it played.
type Steps = { sounds: { Sound }, next: number, clip: string?, at: number, last: number, lastT: number, pitch: number }
type Heard = { voices: { Voice }, last: number }
type Mind = { nextCall: number, feet: Voice?, tone: number, nextMeal: number, water: number?, food: number?, sips: number, bites: number }

local heard: { [string]: Heard } = {} -- by sound file
local minds: { [Model]: Mind } = setmetatable({}, { __mode = "k" }) :: any
local nextAny = 0
local chased: Model? = nil
local bolted, chaseCall = false, 0
local rng = Random.new()

local function between(range: { number }): number
	return rng:NextNumber(range[1], range[2])
end

local function idOf(file: string): number
	return (SoundIds :: any)[file] or 0
end

-- Whether it has anything to play. Without a file it can still have calls from Roblox's store.
local function hasSounds(file: string): boolean
	local kinds = (Voices :: any)[file]
	return kinds ~= nil and (idOf(file) ~= 0 or (kinds.idle[1] ~= nil and kinds.idle[1][3] ~= nil))
end

local function forget(file: string)
	for _, v in heard[file].voices do
		for _, sound in if v.steps then v.steps.sounds else {} do
			sound:Destroy()
		end
		v.sound:Destroy()
		v.at:Destroy()
		local m = if v.model then minds[v.model] else nil
		if m and m.feet == v then
			m.feet = nil
		end
	end
	heard[file] = nil
end

-- Whether that species is in memory or may come in, and if so, which one goes for it. At once:
-- for your own chase, which doesn't wait.
local function room(file: string, now: number, atOnce: boolean?): (boolean, string?)
	if heard[file] then
		return true
	end
	local n, oldest, since = 0, nil :: string?, math.huge
	for name, h in heard do
		n += 1
		local silent = true
		for _, v in h.voices do
			silent = silent and now >= v.untilT
		end
		if silent and h.last < since and (atOnce or now - h.last >= HOLD) then
			oldest, since = name, h.last
		end
	end
	return n < FILES or oldest ~= nil, if n < FILES then nil else oldest
end

-- A free voice for that file, made when it is first needed. store: for a sound that isn't in the
-- file but in Roblox's store, its id there.
local function voiceOf(file: string, now: number, most: number, store: number?): Voice?
	local h = heard[file]
	if not h then
		local free, goes = room(file, now, chased ~= nil)
		if not free then
			return nil
		elseif goes then
			forget(goes)
		end
		h = { voices = {}, last = now }
		heard[file] = h
	end
	h.last = now
	local playing, ofThese = 0, 0
	for _, other in heard do
		for _, v in other.voices do
			if now < v.untilT then
				playing += 1
				ofThese += if other == h then 1 else 0
			end
		end
	end
	if playing >= most or ofThese >= PER_SPECIES then
		return nil
	end
	local id = store or idOf(file)
	for _, v in h.voices do
		if v.id == id and now >= v.untilT then
			return v
		end
	end
	local at = Instance.new("Attachment")
	at.Name = "AnimalSound"
	at.Parent = workspace.Terrain
	local sound = Instance.new("Sound")
	sound.Name = file
	sound.SoundId = "rbxassetid://" .. id
	sound.PlaybackRegionsEnabled = true
	sound.RollOffMode = Enum.RollOffMode.InverseTapered
	sound.RollOffMinDistance = FULL
	sound.RollOffMaxDistance = HEAR
	SoundMix.effect(sound)
	sound.Parent = at
	local v = { sound = sound, id = id, at = at, model = nil, untilT = 0 }
	table.insert(h.voices, v)
	return v
end

-- Big ones are lower, small ones higher.
local function pitchOf(model: Model): number
	return math.clamp(Animals.sizeOf(model) ^ -0.22, 0.6, 1.3)
end

-- Plays one of the takes of a kind. Your own chase is heard close up, wherever its camera is.
-- Returns how long it lasts and its voice, or nil when it didn't play.
local function play(model: Model, file: string, kind: string, now: number): (number?, Voice?)
	local takes = (Voices :: any)[file] and (Voices :: any)[file][kind]
	if not takes or #takes == 0 then
		return nil
	end
	local most = if kind == "run" or kind == "eat" or kind == "drink" then MOST_BUSY else MOST
	-- One that is still on its way would come late and out of place, so the next one that is here
	-- goes instead.
	local first = rng:NextInteger(1, #takes)
	local part, v = nil :: { number }?, nil :: Voice?
	for i = 0, #takes - 1 do
		local take = takes[(first + i - 1) % #takes + 1]
		if not take[3] and idOf(file) == 0 then
			continue -- it is in the file, and that isn't uploaded
		end
		local free = voiceOf(file, now, most, take[3])
		if not free then
			return nil
		elseif free.sound.IsLoaded then
			part, v = take, free
			break
		end
	end
	if not part or not v then
		return nil
	end
	local sound = v.sound
	local pitch = pitchOf(model) * rng:NextNumber(0.95, 1.06)
	local own = model == chased
	sound.Parent = if own then SoundService else v.at
	v.at.WorldPosition = model:GetPivot().Position
	v.model = model
	sound.PlaybackRegion = NumberRange.new(part[1], part[2])
	sound.PlaybackSpeed = pitch
	sound.Looped = false
	if v.fade then
		v.fade:Cancel() -- of its last sound, should that have been cut short
		v.fade = nil
	end
	sound.Volume = (VOLUME :: any)[kind] * (part[4] or 1)
	sound:Play()
	local seconds = (part[2] - part[1]) / pitch
	if part[3] then
		local out = math.min(FADE, seconds * 0.3) -- a macaque's call is only 0.3 s long
		local fade = TweenService:Create(sound, TweenInfo.new(out, Enum.EasingStyle.Linear, Enum.EasingDirection.Out, 0, false, seconds - out), { Volume = 0 })
		fade:Play()
		v.fade = fade
	end
	v.untilT = now + seconds
	return seconds, v
end

local function mindOf(model: Model, now: number): Mind
	local m = minds[model]
	if not m then
		m = { nextCall = now + rng:NextNumber(1, CALL_EVERY[2]), tone = rng:NextNumber(0.95, 1.06), nextMeal = 0, sips = 0, bites = 0 }
		minds[model] = m
	end
	return m
end

-- Whether its water or its food went up since the last look: the server fills them bit by bit
-- while it stands at a trough (FarmAnimalService), and nothing else says which of the two it is.
local function meal(model: Model, m: Mind, now: number): string?
	local water, food = model:GetAttribute("Water"), model:GetAttribute("Food")
	if type(water) == "number" then
		if m.water and water > m.water then
			m.sips = now + 0.9
		end
		m.water = water
	end
	if type(food) == "number" then
		if m.food and food > m.food then
			m.bites = now + 0.9
		end
		m.food = food
	end
	return if now < m.sips then "drink" elseif now < m.bites then "eat" else nil
end

-- How fast its running sound goes: with how fast it really moves (its clip already follows
-- that), next to its normal run. Half as much in pitch, for longer strides are part of it too.
local function feetSpeed(model: Model, species: string, m: Mind): number
	local clip, track = AnimalAnimator.playing(model)
	local rate = if track then math.abs(track.Speed) else 1
	local pace = rate * Animals.speed(species, clip or "Run") / math.max(Animals.speed(species, "Run"), 0.1)
	return math.clamp(pitchOf(model) * math.sqrt(pace), FEET_SPEED[1], FEET_SPEED[2]) * m.tone
end

-- Its steps, to be played as its feet land (footfalls). Made once per voice, and kept with it.
local function stepper(v: Voice, model: Model, m: Mind, own: boolean)
	local steps = v.steps
	if not steps then
		local sounds = { v.sound }
		for i = 2, STEP_SOUNDS do
			sounds[i] = v.sound:Clone()
		end
		steps = { sounds = sounds, next = 1, clip = nil, at = 0, last = 0, lastT = 0, pitch = 1 }
		v.steps = steps
	end
	local s = steps :: Steps
	s.clip = nil
	s.pitch = pitchOf(model) * m.tone
	for _, sound in s.sounds do
		sound.Looped = false
		sound.Parent = if own then SoundService else v.at
	end
end

-- It runs: its feet are heard until a look at which this isn't called for it any more (tidy).
local function moving(model: Model, file: string, m: Mind, now: number)
	local v = m.feet
	if v and v.round and v.model == model then
		v.round = now
		heard[file].last = now
		if not (Footfalls :: any)[file] then
			v.sound.PlaybackSpeed = feetSpeed(model, file, m)
		end
		return
	end
	if (Footfalls :: any)[file] and idOf(file) ~= 0 then
		local new = voiceOf(file, now, MOST_BUSY)
		if new and new.sound.IsLoaded then
			if new.fade then
				new.fade:Cancel()
				new.fade = nil
			end
			new.model = model
			new.at.WorldPosition = model:GetPivot().Position
			stepper(new, model, m, model == chased)
			new.untilT = math.huge
			new.round = now
			m.feet = new
		end
		return
	end
	local _, new = play(model, file, "run", now)
	if new then
		new.sound.Looped = true
		new.sound.PlaybackSpeed = feetSpeed(model, file, m)
		new.untilT = math.huge
		new.round = now
		m.feet = new
	end
end

-- One step, of those it has: not the one before again, and none exactly like another.
local function footstep(steps: Steps, takes: { { number } }, now: number)
	if now - steps.lastT < STEP_APART then
		return
	end
	local which = rng:NextInteger(1, #takes - 1)
	if which >= steps.last then
		which += 1
	end
	local take = takes[which]
	local sound = steps.sounds[steps.next]
	steps.next = steps.next % #steps.sounds + 1
	steps.last, steps.lastT = which, now
	sound.PlaybackRegion = NumberRange.new(take[1], take[2])
	sound.PlaybackSpeed = steps.pitch * rng:NextNumber(0.96, 1.04)
	sound.Volume = VOLUME.run * take[3] * rng:NextNumber(0.8, 1)
	sound:Play()
end

-- Every frame, for the few whose feet are heard: a step for each foot that landed since the last one.
local function footfalls()
	local now = os.clock()
	for file, h in heard do
		for _, v in h.voices do
			local steps, model = v.steps, v.model
			if not v.round or not steps or not model then
				continue
			end
			local falls = (Footfalls :: any)[file]
			local clip, track = AnimalAnimator.playing(model)
			if not clip or not track or not MOVES[clip] or not falls[clip] or track.Length <= 0 then
				steps.clip = nil
				continue
			end
			local at = track.TimePosition / track.Length % 1
			local before = steps.at
			steps.at = at
			if steps.clip ~= clip then
				steps.clip = clip -- it only just began: nothing has landed yet
				continue
			end
			local went = (at - before) % 1
			if went > 0.5 then
				continue -- backwards, or put somewhere else
			end
			for _, land in falls[clip] do
				local since = (at - land) % 1
				if since < went then
					footstep(steps, falls.steps, now)
				end
			end
		end
	end
end

-- Silences one at once.
local function hush(v: Voice)
	if v.round and v.steps then
		v.steps.clip = nil -- its last step still rings out
	else
		v.sound:Stop()
	end
	v.untilT = 0
	local m = if v.round and v.model then minds[v.model] else nil
	if m then
		m.feet = nil
	end
	v.round = nil
end

local function look(now: number)
	-- Only your animal while you chase it, and silence until it bolts.
	local own = chased
	if own then
		local clip = AnimalAnimator.playing(own)
		local file = Animals.speciesOf(own.Name)
		if bolted and clip then
			if MOVES[clip] then
				moving(own, file, mindOf(own, now), now)
			end
			if now >= chaseCall and (MOVES[clip] or clip == "Struggle") then
				local seconds = play(own, file, if clip == "Struggle" then "struggle" else "chase", now)
				chaseCall = now + (seconds or 0) + between(CHASE_CALL)
			end
		end
		return
	end
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	local ear = camera.CFrame.Position
	local due: { { model: Model, file: string, kind: string, far: number } } = {}
	local runners: { { model: Model, file: string, far: number } } = {}
	AnimalAnimator.each(function(model: Model, species: string, clip: string)
		if not hasSounds(species) then
			return
		end
		local far = (model:GetPivot().Position - ear).Magnitude
		if far > HEAR then
			return
		end
		local m = mindOf(model, now)
		local doing = meal(model, m, now)
		if doing then
			if now >= m.nextMeal then
				local seconds = play(model, species, doing, now)
				m.nextMeal = now + (seconds or 0.3) + rng:NextNumber(0.2, 0.7)
			end
		elseif MOVES[clip] then
			local on = m.feet and m.feet.round and m.feet.model == model
			table.insert(runners, { model = model, file = species, far = far - (if on then KEEP_FEET else 0) })
		end
		local call = if clip == "Struggle" then "struggle" else "idle"
		-- One that has no such sound must not wait here in front of the others.
		if now >= m.nextCall and not doing and #(Voices :: any)[species][call] > 0 and room(species, now) then
			table.insert(due, { model = model, file = species, kind = call, far = far - (now - m.nextCall) * WAITED })
		end
	end)
	table.sort(runners, function(a, b)
		return a.far < b.far
	end)
	for i = 1, math.min(#runners, MOST_FEET) do
		local r = runners[i]
		moving(r.model, r.file, mindOf(r.model, now), now)
	end
	if #due == 0 or now < nextAny then
		return
	end
	-- The nearest one that is due gets its turn, or one that has waited long; the others keep
	-- theirs for later.
	table.sort(due, function(a, b)
		return a.far < b.far
	end)
	local first = due[1]
	local seconds = play(first.model, first.file, first.kind, now)
	if seconds then
		minds[first.model].nextCall = now + between(CALL_EVERY)
		nextAny = now + seconds + between(CALL_GAP)
	end
end

-- Sounds go along with their animal, and leave memory when nobody hears them any more.
local function tidy(now: number)
	for file, h in heard do
		for _, v in h.voices do
			local model = v.model
			if v.round and v.round < now then
				hush(v) -- it stands still, or it is gone
			end
			if model and now < v.untilT and model.Parent then
				v.at.WorldPosition = model:GetPivot().Position
			end
		end
		if now - h.last > FORGET then
			forget(file)
		end
	end
end

function AnimalSounds.chase(model: Model?)
	chased = model
	bolted = false
	local now = os.clock()
	for _, h in heard do
		for _, v in h.voices do
			if now < v.untilT then
				hush(v)
			end
		end
	end
	if model then
		local file = Animals.speciesOf(model.Name)
		if hasSounds(file) then
			-- They download during the standoff.
			if idOf(file) ~= 0 then
				voiceOf(file, now, MOST)
			end
			for _, takes in (Voices :: any)[file] do
				for _, take in takes do
					if take[3] then
						voiceOf(file, now, MOST, take[3])
					end
				end
			end
		end
	else
		nextAny = now + between(CALL_GAP)
	end
end

function AnimalSounds.cue(what: "bolt" | "pull" | "slip" | "caught" | "away")
	local model = chased
	if not model then
		return
	end
	local now = os.clock()
	if what == "bolt" then
		bolted = true
	end
	local kind = if what == "pull" or what == "slip" then "struggle" elseif what == "caught" then "idle" else "chase"
	local seconds = play(model, Animals.speciesOf(model.Name), kind, now)
	chaseCall = now + (seconds or 0) + between(CHASE_CALL)
	if what == "caught" then
		bolted = false -- it has given up
	end
end

local started = false
function AnimalSounds.start()
	if started then
		return
	end
	started = true
	RunService.Heartbeat:Connect(footfalls)
	task.spawn(function()
		while true do
			local now = os.clock()
			look(now)
			tidy(now)
			task.wait(TICK)
		end
	end)
end

return AnimalSounds
