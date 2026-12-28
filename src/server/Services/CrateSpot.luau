--!strict
-- Where a crate lands that a player opens: on the ground in front of them, wherever they are.
--   CrateSpot.find(character, taken?) -> CFrame     on the ground, the crate's front (-Z) to the
--                                                  player. taken: where other crates stand now
--
-- Straight ahead if there is room, else as near to that as there is. Where there is none, such as
-- in a corner, it still lands ahead, in front of the wall: nothing bumps into the crate anyway.
-- Where another crate stands, it goes to the nearest free place beside it, so that several make a row.

local CrateSpot = {}

local AHEAD = 7.5 -- studs, player to the middle of the crate
local HALF = 2.2 -- of the crate
local NEAREST = 3.5
local TURNS = { 0, 30, -30, 60, -60, 90, -90, 135, -135, 180 }
local DOWN = 60
local STEP = 7 -- studs the ground may go up or down on the way there

-- Studs between the middles of two crates: first so that their wheels don't touch, then, where
-- there is no room for that, only the crates themselves.
CrateSpot.APART = { 9, 6.5, 4.8 }
local LOOKS = 30 -- places it looks at, for each of those

-- Places round the one straight ahead, the nearest first: x to the side, y further away. A place
-- to the side goes before one behind, where the front crate would hide it.
local AROUND: { Vector2 } = {}
for side = -27, 27, 3 do
	for further = -24, 27, 3 do
		table.insert(AROUND, Vector2.new(side, further))
	end
end
local function cost(place: Vector2): number
	return math.abs(place.X) + 1.6 * math.abs(place.Y) + (if place.X < 0 then 0.1 else 0) + (if place.Y < 0 then 0.2 - 0.6 * place.Y else 0)
end
table.sort(AROUND, function(a, b)
	return cost(a) < cost(b)
end)

-- Studs to the nearest crate, seen from above. One on another floor doesn't count.
local function room(spot: Vector3, taken: { Vector3 }): number
	local nearest = math.huge
	for _, other in taken do
		if math.abs(other.Y - spot.Y) < 12 then
			nearest = math.min(nearest, Vector2.new(other.X - spot.X, other.Z - spot.Z).Magnitude)
		end
	end
	return nearest
end

function CrateSpot.find(character: Model, taken: { Vector3 }?): CFrame
	local root = character:FindFirstChild("HumanoidRootPart") :: BasePart
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { character }
	params.RespectCanCollide = true
	local eye = root.Position
	local look = Vector3.new(root.CFrame.LookVector.X, 0, root.CFrame.LookVector.Z)
	look = if look.Magnitude > 0.01 then look.Unit else -Vector3.zAxis

	local below = workspace:Raycast(eye, Vector3.new(0, -DOWN, 0), params)
	local floor = if below then below.Position.Y else eye.Y - 3
	local start = Vector3.new(eye.X, floor + 3, eye.Z)

	-- How far a crate can go this way, up to `ahead`, and the ground there.
	local function try(way: Vector3, ahead: number): (number, Vector3)
		local wall = workspace:Spherecast(start, 1.5, way * (ahead + HALF), params)
		local far = if wall then math.clamp(wall.Distance + 1.5 - HALF, 0, ahead) else ahead
		local over = start + way * math.max(far, NEAREST)
		local ground = workspace:Raycast(over + Vector3.new(0, 2, 0), Vector3.new(0, -DOWN, 0), params)
		if not ground then
			return 0, Vector3.new(over.X, floor, over.Z)
		elseif math.abs(ground.Position.Y - floor) > STEP then
			return 0, ground.Position
		end
		return far, ground.Position
	end

	local best, spot = -1, eye
	for _, turn in TURNS do
		local far, ground = try(CFrame.Angles(0, math.rad(turn), 0) * look, AHEAD)
		if far > best + 0.5 then
			best, spot = far, ground
		end
		if far >= AHEAD - 0.5 then
			break
		end
	end

	-- Beside the crates that stand there already
	local function beside(others: { Vector3 }): Vector3?
		local ahead = Vector3.new(spot.X - eye.X, 0, spot.Z - eye.Z)
		local further = if ahead.Magnitude > 0.1 then ahead.Unit else look
		local side = Vector3.new(-further.Z, 0, further.X)
		for _, apart in CrateSpot.APART do
			local looked = 0
			for _, place in AROUND do
				local there = ahead + side * place.X + further * place.Y
				if there.Magnitude < NEAREST + 1 or room(spot - ahead + there, others) < apart then
					continue
				end
				looked += 1
				if looked > LOOKS then
					break
				end
				local far, ground = try(there.Unit, there.Magnitude)
				if far >= there.Magnitude - 0.5 and room(ground, others) >= apart - 0.5 then
					return ground
				end
			end
		end
		return nil -- not even room for the crate alone
	end
	if taken and room(spot, taken) < CrateSpot.APART[1] then
		spot = beside(taken) or spot
	end
	local toPlayer = Vector3.new(eye.X - spot.X, 0, eye.Z - spot.Z)
	return CFrame.lookAt(spot, spot + (if toPlayer.Magnitude > 0.1 then toPlayer else look))
end

return CrateSpot
