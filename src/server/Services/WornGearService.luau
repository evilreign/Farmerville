-- WornGearService: other players can see what someone bought at Dusty's.
--
--   WornGearService.load(player)      once their data is loaded
--   WornGearService.refresh(player)   after they bought boots or a lasso
--
-- Boots are welded on here, so everyone sees them (Shared/Models/WornBoots.luau).
-- The lasso is drawn by each client (client Chase/RopeMesh.luau), from the player's
-- attribute LassoTier.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local WornBoots = require(ReplicatedStorage.Shared.Models.WornBoots)

local PlayerData = require(script.Parent.PlayerData)

local WornGearService = {}

local function dress(player: any, character: any)
	local data = PlayerData.get(player)
	if data and character and character == player.Character then
		WornBoots.dress(character, data.upgrades.boots)
	end
end

function WornGearService.refresh(player: any)
	local data = PlayerData.get(player)
	if data then
		player:SetAttribute("LassoTier", data.upgrades.lasso)
		dress(player, player.Character)
	end
end

function WornGearService.load(player: any)
	player.CharacterAdded:Connect(function(character)
		-- The legs may arrive after the character does.
		if character:WaitForChild("Humanoid", 10) then
			dress(player, character)
		end
	end)
	-- The avatar's look comes later and can bring new legs.
	player.CharacterAppearanceLoaded:Connect(function(character)
		dress(player, character)
	end)
	WornGearService.refresh(player)
end

return WornGearService
