-- TradingPost.luau
-- Hank's Trading Post beside the spawn: his stall, the order board and the
-- stand that shows off an item (docs/ORDERS.md).
--
--   TradingPost.build(world)   called by WorldBuilder
--   TradingPost.ensure()       server start: adds it to an older baked world
--
-- Models come from Blender (assets/blender/trading_post.py, imported as
-- FarmPack_Trading). Until then simple part-built stand-ins take their place.
--
-- Output, in the Folder World.TradingPost:
--   Stall_Trading, Trader, OrderBoard, ShowStand
--   The trader's HumanoidRootPart is tagged FV_Trader (OrderService checks the
--   distance to it). Prompts carry the attribute Trading = "trader" or "board"
--   (client UI/TradingUI.luau). The invisible part ShowSpot, tagged
--   FV_ShowSpot, is where each player's client puts the item they show off.

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Build = require(Shared.Util.Build)
local Orders = require(Shared.Config.Orders)
local WorldLayout = require(Shared.Config.WorldLayout)
local Booth = require(script.Parent.Booth)

local TradingPost = {}

local FLOOR = 0.4 -- the stall's deck
local BOARD_AT = CFrame.new(11, 0, -2.5) * CFrame.Angles(0, math.rad(14), 0)
local STAND_AT = CFrame.new(-10.6, 0, -3)
local STAND_TOP = 2.9 -- the top of Prop_ShowStand in trading_post.py

local SIGN_TEXT = Color3.fromRGB(64, 36, 14)
local TEAL = Color3.fromRGB(80, 160, 160)
local WOOD = Color3.fromRGB(164, 112, 70)
local WOOD_LIGHT = Color3.fromRGB(212, 166, 112)
local PAPER = Color3.fromRGB(246, 232, 204)

local function finish(model: Model, name: string, parent: Instance)
	model.Name = name
	model:SetAttribute("FV_Object", true)
	model:SetAttribute("FV_NoSnap", true)
	model.Parent = parent
end

-------------------------------------------------------------------------------
-- Stand-ins until the pack is imported
-------------------------------------------------------------------------------
local function partBoard(cf: CFrame): Model
	local model = Build.model("OrderBoard")
	for _, x in { -2.9, 2.9 } do
		Build.cylinder({ Name = "Post", Height = 7, Diameter = 0.5, CFrame = cf * CFrame.new(x, 3.5, 0), Color = WOOD, Material = Enum.Material.Wood, Parent = model })
	end
	model.PrimaryPart = Build.part({ Name = "Body", Size = Vector3.new(5.6, 4.2, 0.3), CFrame = cf * CFrame.new(0, 3.9, 0), Color = WOOD_LIGHT, Material = Enum.Material.Wood, Parent = model })
	Build.part({ Name = "Sign", Size = Vector3.new(4.6, 1, 0.3), CFrame = cf * CFrame.new(0, 6.7, -0.1), Color = PAPER, Material = Enum.Material.Wood, Parent = model })
	for i = 0, 5 do
		Build.part({ Name = "Notes", Size = Vector3.new(1.2, 1.4, 0.08), CFrame = cf * CFrame.new((i % 3 - 1) * 1.7, 3 + i // 3 * 1.9, -0.2), Color = PAPER, Parent = model, decor = true })
	end
	return model
end

local function partStand(cf: CFrame): Model
	local model = Build.model("ShowStand")
	model.PrimaryPart = Build.cylinder({ Name = "Body", Height = STAND_TOP - 0.3, Diameter = 2, CFrame = cf * CFrame.new(0, (STAND_TOP - 0.3) / 2, 0), Color = WOOD, Material = Enum.Material.Wood, Parent = model })
	Build.cylinder({ Name = "Cushion", Height = 0.3, Diameter = 2.3, CFrame = cf * CFrame.new(0, STAND_TOP - 0.15, 0), Color = TEAL, Material = Enum.Material.Fabric, Parent = model })
	return model
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------
function TradingPost.build(world: Instance): Folder
	local folder = Build.folder("TradingPost", world)
	local cf = Booth.onGround(WorldLayout.TRADING_POST_CFRAME, 6)
	local info = Orders.TRADER

	local stall = Booth.spawnAsset("Stalls", "Stall_Trading", cf, "Frame", "Sign")
		or Booth.partStall(cf, "Stall_Trading", { width = 14, floor = FLOOR, main = WOOD, stripe = TEAL, trim = WOOD_LIGHT })
	local sign = stall:FindFirstChild("Sign", true)
	if sign and sign:IsA("BasePart") then
		Booth.writeOn(sign, info.title, SIGN_TEXT)
	end
	local glass = stall:FindFirstChild("Glass", true)
	if glass and glass:IsA("BasePart") then
		Build.light(glass, "Point", { Color = Color3.fromRGB(255, 214, 150), Range = 18, Brightness = 1, Shadows = false })
	end
	finish(stall, "Stall_Trading", folder)

	local floor = cf * CFrame.new(0, FLOOR, 0.9)
	local trader = Booth.spawnAsset("NPCs", "NPC_Trading", floor, "Body", "Held") or Booth.partKeeper(floor, "NPC_Trading", info.outfit)
	local root = trader:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root then
		root = Booth.ghost("HumanoidRootPart", Vector3.new(2, 2, 1), floor * CFrame.new(0, 3, 0), trader)
	end
	Booth.nameTag(root :: BasePart, info.name, "Orders and selling", 4.2, 7)
	Booth.prompt(root :: BasePart, "TraderPrompt", "Talk", info.title, 13):SetAttribute("Trading", "trader");
	(root :: BasePart):AddTag("FV_Trader")
	finish(trader, "Trader", folder)

	local boardAt = Booth.onGround(cf * BOARD_AT, 2)
	local board = Booth.spawnAsset("Props", "Prop_OrderBoard", boardAt, "Body", "Notes") or partBoard(boardAt)
	local boardSign = board:FindFirstChild("Sign", true)
	if boardSign and boardSign:IsA("BasePart") then
		Booth.writeOn(boardSign, "Orders", SIGN_TEXT)
	end
	local reader = Booth.ghost("Reader", Vector3.new(4, 4, 1), boardAt * CFrame.new(0, 3.8, -0.8), board)
	Booth.prompt(reader, "BoardPrompt", "Read the orders", "Order board", 10):SetAttribute("Trading", "board")
	finish(board, "OrderBoard", folder)

	local standAt = Booth.onGround(cf * STAND_AT, 1)
	local stand = Booth.spawnAsset("Props", "Prop_ShowStand", standAt, "Body", "Plaque") or partStand(standAt)
	local spot = Booth.ghost("ShowSpot", Vector3.new(2, 0.2, 2), standAt * CFrame.new(0, STAND_TOP, 0), stand)
	spot:AddTag("FV_ShowSpot")
	finish(stand, "ShowStand", folder)
	return folder
end

function TradingPost.ensure()
	for _, trader in CollectionService:GetTagged("FV_Trader") do
		if trader:IsDescendantOf(Workspace) then
			return
		end
	end
	TradingPost.build(Workspace:FindFirstChild("World") or Workspace)
end

return TradingPost
