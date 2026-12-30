-- Hank's Trading Post (docs/ORDERS.md), drawn as wooden signs and paper notes.
--   TradingUI.start(player)       hooks the prompts and the show stand
--   TradingUI.openMenu(anchor?)   Hank's four choices: orders, sell what you hold, sell all, sell animals (SellAnimals.luau)
--   TradingUI.openOrders(anchor?) the board: ten orders, and advertising an item
--
-- Prices and orders come from Shared/Config/Orders.luau and PlayerState.orders;
-- server/Services/OrderService.luau decides everything.
local CollectionService = game:GetService("CollectionService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Finishes = require(Shared.Config.Finishes)
local Goods = require(Shared.Config.Goods)
local Orders = require(Shared.Config.Orders)
local UIArt = require(Shared.Config.UIArt)
local Good = require(Shared.Models.Good)

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local AnimalCard = require(script.Parent.AnimalCard)
local SellAnimals = require(script.Parent.SellAnimals)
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
local PINS = { rgb(204, 74, 66), rgb(232, 190, 98), rgb(96, 156, 208) }
local SHORT_FROM = 1e6 -- coins: from here on a note says "31.2M", which stays clear of its button
local GOLD_TOP, GOLD_BOTTOM = rgb(255, 240, 178), rgb(250, 206, 104) -- the best order's paper

-- How the order board is laid out, by the room the screen has for it.
type Note = {
	columns: number,
	row: number, -- height of a row of notes with three items each
	top: number, -- where the items start on a note
	line: number, -- height of one item
	buyer: number, item: number, more: number, price: number, -- text sizes
	fill: Vector2, fillText: number,
}
type Layout = {
	id: string,
	size: Vector2, -- of the board, at most
	upright: boolean, -- everything under each other, for a phone held upright
	tight: boolean, -- a small phone on its side: a shorter header
	shelfScrolls: boolean, -- too low for the shelf to stay in view, so it goes under the notes
	header: number, -- height of what is above the notes
	shelf: number, -- height of the shelf
	note: Note,
}
local WIDE_NOTE: Note = { columns = 5, row = 224, top = 36, line = 33, buyer = 16, item = 15, more = 14, price = 20, fill = Vector2.new(72, 34), fillText = 16 }
local TIGHT_NOTE = table.clone(WIDE_NOTE)
TIGHT_NOTE.columns = 4
local UPRIGHT_NOTE: Note = { columns = 2, row = 274, top = 46, line = 40, buyer = 21, item = 20, more = 17, price = 25, fill = Vector2.new(98, 44), fillText = 20 }

local function layoutFor(room: Vector2): Layout
	if room.X < 960 then
		return { id = "upright", size = Vector2.new(720, 1240), upright = true, tight = false, shelfScrolls = room.Y < 800, header = 204, shelf = 286, note = UPRIGHT_NOTE }
	end
	local tight = room.X < 1130
	local low = room.Y < 500
	return { id = (if tight then "tight" else "wide") .. (if low then " low" else ""), size = Vector2.new(1160, 730), upright = false, tight = tight, shelfScrolls = low, header = 104, shelf = 116, note = if tight then TIGHT_NOTE else WIDE_NOTE }
end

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

-- The wooden board that fills a bare window, with its title and close button.
local function woodenWindow(win: any, title: string): Frame
	local board = C.frame({ Name = "Board", Size = UDim2.fromScale(1, 1), ClipsDescendants = true, Parent = win.content })
	Theme.woodWall(board, Theme.Radius.large)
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

local function paper(props: { [string]: any }, top: Color3?, bottom: Color3?): Frame
	local note = C.frame(props)
	Theme.paper(note, 6, top, bottom)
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

-- How many times plain selling an order pays, to the one decimal its star shows.
local function shownTimes(order: Orders.Order): number
	return math.floor(order.pay / math.max(1, Orders.sellValue(order)) * 10 + 0.5) / 10
end

-- A gold star with "2.6x" on it: what an order pays against plain selling.
local function burst(parent: Instance, times: number): Frame
	local star = C.frame({ Name = "Burst", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(1, -20, 0, 15), Size = UDim2.fromOffset(38, 38), Rotation = 8, ZIndex = 4, Parent = parent })
	-- Three turned squares make the points; a larger dark set behind is the outline.
	for i = 0, 5 do
		local rim = if i < 3 then 3 else 0
		local square = C.frame({ Name = "Point", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, rim, 1, rim), Rotation = i % 3 * 30, BackgroundTransparency = 0, BackgroundColor3 = if i < 3 then Colors.goldDark else Colors.gold, ZIndex = if i < 3 then 3 else 4, Parent = star })
		Theme.corner(square, 4)
	end
	centred({ Name = "Times", Text = string.format("%.1fx", times), FontFace = Fonts.number, TextSize = 16, TextColor3 = Colors.woodText, TextWrapped = false, Size = UDim2.fromScale(1, 1), ZIndex = 5, Parent = star })
	return star
end

local function sizeText(size: Orders.Size): string
	return string.format("%s %sx", size.id, tostring(size.times))
end

local function finishText(finish: Finishes.Finish): string
	return string.format("%s %sx", finish.name, tostring(finish.times))
end

-- "Normal", "Big 1.5x", "Gold 1.75x" or "Big Gold": a choice for one item of an order.
local function choiceText(key: string): string
	local _, class, finishId = Goods.parse(key)
	local finish = Finishes.get(finishId)
	if class and finish then
		return class .. " " .. finish.name
	elseif finish then
		return finishText(finish)
	end
	local size = Orders.bestSize({ key })
	return if size then sizeText(size) else "Normal"
end

-- How many times, as short as it can be: 1.5x, 2.25x, 27x.
local function timesText(times: number): string
	local hundredths = math.round(times * 100)
	local rest = string.gsub(string.format(".%02d", hundredths % 100), "%.?0*$", "")
	return Util.commas(hundredths // 100) .. rest .. "x"
end

-- "Big", "Gold" or "Big Gold".
local function modifierText(key: string): string
	local _, class, finishId = Goods.parse(key)
	local finish = Finishes.get(finishId)
	return if class and finish then class .. " " .. finish.name elseif finish then finish.name else class or "Normal"
end

-- What the special items among these do for the pay, or nil when all are ordinary:
-- "Big 1.5x for the whole order!" or "1.5x + 1.75x = 3.25x for the whole order!"
local function bonusText(keys: { string }): string?
	local special = {}
	for _, key in keys do
		if Orders.multiplier({ key }) > 1 then
			table.insert(special, key)
		end
	end
	if #special == 0 then
		return nil
	end
	local total = timesText(Orders.multiplier(special))
	if #special == 1 then
		local _, class, finish = Goods.parse(special[1])
		return choiceText(special[1]) .. (if class and finish then " " .. total else "") .. " for the whole order!"
	end
	local parts = {}
	for _, key in special do
		table.insert(parts, timesText(Orders.multiplier({ key })))
	end
	return table.concat(parts, " + ") .. " = " .. total .. " for the whole order!"
end

-- The keys they have of these goods, the least valuable first.
local function ownedFor(ids: { string }): { string }
	local keys = {}
	for _, id in ids do
		for _, key in Orders.keysOf(id) do
			if (State.current.goods[key] or 0) > 0 then
				table.insert(keys, key)
			end
		end
	end
	return keys
end

-- How many of the open orders they have everything for.
local function fillable(): number
	local n = 0
	for _, order in State.current.orders.list do
		if not order.done and Orders.canFill(order, State.current.goods) then
			n += 1
		end
	end
	return n
end

-- A paper sheet over the board, which can't be used while it is there.
local function sheetOver(board: Frame, name: string, width: number, height: number): (TextButton, Frame, UISizeConstraint)
	local shade = C.make("TextButton", { Name = "Shade", Text = "", AutoButtonColor = false, BackgroundColor3 = Colors.woodEdge, BackgroundTransparency = 0.35, Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = board })
	local sheet = paper({ Name = name, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, -24, 1, -12), Parent = shade })
	local limit = Instance.new("UISizeConstraint")
	limit.MaxSize = Vector2.new(width, height)
	limit.Parent = sheet
	return shade, sheet, limit
end

-- Asks which ones to hand in, when the player has special ones that fit. The
-- whole order's pay goes up with every one of them.
local function chooser(win: any, board: Frame, order: Orders.Order, onDone: (keys: { string }) -> ())
	local units = Orders.units(order)
	local keys = Orders.pick(order, State.current.goods) :: { string }
	local shade, sheet = sheetOver(board, "Chooser", 620, 440)
	centred({ Name = "Heading", Text = "Hand in something better?", FontFace = Fonts.western, TextSize = 26, TextColor3 = Colors.woodText, Position = UDim2.fromOffset(16, 14), Size = UDim2.new(1, -32, 0, 34), Parent = sheet })
	centred({ Name = "Hint", Text = "Special items add up and multiply the pay for the whole order.", FontFace = Fonts.bodyBold, TextSize = 16, TextColor3 = Colors.woodTextDim, Position = UDim2.fromOffset(16, 48), Size = UDim2.new(1, -32, 0, 22), Parent = sheet })

	local refresh: () -> ()
	local columns = C.frame({ Name = "Columns", Position = UDim2.fromOffset(16, 80), Size = UDim2.new(1, -32, 1, -170), Parent = sheet })
	Theme.list(columns, Enum.FillDirection.Horizontal, 12, Enum.HorizontalAlignment.Center)
	local buttons: { { unit: number, key: string, api: any } } = {}
	local columnOf: { Frame } = {}
	local pictures: { { key: string, view: ViewportFrame } } = {}
	for i, id in units do
		local column = C.frame({ Name = "Unit" .. i, Size = UDim2.new(1 / 3, -8, 1, 0), LayoutOrder = i, Parent = columns })
		columnOf[i] = column
		centred({ Name = "Name", Text = Goods.label(id), FontFace = Fonts.bodyHeavy, TextSize = 16, TextColor3 = Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(0, 74), Size = UDim2.new(1, 0, 0, 22), Parent = column })
		local list = C.scroll({ Name = "Choices", Position = UDim2.fromOffset(0, 100), Size = UDim2.new(1, 0, 1, -100), ScrollBarImageColor3 = Colors.woodEdge, Parent = column })
		Theme.padding(list, 2, 10, 2, 10)
		Theme.list(list, Enum.FillDirection.Vertical, 6)
		local choices = ownedFor({ id })
		for row, key in choices do
			local _, api = C.button({
				Name = key,
				text = choiceText(key),
				style = "wood",
				textSize = 16,
				LayoutOrder = #choices - row, -- the most valuable on top
				Size = UDim2.new(1, 0, 0, 36),
				Parent = list,
				onClick = function()
					keys[i] = key
					refresh()
				end,
			})
			table.insert(buttons, { unit = i, key = key, api = api })
		end
	end

	local _, price = C.price(paid(order.pay), { textSize = 28, color = Colors.woodText, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 24, 1, -52), Parent = sheet })
	local bonus = C.label({ Name = "Bonus", FontFace = Fonts.bodyHeavy, TextSize = 16, TextColor3 = Colors.woodGood, TextWrapped = true, TextYAlignment = Enum.TextYAlignment.Top, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 24, 1, -8), Size = UDim2.new(1, -320, 0, 42), Parent = sheet })
	local connection: RBXScriptConnection
	local function close()
		connection:Disconnect()
		shade:Destroy()
	end
	C.button({ Name = "Back", text = "Back", style = "wood", textSize = 18, AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -176, 1, -18), Size = UDim2.fromOffset(104, 48), Parent = sheet, onClick = close })
	C.button({
		Name = "HandOver",
		text = "Hand over",
		style = "woodOn",
		textSize = 18,
		AnchorPoint = Vector2.new(1, 1),
		Position = UDim2.new(1, -20, 1, -18),
		Size = UDim2.fromOffset(144, 48),
		Parent = sheet,
		onClick = function()
			close()
			onDone(keys)
		end,
	})

	-- How many of `key` are left when unit `except` is not counted.
	local function left(key: string, except: number): number
		local n = State.current.goods[key] or 0
		for i, used in keys do
			if used == key and i ~= except then
				n -= 1
			end
		end
		return n
	end
	function refresh()
		for _, b in buttons do
			b.api.setEnabled(left(b.key, b.unit) > 0)
			b.api.setStyle(if keys[b.unit] == b.key then "woodOn" else "wood")
		end
		for i, key in keys do
			local good, _, finish = Goods.parse(key)
			local look = Goods.key((good :: Goods.Good).id, nil, finish) -- every size looks the same here
			local old = pictures[i]
			if not old or old.key ~= look then
				if old then
					old.view:Destroy()
				end
				pictures[i] = { key = look, view = picture(columnOf[i], win, look, 72, { Position = UDim2.new(0.5, -36, 0, 0) }) }
			end
		end
		price.set(paid(Orders.payout(order, keys)))
		local text = bonusText(keys)
		bonus.Text = text or "Normal pay"
		bonus.TextColor3 = if text then Colors.woodGood else Colors.woodTextDim
	end
	refresh()
	local window = State.current.orders.window
	connection = State.Changed:Connect(function()
		if State.current.orders.window ~= window or not Orders.canFill(order, State.current.goods) then
			close()
			return
		end
		for i, key in keys do
			if left(key, i) < 1 then
				keys = Orders.pick(order, State.current.goods) :: { string }
				break
			end
		end
		refresh()
	end)
	win.maid:give(connection)
end

-- Asks before filling every order at once, because it spends the player's special items,
-- and shows which ones. The server works out the same plan (Orders.fillAll).
local function confirmFillAll(win: any, board: Frame, onDone: () -> ())
	local window = State.current.orders.window
	local shade, sheet, limit = sheetOver(board, "FillAll", 620, 440)
	local heading = centred({ Name = "Heading", FontFace = Fonts.western, TextSize = 26, TextColor3 = Colors.woodText, Position = UDim2.fromOffset(16, 14), Size = UDim2.new(1, -32, 0, 34), Parent = sheet })
	local warning = centred({ Name = "Warning", FontFace = Fonts.bodyHeavy, TextSize = 17, Position = UDim2.fromOffset(28, 52), Size = UDim2.new(1, -56, 0, 66), Parent = sheet })
	local list = C.scroll({ Name = "Special", Position = UDim2.fromOffset(20, 124), Size = UDim2.new(1, -40, 1, -214), ScrollBarImageColor3 = Colors.woodEdge, Parent = sheet })
	Theme.padding(list, 2, 10, 2, 4)
	Theme.list(list, Enum.FillDirection.Vertical, 6)
	centred({ Name = "PayLabel", Text = "Total payout", FontFace = Fonts.bodyBold, TextSize = 15, TextColor3 = Colors.woodTextDim, TextWrapped = false, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 24, 1, -56), Size = UDim2.fromOffset(100, 20), Parent = sheet })
	local _, price = C.price(0, { textSize = 28, color = Colors.woodText, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 24, 1, -18), Parent = sheet })

	local connection: RBXScriptConnection
	local function close()
		connection:Disconnect()
		shade:Destroy()
	end
	C.button({ Name = "Cancel", text = "Cancel", style = "wood", textSize = 18, AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -192, 1, -18), Size = UDim2.fromOffset(112, 48), Parent = sheet, onClick = close })
	C.button({
		Name = "Confirm",
		text = "Fill Orders",
		style = "woodOn",
		textSize = 18,
		AnchorPoint = Vector2.new(1, 1),
		Position = UDim2.new(1, -20, 1, -18),
		Size = UDim2.fromOffset(160, 48),
		Parent = sheet,
		onClick = function()
			close()
			onDone()
		end,
	})

	local drawn: string? = nil -- the plan on the sheet
	-- False when there is nothing left to fill.
	local function refresh(): boolean
		local fills = Orders.fillAll(State.current.orders.list, State.current.goods)
		if #fills == 0 or State.current.orders.window ~= window then
			return false
		end
		local coins = 0
		local plan = {}
		local special: { [string]: number } = {}
		for _, fill in fills do
			coins += paid(Orders.payout(State.current.orders.list[fill.index], fill.keys))
			table.insert(plan, fill.index .. "=" .. table.concat(fill.keys, ","))
			for _, key in fill.keys do
				if Orders.multiplier({ key }) > 1 then
					special[key] = (special[key] or 0) + 1
				end
			end
		end
		price.set(coins)
		local text = table.concat(plan, " ")
		if text == drawn then
			return true
		end
		drawn = text
		for _, row in list:GetChildren() do
			if row:IsA("Frame") then
				row:Destroy()
			end
		end
		local keys = {}
		for key in special do
			table.insert(keys, key)
		end
		table.sort(keys, function(a, b)
			local pa, pb = Orders.price(a), Orders.price(b)
			return if pa == pb then a < b else pa > pb
		end)
		heading.Text = string.format("Fill %s?", plural(#fills, "order"))
		warning.Text = if #keys > 0
			then "Careful, partner! This uses your best special items (Big, Huge, Gigantic, Gold and Diamond) to earn the most coins. You'll hand in:"
			else "This earns you the most coins. It won't use any special items."
		warning.TextColor3 = if #keys > 0 then Colors.woodBad else Colors.woodTextDim
		limit.MaxSize = Vector2.new(620, if #keys > 0 then 440 else 210)
		list.Visible = #keys > 0
		for i, key in keys do
			local row = C.frame({ Name = "Row", Size = UDim2.new(1, 0, 0, 44), LayoutOrder = i, BackgroundTransparency = 0, BackgroundColor3 = rgb(222, 198, 152), Parent = list })
			Theme.corner(row, 10)
			picture(row, win, key, 40, { Position = UDim2.fromOffset(8, 2) })
			C.label({ Name = "Name", Text = Goods.label(key), FontFace = Fonts.bodyHeavy, TextSize = 17, TextColor3 = Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(58, 0), Size = UDim2.new(1, -130, 1, 0), Parent = row })
			C.label({ Name = "Count", Text = "x" .. special[key], FontFace = Fonts.number, TextSize = 18, TextColor3 = Colors.woodText, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, Position = UDim2.new(1, -72, 0, 0), Size = UDim2.new(0, 58, 1, 0), Parent = row })
		end
		return true
	end
	connection = State.Changed:Connect(function()
		if not refresh() then
			close()
		end
	end)
	win.maid:give(connection)
	if not refresh() then
		close()
	end
end

-- The button that fills every order it can. Returns refresh().
local function fillAllButton(win: any, board: Frame, layout: Layout): () -> ()
	local sending = false
	local refresh: () -> ()
	local _, api = C.button({
		Name = "FillOrders",
		text = "Fill Orders",
		style = "woodOn",
		font = Fonts.western,
		textSize = if layout.upright then 24 else 20,
		AnchorPoint = Vector2.new(1, 0),
		Position = if layout.upright then UDim2.new(1, -34, 0, 66) else UDim2.new(1, if layout.tight then -218 else -284, 0, 14),
		-- With room for refreshButton.
		Size = if layout.upright then UDim2.new(1, if State.current.adminPanel then -208 else -68, 0, 52) else UDim2.fromOffset(if State.current.adminPanel or layout.tight then 136 else 176, 46),
		ZIndex = 2,
		Parent = board,
		onClick = function()
			if sending then
				return
			end
			confirmFillAll(win, board, function()
				sending = true
				refresh()
				local result = Net.call("FillOrders", { window = State.current.orders.window, confirmed = true })
				sending = false
				if result.ok then
					Notifications.show(string.format("You filled %s for %s coins!", plural(result.count, "order"), Util.commas(result.paid)), "success")
				end
				if not win.closed then
					refresh()
				end
			end)
		end,
	})
	function refresh()
		api.setEnabled(not sending and fillable() > 0)
	end
	refresh()
	return refresh
end

-- Admins get a new board without waiting. The server checks who asks.
local function refreshButton(win: any, board: Frame, layout: Layout)
	local api: any
	local _, made = C.button({
		Name = "Refresh",
		text = "Refresh",
		style = "wood",
		font = Fonts.western,
		textSize = if layout.upright then 20 else 17,
		AnchorPoint = Vector2.new(if layout.upright then 0 else 1, 0),
		Position = if layout.upright then UDim2.fromOffset(34, 66) else UDim2.new(1, if layout.tight then -362 else -428, 0, 14),
		Size = if layout.upright then UDim2.fromOffset(130, 52) else UDim2.fromOffset(88, 46),
		ZIndex = 2,
		Parent = board,
		onClick = function()
			api.setEnabled(false)
			Net.call("RefreshOrders", {})
			if not win.closed then
				api.setEnabled(true)
			end
		end,
	})
	api = made
end

-- One order: who wants it, what they want, what they pay and how much better
-- that is than selling. `best` marks the best deal.
-- Returns refresh().
local function orderNote(win: any, board: Frame, parent: Instance, index: number, order: Orders.Order, best: boolean, look: Note): () -> ()
	local column, row = (index - 1) % look.columns, (index - 1) // look.columns
	local note = paper({
		Name = "Order" .. index,
		Position = UDim2.new(column / look.columns, 6, 0, row * look.row + 10),
		Size = UDim2.new(1 / look.columns, -12, 0, look.row - 16),
		Rotation = if index % 2 == 0 then 0.6 else -0.6, -- pinned up by hand
		Parent = parent,
	}, if best then GOLD_TOP else nil, if best then GOLD_BOTTOM else nil)
	if best then
		C.pill("Best deal!", Colors.woodBad, Colors.white, { Name = "Best", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, -10, 0, 2), ZIndex = 4, Parent = note })
	else
		local pin = C.frame({ Name = "Pin", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 4), Size = UDim2.fromOffset(14, 14), BackgroundTransparency = 0, BackgroundColor3 = PINS[index % #PINS + 1], ZIndex = 3, Parent = note })
		Theme.corner(pin, 999)
		Theme.stroke(pin, Theme.shade(pin.BackgroundColor3, -0.4), 1.5, 0)
	end
	C.label({ Name = "Buyer", Text = order.buyer, FontFace = Fonts.western, TextSize = look.buyer, TextColor3 = Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(12, 11), Size = UDim2.new(1, -60, 0, look.buyer + 6), Parent = note })
	local sells = Orders.sellValue(order)
	local star = burst(note, shownTimes(order))
	if best then
		-- The best order's star beats like a heart.
		local beat = Instance.new("UIScale")
		beat.Parent = star
		TweenService:Create(beat, TweenInfo.new(0.6, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Scale = 1.14 }):Play()
	end

	local counts: { { label: TextLabel, item: Orders.Item } } = {}
	for i, item in order.items do
		local good = Goods.parse(item.key)
		if not good then
			continue
		end
		local line = C.frame({ Name = "Item" .. i, Position = UDim2.fromOffset(8, look.top + (i - 1) * look.line), Size = UDim2.new(1, -16, 0, look.line), Parent = note })
		picture(line, win, item.key, look.line, { Position = UDim2.fromOffset(2, 0) })
		-- As high as its text, and smaller for "Komodo Dragon Scale".
		C.label({ Name = "Name", Text = good.name, FontFace = Fonts.bodyHeavy, TextScaled = true, TextColor3 = Colors.woodText, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, look.line + 5, 0.5, 0), Size = UDim2.new(1, -look.line - 5 - look.item * 2 - 4, 0, look.item + 1), Parent = line })
		counts[i] = {
			label = C.label({ Name = "Count", FontFace = Fonts.number, TextSize = look.item, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, Position = UDim2.new(1, -look.item * 2 - 4, 0, 0), Size = UDim2.new(0, look.item * 2 + 4, 1, 0), Parent = line }),
			item = item,
		}
	end

	-- Whether they own a bigger, gold or diamond one of something this order asks for.
	local function hasBetter(): boolean
		for _, item in order.items do
			if Orders.countAll(State.current.goods, item.key) > (State.current.goods[item.key] or 0) then
				return true
			end
		end
		return false
	end
	local more = C.label({ Name = "More", FontFace = Fonts.bodyHeavy, TextSize = look.more, TextColor3 = Colors.woodGood, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 10, 1, -look.fill.Y - 14), Size = UDim2.new(1, -16, 0, look.more + 4), Parent = note })
	local _, price = C.price(paid(order.pay), { textSize = look.price, compactFrom = SHORT_FROM, color = Colors.woodText, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 10, 1, -14), Parent = note })
	local sending = false
	local refresh: () -> ()
	local function send(keys: { string })
		if sending then
			return
		end
		sending = true
		refresh()
		local result = Net.call("FillOrder", { window = State.current.orders.window, index = index, items = keys })
		sending = false
		if result.ok then
			local bonus = bonusText(keys)
			local extra = if bonus then " " .. bonus else ""
			Notifications.show(string.format("%s paid you %s coins!%s", order.buyer, Util.commas(result.paid), extra), "success")
		end
		if not win.closed and note.Parent then
			refresh()
		end
	end
	local fillButton, fill = C.button({
		Name = "Fill",
		text = "Fill",
		style = "woodOn",
		textSize = look.fillText,
		AnchorPoint = Vector2.new(1, 1),
		Position = UDim2.new(1, -8, 1, -10),
		Size = UDim2.fromOffset(look.fill.X, look.fill.Y),
		Parent = note,
		onClick = function()
			local keys = Orders.pick(order, State.current.goods)
			if sending or not keys then
				return
			end
			if hasBetter() then
				chooser(win, board, order, send)
			else
				send(keys)
			end
		end,
	})
	local stamp = centred({ Name = "Stamp", Text = "FILLED", FontFace = Fonts.headingHeavy, TextSize = 26, TextColor3 = Colors.woodGood, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.52), Size = UDim2.fromOffset(130, 44), Rotation = -14, Visible = false, ZIndex = 5, Parent = note })
	stamp.BackgroundTransparency = 0.12
	stamp.BackgroundColor3 = Colors.paperTop
	Theme.corner(stamp, 8)
	Theme.stroke(stamp, Colors.woodGood, 3, 0)

	function refresh()
		local current = State.current.orders.list[index]
		if not current then
			return
		end
		for _, count in counts do
			local have = Orders.countAll(State.current.goods, count.item.key)
			count.label.Text = string.format("%d/%d", math.min(have, count.item.count), count.item.count)
			count.label.TextColor3 = if have >= count.item.count then Colors.woodGood else Colors.woodBad
			count.label.Visible = not current.done
		end
		price.set(paid(order.pay))
		local extra = paid(order.pay) - paid(sells)
		more.Text = string.format("+%s more than selling", if extra >= SHORT_FROM then Util.compact(extra) else Util.commas(extra))
		stamp.Visible = current.done
		star.Visible = not current.done
		more.Visible = not current.done
		fillButton.Visible = not current.done
		fill.setEnabled(not sending and Orders.canFill(current, State.current.goods))
	end
	refresh()
	return refresh
end

-- The place of the open order with the highest number on its star, or 0. When two
-- show the same number, the one that pays more coins.
local function bestOrder(list: { Orders.Order }): number
	local best, bestTimes = 0, 0
	for i, order in list do
		local times = shownTimes(order)
		if not order.done and (times > bestTimes or (times == bestTimes and order.pay > list[best].pay)) then
			best, bestTimes = i, times
		end
	end
	return best
end

-- The rule about bigger items, and gold and diamond ones once those are in the
-- game or the player's bag, across the board above the notes.
local function biggerBanner(board: Frame, layout: Layout)
	-- Upright the rule stands above the sizes.
	local upright = layout.upright
	local banner = C.frame({ Name = "BiggerBanner", Position = UDim2.fromOffset(if upright then 24 else 34, if upright then 126 else 64), Size = UDim2.new(1, if upright then -48 else -68, 0, if upright then 70 else 38), BackgroundTransparency = 0, BackgroundColor3 = Colors.woodEdge, ZIndex = 2, Parent = board })
	Theme.corner(banner, 10)
	local tags = banner
	if upright then
		tags = C.frame({ Name = "Tags", Position = UDim2.fromOffset(0, 36), Size = UDim2.new(1, 0, 0, 28), Parent = banner })
	end
	Theme.list(tags, Enum.FillDirection.Horizontal, if upright then 5 elseif layout.tight then 8 else 12, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	local function rule(text: string, order: number)
		if upright then
			centred({ Name = "Rule", Text = text, FontFace = Fonts.western, TextSize = 21, TextColor3 = Colors.paperTop, TextWrapped = false, Position = UDim2.fromOffset(0, 6), Size = UDim2.new(1, 0, 0, 28), Parent = banner })
			return
		end
		C.label({ Name = "Rule", Text = text, FontFace = Fonts.western, TextSize = if layout.tight then 16 else 18, TextColor3 = Colors.paperTop, TextWrapped = false, AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.new(0, 0, 1, 0), LayoutOrder = order, Parent = banner })
	end
	local finishes = {}
	for i = #Finishes.LIST, 1, -1 do -- rarest first there
		local finish = Finishes.LIST[i]
		local show = finish.wild
		for key in State.current.goods do
			show = show or Orders.bestFinish({ key }) == finish
		end
		if show then
			table.insert(finishes, finish)
		end
	end
	rule(if #finishes > 0 then "They add up for the WHOLE order:" else "Bigger items add up for the WHOLE order:", 1)
	-- The least valuable first.
	for i, size in Orders.SIZES do
		local colors = AnimalCard.CLASS_COLORS[size.id]
		C.pill(sizeText(size), colors[1], colors[2], { Name = size.id, textSize = if upright then 14 else 13 + i * 2, LayoutOrder = math.round(size.times * 100), Parent = tags }) -- bigger sizes, bigger tags
	end
	for _, finish in finishes do
		C.pill(finishText(finish), finish.color, finish.ink, { Name = finish.id, textSize = if upright then 14 else 17, LayoutOrder = math.round(finish.times * 100), Parent = tags })
	end
end

-- The good a key is one of, without its size and finish.
local function idOf(key: string): string
	return (Goods.parse(key) :: Goods.Good).id
end

-- Every kind of item they own, the most valuable first.
local function ownedGoods(): { string }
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

-- The shelf under the board: pick an item you own and advertise it. There are two places for one, each
-- with its own button; the second is locked until the player has been in World 2. What Hank advertises
-- stays in its place until its button takes it out again: another item only ever goes to a free place.
type Place = {
	frame: TextButton,
	stroke: UIStroke,
	empty: TextLabel,
	lock: Frame,
	go: any, -- the button's api
	running: TextLabel, -- says that it is being advertised
	chosen: string?, -- a key; the orders ask for its good, whatever the size or finish
	pictureKey: string?,
	picture: ViewportFrame?,
	sending: boolean,
	told: string?, -- what the server just agreed to ("" = taken out), until the state says so too
	toldWindow: number,
}
local function shownAt(slot: number): string?
	local orders = State.current.orders
	return if slot == 1 then orders.shown else orders.shown2
end

local function advertiseShelf(win: any, parent: Instance, position: UDim2, size: UDim2, upright: boolean): () -> ()
	-- Upright the words come first, with the two places below them and the items at the bottom.
	local shelf = paper({ Name = "Advertise", Position = position, Size = size, Parent = parent })
	C.label({ Name = "Heading", Text = "Advertise an item", FontFace = Fonts.western, TextSize = if upright then 24 else 20, TextColor3 = Colors.woodText, TextWrapped = false, Position = UDim2.fromOffset(16, 10), Size = UDim2.fromOffset(260, if upright then 30 else 26), Parent = shelf })
	local hint = C.label({ Name = "Hint", FontFace = Fonts.bodyBold, TextSize = if upright then 18 else 15, TextColor3 = Colors.woodTextDim, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(16, if upright then 40 else 38), Size = if upright then UDim2.new(1, -32, 0, 46) else UDim2.fromOffset(270, 72), Parent = shelf })

	local left, top = if upright then 12 else 730, if upright then 192 else 14
	local list = C.scroll({
		Name = "Owned",
		Position = UDim2.fromOffset(left, top),
		Size = UDim2.new(1, -left - 12, 0, 88),
		ScrollingDirection = Enum.ScrollingDirection.X,
		AutomaticCanvasSize = Enum.AutomaticSize.X,
		HorizontalScrollBarInset = Enum.ScrollBarInset.ScrollBar,
		ScrollBarImageColor3 = Colors.woodEdge,
		Parent = shelf,
	})
	Theme.padding(list, 4)
	Theme.list(list, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Top)
	local none = C.label({ Name = "None", Text = "You have no items yet. Collect some from your animals first.", FontFace = Fonts.bodyBold, TextSize = 16, TextColor3 = Colors.woodTextDim, Position = UDim2.fromOffset(left + 8, top), Size = UDim2.new(1, -left - 20, 0, 88), Parent = shelf })

	local places: { Place } = {}
	local active = 1 -- the place that a picked item goes to
	local refresh: () -> ()
	-- The key that is advertised in a place. The answer to a request can be here before the new state.
	local function runningAt(slot: number): string?
		local told = places[slot].told
		return if told == "" then nil else told or shownAt(slot)
	end
	local function isFree(slot: number): boolean
		return slot <= State.current.orders.slots and not runningAt(slot) and not places[slot].sending
	end

	local function takeOut(slot: number)
		local place = places[slot]
		local key = runningAt(slot)
		if place.sending or not key then
			return
		end
		place.sending = true
		refresh()
		local result = Net.call("HideGood", { slot = slot })
		place.sending = false
		if result.ok then
			place.told, place.toldWindow = "", State.current.orders.window
			place.chosen = nil
			active = slot
			Notifications.show(string.format("Hank stopped advertising your %s.", Goods.label(key)), "success")
		end
		if not win.closed then
			refresh()
		end
	end

	local function advertise(slot: number)
		local place = places[slot]
		local key = place.chosen
		if place.sending or not key then
			return
		end
		place.sending = true
		refresh()
		local result = Net.call("ShowGood", { key = key, slot = slot })
		place.sending = false
		if result.ok then
			place.told, place.toldWindow = key, State.current.orders.window
			Notifications.show(string.format("Hank is advertising your %s. The next orders will ask for it.", Goods.label(key)), "success")
		end
		if not win.closed then
			refresh()
		end
	end

	for slot = 1, 2 do
		-- Half the shelf each upright, side by side after the words otherwise.
		local x = if upright then UDim.new((slot - 1) / 2, if slot == 1 then 16 else 6) else UDim.new(0, if slot == 1 then 300 else 516)
		local y = if upright then 94 else 14
		local frame = C.make("TextButton", { Name = "Slot" .. slot, Text = "", AutoButtonColor = false, BorderSizePixel = 0, Position = UDim2.new(x, UDim.new(0, y)), Size = UDim2.fromOffset(88, 88), BackgroundColor3 = rgb(222, 198, 152), Parent = shelf }) :: TextButton
		Theme.corner(frame, 12)
		local stroke = Theme.stroke(frame, Colors.woodEdge, 2.5, 0)
		local empty = centred({ Name = "Empty", Text = "Pick an item", FontFace = Fonts.bodyBold, TextSize = 15, TextColor3 = Colors.woodTextDim, Size = UDim2.fromScale(1, 1), Parent = frame })
		local lock = C.frame({ Name = "Lock", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = frame })
		C.icon(lock, UIArt.Portal.Lock, "🔒", 44, 48)
		local _, go = C.button({
			Name = "Go" .. slot,
			style = "woodOn",
			font = Fonts.western,
			textSize = if upright then 18 else 16,
			Position = UDim2.new(x + UDim.new(0, 94), UDim.new(0, y + 27)),
			Size = if upright then UDim2.new(0.5, -116, 0, 56) else UDim2.fromOffset(110, 56),
			Parent = shelf,
			onClick = function()
				if runningAt(slot) then
					takeOut(slot)
				else
					advertise(slot)
				end
			end,
		})
		local running = centred({ Name = "Running" .. slot, Text = "Advertised!", FontFace = Fonts.bodyBold, TextSize = if upright then 18 else 16, TextColor3 = Colors.woodGood, TextWrapped = false, Position = UDim2.new(x + UDim.new(0, 94), UDim.new(0, y + 2)), Size = if upright then UDim2.new(0.5, -116, 0, 22) else UDim2.fromOffset(110, 22), Parent = shelf })
		places[slot] = { frame = frame, stroke = stroke, empty = empty, lock = lock, go = go, running = running, chosen = shownAt(slot), pictureKey = nil, picture = nil, sending = false, told = nil, toldWindow = 0 }
		frame.Activated:Connect(function()
			if isFree(slot) then
				active = slot
				refresh()
			end
		end)
	end

	-- An item that already is in a place stays there. Another kind of the same good can go beside it.
	local function pick(key: string)
		for slot, place in places do
			if place.chosen == key then
				if not isFree(slot) then
					Notifications.show(string.format("Hank is already advertising your %s.", Goods.label(key)), "info")
					return
				end
				active = slot
			end
		end
		if not isFree(active) then
			Notifications.show("Take an item out first to advertise another one.", "info")
			return
		end
		places[active].chosen = key
		refresh()
	end

	local tiles: { [string]: { button: TextButton, api: any, count: TextLabel } } = {}
	function refresh()
		local slots = State.current.orders.slots
		local keys = ownedGoods()
		local owned: { [string]: boolean } = {}
		for _, key in keys do
			owned[key] = true
		end
		for slot, place in places do
			if place.told and (place.told == (shownAt(slot) or "") or place.toldWindow ~= State.current.orders.window) then
				place.told = nil
			end
			local running = runningAt(slot)
			local chosen = running or place.chosen
			place.chosen = chosen -- while Hank advertises it, also when they have no more of it
			if chosen and not running and not owned[chosen] then
				-- Another kind of the same good, if they have one.
				place.chosen = nil
				for _, key in keys do
					if idOf(key) == idOf(chosen) and key ~= places[3 - slot].chosen then
						place.chosen = key
						break
					end
				end
			end
		end
		-- The next item goes to a free place, if there is one.
		if not isFree(active) then
			for slot in places do
				if isFree(slot) then
					active = slot
					break
				end
			end
		end
		for i, key in keys do
			local tile = tiles[key]
			if not tile then
				-- A special one has the inventory's badges beside its picture, and is as wide as they need.
				local _, class, finish = Goods.parse(key)
				local special = class ~= nil or finish ~= nil
				local button, api = C.button({
					Name = key,
					style = "wood",
					Size = UDim2.fromOffset(if special then 160 else 72, 72),
					Parent = list,
					onClick = function()
						pick(key)
					end,
				})
				picture(button, win, key, 60, { Position = UDim2.fromOffset(6, 2) })
				if special then
					local widest = 0
					local place = C.frame({ Name = "Modifiers", Position = UDim2.fromOffset(60, 0), Size = UDim2.new(1, -60, 0, if class and finish then 60 else 48), Parent = button })
					AnimalCard.badges(place, class, finish, function(width)
						widest = math.max(widest, width)
						button.Size = UDim2.fromOffset(65 + widest + 9, 72)
					end)
				end
				local badge = C.woodPill("", { Name = "Count", AnchorPoint = Vector2.new(if special then 0 else 1, 1), Position = UDim2.fromScale(if special then 0 else 1, 1), ZIndex = 4, Parent = button })
				tile = { button = button, api = api, count = badge:FindFirstChild("Text") :: TextLabel }
				tiles[key] = tile
			end
			tile.button.LayoutOrder = i
			tile.count.Text = Util.compact(State.current.goods[key])
			tile.api.setStyle(if key == places[1].chosen or key == places[2].chosen then "woodOn" else "wood")
		end
		for key, tile in tiles do
			if not owned[key] then
				tile.button:Destroy()
				tiles[key] = nil
			end
		end
		none.Visible = #keys == 0

		for slot, place in places do
			local chosen = place.chosen
			local open = slot <= slots
			local running = runningAt(slot) ~= nil
			if chosen ~= place.pictureKey then
				place.pictureKey = chosen
				if place.picture then
					place.picture:Destroy()
					place.picture = nil
				end
				if chosen then
					place.picture = picture(place.frame, win, chosen, 80, { Position = UDim2.fromOffset(4, 4), spin = true })
				end
			end
			place.empty.Visible = open and chosen == nil
			place.lock.Visible = not open
			-- With two places, the one that the next item goes to stands out.
			local on = slots > 1 and slot == active and isFree(slot)
			place.stroke.Color = if on then GOLD_BOTTOM else Colors.woodEdge
			place.stroke.Thickness = if on then 4 else 2.5
			place.go.setText(if not open then "Unlocks in World 2" elseif place.sending then "..." elseif running then "Take out" else "Advertise")
			place.go.setStyle(if running then "woodOff" else "woodOn")
			place.go.setEnabled(open and chosen ~= nil and not place.sending)
			place.running.Visible = running
		end

		local chosen = places[active].chosen
		local id = if chosen then idOf(chosen) else nil
		local shown, shown2 = runningAt(1), runningAt(2)
		local times = if chosen then Orders.multiplier({ chosen }) else 1
		hint.Text = if shown and shown2 and idOf(shown) == idOf(shown2)
			then string.format("Hank is advertising your %s and %s %s! Many of those orders will ask for two.", modifierText(shown), modifierText(shown2), Goods.label(idOf(shown)))
			elseif shown and shown2
			then string.format("Hank is advertising your %s and %s! Many of those orders will ask for both.", Goods.label(idOf(shown)), Goods.label(idOf(shown2)))
			elseif chosen and chosen == runningAt(active) then string.format("Hank is telling everyone about your %s!", Goods.label(chosen))
			elseif chosen and times > 1 then string.format("At least %d of the next orders will ask for %s. Your %s one fits, for %s the pay.", Orders.SHOWN_MIN, Goods.label(id :: string), modifierText(chosen), timesText(times))
			elseif chosen then string.format("At least %d of the next orders will ask for %s. You keep the item.", Orders.SHOWN_MIN, Goods.label(chosen))
			elseif slots > 1 and (shown or shown2) then "Pick a second item. Many of the orders for your two items will ask for both."
			else string.format("At least %d of the next orders will ask for it. You keep the item.", Orders.SHOWN_MIN)
	end
	refresh()
	return refresh
end

function TradingUI.openOrders(anchor: BasePart?)
	local layout = layoutFor(Window.room())
	Window.open({
		name = BOARD,
		bare = true,
		width = layout.size.X,
		height = layout.size.Y,
		build = function(win)
			local board = woodenWindow(win, "Orders")
			stayNear(win, anchor)
			-- Turning the phone needs the other layout.
			win.maid:give(win.holder:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
				if not win.closed and layoutFor(Window.room()).id ~= layout.id then
					TradingUI.openOrders(anchor)
				end
			end))
			if layout.tight then
				(board:FindFirstChild("Title") :: TextLabel).TextSize = 24
			end
			biggerBanner(board, layout)
			local clock = C.woodPill("", { Name = "Clock", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -86, 0, 22), textSize = 17, ZIndex = 2, Parent = board })
			local clockText = clock:FindFirstChild("Text") :: TextLabel

			-- The notes keep their height; on a small screen they scroll.
			local notesHeight = math.ceil(Orders.COUNT / layout.note.columns) * layout.note.row
			local below = if layout.shelfScrolls then 22 else layout.shelf + 32
			local pane = C.scroll({
				Name = "Pane",
				Position = UDim2.fromOffset(28, layout.header),
				Size = UDim2.new(1, -48, 1, -layout.header - below), -- 8 wider than the notes, for the stars on their corners
				CanvasSize = UDim2.fromOffset(0, notesHeight + (if layout.shelfScrolls then layout.shelf + 12 else 0)),
				AutomaticCanvasSize = Enum.AutomaticSize.None,
				ScrollBarImageColor3 = Colors.woodEdge,
				Parent = board,
			})
			local notes = C.frame({ Name = "Notes", Size = UDim2.new(1, -8, 0, notesHeight), Parent = pane })
			local refreshNotes: { () -> () } = {}
			local shownBoard: string? = nil
			local shownBest = 0
			local function refresh()
				local orders = State.current.orders
				local best = bestOrder(orders.list) -- moves on once that order is filled
				local parts = { tostring(orders.window) } -- an admin can get a new board within the same window
				for _, order in orders.list do
					table.insert(parts, order.buyer .. order.pay)
				end
				local boardId = table.concat(parts, " ")
				if boardId ~= shownBoard or best ~= shownBest then
					shownBoard, shownBest = boardId, best
					notes:ClearAllChildren()
					table.clear(refreshNotes)
					for i, order in orders.list do
						refreshNotes[i] = orderNote(win, board, notes, i, order, i == best, layout.note)
					end
				end
				for _, fn in refreshNotes do
					fn()
				end
			end
			refresh()
			local refreshShelf = if layout.shelfScrolls
				then advertiseShelf(win, pane, UDim2.fromOffset(6, notesHeight + 4), UDim2.new(1, -20, 0, layout.shelf), layout.upright)
				else advertiseShelf(win, board, UDim2.new(0, 34, 1, -26 - layout.shelf), UDim2.new(1, -68, 0, layout.shelf), layout.upright)
			local refreshFillAll = fillAllButton(win, board, layout)
			if State.current.adminPanel then
				refreshButton(win, board, layout)
			end
			win.maid:give(State.Changed:Connect(function()
				refresh()
				refreshShelf()
				refreshFillAll()
			end))
			win.maid:give(RunService.Heartbeat:Connect(function()
				local text = (if layout.tight then "New in " else "New orders in ") .. Util.clock(State.current.orders.endsAt - os.time())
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
	local low = Window.room().Y < 520 -- a phone on its side: two by two
	Window.open({
		name = MENU,
		bare = true,
		width = if low then 780 else 520,
		height = if low then 346 else 524,
		build = function(win)
			local board = woodenWindow(win, Orders.TRADER.title)
			stayNear(win, anchor)
			local speech = paper({ Name = "Speech", Position = UDim2.fromOffset(34, 68), Size = UDim2.new(1, -68, 0, 78), Parent = board })
			local words = centred({ Name = "Words", FontFace = Fonts.bodyBold, TextSize = 18, TextColor3 = Colors.woodText, Position = UDim2.fromOffset(14, 0), Size = UDim2.new(1, -28, 1, 0), Parent = speech })
			local column = C.frame({ Name = "Choices", Position = UDim2.fromOffset(34, 160), Size = UDim2.new(1, -68, 1, -180), Parent = board })
			if low then
				local grid = Instance.new("UIGridLayout")
				grid.CellSize = UDim2.new(0.5, -5, 0, 74)
				grid.CellPadding = UDim2.fromOffset(10, 10)
				grid.SortOrder = Enum.SortOrder.LayoutOrder
				grid.Parent = column
			else
				Theme.list(column, Enum.FillDirection.Vertical, 10, Enum.HorizontalAlignment.Center)
			end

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
			local setAll, allApi = choice(column, 3, "woodOff", function()
				if confirming then
					sell("SellAllGoods", { confirmed = true })
				else
					confirming = true
					refresh()
				end
			end)
			local setAnimals, animalsApi = choice(column, 4, "woodOff", function()
				SellAnimals.open(anchor, function()
					TradingUI.openMenu(anchor)
				end)
			end)

			function refresh()
				local ready = fillable()
				local value, count = Orders.pileValue(State.current.goods)
				if count == 0 then
					confirming = false
				end
				local key = heldKey()
				local animals = #SellAnimals.sellable()
				heldApi.button.Visible = not confirming
				animalsApi.button.Visible = not confirming
				animalsApi.setEnabled(animals > 0 and not sending)
				setAnimals("Sell animals", if animals > 0 then "Choose which ones to let go" else "No animals in your inventory")
				ordersApi.setEnabled(not sending)
				heldApi.setEnabled(key ~= nil and not sending)
				allApi.setEnabled(count > 0 and not sending)
				if confirming then
					words.Text = if ready > 0
						then string.format("You sure, partner? You could fill %s with these, and orders pay a lot more.", plural(ready, "order"))
						else "You sure, partner? Orders pay two to three times as much, if you can wait for the right one."
					setOrders("Not yet", "Keep my items")
					setAll("Yes, sell it all", string.format("%s for %s coins", plural(count, "item"), Util.commas(paid(value))))
				else
					words.Text = "Howdy, partner! Orders pay best, but I'll buy anything your animals make."
					setOrders("See the orders", if ready > 0 then string.format("You can fill %s right now", plural(ready, "order")) else "2 to 3 times the coins")
					setHeld("Sell what's in my hand", if key then string.format("%s for %s coins", Goods.label(key), Util.commas(paid(Orders.price(key)))) else "Take an item from your inventory first")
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
-- The show stand: your own advertised item turns on Hank's cushion, or two of
-- them side by side. Every player sees their own.
---------------------------------------------------------------------------
local standKeys: { string } = {}
local standModels: { [BasePart]: { Model } } = {}

local function clearStand(spot: BasePart)
	for _, model in standModels[spot] or {} do
		model:Destroy()
	end
	standModels[spot] = nil
end

local function dressStand(spot: BasePart)
	clearStand(spot)
	if #standKeys == 0 or not spot:IsDescendantOf(workspace) then
		return
	end
	local room = if #standKeys > 1 then 1.4 else 2.6 -- studs for each
	local models = {}
	for i, key in standKeys do
		local model = Good.build(key)
		local _, size = model:GetBoundingBox()
		model:ScaleTo(model:GetScale() * math.min(1, room / math.max(size.X, size.Z)))
		model:PivotTo(spot.CFrame * CFrame.new((i - (#standKeys + 1) / 2) * 1.5, 0, 0))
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
		models[i] = model
	end
	standModels[spot] = models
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
		local keys = Orders.shownIn(State.current.orders)
		if keys[1] ~= standKeys[1] or keys[2] ~= standKeys[2] then
			standKeys = keys
			for _, spot in CollectionService:GetTagged("FV_ShowSpot") do
				dressStand(spot :: BasePart)
			end
		end
	end)
	CollectionService:GetInstanceAddedSignal("FV_ShowSpot"):Connect(function(spot)
		dressStand(spot :: BasePart)
	end)
	CollectionService:GetInstanceRemovedSignal("FV_ShowSpot"):Connect(function(spot)
		clearStand(spot :: BasePart)
	end)
end

return TradingUI
