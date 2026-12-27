-- The numbered bar at the bottom of the screen: what a player keeps in its slots.
--   Hotbar.SLOTS                   how many there are, keys 1 to 9
--   Hotbar.split(ref) -> kind, id  "item/fence_t1" -> "item", "fence_t1"; nil when it isn't one
--   Hotbar.clean(raw, owns?) -> { [string]: ref }   only what is real, each thing once
--
-- Slots are kept by the number as text ("1" to "9"), because a list with gaps can't be saved.
-- A slot only says which thing it is, never how many: the inventory knows that. So one
-- that ran out keeps its slot, and is there again once the player has more.
--   "hammer", "bucket"
--   "item/" .. item id, "crate/" .. crate id, "good/" .. key (Config/Goods), "animal/" .. uid
local Catalog = require(script.Parent.Catalog)
local Goods = require(script.Parent.Goods)

local Hotbar = {}

Hotbar.SLOTS = 9
local LONGEST = 80

export type Slots = { [string]: string }

function Hotbar.split(ref: any): (string?, string)
	if type(ref) ~= "string" or #ref > LONGEST then
		return nil, ""
	end
	if ref == "hammer" or ref == "bucket" then
		return ref, ""
	end
	local kind, id = string.match(ref, "^(%a+)/(.+)$")
	if not kind or not id then
		return nil, ""
	end
	local real = (kind == "item" and Catalog.get(id) ~= nil)
		or (kind == "crate" and Catalog.CRATES_BY_ID[id] ~= nil)
		or (kind == "good" and Goods.parse(id) ~= nil)
		or kind == "animal"
	if not real then
		return nil, ""
	end
	return kind, id
end

-- owns(uid): whether an animal is still theirs. Without it every animal stays.
function Hotbar.clean(raw: any, owns: ((string) -> boolean)?): Slots
	local out: Slots, seen = {}, {}
	if type(raw) ~= "table" then
		return out
	end
	for i = 1, Hotbar.SLOTS do
		local key = tostring(i)
		local ref = raw[key]
		local kind, id = Hotbar.split(ref)
		if kind and not seen[ref] and not (kind == "animal" and owns and not owns(id)) then
			seen[ref] = true
			out[key] = ref
		end
	end
	return out
end

return Hotbar
