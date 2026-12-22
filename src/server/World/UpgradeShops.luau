-- UpgradeShops.luau
-- Builds the upgrade shop (Juniper) and the training shop (Dusty) on the grass
-- beside the market. What they sell is in Shared/Config/Upgrades.luau.
--
--   UpgradeShops.build(world)   called by WorldBuilder
--   UpgradeShops.ensure()       server start: adds them to an older baked world
--
-- Models come from Blender (assets/blender/upgrade_shops.py, imported as
-- FarmPack_Shops). Until then simple part-built stand-ins take their place.
--
-- Output, in the Folder World.UpgradeShops:
--   Shop_<id>     the stall
--   Keeper_<id>   the shopkeeper; ProximityPrompt "UpgradeShopPrompt" on
--                 HumanoidRootPart with the attribute UpgradeShop = <id>
--                 (client App.luau opens the window)

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Build = require(Shared.Util.Build)
local Upgrades = require(Shared.Config.Upgrades)
local WorldLayout = require(Shared.Config.WorldLayout)
local Booth = require(script.Parent.Booth)

local UpgradeShops = {}

local FLOOR = 0.4
local LAMPLIGHT = Color3.fromRGB(255, 214, 150)
local SIGN_TEXT = Color3.fromRGB(46, 66, 52)

local SPOTS = {
	upgrades = WorldLayout.UPGRADE_SHOP_CFRAME,
	training = WorldLayout.TRAINING_SHOP_CFRAME,
}

-- Slow gold sparkles over the rebirth sun.
local function sparkle(emblem: BasePart)
	local e = Instance.new("ParticleEmitter")
	e.Name = "SunSparkles"
	e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	e.LightEmission = 1
	e.LightInfluence = 0
	e.Color = ColorSequence.new(Color3.fromRGB(255, 240, 170), Color3.fromRGB(255, 190, 80))
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.3, 0.4), NumberSequenceKeypoint.new(1, 0) })
	e.Lifetime = NumberRange.new(1.5, 2.5)
	e.Speed = NumberRange.new(0.5, 1.5)
	e.Rotation = NumberRange.new(0, 360)
	e.Rate = 6
	e.Parent = emblem
end

local function buildShop(shop: Upgrades.Shop, spot: CFrame, parent: Instance)
	local cf = Booth.onGround(spot, 6)
	local stall = Booth.spawnAsset("Stalls", shop.stall, cf, "Frame", "Sign")
		or Booth.partStall(cf, shop.stall, { width = 14, floor = FLOOR, main = Color3.fromRGB(158, 108, 70), stripe = shop.accent, trim = Color3.fromRGB(232, 190, 98) })
	stall.Name = "Shop_" .. shop.id
	stall:SetAttribute("FV_Object", true)
	stall:SetAttribute("FV_NoSnap", true)
	local sign = stall:FindFirstChild("Sign", true)
	if sign and sign:IsA("BasePart") then
		Booth.writeOn(sign, shop.title, SIGN_TEXT)
	end
	local glass = stall:FindFirstChild("Glass", true)
	if glass and glass:IsA("BasePart") then
		Build.light(glass, "Point", { Color = LAMPLIGHT, Range = 18, Brightness = 1, Shadows = false })
	end
	local emblem = stall:FindFirstChild("Emblem", true)
	if emblem and emblem:IsA("BasePart") then
		sparkle(emblem)
	end
	stall.Parent = parent

	local floor = cf * CFrame.new(0, FLOOR, 0.9)
	local keeper = Booth.spawnAsset("NPCs", shop.npc, floor, "Body", "Held") or Booth.partKeeper(floor, shop.npc, shop.outfit)
	keeper.Name = "Keeper_" .. shop.id
	keeper:SetAttribute("FV_Object", true)
	keeper:SetAttribute("FV_NoSnap", true)
	local root = keeper:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root then
		root = Booth.ghost("HumanoidRootPart", Vector3.new(2, 2, 1), floor * CFrame.new(0, 3, 0), keeper)
	end
	Booth.nameTag(root :: BasePart, shop.npcName, shop.title, 4.2, 7)
	local prompt = Booth.prompt(root :: BasePart, "UpgradeShopPrompt", "Shop", shop.title, 13)
	prompt:SetAttribute("UpgradeShop", shop.id)
	keeper.Parent = parent
end

function UpgradeShops.build(world: Instance): Folder
	local folder = Build.folder("UpgradeShops", world)
	for id, shop in Upgrades.SHOPS do
		buildShop(shop, SPOTS[id], folder)
	end
	return folder
end

function UpgradeShops.ensure()
	local world = Workspace:FindFirstChild("World") or Workspace
	if not world:FindFirstChild("UpgradeShops") then
		UpgradeShops.build(world)
	end
end

return UpgradeShops
