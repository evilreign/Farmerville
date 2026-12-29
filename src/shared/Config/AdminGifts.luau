--!strict
-- What an admin can give themselves on the Admin menu's Items page (client UI/AdminItems, server
-- AdminService: AdminSetCoins and AdminGiveItem), and how much of it at once.
--   AdminGifts.label(kind, id) -> its name, or nil when there is no such thing:
--       "item", "fence_t1"             Config/Catalog.luau
--       "crate", "crate_path"          an unopened crate, also Catalog
--       "good", "cow_milk:Big:Gold"    Config/Goods.luau
--       "gear", "lasso:3"              a tier of one of the GEAR lines of Config/Upgrades.luau.
--                                      You have one tier at a time, so this one takes its place
--   AdminGifts.gear(id) -> line, tier  for that last kind
local Catalog = require(script.Parent.Catalog)
local Goods = require(script.Parent.Goods)
local Trading = require(script.Parent.Trading)
local Upgrades = require(script.Parent.Upgrades)

local AdminGifts = {}

AdminGifts.MAX_COINS = Trading.MAX_COINS -- far under where a number stops counting in ones
AdminGifts.MAX_COUNT = 100000 -- of one thing at once
AdminGifts.GEAR = { "bucket", "well", "lasso", "boots" }

function AdminGifts.gear(id: string): (Upgrades.Line?, number)
	local lineId, digits = string.match(id, "^(%a+):(%d+)$")
	local tier = tonumber(digits)
	if not lineId or not tier or not table.find(AdminGifts.GEAR, lineId) then
		return nil, 0
	end
	local line = Upgrades.BY_ID[lineId]
	return if line.tiers[tier] then line else nil, tier
end

function AdminGifts.label(kind: string, id: string): string?
	if kind == "item" then
		local item = Catalog.get(id)
		return if item then item.name else nil
	elseif kind == "crate" then
		local crate = Catalog.CRATES_BY_ID[id]
		return if crate then crate.name else nil
	elseif kind == "good" then
		return if Goods.parse(id) then Goods.label(id) else nil
	elseif kind == "gear" then
		local line, tier = AdminGifts.gear(id)
		return if line then line.tiers[tier].name else nil
	end
	return nil
end

return AdminGifts
