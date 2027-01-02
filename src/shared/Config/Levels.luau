--!strict
-- Levels, XP and rebirth: every number in one place (docs/LEVELS.md).
--
-- Speed and Strength are each one number, a level that XP raises. It is what the
-- player sees and what the chase compares with the animal's level in the same
-- stat (Animals.SPECIES, Shared/Chase/Difficulty.luau).
--
-- The limit goes with the animals. At the first one, 50, a player can catch all of
-- Zone 2 and the Emu and Cow of Zone 3, and nothing in Zone 4. After
-- that a rebirth is worth one or two zones, so there is always a new one to start on
-- before the next rebirth (the table is in docs/LEVELS.md).

local Levels = {}

export type Stat = "speed" | "strength"
export type Entry = { level: number, xp: number } -- xp counts towards the next level only
export type Saved = { speed: Entry, strength: Entry, scale: number }

Levels.STATS = { "speed", "strength" } :: { Stat }
Levels.NAMES = { speed = "Speed", strength = "Strength" } :: { [string]: string }
Levels.TRAINED = { speed = "in the rooster race", strength = "on the bull" } :: { [string]: string } -- where
Levels.OTHER = { speed = "strength", strength = "speed" } :: { [string]: Stat }

Levels.FIRST_COST = 15 -- XP from level 1 to 2: a good first round, or two poor ones
-- Each level costs this many times the one before, up to the level in `to`. That keeps step
-- with the upgrades (Config/Upgrades.luau): with the ones a player can pay for by then, levels come
-- as fast as they should, and with old ones many times slower, so players have to go and earn
-- coins (owner's request). Make the one steeper and the other has to follow, or the game takes longer
-- to beat. Past 850 there is nothing left to buy. The top levels
-- of each rebirth then cost at least 2.5 times as much, for 1.8 times the XP.
-- Judge the pace by XP a minute, not a round (owner's request): rounds differ in length.
Levels.GROWTH = {
	{ to = 15, times = 1.255 },
	{ to = 30, times = 1.13 },
	{ to = 50, times = 1.09 },
	{ to = 100, times = 1.09 },
	{ to = 175, times = 1.0787 },
	{ to = 250, times = 1.075 },
	{ to = 300, times = 1.0255 },
}
-- Set this to true in the change that brings the first runs AND bulls past tier 18 (tests/rebirth_levels
-- fails until then). Without those upgrades nobody could pay for these levels; with them, levels that
-- stay cheap would rush players through World 2, which should take twice as long as World 1 (owner's request).
Levels.WORLD2_TIERS = true
for _, band in
	if Levels.WORLD2_TIERS
		then {
			-- Set for World 2 to take about 10 hours and its zones about as long as each other (docs/LEVELS.md).
			-- A little steeper adds hours: 1.09, 1.055 and 1.045 here made it about 20.
			{ to = 350, times = 1.065 },
			{ to = 510, times = 1.045 },
			{ to = 700, times = 1.04 },
			{ to = 850, times = 1.03 },
			{ to = 1300, times = 1.0094 },
			{ to = math.huge, times = 1.006 },
		}
		else {
			{ to = 350, times = 1.0255 },
			{ to = 1300, times = 1.0094 },
			{ to = math.huge, times = 1.006 },
		}
do
	table.insert(Levels.GROWTH, band)
end

-- The level both stats need for a rebirth, which is also as high as they go before it:
-- 50, 100, 175, 250, 350, 450, 575, 700 and so on. The step to the next one grows by 25
-- every two rebirths (Alex).
Levels.FIRST_LIMIT = 50
Levels.LIMIT_STEP_GROWTH = 25

Levels.REBIRTH_TRAINING = 1.8 -- each rebirth multiplies XP gain by this
Levels.REBIRTH_COINS = 1.4 -- and coins earned by this

-- Running speed in studs per second: 16 (Roblox's own) at Speed 1, 29 at 30, 35 at 50,
-- 43 at 100, and never past RUN_START + RUN_BONUS however high it gets. Only for running
-- round the game: a chase or a race has speeds of its own.
Levels.RUN_START = 16
Levels.RUN_BONUS = 34
local RUN_SPREAD = 60 -- levels of Speed; a bigger number spreads the bonus over more of them

function Levels.runSpeed(speed: number): number
	return Levels.RUN_START + Levels.RUN_BONUS * (1 - math.exp(-(speed - 1) / RUN_SPREAD))
end

-- Older saves had fewer, bigger levels, each costing 1.2 times the one before:
--   scale 2: up to 10, plus 7 for each rebirth
--   none:    up to 8, plus 6 for each rebirth
-- clean() moves them to the same share of the limit there was when the levels changed
-- to these, 30 and 30 more for each rebirth. That was before the first limit became 50.
local SCALE = 3
local OLD_FIRST_COST, OLD_GROWTH = 30, 1.2
local CONVERTED_LIMIT = 30

function Levels.isStat(value: any): boolean
	return value == "speed" or value == "strength"
end

-- XP to go from `level` to the next one: 15, 19, 24, 30, ... 2,256 at 30.
function Levels.needed(level: number): number
	local cost, from = Levels.FIRST_COST, 1
	for _, band in Levels.GROWTH do
		cost *= band.times ^ (math.clamp(level, from, band.to) - from)
		from = band.to
	end
	return math.floor(cost + 0.5)
end

-- The steps up to it are 50, 50, 75, 75, 100, 100...
function Levels.limit(rebirths: number): number
	return Levels.FIRST_LIMIT * (rebirths + 1) + Levels.LIMIT_STEP_GROWTH * (rebirths * rebirths // 4)
end

export type Preview = { limit: number, trainingMultiplier: number, coinMultiplier: number }

-- What a player with this many rebirths has.
function Levels.rebirthPreview(rebirths: number): Preview
	return {
		limit = Levels.limit(rebirths),
		trainingMultiplier = Levels.REBIRTH_TRAINING ^ rebirths,
		coinMultiplier = Levels.REBIRTH_COINS ^ rebirths,
	}
end

function Levels.fresh(): Saved
	return { speed = { level = 1, xp = 0 }, strength = { level = 1, xp = 0 }, scale = SCALE }
end

-- A copy with both stats at exactly these levels, or at the limit if that is lower. The XP towards
-- the next level stays for a stat whose level doesn't change, and else starts at none.
function Levels.set(saved: Saved, rebirths: number, wanted: { speed: number, strength: number }): Saved
	local out = { scale = saved.scale }
	for _, stat in Levels.STATS do
		local entry: Entry = (saved :: any)[stat]
		local level = math.clamp((wanted :: any)[stat], 1, Levels.limit(rebirths))
		out[stat] = { level = level, xp = if level == entry.level then entry.xp else 0 }
	end
	return out :: any
end

-- Adds XP to one stat, going up as many levels as it pays for. At the limit
-- XP stops at 0. Returns the new entry and the levels gained.
function Levels.add(entry: Entry, xp: number, limit: number): (Entry, number)
	local level, have = entry.level, entry.xp + xp
	while level < limit and have >= Levels.needed(level) do
		have -= Levels.needed(level)
		level += 1
	end
	if level >= limit then
		have = 0
	end
	return { level = level, xp = have }, level - entry.level
end

-- Why this player can't rebirth yet, or nil if they can.
function Levels.rebirthBlocker(saved: Saved, rebirths: number): string?
	local needed = Levels.limit(rebirths)
	local missing = {}
	for _, stat in Levels.STATS do
		if (saved :: any)[stat].level < needed then
			table.insert(missing, Levels.NAMES[stat])
		end
	end
	if #missing == 0 then
		return nil
	end
	return string.format("Reach level %d in %s to rebirth.", needed, table.concat(missing, " and "))
end

-- What to do, for a player who has the other stat left to train.
function Levels.trainFirst(stat: Stat, limit: number): string
	return string.format("Train %s to %d %s, then rebirth!", Levels.NAMES[stat], limit, Levels.TRAINED[stat])
end

-- What a player who has reached the limit in `stat` should do, in a few words, or nil
-- if they haven't. `levels` is anything with a level for each stat.
function Levels.maxedAdvice(levels: any, rebirths: number, stat: Stat): string?
	if levels[stat].level < Levels.limit(rebirths) then
		return nil
	end
	local needed = Levels.limit(rebirths)
	for _, other in Levels.STATS do
		if levels[other].level < needed then
			return string.format("Get %s to level %d too, then rebirth to go higher.", Levels.NAMES[other], needed)
		end
	end
	return "Rebirth to go higher!"
end

local function whole(n: any, min: number): number?
	if type(n) == "number" and n == n and n ~= math.huge and n >= min then
		return math.floor(n)
	end
	return nil
end

function Levels.cleanRebirths(raw: any): number
	return whole(raw, 0) or 0
end

-- An older save's entry, as far along the limit it is moved to as it was along its own.
local function convert(level: number, xp: number, scale: any, rebirths: number): Entry
	local oldLimit = if scale == 2 then 10 + 7 * rebirths else 8 + 6 * rebirths
	local part = math.min(xp / (OLD_FIRST_COST * OLD_GROWTH ^ (level - 1)), 1)
	local share = math.min((level - 1 + part) / (oldLimit - 1), 1)
	local exact = 1 + share * (CONVERTED_LIMIT * (1 + rebirths) - 1) + 1e-6
	local now = math.floor(exact)
	return { level = now, xp = (exact - now) * Levels.needed(now) }
end

-- A valid copy of saved levels; anything missing or broken starts at level 1.
function Levels.clean(raw: any, rebirths: number): Saved
	local saved = Levels.fresh()
	if type(raw) ~= "table" then
		return saved
	end
	local limit = Levels.limit(rebirths)
	for _, stat in Levels.STATS do
		local entry = raw[stat]
		if type(entry) == "table" then
			local level = whole(entry.level, 1) or 1
			local xp = if type(entry.xp) == "number" and entry.xp > 0 and entry.xp < math.huge then entry.xp else 0
			if raw.scale ~= SCALE then
				local converted = convert(level, xp, raw.scale, rebirths)
				level, xp = converted.level, converted.xp
			end
			-- A level may have needed more XP when this was saved. What is over goes on
			-- to the next one, so nobody loses any.
			(saved :: any)[stat] = Levels.add({ level = math.min(level, limit), xp = xp }, 0, limit)
		end
	end
	return saved
end

return Levels
