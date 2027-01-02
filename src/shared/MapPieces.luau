--!strict
-- The pieces an admin can add to the map in the game (client/Build/MapMode.luau, server/LiveMap.luau):
-- decorations for the market, made by assets/blender/market_decor.py and kept in Assets/Props.
-- To offer another model from Assets/Props, add a line to the list.
--
--   MapPieces.GROUPS                       { title, pieces = { { asset, name } } }, in the order of the window
--   MapPieces.nameOf(asset) -> string?     nil: it isn't one of them
--   MapPieces.build(asset) -> Model?       a new one, in no place yet, with its pivot under its middle.
--                                          nil: it isn't one of them, or not in this game yet

local CollectionService = game:GetService("CollectionService")

local Assets = require(script.Parent.Util.Assets)

local MapPieces = {}

export type Piece = { asset: string, name: string }

MapPieces.GROUPS = {
	{
		title = "To put things on",
		pieces = {
			{ asset = "Prop_Mkt_Table", name = "Market table" },
			{ asset = "Prop_Mkt_Counter", name = "Shop counter" },
			{ asset = "Prop_Mkt_Steps", name = "Display steps" },
			{ asset = "Prop_Mkt_Shelf", name = "Shelf" },
			{ asset = "Prop_Mkt_BarrelTable", name = "Barrel table" },
			{ asset = "Prop_Mkt_Pallets", name = "Pallets" },
			{ asset = "Prop_Mkt_Picnic", name = "Picnic table" },
		},
	},
	{
		title = "Big things",
		pieces = {
			{ asset = "Prop_Mkt_FlowerCart", name = "Flower cart" },
			{ asset = "Prop_Mkt_Clock", name = "Market clock" },
			{ asset = "Prop_Mkt_Scarecrow", name = "Scarecrow" },
			{ asset = "Prop_Mkt_Lemonade", name = "Lemonade stand" },
			{ asset = "Prop_Mkt_ChalkSign", name = "Chalk sign" },
			{ asset = "Prop_Mkt_FlowerArch", name = "Flower arch" },
			{ asset = "Prop_Mkt_Pump", name = "Water pump" },
			{ asset = "Prop_Mkt_WheelBed", name = "Wheel flower bed" },
			{ asset = "Prop_Mkt_HaySofa", name = "Hay bale sofa" },
			{ asset = "Prop_Mkt_Lantern", name = "Lantern" },
			{ asset = "Prop_Mkt_PrizePumpkin", name = "Prize pumpkin" },
		},
	},
	{
		title = "Small things, for on a table",
		pieces = {
			{ asset = "Prop_Mkt_Scale", name = "Scale" },
			{ asset = "Prop_Mkt_Pie", name = "Pie" },
			{ asset = "Prop_Mkt_Flowers", name = "Flowers" },
			{ asset = "Prop_Mkt_Cheese", name = "Cheese" },
			{ asset = "Prop_Mkt_Honey", name = "Honey" },
		},
	},
} :: { { title: string, pieces: { Piece } } }

local GLOW = Color3.fromRGB(255, 214, 140)

local names: { [string]: string } = {}
for _, group in MapPieces.GROUPS do
	for _, piece in group.pieces do
		names[piece.asset] = piece.name
	end
end

function MapPieces.nameOf(asset: any): string?
	return if type(asset) == "string" then names[asset] else nil
end

function MapPieces.build(asset: any): Model?
	local template = if MapPieces.nameOf(asset) then Assets.get("Props", asset) else nil
	if not template then
		return nil
	end
	local model = Assets.spawn(template, CFrame.identity)
	for _, d in model:GetDescendants() do
		if not d:IsA("BasePart") then
			continue
		elseif d.Name == "Soft" then
			d.CanCollide = false -- leaves, petals and straw
		elseif d.Name == "Glow" then
			d.Color = GLOW
			d.Material = Enum.Material.Neon
			local light = Instance.new("PointLight")
			light.Color = GLOW
			light.Range = 18
			light.Brightness = 0
			light.Shadows = false
			light:SetAttribute("NightBrightness", 1.2) -- client/DayNight.luau
			CollectionService:AddTag(light, "NightLight")
			light.Parent = d
		end
	end
	return model
end

return MapPieces
