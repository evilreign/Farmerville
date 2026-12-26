--!strict
-- What makes a model look like solid gold or cut diamond. Made in Blender by
-- assets/blender/finishes.py (docs/ANIMALS.md, "Gold and diamond").
--
--   FinishLook.has("Horse_Bay", "Diamond")            is that animal's look imported, and not held back?
--   FinishLook.roll("Horse_Bay", rng)                 a new wild animal's finish, or nil (server only)
--   FinishLook.template(folder, "Horse_Bay", finish)  the animal to clone, if it has a body of its own
--   FinishLook.animal(model, "Horse_Bay", finish)     dresses an animal (Animals.build)
--   FinishLook.goodAsset("Good_GoatMilk", finish)     the name of the item's model
--   FinishLook.good(model, "Good_GoatMilk", finish)   dresses an item (Models/Good.luau)
--
-- Diamond is cut: a body of its own with flat facets, on the same bones, so it plays
-- the same clips. Assets.Animals.Horse_Diamond, Assets.Goods.Good_GoatMilk_Diamond.
-- Gold is a skin on the ordinary body: a SurfaceAppearance taken from the part
-- Assets.Finishes.Finish_Horse_Gold (Finish_GoatMilk_Gold for an item).
-- Some have a gold body without clusters of tufts, scutes or beads instead: an animal with
-- its own skin (Assets.Animals.Tiger_Gold), an item that still wears the plate's
-- (Assets.Goods.Good_SheepWool_Gold).
-- The colours of a species share one body, so they share one look. One that isn't
-- imported yet looks ordinary, and only sparkles.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local AnimalInfo = require(script.Parent.AnimalInfo)
local Finishes = require(script.Parent.Config.Finishes)

local FinishLook = {}

-- Sparkles come from these bones, a few in all, wherever the clip has taken them.
local SPARKLING = { Head = true, Neck = true, Chest = true, Hips = true, Tail2 = true } :: { [string]: boolean }

local function assets(name: string): Instance?
	local root = ReplicatedStorage:FindFirstChild("Assets")
	return root and root:FindFirstChild(name)
end

local function skin(name: string, finish: string): SurfaceAppearance?
	local folder = assets("Finishes")
	local holder = folder and folder:FindFirstChild("Finish_" .. name .. "_" .. finish)
	return holder and holder:FindFirstChildWhichIsA("SurfaceAppearance", true)
end

function FinishLook.template(folder: Instance?, variant: string, finish: string?): Model?
	local own = folder and finish and folder:FindFirstChild(AnimalInfo.bodyOf(variant) .. "_" .. finish)
	return if own and own:IsA("Model") then own else nil
end

function FinishLook.has(variant: string, finish: string): boolean
	if not Finishes.allows(AnimalInfo.speciesOf(variant), finish) then
		return false
	end
	return FinishLook.template(assets("Animals"), variant, finish) ~= nil or skin(AnimalInfo.bodyOf(variant), finish) ~= nil
end

-- Until its look is imported, or while it is held back, a wild animal stays ordinary.
function FinishLook.roll(variant: string, rng: { NextNumber: (any) -> number }): string?
	local finish = Finishes.roll(rng)
	return if finish and FinishLook.has(variant, finish) then finish else nil
end

function FinishLook.goodAsset(asset: string, finish: string?): string
	local folder = assets("Goods")
	local own = finish and asset .. "_" .. finish
	return if own and folder and folder:FindFirstChild(own) then own else asset
end

local function wear(model: Model, name: string, finish: string)
	local look = skin(name, finish)
	if not look then
		return
	end
	for _, d in model:GetDescendants() do
		if d:IsA("MeshPart") and d.Transparency < 1 then
			local old = d:FindFirstChildOfClass("SurfaceAppearance")
			if old then
				old:Destroy()
			end
			look:Clone().Parent = d
		end
	end
end

-- `size` is how big what sparkles is, in studs.
local function sparkle(parent: Instance, finish: string, size: number, rate: number)
	local info = Finishes.get(finish) :: Finishes.Finish
	local e = Instance.new("ParticleEmitter")
	e.Name = "Sparkle"
	e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	e.Color = ColorSequence.new(Color3.new(1, 1, 1), info.color)
	e.LightEmission = 1
	e.LightInfluence = 0
	-- A glint: opens at once and closes slowly, hardly moving.
	local big = math.clamp(size * 0.16, 0.25, 2.5)
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.25, big), NumberSequenceKeypoint.new(1, 0) })
	e.Lifetime = NumberRange.new(0.5, 0.9)
	e.Rotation = NumberRange.new(0, 90)
	e.RotSpeed = NumberRange.new(-40, 40)
	e.Rate = rate
	e.Speed = NumberRange.new(size * 0.2, size * 0.5)
	e.SpreadAngle = Vector2.new(180, 180)
	e.ZOffset = size * 0.35 -- in front of the body it comes out of
	e.Parent = parent
end

function FinishLook.animal(model: Model, variant: string, finish: string?)
	if not Finishes.get(finish) then
		return
	end
	local id = finish :: string
	if not FinishLook.template(assets("Animals"), variant, id) then
		wear(model, AnimalInfo.bodyOf(variant), id)
	end
	local _, box = model:GetBoundingBox()
	for _, d in model:GetDescendants() do
		if d:IsA("Bone") and SPARKLING[d.Name] then
			sparkle(d, id, box.Y, 0.8)
		end
	end
end

function FinishLook.good(model: Model, asset: string, finish: string?)
	if not Finishes.get(finish) then
		return
	end
	local id = finish :: string
	if id == "Gold" or FinishLook.goodAsset(asset, id) == asset then
		wear(model, string.gsub(asset, "^Good_", ""), id)
	end
	-- On a part, not the model: a held item keeps only its parts (Good.tool).
	local part = model:FindFirstChildWhichIsA("BasePart", true)
	if part then
		sparkle(part, id, part.Size.Y, 2.5)
	end
end

return FinishLook
