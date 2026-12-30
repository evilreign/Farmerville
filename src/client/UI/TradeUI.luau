-- Trading with another player (docs/TRADING.md): who to ask, the question itself, and the
-- board with both offers. server/Services/TradeService.luau decides everything.
--   TradeUI.start(player, isBusy, makeRoom)   isBusy(): a chase or a minigame has the screen;
--                                 makeRoom(): stop building, a trade is opening
--   TradeUI.toggle()              the Trade button: the list of players, or the trade going on
--   TradeUI.askState(other) -> (string, boolean, boolean)   what a button for asking this player
--                                 says, whether it works now, and whether they are asking you
--   TradeUI.ask(other) -> boolean   asks them, or says yes when they asked first
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local Viewport = require(script.Parent.Viewport)
local AnimalCard = require(script.Parent.AnimalCard)
local ItemCard = require(script.Parent.ItemCard)
local Inventory = require(script.Parent.Inventory)
local Notifications = require(script.Parent.Notifications)
local DockLayout = require(script.Parent.DockLayout)
local Hud = require(script.Parent.Hud)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)
local Catalog = require(Shared.Config.Catalog)
local Finishes = require(Shared.Config.Finishes)
local Goods = require(Shared.Config.Goods)
local Trading = require(Shared.Config.Trading)
local TrainingConfig = require(Shared.Training.Config)
local UIArt = require(Shared.Config.UIArt)
local Good = require(Shared.Models.Good)

local TradeUI = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts
local CENTER = Enum.TextXAlignment.Center
local LIST, TRADE = "Trade list", "Trade"

local localPlayer: any = nil
local isBusy: () -> boolean = function()
	return false
end
local makeRoom: () -> () = function() end

local view: Trading.View? = nil -- the trade going on
local refreshTrade: (() -> ())? = nil -- while its window is up
local leaving = false -- the server is being told; what still comes in about that trade is old

-------------------------------------------------------------------------------
-- What the tiles show
-------------------------------------------------------------------------------
type Thing = {
	kind: string, -- as in Trading.KINDS
	id: string,
	name: string,
	count: number?, -- of a pile; nil for an animal
	record: any, -- of an animal
	home: boolean?, -- the animal stands on the farm now
}

local function animalThing(rec: any): Thing
	return { kind = "animal", id = rec.uid, name = rec.name, record = rec, home = rec.placed ~= nil }
end
local function goodThing(key: string, count: number): Thing
	return { kind = "good", id = key, name = Goods.label(key), count = count }
end
local function itemThing(id: string, count: number): Thing
	local item = Catalog.get(id)
	return { kind = "item", id = id, name = if item then item.name else id, count = count }
end

-- The exact amount is the name: a shortened one could hide a lot.
local function coinsThing(coins: number): Thing
	return { kind = "coins", id = Trading.COINS, name = Util.commas(coins) }
end

local function thingsOf(offer: Trading.Shown): { Thing }
	local out = {}
	if offer.coins > 0 then
		table.insert(out, coinsThing(offer.coins))
	end
	for _, rec in offer.animals do
		table.insert(out, animalThing(rec))
	end
	local piles = {}
	for key, count in offer.goods do
		table.insert(piles, goodThing(key, count))
	end
	for id, count in offer.items do
		table.insert(piles, itemThing(id, count))
	end
	table.sort(piles, function(a, b)
		return if a.kind ~= b.kind then a.kind < b.kind else a.name < b.name
	end)
	table.move(piles, 1, #piles, #out + 1, out)
	return out
end

local ITEM_CATEGORIES = { "Fence", "Water", "FoodTrough", "Food", "Landscaping", "Decoration" }
-- Everything of a kind the player could offer.
local function ownThings(kind: string): { Thing }
	local out = {}
	if kind == "animal" then
		local home = {}
		for i = #State.current.animals, 1, -1 do -- the newest first, those in the bag before the rest
			local rec = State.current.animals[i]
			table.insert(if rec.placed then home else out, animalThing(rec))
		end
		table.move(home, 1, #home, #out + 1, out)
	elseif kind == "good" then
		for _, entry in Inventory.ownedGoods() do
			table.insert(out, goodThing(entry.key, entry.count))
		end
	elseif kind == "item" then
		for _, entry in Inventory.ownedItems(ITEM_CATEGORIES) do
			table.insert(out, itemThing(entry.item.id, entry.count))
		end
	end
	return out
end

local function accentOf(thing: Thing): Color3
	if thing.kind == "coins" then
		return Colors.gold
	elseif thing.kind == "item" then
		local item = Catalog.get(thing.id)
		return if item then ItemCard.accentFor(item) else Colors.leaf
	end
	local class, finishId
	if thing.record then
		local size = AnimalInfo.sizeClass(thing.record.size)
		class, finishId = size and size.id, thing.record.finish
	else
		local _
		_, class, finishId = Goods.parse(thing.id)
	end
	local finish = Finishes.get(finishId)
	return if finish then finish.color elseif class then AnimalCard.CLASS_COLORS[class][1] else Colors.leaf
end

local function build(thing: Thing): Model?
	if thing.record then
		return Animals.build(thing.record.variant, nil, thing.record.finish)
	elseif thing.kind == "good" then
		local good, _, finishId = Goods.parse(thing.id)
		return Good.build(Goods.key((good :: any).id, nil, finishId))
	end
	return ItemCard.buildPreview(thing.id)
end

export type Look = {
	row: boolean, -- the words beside the picture (phones), not under it
	width: number, -- of a tile; rows share the width there is
	height: number,
	words: number, -- the height of the words under a picture
	name: number, -- the size of the words
	kind: number,
	pill: number,
}

-- A paper card with a picture and a name. opts: group, Parent, LayoutOrder, onClick, removable, tooltip
local function tile(thing: Thing, look: Look, opts: { [string]: any })
	local accent = accentOf(thing)
	local card = C.make("TextButton", {
		Name = "Tile_" .. thing.id,
		Text = "",
		AutoButtonColor = false,
		BorderSizePixel = 0,
		LayoutOrder = opts.LayoutOrder or 0, -- the grid gives it its size
	})
	Theme.paper(card, 10)
	local border = card:FindFirstChildOfClass("UIStroke")
	local side = look.height - 10 -- of a square picture
	local area = C.frame({ Name = "PreviewArea", Position = UDim2.fromOffset(5, 5), Size = if look.row then UDim2.fromOffset(side, side) else UDim2.new(1, -10, 1, -look.words - 9), ClipsDescendants = true, Parent = card })
	Theme.corner(area, 8)
	Viewport.backdrop(area, accent)
	if thing.kind == "coins" then
		C.icon(area, UIArt.Icons.Coins, "🪙", 0, 72)
		local icon = area:FindFirstChild("Icon") :: GuiObject
		icon.AnchorPoint, icon.Position, icon.ZIndex = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5), 2
	else
		Viewport.create(area, function()
			return build(thing)
		end, { group = opts.group, ZIndex = 2, yaw = if thing.record then 55 else 24, pitch = 14, spin = false })
	end
	if thing.record then
		local class = AnimalInfo.sizeClass(thing.record.size)
		AnimalCard.badges(area, if class then class.id else nil, thing.record.finish)
	elseif thing.kind == "good" then
		local _, class, finishId = Goods.parse(thing.id)
		AnimalCard.badges(area, class, finishId)
	end
	-- Under its name stands what an animal really is, so nobody can pass off a frog as a lion,
	-- and what is special about a good.
	local name, kind = thing.name, nil :: string?
	local rec = thing.record
	if rec then
		local label = AnimalInfo.label(rec.variant, nil, rec.finish)
		if name ~= label and name ~= AnimalInfo.label(rec.variant, rec.size, rec.finish) then
			kind = label
		end
	elseif thing.kind == "coins" then
		kind = "Coins"
	elseif thing.kind == "good" then
		local good, class, finishId = Goods.parse(thing.id)
		local finish = Finishes.get(finishId)
		if good and (class or finish) then
			name = good.name
			kind = if class and finish then class .. " " .. finish.name elseif finish then finish.name else class
		end
	end
	local text = C.frame({
		Name = "Words",
		Position = if look.row then UDim2.fromOffset(side + 16, 6) else UDim2.new(0, 4, 1, -look.words - 4),
		Size = if look.row then UDim2.new(1, -side - 26, 1, -12) else UDim2.new(1, -8, 0, look.words),
		Parent = card,
	})
	local align = if look.row then Enum.TextXAlignment.Left else CENTER
	local under = if kind then look.kind + 6 else 0
	C.label({ Name = "ThingName", Text = name, FontFace = Fonts.bodyHeavy, TextSize = if thing.kind == "coins" and #name > 11 then look.name - 3 else look.name, LineHeight = 0.9, TextColor3 = Colors.woodText, TextXAlignment = align, TextTruncate = Enum.TextTruncate.AtEnd, Size = UDim2.new(1, 0, 1, -under), Parent = text })
	if kind then
		C.label({ Name = "Kind", Text = kind, FontFace = Fonts.bodyBold, TextSize = look.kind, TextColor3 = Colors.woodTextDim, TextXAlignment = align, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, under), Parent = text })
	end
	local pill = C.woodPill("", { Name = "Count", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -3, 0, 2), ZIndex = 4, textSize = if thing.record then look.pill - 3 else look.pill, Parent = area })
	local pillText = pill:FindFirstChild("Text") :: TextLabel
	local cross: GuiObject? = nil
	if opts.removable then
		local button = C.closeButton(card, function()
			opts.onClick(thing)
		end, true)
		button.Name = "Remove"
		button.Size = UDim2.fromOffset(28, 28)
		button.Position = UDim2.fromOffset(-4, -4)
		button.ZIndex = 6
		cross = button
	end
	if opts.tooltip and thing.record then
		card.MouseEnter:Connect(function()
			opts.tooltip.show(thing.record, card)
		end)
		card.MouseLeave:Connect(function()
			opts.tooltip.hide(card)
		end)
	end
	card.Activated:Connect(function()
		if opts.onClick then
			opts.onClick(thing)
		elseif opts.tooltip and thing.record then
			opts.tooltip.show(thing.record, card) -- a tap
		end
	end)
	card.Parent = opts.Parent

	local api = { card = card }
	-- text: what the pill in the corner says, nil for none; chosen: a green rim
	function api.set(text: string?, chosen: boolean)
		pill.Visible = text ~= nil
		pillText.Text = text or ""
		if border then
			border.Color = if chosen then Colors.leafDark else accent
			border.Thickness = if chosen then 5 else 2.5
			border.Transparency = 0
		end
	end
	function api.setLocked(locked: boolean)
		if cross then
			cross.Visible = not locked
		end
	end
	api.set(if thing.count then "x" .. Util.compact(thing.count) else nil, false)
	return api
end

-- columns: how many rows of words fit beside each other, on phones.
local function tileGrid(parent: Instance, look: Look, columns: number, props: { [string]: any }): ScrollingFrame
	props.Name = "Grid"
	props.Parent = parent
	local scroll = C.scroll(props)
	Theme.padding(scroll, 8, 10, 10, 8)
	local layout = Instance.new("UIGridLayout")
	layout.CellSize = if look.row then UDim2.new(1 / columns, -10, 0, look.height) else UDim2.fromOffset(look.width, look.height)
	layout.CellPadding = UDim2.fromOffset(10, 10)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.HorizontalAlignment = Enum.HorizontalAlignment.Left
	layout.Parent = scroll
	return scroll
end

-------------------------------------------------------------------------------
-- Layout
-------------------------------------------------------------------------------
type Layout = {
	upright: boolean, -- a phone held upright: the offers above each other
	low: boolean, -- a phone held sideways: everything a bit tighter
	phone: boolean,
	look: Look,
	top: number, -- where the board's contents start, under the sign
	text: number, -- the size of plain words
}
local function layoutNow(): Layout
	local room = Window.room()
	local upright, low = room.X < 800, room.Y < 560
	local phone = upright or low
	return {
		upright = upright,
		low = low,
		phone = phone,
		look = if phone
			then { row = true, width = 0, height = 98, words = 0, name = 22, kind = 19, pill = 19 }
			else { row = false, width = 134, height = 160, words = 56, name = 16, kind = 14, pill = 16 },
		top = if low then 60 else 76,
		text = if phone then 22 else 18,
	}
end
local EDGE = C.BOARD_EDGE

local function woodButton(props: { [string]: any })
	props.font = Fonts.western
	props.style = props.style or "wood"
	return C.button(props)
end

-------------------------------------------------------------------------------
-- Offering things
-------------------------------------------------------------------------------
-- What the player wants to offer, ahead of the server's answer, by "kind/id".
local wanted: { [string]: number } = {}
local sending = false

local function offered(kind: string, id: string): number
	local want = wanted[kind .. "/" .. id]
	if want then
		return want
	elseif not view then
		return 0
	elseif kind == "animal" then
		for _, rec in view.mine.animals do
			if rec.uid == id then
				return 1
			end
		end
		return 0
	elseif kind == "coins" then
		return view.mine.coins
	end
	return (if kind == "good" then view.mine.goods else view.mine.items)[id] or 0
end

-- Only the last of several quick presses is sent.
local function setOffer(kind: string, id: string, count: number)
	wanted[kind .. "/" .. id] = count
	if refreshTrade then
		refreshTrade()
	end
	if sending then
		return
	end
	sending = true
	while next(wanted) do
		local key: string = next(wanted) :: any
		local n = wanted[key]
		local slash = string.find(key, "/", 1, true) :: number
		local result = Net.call("OfferTrade", { kind = string.sub(key, 1, slash - 1), id = string.sub(key, slash + 1), count = n })
		if wanted[key] == n or not result.ok then
			wanted[key] = nil
		end
	end
	sending = false
	if refreshTrade then
		refreshTrade()
	end
end

local lastKind = "animal"
local KIND_TABS = { { kind = "animal", name = "Animals" }, { kind = "good", name = "Goods" }, { kind = "item", name = "Items" }, { kind = "coins", name = "Coins" } }
local NOTHING = {
	animal = "You have no animals yet.",
	good = "You have no goods yet. Collect them from your animals.",
	item = "You have no items in your inventory.",
}

-- How many coins: a box to type in, and buttons that grow with what they have.
local function coinPanel(sheet: Frame, layout: Layout, top: number)
	local panel = C.frame({ Name = "Coins", Position = UDim2.fromOffset(10, top), Size = UDim2.new(1, -20, 1, -top - 10), Parent = sheet })
	Theme.list(panel, Enum.FillDirection.Vertical, if layout.low then 8 else 16, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Top)
	Theme.padding(panel, if layout.low then 4 else 24, 0, 0, 0)
	local owns = C.label({ Name = "Owns", Text = "", FontFace = Fonts.western, TextSize = layout.text, TextColor3 = Colors.woodText, TextXAlignment = CENTER, Size = UDim2.new(1, 0, 0, 32), LayoutOrder = 1, Parent = panel })
	local field = C.frame({ Name = "Field", Size = UDim2.fromOffset(440, 66), LayoutOrder = 2, Parent = panel })
	Theme.woodSign(field, 12)
	C.icon(field, UIArt.Icons.Coins, "🪙", 38, 48)
	local box: TextBox = C.make("TextBox", {
		Name = "Box",
		Text = "",
		PlaceholderText = "Type an amount",
		PlaceholderColor3 = Colors.woodTextDim,
		ClearTextOnFocus = false,
		MultiLine = false,
		ClipsDescendants = true,
		FontFace = Fonts.numberHeavy,
		TextSize = 28,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Left,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Position = UDim2.fromOffset(74, 0),
		Size = UDim2.new(1, -86, 1, 0),
		Parent = field,
	})
	local buttons = C.frame({ Name = "Buttons", Size = UDim2.new(1, 0, 0, 52), LayoutOrder = 3, Parent = panel })
	Theme.list(buttons, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	C.label({ Name = "Help", Text = "You can type 250,000 or 2.5M. The other player always sees the exact amount.", TextSize = layout.text - 3, TextColor3 = Colors.woodTextDim, TextXAlignment = CENTER, Size = UDim2.new(1, 0, 0, 50), LayoutOrder = 4, Parent = panel })

	local typing = false
	local function most(): number
		return math.min(math.floor(State.current.coins), Trading.MAX_COINS)
	end
	local function show()
		local n = offered("coins", Trading.COINS)
		box.Text = if n > 0 then Util.commas(n) else ""
	end
	local function put(n: number)
		if view and not view.saving then
			setOffer("coins", Trading.COINS, math.clamp(n, 0, most()))
		end
		show()
	end
	local function commit()
		if not typing then
			return
		end
		typing = false
		local n = if string.match(box.Text, "%S") then Util.parseNumber(box.Text) else 0
		if not n then
			Notifications.show("Type a number, like 250,000 or 2.5M.", "info")
			show()
			return
		elseif n > most() then
			Notifications.show("That's more than you have, so all your coins are in.", "info")
		end
		put(n)
	end
	box.Focused:Connect(function()
		typing = true
	end)
	box.FocusLost:Connect(commit)

	-- With 3,400,000 coins: +10,000, +100,000 and +1M.
	local steps = { 0, 0, 0 }
	local stepButtons = {}
	for i = 1, 3 do
		local _, api = woodButton({ Name = "Plus" .. i, text = "", textSize = 20, Size = UDim2.fromOffset(100, 50), LayoutOrder = i, Parent = buttons, onClick = function()
			commit()
			put(offered("coins", Trading.COINS) + steps[i])
		end })
		stepButtons[i] = api
	end
	for i, choice in { { "Half", 0.5 }, { "All", 1 }, { "None", 0 } } :: { { any } } do
		woodButton({ Name = choice[1], text = choice[1], textSize = 20, Size = UDim2.fromOffset(78, 50), LayoutOrder = 3 + i, Parent = buttons, onClick = function()
			typing = false
			put(math.floor(most() * choice[2]))
		end })
	end

	return {
		commit = commit,
		set = function(shown: boolean)
			panel.Visible = shown
			owns.Text = "You have " .. Util.commas(State.current.coins) .. " coins"
			local size = math.max(2, math.floor(math.log10(math.max(most(), 1)) + 1e-9))
			for i, api in stepButtons do
				steps[i] = 10 ^ (size - 3 + i)
				api.setText("+" .. Util.compact(steps[i]))
			end
			if not typing then
				show()
			end
		end,
	}
end

-- The sheet over the board with everything the player could add. Returns its refresh.
local function picker(board: Frame, win: any, layout: Layout, onDone: () -> ()): () -> ()
	local sheet = C.frame({ Name = "Picker", Active = true, Position = UDim2.fromOffset(EDGE - 6, layout.top), Size = UDim2.new(1, -EDGE * 2 + 12, 1, -layout.top - EDGE + 8), ZIndex = 10, Parent = board })
	Theme.paper(sheet, 10)
	local kind = lastKind
	local chosen: Thing? = nil
	local tiles: { [string]: any } = {}
	local order = 0
	local tooltip = AnimalCard.tooltip(sheet)

	local tabWidth = if layout.upright then 108 else 140
	local bar = 50
	local tabs = C.frame({ Name = "Tabs", Position = UDim2.fromOffset(10, 10), Size = UDim2.new(1, -150, 0, bar), Parent = sheet })
	Theme.list(tabs, Enum.FillDirection.Horizontal, if layout.upright then 5 else 8)
	local grid = tileGrid(sheet, layout.look, if layout.upright then 2 else 3, { Position = UDim2.fromOffset(8, bar + 14) })
	local empty = C.label({ Name = "Empty", Text = "", TextSize = layout.text, TextColor3 = Colors.woodTextDim, TextXAlignment = CENTER, Position = UDim2.new(0, 20, 0, bar + 50), Size = UDim2.new(1, -40, 0, 60), Parent = sheet })

	-- How many of a pile
	local amount = C.frame({ Name = "Amount", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 10, 1, -8), Size = UDim2.new(1, -20, 0, if layout.upright then 104 else 52), Parent = sheet })
	local amountName = C.label({
		Name = "What",
		Text = "",
		FontFace = Fonts.western,
		TextSize = layout.text - 2,
		TextColor3 = Colors.woodText,
		TextXAlignment = if layout.upright then CENTER else Enum.TextXAlignment.Left,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = if layout.upright then UDim2.new(1, 0, 0, 46) else UDim2.new(1, -440, 1, 0),
		Parent = amount,
	})
	local steps = C.frame({ Name = "Steps", AnchorPoint = Vector2.new(if layout.upright then 0.5 else 1, 1), Position = UDim2.fromScale(if layout.upright then 0.5 else 1, 1), Size = UDim2.fromOffset(430, 50), Parent = amount })
	Theme.list(steps, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	local number = C.label({ Name = "Number", Text = "0", FontFace = Fonts.numberHeavy, TextSize = 26, TextScaled = true, TextColor3 = Colors.woodText, TextXAlignment = CENTER, Size = UDim2.fromOffset(80, 34), LayoutOrder = 3, Parent = steps })

	local refresh: () -> ()
	-- How many of a pile they can give: an opened bag of feed stays.
	local function most(thing: Thing): number
		local n = thing.count or 1
		return if thing.kind == "item" and State.current.feedOpen[thing.id] then Trading.sealed(n, true) else n
	end
	local function put(thing: Thing, n: number)
		local count = math.clamp(n, 0, most(thing))
		if count == 0 and n > 0 then
			Notifications.show("That bag is open already, so it can't be traded.", "info")
			return
		end
		setOffer(thing.kind, thing.id, count)
	end
	for i, step in { { "-10", -10 }, { "-1", -1 }, { "+1", 1 }, { "+10", 10 }, { "All", math.huge } } :: { { any } } do
		woodButton({
			Name = "Step" .. step[1],
			text = step[1],
			Size = UDim2.fromOffset(60, 48),
			textSize = 20,
			LayoutOrder = if i < 3 then i else i + 1,
			Parent = steps,
			onClick = function()
				if chosen then
					put(chosen, if step[2] == math.huge then most(chosen) else offered(chosen.kind, chosen.id) + step[2])
				end
			end,
		})
	end

	local coins = coinPanel(sheet, layout, bar + 14)

	local tabButtons = {}
	local function select(to: string)
		kind, lastKind, chosen = to, to, nil
		for _, one in tiles do
			one.card:Destroy()
		end
		tiles, order = {}, 0
		tooltip.hide()
		grid.CanvasPosition = Vector2.zero
		for name, button in tabButtons do
			button.setStyle(if name == to then "woodOn" else "wood")
		end
		refresh()
	end
	for i, tab in KIND_TABS do
		local _, api = woodButton({ Name = "Tab_" .. tab.name, text = tab.name, textSize = layout.text, Size = UDim2.new(0, tabWidth, 1, 0), LayoutOrder = i, Parent = tabs, onClick = function()
			select(tab.kind)
		end })
		tabButtons[tab.kind] = api
	end
	woodButton({ Name = "Done", text = "Done", style = "gold", art = true, textSize = layout.text, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -10, 0, 10), Size = UDim2.fromOffset(124, bar), Parent = sheet, onClick = function()
		coins.commit()
		sheet:Destroy()
		onDone()
	end })

	function refresh()
		coins.set(kind == "coins")
		grid.Visible = kind ~= "coins"
		local own = ownThings(kind)
		local seen = {}
		for _, thing in own do
			seen[thing.id] = true
			local one = tiles[thing.id]
			if not one then
				order += 1
				one = tile(thing, layout.look, {
					group = win.group,
					Parent = grid,
					LayoutOrder = order,
					tooltip = tooltip,
					onClick = function()
						local now = tiles[thing.id].thing
						local n = offered(now.kind, now.id)
						if now.count then
							chosen = now
							if n == 0 then
								put(now, 1)
							else
								refresh()
							end
						else
							put(now, 1 - n)
						end
					end,
				})
				tiles[thing.id] = one
			end
			one.thing = thing
			if chosen and chosen.id == thing.id then
				chosen = thing
			end
			local n = offered(thing.kind, thing.id)
			local text = if thing.count then (if n > 0 then string.format(if layout.look.row then "%s/%s" else "%s of %s", Util.compact(n), Util.compact(thing.count)) else "x" .. Util.compact(thing.count)) elseif n > 0 then "Offered" elseif thing.home then "On farm" else nil
			one.set(text, n > 0)
		end
		for id, one in tiles do
			if not seen[id] then
				tooltip.hide(one.card)
				one.card:Destroy()
				tiles[id] = nil
				if chosen and chosen.id == id then
					chosen = nil
				end
			end
		end
		empty.Text = if #own == 0 then NOTHING[kind] or "" else ""
		amount.Visible = chosen ~= nil
		grid.Size = UDim2.new(1, -16, 1, -(bar + 22) - (if chosen then amount.Size.Y.Offset + 8 else 0))
		if chosen then
			amountName.Text = "How many " .. chosen.name .. "?"
			number.Text = Util.commas(offered(chosen.kind, chosen.id))
		end
	end
	select(kind)
	return refresh
end

-------------------------------------------------------------------------------
-- The board with both offers
-------------------------------------------------------------------------------
type Side = { set: (offer: Trading.Shown, yes: boolean, locked: boolean) -> () }

local function side(parent: Frame, win: any, layout: Layout, title: string, under: string?, tooltip: any, onAdd: (() -> ())?): Side
	Theme.paper(parent, 10)
	local head = if layout.phone then 48 else 44
	C.label({ Name = "Whose", Text = title, FontFace = Fonts.western, TextSize = layout.text + 1, TextColor3 = Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(14, 4), Size = UDim2.new(1, -140, 0, if under then head - 18 else head - 4), Parent = parent })
	if under then
		C.label({ Name = "Account", Text = under, FontFace = Fonts.bodyBold, TextSize = if layout.phone then 16 else 14, TextColor3 = Colors.woodTextDim, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(14, head - 15), Size = UDim2.new(1, -140, 0, 18), Parent = parent })
	end
	local yesPill = C.pill("Accepted", Color3.fromRGB(150, 206, 116), Colors.woodText, { Name = "Yes", textSize = layout.text - 3, stroke = Colors.leafDeep, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -10, 0, 9), ZIndex = 3, Parent = parent })
	local grid = tileGrid(parent, layout.look, if layout.upright then 2 else 1, { Position = UDim2.fromOffset(6, head + 8), Size = UDim2.new(1, -12, 1, -head - 14) })
	local add: TextButton? = nil
	if onAdd then
		if layout.look.row then
			-- beside the title, where it takes no room from the rows
			add = woodButton({ Name = "Add", text = "+ Add", textSize = layout.text, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -134, 0, 6), Size = UDim2.fromOffset(112, 44), Parent = parent, onClick = onAdd })
		else
			add = woodButton({ Name = "Add", text = "+ Add", textSize = layout.text + 1, LayoutOrder = 1000, Parent = grid, onClick = onAdd })
		end
	end
	local empty = C.label({ Name = "Empty", Text = if not onAdd then "Nothing yet" elseif layout.look.row then "Tap + Add to offer something" else "", TextSize = layout.text, TextColor3 = Colors.woodTextDim, TextXAlignment = CENTER, Position = UDim2.new(0, 10, 0, head), Size = UDim2.new(1, -20, 1, -head), Parent = parent })
	local tiles: { [string]: any } = {}
	local border = parent:FindFirstChildOfClass("UIStroke")
	local usual = border and border.Color
	return {
		set = function(offer, yes, locked)
			local seen = {}
			for i, thing in thingsOf(offer) do
				local key = thing.kind .. "/" .. (if thing.kind == "coins" then thing.name else thing.id) -- another amount, another tile
				seen[key] = true
				local one = tiles[key]
				if not one then
					one = tile(thing, layout.look, {
						group = win.group,
						Parent = grid,
						tooltip = tooltip,
						removable = onAdd ~= nil,
						onClick = if onAdd
							then function()
								if view and not view.saving then
									setOffer(thing.kind, thing.id, 0)
								end
							end
							else nil,
					})
					tiles[key] = one
				end
				one.card.LayoutOrder = i
				one.setLocked(locked)
				one.set(if thing.count then "x" .. Util.compact(thing.count) else nil, false)
			end
			for key, one in tiles do
				if not seen[key] then
					tooltip.hide(one.card)
					one.card:Destroy()
					tiles[key] = nil
				end
			end
			yesPill.Visible = yes
			if border then
				border.Color = if yes then Colors.leafDark else usual :: Color3
				border.Thickness = if yes then 5 else 2
			end
			empty.Visible = next(seen) == nil
			if add then
				add.Visible = not locked and Trading.count(offer) < Trading.MAX_KINDS
			end
		end,
	}
end

local function buildTrade(win: any)
	local layout = layoutNow()
	local board = C.board(win.content, { title = "Trade", icon = UIArt.Icons.Trade, emoji = "🤝", signWidth = if layout.phone then 300 else nil, onClose = win.close })
	local first = view :: Trading.View
	local foot = if layout.upright then 122 elseif layout.low then 60 else 64
	local both = C.frame({ Name = "Offers", Position = UDim2.fromOffset(EDGE, layout.top), Size = UDim2.new(1, -EDGE * 2, 1, -layout.top - EDGE - foot + 4), Parent = board })
	local gap = 7
	local mineFrame = C.frame({ Name = "Mine", Size = if layout.upright then UDim2.new(1, 0, 0.5, -gap) else UDim2.new(0.5, -gap, 1, 0), Parent = both })
	local theirsFrame = C.frame({ Name = "Theirs", AnchorPoint = Vector2.one, Position = UDim2.fromScale(1, 1), Size = mineFrame.Size, Parent = both })
	local tooltip = AnimalCard.tooltip(board)
	local refreshPicker: (() -> ())? = nil
	local bar: Frame
	local cross = board:FindFirstChild("Close", true) :: GuiObject?
	-- The sheet lies over the offers. "Done" is its only way out, so nobody leaves the trade by mistake.
	local function pickerUp(up: boolean)
		both.Visible, bar.Visible = not up, not up
		if cross then
			cross.Visible = not up
		end
	end
	local mine = side(mineFrame, win, layout, "You give", nil, tooltip, function()
		if not refreshPicker and view and not view.saving then
			tooltip.hide()
			refreshPicker = picker(board, win, layout, function()
				refreshPicker = nil
				pickerUp(false)
			end)
			pickerUp(true)
		end
	end)
	local theirs = side(theirsFrame, win, layout, first.partner.displayName .. " gives", "@" .. first.partner.name, tooltip, nil)

	bar = C.frame({ Name = "Foot", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, EDGE, 1, -EDGE + 8), Size = UDim2.new(1, -EDGE * 2, 0, foot - 4), Parent = board })
	local note = C.frame({ Name = "Note", Size = if layout.upright then UDim2.new(1, 0, 0, 56) else UDim2.new(1, -290, 1, 0), Parent = bar })
	Theme.woodSign(note, 10)
	local line = C.label({ Name = "Line", Text = "", FontFace = Fonts.bodyHeavy, TextSize = layout.text - 1, LineHeight = 0.95, TextColor3 = Colors.woodText, TextXAlignment = CENTER, Position = UDim2.fromOffset(12, 0), Size = UDim2.new(1, -24, 1, 0), Parent = note })
	local _, yes = woodButton({
		Name = "Accept",
		text = "Accept",
		style = "gold",
		art = true,
		textSize = layout.text + 3,
		AnchorPoint = Vector2.one,
		Position = UDim2.fromScale(1, 1),
		Size = if layout.upright then UDim2.new(1, 0, 0, 58) else UDim2.new(0, 280, 1, 0),
		Parent = bar,
		onClick = function()
			local now = view
			if now then
				Net.call("AcceptTrade", { version = now.version, on = not now.accepted })
			end
		end,
	})

	local words: () -> ()
	local function refresh()
		local now = view
		if not now then
			return
		end
		mine.set(now.mine, now.accepted, now.saving)
		theirs.set(now.theirs, now.theyAccepted, now.saving)
		if now.saving then
			win.keepOpen = true
			local sheet = board:FindFirstChild("Picker")
			if sheet then
				sheet:Destroy()
				pickerUp(false)
			end
			refreshPicker = nil
		elseif refreshPicker then
			refreshPicker()
		end
		words()
	end
	-- The line and the button under the offers.
	function words()
		local now = view
		if not now then
			return
		end
		local who = now.partner.displayName
		local give, get = Trading.count(now.mine), Trading.count(now.theirs)
		local wait = math.ceil(now.acceptFrom - Workspace:GetServerTimeNow())
		local text, color, button, style, on = "", Colors.woodText, "Accept", "gold", true
		if now.saving then
			text, button, on = "Swapping your things...", "One moment...", false
		elseif give + get == 0 then
			text, on = "Add what you want to give. Nothing changes hands until you both accept.", false
		elseif next(wanted) then
			text, button, on = "Changing your offer...", "Wait...", false
		elseif now.accepted then
			text, button, style = "Waiting for " .. who .. " to accept. Any change takes back both yeses.", "Take back my yes", "wood"
		else
			if get == 0 then
				text, color = "Careful: you get nothing for this!", Colors.woodBad
			elseif now.theyAccepted then
				text = who .. " accepted. Look at both offers, then accept too."
			else
				text = "Look at both offers well. A finished trade can't be undone."
			end
			if wait > 0 then
				button, on = "Wait " .. math.min(wait, Trading.LOOK_SECONDS) .. "...", false
			end
		end
		line.Text, line.TextColor3 = text, color
		yes.setText(button)
		yes.setStyle(style)
		yes.setEnabled(on)
	end
	refreshTrade = refresh
	win.maid:give(State.Changed:Connect(refresh))
	refresh()
	task.spawn(function()
		while not win.closed do
			task.wait(0.25)
			words() -- the countdown
		end
	end)
end

local function openTrade()
	makeRoom()
	table.clear(wanted)
	Window.open({
		name = TRADE,
		bare = true,
		clear = true,
		keepOpen = true,
		width = 1080,
		height = if layoutNow().upright then 960 else 680,
		build = buildTrade,
		onClose = function()
			refreshTrade = nil
			-- Closing the board, or opening something else, leaves the trade.
			if view and not view.saving then
				view = nil
				Hud.setTradeActive(false)
				Notifications.show("You left the trade. Nothing changed hands.", "info")
				leaving = true
				Net.request("LeaveTrade", {})
				leaving = false
			end
		end,
	})
end

-- What came out of it.
local function openResult(message: string, got: Trading.Shown)
	Window.open({
		name = "Trade result",
		bare = true,
		clear = true,
		width = 760,
		height = 460,
		build = function(win)
			local layout = layoutNow()
			local board = C.board(win.content, { title = "Traded!", icon = UIArt.Icons.Trade, emoji = "🤝", signWidth = 340, onClose = win.close })
			local paper = C.frame({ Name = "Got", Position = UDim2.fromOffset(EDGE, layout.top), Size = UDim2.new(1, -EDGE * 2, 1, -layout.top - EDGE - 60), Parent = board })
			Theme.paper(paper, 10)
			local things = thingsOf(got)
			C.label({ Name = "Message", Text = message .. (if #things > 0 then " You got:" else " You gave it all away. How kind!"), FontFace = Fonts.western, TextSize = layout.text, TextColor3 = Colors.woodText, TextXAlignment = CENTER, Position = UDim2.fromOffset(10, 6), Size = UDim2.new(1, -20, 0, 52), Parent = paper })
			local grid = tileGrid(paper, layout.look, 2, { Position = UDim2.fromOffset(6, 60), Size = UDim2.new(1, -12, 1, -66) })
			for i, thing in things do
				tile(thing, layout.look, { group = win.group, Parent = grid, LayoutOrder = i })
			end
			woodButton({ Name = "Great", text = "Great!", style = "gold", art = true, textSize = layout.text + 3, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -EDGE + 6), Size = UDim2.fromOffset(240, 54), Parent = board, onClick = win.close })
		end,
	})
end

-------------------------------------------------------------------------------
-- Who to trade with
-------------------------------------------------------------------------------
local askedUntil: { [number]: number } = {} -- by user id
local askers: { { userId: number, name: string, displayName: string, till: number } } = {}

function TradeUI.askState(other: any): (string, boolean, boolean)
	local asksMe = false
	for _, asker in askers do
		asksMe = asksMe or asker.userId == other.UserId
	end
	if other:GetAttribute(Trading.ATTRIBUTE) then
		return "Trading", false, asksMe
	elseif other:GetAttribute(TrainingConfig.BUSY_ATTRIBUTE) then
		return "Busy", false, asksMe
	elseif asksMe then
		return "Say yes!", true, true
	elseif (askedUntil[other.UserId] or 0) > os.clock() then
		return "Asked...", false, false
	end
	return "Ask to trade", true, false
end

function TradeUI.ask(other: any): boolean
	askedUntil[other.UserId] = os.clock() + Trading.ASK_SECONDS
	local ok = Net.call("AskTrade", { userId = other.UserId }).ok
	if not ok then
		askedUntil[other.UserId] = nil
	end
	return ok
end

local function openList()
	Window.open({
		name = LIST,
		bare = true,
		clear = true,
		width = 700,
		height = 560,
		build = function(win)
			local layout = layoutNow()
			local board = C.board(win.content, { title = "Trade", icon = UIArt.Icons.Trade, emoji = "🤝", signWidth = 300, onClose = win.close })
			local paper = C.frame({ Name = "Players", Position = UDim2.fromOffset(EDGE, layout.top), Size = UDim2.new(1, -EDGE * 2, 1, -layout.top - EDGE + 4), Parent = board })
			Theme.paper(paper, 10)
			local title = C.label({ Name = "Title", Text = "", FontFace = Fonts.western, TextSize = layout.text + 2, TextColor3 = Colors.woodText, TextXAlignment = CENTER, Position = UDim2.fromOffset(10, 6), Size = UDim2.new(1, -20, 0, 36), Parent = paper })
			local scroll = C.scroll({ Name = "List", Position = UDim2.fromOffset(8, 46), Size = UDim2.new(1, -16, 1, -54), Parent = paper })
			Theme.padding(scroll, 4, 10, 8, 6)
			Theme.list(scroll, Enum.FillDirection.Vertical, 8)
			local empty = C.label({ Name = "Empty", Text = "Nobody else is here right now. Bring a friend!", TextSize = layout.text, TextColor3 = Colors.woodTextDim, TextXAlignment = CENTER, Position = UDim2.new(0, 20, 0, 90), Size = UDim2.new(1, -40, 0, 60), Parent = paper })
			local rows: { [any]: any } = {}
			local function addRow(other: any)
				local row = C.frame({ Name = "Player_" .. other.UserId, Size = UDim2.new(1, 0, 0, 72), Parent = scroll })
				Theme.woodSign(row, 12)
				local face = C.make("ImageLabel", { Name = "Face", Image = string.format("rbxthumb://type=AvatarHeadShot&id=%d&w=150&h=150", other.UserId), BackgroundColor3 = Colors.paperInset, BorderSizePixel = 0, Position = UDim2.fromOffset(8, 8), Size = UDim2.fromOffset(56, 56), Parent = row })
				Theme.corner(face, 999)
				C.label({ Name = "PlayerName", Text = other.DisplayName, FontFace = Fonts.western, TextSize = layout.text + 1, TextColor3 = Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(76, 9), Size = UDim2.new(1, -268, 0, 30), Parent = row })
				C.label({ Name = "Account", Text = "@" .. other.Name, FontFace = Fonts.bodyBold, TextSize = if layout.phone then 18 else 15, TextColor3 = Colors.woodTextDim, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(76, 38), Size = UDim2.new(1, -268, 0, 24), Parent = row })
				local _, api = woodButton({ Name = "Ask", text = "Ask", style = "gold", art = true, textSize = layout.text, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -10, 0.5, 0), Size = UDim2.fromOffset(172, 52), Parent = row, onClick = function()
					TradeUI.ask(other)
				end })
				return { row = row, api = api }
			end
			local function refresh()
				local here = {}
				local others = Players:GetPlayers()
				table.sort(others, function(a: any, b: any)
					return string.lower(a.DisplayName) < string.lower(b.DisplayName)
				end)
				for i, other: any in others do
					if other == localPlayer then
						continue
					end
					here[other] = true
					rows[other] = rows[other] or addRow(other)
					local one = rows[other]
					local text, on, asksMe = TradeUI.askState(other)
					one.row.LayoutOrder = if asksMe then i - 1000 else i -- on top
					one.api.setText(text)
					one.api.setEnabled(on)
				end
				for other, one in rows do
					if not here[other] then
						one.row:Destroy()
						rows[other] = nil
					end
				end
				empty.Visible = next(rows) == nil
				title.Text = if askers[1] then askers[1].displayName .. " wants to trade with you!" else "Who do you want to trade with?"
			end
			task.spawn(function()
				while not win.closed do
					refresh()
					task.wait(0.5)
				end
			end)
		end,
	})
end

function TradeUI.toggle()
	local name = Window.current and Window.current.name
	if name == LIST or name == TRADE then
		Window.close()
	elseif view then
		openTrade()
	else
		openList()
	end
end

-------------------------------------------------------------------------------
-- The question
-------------------------------------------------------------------------------
local question: { gui: ScreenGui, userId: number }? = nil

local function dropAsker(userId: number)
	for i = #askers, 1, -1 do
		if askers[i].userId == userId then
			table.remove(askers, i)
		end
	end
end

local showQuestion: () -> ()
local function answer(userId: number, yes: boolean)
	dropAsker(userId)
	showQuestion()
	Net.call("AnswerTrade", { userId = userId, yes = yes })
end

-- The first one who is asking, unless something else has the screen.
function showQuestion()
	local now = os.clock()
	for i = #askers, 1, -1 do
		if askers[i].till <= now then
			table.remove(askers, i)
		end
	end
	-- The list of players says it itself, and has the button to say yes.
	local listed = Window.current ~= nil and Window.current.name == LIST
	local asker = if view or listed or isBusy() then nil else askers[1]
	if question and (not asker or question.userId ~= asker.userId) then
		question.gui:Destroy()
		question = nil
	end
	if question or not asker then
		return
	end
	local gui, root = C.screen("FV_TradeAsk", 30)
	question = { gui = gui, userId = asker.userId }
	local _, body = C.panel({ Name = "Question", style = "board", sign = "Want to trade?", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, math.max(96, DockLayout.under + DockLayout.UNDER_GAP + C.PANEL_SIGN)), Size = UDim2.fromOffset(430, 196), Parent = root })
	C.label({ Name = "Who", Text = string.format("%s (@%s) wants to trade with you.", asker.displayName, asker.name), FontFace = Fonts.bodyHeavy, TextSize = 21, TextColor3 = Colors.woodText, TextXAlignment = CENTER, Size = UDim2.new(1, 0, 1, -62), Parent = body })
	for i, choice in { { "No thanks", "wood", false }, { "Trade", "woodOn", true } } :: { { any } } do
		woodButton({ Name = if choice[3] then "Yes" else "No", text = choice[1], style = choice[2], textSize = 21, AnchorPoint = Vector2.new(i - 1, 1), Position = UDim2.fromScale(i - 1, 1), Size = UDim2.new(0.5, -5, 0, 54), Parent = body, onClick = function()
			answer(asker.userId, choice[3])
		end })
	end
end

-------------------------------------------------------------------------------
-- From the server
-------------------------------------------------------------------------------
local function onTrade(info: any)
	if info.kind == "ask" then
		dropAsker(info.userId)
		table.insert(askers, { userId = info.userId, name = tostring(info.name), displayName = tostring(info.displayName), till = os.clock() + info.seconds })
		showQuestion()
	elseif info.kind == "askOver" then
		dropAsker(info.userId)
		showQuestion()
	elseif info.kind == "view" and not leaving then
		local new = view == nil
		view = info.view
		if new then
			table.clear(askedUntil)
			showQuestion()
			Hud.setTradeActive(true)
			openTrade()
		elseif refreshTrade then
			refreshTrade()
		end
	elseif info.kind == "over" then
		view = nil
		Hud.setTradeActive(false)
		if Window.current and Window.current.name == TRADE then
			Window.close()
		end
		if info.done and info.got and not isBusy() then
			openResult(info.message, info.got)
		elseif info.message then
			Notifications.show(info.message, if info.done then "success" else "info")
		end
	end
end

function TradeUI.start(player: any, busy: () -> boolean, room: () -> ())
	localPlayer, isBusy, makeRoom = player, busy, room
	Net.Trade:Connect(onTrade)
	Players.PlayerRemoving:Connect(function(other)
		askedUntil[other.UserId] = nil
	end)
	task.spawn(function()
		while true do
			task.wait(0.5)
			if #askers > 0 or question then
				showQuestion() -- its time may be over, or the screen busy
			end
		end
	end)
end

return TradeUI
