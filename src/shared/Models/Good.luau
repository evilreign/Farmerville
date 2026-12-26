--!strict
-- What an animal gives, as a model and as something to hold.
--   Good.build(key) -> Model   standing at the origin with its front at -Z, bigger for bigger sizes,
--                              and of gold or diamond when its key says so
--   Good.tool(key)  -> Tool    the same, held in the hand
-- Keys are those of Config/Goods.luau. The models are Blender meshes
-- (docs/ASSETS.md); until they are imported a simple one is built from parts.

local Shared = script.Parent.Parent
local FinishLook = require(Shared.FinishLook)
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Goods = require(Shared.Config.Goods)

local Good = {}

-- How much bigger the good of a big animal is, in the world and in the hand.
Good.SCALE = { Big = 1.45, Huge = 2, Gigantic = 2.8 } :: { [string]: number }
local HAND_SCALE = 0.62 -- the meshes are about 2.5 studs tall

local STANDINS: { [string]: (Model, Color3) -> () } = {
	bottle = function(model, color)
		Build.cylinder({ Name = "Body", Height = 1.5, Diameter = 1.3, CFrame = CFrame.new(0, 0.75, 0), Color = color, Parent = model })
		Build.cylinder({ Name = "Neck", Height = 0.6, Diameter = 0.7, CFrame = CFrame.new(0, 1.8, 0), Color = color, Parent = model })
		Build.cylinder({ Name = "Cap", Height = 0.25, Diameter = 0.85, CFrame = CFrame.new(0, 2.2, 0), Color = Color3.fromRGB(196, 82, 64), Parent = model })
	end,
	ball = function(model, color)
		Build.ball({ Name = "Body", Size = Vector3.one * 1.9, CFrame = CFrame.new(0, 0.95, 0), Color = color, Parent = model })
	end,
	egg = function(model, color)
		Build.ball({ Name = "Body", Size = Vector3.one * 1.5, CFrame = CFrame.new(0, 0.75, 0), Color = color, Parent = model })
		Build.ball({ Name = "Top", Size = Vector3.one * 1.15, CFrame = CFrame.new(0, 1.35, 0), Color = color, Parent = model })
	end,
	feather = function(model, color)
		Build.cylinderBetween(Vector3.zero, Vector3.new(0.3, 2.4, 0), 0.1, { Name = "Quill", Color = Color3.fromRGB(240, 226, 194), Parent = model })
		Build.part({ Name = "Vane", Size = Vector3.new(0.8, 1.7, 0.08), CFrame = CFrame.new(0.2, 1.55, 0) * CFrame.Angles(0, 0, math.rad(-7)), Color = color, Parent = model })
	end,
	tuft = function(model, color)
		for i = 0, 8 do
			local a = i * math.pi * 2 / 9
			Build.cylinderBetween(Vector3.new(0, 0.3, 0), Vector3.new(math.cos(a) * 0.7, 2, math.sin(a) * 0.7), 0.3, { Name = "Lock", Color = color, Parent = model })
		end
	end,
}

function Good.build(key: string): Model
	local good, class, finish = Goods.parse(key)
	assert(good, "no such good: " .. tostring(key))
	local scale = if class then Good.SCALE[class] or 1 else 1
	local asset = Assets.get("Goods", FinishLook.goodAsset(good.asset, finish))
	if asset then
		local mesh = Assets.spawn(asset, CFrame.Angles(0, math.pi, 0), scale, nil)
		mesh.WorldPivot = CFrame.new() -- packs face +Z (Assets.splitPacks); turned round for good
		FinishLook.good(mesh, good.asset, finish)
		return mesh
	end
	local model = Build.model(good.asset)
	STANDINS[good.shape](model, good.color)
	model.WorldPivot = CFrame.new()
	if scale ~= 1 then
		model:ScaleTo(scale)
	end
	FinishLook.good(model, good.asset, finish)
	return model
end

-- A Tool uses Roblox's own holding pose, like the bucket (Models/Bucket.luau).
function Good.tool(key: string): Tool
	local model = Good.build(key)
	model:ScaleTo(model:GetScale() * HAND_SCALE)
	local box, size = model:GetBoundingBox()
	local tool = Instance.new("Tool")
	tool.Name = Goods.label(key)
	tool.CanBeDropped = false
	tool.RequiresHandle = true
	tool.ManualActivationOnly = true
	tool:SetAttribute("FV_Good", key)
	-- Held a third of the way up. Bigger ones sit further out, clear of the body.
	local out = math.max(0, size.Z / 2 - 0.55)
	local grip = CFrame.new(box.Position + Vector3.new(0, -size.Y / 6, out))
	local handle = Build.part({ Name = "Handle", Size = Vector3.new(0.3, 0.3, 0.3), CFrame = grip, Transparency = 1, CanCollide = false, CanQuery = false, CastShadow = false })
	handle.Anchored = false
	handle.Massless = true
	handle.Parent = tool
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = false
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.Massless = true
			local weld = Instance.new("Weld")
			weld.Part0 = handle
			weld.Part1 = d
			weld.C0 = handle.CFrame:ToObjectSpace(d.CFrame)
			weld.Parent = d
			d.Parent = tool
		end
	end
	model:Destroy()
	return tool
end

return Good
