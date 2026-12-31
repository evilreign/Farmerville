-- NewItemsService: what each player hasn't seen in their inventory yet (Shared/NewItems.luau).
-- The services that give something mark it there; this one tells the client, and forgets it again.
--
--   NewItemsService.start()
--
-- Request NewItemsSeen { refs = { ref, ... } }: the inventory shows these now.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local NewItems = require(ReplicatedStorage.Shared.NewItems)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local NewItemsService = {}

function NewItemsService.start()
	Net.register("NewItemsSeen", function(player, payload)
		if type(payload.refs) ~= "table" then
			return Net.fail("Bad request.")
		end
		local data = PlayerData.get(player)
		for _, ref in payload.refs do
			if type(ref) == "string" then
				data.newItems[ref] = nil
			end
		end
		return { ok = true }
	end)
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		NewItems.prune(data)
		state.newItems = data.newItems
	end)
end

return NewItemsService
