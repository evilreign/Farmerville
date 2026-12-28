--!strict
-- The pickaxe and the shovel a player digs out the abandoned mine with. The server puts one in
-- their right hand, so that everybody sees it (server MineService); the arms are the clips in
-- Shared.Clips.Dig, which the player's own client plays (client AbandonedMine).
--   DigTool.hold(character, "Pickaxe" | "Shovel" | nil)   nil puts it away
--   DigTool.isTool(name) -> boolean
-- The meshes are W1_MinePickaxe and W1_MineShovel (assets/blender/world1_mine.py). Until they are
-- imported, parts stand in.
local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local DigPoses = require(Shared.Config.DigPoses) :: { [string]: Pose }

export type Pose = { clip: string, length: number, hit: number, grip: number, pitch: number }

local DigTool = {}

local NAME = "DigTool"
-- How far the middle of the mesh is in front of its handle: the shovel's blade is scooped.
local AHEAD: { [string]: number } = { Shovel = 0.056 }

local WOOD, STEEL = Color3.fromRGB(196, 148, 88), Color3.fromRGB(150, 164, 180)

function DigTool.isTool(name: any): boolean
	return type(name) == "string" and DigPoses[name] ~= nil
end

-- The tool with its handle along +Y from the origin and its front at -Z.
local function build(name: string): Model
	local template = Assets.get("World1", "W1_Mine" .. name)
	if template then
		-- Models face +Z as they come in.
		return Assets.spawn(template, CFrame.new(0, 0, -(AHEAD[name] or 0)) * CFrame.Angles(0, math.pi, 0))
	end
	local model = Build.model(NAME)
	Build.part({ Name = "Handle", Size = Vector3.new(0.26, 4.4, 0.26), CFrame = CFrame.new(0, 2.2, 0), Color = WOOD, Parent = model })
	if name == "Pickaxe" then
		Build.part({ Name = "Head", Size = Vector3.new(0.35, 0.4, 3), CFrame = CFrame.new(0, 4.1, 0), Color = STEEL, Parent = model })
	else
		Build.part({ Name = "Blade", Size = Vector3.new(1.2, 1.5, 0.12), CFrame = CFrame.new(0, 0.75, 0), Color = STEEL, Parent = model })
		Build.part({ Name = "Grip", Size = Vector3.new(1.1, 0.28, 0.28), CFrame = CFrame.new(0, 4.6, 0), Color = WOOD, Parent = model })
	end
	return model
end

-- Where the tool is from the right hand. assets/animation/dig_r15.py does the same sum.
function DigTool.inHand(name: string, handHeight: number): CFrame
	local pose = DigPoses[name]
	return CFrame.new(0, -0.25 * handHeight, 0) * CFrame.Angles(math.rad(pose.pitch - 90), 0, 0) * CFrame.new(0, -pose.grip, 0)
end

function DigTool.hold(character: Instance, name: string?)
	local old = character:FindFirstChild(NAME)
	if old then
		old:Destroy()
	end
	local hand = character:FindFirstChild("RightHand")
	if not name or not hand or not hand:IsA("BasePart") then
		return
	end
	local model = build(name)
	model.Name = NAME
	local at = DigTool.inHand(name, hand.Size.Y)
	for _, part in model:GetDescendants() do
		if part:IsA("BasePart") then
			local weld = Instance.new("Weld")
			weld.Part0 = hand
			weld.Part1 = part
			weld.C0 = at * part.CFrame
			part.Anchored = false
			part.CanCollide = false
			part.CanQuery = false
			part.CanTouch = false
			part.Massless = true
			part.CFrame = hand.CFrame * weld.C0
			weld.Parent = part
		end
	end
	model.Parent = character
end

return DigTool
