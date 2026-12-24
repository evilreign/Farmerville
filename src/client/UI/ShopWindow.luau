-- Shop windows, opened from the farmers-market NPCs' ProximityPrompts (attribute ShopId).
--   ShopWindow.open(shopId, promptAnchor?)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local Viewport = require(script.Parent.Viewport)
local ItemCard = require(script.Parent.ItemCard)
local CrateReveal = require(script.Parent.CrateReveal)
local UpgradeUI = require(script.Parent.UpgradeUI)
local Notifications = require(script.Parent.Notifications)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)
local Context = require(script.Parent.Parent.Context)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Shops = require(Shared.Config.Shops)
local Catalog = require(Shared.Config.Catalog)
local Rarity = require(Shared.Config.Rarity)
local Models = require(Shared.Models)

local ShopWindow = {}
ShopWindow.FOOD_SOON_TEXT = "Fresh food for every animal is coming soon!"
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local CATEGORY_TITLES = {
	Fence = "Fences",
	Water = "Water",
	Feeder = "Feeders",
	Food = "Food",
	Landscaping = "Landscaping",
	Decoration = "Decorations",
}

local CATEGORY_TIPS = {
	Fence = "Sold per 8-stud section. Join the ends into a closed pen and click any section to see its size in units (1 unit = 4 x 4 studs). An enclosure counts as the lowest tier used in it.",
	Water = "Place a trough inside a closed fence, then fill it with your bucket from the well by your barn.",
	Feeder = "Feeders hold food portions for your animals. Bigger feeders need refilling less often.",
	Food = "Rarer animals need rarer food. Each tier also feeds every animal below it.",
	Landscaping = "Paths, hedges, walls and trees are always in stock. Stack, rotate and move them freely in build mode.",
}

function ShopWindow.findShop(shopId: string): Shops.Shop?
	for _, shop in Shops do
		if shop.id == shopId then
			return shop
		end
	end
	return nil
end

---------------------------------------------------------------------------
-- Helpers
---------------------------------------------------------------------------
local function grid(parent: Instance, cell: Vector2, props: { [string]: any }?): ScrollingFrame
	local p = props or {}
	local scroll = C.scroll({
		Name = p.Name or "Grid",
		Size = p.Size or UDim2.fromScale(1, 1),
		Position = p.Position or UDim2.new(),
		LayoutOrder = p.LayoutOrder or 0,
		Parent = parent,
	})
	Theme.padding(scroll, 8, 14, 14, 8)
	local layout = Instance.new("UIGridLayout")
	layout.CellSize = UDim2.fromOffset(cell.X, cell.Y)
	layout.CellPadding = UDim2.fromOffset(14, 16)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.HorizontalAlignment = Enum.HorizontalAlignment.Center
	layout.Parent = scroll
	return scroll
end

local function tipStrip(parent: Instance, text: string, accent: Color3, layoutOrder: number?): Frame
	local strip = C.frame({
		Name = "Tip",
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		BackgroundTransparency = 0,
		BackgroundColor3 = Theme.tint(accent, 0.9),
		LayoutOrder = layoutOrder or 0,
		Parent = parent,
	})
	Theme.corner(strip, 12)
	Theme.stroke(strip, Theme.tint(accent, 0.5), 1.5, 0)
	Theme.padding(strip, 8, 14, 8, 14)
	C.label({
		Text = text,
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Colors.textDim,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Parent = strip,
	})
	return strip
end

-- A friendly "coming soon" strip: a tinted card with a stamp pill and a line of text.
local function comingSoonBanner(parent: Instance, text: string, accent: Color3, layoutOrder: number?): Frame
	local bg = Theme.tint(accent, 0.8)
	local strip = C.frame({
		Name = "ComingSoon",
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		BackgroundTransparency = 0,
		BackgroundColor3 = bg,
		LayoutOrder = layoutOrder or 0,
		Parent = parent,
	})
	Theme.corner(strip, 14)
	Theme.stroke(strip, accent, 2, 0)
	Theme.padding(strip, 12, 16, 12, 16)
	Theme.list(strip, Enum.FillDirection.Horizontal, 12, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	C.pill("COMING SOON", Colors.white, Theme.readableOn(Theme.shade(accent, -0.45), Colors.white), { textSize = 15, stroke = accent, LayoutOrder = 1, Parent = strip })
	C.label({
		Name = "Text",
		Text = text,
		FontFace = Fonts.heading,
		TextSize = 19,
		TextColor3 = Theme.readableOn(Colors.text, bg),
		Size = UDim2.new(1, -160, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = 2,
		Parent = strip,
	})
	return strip
end

-- Keeps `below` directly under the auto-sized `strip` (the strip's height
-- depends on how the tip wraps on this screen).
local function stackBelow(strip: Frame, below: GuiObject, gap: number)
	local function update()
		local ok, h = pcall(function()
			return strip.AbsoluteSize.Y / math.max(C.currentScale, 0.01)
		end)
		local top = (if ok and type(h) == "number" and h > 1 then h else 56) + gap
		below.Position = UDim2.fromOffset(0, top)
		below.Size = UDim2.new(1, 0, 1, -top)
	end
	strip:GetPropertyChangedSignal("AbsoluteSize"):Connect(update)
	update()
end

local function sortedItems(category: string): { Catalog.Item }
	local list = Catalog.byCategory(category)
	table.sort(list, function(a, b)
		if a.price ~= b.price then
			return a.price < b.price
		end
		return a.name < b.name
	end)
	return list
end

-- A column: optional tip on top, grid filling the rest.
local function categoryPage(parent: Instance, win, category: string, accent: Color3, banner: string?): Frame
	local page = C.frame({ Name = "Page_" .. category, Size = UDim2.fromScale(1, 1), Parent = parent })
	local tip = CATEGORY_TIPS[category]
	local g = grid(page, ItemCard.SHOP_CARD, {})
	if tip or banner then
		-- the banner (if any) sits above the tip; both auto-size to their text
		local header = C.frame({
			Name = "Header",
			Size = UDim2.new(1, 0, 0, 0),
			AutomaticSize = Enum.AutomaticSize.Y,
			Parent = page,
		})
		Theme.list(header, Enum.FillDirection.Vertical, 8)
		if banner then
			comingSoonBanner(header, banner, accent, 1)
		end
		if tip then
			tipStrip(header, tip, accent, 2)
		end
		stackBelow(header, g, 8)
	end
	for i, item in sortedItems(category) do
		ItemCard.shop(item, { group = win.group, maid = win.maid, LayoutOrder = i, Parent = g })
	end
	return page
end

-- Tabs across the top and pages beneath.
local function tabbedPages(win, names: { string }, buildPage: (string, Frame) -> ())
	local content = win.content
	local pages: { [string]: Frame } = {}
	local holder = C.frame({ Name = "Pages", Position = UDim2.fromOffset(0, 48), Size = UDim2.new(1, 0, 1, -48), Parent = content })
	local tabs = C.tabs(content, names, function(name)
		for n, page in pages do
			page.Visible = n == name
		end
		if not pages[name] then
			local page = C.frame({ Name = "Tab_" .. name, Size = UDim2.fromScale(1, 1), Parent = holder })
			pages[name] = page
			buildPage(name, page)
		end
	end, { width = 170 })
	tabs.select(names[1])
	return tabs
end

---------------------------------------------------------------------------
-- Decoration shop (rotating stock + crates)
---------------------------------------------------------------------------
function ShopWindow.crateOdds(crate: Catalog.Crate): { { rarity: string, chance: number, color: Color3 } }
	-- rarities that actually exist in the crate's themes
	local present: { [string]: boolean } = {}
	local themes: { [string]: boolean } = {}
	for _, theme in crate.themes do
		themes[theme] = true
	end
	for _, item in Catalog.ITEMS do
		if item.category == "Decoration" and item.theme and themes[item.theme] and item.rarity then
			present[item.rarity] = true
		end
	end
	local total = 0
	local weights = {}
	for _, info in Rarity.LIST do
		if present[info.name] then
			local w = info.crateWeight * (crate.rarityBoost ^ (info.order - 1))
			weights[info.name] = w
			total += w
		end
	end
	local out = {}
	for _, info in Rarity.LIST do
		local w = weights[info.name]
		if w then
			table.insert(out, { rarity = info.name, chance = w / total, color = info.color })
		end
	end
	return out
end

local function formatChance(p: number): string
	local pct = p * 100
	if pct >= 10 then
		return string.format("%.0f%%", pct)
	elseif pct >= 1 then
		return string.format("%.1f%%", pct)
	end
	return string.format("%.2f%%", pct)
end

local CRATE_CARD = Vector2.new(248, 444)

local function crateCard(crate: Catalog.Crate, win, layoutOrder: number, parent: Instance)
	local holder, body = C.panel({
		Name = "Crate_" .. crate.id,
		Size = UDim2.fromOffset(CRATE_CARD.X, CRATE_CARD.Y),
		style = "card",
		radius = Theme.Radius.medium,
		shadowStrength = 0.8,
		shadowOffset = 4,
		LayoutOrder = layoutOrder,
	})
	local border = body:FindFirstChildOfClass("UIStroke")
	if border then
		border.Color = crate.color
		border.Thickness = 2.5
		border.Transparency = 0
	end
	Theme.padding(body, 8)
	Theme.list(body, Enum.FillDirection.Vertical, 5, Enum.HorizontalAlignment.Center)

	local area = C.frame({ Name = "PreviewArea", Size = UDim2.new(1, 0, 0, 130), LayoutOrder = 1, ClipsDescendants = true, Parent = body })
	Theme.corner(area, Theme.Radius.medium)
	Viewport.backdrop(area, crate.color)
	C.glow(area, crate.color, { Size = UDim2.fromScale(1.1, 1.3), Position = UDim2.fromScale(0.5, 0.6) })
	Viewport.create(area, function()
		return Models.buildCrate(crate.id)
	end, { group = win.group, ZIndex = 2, pitch = 24, speed = 22 })
	if crate.rarityBoost > 1 then
		C.pill("BETTER ODDS", Colors.leafSoft, Colors.leafDeep, { Position = UDim2.fromOffset(6, 6), ZIndex = 3, textSize = 14, stroke = Colors.leaf, Parent = area })
	end

	C.label({
		Name = "CrateName",
		Text = crate.name,
		FontFace = Fonts.heading,
		TextSize = 17,
		TextColor3 = Colors.text,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, 0, 0, 22),
		LayoutOrder = 2,
		Parent = body,
	})
	C.label({
		Name = "Description",
		Text = crate.description,
		FontFace = Fonts.body,
		TextSize = 16,
		TextColor3 = Colors.textDim,
		TextYAlignment = Enum.TextYAlignment.Top,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, 0, 0, 40),
		LayoutOrder = 3,
		Parent = body,
	})

	local oddsBox = C.frame({
		Name = "Odds",
		Size = UDim2.new(1, 0, 0, 156),
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.inset,
		LayoutOrder = 4,
		Parent = body,
	})
	Theme.corner(oddsBox, 8)
	Theme.padding(oddsBox, 5, 8, 5, 8)
	Theme.list(oddsBox, Enum.FillDirection.Vertical, 2)
	C.label({
		Text = "DROP CHANCES",
		FontFace = Fonts.bodyHeavy,
		TextSize = 14,
		TextColor3 = Colors.textFaint,
		Size = UDim2.new(1, 0, 0, 18),
		LayoutOrder = 0,
		Parent = oddsBox,
	})
	for i, odd in ShopWindow.crateOdds(crate) do
		local row = C.frame({ Name = odd.rarity, Size = UDim2.new(1, 0, 0, 20), LayoutOrder = i, Parent = oddsBox })
		local dot = C.frame({
			Size = UDim2.fromOffset(9, 9),
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.new(0, 0, 0.5, 0),
			BackgroundTransparency = 0,
			BackgroundColor3 = odd.color,
			Parent = row,
		})
		Theme.corner(dot, 999)
		Theme.stroke(dot, Theme.shade(odd.color, -0.3), 1, 0)
		C.label({
			Text = odd.rarity,
			FontFace = Fonts.bodyBold,
			TextSize = 14,
			TextColor3 = C.rarityTextColor(odd.rarity, Colors.inset),
			Position = UDim2.fromOffset(14, 0),
			Size = UDim2.new(0, 78, 1, 0),
			TextWrapped = false,
			Parent = row,
		})
		local barBack = C.frame({
			Position = UDim2.new(0, 94, 0.5, -3),
			Size = UDim2.new(1, -150, 0, 6),
			BackgroundTransparency = 0,
			BackgroundColor3 = Colors.insetDeep,
			Parent = row,
		})
		Theme.corner(barBack, 999)
		local fill = C.frame({
			Size = UDim2.fromScale(math.clamp(math.sqrt(odd.chance), 0.03, 1), 1),
			BackgroundTransparency = 0,
			BackgroundColor3 = odd.color,
			Parent = barBack,
		})
		Theme.corner(fill, 999)
		C.label({
			Text = formatChance(odd.chance),
			FontFace = Fonts.number,
			TextSize = 14,
			TextColor3 = Colors.text,
			TextXAlignment = Enum.TextXAlignment.Right,
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.new(1, 0, 0, 0),
			Size = UDim2.new(0, 48, 1, 0),
			TextWrapped = false,
			Parent = row,
		})
	end

	local bottom = C.frame({ Name = "Bottom", Size = UDim2.new(1, 0, 0, 42), LayoutOrder = 5, Parent = body })
	local _, priceApi = C.price(crate.price, { textSize = 18, Position = UDim2.new(0, 2, 0.5, 0), AnchorPoint = Vector2.new(0, 0.5), Parent = bottom })
	local busy = false
	local buyButton, buyApi = C.button({
		Name = "BuyOpen",
		text = "Buy & Open",
		style = "primary",
		Size = UDim2.fromOffset(116, 40),
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, 0, 0.5, 0),
		textSize = 16,
		Parent = bottom,
	})
	local function refresh()
		local affordable = State.current.coins >= crate.price
		priceApi.set(crate.price, affordable)
		if not busy then
			buyApi.setStyle(if affordable then "primary" else "neutral")
		end
	end
	buyButton.Activated:Connect(function()
		if busy then
			return
		end
		busy = true
		buyApi.setBusy(true)
		local started = os.clock()
		local result = Net.call("BuyCrate", { crateId = crate.id })
		busy = false
		buyApi.setBusy(false)
		refresh()
		if result.ok and type(result.itemId) == "string" then
			CrateReveal.fromResult(started, { crateId = crate.id, itemId = result.itemId, rarity = result.rarity })
		end
	end)
	refresh()
	win.maid:give(State.Changed:Connect(refresh))
	holder.Parent = parent
end

local function rotationPage(win, page: Frame, shop: Shops.Shop)
	local header = C.frame({
		Name = "RotationHeader",
		Size = UDim2.new(1, 0, 0, 50),
		BackgroundTransparency = 0,
		BackgroundColor3 = Theme.tint(shop.accent, 0.9),
		Parent = page,
	})
	Theme.corner(header, 12)
	Theme.stroke(header, Theme.tint(shop.accent, 0.5), 1.5, 0)
	Theme.padding(header, 0, 14, 0, 14)
	C.label({
		Name = "Blurb",
		Text = "Fresh stock every 30 minutes. Rarer pieces cost more, so grab them while they last!",
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Colors.textDim,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, -230, 1, 0),
		Parent = header,
	})
	local timerPill = C.frame({
		Name = "Timer",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, 0, 0.5, 0),
		Size = UDim2.fromOffset(214, 34),
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.white,
		Parent = header,
	})
	Theme.corner(timerPill, 999)
	Theme.stroke(timerPill, shop.accent, 1.5, 0.2)
	local timerText = C.label({
		Text = "New stock in --:--",
		FontFace = Fonts.number,
		TextSize = 15,
		TextColor3 = Colors.text,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.fromScale(1, 1),
		Parent = timerPill,
	})

	local g = grid(page, ItemCard.SHOP_CARD, { Position = UDim2.fromOffset(0, 58), Size = UDim2.new(1, 0, 1, -58) })
	local empty = C.label({
		Name = "Empty",
		Text = "Diana is restocking the shelves...",
		FontFace = Fonts.heading,
		TextSize = 20,
		TextColor3 = Colors.textDim,
		TextXAlignment = Enum.TextXAlignment.Center,
		Position = UDim2.fromOffset(0, 120),
		Size = UDim2.new(1, 0, 0, 30),
		Visible = false,
		Parent = page,
	})

	local signature = nil
	local function rebuild()
		local items = State.current.shopRotation.items
		local sig = table.concat(items, ",")
		if sig == signature then
			return
		end
		signature = sig
		for _, child in g:GetChildren() do
			if child:IsA("GuiObject") then
				child:Destroy()
			end
		end
		local list = {}
		for _, id in items do
			local item = Catalog.get(id)
			if item then
				table.insert(list, item)
			end
		end
		table.sort(list, function(a, b)
			local ra, rb = Rarity.get(a.rarity or "Common").order, Rarity.get(b.rarity or "Common").order
			if ra ~= rb then
				return ra > rb
			end
			return a.price > b.price
		end)
		for i, item in list do
			ItemCard.shop(item, { group = win.group, maid = win.maid, LayoutOrder = i, Parent = g })
		end
		empty.Visible = #list == 0
	end
	rebuild()
	win.maid:give(State.Changed:Connect(rebuild))

	task.spawn(function()
		while not win.closed and page.Parent do
			local remaining = State.current.shopRotation.endsAt - os.time()
			if State.current.shopRotation.endsAt <= 0 then
				timerText.Text = "New stock soon"
			elseif remaining > 0 then
				timerText.Text = "New stock in " .. Util.clock(remaining)
			else
				timerText.Text = "Restocking..."
			end
			task.wait(0.5)
		end
	end)
end

local function openDecor(shop: Shops.Shop)
	Window.open({
		title = shop.title,
		subtitle = shop.tagline,
		accent = shop.accent,
		build = function(win)
			tabbedPages(win, { "Rotating Stock", "Crates", CATEGORY_TITLES.Landscaping }, function(name, page)
				if name == "Rotating Stock" then
					rotationPage(win, page, shop)
				elseif name == CATEGORY_TITLES.Landscaping then
					categoryPage(page, win, "Landscaping", shop.accent, nil)
				else
					local strip = tipStrip(page, "Each crate rolls a rarity, then a random decoration of that rarity from its theme. Odds are shown on every crate.", shop.accent)
					local g = grid(page, CRATE_CARD, {})
					stackBelow(strip, g, 8)
					for i, crate in Catalog.CRATES do
						crateCard(crate, win, i, g)
					end
				end
			end)
		end,
	})
end

---------------------------------------------------------------------------
-- Fixed-stock shops
---------------------------------------------------------------------------
local function openStock(shop: Shops.Shop)
	Window.open({
		title = shop.title,
		subtitle = shop.tagline,
		accent = shop.accent,
		build = function(win)
			-- Food is not on sale yet: never list it, and tell feed-shop visitors it is on the way
			local categories = {}
			for _, cat in shop.categories do
				if cat ~= "Food" then
					table.insert(categories, cat)
				end
			end
			local banner = if shop.id == "feed" then ShopWindow.FOOD_SOON_TEXT else nil
			if #categories == 0 then
				local holder = C.frame({ Name = "Empty", Size = UDim2.fromScale(1, 1), Parent = win.content })
				Theme.padding(holder, 8, 14, 14, 8)
				comingSoonBanner(holder, banner or "New stock is on its way!", shop.accent)
			elseif #categories == 1 then
				categoryPage(win.content, win, categories[1], shop.accent, banner)
			else
				local names = {}
				local byName = {}
				for _, cat in categories do
					local n = CATEGORY_TITLES[cat] or cat
					table.insert(names, n)
					byName[n] = cat
				end
				tabbedPages(win, names, function(name, page)
					categoryPage(page, win, byName[name], shop.accent, banner)
				end)
			end
		end,
	})
end

---------------------------------------------------------------------------
-- Coming soon
---------------------------------------------------------------------------
local function openComingSoon(shop: Shops.Shop)
	Window.open({
		title = shop.title,
		subtitle = "Opening soon",
		accent = shop.accent,
		width = 720,
		height = 460,
		build = function(win)
			local _, card = C.panel({
				Name = "Soon",
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(0.5, 0.5),
				Size = UDim2.new(1, -40, 1, -30),
				style = "card",
				Parent = win.content,
			})
			Theme.padding(card, 24)
			Theme.list(card, Enum.FillDirection.Vertical, 14, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
			local stampBg = Theme.tint(shop.accent, 0.82)
			local stamp = C.pill("COMING SOON", stampBg, Theme.readableOn(Theme.shade(shop.accent, -0.3), stampBg), { textSize = 22, stroke = shop.accent, LayoutOrder = 1, Parent = card })
			stamp.Rotation = -4
			C.label({
				Text = shop.tagline,
				FontFace = Fonts.heading,
				TextSize = 22,
				TextColor3 = Colors.text,
				TextXAlignment = Enum.TextXAlignment.Center,
				Size = UDim2.new(1, 0, 0, 0),
				AutomaticSize = Enum.AutomaticSize.Y,
				LayoutOrder = 2,
				Parent = card,
			})
			C.label({
				Text = "This stall is being set up. In the meantime, open Upgrade Farm (U) to grow your land and raise a bigger barn, and get your pens ready!",
				FontFace = Fonts.body,
				TextSize = 17,
				TextColor3 = Colors.textDim,
				TextXAlignment = Enum.TextXAlignment.Center,
				Size = UDim2.new(1, 0, 0, 0),
				AutomaticSize = Enum.AutomaticSize.Y,
				LayoutOrder = 3,
				Parent = card,
			})
			C.button({ text = "Okay!", style = "primary", Size = UDim2.fromOffset(160, 44), LayoutOrder = 4, Parent = card, onClick = win.close })
		end,
	})
end

---------------------------------------------------------------------------
-- Entry point
---------------------------------------------------------------------------
local distanceWatch = 0

function ShopWindow.open(shopId: string, anchor: Instance?)
	local shop = ShopWindow.findShop(shopId)
	if not shop then
		Notifications.show("This stall isn't open.", "info")
		return
	end
	if not shop.open then
		openComingSoon(shop)
	elseif shop.id == "decor" then
		openDecor(shop)
	elseif shop.id == "training" then
		UpgradeUI.openTraining(shop)
	else
		openStock(shop)
	end

	-- close the window when the player walks away from the stall
	local win = Window.current
	local position: Vector3? = nil
	if anchor then
		if anchor:IsA("BasePart") then
			position = anchor.CFrame.Position
		elseif anchor:IsA("Attachment") then
			position = anchor.WorldPosition
		elseif anchor:IsA("Model") then
			position = anchor:GetPivot().Position
		end
	end
	if win and position then
		distanceWatch += 1
		local myWatch = distanceWatch
		task.spawn(function()
			while Window.current == win and myWatch == distanceWatch do
				task.wait(0.5)
				local player = Context.player
				local character = player and player.Character
				local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
				if root and (root.CFrame.Position - (position :: Vector3)).Magnitude > 40 then
					win.close()
					break
				end
			end
		end)
	end
end

return ShopWindow
