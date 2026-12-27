--!strict
-- Where a crate lands that a player opens: on the ground in front of them, wherever they are.
--   CrateSpot.find(character) -> CFrame     on the ground, the crate's front (-Z) to the player
--
-- Straight ahead if there is room, else as near to that as there is. Where there is none, such as
-- in a corner, it still lands ahead, in front of the wall: nothing bumps into the crate anyway.

local CrateSpot = {}

local AHEAD = 7.5 -- studs, player to the middle of the crate
local HALF = 2.2 -- of the crate
local NEAREST = 3.5
local TURNS = { 0, 30, -30, 60, -60, 90, -90, 135, -135, 180 }
local DOWN = 60
local STEP = 7 -- studs the ground may go up or down on the way there

function CrateSpot.find(character: Model): CFrame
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

	-- How far a crate can go this way, and the ground there.
	local function try(turn: number): (number, Vector3)
		local way = CFrame.Angles(0, math.rad(turn), 0) * look
		local wall = workspace:Spherecast(start, 1.5, way * (AHEAD + HALF), params)
		local far = if wall then math.clamp(wall.Distance + 1.5 - HALF, 0, AHEAD) else AHEAD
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
		local far, ground = try(turn)
		if far > best + 0.5 then
			best, spot = far, ground
		end
		if far >= AHEAD - 0.5 then
			break
		end
	end
	local toPlayer = Vector3.new(eye.X - spot.X, 0, eye.Z - spot.Z)
	return CFrame.lookAt(spot, spot + (if toPlayer.Magnitude > 0.1 then toPlayer else look))
end

return CrateSpot
