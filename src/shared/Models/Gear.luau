--!strict
-- What the shops show for each tier in Config/Upgrades.luau.
--   Gear.build(lineId, tier) -> Model, standing at the origin
--   Gear.COLORS.lasso / .boots       their main colour by tier
-- Boots on a player are WornBoots.luau; a lasso in use is client Chase/RopeMesh.luau.
-- Lassos, boots and buckets are Blender meshes. Until they are imported, and
-- for the pasture (which grows from the grass and flower assets), a simple
-- model is built from parts.

local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Water = require(Shared.Config.Water)

local Gear = {}

local rgb = Color3.fromRGB

-- Stand-in colours, by tier.
local LASSO = { rgb(196, 160, 108), rgb(222, 170, 90), rgb(160, 82, 60), rgb(112, 70, 44), rgb(196, 204, 214), rgb(240, 192, 72) }
local BOOTS = { rgb(150, 150, 156), rgb(74, 130, 84), rgb(150, 112, 72), rgb(128, 72, 42), rgb(74, 62, 66), rgb(240, 192, 72) }
Gear.COLORS = { lasso = LASSO, boots = BOOTS }
local MEADOW = { rgb(134, 168, 92), rgb(112, 170, 84), rgb(98, 172, 82), rgb(82, 168, 76), rgb(170, 178, 72) }
local BLOOMS = { rgb(246, 246, 240), rgb(236, 150, 180), rgb(250, 206, 84), rgb(160, 120, 210) }

local function lasso(model: Model, tier: number)
	for ring = 0, 2 do
		local r = 1 - ring * 0.12
		for i = 0, 15 do
			local a, b = i * math.pi / 8, (i + 1) * math.pi / 8
			local y = 0.12 + ring * 0.2
			Build.cylinderBetween(Vector3.new(math.cos(a) * r, y, math.sin(a) * r), Vector3.new(math.cos(b) * r, y, math.sin(b) * r), 0.2, { Name = "Rope", Color = LASSO[tier], Parent = model })
		end
	end
end

local function boots(model: Model, tier: number)
	for _, x in { -0.5, 0.5 } do
		Build.part({ Name = "Sole", Size = Vector3.new(0.75, 0.15, 1.7), CFrame = CFrame.new(x, 0.075, 0), Color = rgb(70, 52, 42), Parent = model })
		Build.part({ Name = "Foot", Size = Vector3.new(0.7, 0.5, 1.6), CFrame = CFrame.new(x, 0.4, 0), Color = BOOTS[tier], Parent = model })
		Build.part({ Name = "Shaft", Size = Vector3.new(0.7, if tier == 1 then 0.3 else 1.2, 0.75), CFrame = CFrame.new(x, if tier == 1 then 0.8 else 1.25, -0.4), Color = BOOTS[tier], Parent = model })
	end
end

local function bucket(model: Model, tier: number)
	Build.cylinder({ Name = "Pail", Height = 1.2, Diameter = 1.2, CFrame = CFrame.new(0, 0.6, 0), Color = Water.BUCKETS[tier].color, Parent = model })
end

-- A square of meadow with more growing on it at each tier.
local function pasture(model: Model, tier: number)
	local rng = Random.new(tier)
	Build.part({ Name = "Soil", Size = Vector3.new(10, 0.8, 10), CFrame = CFrame.new(0, 0.4, 0), Color = rgb(128, 92, 62), Material = Enum.Material.Ground, Parent = model })
	Build.part({ Name = "Turf", Size = Vector3.new(10, 0.3, 10), CFrame = CFrame.new(0, 0.95, 0), Color = MEADOW[tier], Material = Enum.Material.Grass, Parent = model })
	local function spot(): Vector3
		return Vector3.new(rng:NextNumber(-4, 4), 1.1, rng:NextNumber(-4, 4))
	end
	for _ = 1, 4 + tier * 4 do
		if not Assets.place("Grass", rng, spot(), { height = rng:NextNumber(0.9, 1.1 + tier * 0.25), parent = model }) then
			Build.part({ Name = "Tuft", Size = Vector3.new(0.3, 0.8, 0.3), CFrame = CFrame.new(spot() + Vector3.yAxis * 0.4), Color = MEADOW[tier], Parent = model })
		end
	end
	for _ = 1, (tier - 1) * 4 do
		if not Assets.place("Flowers", rng, spot(), { height = rng:NextNumber(1.1, 1.7), parent = model }) then
			Build.ball({ Name = "Bloom", Size = Vector3.one * 0.5, CFrame = CFrame.new(spot() + Vector3.yAxis * 0.7), Color = BLOOMS[rng:NextInteger(1, #BLOOMS)], Parent = model })
		end
	end
	Build.root(model, Vector3.new(10, 3, 10))
end

local STANDINS: { [string]: (Model, number) -> () } = { lasso = lasso, boots = boots, bucket = bucket, pasture = pasture }

local function template(lineId: string, tier: number): Instance?
	if lineId == "lasso" then
		return Assets.get("Gear", "Gear_Lasso_" .. tier)
	elseif lineId == "boots" then
		return Assets.get("Gear", "Gear_Boots_" .. tier)
	elseif lineId == "bucket" then
		return Assets.get("Water", Water.BUCKETS[tier].asset)
	end
	return nil
end

function Gear.build(lineId: string, tier: number): Model
	local asset = template(lineId, tier)
	if asset then
		return Assets.spawn(asset, CFrame.new(), nil, nil)
	end
	local model = Build.model("Gear_" .. lineId)
	STANDINS[lineId](model, tier)
	return model
end

return Gear
