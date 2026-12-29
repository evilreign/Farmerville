-- The player's inventory: everything bought but not placed or opened, the animals caught
-- and what they gave, shown against the inside of a bag. The search bar narrows
-- down whichever tab is open. Anything in it can be dragged to the numbered bar (Hotbar).
--   Inventory.open() / Inventory.toggle()
--   Inventory.setPlaceHandler(fn(itemId))   called by the Place buttons
--   Inventory.setAnimalPlaceHandler(fn(uid))   the same for animals; they have
--                                              no Place button until it is set
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local ItemCard = require(script.Parent.ItemCard)
local AnimalCard = require(script.Parent.AnimalCard)
local AreYouSure = require(script.Parent.AreYouSure)
local CrateCard = require(script.Parent.CrateCard)
local GoodsCard = require(script.Parent.GoodsCard)
local GoodsSort = require(script.Parent.GoodsSort)
local Hotbar = require(script.Parent.Hotbar)
local ItemDrag = require(script.Parent.ItemDrag)
local NamingScreen = require(script.Parent.NamingScreen)
local Notifications = require(script.Parent.Notifications)
local BagBackground = require(script.Parent.BagBackground)
local Viewport = require(script.Parent.Viewport)
local CrateShow = require(script.Parent.Parent.CrateShow)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local Goods = require(Shared.Config.Goods)
local Rarity = require(Shared.Config.Rarity)
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)
local Good = require(Shared.Models.Good)

local Inventory = {}
local WINDOW_NAME = "Inventory"
local Fonts = Theme.Fonts

local placeHandler: ((string) -> ())? = nil
function Inventory.setPlaceHandler(fn: (string) -> ())
	placeHandler = fn
end

local animalPlaceHandler: ((string) -> ())? = nil
function Inventory.setAnimalPlaceHandler(fn: (string) -> ())
	animalPlaceHandler = fn
end

-- The tabs across the top. Every item category belongs to exactly one of them.
type Tab = { name: string, icon: () -> Model?, categories: { string }, animals: boolean?, goods: boolean?, crates: boolean? }
local group: ({ string }) -> Model
local TABS: { Tab } = {
	{
		name = "Animals",
		icon = function()
			return Animals.build("Cow_Holstein")
		end,
		categories = {},
		animals = true,
	},
	{
		name = "Goods",
		icon = function()
			return Good.build("cow_milk")
		end,
		categories = {},
		goods = true,
	},
	{
		name = "Fences",
		icon = function()
			return group({ "fence_t2" })
		end,
		categories = { "Fence" },
	},
	{
		name = "Food & Water",
		icon = function()
			return group({ "trough_wooden", "food_common" })
		end,
		categories = { "Water", "FoodTrough", "Food" },
	},
	{
		name = "Landscape & Decor",
		icon = function()
			return group({ "land_tree_oak", "deco_lamp_post" })
		end,
		categories = { "Landscaping", "Decoration" },
		crates = true,
	},
}

-- Leather browns behind the window, and the two looks of a tab.
local LINING_BOTTOM = Color3.fromRGB(58, 36, 22)
local RIM = Color3.fromRGB(132, 84, 48)
local TITLE_GOLD = Color3.fromRGB(255, 208, 84)
local CREAM = Color3.fromRGB(255, 240, 212)
local TAB_COLOR = Color3.fromRGB(198, 150, 100)
local TAB_HOVER = Color3.fromRGB(220, 174, 124)
local TAB_SELECTED = Color3.fromRGB(255, 212, 104)
local TITLE_EDGE = Color3.fromRGB(44, 26, 12)

local SORT_HEIGHT = 40
local INSET = 42 -- from the window's edge to its contents, clear of the leather rim
local TITLE_HEIGHT = 50
local TAB_HEIGHT = 122

local EMPTY_ITEMS = "Nothing here yet. Visit the farmers market shops to stock up! (Press K to go there.)"
local EMPTY_ANIMALS = "No animals yet. Walk up to a wild one in the meadows and catch it!"
local EMPTY_GOODS = "Nothing collected yet. Keep an animal on your farm until it's ready, then walk up and press E."

local CATEGORY_ORDER = { Fence = 1, Water = 2, FoodTrough = 3, Food = 4, Landscaping = 5, Decoration = 6 }

-- Owned items in any of these categories, sorted for display.
function Inventory.ownedItems(categories: { string }): { { item: Catalog.Item, count: number } }
	local out = {}
	for itemId, count in State.current.inventory do
		local item = Catalog.get(itemId)
		local n = tonumber(count) or 0
		if item and n > 0 and table.find(categories, item.category) then
			table.insert(out, { item = item, count = n })
		end
	end
	table.sort(out, function(a, b)
		local ca, cb = CATEGORY_ORDER[a.item.category] or 9, CATEGORY_ORDER[b.item.category] or 9
		if ca ~= cb then
			return ca < cb
		end
		local ra, rb = Rarity.get(a.item.rarity or "Common").order, Rarity.get(b.item.rarity or "Common").order
		if ra ~= rb then
			return ra < rb
		end
		return a.item.name < b.item.name
	end)
	return out
end

-- Crates that aren't opened yet, the dearest first.
function Inventory.ownedCrates(): { { crate: Catalog.Crate, count: number } }
	local out = {}
	for _, crate in Catalog.CRATES do
		local n = tonumber(State.current.crates[crate.id]) or 0
		if n > 0 then
			table.insert(out, { crate = crate, count = n })
		end
	end
	table.sort(out, function(a, b)
		return a.crate.price > b.crate.price
	end)
	return out
end

-- Animals in the inventory (not placed on the farm), newest first.
function Inventory.baggedAnimals()
	local out = {}
	for i = #State.current.animals, 1, -1 do
		local rec = State.current.animals[i]
		if not rec.placed then
			table.insert(out, rec)
		end
	end
	return out
end

-- What the animals gave, in the order chosen with the Goods tab's sort buttons.
local goodsOrder = GoodsSort.WAYS[1].id -- kept while they play, like the tab
function Inventory.ownedGoods(): { GoodsSort.Entry }
	return GoodsSort.sorted(State.current.goods, State.current.goodsAt, goodsOrder)
end

-- The items standing side by side, as one model for a tab icon.
function group(itemIds: { string }): Model
	local model = Instance.new("Model")
	local x = 0
	for _, id in itemIds do
		local part = ItemCard.buildPreview(id)
		if part then
			local _, size = part:GetBoundingBox()
			part:PivotTo(CFrame.new())
			local box, _ = part:GetBoundingBox()
			local corner = Vector3.new(box.X - size.X / 2, box.Y - size.Y / 2, box.Z)
			part:PivotTo(CFrame.new(Vector3.new(x, 0, 0) - corner))
			part.Parent = model
			x += size.X + 1
		end
	end
	return model
end

local function tabIcon(tile: GuiObject, tab: Tab, viewportGroup: string, height: number)
	Viewport.create(tile, tab.icon, {
		Name = "Icon",
		group = viewportGroup,
		spin = false,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 4),
		Size = UDim2.new(1, -20, 0, height),
		yaw = 28,
		pitch = 14,
		zoom = 0.9,
	})
end

-- One big icon tile per tab, sharing the full width. In a narrow window a long name takes
-- two lines. Returns select(tab).
local function tabRow(parent: Frame, viewportGroup: string, narrow: boolean, onSelect: (Tab) -> ()): (Tab) -> ()
	local row = C.frame({
		Name = "Tabs",
		Position = UDim2.fromOffset(INSET, INSET + TITLE_HEIGHT),
		Size = UDim2.new(1, -INSET * 2, 0, TAB_HEIGHT),
		ZIndex = 2,
		Parent = parent,
	})
	local gap = 14
	Theme.list(row, Enum.FillDirection.Horizontal, gap)
	local selected: Tab? = nil
	local paint: { [Tab]: (hover: boolean) -> () } = {}

	local function select(tab: Tab)
		if selected == tab then
			return
		end
		selected = tab
		for _, repaint in paint do
			repaint(false)
		end
		onSelect(tab)
	end

	for i, tab in TABS do
		local tile = C.make("TextButton", {
			Name = "Tab_" .. tab.name,
			Text = "",
			AutoButtonColor = false,
			BorderSizePixel = 0,
			Size = UDim2.new(1 / #TABS, -gap * (#TABS - 1) / #TABS, 1, 0),
			LayoutOrder = i,
			Parent = row,
		})
		Theme.corner(tile, Theme.Radius.medium)
		local stroke = Theme.stroke(tile, RIM, 2)
		tabIcon(tile, tab, viewportGroup, if narrow then 72 else 86)
		C.label({
			Name = "Label",
			Text = tab.name,
			FontFace = Fonts.bodyHeavy,
			TextSize = if narrow then 15 elseif #TABS > 4 then 17 else 19,
			TextColor3 = Theme.ButtonText,
			TextWrapped = narrow,
			TextXAlignment = Enum.TextXAlignment.Center,
			Position = UDim2.new(0, 0, 1, if narrow then -43 else -32),
			Size = UDim2.new(1, 0, 0, if narrow then 38 else 26),
			Parent = tile,
		})
		paint[tab] = function(hover: boolean)
			local on = selected == tab
			tile.BackgroundColor3 = if on then TAB_SELECTED elseif hover then TAB_HOVER else TAB_COLOR
			stroke.Color = if on then CREAM else RIM
		end
		paint[tab](false)
		tile.MouseEnter:Connect(function()
			paint[tab](true)
		end)
		tile.MouseLeave:Connect(function()
			paint[tab](false)
		end)
		tile.Activated:Connect(function()
			select(tab)
		end)
	end
	return select
end

local function contents(tab: Tab)
	local animals = if tab.animals then Inventory.baggedAnimals() else {}
	return animals, Inventory.ownedItems(tab.categories), if tab.goods then Inventory.ownedGoods() else {}, if tab.crates then Inventory.ownedCrates() else {}
end

-- The search: every word typed has to be somewhere in what a card says, in any order.
local MAX_SEARCH = 40
type Found = (...any) -> boolean
local function searcher(query: string): Found
	local words = string.split(string.lower(query), " ")
	return function(...: any)
		local text = ""
		for i = 1, select("#", ...) do
			text ..= " " .. string.lower((select(i, ...)) or "")
		end
		if string.find(text, "gold", 1, true) then
			text ..= " golden" -- cards say "Gold", players also type "golden"
		end
		for _, word in words do
			if not string.find(text, word, 1, true) then
				return false
			end
		end
		return true
	end
end

local function animalFound(found: Found, rec: AnimalInfo.AnimalRecord): boolean
	return found(rec.name, AnimalInfo.label(rec.variant, rec.size, rec.finish))
end

local function itemFound(found: Found, item: Catalog.Item): boolean
	return found(item.name, item.rarity, ItemCard.CATEGORY_NAMES[item.category] or item.category)
end

local function goodFound(found: Found, key: string): boolean
	return found(Goods.label(key))
end

local function crateFound(found: Found, crate: Catalog.Crate): boolean
	return found(crate.name)
end

-- How many cards of a tab the search finds.
local function countFound(found: Found, tab: Tab): number
	local animals, owned, goods, crates = contents(tab)
	local n = 0
	for _, rec in animals do
		n += if animalFound(found, rec) then 1 else 0
	end
	for _, entry in owned do
		n += if itemFound(found, entry.item) then 1 else 0
	end
	for _, entry in goods do
		n += if goodFound(found, entry.key) then 1 else 0
	end
	for _, entry in crates do
		n += if crateFound(found, entry.crate) then 1 else 0
	end
	return n
end

-- A strip of paper left of the title. While it has the focus, letters only go into it:
-- the game's keys all leave keys alone that a text box takes.
local function searchBar(win: any, parent: Frame, onChange: (string) -> ())
	local bar = C.frame({
		Name = "Search",
		Position = UDim2.fromOffset(INSET, INSET - 8),
		Size = UDim2.new(0.5, -INSET - 118, 0, 44), -- up to the title in the middle
		ZIndex = 4,
		Parent = parent,
	})
	local limit = Instance.new("UISizeConstraint")
	limit.MaxSize = Vector2.new(290, 44)
	limit.Parent = bar
	Theme.paper(bar, Theme.Radius.medium)
	local box: TextBox = C.make("TextBox", {
		Name = "Box",
		Text = "",
		PlaceholderText = "Search...",
		PlaceholderColor3 = Theme.Colors.woodTextDim,
		ClearTextOnFocus = false,
		MultiLine = false,
		ClipsDescendants = true,
		FontFace = Fonts.bodyBold,
		TextSize = 20,
		TextColor3 = Theme.Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Left,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Position = UDim2.fromOffset(14, 0),
		Size = UDim2.new(1, -58, 1, 0),
		Parent = bar,
	})
	local clear = C.closeButton(bar, function()
		box.Text = ""
	end, true)
	clear.Name = "Clear"
	clear.Size = UDim2.fromOffset(30, 30)
	clear.AnchorPoint = Vector2.new(1, 0.5)
	clear.Position = UDim2.new(1, -7, 0.5, 0)
	clear.Visible = false
	box:GetPropertyChangedSignal("Text"):Connect(function()
		local text = box.Text
		local cut = utf8.offset(text, MAX_SEARCH + 1)
		if cut and cut <= #text then
			box.Text = string.sub(text, 1, cut - 1) -- comes back here
			return
		end
		clear.Visible = text ~= ""
		onChange(string.match(text, "^%s*(.-)%s*$") or "")
	end)
	win.maid:give(function()
		box:ReleaseFocus()
	end)
end

local lastTab: Tab? = nil

-- The tab used last, or the first one with something in it.
local function startTab(): Tab
	if lastTab then
		return lastTab
	end
	for _, tab in TABS do
		local animals, owned, goods, crates = contents(tab)
		if #animals + #owned + #goods + #crates > 0 then
			return tab
		end
	end
	return TABS[1]
end

-- The button a drag began on hears of it as a click, when it ends there too.
local function unlessDragged(fn: (...any) -> ()): (...any) -> ()
	return function(...)
		if not ItemDrag.wasDrag() then
			fn(...)
		end
	end
end

-- Letting an animal go for good. Keeping it brings the inventory back; afterwards it stays
-- closed, so that they see the animal standing there.
local function askRelease(rec: AnimalInfo.AnimalRecord)
	AreYouSure.ask({
		name = "ReleaseAnimal",
		subtitle = "Releasing " .. rec.name,
		warning = string.format("Release this %s?", AnimalInfo.label(rec.variant, rec.size, rec.finish)),
		detail = "It will stand where you are and no longer be yours. Anyone can catch it, and after 10 minutes it's gone.",
		last = "You can't undo this!",
		noText = "Keep it",
		yesText = "Release",
		noIsGreen = true,
		yesIsRed = true,
		no = Inventory.open,
		yes = function()
			if Net.call("ReleaseAnimal", { uid = rec.uid, confirmed = true }).ok then
				Notifications.show(rec.name .. " is free now!", "success")
			end
		end,
	})
end

function Inventory.open()
	local foot, closed = Hotbar.openWith()
	Window.open({
		name = WINDOW_NAME,
		bare = true,
		foot = foot,
		build = function(win)
			win.maid:give(closed)
			local panel = win.content
			BagBackground.create(panel)
			local edge = win.body:FindFirstChildOfClass("UIStroke")
			if edge then
				edge.Color = LINING_BOTTOM
			end
			local title = C.label({
				Name = "Title",
				Text = "Inventory",
				FontFace = Fonts.headingHeavy,
				TextSize = 38,
				TextColor3 = TITLE_GOLD,
				TextXAlignment = Enum.TextXAlignment.Center,
				Position = UDim2.fromOffset(INSET, INSET - 8),
				Size = UDim2.new(1, -INSET * 2, 0, 46),
				ZIndex = 2,
				Parent = panel,
			})
			Theme.textStroke(title, TITLE_EDGE, 2, 0)
			local close = C.closeButton(panel, win.close, true)
			close.AnchorPoint = Vector2.new(1, 0)
			close.Position = UDim2.new(1, -INSET, 0, INSET - 6)
			close.ZIndex = 4

			local top = INSET + TITLE_HEIGHT + TAB_HEIGHT + 10
			local content = C.frame({
				Name = "Items",
				Position = UDim2.fromOffset(INSET, top),
				Size = UDim2.new(1, -INSET * 2, 1, -top - INSET + 6),
				ZIndex = 2,
				Parent = panel,
			})
			local current = startTab()
			local query = ""
			local cards: { [string]: { holder: Frame, api: any } } = {} -- by item or crate id, animal uid or "good/" and its key
			local tooltip = AnimalCard.tooltip(content)

			local scroll = C.scroll({ Name = "Grid", Size = UDim2.fromScale(1, 1), ScrollBarImageColor3 = CREAM, Parent = content })
			Theme.padding(scroll, 8, 14, 14, 8)
			local layout = Instance.new("UIGridLayout")
			layout.CellSize = UDim2.fromOffset(ItemCard.INVENTORY_CARD.X, ItemCard.INVENTORY_CARD.Y)
			layout.CellPadding = UDim2.fromOffset(12, 14)
			layout.SortOrder = Enum.SortOrder.LayoutOrder
			layout.HorizontalAlignment = Enum.HorizontalAlignment.Center
			layout.Parent = scroll
			local empty = C.label({
				Name = "Empty",
				Text = "",
				FontFace = Fonts.heading,
				TextSize = 20,
				TextColor3 = CREAM,
				TextXAlignment = Enum.TextXAlignment.Center,
				Position = UDim2.new(0.1, 0, 0, 110),
				Size = UDim2.new(0.8, 0, 0, 30),
				AutomaticSize = Enum.AutomaticSize.Y,
				Visible = false,
				Parent = content,
			})

			local player = Players.LocalPlayer
			local function onHold(key: string)
				if player:GetAttribute("HeldGood") == key then
					Net.call("HoldGood", {})
				elseif Net.call("HoldGood", { key = key }).ok then
					win.close()
				end
			end

			local function onHoldCrate(id: string)
				if player:GetAttribute("HeldCrate") == id then
					Net.call("HoldCrate", {})
				elseif Net.call("HoldCrate", { crateId = id }).ok then
					win.close()
				end
			end

			local function refresh()
				local animals, owned, goods, crates = contents(current)
				local found = searcher(query)
				local shown = 0
				-- Cards the search leaves out are only hidden, so typing stays quick.
				local function show(card: any, on: boolean)
					if card then
						card.holder.Visible = on
						if not on then
							tooltip.hide(card.holder)
						end
					end
					shown += if on then 1 else 0
				end
				local seen = {}
				for i, entry in owned do
					local id = entry.item.id
					seen[id] = true
					local card = cards[id]
					local on = itemFound(found, entry.item)
					show(card, on)
					if not card and not on then
						continue -- made once it is found
					end
					if not card then
						local holder, api = ItemCard.inventory(entry.item, {
							group = win.group,
							count = entry.count,
							Parent = scroll,
							onPlace = unlessDragged(function(itemId)
								win.close()
								if placeHandler then
									placeHandler(itemId)
								end
							end),
							onHold = unlessDragged(function(itemId)
								if Net.call("HoldFeed", { itemId = itemId }).ok then
									win.close()
								end
							end),
						})
						ItemDrag.source(holder, "item/" .. id, scroll)
						card = { holder = holder, api = api }
						cards[id] = card
					end
					card.api.setCount(entry.count)
					card.holder.LayoutOrder = #animals + #crates + i
				end
				for i, rec in animals do
					seen[rec.uid] = true
					local card = cards[rec.uid]
					local on = animalFound(found, rec)
					show(card, on)
					if not card and not on then
						continue -- made once it is found
					end
					if not card then
						local holder, api = AnimalCard.create(rec, {
							group = win.group,
							Parent = scroll,
							onHover = tooltip.show,
							onLeave = tooltip.hide,
							onRename = unlessDragged(NamingScreen.rename),
							onRelease = unlessDragged(askRelease),
							onPlace = if animalPlaceHandler
								then unlessDragged(function(uid)
									win.close()
									animalPlaceHandler(uid)
								end)
								else nil,
						})
						ItemDrag.source(holder, "animal/" .. rec.uid, scroll)
						card = { holder = holder, api = api }
						cards[rec.uid] = card
					end
					card.api.set(rec)
					card.holder.LayoutOrder = i
				end
				for i, entry in crates do
					local id = entry.crate.id
					seen[id] = true
					local card = cards[id]
					local on = crateFound(found, entry.crate)
					show(card, on)
					if not card and not on then
						continue -- made once it is found
					end
					if not card then
						local holder, api = CrateCard.create(entry.crate, { group = win.group, count = entry.count, Parent = scroll, onOpen = unlessDragged(CrateShow.open), onHold = unlessDragged(onHoldCrate) })
						ItemDrag.source(holder, "crate/" .. id, scroll)
						card = { holder = holder, api = api }
						cards[id] = card
					end
					card.api.setCount(entry.count)
					card.api.setHeld(player:GetAttribute("HeldCrate") == id)
					card.holder.LayoutOrder = i
				end
				for i, entry in goods do
					local id = "good/" .. entry.key
					seen[id] = true
					local card = cards[id]
					local on = goodFound(found, entry.key)
					show(card, on)
					if not card and not on then
						continue -- made once it is found
					end
					if not card then
						local holder, api = GoodsCard.create(entry.key, { group = win.group, count = entry.count, Parent = scroll, onHold = unlessDragged(onHold) })
						ItemDrag.source(holder, id, scroll)
						card = { holder = holder, api = api }
						cards[id] = card
					end
					card.api.setCount(entry.count)
					card.api.setHeld(player:GetAttribute("HeldGood") == entry.key)
					card.holder.LayoutOrder = i
				end
				for id, card in cards do
					if not seen[id] then
						tooltip.hide(card.holder)
						card.holder:Destroy()
						cards[id] = nil
					end
				end
				empty.Visible = shown == 0
				if shown > 0 then
					return
				end
				empty.Text = if current.animals then EMPTY_ANIMALS elseif current.goods then EMPTY_GOODS else EMPTY_ITEMS
				if query ~= "" then
					local elsewhere = {}
					for _, tab in TABS do
						if tab ~= current and countFound(found, tab) > 0 then
							table.insert(elsewhere, tab.name)
						end
					end
					empty.Text = string.format("Nothing matches \"%s\" in %s.", query, current.name)
						.. (if #elsewhere > 0 then " Look in " .. table.concat(elsewhere, " or ") .. "." else "")
				end
			end

			-- Beside the title, across from the search. An upright phone has no room there, but
			-- has some over the cards.
			local sort = GoodsSort.buttons(if win.narrow then content else panel, goodsOrder, function(way)
				goodsOrder = way
				scroll.CanvasPosition = Vector2.zero
				tooltip.hide()
				refresh()
			end)
			if win.narrow then
				sort.Size = UDim2.new(1, 0, 0, SORT_HEIGHT)
			else
				sort.AnchorPoint = Vector2.new(1, 0)
				sort.Position = UDim2.new(1, -INSET - 58, 0, INSET - 6)
				sort.Size = UDim2.new(0.5, -INSET - 58 - 108, 0, SORT_HEIGHT) -- from the title in the middle to the close button
				sort.ZIndex = 4
			end

			searchBar(win, panel, function(text)
				if text ~= query then
					query = text
					scroll.CanvasPosition = Vector2.zero
					refresh()
				end
			end)
			local select = tabRow(panel, win.group, win.narrow, function(tab)
				current = tab
				lastTab = tab
				tooltip.hide()
				sort.Visible = tab.goods == true
				local size = if tab.animals then ItemCard.ANIMAL_CARD else ItemCard.INVENTORY_CARD
				layout.CellSize = UDim2.fromOffset(size.X, size.Y)
				local over = if win.narrow and tab.goods then SORT_HEIGHT + 4 else 0
				scroll.Position = UDim2.fromOffset(0, over)
				scroll.Size = UDim2.new(1, 0, 1, -over)
				refresh()
			end)
			select(current)
			win.maid:give(State.Changed:Connect(refresh))
			win.maid:give(player:GetAttributeChangedSignal("HeldGood"):Connect(refresh))
			win.maid:give(player:GetAttributeChangedSignal("HeldCrate"):Connect(refresh))
		end,
	})
end

function Inventory.toggle()
	if Window.current and Window.current.name == WINDOW_NAME then
		Window.close()
	else
		Inventory.open()
	end
end

return Inventory
