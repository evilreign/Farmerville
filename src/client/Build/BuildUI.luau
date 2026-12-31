-- Build mode's screen: a wooden board with the items you can place, Snap and Done.
-- Tabs on top of it pick a kind of item, and the search bar beside them looks through all kinds.
-- Next to them a computer shows the few keys
-- that matter right now; a touch screen has buttons to turn and place on the right.
--   local ui = BuildUI.create(callbacks)
--     callbacks: snap, curves (on to start with?), touch, pad, onSelectTool, onPickItem(itemId),
--                onSnap, onCurves (are the paths you place round?), onExit, onTurn(1 or -1), onTurnHeld(1 or -1, input), onConfirm, onCancel, inventory() -> { [id] = n }, keepTabs?
--                (keepTabs: also the tabs of what has run out),
--                onTab(id), onHelp (the "?" button)
--   ui:setMode(mode, itemId?)   mode = "select" | "place" | "move" | "drag" | "fence"
--   ui:setSnap(on)  ui:setCurves(on)  ui:setTouch(bool)  ui:setPad(bool)  ui:setHelpShown(bool)  ui:destroy()
--   ui:showAll()                every kind of item, from the first one, and nothing searched for
--   ui:nextItem(1 or -1) -> itemId?   the one after or before the item in hand
--   ui:setActions(buttons?, pad?)   touch and gamepad: what can be done with the selected item, in the
--                               same place as turn and place; { text, icon, emoji, fn, key, style? }, the main
--                               one first. pad: they show their `key`, the gamepad's button
--   BuildUI.tile(opts) -> button, api   a wooden button with a picture and a word
--   BuildUI.touchControls(parent, callbacks) -> frame, turnButtons   turn, cancel and confirm for thumbs
--   BuildUI.keySign(key, what, parent, order)   which key does what
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local BuildLayout = require(script.Parent.BuildLayout)
local Theme = require(script.Parent.Parent.UI.Theme)
local Art = require(script.Parent.Parent.UI.Art)
local C = require(script.Parent.Parent.UI.Components)
local Viewport = require(script.Parent.Parent.UI.Viewport)
local ItemCard = require(script.Parent.Parent.UI.ItemCard)
local Search = require(script.Parent.Parent.UI.Search)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local Rarity = require(Shared.Config.Rarity)
local UIArt = require(Shared.Config.UIArt)

local BuildUI = {}
BuildUI.__index = BuildUI
local Colors = Theme.Colors
local Fonts = Theme.Fonts
local Icons = UIArt.Icons

local BEAM = 18 -- how much of the board its frame covers
local BOARD_SCALE = 0.7
local SLOT = Vector2.new(108, 92)
local TILE = Vector2.new(78, 90)
local TAB = Vector2.new(50, 44)
local TAB_GAP = 7
local SHELF_EDGE = 14
local SEARCH_WIDE = 150 -- on a computer: beside every tab, "?" and three keys
local SEARCH_WIDE_TOUCH = 240
local SEARCH_LEAST = 120 -- narrower than this it isn't there
local TOUCH_TILE = 84
local TOUCH_GAP = 12
-- Buttons with a word on a touch screen: everything is about half as big on a phone.
local TOUCH_WIDE = 112
local TOUCH_TEXT = 23

-- The kinds of item, in the order of the tabs. The emoji shows while a picture isn't uploaded.
local GROUPS = {
	{ id = "All", icon = Icons.Hammer, emoji = "🔨" },
	{ id = "Fence", icon = Icons.Fence, emoji = "🚧" },
	{ id = "Trough", icon = Icons.Trough, emoji = "💧" },
	{ id = "Path", icon = Icons.Path, emoji = "🧱" },
	{ id = "Garden", icon = Icons.Garden, emoji = "🌷" },
	{ id = "Decor", icon = Icons.Decor, emoji = "🏮" },
}
local ORDER: { [string]: number } = {}
for i, group in GROUPS do
	ORDER[group.id] = i
end

-- What does what on a computer: { key, what it does }.
local KEYS: { [string]: { { string } } } = {
	select = { { "Drag", "Move" } },
	place = { { "Click", "Place" }, { "R", "Turn" }, { "X", "Cancel" } },
	move = { { "Click", "Place" }, { "R", "Turn" }, { "X", "Cancel" } },
	drag = { { "R", "Turn" }, { "X", "Cancel" } },
	fence = { { "Click", "Start / end" }, { "X", "Stop" } },
}

-- The same on a gamepad.
local PAD_KEYS: { [string]: { { string } } } = {
	select = { { "RT", "Pick" }, { "D-pad down", "Next item" }, { "B", "Leave" } },
	selected = { { "B", "Let go" } },
	place = { { "RT", "Place" }, { "RB", "Turn" }, { "LT", "Snap" }, { "B", "Cancel" } },
	move = { { "RT", "Place" }, { "RB", "Turn" }, { "LT", "Snap" }, { "B", "Cancel" } },
	fence = { { "RT", "Start / end" }, { "B", "Stop" } },
}

local NOTHING = "Nothing to place yet. The market sells fences, troughs and crates!"
local chosenGroup = "All" -- kept when build mode closes

local function groupOf(item: Catalog.Item): string
	if item.category == "Fence" then
		return "Fence"
	elseif Catalog.isTrough(item.id) then
		return "Trough"
	elseif item.category == "Landscaping" then
		return if item.theme == "Paths" then "Path" else "Garden"
	end
	return "Decor"
end

local function picture(parent: Instance, icon: UIArt.Picture, emoji: string, size: number, y: UDim, flipped: boolean?)
	local props = { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(UDim.new(0.5, 0), y), Size = UDim2.fromOffset(size, size), ZIndex = 2 } :: { [string]: any }
	if flipped then
		props.ImageRectOffset = Vector2.new(icon.size.X, 0)
		props.ImageRectSize = Vector2.new(-icon.size.X, icon.size.Y)
	end
	if not Art.icon(parent, icon, props) then
		C.label({
			Name = "Icon",
			Text = emoji,
			TextSize = math.floor(size * 0.72),
			TextXAlignment = Enum.TextXAlignment.Center,
			AnchorPoint = props.AnchorPoint,
			Position = props.Position,
			Size = props.Size,
			ZIndex = 2,
			Parent = parent,
		})
	end
end

function BuildUI.keySign(key: string, what: string, parent: Instance, order: number): Frame
	local sign = C.frame({ Name = what, AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromOffset(0, 34), LayoutOrder = order, Parent = parent })
	Theme.woodSign(sign, 999)
	Theme.padding(sign, 0, 13, 0, 5)
	Theme.list(sign, Enum.FillDirection.Horizontal, 7, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	C.keyHint(key, { Name = "Key", LayoutOrder = 1, Parent = sign })
	C.label({
		Name = "What",
		Text = what,
		FontFace = Fonts.western,
		TextSize = 15,
		TextColor3 = Colors.woodText,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		TextWrapped = false,
		LayoutOrder = 2,
		Parent = sign,
	})
	return sign
end

-- opts: key (a gamepad's button, in the corner), Name, icon, emoji, text (none: only the picture), textSize, Size, Position, AnchorPoint, LayoutOrder, style, flipped, Parent, onClick
function BuildUI.tile(opts: { [string]: any }): (TextButton, any)
	local size = opts.Size or TILE
	local button, api = C.button({
		Name = opts.Name,
		text = "",
		style = opts.style or "wood",
		Size = UDim2.fromOffset(size.X, size.Y),
		Position = opts.Position,
		AnchorPoint = opts.AnchorPoint,
		LayoutOrder = opts.LayoutOrder,
		radius = 12,
		Parent = opts.Parent,
		onClick = opts.onClick,
	})
	if opts.key then
		C.keyHint(opts.key, { Name = "PadKey", Position = UDim2.fromOffset(6, 6), ZIndex = 3, Parent = button })
	end
	if not opts.text then
		picture(button, opts.icon, opts.emoji, math.min(size.X, size.Y) - 10, UDim.new(0.5, 0), opts.flipped)
		return button, api
	end
	local textSize = opts.textSize or 14
	local label = C.label({
		Name = "Label",
		Text = opts.text,
		FontFace = Fonts.western,
		TextSize = textSize,
		TextColor3 = Theme.ButtonText,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = false,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 0, 1, -6),
		Size = UDim2.new(1, 0, 0, textSize + 4),
		ZIndex = 2,
		Parent = button,
	})
	local free = size.Y - textSize - 10
	picture(button, opts.icon, opts.emoji, free - 8, UDim.new(0, free / 2 + 2), opts.flipped)
	api.setText = function(text: string)
		label.Text = text
	end
	return button, api
end

local function corner(name: string, wide: number, rows: number, parent: Instance): Frame
	return C.frame({
		Name = name,
		AnchorPoint = Vector2.new(1, 1),
		Size = UDim2.fromOffset(wide * 2 + TOUCH_GAP, TOUCH_TILE * rows + TOUCH_GAP * (rows - 1)),
		Visible = false,
		Parent = parent,
	})
end

function BuildUI.touchControls(parent: Instance, callbacks: { [string]: any }): (Frame, { TextButton })
	local touch = corner("TouchControls", TOUCH_TILE, 2, parent)
	local grid = Instance.new("UIGridLayout")
	grid.CellSize = UDim2.fromOffset(TOUCH_TILE, TOUCH_TILE)
	grid.CellPadding = UDim2.fromOffset(TOUCH_GAP, TOUCH_GAP)
	grid.SortOrder = Enum.SortOrder.LayoutOrder
	grid.HorizontalAlignment = Enum.HorizontalAlignment.Right
	grid.VerticalAlignment = Enum.VerticalAlignment.Bottom
	grid.Parent = touch
	local size = Vector2.new(TOUCH_TILE, TOUCH_TILE)
	local function turn(way: number)
		return function()
			callbacks.onTurn(way)
		end
	end
	local turnButtons = {
		(BuildUI.tile({ Name = "TurnLeft", icon = Icons.Turn, emoji = "↺", flipped = true, Size = size, LayoutOrder = 1, Parent = touch, onClick = turn(1) })),
		(BuildUI.tile({ Name = "TurnRight", icon = Icons.Turn, emoji = "↻", Size = size, LayoutOrder = 2, Parent = touch, onClick = turn(-1) })),
	}
	for i, button in turnButtons do
		local way = if i == 1 then 1 else -1
		button.InputBegan:Connect(function(input)
			if input.UserInputType == Enum.UserInputType.Touch or input.UserInputType == Enum.UserInputType.MouseButton1 then
				callbacks.onTurnHeld(way, input)
			end
		end)
	end
	BuildUI.tile({ Name = "Cancel", icon = Icons.Cross, emoji = "✖", Size = size, LayoutOrder = 3, Parent = touch, onClick = callbacks.onCancel })
	BuildUI.tile({ Name = "Confirm", icon = Icons.Check, emoji = "✔", Size = size, LayoutOrder = 4, Parent = touch, onClick = callbacks.onConfirm })
	return touch, turnButtons
end

function BuildUI.create(callbacks: { [string]: any })
	local self = setmetatable({}, BuildUI)
	self.callbacks = callbacks
	self.mode = "select"
	self.itemId = nil
	self.touch = callbacks.touch == true
	self.pad = callbacks.pad == true
	self.slots = {} :: { [string]: any }
	self.tabs = {} :: { [string]: any }
	self.query = ""

	local gui, root = C.screen("FV_Build", 15)
	C.freeMouse(root)
	self.gui = gui
	self.root = root

	---------------------------------------------------------------------------
	-- The board
	---------------------------------------------------------------------------
	local holder = C.frame({ Name = "Toolbar", AnchorPoint = Vector2.new(0, 1), Parent = root })
	self.holder = holder
	-- Active, so that a click on the board never goes through to the farm.
	local board = C.frame({ Name = "Board", Size = UDim2.fromScale(1, 1), Active = true, Parent = holder })
	if not Art.board(board, BOARD_SCALE) then
		Theme.woodSign(board, 14)
	end

	local buttons = C.frame({
		Name = "Buttons",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -BEAM - 6, 0.5, 0),
		ZIndex = 2,
		Parent = board,
	})
	Theme.list(buttons, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Right, Enum.VerticalAlignment.Center)
	self.buttonsFrame = buttons
	self.snap = callbacks.snap
	self.curved = callbacks.curves == true

	local slotsFrame = C.scroll({
		Name = "Slots",
		Position = UDim2.fromOffset(BEAM + 2, BEAM),
		ScrollingDirection = Enum.ScrollingDirection.X,
		AutomaticCanvasSize = Enum.AutomaticSize.X,
		ScrollBarThickness = 5,
		ScrollBarImageColor3 = Colors.woodEdge,
		ScrollBarImageTransparency = 0,
		ZIndex = 2,
		Parent = board,
	})
	Theme.padding(slotsFrame, 1, 4, 6, 4)
	Theme.list(slotsFrame, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	self.slotsFrame = slotsFrame
	self.emptyLabel = C.label({
		Name = "Empty",
		Text = NOTHING,
		FontFace = Fonts.western,
		TextSize = 16,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		Position = slotsFrame.Position + UDim2.fromOffset(10, 0),
		Visible = false,
		ZIndex = 2,
		Parent = board,
	})

	---------------------------------------------------------------------------
	-- On top of the board: the tabs, and the keys on a computer
	---------------------------------------------------------------------------
	local function shelf(name: string, side: number): Frame
		local frame = C.frame({
			Name = name,
			AnchorPoint = Vector2.new(side, 1),
			Position = UDim2.new(side, if side == 0 then SHELF_EDGE else -SHELF_EDGE, 0, -6),
			Size = UDim2.new(0.5, 40, 0, TAB.Y),
			Parent = holder,
		})
		Theme.list(frame, Enum.FillDirection.Horizontal, TAB_GAP, if side == 0 then Enum.HorizontalAlignment.Left else Enum.HorizontalAlignment.Right, Enum.VerticalAlignment.Center)
		return frame
	end
	self.tabsFrame = shelf("Tabs", 0)
	for i, group in GROUPS do
		local button, api = BuildUI.tile({
			Name = group.id,
			icon = group.icon,
			emoji = group.emoji,
			Size = TAB,
			LayoutOrder = i,
			Parent = self.tabsFrame,
			onClick = function()
				self:clearSearch()
				chosenGroup = group.id
				if callbacks.onTab then
					callbacks.onTab(group.id)
				end
				self:refreshSlots()
				slotsFrame.CanvasPosition = Vector2.zero
			end,
		})
		self.tabs[group.id] = { button = button, api = api }
	end
	self.helpButton = C.button({
		Name = "Help",
		text = "?",
		style = "wood",
		font = Fonts.western,
		textSize = 30,
		Size = UDim2.fromOffset(TAB.X, TAB.Y),
		LayoutOrder = 99,
		radius = 12,
		Parent = self.tabsFrame,
		onClick = callbacks.onHelp,
	})
	self.helpButton.Visible = false
	self.keysFrame = shelf("Keys", 1)
	self.searchBar, self.searchBox = Search.bar({ Size = UDim2.fromOffset(SEARCH_WIDE, TAB.Y), LayoutOrder = -1, Visible = false, Parent = self.keysFrame }, function(query)
		if query == self.query then
			return
		end
		self.query = query
		if query ~= "" then
			chosenGroup = "All"
		end
		self:refreshSlots()
		slotsFrame.CanvasPosition = Vector2.zero
	end)
	-- What a gamepad aims with: the middle of the screen.
	local dot = C.frame({ Name = "Aim", AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(10, 10), BackgroundTransparency = 0, BackgroundColor3 = Color3.new(1, 1, 1), Visible = self.pad, Parent = root })
	Theme.corner(dot, 5)
	Theme.stroke(dot, Colors.woodEdge, 2, 0)
	self.aimDot = dot

	---------------------------------------------------------------------------
	-- Touch screens: turn, place and cancel, above the jump button
	---------------------------------------------------------------------------
	self.touchActions = corner("TouchActions", TOUCH_WIDE, 3, root)
	self.touchControls, self.turnButtons = BuildUI.touchControls(root, callbacks)

	self.conns = {
		State.Changed:Connect(function()
			self:refreshSlots()
		end),
		gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
			self:arrange()
		end),
		root:GetPropertyChangedSignal("Size"):Connect(function() -- C.currentScale changed
			self:arrange()
		end),
	}
	self:refreshSlots()
	self:makeButtons()
	self:setMode("select", nil)
	self:arrange()
	-- Up from under the edge of the screen.
	local at = holder.Position
	holder.Position = at + UDim2.fromOffset(0, 260)
	Theme.tween(holder, 0.3, { Position = at }, Enum.EasingStyle.Back)
	return self
end

-- Snap and Done, with bigger words on a touch screen.
function BuildUI:makeButtons()
	for _, child in self.buttonsFrame:GetChildren() do
		if child:IsA("GuiObject") then
			child:Destroy()
		end
	end
	local size = Vector2.new(if self.touch then TOUCH_WIDE else TILE.X, TILE.Y)
	local textSize = if self.touch then TOUCH_TEXT else nil
	local _, snapApi = BuildUI.tile({ Name = "Snap", icon = Icons.Magnet, emoji = "🧲", text = "Snap on", textSize = textSize, Size = size, LayoutOrder = 1, Parent = self.buttonsFrame, onClick = self.callbacks.onSnap })
	self.snapApi = snapApi
	self:setSnap(self.snap)
	-- On a touch screen the board has no room for it: there it stands on top, where a computer has the keys.
	if self.curves then
		self.curves.button:Destroy()
	end
	local curves, curvesApi
	if self.touch then
		curves, curvesApi = C.button({ Name = "Curves", text = "Curved", style = "wood", font = Fonts.western, textSize = TOUCH_TEXT, Size = UDim2.fromOffset(TOUCH_WIDE, TAB.Y), radius = 12, Parent = self.keysFrame, onClick = self.callbacks.onCurves })
	else
		curves, curvesApi = BuildUI.tile({ Name = "Curves", icon = Icons.Path, emoji = "〰️", text = "Curved", Size = size, LayoutOrder = 0, Parent = self.buttonsFrame, onClick = self.callbacks.onCurves })
	end
	self.curves = { button = curves, api = curvesApi }
	self:showCurves()
	self.doneButton = BuildUI.tile({ Name = "Done", icon = Icons.Check, emoji = "✔", text = "Done", textSize = textSize, Size = size, LayoutOrder = 2, Parent = self.buttonsFrame, onClick = self.callbacks.onExit })
	self:fitSlots()
end

-- The slots get the room that Snap and Done leave.
function BuildUI:fitSlots()
	local wide = if self.touch then TOUCH_WIDE else TILE.X
	local room = if self.doneButton.Visible then wide * 2 + 8 else wide
	if self.curves.button.Visible and not self.touch then
		room += wide + 8
	end
	self.buttonsFrame.Size = UDim2.fromOffset(room, TILE.Y)
	self.slotsFrame.Size = UDim2.new(1, -(BEAM * 2 + 2 + room + 16), 1, -BEAM * 2)
	self.emptyLabel.Size = self.slotsFrame.Size - UDim2.fromOffset(20, 0)
	self:fitSearch()
end

-- The search bar gets the room between the tabs and what stands on the right. A gamepad
-- can't get to it, and the lesson has only a few things to choose from.
function BuildUI:fitSearch()
	local _, practice = self:inventory()
	local wide = if self.touch then SEARCH_WIDE_TOUCH else SEARCH_WIDE
	if self.touch and self.boardWidth then
		local room = self.boardWidth - SHELF_EDGE * 2
		for _, tab in self.tabsFrame:GetChildren() do
			if tab:IsA("GuiObject") and tab.Visible then
				room -= TAB.X + TAB_GAP
			end
		end
		if self.curves.button.Visible then
			room -= TOUCH_WIDE + TAB_GAP
		end
		wide = math.min(wide, room)
	end
	local shown = self.hasItems and not practice and not self.pad and wide >= SEARCH_LEAST
	if self.searchBar.Visible and not shown then
		self.searchBox:ReleaseFocus()
	end
	self.searchBar.Visible = shown
	self.searchBar.Size = UDim2.fromOffset(math.max(wide, SEARCH_LEAST), TAB.Y)
	self.searchBox.TextSize = if self.touch then TOUCH_TEXT else 18
end

function BuildUI:clearSearch()
	self.query = ""
	self.searchBox.Text = ""
end

-- The switch for round paths is there while it is about paths.
function BuildUI:showCurves()
	local _, practice = self:inventory()
	local held = Catalog.get(self.itemId or "")
	local holding = self.mode == "place" and held ~= nil and groupOf(held) == "Path"
	self.curves.button.Visible = not practice and (chosenGroup == "Path" or holding)
	self.curves.api.setStyle(if self.curved then "woodOn" else "wood")
end

function BuildUI:arrange()
	local size = self.gui.AbsoluteSize / C.currentScale
	if size.Y <= 1 or self.closing then
		return -- not laid out yet
	end
	local layout = BuildLayout.place(size.X, size.Y, C.currentScale, self.touch)
	self.holder.Size = UDim2.fromOffset(layout.width, BuildLayout.HEIGHT)
	self.boardWidth = layout.width
	self:fitSearch()
	self.holder.Position = UDim2.new(0, layout.left, 1, -layout.bottom)
	self.touchControls.Position = UDim2.new(1, -16, 1, -layout.controls)
	local over = if self.touch then layout.controls else layout.bottom + BuildLayout.HEIGHT + BuildLayout.TABS + 12
	self.touchActions.Position = UDim2.new(1, -16, 1, -over)
	-- The middle of the whole screen, also of what is under the top bar.
	self.aimDot.Position = UDim2.new(0.5, 0, 0.5, -GuiService:GetGuiInset().Y / 2 / C.currentScale)
end

function BuildUI:inventory(): ({ [string]: any }, boolean?)
	if self.callbacks.inventory then
		return self.callbacks.inventory()
	end
	return State.current.inventory, false
end

function BuildUI:placeableItems(): { { item: Catalog.Item, count: number } }
	local out = {}
	for itemId, count in (self:inventory()) do
		local item = Catalog.get(itemId)
		local n = tonumber(count) or 0
		if item and item.placeable and n > 0 then
			table.insert(out, { item = item, count = n })
		end
	end
	table.sort(out, function(a, b)
		local ga, gb = ORDER[groupOf(a.item)], ORDER[groupOf(b.item)]
		if ga ~= gb then
			return ga < gb
		end
		local ra, rb = Rarity.get(a.item.rarity or "Common").order, Rarity.get(b.item.rarity or "Common").order
		if ra ~= rb then
			return ra < rb
		end
		return a.item.name < b.item.name
	end)
	return out
end

function BuildUI:makeSlot(item: Catalog.Item)
	local accent = Theme.shade(ItemCard.accentFor(item), -0.1)
	local btn = C.make("TextButton", {
		Name = "Slot_" .. item.id,
		Text = "",
		AutoButtonColor = false,
		Size = UDim2.fromOffset(SLOT.X, SLOT.Y),
		ZIndex = 2,
	})
	Theme.paper(btn, 10)
	local stroke = btn:FindFirstChildOfClass("UIStroke")
	stroke.Color = accent
	Viewport.create(btn, function()
		return ItemCard.buildPreview(item.id)
	end, { group = "buildbar", spin = false, ZIndex = 2, yaw = 30, pitch = 22, Position = UDim2.fromOffset(4, 2), Size = UDim2.new(1, -8, 1, -36) })
	C.label({
		Name = "ItemName",
		Text = item.name,
		FontFace = Fonts.bodyHeavy,
		TextSize = 14,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextTruncate = Enum.TextTruncate.AtEnd,
		LineHeight = 0.9,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 4, 1, -2),
		Size = UDim2.new(1, -8, 0, 32), -- two lines
		ZIndex = 3,
		Parent = btn,
	})
	local count = C.keyHint("x0", { Name = "Count", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -3, 0, 3), ZIndex = 3, Parent = btn })
	local scale = Instance.new("UIScale")
	scale.Parent = btn
	btn.MouseEnter:Connect(function()
		Theme.tween(scale, 0.1, { Scale = 1.04 })
	end)
	btn.MouseLeave:Connect(function()
		Theme.tween(scale, 0.12, { Scale = 1 })
	end)
	btn.Activated:Connect(function()
		-- The same item again puts it away.
		if self:isPlacing(item.id) then
			self.callbacks.onSelectTool()
		else
			self.callbacks.onPickItem(item.id)
		end
	end)
	btn.Parent = self.slotsFrame
	return { button = btn, stroke = stroke, countText = count:FindFirstChild("Text"), accent = accent, group = groupOf(item), item = item }
end

function BuildUI:isPlacing(itemId: string): boolean
	return (self.mode == "place" or self.mode == "fence") and self.itemId == itemId
end

function BuildUI:refreshSlots()
	local list = self:placeableItems()
	local seen, groups, kinds = {}, {}, 0
	for i, entry in list do
		local id = entry.item.id
		seen[id] = true
		local slot = self.slots[id]
		if not slot then
			slot = self:makeSlot(entry.item)
			self.slots[id] = slot
		end
		slot.button.LayoutOrder = i
		slot.countText.Text = "x" .. Util.compact(entry.count)
		if not groups[slot.group] then
			groups[slot.group] = true
			kinds += 1
		end
	end
	local inventory, keepTabs = self:inventory()
	for id in if keepTabs then inventory else {} do
		local item = Catalog.get(id)
		if item and not groups[groupOf(item)] then
			groups[groupOf(item)] = true
			kinds += 1
		end
	end
	-- Only the tabs with something in them, and none for a single kind.
	if not groups[chosenGroup] then
		chosenGroup = "All"
	end
	self.group = chosenGroup
	for id, tab in self.tabs do
		tab.button.Visible = kinds > 1 and (id == "All" or groups[id] == true)
		tab.api.setStyle(if id == chosenGroup then "woodOn" else "wood")
	end
	local found, any = Search.matcher(self.query), false
	for id, slot in self.slots do
		if seen[id] then
			local item = slot.item
			slot.button.Visible = (chosenGroup == "All" or slot.group == chosenGroup) and found(item.name, item.rarity, slot.group, ItemCard.CATEGORY_NAMES[item.category])
			any = any or slot.button.Visible
		else
			slot.button:Destroy()
			self.slots[id] = nil
		end
	end
	self.hasItems = #list > 0
	self.emptyLabel.Text = if self.hasItems then "Nothing you have fits that search." else NOTHING
	self.emptyLabel.Visible = not any
	if self.curves then -- not while the screen is being made
		self:showCurves()
		self:fitSlots()
	end
	self:paintSlots()
end

function BuildUI:nextItem(way: number): string?
	local list = {}
	for _, entry in self:placeableItems() do
		if self.slots[entry.item.id] and self.slots[entry.item.id].button.Visible then
			table.insert(list, entry.item.id)
		end
	end
	local at = table.find(list, self.itemId)
	if #list == 0 then
		return nil
	end
	return list[if at then (at - 1 + way) % #list + 1 elseif way > 0 then 1 else #list]
end

function BuildUI:paintSlots()
	for id, slot in self.slots do
		local selected = self:isPlacing(id)
		slot.stroke.Color = if selected then Colors.leafDark else slot.accent
		slot.stroke.Thickness = if selected then 4 else 2
	end
end

function BuildUI:showControls()
	local holding = self.mode ~= "select" and self.mode ~= "drag"
	self.touchControls.Visible = self.touch and holding
	-- Its check mark would be the second one, next to the one that places.
	self.doneButton.Visible = not self.touchControls.Visible
	self:showCurves()
	self:fitSlots()
	for _, button in self.turnButtons do
		button.Visible = self.mode ~= "fence"
	end
	local mode = if self.pad and self.mode == "select" and self.touchActions.Visible then "selected" else self.mode
	local shown = if self.touch then "" elseif self.pad then "pad " .. mode else mode
	if self.keysShown == shown then
		return
	end
	self.keysShown = shown
	for _, child in self.keysFrame:GetChildren() do
		if child:IsA("GuiObject") and child ~= self.curves.button and child ~= self.searchBar then
			child:Destroy()
		end
	end
	for i, pair in (if self.touch then nil elseif self.pad then PAD_KEYS[mode] else KEYS[mode]) or {} do
		BuildUI.keySign(pair[1], pair[2], self.keysFrame, i)
	end
end

function BuildUI:setActions(buttons: { { [string]: any } }?, pad: boolean?)
	for _, child in self.touchActions:GetChildren() do
		if child:IsA("GuiObject") then
			child:Destroy()
		end
	end
	self.touchActions.Visible = buttons ~= nil
	-- In pairs from the bottom right up. The main one comes first, by the thumb, and
	-- takes the whole bottom row when there's no pair for it.
	local list = buttons or {}
	local odd = #list % 2
	for i, b in list do
		local place = if i == 1 then 0 else i - 1 + odd
		local column, row = place % 2, place // 2
		BuildUI.tile({
			Name = b.text,
			style = b.style,
			icon = b.icon,
			emoji = b.emoji,
			text = b.text,
			textSize = TOUCH_TEXT,
			Size = Vector2.new(if i == 1 and odd == 1 then TOUCH_WIDE * 2 + TOUCH_GAP else TOUCH_WIDE, TOUCH_TILE),
			AnchorPoint = Vector2.new(1, 1),
			Position = UDim2.new(1, -column * (TOUCH_WIDE + TOUCH_GAP), 1, -row * (TOUCH_TILE + TOUCH_GAP)),
			key = if pad then b.key else nil,
			Parent = self.touchActions,
			onClick = b.fn,
		})
	end
	self:showControls()
end

function BuildUI:setMode(mode: string, itemId: string?)
	self.mode = mode
	self.itemId = itemId
	self:showControls()
	self:paintSlots()
end

function BuildUI:setSnap(on: boolean)
	self.snap = on
	self.snapApi.setText(if on then "Snap on" else "Snap off")
	self.snapApi.setStyle(if on then "woodOn" else "wood")
end

function BuildUI:setCurves(on: boolean)
	self.curved = on
	self:showCurves()
end

function BuildUI:setTouch(on: boolean)
	if self.touch == on then
		return
	end
	self.touch = on
	self:makeButtons()
	self:showControls()
	self:arrange()
end

function BuildUI:setPad(on: boolean)
	self.pad = on
	self.aimDot.Visible = on
	if on and self.query ~= "" then
		self:clearSearch()
		self:refreshSlots()
	end
	self:fitSearch()
	self:showControls()
end

function BuildUI:setHelpShown(on: boolean)
	self.helpButton.Visible = on
	self:fitSearch()
end

function BuildUI:showAll()
	self:clearSearch()
	chosenGroup = "All"
	self:refreshSlots()
	self.slotsFrame.CanvasPosition = Vector2.zero
end

function BuildUI:destroy()
	self.closing = true
	self.searchBox:ReleaseFocus()
	for _, conn in self.conns do
		conn:Disconnect()
	end
	Viewport.cancelGroup("buildbar")
	local gui = self.gui
	self.touchControls.Visible = false
	self.touchActions.Visible = false
	Theme.tween(self.holder, 0.2, { Position = self.holder.Position + UDim2.fromOffset(0, 260) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	task.delay(0.2, function()
		gui:Destroy()
	end)
end

return BuildUI
