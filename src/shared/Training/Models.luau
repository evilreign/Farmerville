--!strict
-- The training models (assets/World1/W1Pack_Training.glb, made by
-- assets/blender/training.py). Until the pack is imported, simple part-built
-- shapes of the same size stand in, so the minigames can be tried straight away.
--
--   Models.spawn(name, cframe, scale?, parent?) -> Model
--        base at cframe, front facing cframe.LookVector. name without "W1_Train_".

local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)

local Models = {}

local M = Enum.Material
local rgb = Color3.fromRGB
local WOOD, BARK, HAY, DIRT, WHITE = rgb(176, 128, 86), rgb(120, 86, 64), rgb(240, 206, 120), rgb(140, 100, 70), rgb(244, 240, 230)

type Maker = (box: (Vector3, Vector3, Color3, Enum.Material?, string?) -> Part, disc: (number, number, Vector3, Color3) -> Part) -> ()

local function stump(radius: number, height: number, soil: number): Maker
	return function(_, disc)
		disc(radius * 2, height + soil, Vector3.new(0, (height + soil) / 2, 0), BARK)
		disc(radius * 1.8, 0.1, Vector3.new(0, height + soil + 0.05, 0), rgb(220, 184, 136))
		disc(radius * 3.2, soil * 0.5, Vector3.new(0, soil * 0.6, 0), BARK)
	end
end

local function arch(width: number, height: number): Maker
	return function(box, disc)
		for _, x in { -width / 2, width / 2 } do
			disc(1.3, height + 1.2, Vector3.new(x, (height + 1.2) / 2, 0), BARK)
		end
		box(Vector3.new(width + 2.6, 1, 1), Vector3.new(0, height, 0), WOOD, M.Wood)
		box(Vector3.new(10.5, 2.4, 0.3), Vector3.new(0, height - 1.9, -0.7), WHITE, M.Wood, "Sign")
	end
end

local MAKERS: { [string]: Maker } = {
	StumpA = stump(1.25, 2.4, 2),
	StumpB = stump(2, 3.2, 2.8),
	StumpC = stump(2.9, 4, 3.6),
	Crater = function(_, disc)
		disc(12, 0.24, Vector3.new(0, 0.12, 0), DIRT)
		disc(7, 0.06, Vector3.new(0, 0.26, 0), rgb(84, 60, 46))
	end,
	Brace = function(box)
		box(Vector3.new(5.2, 0.75, 0.55), Vector3.new(0, 0.37, -1.55), WOOD, M.Wood)
	end,
	RopeStand = function(box, disc)
		for _, x in { -2.6, 2.6 } do
			disc(0.5, 5, Vector3.new(x, 2.5, 0), BARK)
		end
		box(Vector3.new(6.4, 0.5, 0.5), Vector3.new(0, 5, 0), WOOD, M.Wood)
	end,
	ArchStrength = arch(15, 12),
	ArchSpeed = arch(21, 13),
	Hurdle = function(box)
		for _, x in { -2.25, 2.25 } do
			box(Vector3.new(0.35, 2, 1.4), Vector3.new(x, 1, 0), WHITE)
		end
		box(Vector3.new(5, 0.5, 0.5), Vector3.new(0, 1.45, 0), rgb(214, 90, 70))
	end,
	Bale = function(box)
		box(Vector3.new(4.3, 2.2, 2.4), Vector3.new(0, 1.1, 0), HAY)
		box(Vector3.new(3.4, 1.7, 2.1), Vector3.new(0, 3.05, 0), HAY)
	end,
	Mud = function(_, disc)
		disc(4.8, 0.12, Vector3.new(0, 0.06, 0), rgb(110, 78, 56))
	end,
	Corn = function(_, disc)
		disc(1.2, 2.6, Vector3.new(0, 1.9, 0), rgb(252, 204, 84))
		disc(1.5, 0.9, Vector3.new(0, 0.9, 0), rgb(130, 184, 84))
	end,
	Rail = function(box)
		box(Vector3.new(0.42, 2.9, 0.42), Vector3.new(-4, 1.45, 0), WHITE)
		for _, y in { 1.15, 2.3 } do
			box(Vector3.new(8, 0.4, 0.2), Vector3.new(0, y, 0), WHITE)
		end
	end,
	Coop = function(box)
		box(Vector3.new(6.4, 4, 4.6), Vector3.new(0, 4.2, 0), rgb(204, 98, 74), M.Wood)
		box(Vector3.new(7.6, 0.6, 5.8), Vector3.new(0, 6.5, 0), rgb(98, 146, 144))
		for _, x in { -3, 3 } do
			box(Vector3.new(0.5, 2.2, 4.6), Vector3.new(x, 1.1, 0), WOOD, M.Wood)
		end
	end,
}

function Models.spawn(name: string, cframe: CFrame, scale: number?, parent: Instance?): Model
	local template = Assets.get("World1", "W1_Train_" .. name)
	if template then
		-- Models from a pack have their front at +Z.
		return Assets.spawn(template, cframe * CFrame.Angles(0, math.pi, 0), scale, parent)
	end
	local model = Instance.new("Model")
	model.Name = "W1_Train_" .. name
	MAKERS[name](function(size, at, color, material, partName)
		return Build.part({ Name = partName or "Body", Size = size, CFrame = CFrame.new(at), Color = color, Material = material or M.SmoothPlastic, Parent = model })
	end, function(diameter, height, at, color)
		return Build.cylinder({ Name = "Body", Height = height, Diameter = diameter, CFrame = CFrame.new(at), Color = color, Parent = model })
	end)
	model.WorldPivot = CFrame.identity
	if scale and scale ~= 1 then
		model:ScaleTo(scale)
	end
	model:PivotTo(cframe)
	model.Parent = parent
	return model
end

return Models
