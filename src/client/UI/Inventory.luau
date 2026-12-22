-- The player's bag: everything bought but not placed, and the animals caught.
--   Inventory.open() / Inventory.toggle()
--   Inventory.setPlaceHandler(fn(itemId))   called by the Place buttons
--   Inventory.setAnimalPlaceHandler(fn(uid))   the same for animals; they have
--                                              no Place button until it is set
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local ItemCard = require(script.Parent.ItemCard)
local AnimalCard = require(script.Parent.AnimalCard)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local Rarity = require(Shared.Config.Rarity)

local Inventory = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local placeHandler: ((string) -> ())? = nil
function Inventory.setPlaceHandler(fn: (string) -> ())
	placeHandler = fn
end

local animalPlaceHandler: ((string) -> ())? = nil
function Inventory.setAnimalPlaceHandler(fn: (string) -> ())
	animalPlaceHandler = fn
end

local ANIMALS_TAB = "Animals"
local FILTERS = {
	{ name = "All", category = nil },
	{ name = ANIMALS_TAB, category = nil },
	{ name = "Fences", category = "Fence" },
	{ name = "Water", category = "Water" },
	{ name = "Feeders", category = "Feeder" },
	{ name = "Landscape", category = "Landscaping" },
	{ name = "Decor", category = "Decoration" },
}

local EMPTY_ITEMS = "Nothing here yet. Visit the farmers market shops to stock up! (Press K to go there.)"
local EMPTY_ANIMALS = "No animals yet. Walk up to a wild one in the meadows and catch it!"

local CATEGORY_ORDER = { Fence = 1, Water = 2, Feeder = 3, Food = 4, Landscaping = 5, Decoration = 6 }

-- Owned items sorted for display.
function Inventory.ownedItems(category: string?): { { item: Catalog.Item, count: number } }
	local out = {}
	for itemId, count in State.current.inventory do
		local item = Catalog.get(itemId)
		local n = tonumber(count) or 0
		if item and n > 0 and (category == nil or item.category == category) then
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

-- Animals in the bag (not placed on the farm), newest first.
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

function Inventory.open()
	Window.open({
		title = "Your Bag",
		subtitle = "Everything you own that isn't placed yet. Press Place to put it on your plot.",
		accent = Theme.Colors.sky,
		build = function(win)
			local content = win.content
			local tab = "All"
			local filter: string? = nil
			local cards: { [string]: { holder: Frame, api: any } } = {} -- by item id or animal uid
			local tooltip = AnimalCard.tooltip(content)

			local summary = C.label({
				Name = "Summary",
				Text = "",
				FontFace = Fonts.bodyBold,
				TextSize = 16,
				TextColor3 = Colors.textDim,
				TextXAlignment = Enum.TextXAlignment.Right,
				AnchorPoint = Vector2.new(1, 0),
				Position = UDim2.new(1, 0, 0, 8),
				Size = UDim2.fromOffset(230, 24),
				Parent = content,
			})
			local scroll = C.scroll({ Name = "Grid", Position = UDim2.fromOffset(0, 50), Size = UDim2.new(1, 0, 1, -50), Parent = content })
			Theme.padding(scroll, 8, 14, 14, 8)
			local layout = Instance.new("UIGridLayout")
			layout.CellSize = UDim2.fromOffset(ItemCard.INVENTORY_CARD.X, ItemCard.INVENTORY_CARD.Y)
			layout.CellPadding = UDim2.fromOffset(12, 14)
			layout.SortOrder = Enum.SortOrder.LayoutOrder
			layout.HorizontalAlignment = Enum.HorizontalAlignment.Center
			layout.Parent = scroll
			local empty = C.label({
				Name = "Empty",
				Text = EMPTY_ITEMS,
				FontFace = Fonts.heading,
				TextSize = 20,
				TextColor3 = Colors.textDim,
				TextXAlignment = Enum.TextXAlignment.Center,
				Position = UDim2.fromOffset(0, 160),
				Size = UDim2.new(1, 0, 0, 30),
				AutomaticSize = Enum.AutomaticSize.Y,
				Visible = false,
				Parent = content,
			})

			local function refresh()
				local animals = if tab == "All" or tab == ANIMALS_TAB then Inventory.baggedAnimals() else {}
				local owned = if tab == ANIMALS_TAB then {} else Inventory.ownedItems(filter)
				local seen = {}
				local total = 0
				for i, entry in owned do
					local id = entry.item.id
					seen[id] = true
					total += entry.count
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
				for id, card in cards do
					if not seen[id] then
						tooltip.hide(card.holder)
						card.holder:Destroy()
						cards[id] = nil
					end
				end
				empty.Text = if tab == ANIMALS_TAB then EMPTY_ANIMALS else EMPTY_ITEMS
				empty.Visible = #owned + #animals == 0
				local animalCount = string.format("%d %s", #animals, if #animals == 1 then "animal" else "animals")
				if tab == ANIMALS_TAB then
					summary.Text = animalCount
				else
					summary.Text = string.format("%d kinds  ·  %s items", #owned, Util.commas(total))
					if #animals > 0 then
						summary.Text ..= "  ·  " .. animalCount
					end
				end
			end

			local names = {}
			local byName = {}
			for _, f in FILTERS do
				table.insert(names, f.name)
				byName[f.name] = f.category
			end
			local tabs = C.tabs(content, names, function(name)
				tab = name
				filter = byName[name]
				tooltip.hide()
				refresh()
			end, { width = 96, Size = UDim2.new(1, -230, 0, 40) })
			tabs.select("All")
			win.maid:give(State.Changed:Connect(refresh))
		end,
	})
end

function Inventory.toggle()
	if Window.current and Window.current.title and Window.current.title.Text == "Your Bag" then
		Window.close()
	else
		Inventory.open()
	end
end

return Inventory
