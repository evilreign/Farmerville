--!strict
-- Levels, XP and rebirth: every number in one place (docs/LEVELS.md).
--
-- Speed and Strength level up separately. Each level is worth STAT_PER_LEVEL
-- points of the stat, and the points climb with every bit of XP on the way. The
-- stat is what the chase compares with the animal's (Shared/Chase/Difficulty.luau)
-- and what the player sees.
--
-- The level limit goes with the animals' stats (Animals.SPECIES). At the first
-- limit, level 10, a stat is 100: a match for everything in Zone 2 and nothing
-- in Zone 3. The first rebirth matches the Emu and the Cow, the second the
-- Horse, and the third the Ostrich and the Buffalo.

local Levels = {}

export type Stat = "speed" | "strength"
export type Entry = { level: number, xp: number } -- xp counts towards the next level only
export type Saved = { speed: Entry, strength: Entry, scale: number }

Levels.STATS = { "speed", "strength" } :: { Stat }
Levels.NAMES = { speed = "Speed", strength = "Strength" } :: { [string]: string }

Levels.FIRST_COST = 30 -- XP from level 1 to 2
-- Each level costs this many times the one before. It is steep up to the first
-- limit because every training tier doubles the XP, and those levels take the
-- first six tiers. After that the tiers run out, so it eases off.
Levels.GROWTH = 1.7
Levels.LATE_GROWTH = 1.25

Levels.BASE_LIMIT = 10 -- highest level before any rebirth
Levels.LIMIT_PER_REBIRTH = 7 -- and how much each rebirth raises it, without end

Levels.STAT_PER_LEVEL = 11 -- 1 at level 1, 100 at level 10

Levels.REBIRTH_TRAINING = 1.5 -- each rebirth multiplies XP gain by this
Levels.REBIRTH_COINS = 1.2 -- and coins earned by this

-- Running speed in studs per second: 16 (Roblox's own) at Speed 1, 26 at 100,
-- 30 at 177, and never past RUN_START + RUN_BONUS however high it gets.
Levels.RUN_START = 16
Levels.RUN_BONUS = 20
local RUN_SPREAD = 140 -- points of Speed; a bigger number spreads the bonus over more of them

function Levels.runSpeed(speed: number): number
	return Levels.RUN_START + Levels.RUN_BONUS * (1 - math.exp(-(speed - 1) / RUN_SPREAD))
end

-- Saves made before the limit was 10 have no scale. Their limit was 8, plus 6
-- for each rebirth, and clean() moves them to the same share of the new one.
local SCALE = 2
local OLD_LIMIT, OLD_LIMIT_PER_REBIRTH = 8, 6

function Levels.isStat(value: any): boolean
	return value == "speed" or value == "strength"
end

-- XP to go from `level` to the next one: 30, 51, 87, 147, 251, 426, 724, 1231,
-- 2093, then 3558, 4447, ...
function Levels.needed(level: number): number
	local early = math.min(level, Levels.BASE_LIMIT)
	return math.floor(Levels.FIRST_COST * Levels.GROWTH ^ (early - 1) * Levels.LATE_GROWTH ^ (level - early) + 0.5)
end

function Levels.limit(rebirths: number): number
	return Levels.BASE_LIMIT + Levels.LIMIT_PER_REBIRTH * rebirths
end

-- The Speed or Strength an entry is worth. Not rounded; the player sees it
-- rounded down.
function Levels.stat(entry: Entry): number
	return 1 + Levels.STAT_PER_LEVEL * (entry.level - 1 + entry.xp / Levels.needed(entry.level))
end

export type Preview = { limit: number, statLimit: number, trainingMultiplier: number, coinMultiplier: number }

-- What a player with this many rebirths has.
function Levels.rebirthPreview(rebirths: number): Preview
	return {
		limit = Levels.limit(rebirths),
		statLimit = Levels.stat({ level = Levels.limit(rebirths), xp = 0 }),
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

-- A valid copy of saved levels; anything missing or broken starts at level 1.
function Levels.clean(raw: any, rebirths: number): Saved
	local saved = Levels.fresh()
	if type(raw) ~= "table" then
		return saved
	end
	local limit = Levels.limit(rebirths)
	local old = raw.scale ~= SCALE
	local oldLimit = OLD_LIMIT + OLD_LIMIT_PER_REBIRTH * rebirths
	for _, stat in Levels.STATS do
		local entry = raw[stat]
		if type(entry) == "table" then
			local level = whole(entry.level, 1) or 1
			if old then
				level = 1 + math.floor((level - 1) / (oldLimit - 1) * (limit - 1) + 0.5)
			end
			level = math.min(level, limit)
			local xp = if old then 0 elseif type(entry.xp) == "number" and entry.xp == entry.xp and entry.xp > 0 then entry.xp else 0
			local cleaned: Entry = { level = level, xp = if level >= limit then 0 else math.min(xp, Levels.needed(level) - 0.01) };
			(saved :: any)[stat] = cleaned
		end
	end
	return saved
end

return Levels
