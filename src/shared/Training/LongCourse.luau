--!strict
-- The way the racer runs on their own screen: once round Farmerville, between the village
-- and the farms, past every farm's gate. A race is half of it, and it closes on itself, so
-- on Auto the next race runs straight on over the line. Everyone else sees them go round
-- the oval instead: `s` studs into a race is the same `s` on both
-- (Config/TrainingLayout.trackAt), so their distance, lane and jumps match.
--
-- The village lies on the runner's right, which is the rooster's side. The track itself is
-- only on the racer's screen (client/Training/RaceCourse); nothing is built in the world.
--
-- It crosses each farm's dirt path on a bridge (Bridges).
--
-- To move it, change RADII and run tests/long_race/check.luau: it measures how far the
-- track stays from the houses, the gates and the farms, and where it crosses the paths.

local Bridges = require(script.Parent.Bridges)
local RoosterRace = require(script.Parent.RoosterRace)

local LongCourse = {}

LongCourse.LENGTH = RoosterRace.DISTANCE -- one race
LongCourse.LOOP = 2 * LongCourse.LENGTH -- all the way round

-- Studs from the middle of the market to the middle of the track, every 18 degrees from
-- +Z towards +X. A smooth line runs through them.
local RADII = {
	237.4, 259.1, 316.3, 344.1, 318.6, 291.1, 279.4, 272.3, 262.4, 259.3,
	266.1, 277.8, 289.3, 294.9, 297.0, 300.0, 298.5, 286.2, 262.9, 242.4,
}
local START = math.rad(294) -- a race starts beside the oval, and the next one across the village
-- How high the track lies above the ground, which is flat all the way round: level with it,
-- the two would flicker far off, and the grass would stick through.
LongCourse.HEIGHT = 0.3
-- The top of the track, and of the boards of a bridge, above LongCourse.at: at most this.
LongCourse.SURFACE = 0.075

local COUNT = #RADII
local STEP = 2 * math.pi / COUNT

-- The second derivatives of a cubic spline through RADII that closes on itself.
local bends = table.create(COUNT, 0)
for _ = 1, 40 do
	for i = 1, COUNT do
		local before, after = (i - 2) % COUNT + 1, i % COUNT + 1
		bends[i] = (6 * (RADII[before] - 2 * RADII[i] + RADII[after]) / STEP ^ 2 - bends[before] - bends[after]) / 4
	end
end

local function radius(angle: number): number
	local at = angle / STEP % COUNT
	local i = math.floor(at) % COUNT + 1
	local j = i % COUNT + 1
	local b = at - math.floor(at)
	local a = 1 - b
	return a * RADII[i] + b * RADII[j] + ((a ^ 3 - a) * bends[i] + (b ^ 3 - b) * bends[j]) * STEP ^ 2 / 6
end

-- The way round as points a stud or so apart, evenly. An angle that goes down keeps the
-- market on the right.
local POINTS = math.floor(LongCourse.LOOP + 0.5)
local SPACING = LongCourse.LOOP / POINTS
local points: { Vector3 } = {}
local sAtDegree: { number } = {} -- roughly how far along you are at each degree
do
	local FINE = POINTS * 4
	local function pointAt(i: number): Vector3
		local angle = START - i / FINE * 2 * math.pi
		return Vector3.new(math.sin(angle), 0, math.cos(angle)) * radius(angle)
	end
	local length = 0
	for i = 1, FINE do
		length += (pointAt(i) - pointAt(i - 1)).Magnitude
	end
	-- It must be two races long to the hair. RADII are a few thousandths off that.
	local fit = LongCourse.LOOP / length
	local gone, before = 0, pointAt(0) * fit
	points[1] = before
	for i = 1, FINE do
		local here = pointAt(i) * fit
		local piece = (here - before).Magnitude
		while #points < POINTS and #points * SPACING <= gone + piece do
			table.insert(points, before:Lerp(here, (#points * SPACING - gone) / piece))
		end
		gone += piece
		before = here
		sAtDegree[math.floor(math.deg(START - i / FINE * 2 * math.pi) % 360) + 1] = gone
	end
end

local function heading(i: number): Vector3
	return points[(i + 1) % POINTS + 1] - points[(i - 1) % POINTS + 1]
end

-- The point `s` studs along, looking the way you run, and `offset` studs to the left of the
-- middle line: the same lanes and rooster strip as TrainingLayout.trackAt. Its height is above
-- the ground: whoever puts something there adds the ground's own (about 2 in the farm world).
-- It never tips, not even on the ramp of a bridge: a runner stays upright.
function LongCourse.at(s: number, offset: number?): CFrame
	local along = s / SPACING % POINTS
	local i = math.floor(along) % POINTS
	local part = along - math.floor(along)
	local at = points[i + 1]:Lerp(points[(i + 1) % POINTS + 1], part) + Vector3.new(0, LongCourse.HEIGHT + Bridges.height(s % LongCourse.LOOP), 0)
	local way = heading(i):Lerp(heading((i + 1) % POINTS), part)
	return CFrame.lookAt(at, at + way) * CFrame.new(-(offset or 0), 0, 0)
end

-- The same for something `length` studs long that lies on the track: it tips with the ramps.
function LongCourse.lying(s: number, offset: number, length: number): CFrame
	local back, front = LongCourse.at(s - length / 2, offset).Position, LongCourse.at(s + length / 2, offset).Position
	return CFrame.lookAt((back + front) / 2, front)
end

-- The same for something flat, such as a puddle: the lowest it can lie with no part of it
-- under the track or the boards. A ramp bends, so `lying` would leave some of it under them.
local TRIES = 12
function LongCourse.resting(s: number, offset: number, length: number): CFrame
	local back, front = LongCourse.at(s - length / 2, offset).Position, LongCourse.at(s + length / 2, offset).Position
	local lift = 0
	for i = 1, TRIES - 1 do
		local t = i / TRIES
		lift = math.max(lift, LongCourse.at(s + (t - 0.5) * length, offset).Y - (back.Y + (front.Y - back.Y) * t))
	end
	local up = Vector3.new(0, lift + LongCourse.SURFACE, 0)
	return CFrame.lookAt((back + front) / 2 + up, front + up)
end

-- Where a race of this seed starts: at the line beside the oval, or at the other one.
function LongCourse.startOf(seed: number): number
	return RoosterRace.half(seed) * LongCourse.LENGTH
end

-- Where (x, z) is along the loop, and how many studs to the left of its middle line.
-- Right for anything within 60 studs or so of it; further off, only that it is far.
function LongCourse.nearest(x: number, z: number): (number, number)
	local s = sAtDegree[math.floor(math.deg(math.atan2(x, z)) % 360) + 1]
	local here = Vector3.new(x, 0, z)
	local to = Vector3.zero
	for _ = 1, 5 do
		to = LongCourse.at(s):PointToObjectSpace(here)
		if math.abs(to.X) > 120 then
			break
		end
		s -= to.Z
	end
	return s % LongCourse.LOOP, -to.X
end

return LongCourse
