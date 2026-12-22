--!strict
-- The bucket a player carries, as a Tool: Roblox's own tool pose holds it out
-- and the hotbar puts it away.
--   Bucket.build(info)            -> Tool (info from Config/Water BUCKETS)
--   Bucket.setFill(tool, 0..1)    moves the water surface

local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Water = require(Shared.Config.Water)

local Bucket = {}

local SCALE = 0.85
local GRIP_Y = 2.0 * SCALE -- the handle's grip above the bucket's base
-- Inside of the bucket: heights and diameters at the bottom and when full.
local LOW_Y, HIGH_Y = 0.12 * SCALE, 1.08 * SCALE
local LOW_D, HIGH_D = 0.94 * SCALE, 1.18 * SCALE

local function attach(tool: Tool, handle: BasePart, part: BasePart)
	part.Anchored = false
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.Massless = true
	local weld = Instance.new("Weld")
	weld.Name = "BucketWeld"
	weld.Part0 = handle
	weld.Part1 = part
	weld.C0 = handle.CFrame:ToObjectSpace(part.CFrame)
	weld.Parent = part
	part.Parent = tool
end

local function surfaceCFrame(fill: number): CFrame
	return CFrame.new(0, LOW_Y + (HIGH_Y - LOW_Y) * fill - GRIP_Y, 0) * CFrame.Angles(0, 0, math.rad(90))
end

function Bucket.build(info: Water.Bucket): Tool
	local tool = Instance.new("Tool")
	tool.Name = info.name
	tool.CanBeDropped = false
	tool.RequiresHandle = true
	tool.ManualActivationOnly = true
	tool:SetAttribute("FV_Bucket", info.tier)
	-- The Handle sits at the grip, so the hand holds the bucket by its handle.
	local handle = Build.part({ Name = "Handle", Size = Vector3.new(0.3, 0.3, 0.3), CFrame = CFrame.new(0, GRIP_Y, 0), Transparency = 1, CanCollide = false, CanQuery = false, CastShadow = false })
	handle.Anchored = false
	handle.Massless = true
	handle.Parent = tool

	local template = Assets.get("Water", info.asset)
	if template then
		local mesh = Assets.spawn(template, CFrame.new(), SCALE, nil)
		for _, d in mesh:GetDescendants() do
			if d:IsA("BasePart") then
				attach(tool, handle, d)
			end
		end
		mesh:Destroy()
	else
		attach(tool, handle, Build.cylinder({ Name = "Pail", Height = 0.1, Diameter = LOW_D + 0.1, CFrame = CFrame.new(0, 0.05, 0), Color = info.color }))
		for i = 0, 9 do
			local cf = CFrame.Angles(0, i * math.pi / 5, 0) * CFrame.new(0, 0.55, HIGH_D / 2)
			attach(tool, handle, Build.part({ Name = "Pail", Size = Vector3.new(0.36, 1.1, 0.06), CFrame = cf, Color = info.color }))
		end
		for _, s in { -1, 1 } do
			attach(tool, handle, Build.cylinderBetween(Vector3.new(s * HIGH_D / 2, 1, 0), Vector3.new(0, GRIP_Y, 0), 0.07, { Name = "Bail", Material = Enum.Material.Metal, Color = Color3.fromRGB(110, 114, 124) }))
		end
	end

	attach(tool, handle, Build.cylinder({ Name = "BucketWater", Height = 0.04, Diameter = LOW_D, CFrame = CFrame.new(), Color = Color3.fromRGB(92, 170, 196), CastShadow = false }))
	Bucket.setFill(tool, 0)
	return tool
end

function Bucket.setFill(tool: Tool, fill: number)
	local water = tool:FindFirstChild("BucketWater") :: BasePart?
	local weld = water and water:FindFirstChild("BucketWeld") :: Weld?
	if not water or not weld then
		return
	end
	local f = math.clamp(fill, 0, 1)
	local d = LOW_D + (HIGH_D - LOW_D) * f
	water.Transparency = if f > 0.005 then 0 else 1
	water.Size = Vector3.new(0.04, d, d)
	weld.C0 = surfaceCFrame(f)
end

return Bucket
