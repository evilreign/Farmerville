-- HotbarService: which things a player keeps in the numbered bar (client UI/Hotbar.luau,
-- Shared/Config/Hotbar.luau). It is only a choice: what a slot does goes through the
-- same requests as the inventory's buttons, which check that the player has the thing.
--
-- Request: SetHotbar { slots = { ["1"] = ref, ... } }   all of them at once

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Hotbar = require(ReplicatedStorage.Shared.Config.Hotbar)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local HotbarService = {}

function HotbarService.start()
	Net.register("SetHotbar", function(player, payload)
		if type(payload.slots) ~= "table" then
			return Net.fail("Bad request.")
		end
		local data = PlayerData.get(player)
		data.hotbar = Hotbar.clean(payload.slots, function(uid)
			for _, animal in data.animals do
				if animal.uid == uid then
					return true
				end
			end
			return false
		end)
		return { ok = true }
	end)
	Net.addStateProvider(function(player, state)
		state.hotbar = PlayerData.get(player).hotbar
	end)
end

return HotbarService
