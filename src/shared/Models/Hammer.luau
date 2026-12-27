--!strict
-- The building hammer, as a Tool: holding it is build mode (client Build/Hammer.luau).
--   Hammer.build() -> Tool
--   Hammer.isHammer(instance) -> boolean
-- The mesh is Hammer_Farm (assets/blender/hammer.py). Until it is imported, parts stand in.
local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local UIArt = require(Shared.Config.UIArt)

local Hammer = {}

local SCALE = 0.85
local GRIP_Y = 0.6 * SCALE -- the middle of the leather above the end of the handle
-- In the mesh: from the middle of Body up to down its end, and across to the handle.
local BODY_Y, BODY_BACK = 1.2225 * SCALE, 0.208 * SCALE

local function attach(tool: Tool, handle: BasePart, part: BasePart, cf: CFrame)
	part.Anchored = false
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.Massless = true
	part.CFrame = cf
	local weld = Instance.new("Weld")
	weld.Name = "HammerWeld"
	weld.Part0 = handle
	weld.Part1 = part
	weld.C0 = handle.CFrame:ToObjectSpace(cf)
	weld.Parent = part
	part.Parent = tool
end

function Hammer.isHammer(instance: Instance): boolean
	return instance:IsA("Tool") and instance:GetAttribute("FV_Hammer") == true
end

function Hammer.build(): Tool
	local tool = Instance.new("Tool")
	tool.Name = "Hammer"
	tool.ToolTip = "Build"
	tool.CanBeDropped = false
	tool.RequiresHandle = true
	tool.ManualActivationOnly = true
	if UIArt.Icons.Hammer.id ~= "" then
		tool.TextureId = "rbxassetid://" .. UIArt.Icons.Hammer.id
	end
	tool:SetAttribute("FV_Hammer", true)
	-- The hand closes round the Handle. Up is up, and the hammer hits toward -Z.
	local handle = Build.part({ Name = "Handle", Size = Vector3.new(0.3, 0.3, 0.3), CFrame = CFrame.new(0, GRIP_Y, 0), Transparency = 1, CanCollide = false, CanQuery = false, CastShadow = false })
	handle.Anchored = false
	handle.Massless = true
	handle.Parent = tool

	local template = Assets.get("Gear", "Hammer_Farm")
	local mesh = if template then Assets.spawn(template, CFrame.new(), SCALE, nil) else nil
	local body = mesh and mesh:FindFirstChild("Body", true) :: BasePart?
	local face = mesh and mesh:FindFirstChild("Face", true) :: BasePart?
	if body and face then
		-- Studio can turn a file round when importing it, so see where the face is.
		local ahead = (face.CFrame.Position - body.CFrame.Position) * Vector3.new(1, 0, 1)
		local foot = body.CFrame.Position + ahead.Unit * BODY_BACK - Vector3.new(0, BODY_Y, 0)
		local from = CFrame.lookAt(foot, foot + ahead):Inverse()
		for _, part in { body, face } do
			attach(tool, handle, part, from * part.CFrame)
		end
	else
		local function stick(name: string, y: number, height: number, diameter: number, color: Color3)
			local part = Build.cylinder({ Name = name, Height = height * SCALE, Diameter = diameter * SCALE, CFrame = CFrame.new(0, y * SCALE, 0), Color = color })
			attach(tool, handle, part, part.CFrame)
		end
		stick("Wood", 1.2, 2.4, 0.3, Color3.fromRGB(206, 150, 88))
		stick("Leather", 0.62, 0.7, 0.4, Color3.fromRGB(180, 58, 44))
		for name, look in { Head = { -0.15, 1.1, 0.42, Color3.fromRGB(98, 104, 120) }, Face = { 0.62, 0.3, 0.55, Color3.fromRGB(176, 186, 200) } } :: { [string]: { any } } do
			local size = Vector3.new(look[3], look[3], look[2]) * SCALE
			local part = Build.part({ Name = name, Size = size, CFrame = CFrame.new(0, 2.12 * SCALE, -look[1] * SCALE), Color = look[4] })
			attach(tool, handle, part, part.CFrame)
		end
	end
	if mesh then
		mesh:Destroy()
	end
	return tool
end

return Hammer
