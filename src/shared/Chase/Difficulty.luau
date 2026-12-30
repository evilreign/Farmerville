--!strict
-- Turns the player's stats and the animal's stats into the numbers of one
-- chase. Pure functions, used by the client to run it and by the server to
-- check the result.
--
-- The chase ends in a tug-of-war on the lasso rope. A knot on the rope sits
-- at x: 0 means the animal is reeled in (caught), 1 means it pulled loose.
--   * Strength (yours against the animal's) sets how hard it pulls (the knot
--     creeps toward 1 every second) and how far each Space press hauls it
--     back. Above your strength you have to mash ever faster.
--   * Speed (yours against the animal's) sets its lunges: how often it bolts
--     to one side, how long you have to brace (press that side's key), and
--     how much rope it rips out when you don't. It also sets the time limit.
--
-- The knot only ever moves by these sums, so the server can replay it from
-- the counts the client reports (Difficulty.tugX).
--
-- Above you, what counts is how many levels the animal has more than you, never a
-- percentage (Alex, 29 Dec): Difficulty.reach says how many are nearly impossible. It grows
-- without end, so stats have no maximum. An animal Config.OUTMATCHED times that far above
-- your Speed or Strength can't be chased at all (`possible` is false).

local Config = require(script.Parent.Config)

local Difficulty = {}

export type Chase = {
	tooFast: boolean, -- so far above your Speed that it can't be chased
	tooStrong: boolean, -- the same for Strength
	speedEdge: number, -- how your Speed compares (edge), 1 is an even match: helped by spare strength (compensate)
	strengthEdge: number, -- the same for Strength: helped by spare speed
	-- The tug (knot position x: 0 caught, 1 loose).
	tugStart: number, -- x when the noose cinches
	pull: number, -- x per second the animal pulls toward 1
	heave: number, -- x each counted Space press hauls back toward 0
	maxPressRate: number, -- presses per second that count (faster ones are ignored)
	timeLimit: number, -- seconds of tug before it wears you out and slips free
	firstLunge: number, -- seconds into the tug of the first lunge
	lungeEvery: number, -- seconds between lunges
	braceWindow: number, -- seconds to press the matching side's key
	slip: number, -- x a lunge rips out when you don't brace
	bracedSlip: number, -- x it still takes when you do
	needRate: number, -- presses per second it takes to win in about TUG_TARGET seconds (for hints)
	possible: boolean, -- false: the animal is far too fast or strong for you
	label: string, -- "Easy" | "Fair" | "Hard" | "Brutal", for the title card
	score: number, -- 0 (trivial) .. 1 (brutal), for effects that scale with it
}

local function clamp(x: number, a: number, b: number): number
	return math.max(a, math.min(b, x))
end

local TUG_START = 0.5
local HEAVE = 0.025 -- 20 hauls from the start with no pull
local MAX_RATE = 14 -- nobody keeps up more than this
local TUG_TARGET = 5 -- seconds a well-matched tug takes at the needed rate

-- Presses a second it takes to beat a pull (and the lunges' braced slips) in
-- about TUG_TARGET seconds. An even match: 4.5 a second. It climbs smoothly with the part of
-- your reach the animal is above you: a quarter -> 6.5, half -> 8, three quarters -> 9.5,
-- all of it -> 11. Who braces every lunge and uses all the time gets by with about
-- 2.5 a second less, so 8.5 there. Most people press a key 5 to 7 times a second, fast ones 8
-- and the very fastest 10 to 12.
local function needRate(tr: number): number
	return 4.5 * tr ^ (if tr < 1 then -3.4 else -0.8)
end

-- How many levels above yours an animal is nearly impossible to catch, for a player with
-- `level` in that stat (Alex, 29 Dec): 5 up to level 25, 10 at 50, 15 at 100, 20 at 150,
-- 30 at 300, and one more for every 15 levels after that, without end.
function Difficulty.reach(level: number): number
	return 5
		+ clamp(level - 25, 0, 25) / 5
		+ clamp(level - 50, 0, 100) / 10
		+ math.max(level - 150, 0) / 15
end

-- How one stat compares with the animal's: 1 is an even match, 1 / (1 + AT_REACH) an animal
-- a whole reach above you. It climbs fast at first and slower towards the end, so Hard is hard and
-- the very best can still win at a whole reach (Alex, 30 Dec: "hard catches are too easy and nearly
-- impossible is impossible"). Past Config.OUTMATCHED, where nobody could, there is no chase. Below you it is how many times its level you have.
local AT_REACH = 0.3
local function edge(player: number, animal: number): number
	if animal <= player then
		return math.min(player / math.max(animal, 0.01), 4)
	end
	local part = (animal - player) / Difficulty.reach(player)
	return 1 / (1 + AT_REACH * part ^ 0.7)
end

local function outmatched(player: number, animal: number): boolean
	return animal - player > Config.OUTMATCHED * Difficulty.reach(player)
end

-- One stat well above the animal's makes up for the other being a little
-- under (Alex: "if one stat is high enough and the other is sort of close,
-- it should be factored in"). `weak` is lifted by up to the fourth root of
-- `strong`'s edge (capped at 2x, so at most x1.19), fully while it is within
-- HELP_FULL of the animal's and fading out to nothing at HELP_NONE, an animal
-- a whole reach above you: it can't cover for a gap that big. Nothing changes when both are above or both below.
local HELP_FULL = 0.95
local HELP_NONE = 1 / (1 + AT_REACH)
local function compensate(weak: number, strong: number): number
	if weak >= 1 or strong <= 1 then
		return weak
	end
	local close = clamp((weak - HELP_NONE) / (HELP_FULL - HELP_NONE), 0, 1)
	local lifted = weak * math.min(strong, 2) ^ (0.25 * close)
	return math.min(lifted, 1)
end

function Difficulty.compute(playerSpeed: number, playerStrength: number, animalSpeed: number, animalStrength: number): Chase
	local tooFast, tooStrong = outmatched(playerSpeed, animalSpeed), outmatched(playerStrength, animalStrength)
	local rawS, rawT = edge(playerSpeed, animalSpeed), edge(playerStrength, animalStrength)
	-- What the chase plays with: the strong stat helps the weak one.
	local sr = compensate(rawS, rawT)
	local tr = compensate(rawT, rawS)
	local slowS, slowT = sr < 1, tr < 1

	-- Lunges (speed). Even match: one every 2.1 s, 0.85 s to brace, a missed
	-- brace costs 0.1 of the rope. A faster animal lunges more often, gives
	-- you less time and rips out more: a whole reach above you one every 1.1 s,
	-- 0.32 s to brace, 0.4 of the rope and 5.5 s in all. Seeing which of two sides it is and
	-- pressing that key takes people 0.35 to 0.45 s, and the fastest about 0.25.
	local lungeEvery = clamp(2.1 * sr ^ (if slowS then 2.5 else 0.5), 0.9, 3.4)
	local braceWindow = clamp(0.85 * sr ^ (if slowS then 3.7 else 0.6), 0.2, 1.4)
	local slip = clamp(0.1 / sr ^ (if slowS then 5.4 else 0.5), 0.04, 0.6)
	local bracedSlip = 0.012
	local timeLimit = clamp(10 * sr ^ (if slowS then 2.3 else 0.4), 4, 14)

	-- Pull (strength): what's left of the needed rate after the start gap
	-- and the braced lunges are paid for over TUG_TARGET seconds.
	local rate = needRate(tr)
	local lungeCost = bracedSlip / lungeEvery
	local pull = math.max(0.015, HEAVE * rate - (TUG_START / TUG_TARGET) - lungeCost)

	-- 0..1 difficulty score from both stats (log scale, even match = 0.5). While one stat
	-- is under the animal's, spare in the other doesn't lower it: the sign says "Nearly
	-- impossible" where an average player wins about one in twenty and a fast one still most of the
	-- time: 0.85 of your reach above you in one, 0.6 in both. "Hard" starts where an average player
	-- first loses some. The bigger of two gaps counts most, as it does for the chances of winning.
	local bySpeed = -0.35 * (math.log(sr) / math.log(2)) * (if slowS then 2.5 else 0.6)
	local byStrength = -0.35 * (math.log(tr) / math.log(2)) * (if slowT then 2.5 else 0.5)
	local s = 0.5 + (if slowS or slowT then (math.max(bySpeed, 0) ^ 3 + math.max(byStrength, 0) ^ 3) ^ (1 / 3) else bySpeed + byStrength)
	s = clamp(s, 0, 1)
	local label = if s < 0.3 then "Easy" elseif s < 0.66 then "Fair" elseif s < 0.8 then "Hard" else "Brutal"

	return {
		tooFast = tooFast,
		tooStrong = tooStrong,
		speedEdge = sr,
		strengthEdge = tr,
		tugStart = TUG_START,
		pull = pull,
		heave = HEAVE,
		maxPressRate = MAX_RATE,
		timeLimit = timeLimit,
		firstLunge = 1.2,
		lungeEvery = lungeEvery,
		braceWindow = braceWindow,
		slip = slip,
		bracedSlip = bracedSlip,
		needRate = rate,
		possible = not tooFast and not tooStrong,
		label = label,
		score = s,
	}
end

-- Studs from the animal's body (ChaseReach) at which
-- walking up to it starts the chase. Animals near or above you: the full
-- TRIGGER_DISTANCE. The more you outclass it (your weaker stat over its),
-- the closer you have to get, down to TRIGGER_DISTANCE_MIN.
function Difficulty.triggerDistance(playerSpeed: number, playerStrength: number, animalSpeed: number, animalStrength: number): number
	local least = math.min(playerSpeed / math.max(animalSpeed, 0.01), playerStrength / math.max(animalStrength, 0.01))
	local from, full = Config.TRIGGER_OUTLEVEL_FROM, Config.TRIGGER_OUTLEVEL_FULL
	if least <= from then
		return Config.TRIGGER_DISTANCE
	end
	local k = clamp(math.log(least / from) / math.log(full / from), 0, 1)
	return Config.TRIGGER_DISTANCE + (Config.TRIGGER_DISTANCE_MIN - Config.TRIGGER_DISTANCE) * k
end

-- What to tell a player who can't chase it yet.
function Difficulty.outmatchedText(chase: Chase, name: string): string
	local what = if chase.tooFast and chase.tooStrong then "fast and strong" elseif chase.tooFast then "fast" else "strong"
	return "That " .. name .. " is far too " .. what .. " for you. Raise your stats (or rebirth) and come back!"
end

-- The knot after `elapsed` seconds of tug with `presses` counted presses,
-- `slipped` unbraced lunges and `braced` braced ones. Client and server both
-- use this, so they agree to the last decimal.
function Difficulty.tugX(chase: Chase, elapsed: number, presses: number, slipped: number, braced: number): number
	return chase.tugStart + chase.pull * elapsed - chase.heave * presses + chase.slip * slipped + chase.bracedSlip * braced
end

-- Lunges that have started by `elapsed` seconds into the tug.
function Difficulty.lungesBy(chase: Chase, elapsed: number): number
	if elapsed < chase.firstLunge then
		return 0
	end
	return math.floor((elapsed - chase.firstLunge) / chase.lungeEvery) + 1
end

-- The tug's time limit after `braced` braced lunges: each one adds a little.
function Difficulty.timeLimitFor(chase: Chase, braced: number): number
	return chase.timeLimit + math.min(braced * Config.BRACE_BONUS, Config.BRACE_BONUS_MAX)
end

-- Server check of a finished tug: do the reported numbers add up to a catch?
function Difficulty.isCatch(chase: Chase, elapsed: number, presses: number, slipped: number, braced: number): boolean
	if elapsed < 0 or elapsed > Difficulty.timeLimitFor(chase, braced) + 0.3 then
		return false
	end
	-- Presses faster than the counted rate aren't counted by the client either.
	if presses > elapsed * chase.maxPressRate + 2 then
		return false
	end
	-- Every lunge that started (bar one still open) was braced or slipped.
	local lunges = Difficulty.lungesBy(chase, elapsed)
	local resolved = slipped + braced
	if resolved > lunges or resolved < lunges - 1 then
		return false
	end
	return Difficulty.tugX(chase, elapsed, presses, slipped, braced) <= 0.03
end

return Difficulty
