-- Tells you when a Roblox friend in your server goes to another world: their picture, and where to.
--   FriendTravel.start(player)
-- The worlds are places of their own (server PlaceTravel), so a trip is leaving this server with the
-- ChangingPlace attribute on. Somebody who only leaves the game doesn't have it.
-- Check: lune run tests/friend_travel/check.luau
local Players = game:GetService("Players")

local Worlds = require(game:GetService("ReplicatedStorage").Shared.Config.Worlds)
local Notifications = require(script.Parent.Notifications)

local FriendTravel = {}

local CHANGING = "ChangingPlace" -- server PlaceTravel.ATTRIBUTE

function FriendTravel.start(player: Player)
	Players.PlayerRemoving:Connect(function(other)
		local worldId = other:GetAttribute(CHANGING)
		local world = if type(worldId) == "number" then Worlds.get(worldId) else nil
		if other == player or not world or player:GetAttribute(CHANGING) then
			return -- on your own way out there is nobody to tell
		end
		-- Asking Roblox takes a moment, and by then they are gone.
		local name, userId = other.DisplayName, other.UserId
		local ok, friends = pcall(function()
			return player:IsFriendsWithAsync(userId)
		end)
		if ok and friends then
			local went = if worldId == Worlds.HOME then "went back to" else "went to"
			Notifications.person(userId, string.format("Your friend %s %s %s!", name, went, world.name))
		end
	end)
end

return FriendTravel
