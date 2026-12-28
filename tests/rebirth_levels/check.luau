-- What a rebirth needs, and the levels and XP around it (src/shared/Config/Levels.luau).
--   lune run tests/rebirth_levels/check.luau
-- 1. Rebirths at 50, 100, 175, 250, 350, 450 and so on, never lower than the limits were before.
-- 2. Nobody loses a level or a rebirth from before.
-- 3. The advice names the level a rebirth needs, and is only for who is at the limit.
-- 4. The top levels of each later rebirth get dearer at least as fast as it raises XP.
-- 5. Every run, bull, lasso and pair of boots gives at least 2.1 times the XP of the one before, and costs more.
--    There are eighteen runs and bulls, and up to eighteen more for World 2.
local Levels = require("../../src/shared/Config/Levels")
local fs = require("@lune/fs")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local function saved(speed: number, strength: number): any
	return { speed = { level = speed, xp = 0 }, strength = { level = strength, xp = 0 }, scale = Levels.fresh().scale }
end

local needs = {}
for rebirths = 0, 7 do
	table.insert(needs, Levels.limit(rebirths))
end
check("what the first eight rebirths need", table.concat(needs, " ") == "50 100 175 250 350 450 575 700", table.concat(needs, " "))

local reachable, exact = true, true
for rebirths = 0, 200 do
	local need = Levels.limit(rebirths)
	reachable = reachable and need >= 50 + 50 * rebirths
	exact = exact and Levels.rebirthBlocker(saved(need, need), rebirths) == nil and Levels.rebirthBlocker(saved(need, need - 1), rebirths) ~= nil
end
check("never lower than the limits before, 50 more each", reachable)
check("ready at that level in both, not one below", exact)

local kept = true
for rebirths = 0, 12 do
	for _, level in { 1, 49, 50, 99, 100, 50 + 50 * rebirths } do
		if level <= 50 + 50 * rebirths then
			local now = Levels.clean(saved(level, 1), rebirths)
			kept = kept and now.speed.level == level and Levels.cleanRebirths(rebirths) == rebirths
		end
	end
end
check("saved levels and rebirths stay", kept)

check("no advice below the limit", Levels.maxedAdvice(saved(80, 10), 1, "speed") == nil)
check("the other stat's goal", Levels.maxedAdvice(saved(175, 60), 2, "speed") == "Get Strength to level 175 too, then rebirth to go higher.", Levels.maxedAdvice(saved(175, 60), 2, "speed"))
check("ready", Levels.maxedAdvice(saved(175, 175), 2, "speed") == "Rebirth to go higher!")

local dearer = true
for rebirths = 5, 20 do
	dearer = dearer and Levels.needed(Levels.limit(rebirths)) / Levels.needed(Levels.limit(rebirths - 1)) > Levels.REBIRTH_TRAINING
end
check("later rebirths don't get quicker by themselves", dearer)
check("a level always has a price", Levels.needed(5000) < math.huge)

-- With old upgrades a level has to take much longer: the next ones multiply the XP more than the levels between them cost.
check("level 200 costs over 5,000 times level 50", Levels.needed(200) / Levels.needed(50) > 5000, Levels.needed(200) / Levels.needed(50))

local source = fs.readFile("src/shared/Config/Upgrades.luau")
local counts: { [string]: number } = {}
for id, range in { race = { 18, 36 }, bull = { 18, 36 }, lasso = { 11, 11 }, boots = { 11, 11 } } do
	local from = assert(string.find(source, 'id = "' .. id .. '"', 1, true))
	local list = string.sub(source, from, string.find(source, "\n\t},", from, true))
	local before, least, tiers = nil :: number?, math.huge, 0
	local paid, dearerEach = -1, true
	for cost, value in string.gmatch(list, "cost = (%d+), value = (%d+)") do
		local price = tonumber(cost) :: number
		dearerEach = dearerEach and price > paid
		paid = price
		local now = tonumber(value) :: number
		least = math.min(least, if before then now / before else math.huge)
		before = now
		tiers += 1
	end
	counts[id] = tiers
	check(string.format("%s: %d tiers, each dearer and at least 2.1 times the one before", id, tiers), tiers >= range[1] and tiers <= range[2] and dearerEach and least >= 2.1, least)
end

-- The dearer levels past 300 and the upgrades that pay for them only work together.
check("Levels.WORLD2_TIERS is on once there are more than 18 runs and 18 bulls", Levels.WORLD2_TIERS == (counts.race > 18 and counts.bull > 18), Levels.WORLD2_TIERS)

if failed > 0 then
	error(failed .. " checks failed")
end
