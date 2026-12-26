--!strict
-- A little spilled feed, or a puddle, on the ground at a small animal's beak
-- while it eats or drinks at a trough whose rim it can't reach over.
--   GroundSpill.short(model, rim) -> boolean   too short to reach over a rim this high
--   GroundSpill.show(model, kind, mix?) -> BasePart?   under its mouth, until hidden
--   GroundSpill.hide(spill)
-- Small animals (duck, chicken, frog, rabbit, snakes...) play their usual Graze
-- clip, which aims at the ground in front of their feet, so with feed there
-- the pecking looks right instead of pecking the trough's wall.

local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Feed = require(Shared.Config.Feed)

local GroundSpill = {}

-- An animal whose top is this far below the rim, or more, can't eat over it.
GroundSpill.MARGIN = 0.25
-- The spot under its mouth, as a share of half its length ahead of the pivot.
local MOUTH = 0.8
-- The pile across, as a share of the animal's width, within these studs.
local ACROSS, MIN_ACROSS, MAX_ACROSS = 0.9, 0.45, 1.4
local PILE_TALL = 0.3 -- of the pile's width
local PUDDLE_COLOR = Color3.fromRGB(86, 150, 196)

-- Size of the model in its pivot's frame (pivot: ground centre, facing the head).
local function extents(model: Model): Vector3
	local _, size = model:GetBoundingBox()
	return size
end

function GroundSpill.short(model: Model, rim: number): boolean
	return extents(model).Y < rim - GroundSpill.MARGIN
end

-- The feed heap mesh imported for this feed (the round one), or a flat mound
-- of sand-coloured grain until it is imported. Sized and placed by the caller.
local function pileFor(bag: Feed.Bag): (BasePart, boolean)
	local template = Assets.get("Feed", bag.pile)
	local mesh = template and template:FindFirstChild("Round", true)
	local pile: BasePart
	local isMesh = mesh ~= nil and mesh:IsA("BasePart")
	if isMesh then
		pile = (mesh :: BasePart):Clone()
	else
		pile = Build.part({ Shape = Enum.PartType.Cylinder, Color = bag.colors[1], Material = Enum.Material.Sand, decor = true })
	end
	pile.Anchored = true
	pile.CanCollide = false
	pile.CanTouch = false
	pile.CanQuery = false
	pile.CastShadow = false
	return pile, isMesh
end

function GroundSpill.show(model: Model, kind: "food" | "water", mix: Feed.Mix?): BasePart?
	local size = extents(model)
	local across = math.clamp(math.min(size.X, size.Z) * ACROSS, MIN_ACROSS, MAX_ACROSS)
	local pivot = model:GetPivot()
	-- The pivot faces the head: forward is -Z.
	local at = pivot * CFrame.new(0, 0, -size.Z / 2 * MOUTH)
	local spill: BasePart
	if kind == "food" then
		local bag = Feed.mostOf(mix)
		if not bag then
			return nil
		end
		local isMesh
		spill, isMesh = pileFor(bag)
		local tall = across * PILE_TALL
		if isMesh then
			spill.Size = Vector3.new(across, tall, across * 0.85)
			spill.CFrame = at * CFrame.new(0, tall / 2, 0)
		else
			spill.Size = Vector3.new(tall * 0.5, across, across)
			spill.CFrame = at * CFrame.new(0, tall * 0.25, 0) * CFrame.Angles(0, 0, math.pi / 2)
		end
	else
		spill = Build.part({ Shape = Enum.PartType.Cylinder, Color = PUDDLE_COLOR, Material = Enum.Material.Glass, decor = true })
		spill.Anchored = true
		spill.CanCollide = false
		spill.CanTouch = false
		spill.CanQuery = false
		spill.CastShadow = false
		spill.Transparency = 0.25
		spill.Reflectance = 0.15
		spill.Size = Vector3.new(0.06, across * 1.1, across * 1.1)
		spill.CFrame = at * CFrame.new(0, 0.03, 0) * CFrame.Angles(0, 0, math.pi / 2)
	end
	spill.Name = "GroundSpill"
	spill.Parent = model.Parent
	return spill
end

function GroundSpill.hide(spill: BasePart?)
	if spill then
		spill:Destroy()
	end
end

return GroundSpill
