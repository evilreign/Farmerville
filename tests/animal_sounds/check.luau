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
local Footfalls = luau.load(fs.readFile("src/shared/Config/Footfalls.luau"))()
local ids = fs.readFile("src/shared/Chase/SoundIds.luau")

-- The files and their places. Alex turned down every take there was of these, so they are silent.
local SILENT = {
	Anaconda = { run = true, eat = true, drink = true },
	Lion = { run = true, eat = true, drink = true },
	Elephant = { run = true, eat = true, drink = true },
	DireWolf = { run = true, eat = true, drink = true },
}
-- All of its sounds are in Roblox's store: it has no file of its own, and none in SoundIds.
local function allFromStore(species: string): boolean
	for _, takes in Voices[species] do
		for _, take in takes do
			if not take[3] then
				return false
			end
		end
	end
	return true
end
for species, kinds in Voices do
	if allFromStore(species) then
		check(species .. " is only in the store: no file, and no line in SoundIds", string.find(ids, "\t" .. species .. " = ") == nil and not fs.isFile("assets/audio/animal_" .. string.lower(species) .. ".ogg"))
	else
		check(species .. " has a line in SoundIds and a file", string.find(ids, "\t" .. species .. " = %d+, %-%- assets/audio/animal_" .. string.lower(species) .. "%.ogg") ~= nil and fs.isFile("assets/audio/animal_" .. string.lower(species) .. ".ogg"))
	end
	local last, fine = 0, true
	for _, kind in { "idle", "run", "chase", "struggle", "eat", "drink" } do
		fine = fine and (#kinds[kind] > 0) ~= ((SILENT :: any)[species] ~= nil and SILENT[species][kind] == true)
		for _, part in kinds[kind] do
			if part[3] then -- in Roblox's store, not in this file
				fine = fine and kind ~= "run" and part[1] >= 0 and part[2] > part[1] and part[3] > 1e6 and part[4] > 0 and part[4] <= 7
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

-- Their feet: each step lies in a sound of running, and the feet land in order.
for species, falls in Footfalls do
	local fine = #falls.steps >= 3
	for _, step in falls.steps do
		local inside = false
		for _, part in Voices[species].run do
			inside = inside or (step[1] >= part[1] - 1e-3 and step[2] <= part[2] + 1e-3)
		end
		fine = fine and inside and step[2] - step[1] > 0.03 and step[2] - step[1] < 0.4 and step[3] >= 0.5 and step[3] <= 1.6
	end
	for _, clip in { "Run", "Flee" } do
		local last = -1
		for _, at in falls[clip] do
			fine = fine and at > last and at < 1
			last = at
		end
		fine = fine and #falls[clip] >= 1 and #falls[clip] <= 4
	end
	check(species .. " has steps, and its feet land in order", fine)
end
for species, kinds in Voices do
	check(species .. " has feet, if it has a sound of running", (Footfalls[species] ~= nil) == (#kinds.run > 0))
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
local instance: (class: string) -> any
function instance(class: string): any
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
	function it:Clone()
		local new = instance(class)
		for k, v in it do
			if type(v) ~= "function" and k ~= "on" then
				new[k] = v
			end
		end
		return new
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
	Footfalls = Footfalls,
	AnimalAnimator = { each = function(fn)
		for _, a in animals do
			fn(a, a.Name, a.clip)
		end
	end, playing = function(a)
		return a.clip, { Speed = a.rate or 1, Length = 0.5, TimePosition = (a.time or 0) % 0.5 }
	end },
	SoundMix = { effect = function(s)
		s.mixed = true
	end },
}
local Shared = { WaitForChild = function(_, name)
	return name
end, Chase = { SoundIds = "SoundIds" }, Config = { AnimalVoices = "AnimalVoices", Footfalls = "Footfalls" } }
local source = fs.readFile("src/client/AnimalSounds.luau")
local frame: (() -> ())? = nil
local AnimalSounds = luau.load(source, { environment = {
	game = { GetService = function(_, name)
		return if name == "SoundService" then SoundService elseif name == "TweenService" then TweenService elseif name == "RunService" then { Heartbeat = { Connect = function(_, f)
			frame = f
		end } } else { WaitForChild = function()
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
		for _ = 1, 12 do
			now += 1 / 60
			for _, a in animals do
				a.time = (a.time or 0) + (a.rate or 1) / 60
			end
			(frame :: any)()
		end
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
			if math.abs(part[1] - p.region.Min) < 1e-3 and math.abs(part[2] - p.region.Max) < 1e-3 then
				return kind
			end
		end
	end
	for _, step in Footfalls[p.name].steps do
		if math.abs(step[1] - p.region.Min) < 1e-3 then
			return "step"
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
			n += if kindOf(q) ~= "step" and q.t <= p.t and q.ends > p.t + 1e-6 then 1 else 0
		end
		most = math.max(most, n)
	end
	return most
end

uploaded = false
animal("Duck", 20, "Idle")
run(60)
check("Nothing plays or is made before the upload", #plays == 0 and #made == 0)
table.clear(animals)
animal("Lion", 20, "Idle")
animal("Lion", 30, "Run")
run(120)
check("One that is only in the store calls without a file", count("idle") >= 8 and count("idle") == #plays, count("idle") .. " in 2 minutes")
local right = true
for _, p in plays do
	local id = tonumber(string.match(p.it.SoundId, "%d+$"))
	local found = false
	for _, take in Voices.Lion.idle do
		found = found or (take[3] == id and math.abs(take[1] - p.region.Min) < 1e-3 and math.abs(take[2] - p.region.Max) < 1e-3)
	end
	right = right and found
end
check("each from its own place", right)
table.clear(fades)
uploaded = true
table.clear(animals)
animal("Duck", 20, "Idle")
run(0)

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
-- How many animals' feet are heard, and how many steps there were.
local function feet(): (number, number)
	local who, n = {}, 0
	for _, p in plays do
		if kindOf(p) == "step" then
			who[p.it.Parent] = true
			n += 1
		end
	end
	local many = 0
	for _ in who do
		many += 1
	end
	return many, n
end
local lands = #Footfalls.Frog.Run -- each half second here
run(0.4)
run(20)
local many, steps = feet()
check("Each foot that lands is one step", many == 1 and math.abs(steps - 40 * lands) <= 1, steps .. " steps")
local onTime, twice, late2 = true, 0, 0
for i, p in plays do
	if kindOf(p) == "step" then
		local at = (frog.time - (now - p.t)) / 0.5 % 1
		local off = 1
		for _, land in Footfalls.Frog.Run do
			off = math.min(off, (at - land) % 1)
		end
		onTime = onTime and off <= (1 / 60 + 1e-6) / 0.5
		late2 = math.max(late2, off * 0.5)
		for j = i - 1, 1, -1 do
			if kindOf(plays[j]) == "step" then
				twice += if plays[j].region.Min == p.region.Min then 1 else 0
				break
			end
		end
	end
end
check("at most one frame after it lands", onTime, late2)
check("and never the same step twice in a row", twice == 0, twice)
frog.rate = 1.7
run(20)
local heardLands, before = 0, Footfalls.Frog.Run[lands] - 1 -- feet that land within 0.035 seconds are heard as one
for _, land in Footfalls.Frog.Run do
	if (land - before) * 0.5 / 1.7 >= 0.035 then
		heardLands += 1
		before = land
	end
end
check("It steps faster when the animal does", math.abs(select(2, feet()) - 68 * heardLands) <= 2, select(2, feet()))
local speed = 0
for _, p in plays do
	speed = if kindOf(p) == "step" then math.max(speed, p.speed) else speed
end
check("without sounding like a toy", speed < 1.15, speed)
frog.rate = -1
run(5)
check("Backwards it is silent", select(2, feet()) == 0)
frog.rate = 1
frog.size = 8
frog.clip = "Idle"
run(0.4)
frog.clip = "Run"
run(2)
local low = 9
for _, p in plays do
	low = if kindOf(p) == "step" then math.min(low, p.speed) else low
end
check("A big one is lower", low < 0.75, low)
frog.size = 1
frog.clip = "Idle"
run(0.4)
run(5)
check("It stops when the animal does", select(2, feet()) == 0)
frog.clip = "Run"
run(1)
check("and starts again", feet() == 1)
frog.Parent = nil
table.clear(animals)
run(0.4)
run(2)
check("One that is gone has no feet", feet() == 0)
frog.Parent = true
for i = 1, 12 do
	animal(({ "Duck", "Rabbit", "Sheep" })[i % 3 + 1], 10 + i * 4, "Run")
end
run(0.4)
run(5)
check("Of a running herd three are heard", feet() == 3, (feet()))
table.insert(animals, frog) -- 5 studs away
run(0.4)
run(2)
local near = false
for _, p in plays do
	near = near or (p.name == "Frog" and kindOf(p) == "step")
end
check("and the nearest is one of them", near and feet() == 3, (feet()))

-- One without feet, such as a snake.
local frogFeet = Footfalls.Frog
table.clear(animals)
run(60) -- until it has left memory
Footfalls.Frog = nil
table.insert(animals, frog)
run(10)
local round: any = nil
for _, p in plays do
	round = if p.it.Looped then p else round
end
check("One without feet has a sound that goes round", count("run") == 1 and round ~= nil and round.it.on)
frog.clip = "Idle"
run(0.4)
check("and stops too", round.it.on == false)
Footfalls.Frog = frogFeet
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
check("and as it runs, with its feet", count("chase") >= 2 and select(2, feet()) >= 10 and plays[#plays].parent == SoundService, count("chase") .. " and " .. select(2, feet()))
frog.clip = "Struggle"
run(0.4)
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
