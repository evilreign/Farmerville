--!strict
-- Levels, XP and rebirth: every number in one place (docs/LEVELS.md).
--
-- Speed and Strength are each one number, a level that XP raises. It is what the
-- player sees and what the chase compares with the animal's level in the same
-- stat (Animals.SPECIES, Shared/Chase/Difficulty.luau).
--
-- The limit goes with the animals. At the first one, 50, a player can catch all of
-- Zone 2 and most of Zone 3, but not its Buffalo, and nothing in Zone 4. After
-- that a rebirth is worth one or two zones, so there is always a new one to start on
-- before the next rebirth (the table is in docs/LEVELS.md).
--
-- A rebirth doesn't need the limit, only rebirthLevel(). Past the first one that is lower,
-- so a player can rebirth early, or stay and train for the harder animals first.

local Levels = {}

export type Stat = "speed" | "strength"
export type Entry = { level: number, xp: number } -- xp counts towards the next level only
export type Saved = { speed: Entry, strength: Entry, scale: number }

Levels.STATS = { "speed", "strength" } :: { Stat }
Levels.NAMES = { speed = "Speed", strength = "Strength" } :: { [string]: string }

Levels.FIRST_COST = 15 -- XP from level 1 to 2: a good first round, or two poor ones
-- Each level costs this many times the one before, up to the level in `to`. It is
-- steep up to 30, where new minigame tiers and Dusty's gear come quickly. From 30 to 50
-- they come slower and no rebirth helps yet, so it eases off, and again later on.
-- Past 200 it has to keep up with what is still to come. Two rebirths multiply XP by 3.24
-- and a level 25 higher costs 3.7 times as much, so levels stay worth something, and new
-- tiers like today's (1.4 to 1.6 times the XP each) still move a player on.
-- Judge the pace by XP a minute, not a round (owner's request): rounds differ in length.
Levels.GROWTH = {
	{ to = 30, times = 1.12 },
	{ to = 50, times = 1.06 },
	{ to = 60, times = 1.065 },
	{ to = 200, times = 1.046 },
	{ to = math.huge, times = 1.054 },
}

Levels.BASE_LIMIT = 50 -- highest level before any rebirth
Levels.LIMIT_PER_REBIRTH = 50 -- and how much each rebirth raises it, without end

-- The level both stats need for a rebirth (Alex): 50 for the first two, 75 for the next
-- two, 100 for the two after that and so on. Never above the limit.
Levels.REBIRTH_LEVEL = 50
Levels.REBIRTH_LEVEL_STEP = 25
Levels.REBIRTHS_PER_STEP = 2

Levels.REBIRTH_TRAINING = 1.8 -- each rebirth multiplies XP gain by this
Levels.REBIRTH_COINS = 1.4 -- and coins earned by this

-- Running speed in studs per second: 16 (Roblox's own) at Speed 1, 26 at 30,
-- 31 at 60, and never past RUN_START + RUN_BONUS however high it gets.
Levels.RUN_START = 16
Levels.RUN_BONUS = 20
local RUN_SPREAD = 42 -- levels of Speed; a bigger number spreads the bonus over more of them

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

-- XP to go from `level` to the next one: 15, 17, 19, 22, ... 519 at 30.
function Levels.needed(level: number): number
	local cost, from = Levels.FIRST_COST, 1
	for _, band in Levels.GROWTH do
		cost *= band.times ^ (math.clamp(level, from, band.to) - from)
		from = band.to
	end
	return math.floor(cost + 0.5)
end

function Levels.limit(rebirths: number): number
	return Levels.BASE_LIMIT + Levels.LIMIT_PER_REBIRTH * rebirths
end

-- The level both stats need for the next rebirth of a player with this many.
function Levels.rebirthLevel(rebirths: number): number
	return Levels.REBIRTH_LEVEL + Levels.REBIRTH_LEVEL_STEP * (rebirths // Levels.REBIRTHS_PER_STEP)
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
	local needed = Levels.rebirthLevel(rebirths)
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

-- What a player who has reached the limit in `stat` should do, in a few words, or nil
-- if they haven't. `levels` is anything with a level for each stat.
function Levels.maxedAdvice(levels: any, rebirths: number, stat: Stat): string?
	if levels[stat].level < Levels.limit(rebirths) then
		return nil
	end
	local needed = Levels.rebirthLevel(rebirths)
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
