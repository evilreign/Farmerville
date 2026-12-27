-- Where the XP of each upgrade drops off (Upgrades.reach, Levels.counts).
--   lune run tests/training_wall/check.luau
-- 1. Up to its level a tier trains at full XP; from there it is a wall, for both stats at the same level.
-- 2. Training on is never the quick way past the wall: the next upgrade is.
-- 3. A new player can catch animals at the first wall, and each rebirth can be reached.
-- 4. The advice names an upgrade that helps.
-- 5. The server pays by it, says so once, and nobody loses a level.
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

-- The game's modules, with just enough of Roblox for these.
local stubs: { [string]: any } = {}
local node
node = function(path: string): any
	return setmetatable({ path = path }, { __index = function(_, name)
		if name == "Parent" then
			return node((string.gsub(path, "/[^/]+$", "")))
		elseif name == "WaitForChild" or name == "FindFirstChild" then
			return function(_, child)
				return node(path .. "/" .. child)
			end
		end
		return node(path .. "/" .. name)
	end })
end
local clock = 100
local env: any = {
	game = { GetService = function(_, name)
		return if name == "ReplicatedStorage" then { Shared = node("src/shared"), WaitForChild = function()
			return node("src/shared")
		end } else { GetPlayers = function()
			return {}
		end }
	end },
	Instance = { new = function()
		return { Fire = function() end }
	end },
	os = { clock = function()
		return clock
	end },
	task = { spawn = function() end },
	warn = print,
}
for name, value in roblox :: any do
	env[name] = env[name] or value
end
local loaded = {}
local function load(path: string): any
	if stubs[path] then
		return stubs[path]
	elseif loaded[path] == nil then
		local own = setmetatable({ script = node(path), require = function(at)
			return load(at.path)
		end }, { __index = function(_, name)
			return env[name]
		end })
		for name, value in env do
			own[name] = value
		end
		loaded[path] = luau.load(fs.readFile(path .. ".luau"), { debugName = path, environment = own })()
	end
	return loaded[path]
end
local Levels = load("src/shared/Config/Levels")
local Upgrades = load("src/shared/Config/Upgrades")

local GAMES = { speed = { "race", "boots" }, strength = { "bull", "lasso" } }
local function tiersOf(mini: number, gear: number): any
	return { race = mini, bull = mini, boots = gear, lasso = gear }
end

-- 1
local same, rising = true, true
for _, pair in { { "race", "bull" }, { "boots", "lasso" } } do
	local a, b = Upgrades.BY_ID[pair[1]].tiers, Upgrades.BY_ID[pair[2]].tiers
	for i = 1, #a do
		same = same and a[i].reach == b[i].reach and a[i].cost == b[i].cost
		rising = rising and (i == 1 or a[i].reach > a[i - 1].reach)
	end
end
check("both stats need the same upgrades for a level", same)
check("every tier trains further than the one before", rising)
check("full XP up to the last level of a tier", Levels.counts(35, 36) == 1)
check("half at the wall, almost nothing six levels on", Levels.counts(36, 36) == 0.5 and Levels.counts(42, 36) <= 0.01, Levels.counts(42, 36))
check("a little always counts", Levels.counts(5000, 8) > 0)
local entry, gained, counted = Levels.add({ level = 7, xp = 0 }, 1e4, 50, 8)
check("one big payment doesn't jump over the wall", entry.level < 8 + 8 and gained == entry.level - 7, entry.level)
check("and it says how much of it counted", counted < 1e4 and counted > 0, math.floor(counted))
local free, _, all = Levels.add({ level = 7, xp = 3 }, 1e4, 1000)
check("without a wall all of it does", math.abs(all - 1e4) < 1e-6 and free.level > entry.level)

-- 2: minutes of flawless training without a break from one wall to the next, with the rebirths a player has by then.
-- In the simulation the next upgrade costs both stats together 1 to 25 minutes of earning up to tier 18 (docs/LEVELS.md).
local PATH = { -- minigame tier, gear tier, rebirths
	{ 1, 1, 0 }, { 2, 1, 0 }, { 3, 2, 0 }, { 4, 3, 0 }, { 5, 3, 0 }, { 6, 3, 0 }, { 6, 4, 1 }, { 7, 4, 1 }, { 8, 4, 1 }, { 9, 4, 1 }, { 9, 5, 1 }, { 10, 5, 2 },
	{ 11, 5, 2 }, { 12, 5, 2 }, { 12, 6, 2 }, { 13, 6, 3 }, { 14, 6, 3 }, { 15, 6, 3 }, { 16, 6, 3 }, { 17, 6, 4 }, { 18, 6, 4 }, { 18, 7, 6 }, { 18, 8, 8 }, { 18, 9, 10 }, { 18, 10, 12 },
}
local quickest, where = math.huge, ""
for i = 1, #PATH - 1 do
	local mini, gear, rebirths = PATH[i][1], PATH[i][2], PATH[i][3]
	local from, to = Upgrades.reach(tiersOf(mini, gear), "speed"), Upgrades.reach(tiersOf(PATH[i + 1][1], PATH[i + 1][2]), "speed")
	local perMinute = Upgrades.BY_ID.race.tiers[mini].value * Upgrades.BY_ID.boots.tiers[gear].value * Levels.REBIRTH_TRAINING ^ rebirths * 60 / (31 - 9 * mini / 18)
	local minutes = 0
	for level = from, to - 1 do
		minutes += Levels.needed(level) / perMinute / Levels.counts(level, from)
	end
	if minutes < quickest then
		quickest, where = minutes, string.format("tier %d and gear %d, level %d to %d", mini, gear, from, to)
	end
end
check("training past a wall takes over 10 minutes for each stat", quickest > 10, string.format("%.0f minutes at the quickest: %s", quickest, where))

-- 3
local first = Upgrades.reach(tiersOf(1, 1), "speed")
check("the first wall is at least at the strongest animal of Zone 1, 7", first >= 7, first)
local best = Upgrades.reach(tiersOf(18, 11), "speed")
check("the best gear has no wall", best == math.huge)
local reachable = true
for rebirths = 0, 11 do
	reachable = reachable and Upgrades.reach(tiersOf(18, 10), "speed") >= Levels.limit(rebirths)
end
check("the first twelve rebirths don't need the last gear", reachable)
check("the first rebirth needs tier 6 and gear 3", Upgrades.reach(tiersOf(6, 3), "speed") >= Levels.limit(0) and Upgrades.reach(tiersOf(5, 3), "speed") < Levels.limit(0))

-- 4
local helps, short = true, 0
for mini = 1, 18 do
	for gear = 1, 11 do
		for stat, ids in GAMES do
			local tiers = tiersOf(mini, gear)
			local reach = Upgrades.reach(tiers, stat)
			if reach < math.huge then
				helps = helps and Upgrades.slowAdvice(tiers, stat, reach - 1) == nil
				local advice = Upgrades.slowAdvice(tiers, stat, reach)
				local line, tier = Upgrades.nextFor(tiers, stat, reach)
				if advice and line and tier then
					tiers[line.id] += 1
					helps = helps and Upgrades.reach(tiers, stat) > reach and table.find(ids, line.id) ~= nil and string.find(advice, tier.name, 1, true) ~= nil
					short = math.max(short, #advice)
				else
					helps = false
				end
			end
		end
	end
end
check("the advice is there from the wall on, and buying it helps", helps)
check("it is no longer than the line for being maxed out", short <= 82, short)
check("what it says", Upgrades.slowAdvice(tiersOf(2, 1), "strength", 14) == "You've outgrown this bull. Buy Rusty Bucker for 600 coins.", Upgrades.slowAdvice(tiersOf(2, 1), "strength", 14))
check("no price like 1e+07 in what an upgrade does", string.find(Upgrades.describe(Upgrades.BY_ID.bull, 18), "e+", 1, true) == nil, Upgrades.describe(Upgrades.BY_ID.bull, 18))
check("gear says how much further it trains", Upgrades.describe(Upgrades.BY_ID.boots, 4) == "27x Speed XP, +18 levels" and Upgrades.describe(Upgrades.BY_ID.boots, 11) == "7600x Speed XP, at any level", Upgrades.describe(Upgrades.BY_ID.boots, 11))

-- 5
local told = {}
local data = { rebirths = 3, levels = { speed = { level = 200, xp = 5 }, strength = { level = 1, xp = 0 } }, upgrades = tiersOf(13, 5), bucket = { tier = 1 } }
stubs["src/server/Services/PlayerData"] = { get = function()
	return data
end, markDirty = function() end }
stubs["src/server/Services/Net"] = {
	check = { finite = function(n)
		return type(n) == "number" and n == n and math.abs(n) < math.huge
	end },
	pushState = function() end,
	fireCelebration = function() end,
	register = function() end,
	addStateProvider = function() end,
	notify = function(_, text)
		table.insert(told, text)
	end,
}
stubs["src/server/Services/WaterService"] = {}
stubs["src/server/Services/WornGearService"] = {}
stubs["src/shared/Riding"] = {}
local LevelService = load("src/server/Services/LevelService")
load("src/server/Services/UpgradeService").start()
local player = { SetAttribute = function() end }
local paid = LevelService.award(player, "speed", 410000)
check("a player past the wall keeps their level and gets a hundredth", paid.level == 200 and math.abs(paid.gained - 410000 * 80 * 1.8 ^ 3 * 0.01) < 1, math.floor(paid.gained))
LevelService.award(player, "speed", 1000)
check("they hear why once", #told == 1, told[1])
clock += 301
LevelService.award(player, "speed", 1000)
check("and again after five minutes", #told == 2)
data.upgrades = tiersOf(14, 6)
paid = LevelService.award(player, "speed", 1000)
check("with the next upgrades all of it counts again", #told == 2 and math.abs(paid.gained - 1000 * 240 * 1.8 ^ 3) < 1)

if failed > 0 then
	error(failed .. " checks failed")
end
