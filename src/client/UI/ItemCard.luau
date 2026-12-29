-- Item cards for shops and the inventory.
--   ItemCard.shop(item, opts)       -> Frame (buy card with quantity and price)
--   ItemCard.inventory(item, opts)  -> Frame, api { setCount(n) }
--   ItemCard.statLines(item)        -> { string }
--   ItemCard.accentFor(item)        -> Color3 (rarity colour, blue for water, gold for food troughs)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Viewport = require(script.Parent.Viewport)
local Notifications = require(script.Parent.Notifications)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Rarity = require(Shared.Config.Rarity)
local Animals = require(Shared.Animals)
local OpenZones = require(Shared.OpenZones)
local Catalog = require(Shared.Config.Catalog)
local Feed = require(Shared.Config.Feed)
local Models = require(Shared.Models)

local ItemCard = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local WATER_ACCENT = Theme.Colors.sky
local WATER_DARK = Theme.Colors.skyDeep
local FOOD_ACCENT = Theme.Colors.gold
local FOOD_DARK = Theme.shade(Theme.Colors.gold, -0.5)

ItemCard.INVENTORY_CARD = Vector2.new(184, 252)
ItemCard.ANIMAL_CARD = Vector2.new(184, 278) -- in the inventory, with its three buttons

ItemCard.QUANTITIES = {
	Fence = { 1, 10, 25 },
	Food = { 1, 5, 25 },
}

-- How tall the name on a shop card is. A feed's has its rarity in it, which takes two lines.
local NAME, FOOD_NAME = 22, 42

-- Size of a shop card. Only what is sold by the handful has a row of amounts.
function ItemCard.shopCardSize(category: string): Vector2
	local names = if category == "Food" then FOOD_NAME - NAME else 0
	return Vector2.new(232, (if ItemCard.QUANTITIES[category] then 354 else 317) + names)
end

-- What an inventory card calls each category, where its name alone won't do.
ItemCard.CATEGORY_NAMES = { FoodTrough = "Food trough", Water = "Water trough", Food = "Animal feed" }

function ItemCard.accentFor(item: Catalog.Item): Color3
	if item.category == "FoodTrough" then
		return FOOD_ACCENT
	end
	if item.category == "Water" or not item.rarity then
		return WATER_ACCENT
	end
	return Rarity.get(item.rarity).color
end

function ItemCard.darkFor(item: Catalog.Item): Color3
	if item.category == "FoodTrough" then
		return FOOD_DARK
	end
	if item.category == "Water" or not item.rarity then
		return WATER_DARK
	end
	return Rarity.get(item.rarity).darkColor
end

local function footprint(item: Catalog.Item): string
	return Util.feet(item.size.X, item.size.Z)
end

-- "For animals up to Zone 5"
local function feedZones(tier: number): string
	local last = Feed.lastZone(tier)
	if last == 1 then
		return "For animals from Zone 1"
	elseif last == #OpenZones.of(Animals.ZONES) then
		return "For animals from every zone"
	end
	return "For animals up to " .. OpenZones.label(last)
end

function ItemCard.statLines(item: Catalog.Item): { string }
	local stats = (item.stats or {}) :: { [string]: any }
	local lines = {}
	if item.category == "Fence" then
		table.insert(lines, string.format("Tier %d · up to %s", stats.tier or 1, stats.supportsRarity or item.rarity or "Common"))
		table.insert(lines, string.format("%s a piece · %s tall", Util.length(Catalog.FENCE_SECTION_LENGTH), Util.length(stats.height or item.size.Y)))
		if not Feed.isNeeded(stats.tier or 1) then
			table.insert(lines, "No animal needs it yet")
		end
	elseif item.category == "Water" then
		table.insert(lines, string.format("Holds %s water", Util.commas(stats.capacity or 0)))
		table.insert(lines, "Footprint " .. footprint(item))
	elseif item.category == "FoodTrough" then
		table.insert(lines, string.format("Holds %s feed", Util.commas(stats.capacity or 0)))
		table.insert(lines, "Footprint " .. footprint(item))
	elseif item.category == "Food" then
		local tier = Feed.BAGS_BY_ID[item.id].tier
		if Feed.isNeeded(tier) then
			table.insert(lines, string.format("%s feed in every bag", Util.commas(stats.units or 0)))
			table.insert(lines, feedZones(tier))
		else
			table.insert(lines, string.format("%s feed for any animal", Util.commas(stats.units or 0)))
			table.insert(lines, "No animal needs it yet")
		end
	else
		table.insert(lines, "Footprint " .. footprint(item))
	end
	return lines
end

-- Builds the 3D model used in previews for an item id. Each item is built
-- once and cloned afterwards (cloning is much cheaper than rebuilding).
local templates: { [string]: Model } = {}
function ItemCard.buildPreview(itemId: string): Model?
	local item = Catalog.get(itemId)
	if not item then
		return nil
	end
	local template = templates[itemId]
	if not template then
		if item.category == "Fence" then
			template = Models.buildFence(itemId, Catalog.FENCE_SECTION_LENGTH)
		else
			template = Models.build(itemId)
		end
		templates[itemId] = template
	end
	return template:Clone()
end

-- The preview block shared by both card types. In a shop the item stands on a wooden shelf.
local function previewArea(parent: Instance, item: Catalog.Item, group: string, height: number, layoutOrder: number, shelf: boolean?): Frame
	local accent = ItemCard.accentFor(item)
	local area = C.frame({
		Name = "PreviewArea",
		Size = UDim2.new(1, 0, 0, height),
		LayoutOrder = layoutOrder,
		ClipsDescendants = true,
		Parent = parent,
	})
	if shelf then
		C.shelf(area, accent)
	else
		Theme.corner(area, Theme.Radius.medium)
		Viewport.backdrop(area, accent)
		C.glow(area, accent, { Size = UDim2.fromScale(1.1, 1.3), Position = UDim2.fromScale(0.5, 0.62) })
	end
	-- a soft ground ellipse under the model
	local floor = C.frame({
		Name = "Floor",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.84),
		Size = UDim2.fromScale(0.62, 0.12),
		BackgroundTransparency = 0.82,
		BackgroundColor3 = Theme.Colors.shadow,
		ZIndex = 1,
		Parent = area,
	})
	Theme.corner(floor, 999)
	local isFence = item.category == "Fence"
	Viewport.create(area, function()
		return ItemCard.buildPreview(item.id)
	end, {
		group = group,
		ZIndex = 2,
		pitch = if isFence then 14 else 20,
		zoom = if isFence then 0.92 else 1,
	})
	-- soft inner frame
	if not shelf then
		Theme.stroke(area, Theme.tint(accent, 0.4), 1.5, 0.2)
	end
	return area
end

---------------------------------------------------------------------------
-- Shop card
---------------------------------------------------------------------------
-- opts: group (viewport group), maid, LayoutOrder, Parent, onBought(qty)
function ItemCard.shop(item: Catalog.Item, opts: { [string]: any }): Frame
	local accent = ItemCard.accentFor(item)
	local size = ItemCard.shopCardSize(item.category)
	local holder, body = C.panel({
		Name = "Card_" .. item.id,
		Size = UDim2.fromOffset(size.X, size.Y),
		style = "paper",
		radius = 10,
		shadowStrength = 0.8,
		shadowOffset = 4,
		LayoutOrder = opts.LayoutOrder or 0,
	})
	Theme.padding(body, 8)
	Theme.list(body, Enum.FillDirection.Vertical, 5, Enum.HorizontalAlignment.Center)

	local area = previewArea(body, item, opts.group, 130, 1, true)
	if item.rarity and item.category ~= "Water" then
		C.rarityPill(item.rarity, { Position = UDim2.fromOffset(6, 6), ZIndex = 3, textSize = 14, Parent = area })
	else
		C.pill(if item.category == "FoodTrough" then "FOOD" else "WATER", Theme.tint(accent, 0.8), ItemCard.darkFor(item), { Position = UDim2.fromOffset(6, 6), ZIndex = 3, textSize = 14, stroke = accent, Parent = area })
	end
	local ownedPill = C.woodPill("Owned 0", {
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -6, 0, 6),
		ZIndex = 3,
		textSize = 14,
		Parent = area,
	})
	local ownedText = ownedPill:FindFirstChild("Text") :: TextLabel

	C.label({
		Name = "ItemName",
		Text = item.name,
		FontFace = Fonts.western,
		TextSize = 17,
		TextColor3 = Colors.woodText,
		TextWrapped = item.category == "Food",
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, 0, 0, if item.category == "Food" then FOOD_NAME else NAME),
		LayoutOrder = 2,
		Parent = body,
	})
	C.label({
		Name = "Description",
		Text = item.description,
		FontFace = Fonts.body,
		TextSize = 16,
		TextColor3 = Colors.woodTextDim,
		TextYAlignment = Enum.TextYAlignment.Top,
		Size = UDim2.new(1, 0, 0, 40),
		TextTruncate = Enum.TextTruncate.AtEnd,
		LayoutOrder = 3,
		Parent = body,
	})
	local statBox = C.frame({
		Name = "Stats",
		Size = UDim2.new(1, 0, 0, 42),
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.paperInset,
		LayoutOrder = 4,
		Parent = body,
	})
	Theme.corner(statBox, 6)
	Theme.padding(statBox, 2, 6, 2, 6)
	Theme.list(statBox, Enum.FillDirection.Vertical, 0, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	for i, line in ItemCard.statLines(item) do
		C.label({
			Name = "Stat" .. i,
			Text = line,
			FontFace = Fonts.bodyBold,
			TextSize = 14,
			TextColor3 = Colors.woodTextDim,
			TextWrapped = false,
			TextTruncate = Enum.TextTruncate.AtEnd,
			Size = UDim2.new(1, 0, 0, 18),
			LayoutOrder = i,
			Parent = statBox,
		})
	end

	local quantities = ItemCard.QUANTITIES[item.category]
	local quantity = 1
	local priceApi
	local buyApi
	local function refresh()
		local total = item.price * quantity
		local affordable = State.current.coins >= total
		if priceApi then
			priceApi.set(total, affordable)
		end
		ownedText.Text = "Owned " .. Util.compact(State.count(item.id))
		if buyApi and not buyApi.busy then
			buyApi.setStyle(if affordable then "woodOn" else "wood")
		end
	end
	if quantities then
		C.segmented(body, quantities, function(v)
			quantity = v
			refresh()
		end, { wood = true, LayoutOrder = 5, Size = UDim2.new(1, 0, 0, 30) })
	end

	local bottom = C.frame({ Name = "Bottom", Size = UDim2.new(1, 0, 0, 46), LayoutOrder = 6, Parent = body })
	local _, pApi = C.price(item.price, { textSize = 18, compactFrom = 1e7, color = Colors.woodText, Position = UDim2.new(0, 2, 0.5, 0), AnchorPoint = Vector2.new(0, 0.5), Parent = bottom })
	priceApi = pApi
	local buyButton, bApi = C.button({
		Name = "Buy",
		text = "Buy",
		style = "woodOn",
		Size = UDim2.fromOffset(84, 38),
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, 0, 0.5, 0),
		textSize = 18,
		Parent = bottom,
	})
	buyApi = bApi :: any
	local cardScale = Instance.new("UIScale")
	cardScale.Parent = holder
	buyButton.Activated:Connect(function()
		if buyApi.busy then
			return
		end
		buyApi.busy = true
		buyApi.setBusy(true)
		local qty = quantity
		local result = Net.call("BuyItem", { itemId = item.id, quantity = qty })
		buyApi.busy = false
		buyApi.setBusy(false)
		refresh()
		if result.ok then
			Notifications.show(string.format("Bought %s%s", if qty > 1 then qty .. "x " else "", item.name), "success")
			cardScale.Scale = 1.06
			Theme.tween(cardScale, 0.3, { Scale = 1 }, Enum.EasingStyle.Back)
			if opts.onBought then
				opts.onBought(qty)
			end
		end
	end)

	refresh()
	if opts.maid then
		opts.maid:give(State.Changed:Connect(refresh))
	end
	holder.Parent = opts.Parent
	return holder
end

---------------------------------------------------------------------------
-- Inventory card
---------------------------------------------------------------------------
-- opts: group, Parent, LayoutOrder, count, onPlace(itemId), onHold(itemId) for feed
function ItemCard.inventory(item: Catalog.Item, opts: { [string]: any })
	local accent = ItemCard.accentFor(item)
	local holder, body = C.panel({
		Name = "Inv_" .. item.id,
		Size = UDim2.fromOffset(ItemCard.INVENTORY_CARD.X, ItemCard.INVENTORY_CARD.Y),
		style = "paper",
		radius = 10,
		shadowStrength = 0.7,
		shadowOffset = 3,
		LayoutOrder = opts.LayoutOrder or 0,
	})
	local border = body:FindFirstChildOfClass("UIStroke")
	if border then
		border.Color = accent
		border.Thickness = 2.5
		border.Transparency = 0
	end
	Theme.padding(body, 7)
	Theme.list(body, Enum.FillDirection.Vertical, 4, Enum.HorizontalAlignment.Center)
	local area = previewArea(body, item, opts.group, 112, 1)
	local countPill = C.woodPill("x0", {
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -5, 0, 5),
		ZIndex = 3,
		textSize = 15,
		Parent = area,
	})
	local countText = countPill:FindFirstChild("Text") :: TextLabel
	if item.rarity and item.category ~= "Water" then
		C.rarityPill(item.rarity, { Position = UDim2.fromOffset(5, 5), ZIndex = 3, textSize = 14, Parent = area })
	end
	C.label({
		Name = "ItemName",
		Text = item.name,
		FontFace = Fonts.western,
		TextSize = 15,
		TextColor3 = Colors.woodText,
		TextWrapped = true,
		TextYAlignment = Enum.TextYAlignment.Top,
		Size = UDim2.new(1, 0, 0, 38),
		LayoutOrder = 2,
		Parent = body,
	})
	C.label({
		Name = "Category",
		Text = if item.category == "Decoration" then (item.theme or "") .. " decoration" else ItemCard.CATEGORY_NAMES[item.category] or item.category,
		FontFace = Fonts.bodyBold,
		TextSize = 14,
		TextColor3 = Colors.woodTextDim,
		Size = UDim2.new(1, 0, 0, 18),
		LayoutOrder = 3,
		Parent = body,
	})
	if item.placeable then
		local function place()
			if opts.onPlace then
				opts.onPlace(item.id)
			end
		end
		C.button({
			Name = "Place",
			text = "Place",
			style = "woodOn",
			Size = UDim2.new(1, 0, 0, 36),
			textSize = 16,
			LayoutOrder = 4,
			Parent = body,
			onClick = place,
		})
		-- the rest of the card, above the button, does the same
		local cover = C.make("TextButton", {
			Name = "Cover",
			Text = "",
			AutoButtonColor = false,
			BackgroundTransparency = 1,
			Size = UDim2.new(1, 0, 1, -48),
			ZIndex = 10,
			Parent = holder,
		})
		cover.Activated:Connect(place)
	else
		C.button({
			Name = "Hold",
			text = "Hold",
			style = "woodOn",
			Size = UDim2.new(1, 0, 0, 36),
			textSize = 16,
			LayoutOrder = 4,
			Parent = body,
			onClick = function()
				if opts.onHold then
					opts.onHold(item.id)
				end
			end,
		})
	end
	local api = {}
	function api.setCount(n: number)
		countText.Text = "x" .. Util.compact(n)
	end
	api.setCount(opts.count or 0)
	holder.Parent = opts.Parent
	return holder, api
end

return ItemCard
