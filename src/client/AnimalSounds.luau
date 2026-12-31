--!strict
-- What the animals sound like, on each player's own machine: a call now and then, feet and
-- wings when one runs, bites and sips at the troughs, and a louder set for your own chase.
--   AnimalSounds.start()
--   AnimalSounds.chase(model)            your chase of this one begins; nil: it is over
--   AnimalSounds.cue("bolt")             something happens in it: bolt, pull, slip, caught, away
-- One file per species holds all its sounds (Config/AnimalVoices.luau has the places in it), so
-- a species is one upload and one download. A species without a file is silent.
--
-- Cost control: nothing runs per frame. A few times a second it looks at the animals that are
-- being animated anyway (AnimalAnimator), only those close by can be heard, only MOST sounds
-- play at once, and a species nobody has heard for a while is let go from memory.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SoundService = game:GetService("SoundService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local SoundIds = require(Shared.Chase.SoundIds)
local Voices = require(Shared.Config.AnimalVoices)
local AnimalAnimator = require(script.Parent.AnimalAnimator)
local SoundMix = require(script.Parent.SoundMix)

local AnimalSounds = {}

local TICK = 0.2 -- seconds between looks
local HEAR = 70 -- studs; further off an animal is silent
local FULL = 10 -- studs within which it is at its loudest
local MOST = 6 -- sounds at once
local MOST_BUSY = 4 -- of those, feet and meals: a running herd leaves room for calls
local PER_SPECIES = 3 -- of those, from one species
local CALL_EVERY = { 9, 24 } -- seconds between the calls of one animal, at random
local CALL_GAP = { 0.7, 2.2 } -- seconds between two calls of any animals: a full barn isn't a racket
local CHASE_CALL = { 0.9, 1.7 } -- seconds between calls in your chase
local FORGET = 90 -- seconds unheard until a species leaves memory
local VOLUME = { idle = 0.45, run = 0.3, chase = 0.7, struggle = 0.8, eat = 0.3, drink = 0.3 }
local MOVES = { Run = true, Flee = true }

type Voice = { sound: Sound, at: Attachment, model: Model?, untilT: number }
type Heard = { voices: { Voice }, last: number }
type Mind = { nextCall: number, nextRun: number, nextMeal: number, water: number?, food: number?, sips: number, bites: number }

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

-- A free voice for that file, made when it is first needed.
local function voiceOf(file: string, now: number, most: number): Voice?
	local h = heard[file]
	if not h then
		h = { voices = {}, last = now }
		heard[file] = h
	end
	h.last = now
	local playing = 0
	for _, other in heard do
		for _, v in other.voices do
			if now < v.untilT then
				playing += 1
			end
		end
	end
	if playing >= most then
		return nil
	end
	for _, v in h.voices do
		if now >= v.untilT then
			return v
		end
	end
	if #h.voices >= PER_SPECIES then
		return nil
	end
	local at = Instance.new("Attachment")
	at.Name = "AnimalSound"
	at.Parent = workspace.Terrain
	local sound = Instance.new("Sound")
	sound.Name = file
	sound.SoundId = "rbxassetid://" .. idOf(file)
	sound.PlaybackRegionsEnabled = true
	sound.RollOffMode = Enum.RollOffMode.InverseTapered
	sound.RollOffMinDistance = FULL
	sound.RollOffMaxDistance = HEAR
	SoundMix.effect(sound)
	sound.Parent = at
	local v = { sound = sound, at = at, model = nil, untilT = 0 }
	table.insert(h.voices, v)
	return v
end

-- Big ones are lower, small ones higher.
local function pitchOf(model: Model): number
	return math.clamp(Animals.sizeOf(model) ^ -0.22, 0.6, 1.3) * rng:NextNumber(0.95, 1.06)
end

-- Plays one of the takes of a kind. Your own chase is heard close up, wherever its camera is.
-- Returns how long it lasts, or nil when it didn't play.
local function play(model: Model, file: string, kind: string, now: number): number?
	local takes = (Voices :: any)[file] and (Voices :: any)[file][kind]
	if not takes or #takes == 0 or idOf(file) == 0 then
		return nil
	end
	local v = voiceOf(file, now, if kind == "run" or kind == "eat" or kind == "drink" then MOST_BUSY else MOST)
	if not v then
		return nil
	end
	local sound = v.sound
	if not sound.IsLoaded then
		return nil -- on its way; a late one would be out of place
	end
	local part = takes[rng:NextInteger(1, #takes)]
	local pitch = pitchOf(model)
	local own = model == chased
	sound.Parent = if own then SoundService else v.at
	v.at.WorldPosition = model:GetPivot().Position
	v.model = model
	sound.PlaybackRegion = NumberRange.new(part[1], part[2])
	sound.PlaybackSpeed = pitch
	sound.Volume = (VOLUME :: any)[kind]
	sound:Play()
	local seconds = (part[2] - part[1]) / pitch
	v.untilT = now + seconds
	return seconds
end

local function mindOf(model: Model, now: number): Mind
	local m = minds[model]
	if not m then
		m = { nextCall = now + rng:NextNumber(1, CALL_EVERY[2]), nextRun = 0, nextMeal = 0, sips = 0, bites = 0 }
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

local function moving(model: Model, file: string, m: Mind, now: number)
	if now >= m.nextRun then
		local seconds = play(model, file, "run", now)
		m.nextRun = now + (seconds or 0.5) * rng:NextNumber(1, 1.15)
	end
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
	AnimalAnimator.each(function(model: Model, species: string, clip: string)
		if not Voices[species] or idOf(species) == 0 then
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
			moving(model, species, m, now)
		end
		local call = if clip == "Struggle" then "struggle" else "idle"
		-- One that has no such sound must not wait here in front of the others.
		if now >= m.nextCall and not doing and #(Voices :: any)[species][call] > 0 then
			table.insert(due, { model = model, file = species, kind = call, far = far })
		end
	end)
	if #due == 0 or now < nextAny then
		return
	end
	-- The nearest one that is due gets its turn; the others keep theirs for later.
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
			if model and now < v.untilT and model.Parent then
				v.at.WorldPosition = model:GetPivot().Position
			end
		end
		if now - h.last > FORGET then
			for _, v in h.voices do
				v.sound:Destroy()
				v.at:Destroy()
			end
			heard[file] = nil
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
				v.sound:Stop()
				v.untilT = 0
			end
		end
	end
	if model then
		local file = Animals.speciesOf(model.Name)
		if Voices[file] and idOf(file) ~= 0 then
			voiceOf(file, now, MOST) -- downloads during the standoff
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
