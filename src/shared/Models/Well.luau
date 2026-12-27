--!strict
-- The farm well that stands beside every barn, and where it stands.
--
-- The well goes on the barn's right-hand side, in front of the open leaf of
-- the first side door: the one stretch of that wall that never has a window
-- or a doorway at any tier. Barn.luau adds it to the barn model, so it moves
-- and is rebuilt with the barn. The barn gets the first tier; WaterService
-- then puts the owner's own tier (Water.WELLS) in its place.

local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Style = require(Shared.Util.Style)
local Water = require(Shared.Config.Water)

local Well = {}

Well.SIZE = Vector3.new(5.38, 10.975, 4.8) -- X along the roof ridge; no tier is bigger
Well.WALL_GAP = 5.2 -- wall face to the middle of the well

-- Middle of the well in barn space (front faces -Z, ground at Y = 0).
--   wallX: outer face of the right wall; doorZ, doorWidth: the first side door
function Well.position(wallX: number, doorZ: number, doorWidth: number): Vector3
	return Vector3.new(wallX + Well.WALL_GAP, 0, doorZ - doorWidth)
end

-- The well from parts, at the origin, until its mesh is imported.
function Well.fromParts(model: Model, info: Water.Well)
	local stone, wood = info.stone, info.wood
	Build.cylinder({ Name = "Stone", Height = 3.3, Diameter = 4.2, CFrame = CFrame.new(0, 1.65, 0), Material = Enum.Material.Limestone, Color = stone, Parent = model })
	Build.cylinder({ Name = "Coping", Height = 0.3, Diameter = 4.6, CFrame = CFrame.new(0, 3.35, 0), Material = Enum.Material.Limestone, Color = stone, Parent = model })
	-- a flat black disc reads as the hole; pre-marked so Style doesn't lighten it
	local hole = Build.cylinder({ Name = "Hole", Height = 0.04, Diameter = 3, CFrame = CFrame.new(0, 3.51, 0), Color = Color3.new(0, 0, 0), decor = true, Parent = model })
	hole:SetAttribute("FV_Styled", true)
	for _, s in { -1, 1 } do
		Build.part({ Name = "WellPost", Size = Vector3.new(0.48, 5.6, 0.48), CFrame = CFrame.new(s * 1.92, 6.2, 0), Material = Enum.Material.Wood, Color = wood, Parent = model })
		Build.part({ Name = "WellRoof", Size = Vector3.new(5.2, 0.25, 2.6), CFrame = CFrame.new(0, 9.7, s * 1) * CFrame.Angles(math.rad(s * 42), 0, 0), Material = Enum.Material.Wood, Color = info.roof, Parent = model })
	end
	Build.cylinder({ Name = "Winch", Height = 3.6, Diameter = 0.5, CFrame = CFrame.new(0, 6.4, 0) * CFrame.Angles(0, 0, math.rad(90)), Material = Enum.Material.Wood, Color = wood, decor = true, Parent = model })
end

local SPOT = CFrame.new(0, 3, 0) -- the "WellSpot" part, above the bottom centre

-- cf: the bottom centre, ridge along X.
local function spawn(parent: Instance, cf: CFrame, tier: number): Model
	local info = Water.WELLS[tier]
	local template = Assets.get("Water", info.asset)
	local model: Model
	if template then
		model = Assets.spawn(template, cf, 1, nil)
	else
		model = Build.model("Well")
		Well.fromParts(model, info)
		Build.offset(model, cf)
	end
	model.Name = "Well"
	model:SetAttribute("WellTier", tier)
	Build.part({
		Name = "WellSpot",
		Size = Vector3.new(1, 1, 1),
		CFrame = cf * SPOT,
		Transparency = 1,
		CanCollide = false,
		CanQuery = false,
		CastShadow = false,
		Parent = model,
	})
	Style.apply(model)
	model.Parent = parent
	return model
end

-- Builds the first well (a Model named "Well") at a barn-space position, ridge
-- along the wall. Its "WellSpot" part is where the fill prompt goes.
function Well.build(parent: Instance, position: Vector3): Model
	return spawn(parent, CFrame.new(position) * CFrame.Angles(0, math.rad(90), 0), 1)
end

-- Puts a well of another tier exactly where `old` stands, and removes `old`.
function Well.replace(old: Model, tier: number): Model
	local spot = old:FindFirstChild("WellSpot") :: BasePart
	local parent, cf = old.Parent :: Instance, spot.CFrame * SPOT:Inverse()
	old:Destroy()
	return spawn(parent, cf, tier)
end

return Well
