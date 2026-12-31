-- What came into a player's inventory since they last looked at it: the red number on the
-- Inventory button and on its tabs, and "New" on the cards.
--   NewItems.mark(data, ref)     it was bought, collected, caught, unpacked, given or traded
--   NewItems.prune(data)         forgets what is no longer in the inventory
--   NewItems.clean(raw) -> Refs  only what is real, for a save
--
-- data: a PlayerData. It is kept there, so that it also survives a trip to another place.
-- ref: as in the numbered bar (Config/Hotbar.luau): "item/", "crate/", "good/" or "animal/" and
-- which one. Things a player takes back from their own farm are not new, so nothing marks those.
-- Check: lune run tests/new_items/check.luau
local Hotbar = require(script.Parent.Config.Hotbar)

local NewItems = {}

export type Refs = { [string]: boolean }

function NewItems.mark(data: any, ref: string)
	data.newItems = data.newItems or {}
	data.newItems[ref] = true
end

function NewItems.prune(data: any)
	local bagged = {}
	for _, animal in data.animals do
		if not animal.placed then
			bagged[animal.uid] = true
		end
	end
	for ref in table.clone(data.newItems) do
		local kind, id = Hotbar.split(ref)
		local pile = if kind == "item" then data.inventory elseif kind == "crate" then data.crates elseif kind == "good" then data.goods else nil
		local there = if pile then (pile[id] or 0) > 0 else kind == "animal" and bagged[id] == true
		if not there then
			data.newItems[ref] = nil
		end
	end
end

function NewItems.clean(raw: any): Refs
	local out: Refs = {}
	for ref in if type(raw) == "table" then raw else {} do
		local kind, id = Hotbar.split(ref)
		if kind and id ~= "" then
			out[ref] = true
		end
	end
	return out
end

return NewItems
