--!strict
-- The rocket to World 3, in its court beside the Palace of the Sun, and the shaft in the roof of
-- the cave that it will leave by. Zone9 builds it. Models: assets/blender/world2_rocket.py.
--
-- Holding E at its door is handled by Services/RocketService.luau, which finds the prompt by its
-- tag and says "Coming soon" for as long as World 3 is closed.
local Booth = require(script.Parent.Parent.Booth)
local Types = require(script.Parent.Types)
local ValleyKit = require(script.Parent.Parent.ValleyKit)

local Rocket = {}

Rocket.PROMPT_TAG = "FV_RocketPrompt"

-- The middle of the court, and where its stair comes down: towards the square and the street.
local X, ALONG = -50, 352
local FRONT_X, FRONT_Z = 0.45, 0.893
-- From world2_rocket.py. The court isn't the same on all sides, and models are placed by their
-- middle: this is how far that is from the middle of the dais (to the viewer's right, to the front).
local COURT_RIGHT, COURT_FRONT = -1.05, 7
local STAND = 2 -- the rocket's feet, above the floor
local SILL = 10.5 -- its door, above the floor
local SIGN = Vector3.new(-10.4, 4.9, 21.05)
local SHAFT_BOTTOM = 80 -- above the floor. The ceiling is steep here: lower, the lotus would hang free of the rock

function Rocket.build(kit: Types.Kit, zone: any)
	local x, z = X, zone.top - ALONG
	local yaw = kit.facing(FRONT_X, FRONT_Z)
	local floor = kit.groundY(x, z)
	local middle = CFrame.new(kit.layout.toWorld(x, floor, z)) * CFrame.Angles(0, yaw, 0)
	kit.take(x, z, 16)
	kit.take(x + FRONT_X * 22, z + FRONT_Z * 22, 9)

	local off = middle:VectorToWorldSpace(Vector3.new(COURT_RIGHT, 0, COURT_FRONT))
	kit.put("W2_RocketPad", x + off.X, z + off.Z, yaw)
	kit.put("W2_Rocket", x, z, yaw, { sink = -STAND })
	kit.hang("W2_RocketShaft", x, z, yaw, { bottom = SHAFT_BOTTOM })

	local sign = Booth.ghost("RocketSign", Vector3.new(9, 6, 0.05), middle * CFrame.new(SIGN), kit.folder)
	ValleyKit.label(Enum.NormalId.Back, sign, "ROCKET", "To World 3", Color3.fromRGB(255, 226, 150))

	local door = Booth.ghost("RocketDoor", Vector3.one, middle * CFrame.new(0, SILL + 3, 8), kit.folder)
	local prompt = Booth.prompt(door, "RocketPrompt", "Fly to World 3", "Rocket", 9)
	prompt.HoldDuration = 0.8
	prompt:AddTag(Rocket.PROMPT_TAG)

	-- A little steam under the engine: it is ready to go.
	local engine = Booth.ghost("RocketSteam", Vector3.new(5, 0.4, 5), middle * CFrame.new(0, STAND + 0.6, 0), kit.folder)
	local steam = Instance.new("ParticleEmitter")
	steam.Name = "Steam"
	steam.Texture = "rbxasset://textures/particles/smoke_main.dds"
	steam.Color = ColorSequence.new(Color3.fromRGB(255, 248, 232))
	steam.LightInfluence = 0.5
	steam.Size = NumberSequence.new(1.5, 5)
	steam.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.25, 0.75),
		NumberSequenceKeypoint.new(1, 1),
	})
	steam.Lifetime = NumberRange.new(2.5, 4)
	steam.Speed = NumberRange.new(1, 2.5)
	steam.SpreadAngle = Vector2.new(70, 70)
	steam.RotSpeed = NumberRange.new(-20, 20)
	steam.Rate = 4
	steam.Parent = engine
end

return Rocket
