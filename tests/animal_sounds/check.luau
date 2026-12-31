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
local SILENT = { Chicken = { idle = true }, Turkey = { struggle = true, eat = true } }
for species, kinds in Voices do
	check(species .. " has a line in SoundIds and a file", string.find(ids, "\t" .. species .. " = %d+, %-%- assets/audio/animal_" .. string.lower(species) .. "%.ogg") ~= nil and fs.isFile("assets/audio/animal_" .. string.lower(species) .. ".ogg"))
	local last, fine = 0, true
	for _, kind in { "idle", "run", "chase", "struggle", "eat", "drink" } do
		fine = fine and (#kinds[kind] > 0) ~= ((SILENT :: any)[species] ~= nil and SILENT[species][kind] == true)
		for _, part in kinds[kind] do
			fine = fine and part[1] > last + 0.1 and part[2] > part[1]
			last = part[2]
		end
	end
	check(species .. " has each kind it should, apart in the file", fine)
end
for _, species in { "Frog", "Duck", "Chicken", "Rabbit", "Turkey", "Sheep", "Goat", "Pig", "Llama", "Donkey" } do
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

local function instance(class: string): any
	local it: any = { ClassName = class, gone = false, IsLoaded = true }
	function it:Play()
		table.insert(plays, { t = now, name = it.Name, region = it.PlaybackRegion, speed = it.PlaybackSpeed, volume = it.Volume, parent = it.Parent, ends = now + (it.PlaybackRegion.Max - it.PlaybackRegion.Min) / it.PlaybackSpeed })
	end
	function it:Stop() end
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
local modules = {
	Animals = { speciesOf = function(name)
		return name
	end, sizeOf = function(a)
		return a.size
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
		return a.clip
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
		return if name == "SoundService" then SoundService else { WaitForChild = function()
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
check("A duck standing by calls now and then", count("idle") >= 8 and count("idle") <= 30 and count("idle") == #plays, count("idle") .. " in 4 minutes")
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
check("and its calls stay apart", count("idle") >= 25 and count("idle") <= 120 / 0.9, count("idle") .. " in 2 minutes")

table.clear(animals)
local eater = animal("Rabbit", 5, "Graze")
eater.attributes = { Water = 10, Food = 10 }
run(20, function()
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
run(20)
check("Its feet are heard while it runs", count("run") >= 10, count("run"))
frog.size = 8
run(20)
local lower = true
for _, p in plays do
	lower = lower and p.speed < 0.75
end
check("A big one is lower", lower)
frog.size = 1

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
check("and as it runs, with its feet", count("chase") >= 2 and count("run") >= 4, count("chase") .. " and " .. count("run"))
frog.clip = "Struggle"
run(8)
local only = true
for _, p in plays do
	only = only and p.name == "Frog"
end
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
