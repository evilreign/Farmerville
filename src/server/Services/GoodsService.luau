-- GoodsService: what players have collected from their animals, and the good
-- they hold in their hand.
--
--   GoodsService.start()
--   GoodsService.load(player)             after PlayerData.load
--   GoodsService.count(player, key)       -> number
--   GoodsService.add(player, key, n)      -> boolean, false for a bad key or amount
--   GoodsService.take(player, key, n)     -> boolean, false (and nothing taken) without that many
--
-- None of these yield or push the state: a Request handler that returns ok
-- does that already (Net.dispatch), anything else calls Net.pushState itself.
-- Keys and the list of goods are in Shared/Config/Goods.luau. Collecting from
-- an animal is FarmAnimalService's CollectGood.
--
-- Request: HoldGood { key? }   puts one in the hand; without a key, puts it away
--
-- The Player attribute HeldGood is the key of the good really in their hand:
-- nil while it is in the backpack, and once they have none left.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Goods = require(Shared.Config.Goods)
local Good = require(Shared.Models.Good)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local GoodsService = {}

function GoodsService.count(player: any, key: string): number
	local data = PlayerData.get(player)
	return data and data.goods[key] or 0
end

local function wholeAmount(n: any): boolean
	return Net.check.int(n, 1, 1e9) ~= nil
end

function GoodsService.add(player: any, key: string, n: number): boolean
	local data = PlayerData.get(player)
	if not data or not Goods.parse(key) or not wholeAmount(n) then
		return false
	end
	data.goods[key] = (data.goods[key] or 0) + n
	data.goodsAt[key] = os.time()
	PlayerData.markDirty(player)
	return true
end

-- The good's Tool, in the hand or the backpack.
local function findTool(player: any): Tool?
	for _, place in { player.Character or false, player:FindFirstChildOfClass("Backpack") or false } do
		if place then
			for _, child in (place :: Instance):GetChildren() do
				if child:IsA("Tool") and child:GetAttribute("FV_Good") then
					return child
				end
			end
		end
	end
	return nil
end

local function removeTool(player: any)
	player:SetAttribute("HeldGood", nil)
	local tool = findTool(player)
	while tool do
		tool:Destroy()
		tool = findTool(player)
	end
end

function GoodsService.take(player: any, key: string, n: number): boolean
	local data = PlayerData.get(player)
	if not data or not Goods.parse(key) or not wholeAmount(n) then
		return false
	end
	local left = (data.goods[key] or 0) - n
	if left < 0 then
		return false
	end
	data.goods[key] = if left > 0 then left else nil
	if left == 0 then
		data.goodsAt[key] = nil
	end
	PlayerData.markDirty(player)
	if left == 0 then
		local tool = findTool(player)
		if tool and tool:GetAttribute("FV_Good") == key then
			removeTool(player)
		end
	end
	return true
end

local function hold(player: any, payload: any): any
	if payload.key == nil then
		removeTool(player)
		return { ok = true, noStateChange = true }
	end
	local key = Net.check.string(payload.key)
	if not key or not Goods.parse(key) or GoodsService.count(player, key) < 1 then
		return Net.fail("You don't have any of those.")
	end
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local backpack = player:FindFirstChildOfClass("Backpack")
	if not humanoid or humanoid.Health <= 0 or not backpack then
		return Net.fail("You can't hold anything right now.")
	end
	removeTool(player)
	local tool = Good.tool(key)
	tool.AncestryChanged:Connect(function()
		-- A tool that was swapped for another must not speak for the new one.
		if findTool(player) == tool then
			player:SetAttribute("HeldGood", if tool.Parent == player.Character then key else nil)
		end
	end)
	tool.Parent = backpack
	humanoid:EquipTool(tool)
	return { ok = true, noStateChange = true }
end

function GoodsService.load(player: any)
	player.CharacterAdded:Connect(function()
		player:SetAttribute("HeldGood", nil) -- tools don't survive a respawn
	end)
end

function GoodsService.start()
	Net.register("HoldGood", hold)
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		state.goods = if data then data.goods else {}
		state.goodsAt = if data then data.goodsAt else {}
	end)
end

return GoodsService
