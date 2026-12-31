--!strict
-- What makes each mechanical bull its own: its moves, and its temper (docs/TRAINING.md).
--
-- A move is a trick of the bull's that comes as a combo, a few bucks in quick succession. Its name
-- and a snort come first. The same move always has the same pattern, or its mirror image, so
-- that a player gets to know it.
--
--   BullStyles.MOVES[id]   says: shown as it comes. ways: the way of each buck, as the player sees
--                          them. beats: when each lands, in beats after the first. mirror: may also
--                          come with left and right swapped
--   BullStyles.LIST[tier]  the temper of each bull

local BullStyles = {}

local L, R, U, D = 1, 2, 3, 4 -- as BullRide numbers them: the way the bull goes. The button is the opposite

export type Move = { says: string, ways: { number }, beats: { number }, mirror: boolean }
-- Longer combos wait for later bulls (owner's request: five is too hard without practice). The most
-- bucks a combo may have, up to and with each tier:
BullStyles.LONGEST = { { tier = 3, bucks = 2 }, { tier = 7, bucks = 3 }, { tier = 26, bucks = 4 }, { tier = 36, bucks = 5 } }

BullStyles.MOVES = {
	kick = { says = "DOUBLE KICK!", ways = { D, D }, beats = { 0, 1.25 }, mirror = false },
	sway = { says = "SWAY!", ways = { L, R }, beats = { 0, 1.1 }, mirror = true },
	buck = { says = "BIG BUCK!", ways = { U, D, U }, beats = { 0, 1, 2 }, mirror = false },
	stop = { says = "SUDDEN STOP!", ways = { L, R, D }, beats = { 0, 1, 2.75 }, mirror = true },
	shake = { says = "SHAKE!", ways = { L, R, L, R }, beats = { 0, 1, 2, 3 }, mirror = true },
	spin = { says = "SPIN!", ways = { R, U, D, L }, beats = { 0, 1, 2, 3 }, mirror = true }, -- the discs run from one side to the other
	stampede = { says = "STAMPEDE!", ways = { L, U, R, U }, beats = { 0, 1, 2.6, 3.6 }, mirror = true },
	twister = { says = "TWISTER!", ways = { R, U, D, L, D }, beats = { 0, 1, 2, 3, 4 }, mirror = true }, -- a spin that turns back
} :: { [string]: Move }

-- says: on the card before a ride. moves: which it does, any as often as another.
-- plan: how many in each of the five steps, 0 to 2. Two leave no room for single bucks.
-- rhythm of the single bucks: "steady", "jumpy" (no telling), "lurch" (long, short, long, short)
-- or "rush" (each step gets quicker as it goes).
-- gap: how far apart its bucks are, against others of its tier. beat: the same for the bucks of a move.
export type Style = { says: string, moves: { string }, plan: { number }, rhythm: "steady" | "jumpy" | "lurch" | "rush", gap: number, beat: number }
local function bull(says: string, moves: { string }, plan: { number }, rhythm: any, gap: number?, beat: number?): Style
	return { says = says, moves = moves, plan = plan, rhythm = rhythm, gap = gap or 1, beat = beat or 1 }
end
BullStyles.LIST = {
	bull("Gentle, with a kick at the end", { "kick" }, { 0, 0, 1, 0, 1 }, "steady", 1, 1.1),
	bull("Lazy: sways like hay in the wind", { "sway" }, { 0, 1, 0, 1, 0 }, "steady", 1.05, 1.1),
	bull("Creaks, sways and kicks without warning", { "kick", "sway" }, { 0, 0, 1, 1, 1 }, "jumpy", 1, 1.1),
	bull("Chugs along, then picks up speed", { "buck" }, { 0, 1, 0, 1, 1 }, "rush", 1, 1.1),
	bull("Stops for grass when you least expect it", { "stop" }, { 0, 1, 0, 1, 1 }, "steady", 1, 1.1),
	bull("Heavy: sways, then bucks big", { "sway", "buck" }, { 0, 1, 1, 0, 1 }, "lurch", 1.06, 1.05),
	bull("Bucks big and stops short", { "buck", "stop" }, { 0, 1, 1, 1, 1 }, "lurch"),
	bull("Round and round it goes", { "spin" }, { 0, 1, 0, 1, 1 }, "steady", 1, 1.1),
	bull("Knows every trick of the rodeo", { "kick", "buck", "stop", "shake", "spin" }, { 1, 1, 1, 1, 1 }, "steady"),
	bull("Prickly: shakes and kicks", { "shake", "kick" }, { 0, 1, 1, 1, 1 }, "jumpy"),
	bull("Slow and heavy, with a hard kick", { "stampede", "kick" }, { 0, 1, 1, 1, 2 }, "steady", 1.08),
	bull("Slides, spins and stops dead", { "spin", "stop" }, { 0, 1, 1, 1, 1 }, "lurch"),
	bull("Fakes you out, every time", { "stop" }, { 1, 1, 1, 1, 1 }, "jumpy"),
	bull("Rattles your bones", { "shake" }, { 1, 1, 1, 1, 2 }, "steady", 1, 0.95),
	bull("Simmers, then erupts", { "buck", "stampede" }, { 0, 0, 0, 2, 2 }, "rush"),
	bull("Whirls, rears and charges", { "spin", "buck", "stampede" }, { 0, 1, 1, 1, 2 }, "steady"),
	bull("Lightning strikes twice", { "kick" }, { 1, 1, 2, 1, 2 }, "lurch"),
	bull("Spins and drifts like a galaxy", { "spin", "stampede" }, { 1, 1, 1, 1, 1 }, "steady"),
	-- World 2
	bull("A runaway, faster and faster", { "stampede" }, { 1, 1, 1, 1, 2 }, "rush"),
	bull("Drills down, then kicks back", { "spin", "kick" }, { 1, 1, 1, 1, 2 }, "steady"),
	bull("Grinds, shakes and bucks", { "shake", "buck" }, { 0, 1, 1, 1, 2 }, "lurch"),
	bull("Rages, rests, rages again", { "stampede", "buck" }, { 2, 0, 2, 0, 2 }, "steady"),
	bull("Ancient and slow, with a sudden jerk", { "stop", "buck" }, { 0, 1, 1, 2, 1 }, "lurch", 1.08),
	bull("Charges, then kicks", { "stampede", "kick" }, { 1, 1, 1, 2, 2 }, "steady"),
	bull("Stomp, stomp, stomp", { "kick" }, { 2, 1, 2, 1, 2 }, "steady", 0.95),
	bull("Flutters in circles", { "spin" }, { 1, 1, 2, 1, 2 }, "lurch"),
	bull("Never the same ride twice", { "kick", "sway", "buck", "stop", "shake", "spin", "stampede", "twister" }, { 1, 1, 1, 1, 1 }, "jumpy"),
	bull("Waits, then stings", { "stop", "kick" }, { 1, 1, 1, 1, 2 }, "jumpy"),
	bull("Enormous bucks, one after another", { "buck" }, { 1, 1, 2, 1, 2 }, "steady", 1.08),
	bull("Sways, shimmers and swirls", { "spin", "shake" }, { 1, 1, 1, 1, 2 }, "steady"),
	bull("Wakes up slowly. Then, watch out", { "kick", "buck" }, { 0, 0, 1, 2, 2 }, "rush", 1.05),
	bull("Shakes its prey and runs it down", { "stampede", "shake" }, { 1, 2, 1, 2, 1 }, "steady"),
	bull("Rises in a storm of fire", { "spin", "twister" }, { 0, 1, 1, 2, 2 }, "rush"),
	bull("Crushes, twists and kicks", { "buck", "twister", "kick" }, { 2, 1, 1, 1, 2 }, "lurch"),
	bull("Swoops round, then stops in the air", { "stop", "spin" }, { 1, 2, 1, 1, 2 }, "steady"),
	bull("Everything at once", { "kick", "sway", "buck", "stop", "shake", "spin", "stampede", "twister" }, { 1, 1, 2, 2, 2 }, "rush"),
} :: { Style }

return BullStyles
