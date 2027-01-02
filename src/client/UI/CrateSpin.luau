--!strict
-- When and where everything is while a crate opens (client/CrateShow.luau). Only sums, so
-- tests/crate_show can run it.
--   CrateSpin.order(ids, chosen, rng) -> { string }   every item once, the chosen one first
--   CrateSpin.slot(offset, slots, out) -> x, y, front  where an item is on the wheel: offset 0 is
--                                     the top, out goes from 0 (all in the crate) to 1
--   CrateSpin.sunk(seconds) -> number   studs the crate is in the ground
--   CrateSpin.distance(aspect, fov, wide?, tall?) -> number   from the camera to a crate to see it
--                                     all. wide, tall: how far others stand to each side and up or down
--
-- The wheel turns above the open crate and dips into it, so what comes up is always another
-- item: they go round in one order, each once, until they start again. How it slows down is the
-- prize wheel's (PrizeSpin): it hangs between two items and tips onto one, the same way
-- whatever was won.

local CrateSpin = {}

-- Seconds from the start. LAND, AGAIN and OPEN are the markers of the clip Crate_Drop
-- (assets/animation/decor_rig.py).
CrateSpin.LAND = 0.55
CrateSpin.AGAIN = 1.02 -- after its bounce
CrateSpin.OPEN = 2.15
CrateSpin.WHEEL = 2.2 -- the items come out
CrateSpin.RISE = 0.7 -- and take this long
CrateSpin.PACE = { seconds = 3.7, turns = 2.9, hang = 0.75 }
CrateSpin.REVEAL = 0.5 -- from the wheel to its place in the middle
CrateSpin.HOLD = 3.4
CrateSpin.LEAVE = 0.45 -- the item flies to whoever opened it
CrateSpin.SINK = 1.4 -- meanwhile the crate goes into the ground
CrateSpin.FADE = 0.2 -- at the end of that
CrateSpin.DEPTH = 8 -- studs, until the lid that stands open is under it too

CrateSpin.SLOTS = 8
CrateSpin.RADIUS = 3.1
CrateSpin.MIDDLE = 5.1 -- height of the wheel's middle
CrateSpin.INSIDE = 2 -- height at which everything is in the crate
CrateSpin.MOUTH = 3.3 -- height of the crate's edge
CrateSpin.DARK = 1.9 -- the light inside hides what is lower (client/CrateInside.luau)
CrateSpin.DIP = 0.9 -- in the crate things sink this much deeper than the wheel goes, to be under that
CrateSpin.ITEM = 1.9 -- studs, the longest side of an item
CrateSpin.FRONT = 1.45 -- how much bigger the one at the top is
CrateSpin.WON = 4.4 -- studs
CrateSpin.WON_AT = 6.7 -- height of its middle

-- What the camera takes in: heights over the ground and half the width.
CrateSpin.TOP, CrateSpin.BOTTOM, CrateSpin.SIDE = 10.2, -2.2, 4.6

function CrateSpin.order(ids: { string }, chosen: string, rng: Random): { string }
	local rest = {}
	for _, id in ids do
		if id ~= chosen then
			table.insert(rest, id)
		end
	end
	for i = #rest, 2, -1 do
		local j = rng:NextInteger(1, i)
		rest[i], rest[j] = rest[j], rest[i]
	end
	table.insert(rest, 1, chosen)
	return rest
end

function CrateSpin.slot(offset: number, slots: number, out: number): (number, number, number)
	local angle = offset / slots * math.pi * 2
	local radius = CrateSpin.RADIUS * out
	local middle = CrateSpin.INSIDE + (CrateSpin.MIDDLE - CrateSpin.INSIDE) * out
	local y = middle + math.cos(angle) * radius
	y -= math.max(CrateSpin.MOUTH - y, 0) * CrateSpin.DIP
	return math.sin(angle) * radius, y, math.clamp(1 - math.abs(offset), 0, 1) * out
end

-- How far the crate is in the ground, this long after it began to sink: slowly at first.
function CrateSpin.sunk(seconds: number): number
	return CrateSpin.DEPTH * math.clamp(seconds / CrateSpin.SINK, 0, 1) ^ 2
end

function CrateSpin.distance(aspect: number, fov: number, wide: number?, tall: number?): number
	local slope = math.tan(math.rad(fov) / 2)
	local up = (CrateSpin.TOP - CrateSpin.BOTTOM) / 2 + (tall or 0)
	return math.max(up / slope, (CrateSpin.SIDE + (wide or 0)) / (slope * aspect)) + 0.5
end

return CrateSpin
