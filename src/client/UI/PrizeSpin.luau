--!strict
-- How the prize wheel turns (UI/PrizeWheel.luau). Only sums, so tests/prize_wheel can run it.
--   local spin = PrizeSpin.plan(pace)
--   spin.start, spin.total          where it begins, and how long it takes
--   spin.at(seconds) -> left, part  posters still to go until the chosen one is in front (0 at the
--                                   end), and "spin", "hang" or "tip"
--   PrizeSpin.pace("Huge", "Gold")  the slower of the two
--
-- It slows down until it hangs on the peg between two posters, rocks there, and
-- tips on to one of them. It tips on or back equally often, whatever was won, so
-- the way it hangs never gives the answer away.

local PrizeSpin = {}

export type Pace = {
	seconds: number, -- until it hangs
	turns: number,
	hang: number, -- seconds on the peg
}
export type Spin = { start: number, total: number, at: (t: number) -> (number, string) }

PrizeSpin.POSTERS = 8
PrizeSpin.TIP = 0.45 -- seconds to tip off the peg

PrizeSpin.PACES = {
	Big = { seconds = 3.2, turns = 2, hang = 0.6 },
	Huge = { seconds = 4, turns = 2.5, hang = 0.9 },
	Gigantic = { seconds = 5, turns = 3.25, hang = 1.2 },
	Gold = { seconds = 3.4, turns = 2.25, hang = 0.6 },
	Diamond = { seconds = 4.4, turns = 2.75, hang = 1 },
} :: { [string]: Pace }
-- For somebody who collects from one animal after another.
PrizeSpin.QUICK = { seconds = 1.6, turns = 1.25, hang = 0.25 } :: Pace

function PrizeSpin.pace(class: string?, finish: string?): Pace
	local a = if class then PrizeSpin.PACES[class] else nil
	local b = if finish then PrizeSpin.PACES[finish] else nil
	if a and b then
		return if a.seconds >= b.seconds then a else b
	end
	return a or b or PrizeSpin.QUICK
end

function PrizeSpin.plan(pace: Pace): Spin
	local peg = if math.random() < 0.5 then 0.5 else -0.5
	local way = pace.turns * PrizeSpin.POSTERS + math.random()
	return {
		start = peg + way,
		total = pace.seconds + pace.hang + PrizeSpin.TIP,
		at = function(t: number): (number, string)
			if t < pace.seconds then
				return peg + way * (1 - t / pace.seconds) ^ 2, "spin"
			end
			t -= pace.seconds
			if t < pace.hang then
				local u = t / pace.hang
				return peg + 0.09 * u * math.sin(u * math.pi * 4), "hang"
			end
			local v = math.min((t - pace.hang) / PrizeSpin.TIP, 1)
			return peg * (1 - v * v * (3 - 2 * v)), "tip"
		end,
	}
end

return PrizeSpin
