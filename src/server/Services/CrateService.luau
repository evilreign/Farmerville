-- CrateService: the crates a player has bought from Diana and not opened yet: carrying one
-- and opening it.
--
--   CrateService.start()
--   CrateService.load(player)              after PlayerData.load
--   CrateService.give(player, crateId)     one more, put in their arms if they can hold it
--   CrateService.rollCrate(crate, rng) -> Odd
--
-- They are in the save as data.crates, apart from the inventory, so they can't be placed or
-- traded. What is inside is picked here, the moment it is opened: the crate goes and the item
-- comes in one step, so nobody loses anything by leaving halfway. What players see after that
-- is only a show (client/CrateShow.luau), sent to everybody near.
--
-- Requests:
--   HoldCrate { crateId? }   puts one in their arms; without an id, puts it away
--   OpenCrate { crateId }    opens one in front of them. Gives one of one item
--
-- The Player attribute HeldCrate is the crate really in their arms.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Catalog = require(Shared.Config.Catalog)
local CrateTool = require(Shared.Models.CrateTool)

local CrateSpot = require(script.Parent.CrateSpot)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local CrateService = {}

local SEEN_FROM = 140 -- studs: players this near see it open

local rng = Random.new()

function CrateService.rollCrate(crate: Catalog.Crate, random: Random): Catalog.Odd
	local odds = Catalog.crateOdds(crate)
	local pick = random:NextNumber()
	for _, odd in odds do
		pick -= odd.chance
		if pick < 0 then
			return odd
		end
	end
	return odds[1] -- only through rounding
end

-------------------------------------------------------------------------------
-- In the arms
-------------------------------------------------------------------------------
local function findTool(player: any): Tool?
	for _, place in { player.Character or false, player:FindFirstChildOfClass("Backpack") or false } do
		if place then
			for _, child in (place :: Instance):GetChildren() do
				if child:IsA("Tool") and child:GetAttribute("FV_Crate") then
					return child
				end
			end
		end
	end
	return nil
end

local function removeTool(player: any)
	player:SetAttribute("HeldCrate", nil)
	local tool = findTool(player)
	while tool do
		tool:Destroy()
		tool = findTool(player)
	end
end

local function hold(player: any, crateId: string): boolean
	local data = PlayerData.get(player)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local backpack = player:FindFirstChildOfClass("Backpack")
	if not data or not data.crates[crateId] or not humanoid or humanoid.Health <= 0 or not backpack or player:GetAttribute("InMinigame") then
		return false
	end
	local tool = findTool(player)
	if not tool or tool:GetAttribute("FV_Crate") ~= crateId then
		removeTool(player)
		tool = CrateTool.build(crateId, character)
		local new = tool :: Tool
		new.AncestryChanged:Connect(function()
			-- A crate that was swapped for another must not speak for the new one.
			if findTool(player) == new then
				player:SetAttribute("HeldCrate", if new.Parent == player.Character then crateId else nil)
			end
		end)
		new.Parent = backpack
	end
	if (tool :: Tool).Parent ~= character then
		humanoid:EquipTool(tool)
	end
	return true
end

function CrateService.give(player: any, crateId: string)
	local data = PlayerData.get(player)
	data.crates[crateId] = (data.crates[crateId] or 0) + 1
	PlayerData.markDirty(player)
	hold(player, crateId)
end

-------------------------------------------------------------------------------
-- Opening
-------------------------------------------------------------------------------
local function open(player: any, payload: any): any
	local crateId = Net.check.string(payload.crateId)
	local crate = crateId and Catalog.CRATES_BY_ID[crateId]
	local data = PlayerData.get(player)
	if not crate or not data.crates[crate.id] then
		return Net.fail("You don't have that crate.")
	end
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not humanoid or humanoid.Health <= 0 or not root or player:GetAttribute("InMinigame") then
		return Net.fail("You can't open a crate right now.")
	end

	local item = CrateService.rollCrate(crate, rng).item
	local left = data.crates[crate.id] - 1
	data.crates[crate.id] = if left > 0 then left else nil
	data.inventory[item.id] = (data.inventory[item.id] or 0) + 1

	removeTool(player) -- it falls to the ground now
	local info = { userId = player.UserId, crateId = crate.id, itemId = item.id, at = CrateSpot.find(character) }
	Net.fireCrate(player, info)
	for _, other in Players:GetPlayers() do
		local otherRoot = other ~= player and other.Character and other.Character.PrimaryPart
		if otherRoot and (otherRoot.Position - info.at.Position).Magnitude < SEEN_FROM then
			Net.fireCrate(other, info)
		end
	end
	return { ok = true, itemId = item.id }
end

-------------------------------------------------------------------------------
-- Lifecycle
-------------------------------------------------------------------------------
function CrateService.load(player: any)
	player.CharacterAdded:Connect(function()
		player:SetAttribute("HeldCrate", nil) -- tools don't survive a respawn
	end)
end

function CrateService.start()
	Net.register("HoldCrate", function(player, payload)
		if payload.crateId == nil then
			removeTool(player)
			return { ok = true, noStateChange = true }
		end
		local id = Net.check.string(payload.crateId)
		if not id or not hold(player, id) then
			return Net.fail("You can't hold that right now.")
		end
		return { ok = true, noStateChange = true }
	end)
	Net.register("OpenCrate", open)
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		state.crates = if data then data.crates else {}
	end)
end

return CrateService
