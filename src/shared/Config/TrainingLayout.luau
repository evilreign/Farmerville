--!strict
-- Where the training grounds are in the farm world: a strength yard east of the
-- market and an oval race track west of it, both in gaps between farm paths.
--
-- WorldLayout reads this so terrain, trees and houses keep clear, so this file
-- must not require WorldLayout.

local TrainingLayout = {}

-- A frame `distance` studs from the market centre at `degrees` (seen from the
-- centre, x = sin, z = cos) that looks at the market (-Z towards the market,
-- +Z away from it).
local function frame(degrees: number, distance: number): CFrame
	local a = math.rad(degrees)
	return CFrame.lookAt(Vector3.new(math.sin(a), 0, math.cos(a)) * distance, Vector3.zero)
end

-- Both training grounds sit close round the market (owner's request), each
-- in a gap between two farm paths: the bull yard just outside the lane on the
-- east side (where the upgrade stall stood), the rooster track on the west
-- side, as close in as its oval fits between the paths.
TrainingLayout.YARD_CFRAME = frame(113, 100)
TrainingLayout.YARD_RADIUS = 24
TrainingLayout.TRACK_CFRAME = frame(294, 176)
TrainingLayout.TRACK_RADIUS = 78 -- circle that holds the whole track

-------------------------------------------------------------------------------
-- Strength yard
-------------------------------------------------------------------------------
TrainingLayout.STRENGTH_ARCH = TrainingLayout.YARD_CFRAME * CFrame.new(0, 0, -21)
TrainingLayout.PULL_DISTANCE = 11 -- from the stump to where the player digs in

export type Pit = { stump: CFrame, stand: CFrame }
-- stump: the middle of the pit. stand: where the player stands, looking at it.
TrainingLayout.PITS = {} :: { Pit }
for i, spot in { Vector3.new(-14.5, 0, 6), Vector3.new(0, 0, 13), Vector3.new(14.5, 0, 6) } do
	local at = TrainingLayout.YARD_CFRAME:PointToWorldSpace(spot)
	local stand = TrainingLayout.YARD_CFRAME:PointToWorldSpace(spot - Vector3.new(0, 0, TrainingLayout.PULL_DISTANCE))
	TrainingLayout.PITS[i] = { stump = CFrame.lookAt(at, stand), stand = CFrame.lookAt(stand, at) }
end

-------------------------------------------------------------------------------
-- Race track: two straights and two half circles. Distances along it are
-- measured on the middle line from the start, which is halfway along the
-- straight nearest the market.
-------------------------------------------------------------------------------
TrainingLayout.STRAIGHT = 70
TrainingLayout.TURN_RADIUS = 26 -- of the middle line
TrainingLayout.LANE_WIDTH = 5
TrainingLayout.TRACK_WIDTH = 19 -- three lanes, and a strip on the inside for the rooster
TrainingLayout.ROOSTER_OFFSET = -7.9 -- from the middle line, negative = inside
TrainingLayout.RAIL_OFFSET = 10.5
TrainingLayout.TRACK_LENGTH = 2 * TrainingLayout.STRAIGHT + 2 * math.pi * TrainingLayout.TURN_RADIUS

local HALF = TrainingLayout.STRAIGHT / 2
local R = TrainingLayout.TURN_RADIUS
local TURN = math.pi * R

-- The point `s` studs along the track and `offset` studs to the outside of its
-- middle line, looking the way you run.
function TrainingLayout.trackAt(s: number, offset: number?): CFrame
	local o = offset or 0
	local d = s % TrainingLayout.TRACK_LENGTH
	local x, z, dx, dz -- in the track's frame; near side is -Z, runners go towards +X there
	if d < HALF then
		x, z, dx, dz = d, -R - o, 1, 0
	elseif d < HALF + TURN then
		local a = (d - HALF) / R
		x, z = HALF + math.sin(a) * (R + o), -math.cos(a) * (R + o)
		dx, dz = math.cos(a), math.sin(a)
	elseif d < HALF * 3 + TURN then
		x, z, dx, dz = HALF - (d - HALF - TURN), R + o, -1, 0
	elseif d < HALF * 3 + TURN * 2 then
		local a = (d - HALF * 3 - TURN) / R
		x, z = -HALF - math.sin(a) * (R + o), math.cos(a) * (R + o)
		dx, dz = -math.cos(a), -math.sin(a)
	else
		x, z, dx, dz = d - TrainingLayout.TRACK_LENGTH, -R - o, 1, 0
	end
	local at = Vector3.new(x, 0, z)
	return TrainingLayout.TRACK_CFRAME * CFrame.lookAt(at, at + Vector3.new(dx, 0, dz))
end

-- Lane 1 is the inside one. Fractions are part way between lanes.
function TrainingLayout.laneOffset(lane: number): number
	return (lane - 2) * TrainingLayout.LANE_WIDTH + 1
end

-- Where a racer signs up: on the grass outside the start, on the market's side.
TrainingLayout.RACE_SIGN_UP = TrainingLayout.TRACK_CFRAME * CFrame.new(-13, 0, -R - 17)
TrainingLayout.COOP = TrainingLayout.TRACK_CFRAME * CFrame.new(-22, 0, -R - 18)

-- The middle line as a closed polyline, so the terrain paints it like a path.
TrainingLayout.TRACK_POINTS = {} :: { Vector2 }
for i = 0, 96 do
	local p = TrainingLayout.trackAt(i / 96 * TrainingLayout.TRACK_LENGTH).Position
	table.insert(TrainingLayout.TRACK_POINTS, Vector2.new(p.X, p.Z))
end

return TrainingLayout
