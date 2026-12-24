--!strict
-- Turns the player's stats and the animal's stats into the numbers of one
-- chase. Pure functions, used by the client to run it and by the server to
-- check the result.
--
-- Speed (player Speed vs animal speed) sets the key prompts:
--   * how long each key window is open,
--   * how many hits it takes to close the gap,
--   * how many misses lose the animal,
--   * how many different keys can come up.
-- Strength (player Strength vs animal strength) sets the finale: the time
-- allowed for the 20 Space presses.
--
-- Only the ratios matter, so stats have no maximum and can grow as far as
-- the animals do. An animal more than 1 / Config.OUTMATCHED_RATIO times
-- your Speed or Strength can't be chased at all (`possible` is false).

local Config = require(script.Parent.Config)

local Difficulty = {}

export type Chase = {
	speedRatio: number, -- player speed / animal speed
	strengthRatio: number, -- player strength / animal strength
	promptWindow: number, -- seconds each key stays open
	promptGap: number, -- seconds between one prompt ending and the next
	hitsNeeded: number, -- hits to close the gap and reach the finale
	missesAllowed: number, -- one more miss than this and it gets away
	keyPools: number, -- how many of Config.KEY_POOLS to draw keys from
	finalePresses: number, -- always Config.FINALE_PRESSES (20)
	finaleWindow: number, -- seconds to land all the presses
	possible: boolean, -- false: the animal is far too fast or strong for you
	label: string, -- "Easy" | "Fair" | "Hard" | "Brutal", for the title card
	score: number, -- 0 (trivial) .. 1 (brutal), for effects that scale with it
}

local function clamp(x: number, a: number, b: number): number
	return math.max(a, math.min(b, x))
end

function Difficulty.compute(playerSpeed: number, playerStrength: number, animalSpeed: number, animalStrength: number): Chase
	local rawSr = playerSpeed / math.max(animalSpeed, 0.01)
	local rawTr = playerStrength / math.max(animalStrength, 0.01)
	local possible = rawSr >= Config.OUTMATCHED_RATIO - 1e-6 and rawTr >= Config.OUTMATCHED_RATIO - 1e-6
	local sr = clamp(rawSr, Config.OUTMATCHED_RATIO, 4)
	local tr = clamp(rawTr, Config.OUTMATCHED_RATIO, 4)

	-- Key prompts. Even match (sr = 1): 0.9 s windows, 6 hits, 2 misses,
	-- two key groups. Above your stats it is meant to be almost impossible,
	-- so the exponents on that side are steep (cubes): at sr 0.9 it is hard
	-- (0.66 s, 8 hits, 1 miss), at 0.8 nearly impossible (0.46 s, 12 hits,
	-- 1 miss) and by 0.6 hopeless (0.22 s, 20 hits, no misses). The easy side
	-- (sr > 1) is gentle.
	local slow = sr < 1
	local window = clamp(0.9 * sr ^ (if slow then 3 else 0.6), 0.22, 1.6)
	local hits = math.round(clamp(6 / sr ^ (if slow then 3 else 0.8), 3, 20))
	local misses = math.round(clamp(2 * sr ^ (if slow then 6 else 0.8), 0, 4))
	local pools = if sr >= 1.3 then 1 elseif sr >= 0.9 then 2 else 3
	local gap = Config.PROMPT_GAP * clamp(sr ^ 0.6, 0.6, 1.2)

	-- Finale: 4 s for 20 presses at an even match (5 presses a second). Above
	-- your strength it shrinks fast: 3.1 s at 0.9, 2.3 s at 0.8, 1.3 s (15
	-- presses a second, out of reach) by 0.6.
	local finaleWindow = clamp(4.0 * tr ^ (if tr < 1 then 2.5 else 0.65), 1.3, 8)

	-- 0..1 difficulty score from both ratios (log scale, even match = 0.5).
	local s = 0.5 - 0.35 * (math.log(sr) / math.log(2)) * (if slow then 2.2 else 0.6) - 0.35 * (math.log(tr) / math.log(2)) * (if tr < 1 then 1.4 else 0.4)
	s = clamp(s, 0, 1)
	local label = if s < 0.3 then "Easy" elseif s < 0.55 then "Fair" elseif s < 0.8 then "Hard" else "Brutal"

	return {
		speedRatio = sr,
		strengthRatio = tr,
		promptWindow = window,
		promptGap = gap,
		hitsNeeded = hits,
		missesAllowed = misses,
		keyPools = pools,
		finalePresses = Config.FINALE_PRESSES,
		finaleWindow = finaleWindow,
		possible = possible,
		label = label,
		score = s,
	}
end

-- What to tell a player who can't chase it yet.
function Difficulty.outmatchedText(chase: Chase, name: string): string
	local what = if chase.speedRatio <= Config.OUTMATCHED_RATIO and chase.strengthRatio <= Config.OUTMATCHED_RATIO
		then "fast and strong"
		elseif chase.speedRatio <= Config.OUTMATCHED_RATIO then "fast"
		else "strong"
	return "That " .. name .. " is far too " .. what .. " for you. Raise your stats (or rebirth) and come back!"
end

-- Gap (0 = touching, 1 = about to lose it) after `hits` and `misses`.
-- Starts at 0.75; each hit closes 1/hitsNeeded of it, each miss opens a share
-- of the rest towards 1.
function Difficulty.gap(chase: Chase, hits: number, misses: number): number
	local closed = math.clamp(hits / chase.hitsNeeded, 0, 1)
	local opened = math.clamp(misses / (chase.missesAllowed + 1), 0, 1)
	return math.clamp(0.75 * (1 - closed) + 0.25 * opened + 0.5 * opened * (1 - closed), 0, 1)
end

-- Server check of a finished chase: did the reported numbers add up to a catch?
function Difficulty.isCatch(chase: Chase, hits: number, misses: number, presses: number, finaleTime: number): boolean
	return hits >= chase.hitsNeeded
		and misses <= chase.missesAllowed
		and presses >= chase.finalePresses
		and finaleTime <= chase.finaleWindow + 0.25 -- latency slack
		and finaleTime >= chase.finalePresses * 0.045 -- faster than ~22 presses/s isn't human
end

return Difficulty
