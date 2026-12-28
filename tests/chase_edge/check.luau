-- How hard an animal above your stats is to catch (src/shared/Chase/Difficulty.luau).
--   lune run tests/chase_edge/check.luau
-- 1. It gets harder with every step of the gap, in Speed and in Strength.
-- 2. At 35% above you in either, winning takes about 10 hauls a second or a reaction of about
--    0.28 s, the edge of human skill (Alex), however high your other stat is.
-- 3. Even matches are easy for anyone, and a new player can catch the first animals.
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local config = { OUTMATCHED_RATIO = 0.5, BRACE_BONUS = 0.75, BRACE_BONUS_MAX = 3 }
local source = string.gsub(fs.readFile("src/shared/Chase/Difficulty.luau"), "require%(script%.Parent%.Config%)", "CONFIG")
local Difficulty = luau.load(source, { environment = { CONFIG = config } })()
local configSource = fs.readFile("src/shared/Chase/Config.luau")
for name, value in config do
	assert(string.find(configSource, "Config." .. name .. " = " .. value, 1, true), name .. " changed in Config")
end

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Does a steady `rate` win, for someone who braces in `reaction` seconds?
local function wins(chase: any, rate: number, reaction: number): boolean
	local slipped, braced = 0, 0
	for step = 1, 400 do
		local t = step * 0.05
		if Difficulty.lungesBy(chase, t) > slipped + braced then
			if reaction <= chase.braceWindow then
				braced += 1
			else
				slipped += 1
			end
		end
		local x = Difficulty.tugX(chase, t, math.floor(math.min(rate, chase.maxPressRate) * t), slipped, braced)
		if x <= 0 then
			return true
		elseif x >= 1 or t > Difficulty.timeLimitFor(chase, braced) then
			return false
		end
	end
	return false
end

-- The slowest hauling that wins with every lunge braced.
local function needed(chase: any): number
	for tenths = 10, 140 do
		if wins(chase, tenths / 10, 0) then
			return tenths / 10
		end
	end
	return math.huge
end

local function at(gap: number, stat: string, other: number): any
	local low = 100 / (1 + gap)
	return if stat == "strength" then Difficulty.compute(other, low, 100, 100) else Difficulty.compute(low, other, 100, 100)
end

for _, other in { 100, 150, 400 } do
	local harder, smooth = true, true
	local before = nil :: any
	for step = 0, 40 do
		local pull, speed = at(step / 100, "strength", other), at(step / 100, "speed", other)
		if before then
			harder = harder and pull.needRate >= before.pull.needRate and speed.braceWindow <= before.speed.braceWindow and speed.slip >= before.speed.slip
			smooth = smooth and pull.needRate - before.pull.needRate < 0.8 and before.speed.braceWindow - speed.braceWindow < 0.05
		end
		before = { pull = pull, speed = speed }
	end
	check("harder with every step, other stat " .. other, harder)
	check("no jump, other stat " .. other, smooth)
	local hauls = needed(at(0.35, "strength", other))
	check("35% stronger needs 9.5 to 10.5 hauls a second, other stat " .. other, hauls >= 9.5 and hauls <= 10.5, hauls)
	local fast = at(0.35, "speed", other)
	check("35% faster: 0.25 s to brace wins, 0.33 s doesn't, other stat " .. other, wins(fast, 10, 0.25) and not wins(fast, 8, 0.33), fast.braceWindow)
	check("35%: the sign says nearly impossible, other stat " .. other, fast.label == "Brutal" and at(0.35, "strength", other).label == "Brutal")
end
check("an even match: 5 hauls a second and a slow reaction win", wins(Difficulty.compute(100, 100, 100, 100), 5, 0.6))
local animals = fs.readFile("src/shared/Animals.luau")
local first = 0
for speed, strength in string.gmatch(animals, "stats = { speed = (%d+), strength = (%d+) }") do
	if wins(Difficulty.compute(1, 1, tonumber(speed), tonumber(strength)), 5, 0.6) then
		first += 1
	end
end
check("level 1 can catch an animal", first >= 1, first)

if failed > 0 then
	error(failed .. " checks failed")
end
