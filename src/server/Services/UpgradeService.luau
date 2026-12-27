-- UpgradeService: buying buckets, wells, lassos and boots
-- (Shared/Config/Upgrades.luau). Land and barn tiers are PlotService's:
-- they come with a rebirth, or are bought (Progression.BY_REBIRTH). A rebirth is
-- LevelService's.
--
-- Request: BuyUpgrade { id, tier } -> { tier }
--   tier is the one the player was shown, so a double click or an old window
--   can't buy the one after it as well.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Upgrades = require(ReplicatedStorage.Shared.Config.Upgrades)

local LevelService = require(script.Parent.LevelService)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local WaterService = require(script.Parent.WaterService)
local WornGearService = require(script.Parent.WornGearService)

local UpgradeService = {}

local function tierOf(data: any, id: string): number
	return if id == "bucket" then data.bucket.tier else data.upgrades[id]
end

local function buy(player: any, payload: any): any
	local id = Net.check.string(payload.id, 16)
	local line = id and Upgrades.BY_ID[id]
	if not line or line.shop == "none" then
		return Net.fail("That upgrade doesn't exist.")
	end
	local data = PlayerData.get(player)
	local nextTier = tierOf(data, line.id) + 1
	local info = line.tiers[nextTier]
	if not info then
		return Net.fail("You already have the best one.")
	end
	if payload.tier ~= nextTier then
		return Net.fail("The shop has changed. Take another look.")
	end
	if data.coins < info.cost then
		return Net.needCoins(info.cost - data.coins)
	end
	data.coins -= info.cost
	if line.id == "bucket" then
		WaterService.setBucketTier(player, nextTier)
	else
		data.upgrades[line.id] = nextTier
		if line.id == "well" then
			WaterService.refreshWell(player)
		elseif line.shop == "training" then
			WornGearService.refresh(player)
		end
	end
	return { ok = true, tier = nextTier } -- Net saves and pushes the new state
end

function UpgradeService.start()
	Net.register("BuyUpgrade", buy)
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		state.upgrades = {}
		for _, line in Upgrades.LINES do
			state.upgrades[line.id] = tierOf(data, line.id)
		end
	end)
	-- Lassos and boots: more XP from training.
	LevelService.addTrainingBoost(function(player, stat)
		local data = PlayerData.get(player)
		local boost = 1
		for _, line in Upgrades.LINES do
			if data and line.stat == stat then
				boost *= line.tiers[tierOf(data, line.id)].value
			end
		end
		return boost
	end)
	-- How far a player's tiers train them, and what to buy after that.
	LevelService.setReach(function(player, stat, level)
		local data = PlayerData.get(player)
		if not data then
			return math.huge, nil
		end
		return Upgrades.reach(data.upgrades, stat), Upgrades.slowAdvice(data.upgrades, stat, level)
	end)
end

return UpgradeService
