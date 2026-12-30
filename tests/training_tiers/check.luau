-- Saved runs and bulls, and how their numbers read (src/shared/Config/Upgrades.luau, src/client/Util.luau).
--   lune run tests/training_tiers/check.luau
-- 1. Every tier comes back from a save as it was, with 18 tiers in the game and with 36.
-- 2. A server with 18 tiers doesn't cut back a player who has bought more on one with 36.
-- 3. Saves from the six-tier and the nine-tier game still open.
-- 4. The large numbers of the late tiers and levels read short.
-- 5. Each run and each bull has its row of rules.
-- 6. The prices of World 2's runs and bulls match, and go up in steps a player notices.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local Util = require("../../src/client/Util")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local source = fs.readFile("src/shared/Config/Upgrades.luau")
-- The module as a server with this many runs and bulls has it.
local function server(count: number): any
	local module = luau.load(luau.compile(source), {
		environment = {
			script = { Parent = { Water = true } },
			Color3 = { fromRGB = function() end },
			require = function()
				return { WELLS = {}, BUCKETS = {} }
			end,
		},
	})() :: any
	for _, id in { "race", "bull" } do
		local tiers = module.BY_ID[id].tiers
		while #tiers > count do
			table.remove(tiers)
		end
		while #tiers < count do
			local last = tiers[#tiers]
			table.insert(tiers, { name = "Tier " .. #tiers + 1, cost = last.cost * 1.4, value = last.value * 2.2 })
		end
	end
	for _, id in { "well", "pasture" } do
		if #module.BY_ID[id].tiers == 0 then
			module.BY_ID[id].tiers = { { name = "", cost = 0, value = 1 } }
		end
	end
	return module
end

local now, later = server(18), server(36)
local function same(module: any, from: number, to: number): boolean
	local ok = true
	for tier = from, to do
		local back = module.clean(module.toSave(module.clean({ race18 = tier, bull18 = tier })))
		ok = ok and back.race == tier and back.bull == tier and back.raceAbove == nil
	end
	return ok
end
check("18 tiers: each comes back", same(now, 1, 18))
check("36 tiers: each comes back", same(later, 1, 36))

local kept, playable = true, true
for tier = 19, 36 do
	local there = now.clean(later.toSave(later.clean({ race18 = tier, bull18 = 5 })))
	playable = playable and there.race == 18 and there.bull == 5
	local saved = now.toSave(there)
	kept = kept and saved.race18 == tier and saved.raceAbove == nil and later.clean(saved).race == tier and later.clean(saved).bull == 5
end
check("a server with 18 plays such a save with its last tier", playable)
check("and hands on the one the player bought", kept)
local cut = now.clean({ race18 = 25 })
cut.race = 3 -- an admin set it
check("a tier that was set lower stays lower", now.toSave(cut).race18 == 3)

local nine = now.clean({ race = 9, bull = 2, layout = 2 })
check("a nine-tier save", nine.race == 17 and nine.bull == 3, nine.race .. " " .. nine.bull)
local six = now.clean({ race = 6, bull = 1 })
check("a six-tier save", six.race == 17 and six.bull == 1, six.race .. " " .. six.bull)
local broken = later.clean({ race18 = 0 / 0, bull18 = math.huge })
check("a broken save", broken.race == 1 and broken.bull == 36 and broken.bullAbove == nil)

for n, text in { [1500] = "1,500", [15000] = "15K", [2.5e6] = "2.5M", [3.3e8] = "330M", [6.3e10] = "63B", [4.8e14] = "480T", [2e15] = "2Qa", [2.01e19] = "20.1Qi", [1.3e21] = "1.3Sx" } do
	check("short: " .. text, Util.compact(n) == text, Util.compact(n))
end
local race = later.BY_ID.race
for value, text in { [900] = "900", [3.3e8] = "330 million", [1.6e9] = "1.6 billion", [4.8e14] = "480 trillion" } do
	race.tiers[36].value = value
	check("in words: " .. text, later.describe(race, 36) == text .. " Speed XP a race, and a little more on a hot streak", later.describe(race, 36))
end

for id, path in { race = "src/shared/Training/RoosterRace.luau", bull = "src/shared/Training/BullRide.luau" } do
	local rules = fs.readFile(path)
	local from = assert(string.find(rules, "%.TIERS = {"))
	local _, rows = string.gsub(string.sub(rules, from, string.find(rules, "\n}", from)), "\n\t{", "")
	local start = assert(string.find(source, 'id = "' .. id .. '"', 1, true))
	local list = string.sub(source, start, string.find(source, "\n\t},", start, true))
	local _, tiers = string.gsub(list, "{ name = ", "")
	check(id .. ": a row of rules for each tier", rows == tiers, rows .. " " .. tiers)
end

-- World 2's prices: a bull and the race beside it cost the same, and each is clearly dearer than the one before.
do
	local race, bull = later.BY_ID.race.tiers, later.BY_ID.bull.tiers
	local same36, least = true, math.huge
	for tier = 19, 36 do
		same36 = same36 and race[tier].cost == bull[tier].cost
		least = math.min(least, bull[tier].cost / bull[tier - 1].cost)
	end
	check("World 2: a bull costs what the race beside it does", same36)
	check("World 2: each costs over 1.4 times the one before", least > 1.42, string.format("least %.2f", least))
end

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
