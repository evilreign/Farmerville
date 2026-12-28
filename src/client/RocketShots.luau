--!strict
-- Where the passenger's camera is during the launch of the rocket (RocketShow.luau). Everything is
-- counted from the middle of the rocket's court, on the floor: X to the right as you face the rocket,
-- Y up, Z towards you.
--   RocketShots.at(t, base) -> (eye, aim, fov)   t: on the clock of RocketTimes; base: how high the
--                                                rocket's feet are now
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Times = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("RocketTimes"))

local RocketShots = {}

local V = Vector3.new
local HIGHEST = 98 -- under the first veil of the shaft

type Shot = { from: number, eye: { Vector3 }, aim: { Vector3 }, fov: number, rides: boolean? }
-- Each goes slowly from the first point to the second, and cuts to the next one.
local SHOTS: { Shot } = {
	-- Up the stair, into the hatch
	{ from = 0, eye = { V(5, 16.5, 28), V(2.5, 15.5, 23.5) }, aim = { V(0, 14, 2), V(0, 14, 2) }, fov = 60 },
	-- The engine, between the stair and an arm of the court
	{ from = 4.3, eye = { V(-22, 5, 9.5), V(-25, 6, 11) }, aim = { V(0, 7, 0), V(0, 11, 0) }, fov = 62 },
	-- Over the sign, up along the rocket to the doors in the roof
	{ from = 7.4, eye = { V(-10, 13.5, 26), V(-9, 13.5, 25) }, aim = { V(0, 52, 0), V(0, 68, 0) }, fov = 70 },
	-- It leaves...
	{ from = Times.LIFTOFF - 0.4, eye = { V(-22, 4.5, 9.5), V(-23, 4.5, 10) }, aim = { V(0, 11, 0), V(0, 14, 0) }, fov = 75, rides = true },
	-- ...and we go after it
	{ from = 14, eye = { V(-2, -25, -8.5), V(-1.5, -22, -7) }, aim = { V(0, 12, 0), V(0, 12, 0) }, fov = 70, rides = true },
}

function RocketShots.at(t: number, base: number): (Vector3, Vector3, number)
	local i = 1
	while SHOTS[i + 1] and t >= SHOTS[i + 1].from do
		i += 1
	end
	local shot = SHOTS[i]
	local till = if SHOTS[i + 1] then SHOTS[i + 1].from else Times.GONE
	local x = math.clamp((t - shot.from) / (till - shot.from), 0, 1)
	x = x * x * (3 - 2 * x)
	local eye, aim = shot.eye[1]:Lerp(shot.eye[2], x), shot.aim[1]:Lerp(shot.aim[2], x)
	if shot.rides then
		aim += V(0, base, 0)
		if eye.Y < 0 then
			eye = V(eye.X, math.clamp(base + eye.Y, 4, HIGHEST), eye.Z)
		end
	end
	return eye, aim, shot.fov
end

return RocketShots
