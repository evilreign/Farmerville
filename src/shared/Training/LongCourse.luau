--!strict
-- The shape of the course the racer sees. It is as long as the whole race, with three
-- gentle bends instead of the oval's tight ones, and it exists only on their own screen
-- (client/Training/RaceCourse), far from everything else. Everyone else sees them go
-- round the oval in the farm world: `s` studs into a race is the same `s` on both
-- (Config/TrainingLayout.trackAt), so their distance, lane and jumps match.
--
-- It repeats: past the finish comes the same course again, moved along by SHIFT and facing
-- the same way. Auto runs straight on over the line, and the client then moves everything
-- back by SHIFT, so it never gets further away.

local RoosterRace = require(script.Parent.RoosterRace)

local LongCourse = {}

LongCourse.LENGTH = RoosterRace.DISTANCE

-- Past the farm and World 1 in z, and running away from both, so that neither is in view.
local START = CFrame.new(0, 0, -7000)
-- Studs along the middle line, and degrees it turns left in them. They add up to no turn at all.
-- The last piece, straight, is whatever is left of LENGTH.
local BENDS = { { 170, 0 }, { 110, 35 }, { 130, 0 }, { 170, -60 }, { 110, 0 }, { 80, 25 } }

type Piece = { from: number, at: CFrame, curve: number } -- curve: radians to the left per stud

-- `d` studs on from `at`, along a curve.
local function along(at: CFrame, curve: number, d: number): CFrame
	if curve == 0 then
		return at * CFrame.new(0, 0, -d)
	end
	local a = curve * d
	return at * CFrame.new((math.cos(a) - 1) / curve, 0, -math.sin(a) / curve) * CFrame.Angles(0, a, 0)
end

local pieces: { Piece } = {}
do
	local s, at = 0, START
	for _, bend in BENDS do
		local curve = math.rad(bend[2]) / bend[1]
		table.insert(pieces, { from = s, at = at, curve = curve })
		at = along(at, curve, bend[1])
		s += bend[1]
	end
	-- Rounding must not leave it facing a hair to the side: every lap would add to it.
	table.insert(pieces, { from = s, at = CFrame.new(at.Position), curve = 0 })
end
local last = pieces[#pieces]
LongCourse.SHIFT = along(last.at, 0, LongCourse.LENGTH - last.from).Position - START.Position

-- The point `s` studs along, looking the way you run, and `offset` studs to the left of the
-- middle line: the same lanes and rooster strip as TrainingLayout.trackAt.
function LongCourse.at(s: number, offset: number?): CFrame
	local rounds = math.floor(s / LongCourse.LENGTH)
	local d = s - rounds * LongCourse.LENGTH
	local piece = pieces[1]
	for i = #pieces, 1, -1 do
		if d >= pieces[i].from then
			piece = pieces[i]
			break
		end
	end
	return along(piece.at, piece.curve, d - piece.from) * CFrame.new(-(offset or 0), 0, 0) + LongCourse.SHIFT * rounds
end

return LongCourse
