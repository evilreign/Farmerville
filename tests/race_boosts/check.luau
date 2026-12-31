-- The boosts (corn and the like) in the chicken race, on every course of both worlds.
--   lune run tests/race_boosts/check.luau
-- 1. There are plenty of them, and a made-up player who does everything right gets every one.
-- 2. All of them together, with the rest of a flawless race, is all of the race's XP and no more, and with
--    the hot streak it pays a little more than that. On Auto the streak goes on. A tumble ends it.
-- 3. A flawless race takes about as long as it did with half as many boosts (WAS), so XP a
--    minute is the same too. Change RoosterRace.BOOST_TICKS when it doesn't.
-- 4. A close call is getting out of the way at the last moment, and only that.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")

-- Seconds of a flawless race on tiers 1, 9, 18 and 36 with about ten boosts of 32 steps.
local WAS = { [1] = 30.86, [9] = 25.49, [18] = 20.88, [36] = 20.88 }
local SEEDS = 60

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

local Random = {
	new = function(seed: number)
		local x = seed % 2147483646 + 1
		local function n()
			x = x * 48271 % 2147483647
			return x / 2147483647
		end
		n()
		return {
			NextNumber = function(_, a, b)
				return (a or 0) + n() * ((b or 1) - (a or 0))
			end,
			NextInteger = function(_, a, b)
				return a + math.floor(n() * (b - a + 1))
			end,
		}
	end,
}
local function node(path: string): any
	return setmetatable({ path = path }, { __index = function(_, key)
		return node(if key == "Parent" then string.match(path, "^(.*)/[^/]+$") :: string else path .. "/" .. key)
	end })
end
local cache = {}
local function load(path: string): any
	cache[path] = cache[path] or luau.load(luau.compile(fs.readFile(path .. ".luau"), { optimizationLevel = 2 }), {
		environment = {
			script = node(path), Random = Random, Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, CFrame = roblox.CFrame,
			Color3 = roblox.Color3, Enum = roblox.Enum,
			require = function(n)
				return load(n.path)
			end,
		} :: any,
	})()
	return cache[path]
end
local Race = load("src/shared/Training/RoosterRace")

-- Plays a race without a mistake: looks for the lanes that lead through the next few things.
local function flawless(seed: number, tier: number): any
	local sim = Race.new(seed, tier)
	local groups = {} -- what is at one place on the course
	for _, o in sim.obstacles do
		local last = groups[#groups]
		if not last or last.s ~= o.s then
			last = { s = o.s, lanes = {} :: { [number]: string } }
			table.insert(groups, last)
		end
		if o.kind == "roller" or o.kind == "bull" or o.kind == "tornado" then
			last.roller = o
		elseif o.kind == "hole" then
			last.hole = o
		else
			last.lanes[o.lane] = o.kind
		end
	end
	-- What a lane costs there: a tumble is far worse than a missed boost.
	local function cost(g: any, lane: number, tick: number): number
		if g.roller then
			return if math.abs(lane - Race.laneOf(g.roller, sim.tier, tick, lane)) < 0.75 then 100 else 0
		end
		if g.hole then
			return if g.hole.open and lane == g.hole.lane then 100 else 0
		end
		local corn = false
		for _, kind in g.lanes do
			corn = corn or kind == "corn"
		end
		local kind = g.lanes[lane]
		return if kind == "bale" then 100 elseif corn and kind ~= "corn" then 10 else 0
	end
	local at = 1
	while not sim.done do
		while groups[at] and groups[at].s <= sim.s do
			at += 1
		end
		local function best(i: number, from: number, s: number, tick: number, deep: number): (number, number)
			local g = groups[i]
			if not g or deep == 0 then
				return 0, math.round(from)
			end
			local steps = (g.s - s) / math.max(sim.v, sim.tier.speed * 1.2) * 30 -- a boost may come between
			local least, pick = math.huge, 2
			for lane = 1, 3 do
				local reach = math.abs(lane - from) - steps * 5.2 / 30 < 0.4 -- lanes per second, about
				local c = (if reach then cost(g, lane, tick + steps) else 100) + math.abs(lane - from) * 0.01
				if c < least then
					c += (best(i + 1, lane, g.s, tick + steps, deep - 1))
				end
				if c < least then
					least, pick = c, lane
				end
			end
			return least, pick
		end
		local action
		local g = groups[at]
		if g then
			local _, lane = best(at, sim.lanePos, sim.s, sim.tick, 4)
			local kind = g.lanes[lane]
			if lane ~= sim.lane then
				action = if lane > sim.lane then Race.LEFT else Race.RIGHT
			elseif (kind == "hurdle" or kind == "mud") and sim.jump == 0 and (g.s - sim.s) / sim.v * 30 < 4 then
				action = Race.JUMP
			end
		end
		local hole = sim.hole -- beside it: not into it
		if hole and action and action ~= Race.JUMP and (if action == Race.LEFT then math.min(3, sim.lane + 1) else math.max(1, sim.lane - 1)) == hole.lane then
			action = nil
		end
		sim:step(action)
	end
	return sim
end

for tier in Race.TIERS do
	local fewest, most, total, got, hits, share, least, ticks, wins, paid = math.huge, 0, 0, 0, 0, 0, 1, 0, 0, 0
	for seed = 1, SEEDS do
		local sim = flawless(seed, tier)
		fewest, most = math.min(fewest, sim.cornTotal), math.max(most, sim.cornTotal)
		total += sim.cornTotal
		got += sim.corn
		hits += sim.hits
		share += sim.base
		least = math.min(least, sim.base)
		paid += sim.share
		ticks += sim.tick
		wins += if sim.won then 1 else 0
	end
	local seconds = ticks / SEEDS / 30
	if process.args[1] == "print" then
		print(string.format("%2d  boosts %.1f (%d to %d), got %.1f%%, tumbles %.2f, share %.4f (least %.3f), paid %.3f, %.2f s, won %d", tier,
			total / SEEDS, fewest, most, 100 * got / total, hits / SEEDS, share / SEEDS, least, paid / SEEDS, seconds, wins))
	else
		local name = "course " .. tier .. ": "
		check(name .. "plenty of boosts", fewest >= 12 and total / SEEDS > 19, string.format("%.1f, %d to %d", total / SEEDS, fewest, most))
		check(name .. "every boost can be had", got / total > 0.985, string.format("%.1f%%", 100 * got / total))
		check(name .. "a flawless race is all of the XP", share / SEEDS > 0.99 and share / SEEDS <= 1, share / SEEDS)
		check(name .. "and a first one pays about all of it", paid / SEEDS > 0.96 and paid / SEEDS <= 1.05, paid / SEEDS)
		if WAS[tier] then
			check(name .. "as long as it was", math.abs(seconds / WAS[tier] - 1) < 0.03, string.format("%.2f seconds, was %.2f", seconds, WAS[tier]))
		end
	end
end

-- The streak ------------------------------------------------------------------
do
	local first = flawless(3, 1)
	local rowsAndCorn = first.rows + first.corn + first.closes
	check("everything done right counts", first.hits == 0 and first.streak == rowsAndCorn, `{first.streak} of {rowsAndCorn}`)
	check("the stars don't count the extra", math.abs(first:result().share - first.base) < 1e-9 and first.base <= 1)
	local on = Race.carryOn(first, 4, 1)
	check("Auto goes on with it", on.streak == first.streak and on:bonus() == Race.MOST and on.share == 0)
	while on.hits == 0 and not on.done do
		on:step() -- runs straight into something
	end
	check("a tumble ends it", on.hits == 1 and on.streak <= 1 and on:bonus() <= Race.EXTRA, on.streak)
	local most = 0
	for seed = 1, SEEDS do
		local again = Race.carryOn(first, seed, 1)
		again.streak = 100
		again.share = 0
		for _ = 1, 3000 do
			again.nextObstacle = #again.obstacles + 1
			again:step()
		end
		most = math.max(most, again.share)
	end
	check("never more than the most it says", most <= Race.MAX_SHARE + 1e-9 and Race.MAX_SHARE < 1.1, Race.MAX_SHARE)
end

-- Close calls -------------------------------------------------------------------
-- One bale in the middle lane, and a press so many steps before it.
local function dodge(before: number, kind: string, from: number, way: number): any
	local sim = Race.new(1, 1)
	sim.v = sim.tier.speed
	sim.lane, sim.lanePos = from, from
	sim.obstacles = { { s = 40, lane = 2, kind = kind, index = 1, row = 1, phase = 0, bridge = false, swings = false } }
	local plain = Race.new(1, 1)
	plain.v, plain.obstacles = plain.tier.speed, {}
	local met = 0
	while plain.s < 40 do
		plain:step()
		met += 1
	end
	while sim.s < 41 do
		sim:step(if sim.tick + 1 == met - before then way else nil)
	end
	return sim
end
do
	local tight = {}
	for before = 0, 30 do
		local sim = dodge(before, "bale", 2, Race.LEFT)
		if sim.closes == 1 and sim.hits == 0 and sim.boost > 0 and sim.streak == 2 then
			table.insert(tight, before)
		elseif sim.closes > 0 or (sim.hits == 0 and sim.boost > 0) then
			table.insert(tight, -1)
		end
	end
	local all = table.concat(tight, " ")
	check("a last-moment dodge is a close call, and speeds you up", #tight >= 6 and tight[1] >= 1 and tight[#tight] == Race.CLOSE_TICKS, all .. " steps before")
	check("too late is a tumble", dodge(0, "bale", 2, Race.LEFT).hits == 1)
	check("an early one is only clean", dodge(20, "bale", 2, Race.LEFT).closes == 0 and dodge(20, "bale", 2, Race.LEFT).streak == 1)
	check("changing lane beside something isn't one", dodge(5, "bale", 3, Race.LEFT).closes == 0 and dodge(5, "bale", 1, Race.RIGHT).closes == 0)
	check("nor is a hurdle or corn", dodge(5, "hurdle", 2, Race.LEFT).closes == 0 and dodge(5, "corn", 2, Race.LEFT).closes == 0)
end

if failed > 0 then
	error(failed .. " checks failed")
end
