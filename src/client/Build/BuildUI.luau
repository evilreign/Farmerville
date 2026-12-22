-- Build mode screen UI: bottom toolbar with placeable items from the inventory,
-- a hint line with the controls, and on-screen buttons for touch devices.
--   local ui = BuildUI.create(callbacks)
--     callbacks: onSelectTool, onPickItem(itemId), onCycleGrid, onExit,
--                onRotate(degrees), onConfirm, onCancel
--   ui:setMode(mode, itemId?)   mode = "select" | "place" | "move" | "fence"
--   ui:setGrid(label)  ui:setTouch(bool)  ui:destroy()
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Parent.UI.Theme)
local C = require(script.Parent.Parent.UI.Components)
local Viewport = require(script.Parent.Parent.UI.Viewport)
local ItemCard = require(script.Parent.Parent.UI.ItemCard)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local Rarity = require(Shared.Config.Rarity)

local BuildUI = {}
BuildUI.__index = BuildUI
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local CATEGORY_ORDER = { Fence = 1, Water = 2, Feeder = 3, Landscaping = 4, Decoration = 5 }

local HINTS = {
	select = "Click an item on your plot to select it  ·  M move  ·  pick something below to place it  ·  B to leave",
	place = "Click to place (snaps to the ground)  ·  R / T rotate 15°  ·  Q / E rotate 90°  ·  G grid: %s  ·  X put away",
	move = "Click to drop it here (follows the ground)  ·  R / T rotate 15°  ·  Q / E rotate 90°  ·  G grid: %s  ·  X cancel",
	fence = "Click to start, click again to finish (keeps chaining)  ·  Shift: free angle  ·  G grid: %s  ·  X stop",
}
local TOUCH_HINTS = {
	select = "Tap an item on your plot to select it, or pick something below to place it",
	place = "Tap the ground to aim, rotate, then press the check to place",
	move = "Tap where it should go, rotate, then press the check",
	fence = "Tap a point, press the check to start; tap the end point and press the check again",
}

function BuildUI.create(callbacks: { [string]: any })
	local self = setmetatable({}, BuildUI)
	self.callbacks = callbacks
	self.mode = "select"
	self.itemId = nil
	self.grid = "4 studs"
	self.touch = false
	self.slots = {} :: { [string]: any }

	local gui, root = C.screen("FV_Build", 15)
	self.gui = gui
	self.root = root

	---------------------------------------------------------------------------
	-- Toolbar
	---------------------------------------------------------------------------
	local barHolder, bar = C.panel({
		Name = "Toolbar",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, 130),
		Size = UDim2.new(0.8, 0, 0, 118),
		shadowStrength = 1.3,
		Parent = root,
	})
	local constraint = Instance.new("UISizeConstraint")
	constraint.MaxSize = Vector2.new(1000, 118)
	constraint.MinSize = Vector2.new(640, 118)
	constraint.Parent = barHolder
	self.barHolder = barHolder
	Theme.tween(barHolder, 0.3, { Position = UDim2.new(0.5, 0, 1, -12) }, Enum.EasingStyle.Back)

	local selectBtn, selectApi = C.button({
		Name = "SelectTool",
		text = "",
		style = "primary",
		Size = UDim2.fromOffset(92, 92),
		Position = UDim2.fromOffset(13, 13),
		radius = 14,
		Parent = bar,
		onClick = function()
			callbacks.onSelectTool()
		end,
	})
	self.selectApi = selectApi
	C.label({ Text = "✋", TextSize = 34, TextXAlignment = Enum.TextXAlignment.Center, Position = UDim2.fromOffset(0, 10), Size = UDim2.new(1, 0, 0, 40), ZIndex = 2, Parent = selectBtn })
	self.selectLabel = C.label({
		Text = "Select",
		FontFace = Fonts.bodyHeavy,
		TextSize = 15,
		TextColor3 = Colors.textOnAccent,
		TextStrokeColor3 = Theme.ButtonStyles.primary.textStroke,
		TextStrokeTransparency = 0.7,
		TextXAlignment = Enum.TextXAlignment.Center,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 0, 1, -8),
		Size = UDim2.new(1, 0, 0, 18),
		ZIndex = 2,
		Parent = selectBtn,
	})

	local slotsFrame = C.scroll({
		Name = "Slots",
		Position = UDim2.fromOffset(118, 6),
		Size = UDim2.new(1, -118 - 132, 1, -12),
		ScrollingDirection = Enum.ScrollingDirection.X,
		AutomaticCanvasSize = Enum.AutomaticSize.X,
		ScrollBarThickness = 6,
		Parent = bar,
	})
	slotsFrame.HorizontalScrollBarInset = Enum.ScrollBarInset.ScrollBar
	Theme.padding(slotsFrame, 7, 6, 4, 4)
	Theme.list(slotsFrame, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	self.slotsFrame = slotsFrame
	self.emptyLabel = C.label({
		Name = "Empty",
		Text = "Your inventory has nothing to place yet. Visit the farmers market (K)!",
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Colors.textDim,
		TextXAlignment = Enum.TextXAlignment.Center,
		Position = UDim2.fromOffset(118, 0),
		Size = UDim2.new(1, -250, 1, 0),
		Visible = false,
		Parent = bar,
	})

	local right = C.frame({
		Name = "Right",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -12, 0.5, 0),
		Size = UDim2.fromOffset(112, 96),
		Parent = bar,
	})
	Theme.list(right, Enum.FillDirection.Vertical, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	local _, gridApi = C.button({
		Name = "Grid",
		text = "Grid: 4",
		style = "neutral",
		Size = UDim2.fromOffset(112, 40),
		textSize = 15,
		LayoutOrder = 1,
		Parent = right,
		onClick = function()
			callbacks.onCycleGrid()
		end,
	})
	self.gridApi = gridApi
	C.button({
		Name = "Done",
		text = "Done",
		style = "success",
		Size = UDim2.fromOffset(112, 44),
		textSize = 17,
		LayoutOrder = 2,
		Parent = right,
		onClick = function()
			callbacks.onExit()
		end,
	})

	---------------------------------------------------------------------------
	-- Hint line above the toolbar
	---------------------------------------------------------------------------
	local hint = C.frame({
		Name = "Hint",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -142),
		Size = UDim2.fromOffset(0, 34),
		AutomaticSize = Enum.AutomaticSize.X,
		BackgroundTransparency = 0.06,
		BackgroundColor3 = Colors.panel,
		Active = true,
		Parent = root,
	})
	Theme.corner(hint, 999)
	Theme.stroke(hint, Colors.line, 1, 0)
	Theme.padding(hint, 0, 18, 0, 18)
	self.hintText = C.label({
		Name = "Text",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 15,
		TextColor3 = Colors.text,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		TextWrapped = false,
		Parent = hint,
	})
	local titlePill = C.pill("BUILD MODE", Colors.leafSoft, Colors.leafDeep, {
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 0, -6),
		textSize = 14,
		stroke = Colors.leaf,
		Parent = hint,
	})
	self.titlePillText = titlePill:FindFirstChild("Text") :: TextLabel

	---------------------------------------------------------------------------
	-- Touch controls (right side, above the jump button)
	---------------------------------------------------------------------------
	local touch = C.frame({
		Name = "TouchControls",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -16, 0.42, 0),
		Size = UDim2.fromOffset(176, 250),
		Visible = false,
		Parent = root,
	})
	local touchGrid = Instance.new("UIGridLayout")
	touchGrid.CellSize = UDim2.fromOffset(80, 72)
	touchGrid.CellPadding = UDim2.fromOffset(12, 10)
	touchGrid.SortOrder = Enum.SortOrder.LayoutOrder
	touchGrid.HorizontalAlignment = Enum.HorizontalAlignment.Right
	touchGrid.Parent = touch
	local function touchButton(text: string, style: string, order: number, fn: () -> ())
		C.button({ Name = "T" .. order, text = text, style = style, textSize = 22, LayoutOrder = order, radius = 16, Parent = touch, onClick = fn })
	end
	touchButton("↺ 15°", "neutral", 1, function()
		callbacks.onRotate(-15)
	end)
	touchButton("↻ 15°", "neutral", 2, function()
		callbacks.onRotate(15)
	end)
	touchButton("↺ 90°", "neutral", 3, function()
		callbacks.onRotate(-90)
	end)
	touchButton("↻ 90°", "neutral", 4, function()
		callbacks.onRotate(90)
	end)
	touchButton("✔", "success", 5, function()
		callbacks.onConfirm()
	end)
	touchButton("✖", "danger", 6, function()
		callbacks.onCancel()
	end)
	self.touchControls = touch

	self.stateConn = State.Changed:Connect(function()
		self:refreshSlots()
	end)
	self:refreshSlots()
	self:setMode("select", nil)
	return self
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

function BuildUI:makeSlot(item: Catalog.Item)
	local accent = ItemCard.accentFor(item)
	local btn = C.make("TextButton", {
		Name = "Slot_" .. item.id,
		Text = "",
		AutoButtonColor = false,
		BackgroundColor3 = Color3.new(1, 1, 1),
		Size = UDim2.fromOffset(92, 92),
		BorderSizePixel = 0,
	})
	Theme.corner(btn, 14)
	Theme.gradient(btn, Theme.tint(accent, 0.88), Theme.tint(accent, 0.6))
	local stroke = Theme.stroke(btn, Theme.shade(accent, -0.1), 2, 0.1)
	Viewport.create(btn, function()
		return ItemCard.buildPreview(item.id)
	end, { group = "buildbar", spin = false, ZIndex = 2, yaw = 30, pitch = 22 })
	local countPill = C.pill("x0", Colors.white, Colors.text, {
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -4, 0, 4),
		textSize = 14,
		transparency = 0.05,
		stroke = Colors.line,
		ZIndex = 3,
		Parent = btn,
	})
	-- name on a frosted strip so it reads over the 3D preview
	local nameStrip = C.frame({
		Name = "NameStrip",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 3, 1, -3),
		Size = UDim2.new(1, -6, 0, 20),
		BackgroundColor3 = Colors.white,
		BackgroundTransparency = 0.12,
		ZIndex = 3,
		Parent = btn,
	})
	Theme.corner(nameStrip, 8)
	C.label({
		Text = item.name,
		FontFace = Fonts.bodyHeavy,
		TextSize = 14,
		TextColor3 = Colors.text,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Position = UDim2.fromOffset(3, 0),
		Size = UDim2.new(1, -6, 1, 0),
		ZIndex = 3,
		Parent = nameStrip,
	})
	local scale = Instance.new("UIScale")
	scale.Parent = btn
	btn.MouseEnter:Connect(function()
		Theme.tween(scale, 0.1, { Scale = 1.06 })
	end)
	btn.MouseLeave:Connect(function()
		Theme.tween(scale, 0.12, { Scale = 1 })
	end)
	btn.Activated:Connect(function()
		self.callbacks.onPickItem(item.id)
	end)
	btn.Parent = self.slotsFrame
	return { button = btn, stroke = stroke, countText = countPill:FindFirstChild("Text"), accent = accent }
end

function BuildUI:refreshSlots()
	local list = self:placeableItems()
	local seen = {}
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
	end
	for id, slot in self.slots do
		if not seen[id] then
			slot.button:Destroy()
			self.slots[id] = nil
		end
	end
	self.emptyLabel.Visible = #list == 0
	self:paintSlots()
end

function BuildUI:paintSlots()
	for id, slot in self.slots do
		local selected = (self.mode == "place" or self.mode == "fence") and self.itemId == id
		slot.stroke.Color = if selected then Colors.leafDark else Theme.shade(slot.accent, -0.1)
		slot.stroke.Thickness = if selected then 4 else 2
	end
	local selecting = self.mode == "select"
	self.selectApi.setStyle(if selecting then "primary" else "neutral")
	self.selectLabel.TextColor3 = if selecting then Colors.textOnAccent else Colors.text
	self.selectLabel.TextStrokeTransparency = if selecting then 0.7 else 1
end

function BuildUI:updateHint()
	local hints = if self.touch then TOUCH_HINTS else HINTS
	local text = hints[self.mode] or ""
	self.hintText.Text = string.format(text, self.grid)
	local item = self.itemId and Catalog.get(self.itemId)
	if self.mode == "place" or self.mode == "fence" then
		self.titlePillText.Text = string.upper("Placing: " .. (if item then item.name else "item"))
	elseif self.mode == "move" then
		self.titlePillText.Text = "MOVING"
	else
		self.titlePillText.Text = "BUILD MODE"
	end
end

function BuildUI:setMode(mode: string, itemId: string?)
	self.mode = mode
	self.itemId = itemId
	self.touchControls.Visible = self.touch and mode ~= "select"
	self:updateHint()
	self:paintSlots()
end

function BuildUI:setGrid(label: string, short: string)
	self.grid = label
	self.gridApi.setText("Grid: " .. short)
	self:updateHint()
end

function BuildUI:setTouch(on: boolean)
	if self.touch == on then
		return
	end
	self.touch = on
	self.touchControls.Visible = on and self.mode ~= "select"
	self:updateHint()
end

function BuildUI:destroy()
	if self.stateConn then
		self.stateConn:Disconnect()
	end
	Viewport.cancelGroup("buildbar")
	local gui = self.gui
	Theme.tween(self.barHolder, 0.2, { Position = UDim2.new(0.5, 0, 1, 130) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	task.delay(0.2, function()
		gui:Destroy()
	end)
end

return BuildUI
