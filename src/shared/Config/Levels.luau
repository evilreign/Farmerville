--!strict
-- Levels, XP and rebirth: every number in one place (docs/LEVELS.md).
--
-- Speed and Strength are each one number, a level that XP raises. It is what the
-- player sees and what the chase compares with the animal's level in the same
-- stat (Animals.SPECIES, Shared/Chase/Difficulty.luau).
--
-- The limit goes with the animals. At the first one, 30, a player can catch most
-- of Zone 2, but not its Donkey, and nothing in Zone 3. After that each rebirth is
-- worth about a zone: the first matches most of Zone 3, the second the rest of it and
-- the easiest of Zone 4, the third all of Zone 4 and the easiest of Zone 5, and so on.
-- So there is always a new zone to start on before the next rebirth.

local Levels = {}

export type Stat = "speed" | "strength"
export type Entry = { level: number, xp: number } -- xp counts towards the next level only
export type Saved = { speed: Entry, strength: Entry, scale: number }

Levels.STATS = { "speed", "strength" } :: { Stat }
Levels.NAMES = { speed = "Speed", strength = "Strength" } :: { [string]: string }

Levels.FIRST_COST = 15 -- XP from level 1 to 2: a good first round, or two poor ones
-- Each level costs this many times the one before, up to the level in `to`. It is
-- steep up to the first limit, where new minigame tiers and Dusty's gear come quickly.
-- They come slower after each rebirth, so it eases off.
Levels.GROWTH = {
	{ to = 30, times = 1.145 },
	{ to = 60, times = 1.075 },
	{ to = 120, times = 1.045 },
	{ to = math.huge, times = 1.023 },
}

-- The higher the level, the more XP the same round gives: this many times more for each
-- level between BONUS_FROM and BONUS_TO, and the most it reached from there on. Without
-- it the levels from 20 to 30 drag, whatever the player has bought.
Levels.BONUS_FROM = 15
Levels.BONUS_TO = 30
Levels.BONUS_GROWTH = 1.08

Levels.BASE_LIMIT = 30 -- highest level before any rebirth
Levels.LIMIT_PER_REBIRTH = 30 -- and how much each rebirth raises it, without end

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
-- clean() moves them to the same share of the limit.
local SCALE = 3
local OLD_FIRST_COST, OLD_GROWTH = 30, 1.2

function Levels.isStat(value: any): boolean
	return value == "speed" or value == "strength"
end

-- XP to go from `level` to the next one: 15, 17, 20, 23, ... 761 at 30.
function Levels.needed(level: number): number
	local cost, from = Levels.FIRST_COST, 1
	for _, band in Levels.GROWTH do
		cost *= band.times ^ (math.clamp(level, from, band.to) - from)
		from = band.to
	end
	return math.floor(cost + 0.5)
end

-- What XP gained at this level is multiplied by: 1 up to 15, 1.5 at 20, 2.2 at 25, 3.2 from 30.
function Levels.xpBonus(level: number): number
	return Levels.BONUS_GROWTH ^ (math.clamp(level, Levels.BONUS_FROM, Levels.BONUS_TO) - Levels.BONUS_FROM)
end

function Levels.limit(rebirths: number): number
	return Levels.BASE_LIMIT + Levels.LIMIT_PER_REBIRTH * rebirths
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
	local limit = Levels.limit(rebirths)
	local missing = {}
	for _, stat in Levels.STATS do
		if (saved :: any)[stat].level < limit then
			table.insert(missing, Levels.NAMES[stat])
		end
	end
	if #missing == 0 then
		return nil
	end
	return string.format("Reach level %d in %s to rebirth.", limit, table.concat(missing, " and "))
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

-- An older save's entry, as far along the new limit as it was along its own.
local function convert(level: number, xp: number, scale: any, rebirths: number): Entry
	local oldLimit = if scale == 2 then 10 + 7 * rebirths else 8 + 6 * rebirths
	local part = math.min(xp / (OLD_FIRST_COST * OLD_GROWTH ^ (level - 1)), 1)
	local share = math.min((level - 1 + part) / (oldLimit - 1), 1)
	local exact = 1 + share * (Levels.limit(rebirths) - 1) + 1e-6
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
			level = math.min(level, limit)
			local cleaned: Entry = { level = level, xp = if level >= limit then 0 else math.min(xp, Levels.needed(level) - 0.01) };
			(saved :: any)[stat] = cleaned
		end
	end
	return saved
end

return Levels
