--!strict
-- What the shops show for each tier in Config/Upgrades.luau.
--   Gear.build(lineId, tier) -> Model, standing at the origin
--   Gear.COLORS.lasso / .boots       their main colour by tier
-- Boots on a player are WornBoots.luau; a lasso in use is client Chase/RopeMesh.luau.
-- All of them are Blender meshes. Until they are imported, a simple model is built
-- from parts.

local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Water = require(Shared.Config.Water)
local Well = require(script.Parent.Well)

local Gear = {}

local rgb = Color3.fromRGB

-- Stand-in colours, by tier.
local LASSO = { rgb(196, 160, 108), rgb(222, 170, 90), rgb(160, 82, 60), rgb(112, 70, 44), rgb(196, 204, 214), rgb(240, 192, 72), rgb(150, 208, 244), rgb(255, 122, 26), rgb(84, 82, 148), rgb(190, 214, 250), rgb(124, 62, 196) }
local BOOTS = { rgb(150, 150, 156), rgb(74, 130, 84), rgb(150, 112, 72), rgb(128, 72, 42), rgb(74, 62, 66), rgb(240, 192, 72), rgb(116, 188, 238), rgb(74, 54, 56), rgb(84, 82, 148), rgb(190, 214, 250), rgb(66, 38, 136) }
Gear.COLORS = { lasso = LASSO, boots = BOOTS }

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

local function well(model: Model, tier: number)
	Well.fromParts(model, Water.WELLS[tier])
end

local STANDINS: { [string]: (Model, number) -> () } = { lasso = lasso, boots = boots, bucket = bucket, well = well }

local function template(lineId: string, tier: number): Instance?
	if lineId == "lasso" then
		return Assets.get("Gear", "Gear_Lasso_" .. tier)
	elseif lineId == "boots" then
		return Assets.get("Gear", "Gear_Boots_" .. tier)
	elseif lineId == "bucket" then
		return Assets.get("Water", Water.BUCKETS[tier].asset)
	elseif lineId == "well" then
		return Assets.get("Water", Water.WELLS[tier].asset)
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
