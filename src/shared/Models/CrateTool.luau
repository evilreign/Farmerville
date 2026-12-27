--!strict
-- One of Diana's crates carried in both arms, as a Tool. The arms are the clip Feed_Hold
-- (client/FeedBag.luau), and the crate is as wide as the palms are apart.
--   CrateTool.build(crateId, character) -> Tool     attribute FV_Crate = the crate's id

local Shared = script.Parent.Parent
local Catalog = require(Shared.Config.Catalog)
local Models = require(Shared.Models)
local FeedGrip = require(script.Parent.FeedGrip)
local Build = require(Shared.Util.Build)

local CrateTool = {}

local SIZE = 4 -- studs, of a crate that stands on the ground

function CrateTool.build(crateId: string, character: Instance): Tool
	local inHand, width = FeedGrip.box(character)
	local model = Models.buildCrate(crateId)
	for _, d in model:GetDescendants() do
		if d:IsA("JointInstance") or d:IsA("AnimationController") then
			d:Destroy() -- everything hangs on the handle instead
		end
	end
	model:ScaleTo(model:GetScale() * width / SIZE)
	model:PivotTo(CFrame.new())

	local tool = Instance.new("Tool")
	tool.Name = Catalog.CRATES_BY_ID[crateId].name
	tool.CanBeDropped = false
	tool.RequiresHandle = true
	tool:SetAttribute("FV_Crate", crateId)
	local handle = Build.part({ Name = "Handle", Size = Vector3.new(0.3, 0.3, 0.3), CFrame = CFrame.new(0, width / 2, 0), Transparency = 1, CanCollide = false, CanQuery = false, CastShadow = false })
	handle.Anchored = false
	handle.Massless = true
	handle.Parent = tool
	-- The bag's label looks away from the player at +Z, a crate's front is at -Z.
	local turned = CFrame.Angles(0, math.pi, 0)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and d.Transparency < 1 then
			d.Anchored = false
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.Massless = true
			local weld = Instance.new("Weld")
			weld.Part0 = handle
			weld.Part1 = d
			weld.C0 = turned * handle.CFrame:ToObjectSpace(d.CFrame)
			weld.Parent = d
			d.Parent = tool
		end
	end
	model:Destroy()
	tool.Grip = FeedGrip.toolGrip(character, inHand)
	return tool
end

return CrateTool
