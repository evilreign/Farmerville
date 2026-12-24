--!strict
-- Turns the player's stats and the animal's stats into the numbers of one
-- chase. Pure functions, used by the client to run it and by the server to
-- check the result.
--
-- The chase ends in a tug-of-war on the lasso rope. A knot on the rope sits
-- at x: 0 means the animal is reeled in (caught), 1 means it pulled loose.
--   * Strength (yours against the animal's) sets how hard it pulls (the knot
--     creeps toward 1 every second) and how far each Space press hauls it
--     back. Above your strength you have to mash faster than anyone can.
--   * Speed (yours against the animal's) sets its lunges: how often it bolts
--     to one side, how long you have to brace (press that side's key), and
--     how much rope it rips out when you don't. It also sets the time limit.
--
-- The knot only ever moves by these sums, so the server can replay it from
-- the counts the client reports (Difficulty.tugX).
--
-- Only the ratios matter, so stats have no maximum. An animal more than
-- 1 / Config.OUTMATCHED_RATIO times your Speed or Strength can't be chased at
-- all (`possible` is false).

local Config = require(script.Parent.Config)

local Difficulty = {}

export type Chase = {
	speedRatio: number, -- player speed / animal speed (clamped)
	strengthRatio: number, -- player strength / animal strength (clamped)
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
-- about TUG_TARGET seconds. An even match: 5 a second. The weak side is steep
-- on purpose (Alex: above your stats it should be almost impossible): 0.9 ->
-- 6.6, 0.8 -> 9.1, 0.7 -> 13.1 (barely), 0.6 -> 19.8 (out of reach).
local function needRate(tr: number): number
	return 5 * tr ^ (if tr < 1 then -2.7 else -0.8)
end

function Difficulty.compute(playerSpeed: number, playerStrength: number, animalSpeed: number, animalStrength: number): Chase
	local rawSr = playerSpeed / math.max(animalSpeed, 0.01)
	local rawTr = playerStrength / math.max(animalStrength, 0.01)
	local possible = rawSr >= Config.OUTMATCHED_RATIO - 1e-6 and rawTr >= Config.OUTMATCHED_RATIO - 1e-6
	local sr = clamp(rawSr, Config.OUTMATCHED_RATIO, 4)
	local tr = clamp(rawTr, Config.OUTMATCHED_RATIO, 4)
	local slowS, slowT = sr < 1, tr < 1

	-- Lunges (speed). Even match: one every 1.9 s, 0.75 s to brace, a missed
	-- brace costs 0.12 of the rope. A faster animal lunges more often, gives
	-- you far less time and rips out more.
	local lungeEvery = clamp(1.9 * sr ^ (if slowS then 1.3 else 0.5), 0.9, 3.2)
	local braceWindow = clamp(0.75 * sr ^ (if slowS then 2.5 else 0.6), 0.28, 1.3)
	local slip = clamp(0.12 / sr ^ (if slowS then 1.5 else 0.5), 0.05, 0.3)
	local bracedSlip = 0.015
	local timeLimit = clamp(9 * sr ^ (if slowS then 1.2 else 0.4), 5, 13)

	-- Pull (strength): what's left of the needed rate after the start gap
	-- and the braced lunges are paid for over TUG_TARGET seconds.
	local rate = needRate(tr)
	local lungeCost = bracedSlip / lungeEvery
	local pull = math.max(0.015, HEAVE * rate - (TUG_START / TUG_TARGET) - lungeCost)

	-- 0..1 difficulty score from both ratios (log scale, even match = 0.5).
	local s = 0.5
		- 0.35 * (math.log(sr) / math.log(2)) * (if slowS then 2.2 else 0.6)
		- 0.35 * (math.log(tr) / math.log(2)) * (if slowT then 2.2 else 0.5)
	s = clamp(s, 0, 1)
	local label = if s < 0.3 then "Easy" elseif s < 0.55 then "Fair" elseif s < 0.8 then "Hard" else "Brutal"

	return {
		speedRatio = sr,
		strengthRatio = tr,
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

-- Server check of a finished tug: do the reported numbers add up to a catch?
function Difficulty.isCatch(chase: Chase, elapsed: number, presses: number, slipped: number, braced: number): boolean
	if elapsed < 0 or elapsed > chase.timeLimit + 0.3 then
		return false
	end
	-- Presses faster than the counted rate aren't counted by the client either.
	if presses > elapsed * chase.maxPressRate + 2 then
		return false
	end
	-- Every lunge that started (bar one still open) was braced or slipped.
	local lunges = Difficulty.lungesBy(chase, elapsed)
	local resolved = slipped + braced
	if resolved > lunges or resolved < lunges - 2 then
		return false
	end
	return Difficulty.tugX(chase, elapsed, presses, slipped, braced) <= 0.03
end

return Difficulty
