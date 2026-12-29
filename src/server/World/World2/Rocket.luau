--!strict
-- The rocket to World 3, in its court beside the Palace of the Sun, and the shaft in the roof of
-- the cave that it leaves by. Zone9 builds it. Models: assets/blender/world2_rocket.py and
-- world2_rocketshaft.py. Clips: assets/animation/rocket_rig.py.
--
-- Holding E at its hatch is handled by Services/RocketService.luau, and everything you see of a
-- launch by client/RocketShow.luau. Both find what they need here by its tag. The hatch, the flames
-- and the doors in the roof hang on Motor6Ds, so ordinary clips move them.
local Booth = require(script.Parent.Parent.Booth)
local Types = require(script.Parent.Types)
local ValleyKit = require(script.Parent.Parent.ValleyKit)

local Rocket = {}

Rocket.PROMPT_TAG = "FV_RocketPrompt"
Rocket.RIG_TAG = "FV_RocketRig" -- on the rocket and on the shaft

-- Where the stair of its court comes down: towards the square and the street.
local FRONT_X, FRONT_Z = 0.45, 0.893
-- From world2_rocket.py. The court isn't the same on all sides, and models are placed by their
-- middle: this is how far that is from the middle of the dais (to the viewer's right, to the front).
local COURT_RIGHT, COURT_FRONT = -1.05, 7
local STAND = 2 -- the rocket's feet, above the floor
local SILL = 10.5 -- its door, above the floor
local SIGN = Vector3.new(-10.4, 4.9, 21.05)
local SHAFT_BOTTOM = 70 -- above the floor
-- The hole in the rock. Terrain is made of blocks of 4 studs, so its edge comes out up to 5 studs
-- further in than this radius: still behind the shaft's inner wall, and never past its outer one
-- (INNER and OUTER in world2_rocketshaft.py). Upwards it goes past the black lid.
local SHAFT_BORE = 18.2
local SHAFT_DEEP = 72

-- Where the moving parts turn, from the middle of the model on the ground (RIG in the two scripts).
type Joint = { part: string, name: string, on: string?, at: CFrame }
local TOP = "HumanoidRootPart"
local HATCH = Vector3.new(2.81, 8.5, 6.7)
local ROCKET: { Joint } = {
	{ part = "Body", name = "RocketBody", at = CFrame.new() },
	{ part = "HatchL", name = "RocketHatchL", on = "RocketBody", at = CFrame.new(-HATCH.X, HATCH.Y, HATCH.Z) },
	{ part = "HatchR", name = "RocketHatchR", on = "RocketBody", at = CFrame.new(HATCH) },
	{ part = "FlameA", name = "RocketFlameA", on = "RocketBody", at = CFrame.new() },
	{ part = "FlameB", name = "RocketFlameB", on = "RocketBody", at = CFrame.new() },
	{ part = "FlameC", name = "RocketFlameC", on = "RocketBody", at = CFrame.new() },
}
local FLAMES = { RocketFlameA = Color3.fromRGB(255, 120, 40), RocketFlameB = Color3.fromRGB(255, 190, 80), RocketFlameC = Color3.fromRGB(255, 244, 214) }
local DOOR_REACH, DOOR_HEIGHT = 12.2, 3.3
local DOORS: { Joint } = {}
for i = 1, 8 do
	local a = (i - 0.5) * math.pi / 4
	local at = Vector3.new(math.cos(a) * DOOR_REACH, DOOR_HEIGHT, -math.sin(a) * DOOR_REACH)
	DOORS[i] = { part = "Door" .. i, name = "RocketDoor" .. i, at = CFrame.lookAt(at, Vector3.new(0, DOOR_HEIGHT, 0)) }
end
local VEILS = { Shade = 0, Shade1 = 0.6, Shade2 = 0.5, Shade3 = 0.4 } -- how much you see through them

-- Hangs a model's parts on an anchored root, so that a clip can move them.
local function rig(model: Model, joints: { Joint })
	local base = model:GetPivot()
	local root = Booth.ghost(TOP, Vector3.one * 0.2, base, model)
	local made: { [string]: BasePart } = { [TOP] = root }
	for _, joint in joints do
		local part = model:FindFirstChild(joint.part, true)
		local up = made[joint.on or TOP]
		if not (part and part:IsA("BasePart") and up) then
			warn("[Farmerville] " .. model.Name .. " was imported without " .. joint.part .. "; import its pack again")
			continue
		end
		local at = base * joint.at
		local motor = Instance.new("Motor6D")
		motor.Name = joint.name
		motor.Part0, motor.Part1 = up, part
		motor.C0, motor.C1 = up.CFrame:ToObjectSpace(at), part.CFrame:ToObjectSpace(at)
		motor.Parent = part
		part.Name = joint.name -- the name its clip knows it by
		part.Anchored, part.Massless = false, true
		made[joint.name] = part
	end
	local controller = Instance.new("AnimationController")
	Instance.new("Animator").Parent = controller
	controller.Parent = model
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	model:AddTag(Rocket.RIG_TAG)
	return made
end

local function soft(part: BasePart, color: Color3, transparency: number)
	part.Material = Enum.Material.Neon
	part.Color = color
	part.Transparency = transparency
	part.CanCollide, part.CanQuery, part.CastShadow = false, false, false
	part:SetAttribute("FV_Styled", true) -- these colours are meant (Util/Style)
end

local function rigRocket(rocket: Model)
	local parts = rig(rocket, ROCKET)
	for name, color in FLAMES do
		if parts[name] then
			soft(parts[name], color, 1) -- until it is lit
		end
	end
	local glow, body = rocket:FindFirstChild("Glow", true), parts.RocketBody
	if glow and glow:IsA("BasePart") and body then
		local weld = Instance.new("Weld")
		weld.Part0, weld.Part1 = body, glow
		weld.C0 = body.CFrame:ToObjectSpace(glow.CFrame)
		weld.Parent = glow
		glow.Anchored, glow.Massless = false, true
	end
end

local function rigShaft(shaft: Model)
	for name, part in rig(shaft, DOORS) do
		if name ~= TOP then
			part.CanCollide, part.CanQuery = false, false
		end
	end
	for name, transparency in VEILS do
		local part = shaft:FindFirstChild(name, true)
		if part and part:IsA("BasePart") then
			soft(part, Color3.new(), transparency)
		end
	end
end

function Rocket.build(kit: Types.Kit)
	local x, z = kit.layout.SHAFT.x, kit.layout.SHAFT.z
	local yaw = kit.facing(FRONT_X, FRONT_Z)
	local floor = kit.groundY(x, z)
	local middle = CFrame.new(kit.layout.toWorld(x, floor, z)) * CFrame.Angles(0, yaw, 0)
	kit.take(x, z, 16)
	kit.take(x + FRONT_X * 22, z + FRONT_Z * 22, 9)

	local off = middle:VectorToWorldSpace(Vector3.new(COURT_RIGHT, 0, COURT_FRONT))
	kit.put("W2_RocketPad", x + off.X, z + off.Z, yaw)
	local rocket = kit.put("W2_Rocket", x, z, yaw, { sink = -STAND })
	if rocket then
		rigRocket(rocket)
	end
	local shaft = kit.hang("W2_RocketShaft", x, z, yaw, { bottom = SHAFT_BOTTOM })
	if shaft then
		rigShaft(shaft)
		-- The rock inside it would show as soon as its doors open.
		local terrain = workspace:FindFirstChildOfClass("Terrain") or (workspace :: any).Terrain
		terrain:FillCylinder(middle * CFrame.new(0, SHAFT_BOTTOM + SHAFT_DEEP / 2, 0), SHAFT_DEEP, SHAFT_BORE, Enum.Material.Air)
	end
	-- The way in, whatever the mesh of the rocket makes of its floor.
	local way = Booth.ghost("RocketFloor", Vector3.new(4.6, 0.4, 9), middle * CFrame.new(0, SILL - 0.2, 3.6), kit.folder)
	way.CanCollide = true

	local sign = Booth.ghost("RocketSign", Vector3.new(9, 6, 0.05), middle * CFrame.new(SIGN), kit.folder)
	ValleyKit.label(Enum.NormalId.Back, sign, "ROCKET", "To World 3", Color3.fromRGB(255, 226, 150))

	local door = Booth.ghost("RocketHatch", Vector3.one, middle * CFrame.new(0, SILL + 3, 8), kit.folder)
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
