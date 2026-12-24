-- Hank's Trading Post (docs/ORDERS.md), drawn as wooden signs and paper notes.
--   TradingUI.start(player)       hooks the prompts and the show stand
--   TradingUI.openMenu(anchor?)   Hank's three choices: orders, sell what you hold, sell all
--   TradingUI.openOrders(anchor?) the board: ten orders, and advertising an item
--
-- Prices and orders come from Shared/Config/Orders.luau and PlayerState.orders;
-- server/Services/OrderService.luau decides everything.
local CollectionService = game:GetService("CollectionService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Goods = require(Shared.Config.Goods)
local Orders = require(Shared.Config.Orders)
local Good = require(Shared.Models.Good)

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local AnimalCard = require(script.Parent.AnimalCard)
local Window = require(script.Parent.Window)
local Viewport = require(script.Parent.Viewport)
local Notifications = require(script.Parent.Notifications)
local Context = require(script.Parent.Parent.Context)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local TradingUI = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local rgb = Color3.fromRGB

local MENU, BOARD = "Trading menu", "Order board"
local COLUMNS = 5
local NOTES_HEIGHT = 474 -- two rows of notes with three items each
local PAPER_TOP, PAPER_BOTTOM = rgb(255, 246, 222), rgb(240, 222, 184)
local PAPER_EDGE = rgb(176, 136, 88)
local PINS = { rgb(204, 74, 66), rgb(232, 190, 98), rgb(96, 156, 208) }
-- Text colours for size classes on paper.
local CLASS_COLORS = { Big = rgb(28, 82, 138), Huge = rgb(104, 44, 152), Gigantic = rgb(140, 72, 0) }

-- What the player is really paid, with the rebirth bonus.
local function paid(coins: number): number
	return math.floor(coins * State.current.rebirth.coinMultiplier + 0.5)
end

local function plural(n: number, word: string): string
	return string.format("%s %s%s", Util.commas(n), word, if n == 1 then "" else "s")
end

local function centred(props: { [string]: any }): TextLabel
	props.TextXAlignment = Enum.TextXAlignment.Center
	return C.label(props)
end

-- Four nail heads in the corners of a wooden board.
local function nails(board: GuiObject)
	for _, at in { UDim2.fromOffset(16, 16), UDim2.new(1, -16, 0, 16), UDim2.new(0, 16, 1, -16), UDim2.new(1, -16, 1, -16) } do
		local nail = C.frame({ Name = "Nail", AnchorPoint = Vector2.new(0.5, 0.5), Position = at, Size = UDim2.fromOffset(9, 9), BackgroundTransparency = 0, BackgroundColor3 = Colors.woodEdge, ZIndex = 2, Parent = board })
		Theme.corner(nail, 999)
	end
end

-- The wooden board that fills a bare window, with its title and close button.
-- The planks are single frames, since a gradient can't be darker between them.
local function woodenWindow(win: any, title: string): Frame
	local board = C.frame({ Name = "Board", Size = UDim2.fromScale(1, 1), ClipsDescendants = true, Parent = win.content })
	Theme.woodSign(board, Theme.Radius.large)
	for i = 1, 5 do
		C.frame({ Name = "Groove", Position = UDim2.new(0, 0, i / 6, 0), Size = UDim2.new(1, 0, 0, 3), BackgroundTransparency = 0.45, BackgroundColor3 = Colors.woodGroove, Parent = board })
	end
	nails(board)
	C.label({
		Name = "Title",
		Text = title,
		FontFace = Fonts.western,
		TextSize = 32,
		TextColor3 = Colors.woodText,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Position = UDim2.fromOffset(34, 14),
		Size = UDim2.new(1, -110, 0, 44),
		ZIndex = 2,
		Parent = board,
	})
	local close = C.closeButton(board, win.close, true)
	close.AnchorPoint = Vector2.new(1, 0)
	close.Position = UDim2.new(1, -30, 0, 16)
	close.ZIndex = 4
	return board
end

local function paper(props: { [string]: any }): Frame
	local note = C.frame(props)
	note.BackgroundTransparency = 0
	note.BackgroundColor3 = Colors.white
	Theme.corner(note, 6)
	Theme.gradient(note, PAPER_TOP, PAPER_BOTTOM)
	Theme.stroke(note, PAPER_EDGE, 1.5, 0)
	return note
end

local function picture(parent: Instance, win: any, key: string, size: number, props: { [string]: any }?): ViewportFrame
	local opts: { [string]: any } = props or {}
	opts.group = win.group
	opts.Size = UDim2.fromOffset(size, size)
	opts.spin = opts.spin == true
	opts.yaw, opts.pitch = 24, 16
	return Viewport.create(parent, function()
		return Good.build(key)
	end, opts)
end

-- Closes the window when the player walks off.
local function stayNear(win: any, anchor: BasePart?)
	if anchor then
		Window.closeWhenFar(win, anchor.Position)
	end
end

---------------------------------------------------------------------------
-- The order board
---------------------------------------------------------------------------

-- One order: who wants it, what they want, what they pay. Returns refresh().
local function orderNote(win: any, parent: Instance, index: number, order: Orders.Order): () -> ()
	local column, row = (index - 1) % COLUMNS, (index - 1) // COLUMNS
	local note = paper({
		Name = "Order" .. index,
		Position = UDim2.new(column / COLUMNS, 6, row / 2, 8),
		Size = UDim2.new(1 / COLUMNS, -12, 0.5, -14),
		Rotation = if index % 2 == 0 then 0.6 else -0.6, -- pinned up by hand
		Parent = parent,
	})
	local pin = C.frame({ Name = "Pin", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 4), Size = UDim2.fromOffset(14, 14), BackgroundTransparency = 0, BackgroundColor3 = PINS[index % #PINS + 1], ZIndex = 3, Parent = note })
	Theme.corner(pin, 999)
	Theme.stroke(pin, Theme.shade(pin.BackgroundColor3, -0.4), 1.5, 0)
	centred({ Name = "Buyer", Text = order.buyer, FontFace = Fonts.western, TextSize = 16, TextColor3 = Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(6, 12), Size = UDim2.new(1, -12, 0, 22), Parent = note })

	local counts: { { label: TextLabel, item: Orders.Item } } = {}
	for i, item in order.items do
		local good, class = Goods.parse(item.key)
		if not good then
			continue
		end
		local line = C.frame({ Name = "Item" .. i, Position = UDim2.fromOffset(8, 38 + (i - 1) * 44), Size = UDim2.new(1, -16, 0, 42), Parent = note })
		picture(line, win, item.key, 40, { Position = UDim2.fromOffset(0, 1) })
		C.label({
			Name = "Name",
			Text = Goods.label(item.key),
			FontFace = Fonts.bodyHeavy,
			TextSize = 15,
			TextColor3 = if class then CLASS_COLORS[class] else Colors.woodText,
			TextWrapped = false,
			TextTruncate = Enum.TextTruncate.AtEnd,
			Position = UDim2.fromOffset(46, 3),
			Size = UDim2.new(1, -46, 0, 18),
			Parent = line,
		})
		C.label({ Name = "Source", Text = good.source, FontFace = Fonts.bodyBold, TextSize = 14, TextColor3 = Colors.woodTextDim, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(46, 21), Size = UDim2.new(1, -82, 0, 17), Parent = line })
		counts[i] = {
			label = C.label({ Name = "Count", FontFace = Fonts.number, TextSize = 15, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, 0, 0, 21), Size = UDim2.fromOffset(40, 17), Parent = line }),
			item = item,
		}
	end

	local _, price = C.price(paid(order.pay), { textSize = 18, color = Colors.woodText, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 10, 1, -15), Parent = note })
	local sending = false
	local refresh: () -> ()
	local fillButton, fill = C.button({
		Name = "Fill",
		text = "Fill",
		style = "woodOn",
		textSize = 16,
		AnchorPoint = Vector2.new(1, 1),
		Position = UDim2.new(1, -8, 1, -10),
		Size = UDim2.fromOffset(72, 34),
		Parent = note,
		onClick = function()
			if sending then
				return
			end
			sending = true
			refresh()
			local result = Net.call("FillOrder", { window = State.current.orders.window, index = index })
			sending = false
			if result.ok then
				Notifications.show(string.format("%s paid you %s coins!", order.buyer, Util.commas(result.paid)), "success")
			end
			if not win.closed and note.Parent then
				refresh()
			end
		end,
	})
	local stamp = centred({ Name = "Stamp", Text = "FILLED", FontFace = Fonts.headingHeavy, TextSize = 26, TextColor3 = Colors.woodGood, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(130, 44), Rotation = -14, Visible = false, ZIndex = 5, Parent = note })
	stamp.BackgroundTransparency = 0.12
	stamp.BackgroundColor3 = PAPER_TOP
	Theme.corner(stamp, 8)
	Theme.stroke(stamp, Colors.woodGood, 3, 0)

	function refresh()
		local current = State.current.orders.list[index]
		if not current then
			return
		end
		for _, count in counts do
			local have = State.current.goods[count.item.key] or 0
			count.label.Text = string.format("%d/%d", math.min(have, count.item.count), count.item.count)
			count.label.TextColor3 = if have >= count.item.count then Colors.woodGood else Colors.woodBad
			count.label.Visible = not current.done
		end
		price.set(paid(order.pay))
		stamp.Visible = current.done
		fillButton.Visible = not current.done
		fill.setEnabled(not sending and Orders.canFill(current, State.current.goods))
	end
	refresh()
	return refresh
end

local function ownedKeys(): { string }
	local keys = {}
	for key, count in State.current.goods do
		if count > 0 and Goods.parse(key) then
			table.insert(keys, key)
		end
	end
	table.sort(keys, function(a, b)
		local pa, pb = Orders.price(a), Orders.price(b)
		return if pa == pb then a < b else pa > pb
	end)
	return keys
end

-- The shelf under the board: pick an item you own and advertise it.
local function advertiseShelf(win: any, board: Frame): () -> ()
	local shelf = paper({ Name = "Advertise", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 34, 1, -26), Size = UDim2.new(1, -68, 0, 116), Parent = board })
	C.label({ Name = "Heading", Text = "Advertise an item", FontFace = Fonts.western, TextSize = 20, TextColor3 = Colors.woodText, TextWrapped = false, Position = UDim2.fromOffset(16, 10), Size = UDim2.fromOffset(260, 26), Parent = shelf })
	local hint = C.label({ Name = "Hint", FontFace = Fonts.bodyBold, TextSize = 15, TextColor3 = Colors.woodTextDim, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(16, 38), Size = UDim2.fromOffset(270, 72), Parent = shelf })

	local slot = C.frame({ Name = "Slot", Position = UDim2.fromOffset(300, 14), Size = UDim2.fromOffset(88, 88), BackgroundTransparency = 0, BackgroundColor3 = rgb(222, 198, 152), Parent = shelf })
	Theme.corner(slot, 12)
	Theme.stroke(slot, Colors.woodEdge, 2.5, 0)
	local slotText = centred({ Name = "Empty", Text = "Pick an item", FontFace = Fonts.bodyBold, TextSize = 15, TextColor3 = Colors.woodTextDim, Size = UDim2.fromScale(1, 1), Parent = slot })

	local list = C.scroll({
		Name = "Owned",
		Position = UDim2.fromOffset(402, 14),
		Size = UDim2.new(1, -402 - 190, 0, 88),
		ScrollingDirection = Enum.ScrollingDirection.X,
		AutomaticCanvasSize = Enum.AutomaticSize.X,
		HorizontalScrollBarInset = Enum.ScrollBarInset.ScrollBar,
		ScrollBarImageColor3 = Colors.woodEdge,
		Parent = shelf,
	})
	Theme.padding(list, 4)
	Theme.list(list, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Top)
	local none = C.label({ Name = "None", Text = "You have no items yet. Collect some from your animals first.", FontFace = Fonts.bodyBold, TextSize = 16, TextColor3 = Colors.woodTextDim, Position = UDim2.fromOffset(410, 14), Size = UDim2.new(1, -410 - 190, 0, 88), Parent = shelf })

	local chosen: string? = State.current.orders.shown
	local sending = false
	local refresh: () -> ()
	local _, go = C.button({
		Name = "Go",
		style = "woodOn",
		font = Fonts.western,
		textSize = 18,
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -16, 0.5, 0),
		Size = UDim2.fromOffset(160, 56),
		Parent = shelf,
		onClick = function()
			local key = chosen
			if sending or not key then
				return
			end
			sending = true
			refresh()
			local result = Net.call("ShowGood", { key = key })
			sending = false
			if result.ok then
				Notifications.show(string.format("Hank is advertising your %s. The next orders will ask for it.", Goods.label(key)), "success")
			end
			if not win.closed then
				refresh()
			end
		end,
	})

	local tiles: { [string]: { button: TextButton, api: any, count: TextLabel } } = {}
	local slotKey: string? = nil
	local slotPicture: ViewportFrame? = nil
	function refresh()
		local shown = State.current.orders.shown
		local keys = ownedKeys()
		local owned: { [string]: boolean } = {}
		for i, key in keys do
			owned[key] = true
			local tile = tiles[key]
			if not tile then
				local button, api = C.button({
					Name = key,
					style = "wood",
					Size = UDim2.fromOffset(72, 72),
					Parent = list,
					onClick = function()
						chosen = key
						refresh()
					end,
				})
				picture(button, win, key, 60, { Position = UDim2.fromOffset(6, 2) })
				local badge = C.woodPill("", { Name = "Count", AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, 0, 1, 0), ZIndex = 4, Parent = button })
				local _, class = Goods.parse(key)
				if class then
					local colors = AnimalCard.CLASS_COLORS[class]
					C.pill(class, colors[1], colors[2], { Name = "SizeClass", Position = UDim2.fromOffset(-2, -2), ZIndex = 4, Parent = button })
				end
				tile = { button = button, api = api, count = badge:FindFirstChild("Text") :: TextLabel }
				tiles[key] = tile
			end
			tile.button.LayoutOrder = i
			tile.count.Text = Util.compact(State.current.goods[key])
			tile.api.setStyle(if key == chosen then "woodOn" else "wood")
		end
		for key, tile in tiles do
			if not owned[key] then
				tile.button:Destroy()
				tiles[key] = nil
			end
		end
		if chosen and not owned[chosen] and chosen ~= shown then
			chosen = nil
		end
		none.Visible = #keys == 0
		if chosen ~= slotKey then
			slotKey = chosen
			if slotPicture then
				slotPicture:Destroy()
				slotPicture = nil
			end
			if chosen then
				slotPicture = picture(slot, win, chosen, 80, { Position = UDim2.fromOffset(4, 4), spin = true })
			end
		end
		slotText.Visible = chosen == nil
		hint.Text = if chosen and chosen == shown
			then string.format("Hank is telling everyone about your %s!", Goods.label(chosen))
			elseif chosen then string.format("At least %d of the next orders will ask for %s. You keep the item.", Orders.SHOWN_MIN, Goods.label(chosen))
			else string.format("At least %d of the next orders will ask for it. You keep the item.", Orders.SHOWN_MIN)
		go.setText(if sending then "..." elseif chosen and chosen == shown then "Advertised!" else "Advertise")
		go.setEnabled(chosen ~= nil and chosen ~= shown and not sending)
	end
	refresh()
	return refresh
end

function TradingUI.openOrders(anchor: BasePart?)
	Window.open({
		name = BOARD,
		bare = true,
		width = 1160,
		height = 730,
		build = function(win)
			local board = woodenWindow(win, "Order Board")
			stayNear(win, anchor)
			local clock = C.woodPill("", { Name = "Clock", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -86, 0, 22), textSize = 17, ZIndex = 2, Parent = board })
			local clockText = clock:FindFirstChild("Text") :: TextLabel

			-- The notes keep their height; on a small screen they scroll.
			local pane = C.scroll({
				Name = "Pane",
				Position = UDim2.fromOffset(28, 64),
				Size = UDim2.new(1, -56, 1, -64 - 148),
				CanvasSize = UDim2.fromOffset(0, NOTES_HEIGHT),
				AutomaticCanvasSize = Enum.AutomaticSize.None,
				ScrollBarImageColor3 = Colors.woodEdge,
				Parent = board,
			})
			local notes = C.frame({ Name = "Notes", Size = UDim2.new(1, 0, 0, NOTES_HEIGHT), Parent = pane })
			local refreshNotes: { () -> () } = {}
			local shownWindow: number? = nil
			local function refresh()
				local orders = State.current.orders
				if orders.window ~= shownWindow then
					shownWindow = orders.window
					notes:ClearAllChildren()
					table.clear(refreshNotes)
					for i, order in orders.list do
						refreshNotes[i] = orderNote(win, notes, i, order)
					end
				end
				for _, fn in refreshNotes do
					fn()
				end
			end
			refresh()
			local refreshShelf = advertiseShelf(win, board)
			win.maid:give(State.Changed:Connect(function()
				refresh()
				refreshShelf()
			end))
			win.maid:give(RunService.Heartbeat:Connect(function()
				local text = "New orders in " .. Util.clock(State.current.orders.endsAt - os.time())
				if clockText.Text ~= text then
					clockText.Text = text
				end
			end))
		end,
	})
end

---------------------------------------------------------------------------
-- Hank's menu
---------------------------------------------------------------------------

local function heldKey(): string?
	local held = Context.player and Context.player:GetAttribute("HeldGood")
	return if type(held) == "string" and Goods.parse(held) then held else nil
end

local function fillable(): number
	local n = 0
	for _, order in State.current.orders.list do
		if not order.done and Orders.canFill(order, State.current.goods) then
			n += 1
		end
	end
	return n
end

-- A wide wooden button with a line of small print. Returns setText(title, detail) and the api.
local function choice(parent: Instance, order: number, style: string, onClick: () -> ())
	local button, api = C.button({ Name = "Choice" .. order, style = style, Size = UDim2.new(1, 0, 0, 74), LayoutOrder = order, Parent = parent, onClick = onClick })
	local title = centred({ Name = "Title", FontFace = Fonts.western, TextSize = 21, TextColor3 = Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(10, 9), Size = UDim2.new(1, -20, 0, 28), Parent = button })
	local detail = centred({ Name = "Detail", FontFace = Fonts.bodyBold, TextSize = 16, TextColor3 = Colors.woodTextDim, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(10, 42), Size = UDim2.new(1, -20, 0, 22), Parent = button })
	return function(titleText: string, detailText: string)
		title.Text = titleText
		detail.Text = detailText
	end, api
end

function TradingUI.openMenu(anchor: BasePart?)
	Window.open({
		name = MENU,
		bare = true,
		width = 520,
		height = 440,
		build = function(win)
			local board = woodenWindow(win, Orders.TRADER.title)
			stayNear(win, anchor)
			local speech = paper({ Name = "Speech", Position = UDim2.fromOffset(34, 68), Size = UDim2.new(1, -68, 0, 78), Parent = board })
			local words = centred({ Name = "Words", FontFace = Fonts.bodyBold, TextSize = 18, TextColor3 = Colors.woodText, Position = UDim2.fromOffset(14, 0), Size = UDim2.new(1, -28, 1, 0), Parent = speech })
			local column = C.frame({ Name = "Choices", Position = UDim2.fromOffset(34, 160), Size = UDim2.new(1, -68, 1, -180), Parent = board })
			Theme.list(column, Enum.FillDirection.Vertical, 10, Enum.HorizontalAlignment.Center)

			local confirming, sending = false, false
			local refresh: () -> ()
			local function sell(action: string, payload: any)
				if sending then
					return
				end
				sending = true
				refresh()
				local result = Net.call(action, payload)
				sending, confirming = false, false
				if result.ok then
					Notifications.show(string.format("Sold for %s coins.", Util.commas(result.paid)), "success")
				end
				if not win.closed then
					refresh()
				end
			end

			local setOrders, ordersApi = choice(column, 1, "woodOn", function()
				if confirming then
					confirming = false
					refresh()
				else
					TradingUI.openOrders(anchor)
				end
			end)
			local setHeld, heldApi = choice(column, 2, "wood", function()
				local key = heldKey()
				if key then
					sell("SellHeldGood", { key = key })
				end
			end)
			local setAll, allApi = choice(column, 3, "wood", function()
				if confirming then
					sell("SellAllGoods", { confirmed = true })
				else
					confirming = true
					refresh()
				end
			end)

			function refresh()
				local ready = fillable()
				local value, count = Orders.pileValue(State.current.goods)
				if count == 0 then
					confirming = false
				end
				local key = heldKey()
				heldApi.button.Visible = not confirming
				ordersApi.setEnabled(not sending)
				heldApi.setEnabled(key ~= nil and not sending)
				allApi.setEnabled(count > 0 and not sending)
				allApi.setStyle(if confirming then "woodOff" else "wood")
				if confirming then
					words.Text = if ready > 0
						then string.format("Sure about that? You could fill %s with these, and orders pay a lot more.", plural(ready, "order"))
						else "Sure about that? Orders pay two to three times as much, if you can wait for the right one."
					setOrders("Not yet", "Keep my items")
					setAll("Yes, sell it all", string.format("%s for %s coins", plural(count, "item"), Util.commas(paid(value))))
				else
					words.Text = "Howdy! Orders pay best, but I'll buy anything your animals give."
					setOrders("See the orders", if ready > 0 then string.format("You can fill %s right now", plural(ready, "order")) else "They pay two to three times as much")
					setHeld("Sell what I'm holding", if key then string.format("%s for %s coins", Goods.label(key), Util.commas(paid(Orders.price(key)))) else "Take an item from your inventory first")
					setAll("Sell everything", if count > 0 then string.format("%s for %s coins", plural(count, "item"), Util.commas(paid(value))) else "You have no items yet")
				end
			end
			refresh()
			win.maid:give(State.Changed:Connect(refresh))
			if Context.player then
				win.maid:give(Context.player:GetAttributeChangedSignal("HeldGood"):Connect(refresh))
			end
		end,
	})
end

---------------------------------------------------------------------------
-- The show stand: your own advertised item turns on Hank's cushion. Every
-- player sees their own.
---------------------------------------------------------------------------
local standKey: string? = nil
local standModels: { [BasePart]: Model } = {}

local function dressStand(spot: BasePart)
	local old = standModels[spot]
	if old then
		old:Destroy()
		standModels[spot] = nil
	end
	if not standKey or not spot:IsDescendantOf(workspace) then
		return
	end
	local model = Good.build(standKey)
	local _, size = model:GetBoundingBox()
	model:ScaleTo(model:GetScale() * math.min(1, 2.6 / math.max(size.X, size.Z)))
	model:PivotTo(spot.CFrame)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
		end
	end
	model:SetAttribute("SpinAxis", Vector3.yAxis)
	model:SetAttribute("SpinSpeed", 40)
	model:AddTag("FV_Spin") -- turned by Animator.luau
	model.Parent = workspace
	standModels[spot] = model
end

function TradingUI.start(player: Player)
	ProximityPromptService.PromptTriggered:Connect(function(prompt, who)
		if who ~= player then
			return
		end
		local kind = prompt:GetAttribute("Trading")
		local anchor = prompt.Parent :: BasePart
		if kind == "trader" then
			TradingUI.openMenu(anchor)
		elseif kind == "board" then
			TradingUI.openOrders(anchor)
		end
	end)
	State.Changed:Connect(function()
		if State.current.orders.shown ~= standKey then
			standKey = State.current.orders.shown
			for _, spot in CollectionService:GetTagged("FV_ShowSpot") do
				dressStand(spot :: BasePart)
			end
		end
	end)
	CollectionService:GetInstanceAddedSignal("FV_ShowSpot"):Connect(function(spot)
		dressStand(spot :: BasePart)
	end)
	CollectionService:GetInstanceRemovedSignal("FV_ShowSpot"):Connect(function(spot)
		local model = standModels[spot :: BasePart]
		if model then
			model:Destroy()
			standModels[spot :: BasePart] = nil
		end
	end)
end

return TradingUI
