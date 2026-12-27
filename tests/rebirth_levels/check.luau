-- What a rebirth needs, and the levels and XP around it (src/shared/Config/Levels.luau).
--   lune run tests/rebirth_levels/check.luau
-- 1. Two rebirths at 50, two at 75, two at 100 and so on, and never more than a player can reach.
-- 2. Nobody loses a level or a rebirth from when a rebirth needed the limit.
-- 3. The advice names the level a rebirth needs, and is only for who is at the limit.
-- 4. Levels past 200 get dearer faster than rebirths raise XP, and every saved level still loads.
-- 5. Every run and bull gives clearly more XP than the one before.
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
	table.insert(needs, Levels.rebirthLevel(rebirths))
end
check("what the first eight rebirths need", table.concat(needs, " ") == "50 50 75 75 100 100 125 125", table.concat(needs, " "))

local reachable, exact = true, true
for rebirths = 0, 200 do
	local need = Levels.rebirthLevel(rebirths)
	reachable = reachable and need <= Levels.limit(rebirths)
	exact = exact and Levels.rebirthBlocker(saved(need, need), rebirths) == nil and Levels.rebirthBlocker(saved(need, need - 1), rebirths) ~= nil
end
check("a player can always reach it", reachable)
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
check("the other stat's goal", Levels.maxedAdvice(saved(150, 60), 2, "speed") == "Get Strength to level 75 too, then rebirth to go higher.", Levels.maxedAdvice(saved(150, 60), 2, "speed"))
check("ready", Levels.maxedAdvice(saved(150, 75), 2, "speed") == "Rebirth to go higher!")

local dearer = true
for level = 200, 1000, 25 do
	dearer = dearer and Levels.needed(level + 25) / Levels.needed(level) > Levels.REBIRTH_TRAINING ^ 2
end
check("25 levels on cost more than two rebirths make up for", dearer, Levels.needed(225) / Levels.needed(200))
check("a level always has a price", Levels.needed(5000) < math.huge)

local source = fs.readFile("src/shared/Config/Upgrades.luau")
for _, id in { "race", "bull" } do
	local from = assert(string.find(source, 'id = "' .. id .. '"', 1, true))
	local list = string.sub(source, from, string.find(source, "\n\t},", from, true))
	local before, least, tiers = nil :: number?, math.huge, 0
	for value in string.gmatch(list, "value = (%d+)") do
		local now = tonumber(value) :: number
		least = math.min(least, if before then now / before else math.huge)
		before = now
		tiers += 1
	end
	check(id .. ": 18 tiers, each at least 1.4 times the one before", tiers == 18 and least >= 1.4, least)
end

if failed > 0 then
	error(failed .. " checks failed")
end
