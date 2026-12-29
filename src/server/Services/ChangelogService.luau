-- ChangelogService: the newest version whose changes each player has seen (Config/Changelog.luau).
--
--   ChangelogService.start()
--
-- Request ChangelogSeen {}: the "What's new" menu is open, so it doesn't pop up again for this version.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Changelog = require(ReplicatedStorage.Shared.Config.Changelog)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local ChangelogService = {}

Net.register("ChangelogSeen", function(player)
	local data = PlayerData.get(player)
	data.changelogSeen = math.max(data.changelogSeen, Changelog.LATEST)
	return { ok = true }
end)

function ChangelogService.start()
	Net.addStateProvider(function(player, state)
		state.changelogSeen = PlayerData.get(player).changelogSeen
	end)
end

return ChangelogService
