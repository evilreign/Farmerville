--!strict
-- Levels, XP and rebirth: every number in one place (docs/LEVELS.md).
--
-- Speed and Strength level up separately. The level IS the stat the chase
-- compares with the animal's (Shared/Chase/Difficulty.luau).
--
-- The level limit is worked out against the chase's rule that an animal with
-- more than 2.5 times your Speed or Strength can't be chased. At the first
-- limit of 8, the Zone 2 animals (at most 8) are an even match. In Zone 3 only
-- the Donkey (14/20) and the Llama (18/16) can be tried at all, with about
-- half a second per key, one miss allowed and 8 to 9 presses a second at the
-- end. The Cow and the Emu are out of reach until a rebirth.

local Levels = {}

export type Stat = "speed" | "strength"
export type Entry = { level: number, xp: number } -- xp counts towards the next level only
export type Saved = { speed: Entry, strength: Entry }

Levels.STATS = { "speed", "strength" } :: { Stat }
Levels.NAMES = { speed = "Speed", strength = "Strength" } :: { [string]: string }

Levels.FIRST_COST = 30 -- XP from level 1 to 2
Levels.GROWTH = 1.15 -- each level costs this many times the one before

Levels.BASE_LIMIT = 8 -- highest level before any rebirth
Levels.LIMIT_PER_REBIRTH = 6 -- and how much each rebirth raises it, without end

Levels.REBIRTH_TRAINING = 1.5 -- each rebirth multiplies XP gain by this
Levels.REBIRTH_COINS = 1.2 -- and coins earned by this

function Levels.isStat(value: any): boolean
	return value == "speed" or value == "strength"
end

-- XP to go from `level` to the next one: 30, 35, 40, 46, 52, ...
function Levels.needed(level: number): number
	return math.floor(Levels.FIRST_COST * Levels.GROWTH ^ (level - 1) + 0.5)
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
	return { speed = { level = 1, xp = 0 }, strength = { level = 1, xp = 0 } }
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
	for _, stat in Levels.STATS do
		local entry = raw[stat]
		if type(entry) == "table" then
			local level = math.min(whole(entry.level, 1) or 1, limit)
			local xp = if type(entry.xp) == "number" and entry.xp == entry.xp and entry.xp > 0 then entry.xp else 0
			local cleaned: Entry = { level = level, xp = if level >= limit then 0 else math.min(xp, Levels.needed(level) - 0.01) };
			(saved :: any)[stat] = cleaned
		end
	end
	return saved
end

return Levels
