-- What the animals sound like (client/AnimalSounds.luau): who is heard, how many at once, meals,
-- running, a chase, and that a species leaves memory when nobody hears it.
--   lune run tests/animal_sounds/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local Voices = luau.load(fs.readFile("src/shared/Config/AnimalVoices.luau"))()
local ids = fs.readFile("src/shared/Chase/SoundIds.luau")

-- The files and their places. Alex turned down every take there was of these, so they are silent.
local SILENT = {}
for species, kinds in Voices do
	check(species .. " has a line in SoundIds and a file", string.find(ids, "\t" .. species .. " = %d+, %-%- assets/audio/animal_" .. string.lower(species) .. "%.ogg") ~= nil and fs.isFile("assets/audio/animal_" .. string.lower(species) .. ".ogg"))
	local last, fine = 0, true
	for _, kind in { "idle", "run", "chase", "struggle", "eat", "drink" } do
		fine = fine and (#kinds[kind] > 0) ~= ((SILENT :: any)[species] ~= nil and SILENT[species][kind] == true)
		for _, part in kinds[kind] do
			if part[3] then -- in Roblox's store, not in this file
				fine = fine and kind ~= "run" and part[1] >= 0 and part[2] > part[1] and part[3] > 1e6 and part[4] > 0 and part[4] <= 5
				continue
			end
			fine = fine and part[1] > last + 0.1 and (kind ~= "run" or part[2] - part[1] > 0.4) and part[2] > part[1]
			last = part[2]
		end
	end
	check(species .. " has at most two sounds of running", #kinds.run <= 2)
	check(species .. " has each kind it should, apart in the file", fine)
end
for _, species in { "Frog", "Duck", "Chicken", "Rabbit", "Turkey", "Sheep", "Goat", "Pig", "Llama", "Donkey", "Emu", "Cow", "Horse", "Ostrich", "Buffalo", "TreeFrog", "Toucan", "Sloth", "Lemur", "Koala", "Iguana", "Armadillo", "Warthog", "Baboon" } do
	check(species .. " has its sounds", Voices[species] ~= nil)
end

-- The game around it, with a clock of our own.
local now = 0
local uploaded = true
local made: { any } = {}
local plays: { any } = {}
local animals: { any } = {}
local camera = { CFrame = { Position = roblox.Vector3.zero } }
local loop: (() -> ())? = nil

local late: number? = nil -- the id of a sound that is still downloading
local function instance(class: string): any
	local it: any = setmetatable({ ClassName = class, gone = false }, { __index = function(t, k)
		return if k == "IsLoaded" then late == nil or rawget(t, "SoundId") ~= "rbxassetid://" .. late else nil
	end })
	function it:Play()
		it.on = true
		table.insert(plays, { it = it, t = now, name = it.Name, region = it.PlaybackRegion, speed = it.PlaybackSpeed, volume = it.Volume, parent = it.Parent, ends = now + (it.PlaybackRegion.Max - it.PlaybackRegion.Min) / it.PlaybackSpeed })
	end
	function it:Stop()
		it.on = false
		for _, p in plays do
			if p.it == it then
				p.ends = math.min(p.ends, now)
			end
		end
	end
	function it:Destroy()
		it.gone = true
	end
	table.insert(made, it)
	return it
end
local function animal(species: string, x: number, clip: string): any
	local a: any = { Name = species, Parent = true, clip = clip, attributes = {}, size = 1 }
	function a:GetPivot()
		return { Position = roblox.Vector3.new(x, 0, 0) }
	end
	function a:GetAttribute(name)
		return a.attributes[name]
	end
	table.insert(animals, a)
	return a
end

local SoundService = { Name = "SoundService" }
local fades: { any } = {}
local TweenService = { Create = function(_, it, info, goal)
	local tween = { it = it, info = info, goal = goal, Play = function(self)
		self.on = true
	end, Cancel = function(self)
		self.on = false
	end }
	table.insert(fades, tween)
	return tween
end }
local modules = {
	Animals = { speciesOf = function(name)
		return name
	end, sizeOf = function(a)
		return a.size
	end, speed = function(_, clip)
		return if clip == "Flee" then 16 else 10
	end },
	SoundIds = setmetatable({}, { __index = function(_, k)
		return if uploaded and Voices[k] then 1 else 0
	end }),
	AnimalVoices = Voices,
	AnimalAnimator = { each = function(fn)
		for _, a in animals do
			fn(a, a.Name, a.clip)
		end
	end, playing = function(a)
		return a.clip, { Speed = a.rate or 1 }
	end },
	SoundMix = { effect = function(s)
		s.mixed = true
	end },
}
local Shared = { WaitForChild = function(_, name)
	return name
end, Chase = { SoundIds = "SoundIds" }, Config = { AnimalVoices = "AnimalVoices" } }
local source = fs.readFile("src/client/AnimalSounds.luau")
local AnimalSounds = luau.load(source, { environment = {
	game = { GetService = function(_, name)
		return if name == "SoundService" then SoundService elseif name == "TweenService" then TweenService else { WaitForChild = function()
			return Shared
		end }
	end },
	script = { Parent = { AnimalAnimator = "AnimalAnimator", SoundMix = "SoundMix" } },
	require = function(name)
		return modules[name]
	end,
	workspace = { CurrentCamera = camera, Terrain = {} },
	Instance = { new = instance },
	NumberRange = roblox.NumberRange,
	TweenInfo = { new = function(seconds, _, _, _, _, wait)
		return { seconds = seconds, wait = wait }
	end },
	Enum = roblox.Enum,
	Random = { new = function()
		return { NextNumber = function(_, a, b)
			return if a then a + math.random() * (b - a) else math.random()
		end, NextInteger = function(_, a, b)
			return math.random(a, b)
		end }
	end },
	os = { clock = function()
		return now
	end },
	task = { spawn = function(f)
		local co = coroutine.create(f)
		loop = function()
			local ok, err = coroutine.resume(co)
			if not ok then
				error(err)
			end
		end
	end, wait = function()
		coroutine.yield()
	end },
} })()
AnimalSounds.start()
local function run(seconds: number, each: (() -> ())?)
	table.clear(plays)
	for _ = 1, math.floor(seconds / 0.2 + 0.5) do
		now += 0.2
		if each then
			each()
		end
		(loop :: any)()
	end
end
-- What kind of sound a play was, from its place in the file.
local function kindOf(p: any): string
	for kind, parts in Voices[p.name] do
		for _, part in parts do
			if math.abs(part[1] - p.region.Min) < 1e-3 then
				return kind
			end
		end
	end
	return "?"
end
local function count(kind: string): number
	local n = 0
	for _, p in plays do
		n += if kindOf(p) == kind then 1 else 0
	end
	return n
end
local function mostAtOnce(): number
	local most = 0
	for _, p in plays do
		local n = 0
		for _, q in plays do
			n += if q.t <= p.t and q.ends > p.t + 1e-6 then 1 else 0
		end
		most = math.max(most, n)
	end
	return most
end

uploaded = false
animal("Duck", 20, "Idle")
run(60)
check("Nothing plays or is made before the upload", #plays == 0 and #made == 0)
uploaded = true

run(240)
check("A duck standing by calls often", count("idle") >= 20 and count("idle") <= 55 and count("idle") == #plays, count("idle") .. " in 4 minutes")
check("It goes through the sounds volume", made[2].mixed == true)

table.clear(animals)
animal("Duck", 200, "Idle")
run(120)
check("One far off is silent", #plays == 0)
local kept = 0
for _, it in made do
	kept += if it.gone then 0 else 1
end
check("A species that nobody hears leaves memory", kept == 0, kept)

table.clear(animals)
animal("Duck", 20, "Idle")
local quacks = Voices.Duck.idle
Voices.Duck.idle = { quacks[1], { 1, 2, 9113227674, 2 } }
late = 9113227674
run(60)
check("While a store sound downloads, the others are heard", #plays >= 4 and count("idle") == #plays and plays[1].it.SoundId == "rbxassetid://1")
late = nil
run(120)
local fromStore, fromFile = 0, 0
for _, p in plays do
	if p.it.SoundId == "rbxassetid://9113227674" and p.region.Min == 1 and p.region.Max == 2 then
		fromStore += 1
	elseif p.it.SoundId == "rbxassetid://1" and math.abs(p.region.Min - quacks[1][1]) < 1e-3 then
		fromFile += 1
	end
end
check("Then both are, each from its own place", fromStore >= 2 and fromFile >= 2 and fromStore + fromFile == #plays, fromStore .. " and " .. fromFile)
local stored: any = nil
for _, p in plays do
	stored = if p.it.SoundId == "rbxassetid://9113227674" then p else stored
end
local fade, on1 = fades[#fades], 0
for _, f in fades do
	on1 += if f.on then 1 else 0
end
check("A store sound has its own volume, and its end goes soft", math.abs(stored.volume - 1.4) < 1e-3 and fade.it == stored.it and fade.goal.Volume == 0 and math.abs(stored.t + fade.info.wait + fade.info.seconds - stored.ends) < 1e-3)
check("and the one before no longer touches it", on1 == 1 and #fades >= fromStore, on1)
Voices.Duck.idle = quacks

table.clear(animals)
animal("Chicken", 5, "Idle")
animal("Duck", 20, "Idle")
local clucks = Voices.Chicken.idle
Voices.Chicken.idle = {}
run(120)
Voices.Chicken.idle = clucks
check("One without that sound doesn't keep the others quiet", count("idle") >= 4, count("idle") .. " in 2 minutes")

table.clear(animals)
for i = 1, 60 do
	animal(({ "Frog", "Duck", "Chicken", "Rabbit", "Turkey" })[i % 5 + 1], i, if i % 3 == 0 then "Run" else "Idle")
end
run(120)
check("A full farm never plays more than 6 at once", mostAtOnce() <= 6, mostAtOnce())
check("and its calls stay apart", count("idle") >= 25 and count("idle") <= 120 / 0.6, count("idle") .. " in 2 minutes")

local function inMemory(): number
	local names, n = {}, 0
	for _, it in made do
		if it.ClassName == "Sound" and not it.gone and not names[it.Name] then
			names[it.Name] = true
			n += 1
		end
	end
	return n
end
table.clear(animals)
for i, species in { "Frog", "Duck", "Chicken", "Rabbit", "Turkey", "Sheep", "Goat", "Pig", "Llama", "Donkey" } do
	for j = 1, 3 do
		animal(species, i * 2 + j, if j == 3 then "Run" else "Idle")
	end
end
local mostFiles, calling = 0, {}
run(240, function()
	mostFiles = math.max(mostFiles, inMemory())
end)
local many10 = 0
for _, p in plays do
	if kindOf(p) == "idle" and not calling[p.name] then
		calling[p.name] = true
		many10 += 1
	end
end
check("With ten species together, at most 6 are in memory", mostFiles <= 6 and mostFiles >= 5, mostFiles)
check("and all of them still get their turn", many10 == 10, many10 .. " of 10 heard in 4 minutes")

table.clear(animals)
local eater = animal("Rabbit", 5, "Graze")
eater.attributes = { Water = 10, Food = 10 }
run(30, function() -- long enough for 8 drinks even when the takes and gaps it picks are the longest
	eater.attributes.Water += 0.2
end)
check("It drinks while its water goes up", count("drink") >= 8 and count("eat") == 0, count("drink"))
run(20, function()
	eater.attributes.Food += 0.2
end)
check("and eats while its food does", count("eat") >= 8 and count("drink") <= 2, count("eat"))

table.clear(animals)
local frog = animal("Frog", 5, "Run")
frog.size = 1
local function feet(): any
	local on, n = nil, 0
	for _, it in made do
		if it.on and it.Looped then
			on = it
			n += 1
		end
	end
	return on, n
end
run(20)
local on, many = feet()
check("One sound of its feet goes round while it runs", count("run") == 1 and many == 1, count("run"))
run(100)
check("also after a long while", count("run") == 0 and not on.gone and select(2, feet()) == 1)
local normal = on.PlaybackSpeed
frog.rate = 1.7
run(1)
check("It goes faster when the animal does", count("run") == 0 and on.PlaybackSpeed > normal * 1.2, on.PlaybackSpeed / normal)
frog.rate = 0.5
run(1)
check("and slower", count("run") == 0 and on.PlaybackSpeed < normal * 0.8, on.PlaybackSpeed / normal)
frog.rate = 9
run(1)
check("but never like a toy", on.PlaybackSpeed <= 1.45 * 1.06, on.PlaybackSpeed)
frog.rate = 1
frog.size = 8
run(1)
check("A big one is lower", on.PlaybackSpeed < 0.75, on.PlaybackSpeed)
frog.size = 1
frog.clip = "Idle"
run(0.4)
check("It stops when the animal does", select(2, feet()) == 0)
frog.clip = "Run"
run(1)
check("and starts again", select(2, feet()) == 1)
frog.Parent = nil
table.clear(animals)
run(0.4)
check("One that is gone has no feet", select(2, feet()) == 0)
frog.Parent = true
for i = 1, 12 do
	animal(({ "Duck", "Rabbit", "Sheep" })[i % 3 + 1], 10 + i * 4, "Run")
end
run(5)
check("Of a running herd three are heard", select(2, feet()) == 3, select(2, feet()))
table.insert(animals, frog) -- 5 studs away
run(1)
local near = false
for _, it in made do
	near = near or (it.on and it.Looped and it.Name == "Frog")
end
check("and the nearest is one of them", near and select(2, feet()) == 3)
table.clear(animals)
table.insert(animals, frog)

-- A chase, with others standing by.
animal("Turkey", 3, "Idle")
frog.clip = "Idle"
AnimalSounds.chase(frog)
run(6)
check("The standoff is silent", #plays == 0)
table.clear(plays)
frog.clip = "Flee"
AnimalSounds.cue("bolt")
check("It cries out as it bolts", #plays == 1 and kindOf(plays[1]) == "chase" and plays[1].parent == SoundService)
run(6)
check("and as it runs, with its feet", count("chase") >= 2 and count("run") == 1 and select(2, feet()) == 1, count("chase") .. " and " .. count("run"))
frog.clip = "Struggle"
run(8)
local only = true
for _, p in plays do
	only = only and p.name == "Frog"
end
check("Its feet stop there", select(2, feet()) == 0)
check("It struggles on the rope, and nobody else is heard", count("struggle") >= 3 and only, count("struggle"))
table.clear(plays)
AnimalSounds.cue("caught")
run(4)
check("Then it calms down", count("struggle") + count("chase") == 0)
AnimalSounds.chase(nil)
run(60)
local others = false
for _, p in plays do
	others = others or p.name == "Turkey"
end
check("After it, the others are back", others)

print(if failed == 0 then "All good." else failed .. " failed.")
if failed > 0 then
	error("animal sounds")
end
