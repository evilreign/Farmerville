--!strict
-- The bridges on which a racer crosses the village's seven dirt paths (LongCourse), so that
-- the paths stay open underneath. Like the rest of the course they are only on the racer's
-- screen (client/Training/RaceCourse).
--
-- assets/blender/race_bridges.py bakes one model for each, bent to the course where it
-- stands, and reads the numbers here. Change one, or the way of the course, and the models
-- have to be made and imported again (when only a path has moved: with --bend).
--
-- What a bridge is made of and what stands and hangs on it go by the tier, and so do the
-- obstacles that are only met on bridges: assets/blender/race_bridge_looks.py.

local Bridges = {}

Bridges.TOP = 6.2 -- studs the track rises: a player walks upright underneath
Bridges.FLAT = 9 -- studs of level track on each side of the middle...
Bridges.REACH = 40 -- ...and where the ramp is back on the ground

-- Of what swings across (RaceGame): its hook above the boards, and the rope down to the weight.
Bridges.HOOK = 13
Bridges.ROPE = 9.4

-- `s`: how far round the course its middle is. `x`, `z`: from there to the middle of the
-- model's box, in the frame of LongCourse.at(s); the script prints them.
-- `slant`: how many studs further on the path is for each stud to the runner's right.
export type Bridge = { s: number, model: string, x: number, z: number, slant: number }
Bridges.LIST = {
	{ s = 81.6, model = "W1_Race_Bridge_1", x = 0.86, z = 0.08, slant = 0.474 },
	{ s = 348.6, model = "W1_Race_Bridge_2", x = 0.86, z = -0.03, slant = 0.148 },
	{ s = 595.0, model = "W1_Race_Bridge_3", x = 0.48, z = 0.10, slant = 0.208 },
	{ s = 806.6, model = "W1_Race_Bridge_4", x = 0.91, z = -0.13, slant = -0.268 },
	{ s = 1084.9, model = "W1_Race_Bridge_5", x = 0.20, z = -0.12, slant = -0.548 },
	{ s = 1363.6, model = "W1_Race_Bridge_6", x = 1.04, z = 0.44, slant = 0.147 },
	{ s = 1638.3, model = "W1_Race_Bridge_7", x = 0.47, z = -0.18, slant = -0.330 },
} :: { Bridge }

-- The first bridge that ends after `s`, if it starts before `to`.
function Bridges.between(s: number, to: number): Bridge?
	for _, bridge in Bridges.LIST do
		if bridge.s + Bridges.REACH > s then
			return if bridge.s - Bridges.REACH < to then bridge else nil
		end
	end
	return nil
end

-- The first bridge whose middle is after `s`, or nil if that is on the next time round.
function Bridges.after(s: number): Bridge?
	for _, bridge in Bridges.LIST do
		if bridge.s > s then
			return bridge
		end
	end
	return nil
end

-- The top of one of a bridge's four corner piers: how far round the course it is, how many
-- studs left of the middle and how high above the ground. `side` is 1 on the runner's left
-- and -1 on their right, `far` is 1 beyond the path and -1 before it. As in race_bridges.py.
local PIER_SIDE, PIER_AHEAD = 12, 9.35
local BOARDS = 0.36 -- the boards on level ground, and the pier above them
local PIER = 1.38
function Bridges.pier(bridge: Bridge, side: number, far: number): (number, number, number)
	local s = bridge.s + far * PIER_AHEAD - side * PIER_SIDE * bridge.slant
	local up = (BOARDS + Bridges.TOP + PIER) * (BOARDS + Bridges.height(s)) / (BOARDS + Bridges.TOP)
	return s, side * PIER_SIDE, up
end

-- How far the track is raised `s` studs round the course (0 to its length).
function Bridges.height(s: number): number
	local bridge = Bridges.between(s, s)
	if not bridge then
		return 0
	end
	local t = math.clamp((Bridges.REACH - math.abs(s - bridge.s)) / (Bridges.REACH - Bridges.FLAT), 0, 1)
	return Bridges.TOP * t * t * (3 - 2 * t)
end

return Bridges
