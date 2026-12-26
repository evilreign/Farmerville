-- The player's inventory: everything bought but not placed, the animals caught
-- and what they gave, shown against the inside of a bag.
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
local GoodsCard = require(script.Parent.GoodsCard)
local NamingScreen = require(script.Parent.NamingScreen)
local BagBackground = require(script.Parent.BagBackground)
local Viewport = require(script.Parent.Viewport)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local Finishes = require(Shared.Config.Finishes)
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
type Tab = { name: string, icon: () -> Model?, categories: { string }, animals: boolean?, goods: boolean? }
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

-- What the animals gave: the order of the list, gold and diamond first, then the biggest size.
function Inventory.ownedGoods(): { { key: string, count: number } }
	local out = {}
	for key, count in State.current.goods do
		if Goods.parse(key) and (tonumber(count) or 0) > 0 then
			table.insert(out, { key = key, count = count })
		end
	end
	local function rank(key: string): number
		local good, class, finish = Goods.parse(key)
		local size = #AnimalInfo.SIZE_CLASSES + 1
		for i, info in AnimalInfo.SIZE_CLASSES do
			if info.id == class then
				size = i
			end
		end
		local special = #Finishes.LIST + 1 -- rarest first there
		for i, info in Finishes.LIST do
			if info.id == finish then
				special = i
			end
		end
		return (good :: any).order * 100 + special * 10 + size
	end
	table.sort(out, function(a, b)
		return rank(a.key) < rank(b.key)
	end)
	return out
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

local function tabIcon(tile: GuiObject, tab: Tab, viewportGroup: string)
	Viewport.create(tile, tab.icon, {
		Name = "Icon",
		group = viewportGroup,
		spin = false,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 4),
		Size = UDim2.new(1, -20, 0, 86),
		yaw = 28,
		pitch = 14,
		zoom = 0.9,
	})
end

-- One big icon tile per tab, sharing the full width. Returns select(tab).
local function tabRow(parent: Frame, viewportGroup: string, onSelect: (Tab) -> ()): (Tab) -> ()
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
		tabIcon(tile, tab, viewportGroup)
		C.label({
			Name = "Label",
			Text = tab.name,
			FontFace = Fonts.bodyHeavy,
			TextSize = if #TABS > 4 then 17 else 19,
			TextColor3 = Theme.ButtonText,
			TextWrapped = false,
			TextXAlignment = Enum.TextXAlignment.Center,
			Position = UDim2.new(0, 0, 1, -32),
			Size = UDim2.new(1, 0, 0, 26),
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
	return animals, Inventory.ownedItems(tab.categories), if tab.goods then Inventory.ownedGoods() else {}
end

local lastTab: Tab? = nil

-- The tab used last, or the first one with something in it.
local function startTab(): Tab
	if lastTab then
		return lastTab
	end
	for _, tab in TABS do
		local animals, owned, goods = contents(tab)
		if #animals + #owned + #goods > 0 then
			return tab
		end
	end
	return TABS[1]
end

function Inventory.open()
	Window.open({
		name = WINDOW_NAME,
		bare = true,
		build = function(win)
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
			local cards: { [string]: { holder: Frame, api: any } } = {} -- by item id, animal uid or "good/" and its key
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

			local function refresh()
				local animals, owned, goods = contents(current)
				local seen = {}
				for i, entry in owned do
					local id = entry.item.id
					seen[id] = true
					local card = cards[id]
					if not card then
						local holder, api = ItemCard.inventory(entry.item, {
							group = win.group,
							count = entry.count,
							Parent = scroll,
							onPlace = function(itemId)
								win.close()
								if placeHandler then
									placeHandler(itemId)
								end
							end,
							onHold = function(itemId)
								if Net.call("HoldFeed", { itemId = itemId }).ok then
									win.close()
								end
							end,
						})
						card = { holder = holder, api = api }
						cards[id] = card
					end
					card.api.setCount(entry.count)
					card.holder.LayoutOrder = #animals + i
				end
				for i, rec in animals do
					seen[rec.uid] = true
					local card = cards[rec.uid]
					if not card then
						local holder, api = AnimalCard.create(rec, {
							group = win.group,
							Parent = scroll,
							onHover = tooltip.show,
							onLeave = tooltip.hide,
							onRename = NamingScreen.rename,
							onPlace = if animalPlaceHandler
								then function(uid)
									win.close()
									animalPlaceHandler(uid)
								end
								else nil,
						})
						card = { holder = holder, api = api }
						cards[rec.uid] = card
					end
					card.api.set(rec)
					card.holder.LayoutOrder = i
				end
				for i, entry in goods do
					local id = "good/" .. entry.key
					seen[id] = true
					local card = cards[id]
					if not card then
						local holder, api = GoodsCard.create(entry.key, { group = win.group, count = entry.count, Parent = scroll, onHold = onHold })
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
				empty.Text = if current.animals then EMPTY_ANIMALS elseif current.goods then EMPTY_GOODS else EMPTY_ITEMS
				empty.Visible = #owned + #animals + #goods == 0
			end

			local select = tabRow(panel, win.group, function(tab)
				current = tab
				lastTab = tab
				tooltip.hide()
				refresh()
			end)
			select(current)
			win.maid:give(State.Changed:Connect(refresh))
			win.maid:give(player:GetAttributeChangedSignal("HeldGood"):Connect(refresh))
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
