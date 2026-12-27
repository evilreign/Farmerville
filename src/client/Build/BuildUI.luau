-- Build mode's screen: a wooden board with the items you can place, Snap and Done.
-- Tabs on top of it pick a kind of item. Next to them a computer shows the few keys
-- that matter right now; a touch screen has buttons to turn and place on the right.
--   local ui = BuildUI.create(callbacks)
--     callbacks: snap (on to start with?), touch, onSelectTool, onPickItem(itemId),
--                onSnap, onExit, onTurn(1 or -1), onConfirm, onCancel
--   ui:setMode(mode, itemId?)   mode = "select" | "place" | "move" | "drag" | "fence"
--   ui:setSnap(on)  ui:setTouch(bool)  ui:destroy()
--   ui:setActions(buttons?)     touch: what can be done with the selected item, in the same
--                               place as turn and place; { text, icon, emoji, fn }, the main one first
--   BuildUI.tile(opts) -> button, api   a wooden button with a picture and a word
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local BuildLayout = require(script.Parent.BuildLayout)
local Theme = require(script.Parent.Parent.UI.Theme)
local Art = require(script.Parent.Parent.UI.Art)
local C = require(script.Parent.Parent.UI.Components)
local Viewport = require(script.Parent.Parent.UI.Viewport)
local ItemCard = require(script.Parent.Parent.UI.ItemCard)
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
local TOUCH_TILE = 84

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

-- opts: Name, icon, emoji, text (none: only the picture), Size, LayoutOrder, style, flipped, Parent, onClick
function BuildUI.tile(opts: { [string]: any }): (TextButton, any)
	local size = opts.Size or TILE
	local button, api = C.button({
		Name = opts.Name,
		text = "",
		style = opts.style or "wood",
		Size = UDim2.fromOffset(size.X, size.Y),
		LayoutOrder = opts.LayoutOrder,
		radius = 12,
		Parent = opts.Parent,
		onClick = opts.onClick,
	})
	if not opts.text then
		picture(button, opts.icon, opts.emoji, math.min(size.X, size.Y) - 10, UDim.new(0.5, 0), opts.flipped)
		return button, api
	end
	local label = C.label({
		Name = "Label",
		Text = opts.text,
		FontFace = Fonts.western,
		TextSize = 14,
		TextColor3 = Theme.ButtonText,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = false,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 0, 1, -6),
		Size = UDim2.new(1, 0, 0, 18),
		ZIndex = 2,
		Parent = button,
	})
	local free = size.Y - 24
	picture(button, opts.icon, opts.emoji, free - 8, UDim.new(0, free / 2 + 2), opts.flipped)
	api.setText = function(text: string)
		label.Text = text
	end
	return button, api
end

function BuildUI.create(callbacks: { [string]: any })
	local self = setmetatable({}, BuildUI)
	self.callbacks = callbacks
	self.mode = "select"
	self.itemId = nil
	self.touch = callbacks.touch == true
	self.slots = {} :: { [string]: any }
	self.tabs = {} :: { [string]: any }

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
		Size = UDim2.fromOffset(TILE.X * 2 + 8, TILE.Y),
		ZIndex = 2,
		Parent = board,
	})
	Theme.list(buttons, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Right, Enum.VerticalAlignment.Center)
	local _, snapApi = BuildUI.tile({ Name = "Snap", icon = Icons.Magnet, emoji = "🧲", text = "Snap on", LayoutOrder = 1, Parent = buttons, onClick = callbacks.onSnap })
	self.snapApi = snapApi
	self:setSnap(callbacks.snap)
	BuildUI.tile({ Name = "Done", icon = Icons.Check, emoji = "✔", text = "Done", LayoutOrder = 2, Parent = buttons, onClick = callbacks.onExit })

	local slotsFrame = C.scroll({
		Name = "Slots",
		Position = UDim2.fromOffset(BEAM + 2, BEAM),
		Size = UDim2.new(1, -(BEAM * 2 + 2 + TILE.X * 2 + 8 + 16), 1, -BEAM * 2),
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
		Text = "Nothing to place yet. The market sells fences, troughs and crates!",
		FontFace = Fonts.western,
		TextSize = 16,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		Position = slotsFrame.Position + UDim2.fromOffset(10, 0),
		Size = slotsFrame.Size - UDim2.fromOffset(20, 0),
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
			Position = UDim2.new(side, if side == 0 then 14 else -14, 0, -6),
			Size = UDim2.new(0.5, 40, 0, TAB.Y),
			Parent = holder,
		})
		Theme.list(frame, Enum.FillDirection.Horizontal, 7, if side == 0 then Enum.HorizontalAlignment.Left else Enum.HorizontalAlignment.Right, Enum.VerticalAlignment.Center)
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
				chosenGroup = group.id
				self:refreshSlots()
				slotsFrame.CanvasPosition = Vector2.zero
			end,
		})
		self.tabs[group.id] = { button = button, api = api }
	end
	self.keysFrame = shelf("Keys", 1)

	---------------------------------------------------------------------------
	-- Touch screens: turn, place and cancel, above the jump button
	---------------------------------------------------------------------------
	local function corner(name: string, rows: number): Frame
		local frame = C.frame({
			Name = name,
			AnchorPoint = Vector2.new(1, 1),
			Size = UDim2.fromOffset(TOUCH_TILE * 2 + 12, TOUCH_TILE * rows + 12 * (rows - 1)),
			Visible = false,
			Parent = root,
		})
		local grid = Instance.new("UIGridLayout")
		grid.CellSize = UDim2.fromOffset(TOUCH_TILE, TOUCH_TILE)
		grid.CellPadding = UDim2.fromOffset(12, 12)
		grid.SortOrder = Enum.SortOrder.LayoutOrder
		grid.HorizontalAlignment = Enum.HorizontalAlignment.Right
		grid.VerticalAlignment = Enum.VerticalAlignment.Bottom
		grid.Parent = frame
		return frame
	end
	self.touchActions = corner("TouchActions", 3)
	local touch = corner("TouchControls", 2)
	local size = Vector2.new(TOUCH_TILE, TOUCH_TILE)
	local function turn(way: number)
		return function()
			callbacks.onTurn(way)
		end
	end
	self.turnButtons = {
		(BuildUI.tile({ Name = "TurnLeft", icon = Icons.Turn, emoji = "↺", flipped = true, Size = size, LayoutOrder = 1, Parent = touch, onClick = turn(1) })),
		(BuildUI.tile({ Name = "TurnRight", icon = Icons.Turn, emoji = "↻", Size = size, LayoutOrder = 2, Parent = touch, onClick = turn(-1) })),
	}
	BuildUI.tile({ Name = "Cancel", icon = Icons.Cross, emoji = "✖", Size = size, LayoutOrder = 3, Parent = touch, onClick = callbacks.onCancel })
	BuildUI.tile({ Name = "Confirm", icon = Icons.Check, emoji = "✔", Size = size, LayoutOrder = 4, Parent = touch, onClick = callbacks.onConfirm })
	self.touchControls = touch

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
	self:setMode("select", nil)
	self:arrange()
	-- Up from under the edge of the screen.
	local at = holder.Position
	holder.Position = at + UDim2.fromOffset(0, 260)
	Theme.tween(holder, 0.3, { Position = at }, Enum.EasingStyle.Back)
	return self
end

function BuildUI:arrange()
	local size = self.gui.AbsoluteSize / C.currentScale
	if size.Y <= 1 or self.closing then
		return -- not laid out yet
	end
	local layout = BuildLayout.place(size.X, size.Y, C.currentScale, self.touch)
	self.holder.Size = UDim2.fromOffset(layout.width, BuildLayout.HEIGHT)
	self.holder.Position = UDim2.new(0, layout.left, 1, -layout.bottom)
	self.touchControls.Position = UDim2.new(1, -16, 1, -layout.controls)
	self.touchActions.Position = self.touchControls.Position
end

function BuildUI:placeableItems(): { { item: Catalog.Item, count: number } }
	local out = {}
	for itemId, count in State.current.inventory do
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
	return { button = btn, stroke = stroke, countText = count:FindFirstChild("Text"), accent = accent, group = groupOf(item) }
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
	-- Only the tabs with something in them, and none for a single kind.
	if not groups[chosenGroup] then
		chosenGroup = "All"
	end
	for id, tab in self.tabs do
		tab.button.Visible = kinds > 1 and (id == "All" or groups[id] == true)
		tab.api.setStyle(if id == chosenGroup then "woodOn" else "wood")
	end
	for id, slot in self.slots do
		if seen[id] then
			slot.button.Visible = chosenGroup == "All" or slot.group == chosenGroup
		else
			slot.button:Destroy()
			self.slots[id] = nil
		end
	end
	self.emptyLabel.Visible = #list == 0
	self:paintSlots()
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
	for _, button in self.turnButtons do
		button.Visible = self.mode ~= "fence"
	end
	local shown = if self.touch then "" else self.mode
	if self.keysShown == shown then
		return
	end
	self.keysShown = shown
	for _, child in self.keysFrame:GetChildren() do
		if child:IsA("GuiObject") then
			child:Destroy()
		end
	end
	for i, pair in KEYS[shown] or {} do
		local sign = C.frame({ Name = pair[2], AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromOffset(0, 34), LayoutOrder = i, Parent = self.keysFrame })
		Theme.woodSign(sign, 999)
		Theme.padding(sign, 0, 13, 0, 5)
		Theme.list(sign, Enum.FillDirection.Horizontal, 7, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
		C.keyHint(pair[1], { Name = "Key", LayoutOrder = 1, Parent = sign })
		C.label({
			Name = "What",
			Text = pair[2],
			FontFace = Fonts.western,
			TextSize = 15,
			TextColor3 = Colors.woodText,
			AutomaticSize = Enum.AutomaticSize.X,
			Size = UDim2.fromScale(0, 1),
			TextWrapped = false,
			LayoutOrder = 2,
			Parent = sign,
		})
	end
end

function BuildUI:setActions(buttons: { { [string]: any } }?)
	for _, child in self.touchActions:GetChildren() do
		if child:IsA("GuiObject") then
			child:Destroy()
		end
	end
	self.touchActions.Visible = buttons ~= nil
	for i, b in buttons or {} do
		-- The main one comes last: at the bottom right, by the thumb.
		BuildUI.tile({ Name = b.text, icon = b.icon, emoji = b.emoji, text = b.text, Size = Vector2.new(TOUCH_TILE, TOUCH_TILE), LayoutOrder = -i, Parent = self.touchActions, onClick = b.fn })
	end
end

function BuildUI:setMode(mode: string, itemId: string?)
	self.mode = mode
	self.itemId = itemId
	self:showControls()
	self:paintSlots()
end

function BuildUI:setSnap(on: boolean)
	self.snapApi.setText(if on then "Snap on" else "Snap off")
	self.snapApi.setStyle(if on then "woodOn" else "wood")
end

function BuildUI:setTouch(on: boolean)
	if self.touch == on then
		return
	end
	self.touch = on
	self:showControls()
	self:arrange()
end

function BuildUI:destroy()
	self.closing = true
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
