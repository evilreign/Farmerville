--!strict
-- The training models: W1Pack_Training (assets/blender/training.py), and the race
-- courses in W1Pack_RaceA to L (race_courses.py, race_courses2.py, race_w2.py). Until a pack is
-- imported, simple part-built shapes of the same size stand in, so the minigames
-- can be tried straight away.
--
--   Models.spawn(name, cframe, scale?, parent?) -> Model
--        base at cframe, front facing cframe.LookVector. name without "W1_Train_".
--   Models.race(tier, piece, cframe, parent?) -> Model?
--        a piece of that tier's course: Hurdle, Bale, Mud, Boost, Roller, Rail,
--        Arch, DecorA or DecorB. nil if the look has no such piece. Of what is on bridges:
--        BridgeTop, BridgeLine, BridgeBoards, BridgeGate, BridgeGantry or BridgeSwing
--        (W1Pack_RaceBridgeA to F, race_bridge_looks.py, race_w2.py). nil until they are imported.
--   Models.bridge(tier, name, cframe, parent?) -> Model?
--        a bridge of W1Pack_RaceBridges (race_bridges.py) in that tier's materials, the
--        middle of its box at cframe. nil until the pack is imported.
--   Models.preload(tier)
--        starts to download what that tier's bridges and the surprises (client/Training/RaceSurprises) need. Returns at once.

local ContentProvider = game:GetService("ContentProvider")

local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Bridges = require(script.Parent.Bridges)
local Themes = require(script.Parent.RaceThemes)

local Models = {}

local M = Enum.Material
local rgb = Color3.fromRGB
local WOOD, BARK, HAY, DIRT, WHITE = rgb(176, 128, 86), rgb(120, 86, 64), rgb(240, 206, 120), rgb(140, 100, 70), rgb(244, 240, 230)

type Maker = (box: (Vector3, Vector3, Color3, Enum.Material?, string?) -> Part, disc: (number, number, Vector3, Color3) -> Part) -> ()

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
	ArchSpeed = arch(21, 13),
	Hurdle = function(box)
		for _, x in { -2.25, 2.25 } do
			box(Vector3.new(0.35, 2, 1.4), Vector3.new(x, 1, 0), WHITE)
		end
		box(Vector3.new(5, 0.5, 0.5), Vector3.new(0, 1.45, 0), rgb(214, 90, 70))
	end,
	Bale = function(box)
		-- Clearly taller than a jump (RaceGame's JUMP_HEIGHT), with a red board across.
		box(Vector3.new(4.4, 4.5, 2.4), Vector3.new(0, 2.25, 0), HAY)
		box(Vector3.new(3.6, 2.1, 2.2), Vector3.new(0, 5.55, 0), HAY)
		box(Vector3.new(4.2, 1, 0.2), Vector3.new(0, 3.2, -1.35), rgb(222, 56, 46))
	end,
	Mud = function(_, disc)
		disc(4.8, 0.12, Vector3.new(0, 0.06, 0), rgb(110, 78, 56))
	end,
	Corn = function(_, disc)
		disc(1.2, 2.6, Vector3.new(0, 1.9, 0), rgb(252, 204, 84))
		disc(1.5, 0.9, Vector3.new(0, 0.9, 0), rgb(130, 184, 84))
	end,
	Roller = function(_, disc)
		disc(3.8, 3.8, Vector3.new(0, 1.9, 0), BARK)
	end,
	Peak = function(_, disc)
		disc(3, 1.4, Vector3.new(0, 0.7, 0), DIRT)
		disc(1.6, 1.8, Vector3.new(0, 2.2, 0), DIRT)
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

local FARM = { Boost = "Corn", Arch = "ArchSpeed" }
local STANDIN = { Boost = "Corn", Arch = "ArchSpeed", Roller = "Roller", DecorA = "Peak", DecorB = "Peak" }

function Models.race(tier: number, piece: string, cframe: CFrame, parent: Instance?): Model?
	local theme = Themes[tier]
	local template = Assets.get("World1", "W1_Race_" .. theme.key .. "_" .. piece)
	local bridge = string.sub(piece, 1, 6) == "Bridge"
	local model: Model
	if bridge then
		if not template then
			return nil
		end
		model = Assets.spawn(template, cframe * CFrame.Angles(0, math.pi, 0), nil, nil)
	elseif tier == 1 then
		if string.sub(piece, 1, 5) == "Decor" then
			return nil
		end
		model = Models.spawn(FARM[piece] or piece, cframe, nil, nil)
	elseif template then
		model = Assets.spawn(template, cframe * CFrame.Angles(0, math.pi, 0), nil, nil)
	else
		model = Models.spawn(STANDIN[piece] or piece, cframe, if piece == "DecorA" then 2.2 else 1, nil)
		for _, d in model:GetDescendants() do
			if d:IsA("BasePart") and piece ~= "Boost" then
				d.Color = theme.tint:Lerp(d.Color, 0.3)
			end
		end
	end
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide = false
			d.CanTouch = false
			if d.Name == "Glow" and (bridge or tier > 1) then
				local skin = d:FindFirstChildOfClass("SurfaceAppearance")
				if skin then
					skin:Destroy()
				end
				if d:IsA("MeshPart") then
					d.TextureID = ""
				end
				d.Material = M.Neon
				d.Color = theme.glow
				d.CastShadow = false
			end
		end
	end
	-- Imported or not, moving it later puts its base where the new pivot is.
	model.PrimaryPart = nil
	model.WorldPivot = cframe
	model.Parent = parent
	return model
end

function Models.bridge(tier: number, name: string, cframe: CFrame, parent: Instance?): Model?
	local template = Assets.get("World1", name)
	if not template then
		return nil
	end
	-- It has the farm's materials. The others' come on a tile, on which all of them fit.
	local tile = if tier > 1 then Assets.get("World1", "W1_Race_" .. Themes[tier].key .. "_BridgeSkin") else nil
	local from = tile and (if tile:IsA("MeshPart") then tile else tile:FindFirstChildWhichIsA("MeshPart", true)) :: MeshPart?
	local model = Assets.spawn(template, cframe * CFrame.Angles(0, math.pi, 0), nil, parent)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide, d.CanTouch, d.CanQuery = false, false, false
			if from and d:IsA("MeshPart") then
				local old, new = d:FindFirstChildOfClass("SurfaceAppearance"), from:FindFirstChildOfClass("SurfaceAppearance")
				if old then
					old:Destroy()
				end
				if new then
					new:Clone().Parent = d
				end
				d.TextureID = from.TextureID
			end
		end
	end
	return model
end

local ON_BRIDGES = { "BridgeSkin", "BridgeBoards", "BridgeGate", "BridgeTop", "BridgeLine", "BridgeGantry", "BridgeSwing" }
local SURPRISES = { "Tornado", "SignStampede", "SignTornado", "PlankA", "PlankB", "Splinters", "BoltA", "BoltB", "Crawl" }

-- Nothing in the village has these textures, and a bridge is grey until its own is there.
function Models.preload(tier: number)
	local wanted: { Instance } = {}
	for _, piece in ON_BRIDGES do
		local template = Assets.get("World1", "W1_Race_" .. Themes[tier].key .. "_" .. piece)
		if template then
			table.insert(wanted, template)
		end
	end
	for _, name in SURPRISES do -- all of them are on one picture
		local template = Assets.get("World1", "W1_Race_Surprise_" .. name)
		if template then
			table.insert(wanted, template)
		end
	end
	if tier == 1 then -- the farm's is on the bridges themselves
		for _, bridge in Bridges.LIST do
			local template = Assets.get("World1", bridge.model)
			if template then
				table.insert(wanted, template)
			end
		end
	end
	if #wanted > 0 then
		task.spawn(function()
			pcall(ContentProvider.PreloadAsync, ContentProvider, wanted)
		end)
	end
end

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
