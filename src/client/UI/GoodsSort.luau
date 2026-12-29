-- The order of the inventory's Goods tab, and the buttons that choose it.
--   GoodsSort.sorted(goods, times, by) -> { { key, count } }   by: the id of one of GoodsSort.WAYS
--     goods, times: PlayerState.goods and goodsAt
--   GoodsSort.buttons(parent, chosen, onPick) -> Frame         onPick(id) when another one is pressed
-- Check: lune run tests/goods_sort/check.luau
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Feed = require(Shared.Config.Feed)
local Goods = require(Shared.Config.Goods)
local Orders = require(Shared.Config.Orders)

local GoodsSort = {}

-- The first one is how the tab starts. share: of the room for the buttons, by how long the word is.
GoodsSort.WAYS = {
	{ id = "price", name = "Price", share = 0.23 }, -- the dearest first: what one of it is worth, not the pile
	{ id = "rarity", name = "Rarity", share = 0.25 }, -- from the rarest animal first
	{ id = "name", name = "Name", share = 0.23 },
	{ id = "newest", name = "Newest", share = 0.29 }, -- the last one that was collected first
}

export type Entry = { key: string, count: number }

function GoodsSort.sorted(goods: { [string]: number }, times: { [string]: number }, by: string): { Entry }
	local rows = {}
	for key, count in goods do
		local good = Goods.parse(key)
		if good and (tonumber(count) or 0) > 0 then
			table.insert(rows, {
				entry = { key = key, count = count },
				price = Orders.price(key),
				rarity = Feed.tierOfSpecies(good.species[1]),
				name = good.name, -- without its size and finish, so that every Cow Milk stands together
				newest = tonumber(times[key]) or 0, -- unknown for what they had before times were kept
			})
		end
	end
	table.sort(rows, function(a, b)
		if by == "name" and a.name ~= b.name then
			return a.name < b.name
		elseif by == "rarity" and a.rarity ~= b.rarity then
			return a.rarity > b.rarity
		elseif by == "newest" and a.newest ~= b.newest then
			return a.newest > b.newest
		elseif a.price ~= b.price then
			return a.price > b.price
		elseif a.name ~= b.name then
			return a.name < b.name
		end
		return a.entry.key < b.entry.key
	end)
	local out = {}
	for i, row in rows do
		out[i] = row.entry
	end
	return out
end

local GAP = 5
local LABEL = 44

function GoodsSort.buttons(parent: Instance, chosen: string, onPick: (string) -> ()): Frame
	local row = C.frame({ Name = "Sort", Parent = parent })
	Theme.list(row, Enum.FillDirection.Horizontal, GAP, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	C.label({
		Name = "SortBy",
		Text = "Sort:",
		FontFace = Theme.Fonts.bodyHeavy,
		TextSize = 16,
		TextColor3 = Color3.fromRGB(255, 240, 212),
		TextWrapped = false,
		Size = UDim2.new(0, LABEL, 1, 0),
		Parent = row,
	})
	local apis = {}
	for i, way in GoodsSort.WAYS do
		local _, api = C.button({
			Name = "Sort_" .. way.id,
			text = way.name,
			style = if way.id == chosen then "woodOn" else "wood",
			Size = UDim2.new(way.share, -(LABEL + GAP * #GoodsSort.WAYS) * way.share, 1, 0),
			textSize = 15,
			LayoutOrder = i,
			Parent = row,
			onClick = function()
				if chosen == way.id then
					return
				end
				chosen = way.id
				for id, other in apis do
					other.setStyle(if id == chosen then "woodOn" else "wood")
				end
				onPick(chosen)
			end,
		})
		apis[way.id] = api
	end
	return row
end

return GoodsSort
