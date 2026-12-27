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
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local WIDTH, HEIGHT = 1060, 700 -- four cards side by side

local CATEGORY_TITLES = {
	Fence = "Fences",
	Water = "Water Troughs",
	FoodTrough = "Food Troughs",
	Food = "Animal Feed",
}

-- Shops with a page of upgrades after their wares, and what its tab says.
local UPGRADE_TABS = { water = "Wells & Buckets" } :: { [string]: string }

local CATEGORY_TIPS = {
	Fence = "Sold per 8-stud section. Join the ends into a closed pen and click any section to see its size in Sq Ft. A pen is only as strong as its weakest fence. Animals from later zones need stronger fences, and walk out of weak ones.",
	Water = "Place a trough inside a closed fence, then fill it with your bucket from the well by your barn.",
	FoodTrough = "Place a food trough inside a closed fence, then carry a bag of feed to it and hold E to pour. Bigger troughs need refilling less often.",
	Food = "Animals from later zones need better feed. Each bag also feeds the animals from every zone before. Click an animal to see which one it eats.",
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

-- The shop's advice, on a dark plaque.
local function tipStrip(parent: Instance, text: string, layoutOrder: number?): Frame
	local strip = C.frame({
		Name = "Tip",
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.woodEdge,
		LayoutOrder = layoutOrder or 0,
		Parent = parent,
	})
	Theme.corner(strip, 10)
	Theme.padding(strip, 8, 14, 8, 14)
	C.label({
		Text = text,
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Colors.paperTop,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Parent = strip,
	})
	return strip
end

-- A friendly "coming soon" strip: a paper note with a stamp and a line of text.
local function comingSoonBanner(parent: Instance, text: string, layoutOrder: number?): Frame
	local strip = C.frame({
		Name = "ComingSoon",
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = layoutOrder or 0,
		Parent = parent,
	})
	Theme.paper(strip, 8)
	Theme.padding(strip, 12, 16, 12, 16)
	Theme.list(strip, Enum.FillDirection.Horizontal, 12, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	C.pill("COMING SOON", Colors.woodBad, Colors.white, { textSize = 15, LayoutOrder = 1, Parent = strip })
	C.label({
		Name = "Text",
		Text = text,
		FontFace = Fonts.western,
		TextSize = 19,
		TextColor3 = Colors.woodText,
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
local function categoryPage(parent: Instance, win, category: string): Frame
	local page = C.frame({ Name = "Page_" .. category, Size = UDim2.fromScale(1, 1), Parent = parent })
	local tip = CATEGORY_TIPS[category]
	local g = grid(page, ItemCard.shopCardSize(category), {})
	if tip then
		stackBelow(tipStrip(page, tip), g, 8)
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
	local holder = C.frame({ Name = "Pages", Position = UDim2.fromOffset(0, 50), Size = UDim2.new(1, 0, 1, -50), Parent = content })
	local tabs = C.tabs(content, names, function(name)
		for n, page in pages do
			page.Visible = n == name
		end
		if not pages[name] then
			local page = C.frame({ Name = "Tab_" .. name, Size = UDim2.fromScale(1, 1), Parent = holder })
			pages[name] = page
			buildPage(name, page)
		end
	end, { width = 170, wood = true })
	tabs.select(names[1])
	return tabs
end

---------------------------------------------------------------------------
-- Decoration shop: Diana's rotating stock of crates
---------------------------------------------------------------------------
local function formatChance(p: number): string
	local pct = p * 100
	if pct >= 10 and math.abs(pct - math.round(pct)) < 0.05 then
		return string.format("%.0f%%", pct)
	elseif pct >= 1 then
		return string.format("%.1f%%", pct)
	end
	return string.format("%.2f%%", pct)
end

-- The chance of each rarity in a crate, most common first.
function ShopWindow.rarityOdds(crate: Catalog.Crate): { { rarity: string, chance: number, color: Color3 } }
	local out = {}
	local byName = {}
	for _, odd in Catalog.crateOdds(crate) do
		local name = odd.item.rarity :: string
		local row = byName[name]
		if not row then
			row = { rarity = name, chance = 0, color = Rarity.get(name).color }
			byName[name] = row
			table.insert(out, row)
		end
		row.chance += odd.chance
	end
	return out
end

local CRATE_CARD = Vector2.new(248, 471)
local CRATE_CARD_SHORT = Vector2.new(248, 351) -- a smaller picture, no description
local PRIZE_CARD = Vector2.new(184, 232)

local function crateCardSize(win): Vector2
	return if win.short then CRATE_CARD_SHORT else CRATE_CARD
end

local function crateCard(crate: Catalog.Crate, win, layoutOrder: number, parent: Instance, look: () -> ())
	local size = crateCardSize(win)
	local holder, body = C.panel({
		Name = "Crate_" .. crate.id,
		Size = UDim2.fromOffset(size.X, size.Y),
		style = "paper",
		radius = 10,
		shadowStrength = 0.8,
		shadowOffset = 4,
		LayoutOrder = layoutOrder,
	})
	Theme.padding(body, 8)
	Theme.list(body, Enum.FillDirection.Vertical, 5, Enum.HorizontalAlignment.Center)

	local area = C.frame({ Name = "PreviewArea", Size = UDim2.new(1, 0, 0, if win.short then 74 else 130), LayoutOrder = 1, ClipsDescendants = true, Parent = body })
	C.shelf(area, crate.color)
	Viewport.create(area, function()
		return Models.buildCrate(crate.id)
	end, { group = win.group, ZIndex = 2, pitch = 24, speed = 22 })
	if crate.chances then
		C.pill("BETTER ODDS", Colors.leafSoft, Colors.leafDeep, { Position = UDim2.fromOffset(6, 6), ZIndex = 3, textSize = 14, stroke = Colors.leaf, Parent = area })
	end

	C.label({
		Name = "CrateName",
		Text = crate.name,
		FontFace = Fonts.western,
		TextSize = 17,
		TextColor3 = Colors.woodText,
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
		TextColor3 = Colors.woodTextDim,
		TextYAlignment = Enum.TextYAlignment.Top,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Visible = not win.short,
		Size = UDim2.new(1, 0, 0, 40),
		LayoutOrder = 3,
		Parent = body,
	})

	local oddsBox = C.frame({
		Name = "Odds",
		Size = UDim2.new(1, 0, 0, if win.short then 140 else 160),
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.paperInset,
		LayoutOrder = 4,
		Parent = body,
	})
	Theme.corner(oddsBox, 8)
	Theme.padding(oddsBox, 5, 8, 5, 8)
	Theme.list(oddsBox, Enum.FillDirection.Vertical, 2)
	C.label({
		Text = "DROP CHANCES",
		Visible = not win.short,
		FontFace = Fonts.bodyHeavy,
		TextSize = 14,
		TextColor3 = Colors.woodTextDim,
		Size = UDim2.new(1, 0, 0, 18),
		LayoutOrder = 0,
		Parent = oddsBox,
	})
	for i, odd in ShopWindow.rarityOdds(crate) do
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
			TextColor3 = C.rarityTextColor(odd.rarity, Colors.paperInset),
			Position = UDim2.fromOffset(14, 0),
			Size = UDim2.new(0, 78, 1, 0),
			TextWrapped = false,
			Parent = row,
		})
		local barBack = C.frame({
			Position = UDim2.new(0, 94, 0.5, -3),
			Size = UDim2.new(1, -150, 0, 6),
			BackgroundTransparency = 0,
			BackgroundColor3 = Colors.paperTop,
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
			TextColor3 = Colors.woodText,
			TextXAlignment = Enum.TextXAlignment.Right,
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.new(1, 0, 0, 0),
			Size = UDim2.new(0, 48, 1, 0),
			TextWrapped = false,
			Parent = row,
		})
	end

	C.button({
		Name = "Inside",
		text = "See what's inside",
		style = "wood",
		Size = UDim2.new(1, 0, 0, 36),
		textSize = 16,
		LayoutOrder = 5,
		Parent = body,
		onClick = look,
	})
	local bottom = C.frame({ Name = "Bottom", Size = UDim2.new(1, 0, 0, 42), LayoutOrder = 6, Parent = body })
	local _, priceApi = C.price(crate.price, { textSize = 18, compactFrom = 1e6, color = Colors.woodText, Position = UDim2.new(0, 2, 0.5, 0), AnchorPoint = Vector2.new(0, 0.5), Parent = bottom })
	local busy = false
	local buyButton, buyApi = C.button({
		Name = "BuyOpen",
		text = "Buy & Open",
		style = "woodOn",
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
			buyApi.setStyle(if affordable then "woodOn" else "wood")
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
			CrateReveal.fromResult(started, { crateId = crate.id, itemId = result.itemId, rarity = result.rarity, count = result.count })
		end
	end)
	refresh()
	win.maid:give(State.Changed:Connect(refresh))
	holder.Parent = parent
end

-- One thing a crate can give: its picture, how many come at once and the exact chance.
local function prizeCard(odd: Catalog.Odd, win, layoutOrder: number, parent: Instance)
	local item = odd.item
	local rarity = item.rarity :: string
	local holder, body = C.panel({
		Name = "Prize_" .. item.id,
		Size = UDim2.fromOffset(PRIZE_CARD.X, PRIZE_CARD.Y),
		style = "paper",
		radius = 10,
		shadowStrength = 0.8,
		shadowOffset = 4,
		LayoutOrder = layoutOrder,
	})
	Theme.padding(body, 8)
	Theme.list(body, Enum.FillDirection.Vertical, 4, Enum.HorizontalAlignment.Center)
	local area = C.frame({ Name = "PreviewArea", Size = UDim2.new(1, 0, 0, 124), LayoutOrder = 1, ClipsDescendants = true, Parent = body })
	C.shelf(area, Rarity.get(rarity).color)
	Viewport.create(area, function()
		return ItemCard.buildPreview(item.id)
	end, { group = win.group, ZIndex = 2, pitch = if item.size.Y < 1 then 42 else 20 })
	C.rarityPill(rarity, { Position = UDim2.fromOffset(6, 6), ZIndex = 3, textSize = 13, Parent = area })
	if odd.count > 1 then
		C.woodPill("x" .. odd.count, { AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -6, 1, -6), ZIndex = 3, textSize = 15, Parent = area })
	end
	C.label({
		Name = "ItemName",
		Text = item.name,
		FontFace = Fonts.western,
		TextSize = 15,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 38),
		LayoutOrder = 2,
		Parent = body,
	})
	C.label({
		Name = "Chance",
		Text = formatChance(odd.chance) .. " chance",
		FontFace = Fonts.number,
		TextSize = 17,
		TextColor3 = C.rarityTextColor(rarity, Colors.paperTop),
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = false,
		Size = UDim2.new(1, 0, 0, 22),
		LayoutOrder = 3,
		Parent = body,
	})
	holder.Parent = parent
end

local function insidePage(win, crate: Catalog.Crate, back: () -> ()): Frame
	local page = C.frame({ Name = "Inside_" .. crate.id, Size = UDim2.fromScale(1, 1), Parent = win.content })
	C.button({ Name = "Back", text = "Back", style = "wood", Size = UDim2.fromOffset(110, 44), textSize = 17, Parent = page, onClick = back })
	C.label({
		Name = "Title",
		Text = "Inside the " .. crate.name .. ": each one gives one of these",
		FontFace = Fonts.western,
		TextSize = 19,
		TextColor3 = Colors.woodText,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Position = UDim2.fromOffset(126, 0),
		Size = UDim2.new(1, -126, 0, 44),
		Parent = page,
	})
	local g = grid(page, PRIZE_CARD, { Position = UDim2.fromOffset(0, 52), Size = UDim2.new(1, 0, 1, -52) })
	local odds = Catalog.crateOdds(crate)
	for i, odd in odds do
		prizeCard(odd, win, #odds - i, g) -- the rarest first
	end
	return page
end

local function cratesPage(win, page: Frame)
	local headerHeight = if win.short then 38 else 50
	local header = C.frame({
		Name = "RotationHeader",
		Size = UDim2.new(1, 0, 0, headerHeight),
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.woodEdge,
		Parent = page,
	})
	Theme.corner(header, 10)
	Theme.padding(header, 0, 14, 0, 14)
	C.label({
		Name = "Blurb",
		Text = "Different crates every 30 minutes. Everything inside is yours to keep.",
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Colors.paperTop,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, -230, 1, 0),
		Parent = header,
	})
	local timerPill = C.frame({
		Name = "Timer",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, 0, 0.5, 0),
		Size = UDim2.fromOffset(214, 34),
		Parent = header,
	})
	Theme.woodSign(timerPill, 999)
	local timerText = C.label({
		Text = "New crates in --:--",
		FontFace = Fonts.western,
		TextSize = 15,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.fromScale(1, 1),
		Parent = timerPill,
	})

	local g = grid(page, crateCardSize(win), { Position = UDim2.fromOffset(0, headerHeight + 8), Size = UDim2.new(1, 0, 1, -headerHeight - 8) })
	local empty = C.label({
		Name = "Empty",
		Text = "Diana is restocking the shelves...",
		FontFace = Fonts.western,
		TextSize = 20,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		Position = UDim2.fromOffset(0, 120),
		Size = UDim2.new(1, 0, 0, 30),
		Visible = false,
		Parent = page,
	})

	local inside: Frame? = nil
	local function look(crate: Catalog.Crate)
		if inside then
			return
		end
		page.Visible = false
		inside = insidePage(win, crate, function()
			if inside then
				inside:Destroy()
				inside = nil
			end
			page.Visible = true
		end)
	end

	local signature = nil
	local function rebuild()
		local ids = State.current.shopRotation.crates
		local sig = table.concat(ids, ",")
		if sig == signature then
			return
		end
		signature = sig
		for _, child in g:GetChildren() do
			if child:IsA("GuiObject") then
				child:Destroy()
			end
		end
		local shown = 0
		for i, crate in Catalog.CRATES do
			if table.find(ids, crate.id) then
				shown += 1
				crateCard(crate, win, i, g, function()
					look(crate)
				end)
			end
		end
		empty.Visible = shown == 0
	end
	rebuild()
	win.maid:give(State.Changed:Connect(rebuild))

	task.spawn(function()
		while not win.closed and page.Parent do
			local remaining = State.current.shopRotation.endsAt - os.time()
			if State.current.shopRotation.endsAt <= 0 then
				timerText.Text = "New crates soon"
			elseif remaining > 0 then
				timerText.Text = "New crates in " .. Util.clock(remaining)
			else
				timerText.Text = "Restocking..."
			end
			task.wait(0.5)
		end
	end)
end

-- What makes a shop's window a market stall (Stall.luau).
local function stall(shop: Shops.Shop)
	return { awning = shop.awning, figure = shop.figure }
end

local function openDecor(shop: Shops.Shop)
	Window.open({
		title = shop.title,
		subtitle = shop.tagline,
		accent = shop.accent,
		stall = stall(shop),
		width = WIDTH,
		height = HEIGHT,
		build = function(win)
			cratesPage(win, C.frame({ Name = "Page_Crates", Size = UDim2.fromScale(1, 1), Parent = win.content }))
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
		stall = stall(shop),
		width = WIDTH,
		height = HEIGHT,
		build = function(win)
			local categories = shop.categories
			local upgrades = UPGRADE_TABS[shop.id]
			if #categories == 0 then
				local holder = C.frame({ Name = "Empty", Size = UDim2.fromScale(1, 1), Parent = win.content })
				Theme.padding(holder, 8, 14, 14, 8)
				comingSoonBanner(holder, "New stock is on its way!")
			elseif #categories == 1 and not upgrades then
				categoryPage(win.content, win, categories[1])
			else
				local names = {}
				local byName = {}
				for _, cat in categories do
					local n = CATEGORY_TITLES[cat] or cat
					table.insert(names, n)
					byName[n] = cat
				end
				if upgrades then
					table.insert(names, upgrades)
				end
				tabbedPages(win, names, function(name, page)
					if name == upgrades then
						UpgradeUI.lines(win, page, shop.id)
					else
						categoryPage(page, win, byName[name])
					end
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
		stall = stall(shop),
		width = 720,
		height = 460,
		build = function(win)
			local _, card = C.panel({
				Name = "Soon",
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(0.5, 0.5),
				Size = UDim2.new(1, -40, 1, -30),
				style = "paper",
				Parent = win.content,
			})
			Theme.padding(card, 24)
			Theme.list(card, Enum.FillDirection.Vertical, 14, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
			local stamp = C.pill("COMING SOON", Colors.woodBad, Colors.white, { textSize = 22, LayoutOrder = 1, Parent = card })
			stamp.Rotation = -4
			C.label({
				Text = shop.tagline,
				FontFace = Fonts.western,
				TextSize = 22,
				TextColor3 = Colors.woodText,
				TextXAlignment = Enum.TextXAlignment.Center,
				Size = UDim2.new(1, 0, 0, 0),
				AutomaticSize = Enum.AutomaticSize.Y,
				LayoutOrder = 2,
				Parent = card,
			})
			C.label({
				Text = "This stall is being set up. In the meantime, visit Dusty's stall for better gear, and get your pens ready!",
				FontFace = Fonts.body,
				TextSize = 17,
				TextColor3 = Colors.woodTextDim,
				TextXAlignment = Enum.TextXAlignment.Center,
				Size = UDim2.new(1, 0, 0, 0),
				AutomaticSize = Enum.AutomaticSize.Y,
				LayoutOrder = 3,
				Parent = card,
			})
			C.button({ text = "Okay!", style = "woodOn", Size = UDim2.fromOffset(160, 44), LayoutOrder = 4, Parent = card, onClick = win.close })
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
		UpgradeUI.open(shop)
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
