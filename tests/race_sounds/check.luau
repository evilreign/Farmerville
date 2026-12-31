-- What the racer hears, against a small stand-in for Roblox.
--   lune run tests/race_sounds/check.luau
-- 1. Every sound the race asks for is in the file, and no two places overlap.
-- 2. Short ones play over each other, not the same take twice running, and none while one still loads.
-- 3. The gale and the hooves are as loud as they are near, and the music makes room for the gale.
-- 4. A tip pauses all of it and lets it go on; afterwards nothing is left. Without uploads nothing breaks.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end
local function read(path: string, environment: any): any
	return luau.load(luau.compile(fs.readFile(path)), { debugName = path, environment = environment })()
end
local Places = read("src/shared/Config/RaceSounds.luau", {})

local uploaded = true
local made: { any } = {}
local function sound(): any
	local s: any = { IsLoaded = true, IsPlaying = false, starts = 0 }
	function s:Play()
		self.IsPlaying = true
		self.starts += 1
	end
	function s:Stop()
		self.IsPlaying = false
	end
	s.Pause = s.Stop
	function s:Resume()
		self.IsPlaying = true
	end
	function s:Destroy()
		self.gone = true
	end
	table.insert(made, s)
	return s
end
local ids = setmetatable({}, { __index = function()
	return if uploaded then 5 else 0
end })
local later: { () -> () } = {}
local function node(name: string): any
	return setmetatable({ name = name }, { __index = function(_, key)
		return if key == "WaitForChild" then function(_, child)
			return node(child)
		end else node(key)
	end })
end
local RaceSound = read("src/client/Training/RaceSound.luau", {
	game = { GetService = function(_, name)
		return if name == "TweenService" then { Create = function(_, s, _, goal)
			return { Play = function()
				for k, v in goal do
					s[k] = v
				end
			end }
		end } else node(name)
	end },
	script = node("script"),
	require = function(n)
		return if n.name == "RaceSounds" then Places elseif n.name == "SoundIds" then ids else { effect = function() end, music = function() end }
	end,
	Instance = { new = sound },
	NumberRange = roblox.NumberRange,
	TweenInfo = { new = function() end },
	task = { delay = function(_, f)
		table.insert(later, f)
	end },
})
local function named(name: string): { any }
	local out = {}
	for _, s in made do
		if s.Name == name then
			table.insert(out, s)
		end
	end
	return out
end

-- 1
local missing, asked = {}, 0
for name in string.gmatch(fs.readFile("src/client/Training/RaceGame.luau"), 'sound%.play%("(%w+)"') do
	asked += 1
	if not Places[name] then
		table.insert(missing, name)
	end
end
for _, name in { "hurdle", "bale", "mud", "cheer", "crow", "warn" } do
	if not Places[name] then
		table.insert(missing, name)
	end
end
check("every sound the race asks for is there", #missing == 0 and asked >= 9, table.concat(missing, ", "))
local all = {}
for _, takes in Places do
	for _, take in takes do
		table.insert(all, take)
	end
end
table.sort(all, function(a, b)
	return a[1] < b[1]
end)
local apart = math.huge
for i = 2, #all do
	apart = math.min(apart, all[i][1] - all[i - 1][2])
end
check("no two of them overlap", apart > 0.1, apart)

-- 2
local s = RaceSound.new()
local voices = named("RaceEffects")
for _ = 1, 4 do
	s.play("crack")
end
local playing, twice, before = 0, false, nil
for _, v in voices do
	playing += if v.IsPlaying then 1 else 0
end
check("short ones play over each other", playing == 4, playing)
for _ = 1, 20 do
	local starts = {}
	for i, v in voices do
		starts[i] = v.starts
	end
	s.play("crack")
	for i, v in voices do
		if v.starts ~= starts[i] then
			twice = twice or v.PlaybackRegion.Min == before
			before = v.PlaybackRegion.Min
		end
	end
end
check("never the same take twice running, however many there are", before ~= nil and not twice)
for _, v in voices do
	v.IsLoaded, v.IsPlaying = false, false
end
s.play("corn")
local any = false
for _, v in voices do
	any = any or v.IsPlaying
	v.IsLoaded = true
end
check("one that is still loading is left out", not any)

-- 3
s.go()
for _, f in later do
	f()
end
local gale, music = named("RaceTornado")[1], named("RaceMusic")[1]
s.near("tornado", 0)
local silent, full = not gale.IsPlaying, music.Volume
s.near("tornado", 0.4)
local some = gale.Volume
s.near("tornado", 1)
check("the gale swells as it comes nearer, and the music makes room", silent and some > 0 and gale.Volume > some and music.Volume < full * 0.5)

-- 4
s.play("thunder")
s.pause(true)
local still = true
for _, v in made do
	still = still and not v.IsPlaying
end
s.near("tornado", 0.5)
still = still and not gale.IsPlaying
s.pause(false)
check("a tip holds all of it, and it goes on", still and gale.IsPlaying and music.IsPlaying)
s.near("tornado", 0)
check("nothing of the gale is left behind it", not gale.IsPlaying and music.Volume == full)
later = {}
s.stop()
s.stop()
for _, f in later do
	f()
end
local left = 0
for _, v in made do
	left += if v.gone then 0 else 1
end
check("afterwards nothing is left", left == 0 and #later == 1, left)
uploaded = false
made = {}
local quiet = RaceSound.new()
quiet.go()
quiet.play("corn")
quiet.near("hooves", 1)
quiet.warn("bull")
quiet.pause(true)
quiet.pause(false)
quiet.stop()
check("without the uploads it is quiet, and nothing breaks", #made == 0)
print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
