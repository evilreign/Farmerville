--!strict
-- The bridges on which a racer crosses the village's six dirt paths (LongCourse), so that
-- the paths stay open underneath. Like the rest of the course they are only on the racer's
-- screen (client/Training/RaceCourse).
--
-- assets/blender/race_bridges.py bakes one model for each, bent to the course where it
-- stands, and reads the numbers here. Change one, or the way of the course, and the models
-- have to be made and imported again.

local Bridges = {}

Bridges.TOP = 6.2 -- studs the track rises: a player walks upright underneath
Bridges.FLAT = 9 -- studs of level track on each side of the middle...
Bridges.REACH = 40 -- ...and where the ramp is back on the ground

-- `s`: how far round the course its middle is. `x`, `z`: from there to the middle of the
-- model's box, in the frame of LongCourse.at(s); the script prints them.
export type Bridge = { s: number, model: string, x: number, z: number }
Bridges.LIST = {
	{ s = 160.0, model = "W1_Race_Bridge_1", x = 0.67, z = 0.09 },
	{ s = 476.4, model = "W1_Race_Bridge_2", x = 0.71, z = 0.09 },
	{ s = 743.0, model = "W1_Race_Bridge_3", x = 0.35, z = -0.12 },
	{ s = 1051.4, model = "W1_Race_Bridge_4", x = 0.09, z = -0.09 },
	{ s = 1365.7, model = "W1_Race_Bridge_5", x = 1.01, z = 0.44 },
	{ s = 1656.6, model = "W1_Race_Bridge_6", x = 0.58, z = -0.15 },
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
