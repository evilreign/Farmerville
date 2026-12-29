-- SettingsService: keeps what each player chose in the settings menu (Config/Settings.luau).
--
--   SettingsService.start()
--
-- Request SaveSettings { settings }: all of them, as they are now.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Settings = require(ReplicatedStorage.Shared.Config.Settings)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local SettingsService = {}

Net.register("SaveSettings", function(player, payload)
	if type(payload.settings) ~= "table" then
		return { ok = false, error = "Those aren't settings." }
	end
	PlayerData.get(player).settings = Settings.clean(payload.settings)
	return { ok = true }
end)

function SettingsService.start()
	Net.addStateProvider(function(player, state)
		state.settings = PlayerData.get(player).settings
	end)
end

return SettingsService
