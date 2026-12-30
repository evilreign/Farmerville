-- How hard an animal above your stats is to catch (src/shared/Chase/Difficulty.luau).
--   lune run tests/chase_edge/check.luau
-- 1. The reach, how many levels above you is nearly impossible, is what Alex asked for and grows without end.
-- 2. It gets harder with every step of the gap, in Speed and in Strength.
-- 3. Hard is a fight for an average player, and Nearly impossible can still be won by a good one: a whole
--    reach above you takes over 8 hauls a second or bracing in 0.32 s, however high your other stat is.
-- 4. Even matches are easy for anyone, and a new player can catch the first animals.
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local config = { OUTMATCHED = 1.1, BRACE_BONUS = 0.75, BRACE_BONUS_MAX = 3 }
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

for _, want in { { 1, 5 }, { 25, 5 }, { 50, 10 }, { 100, 15 }, { 150, 20 }, { 300, 30 } } do
	check("reach at level " .. want[1], math.abs(Difficulty.reach(want[1]) - want[2]) < 1e-6, Difficulty.reach(want[1]))
end
local grows = true
for level = 1, 3000 do
	local step = Difficulty.reach(level + 1) - Difficulty.reach(level)
	grows = grows and step >= 0 and step <= 0.2 + 1e-6 and (level < 25 or step > 0)
end
check("the reach grows without a jump or an end", grows)

for _, level in { 10, 24, 49, 99, 149, 300, 600, 1200 } do
	local reach = Difficulty.reach(level)
	-- `part` of the reach above the player in one stat, with `spare` times the animal's level in the other.
	local function at(part: number, stat: string, spare: number): any
		local above = level + part * reach
		return if stat == "strength"
			then Difficulty.compute(level, level, level / spare, above)
			else Difficulty.compute(level, level, above, level / spare)
	end
	for _, spare in { 1, 1.5, 4 } do
		local where = string.format(", level %d, other stat %gx", level, spare)
		local harder, smooth = true, true
		local before = nil :: any
		for step = 0, 400 do -- small steps, so a steep part doesn't look like a jump
			local pull, speed = at(step / 400, "strength", spare), at(step / 400, "speed", spare)
			if before then
				harder = harder and pull.needRate >= before.pull.needRate and speed.braceWindow <= before.speed.braceWindow and speed.slip >= before.speed.slip
				smooth = smooth and pull.needRate - before.pull.needRate < 0.15 and before.speed.braceWindow - speed.braceWindow < 0.02
			end
			before = { pull = pull, speed = speed }
		end
		check("harder with every step" .. where, harder)
		check("no jump" .. where, smooth)
		local strong, fast = at(1, "strength", spare), at(1, "speed", spare)
		local hauls = needed(strong)
		check("a whole reach stronger needs 8 to 10 hauls a second" .. where, hauls >= 8 and hauls <= 10, hauls)
		check("a whole reach faster: 0.3 s to brace wins, 0.35 s doesn't" .. where, wins(fast, 9, 0.3) and not wins(fast, 8, 0.35), fast.braceWindow)
		check("the sign says nearly impossible" .. where, fast.label == "Brutal" and strong.label == "Brutal")
	end
	-- The sign tells the truth: an average player hauls 6 times a second and braces in 0.42 s,
	-- a fast one 8 in 0.33 s, the best 10.5 in 0.27 s.
	local function both(part: number): any
		return Difficulty.compute(level, level, level + part * reach, level + part * reach)
	end
	local little, half, most, whole = both(0.3), both(0.55), both(0.7), both(config.OUTMATCHED - 0.01)
	check("0.3 of the reach in both is Hard, and an average player can win, level " .. level, wins(little, 6, 0.42) and little.label == "Hard", little.score)
	check("0.55 is Hard: an average player loses, a fast one wins, level " .. level, not wins(half, 6, 0.42) and wins(half, 8, 0.33) and half.label == "Hard", half.score)
	check("0.7 is nearly impossible, and a good player can win, level " .. level, not wins(most, 6.5, 0.42) and wins(most, 8.5, 0.3) and most.label == "Brutal", most.score)
	check("every chase there is can be won by the best, level " .. level, wins(whole, 11.5, 0.24) and whole.possible, whole.braceWindow)
	local strong, fast = at(1.12, "strength", 1), at(1.12, "speed", 1)
	check("and not above it, level " .. level, not strong.possible and strong.tooStrong and not strong.tooFast and not fast.possible and fast.tooFast)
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
