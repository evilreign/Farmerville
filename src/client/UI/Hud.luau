-- The always-on HUD: coins, Speed and Strength levels (LevelBars), the button dock (Inventory /
-- Market / My Farm / Animal Index), Rebirth, Shop, Trade and Emotes on the right side, News and Settings at the very top, a "Flying" indicator and Studio dev tools. All of it is
-- drawn as matching wooden signs (Theme.woodSign, the "wood" buttons). There is
-- no Build button: picking an item in the Inventory enters build mode (B still
-- toggles it from the keyboard), and the Inventory button lights up while building.
-- The Market button teleports straight to the farmers market.
--   Hud.init({ onInventory, onRebirth, onMarket, onHome, onIndex, onShop, onTrade, onNews, onEmotes, onSettings, onDevCoins })
--   Hud.start({ isFree, isBusy, window, closeWindow })   once: what is in the way of a minigame goes away in it, and a gamepad can use the buttons
--   Hud.setBuildActive(on)
--   Hud.setFlying(on, fast?)
--   Hud.setMarketActive(on)
--   Hud.setTradeActive(on)
--   Hud.setRebirthAlert(on)   marks the Rebirth button while the player can rebirth
--   Hud.button(id)       one button of the dock ("Home", "Market"...)
--   Hud.setHint(id?)   a pulsing gold rim round one button of the dock and an arrow beside it ("Home", "Market"...), or none (the tutorial)
-- Everything sits in a ScreenGui that respects the Roblox top bar
-- (CoreUISafeInsets). The dock is one column. On a touch screen DockLayout keeps it
-- that way; a short window on a computer wraps it into a second column. A new button
-- is one hudButton line in init.
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Art = require(script.Parent.Art)
local DockLayout = require(script.Parent.DockLayout)
local HintArrow = require(script.Parent.HintArrow)
local LevelBars = require(script.Parent.LevelBars)
local NewItems = require(script.Parent.Parent.NewItems)
local PadAim = require(script.Parent.Parent.Build.PadAim)
local Context = require(script.Parent.Parent.Context)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local UIArt = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("UIArt"))

local Hud = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

type DockButton = { button: TextButton, api: any, label: TextLabel, halo: Frame?, setActive: (boolean) -> () }

local dock: { [string]: DockButton } = {}
local rightButtons: Frame? = nil
local covered = false -- a minigame has the screen
local showIdle: () -> () = function() end -- shows or hides what a minigame has no room for
local flyIndicator: Frame? = nil
local flyIndicatorText: TextLabel? = nil

local function isTouch(): boolean
	local ok, touch = pcall(function()
		return UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	end)
	return ok and touch == true
end

-- A square dock button: two nailed planks with an icon, a label (long ones go
-- on two lines) and a key hint.
local function hudButton(parent: Instance, id: string, icon: string | UIArt.Picture, label: string, key: string?, layoutOrder: number, onClick: () -> ()): DockButton
	local holder = C.frame({
		Name = label .. "Holder",
		Size = UDim2.fromScale(1, 1),
		LayoutOrder = layoutOrder,
		Parent = parent,
	})
	-- a soft green halo behind the tile while the tool is active
	local halo = C.glow(holder, Colors.leaf, { Name = "ActiveHalo", Size = UDim2.fromScale(1.45, 1.45), ZIndex = 0, Visible = false })
	local btn, api = C.button({
		Name = id,
		text = "",
		style = "wood",
		planks = true,
		Size = UDim2.fromScale(1, 1),
		radius = 14,
		ZIndex = 1,
		Parent = holder,
		onClick = onClick,
	})
	-- soft drop shadow under the tile
	Theme.shadow(holder, 14, 0.9, 3)
	for _, x in { 0, 1 } do
		for _, y in { 0, 1 } do
			local nail = C.frame({
				Name = "Nail",
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.new(x, if x == 0 then 8 else -8, y, if y == 0 then 8 else -8),
				Size = UDim2.fromOffset(5, 5),
				BackgroundColor3 = Colors.woodEdge,
				BackgroundTransparency = 0,
				Parent = btn,
			})
			Theme.corner(nail, 999)
		end
	end
	local twoLines = #label > 9
	if type(icon) == "table" then
		Art.icon(btn, icon, { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, if twoLines then 3 else 5), Size = UDim2.fromOffset(42, 42), ZIndex = 2 })
	else
		C.label({
			Name = "Icon",
			Text = icon,
			FontFace = Fonts.bodyBold,
			TextSize = 32,
			TextColor3 = Colors.text,
			TextXAlignment = Enum.TextXAlignment.Center,
			Position = UDim2.fromOffset(0, if twoLines then 4 else 7),
			Size = UDim2.new(1, 0, 0, 36),
			ZIndex = 2,
			Parent = btn,
		})
	end
	local text = C.label({
		Name = "Label",
		Text = label,
		FontFace = Fonts.western,
		TextSize = 14,
		TextColor3 = Theme.ButtonText,
		TextXAlignment = Enum.TextXAlignment.Center,
		LineHeight = 0.9,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 0, 1, if twoLines then -4 else -14),
		Size = UDim2.new(1, 0, 0, if twoLines then 34 else 20),
		ZIndex = 2,
		Parent = btn,
	})
	if key and not isTouch() then
		local hint = C.keyHint(key, {
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.new(1, 6, 0, -6),
			ZIndex = 3,
			Parent = btn,
		})
		hint.Name = "KeyHint"
	end
	local entry: DockButton = {
		button = btn,
		api = api,
		label = text,
		halo = halo,
		setActive = function(_: boolean) end,
	}
	entry.setActive = function(on: boolean)
		api.setStyle(if on then "woodOn" else "wood")
		halo.Visible = on
	end
	dock[id] = entry
	return entry
end

-- A low button for the strip at the very top: the picture with its name beside it.
local function topButton(parent: Instance, id: string, picture: UIArt.Picture, emoji: string, key: string, onClick: () -> ()): DockButton
	local btn, api = C.button({ Name = id, text = "", style = "wood", radius = 12, Parent = parent, onClick = onClick })
	local at = { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 8, 0.5, 0), Size = UDim2.fromOffset(34, 34), ZIndex = 2 }
	if not Art.icon(btn, picture, at) then
		C.label({ Name = "Icon", Text = emoji, TextSize = 26, TextXAlignment = Enum.TextXAlignment.Center, AnchorPoint = at.AnchorPoint, Position = at.Position, Size = at.Size, ZIndex = 2, Parent = btn })
	end
	local label = C.label({
		Name = "Label",
		Text = id,
		FontFace = Fonts.western,
		TextSize = 16,
		TextColor3 = Theme.ButtonText,
		TextWrapped = false,
		Position = UDim2.fromOffset(47, 0),
		Size = UDim2.new(1, -50, 1, 0),
		ZIndex = 2,
		Parent = btn,
	})
	if not isTouch() then
		C.keyHint(key, { AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, 5, 1, 7), textSize = 12, ZIndex = 3, Parent = btn }).Name = "KeyHint"
	end
	local entry: DockButton = { button = btn, api = api, label = label, setActive = function(_: boolean) end }
	dock[id] = entry
	return entry
end

-- While a gamepad is used, its button takes the place of the key on this one. The picture is
-- Roblox's own, so it is the right one for the gamepad they hold.
local function padHint(button: TextButton, code: Enum.KeyCode, words: string)
	local key = button:FindFirstChild("KeyHint") :: Frame?
	local got, image = pcall(function()
		return UserInputService:GetImageForKeyCode(code)
	end)
	local props = { Name = "PadHint", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, 8, 0, -8), ZIndex = 3, Visible = false, Parent = button }
	local hint: GuiObject
	if got and type(image) == "string" and image ~= "" then
		hint = C.frame(props)
		hint.Size = UDim2.fromOffset(38, 38)
		hint.BackgroundColor3 = Colors.woodEdge
		hint.BackgroundTransparency = 0
		Theme.corner(hint, 999)
		C.make("ImageLabel", { Name = "Picture", Image = image, BackgroundTransparency = 1, ScaleType = Enum.ScaleType.Fit, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(30, 30), ZIndex = 4, Parent = hint })
	else
		hint = C.keyHint(words, props)
	end
	local function show()
		local console, tv = pcall(function()
			return GuiService:IsTenFootInterface()
		end)
		local pad = PadAim.isOn(console and tv)
		hint.Visible = pad
		if key then
			key.Visible = not pad
		end
	end
	UserInputService.LastInputTypeChanged:Connect(show)
	show()
end

function Hud.init(handlers: { [string]: any })
	local gui, root = C.screen("FV_Hud", 10)
	dock = {}

	---------------------------------------------------------------------------
	-- Coins
	---------------------------------------------------------------------------
	local topLeft = C.frame({
		Name = "TopLeft",
		Position = UDim2.fromOffset(16, 12),
		Size = UDim2.fromOffset(520, 56 + 8 + LevelBars.HEIGHT),
		Parent = root,
	})
	Theme.list(topLeft, Enum.FillDirection.Vertical, 8)

	-- The sign is as wide as the number on it, and grows and shrinks with it.
	-- The "+1,500" next to it follows its right edge.
	local coinRow = C.frame({ Name = "CoinRow", Size = UDim2.new(1, 0, 0, 56), LayoutOrder = 1, Parent = topLeft })
	Theme.list(coinRow, Enum.FillDirection.Horizontal, 10, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	local coinBody = C.frame({
		Name = "Coins",
		Size = UDim2.fromOffset(0, 56),
		AutomaticSize = Enum.AutomaticSize.X,
		LayoutOrder = 1,
		Parent = coinRow,
	})
	Theme.woodSign(coinBody, 999)
	Theme.padding(coinBody, 0, 20, 0, 9)
	Theme.list(coinBody, Enum.FillDirection.Horizontal, 9, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	local coin = C.coin(38, { LayoutOrder = 1 })
	coin.Parent = coinBody
	local amount = C.label({
		Name = "Amount",
		Text = "0",
		FontFace = Fonts.numberHeavy,
		TextSize = 26,
		TextColor3 = Colors.woodText,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		TextWrapped = false,
		LayoutOrder = 2,
		Parent = coinBody,
	})
	local amountScale = Instance.new("UIScale")
	amountScale.Parent = coinBody

	-- floating "+1,500" / "-300" text, on its own little pill so it reads over the world
	local deltaHolder = C.frame({ Name = "DeltaHolder", Size = UDim2.new(0, 0, 1, 0), LayoutOrder = 2, ZIndex = 5, Parent = coinRow })
	local deltaPill = C.frame({
		Name = "DeltaPill",
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.fromScale(0, 0.5),
		Size = UDim2.fromOffset(0, 28),
		AutomaticSize = Enum.AutomaticSize.X,
		Parent = deltaHolder,
	})
	Theme.woodSign(deltaPill, 999)
	deltaPill.BackgroundTransparency = 1
	local deltaStroke = deltaPill:FindFirstChildOfClass("UIStroke") :: UIStroke
	deltaStroke.Transparency = 1
	Theme.padding(deltaPill, 0, 10, 0, 10)
	local deltaLabel = C.label({
		Name = "Delta",
		Text = "",
		FontFace = Fonts.numberHeavy,
		TextSize = 18,
		TextColor3 = Colors.woodGood,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		TextTransparency = 1,
		TextWrapped = false,
		Parent = deltaPill,
	})

	local shown = Instance.new("NumberValue")
	shown.Value = State.current.coins
	shown.Changed:Connect(function(v)
		amount.Text = Util.commas(v)
	end)
	amount.Text = Util.commas(shown.Value)
	local lastCoins = State.current.coins
	local coinTween: Tween? = nil
	local hadState = false
	local function onCoins(newCoins: number)
		if not hadState and State.received then
			-- first real state from the server: show it without a count-up
			hadState = true
			lastCoins = newCoins
			shown.Value = newCoins
			amount.Text = Util.commas(newCoins)
			return
		end
		if newCoins == lastCoins then
			return
		end
		local delta = newCoins - lastCoins
		lastCoins = newCoins
		if coinTween then
			coinTween:Cancel()
		end
		local duration = math.clamp(math.log10(math.abs(delta) + 1) * 0.18, 0.25, 0.9)
		coinTween = TweenService:Create(shown, TweenInfo.new(duration, Enum.EasingStyle.Quart, Enum.EasingDirection.Out), { Value = newCoins })
		;(coinTween :: Tween):Play()
		-- pop and floating delta
		amountScale.Scale = 1.06
		Theme.tween(amountScale, 0.35, { Scale = 1 }, Enum.EasingStyle.Back)
		deltaLabel.Text = (if delta > 0 then "+" else "-") .. Util.commas(math.abs(delta))
		deltaLabel.TextColor3 = if delta > 0 then Colors.woodGood else Colors.woodBad
		deltaLabel.TextTransparency = 0
		deltaPill.BackgroundTransparency = 0
		deltaStroke.Transparency = 0
		deltaPill.Position = UDim2.fromScale(0, 0.5)
		Theme.tween(deltaLabel, 1.2, { TextTransparency = 1 }, Enum.EasingStyle.Quad)
		Theme.tween(deltaPill, 1.2, { BackgroundTransparency = 1, Position = UDim2.new(0, 0, 0.5, -24) }, Enum.EasingStyle.Quad)
		Theme.tween(deltaStroke, 1.2, { Transparency = 1 }, Enum.EasingStyle.Quad)
	end

	LevelBars.star(coinRow, 3)
	local setLevelsBeside = LevelBars.mount(topLeft, 2)

	---------------------------------------------------------------------------
	-- Dev button (Studio only)
	---------------------------------------------------------------------------
	local devButton, devApi = C.button({
		Name = "DevCoins",
		text = "Dev: +100k coins",
		style = "wood",
		font = Fonts.western,
		Size = UDim2.fromOffset(170, 32),
		textSize = 14,
		LayoutOrder = 4,
		Parent = coinRow,
	})
	devButton.Visible = false
	local devBusy = false
	devButton.Activated:Connect(function()
		if devBusy then
			return
		end
		devBusy = true
		devApi.setBusy(true)
		if handlers.onDevCoins then
			handlers.onDevCoins()
		end
		devApi.setBusy(false)
		devBusy = false
	end)

	---------------------------------------------------------------------------
	-- Dock (left side, under the levels; on a phone next to them, see DockLayout)
	---------------------------------------------------------------------------
	local touch = isTouch()
	local size = if touch then DockLayout.BUTTON else DockLayout.COMPUTER_BUTTON
	local stack = C.frame({
		Name = "Buttons",
		Parent = root,
	})
	local top = 12 + 56 + 8 + LevelBars.HEIGHT + 14
	stack.Position = UDim2.fromOffset(16, top)
	local stackScale = Instance.new("UIScale")
	stackScale.Scale = DockLayout.COMPUTER_SCALE
	stackScale.Parent = stack
	-- Down to the bottom of the screen; the scale also works on the stack's own size.
	stack.Size = UDim2.new(0, size * 2 + 14, 1 / stackScale.Scale, -(top + 8) / stackScale.Scale)
	local grid = Instance.new("UIGridLayout")
	grid.CellSize = UDim2.fromOffset(size, size)
	grid.CellPadding = UDim2.fromOffset(14, DockLayout.GAP)
	grid.FillDirection = Enum.FillDirection.Vertical
	grid.HorizontalAlignment = Enum.HorizontalAlignment.Left
	grid.VerticalAlignment = Enum.VerticalAlignment.Top
	grid.SortOrder = Enum.SortOrder.LayoutOrder
	grid.Parent = stack

	local function call(name: string)
		return function()
			local fn = handlers[name]
			if fn then
				fn()
			end
		end
	end
	local bag = hudButton(stack, "Inventory", "🎒", "Inventory", "I", 1, call("onInventory"))
	-- How many things in it are new. The key is in the other corner.
	local setNew = C.countBadge(bag.button, { Position = UDim2.fromOffset(4, 4), textSize = 18 })
	local function showNew()
		setNew(NewItems.count())
	end
	NewItems.Changed:Connect(showNew)
	showNew()
	hudButton(stack, "Market", "🧺", "Market", "K", 2, call("onMarket"))
	hudButton(stack, "Home", if UIArt.Icons.Farm.id ~= "" then UIArt.Icons.Farm else "🏡", "My Farm", "H", 3, call("onHome"))
	hudButton(stack, "Index", "📖", "Animal Index", "J", 4, call("onIndex"))

	if touch then
		local count = 0
		for _ in dock do
			count += 1
		end
		-- One column. The extra gap is slack: rounded to pixels, an exact fit could still wrap.
		stack.Size = UDim2.fromOffset(size, DockLayout.length(count) + DockLayout.GAP)
		local function arrange()
			local height = gui.AbsoluteSize.Y / C.currentScale
			if height <= 1 then
				return -- not laid out yet
			end
			local layout = DockLayout.touch(height, count, LevelBars.HEIGHT)
			stack.Position = UDim2.fromOffset(DockLayout.LEFT, layout.top)
			stackScale.Scale = layout.scale
			setLevelsBeside(layout.beside)
		end
		gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(arrange)
		root:GetPropertyChangedSignal("Size"):Connect(arrange) -- C.currentScale changed
		arrange()
	end

	---------------------------------------------------------------------------
	-- Rebirth, Shop, Trade and Emotes (the middle of the right side)
	---------------------------------------------------------------------------
	local right = C.frame({ Name = "RightButtons", Size = UDim2.fromScale(1, 1), Parent = root })
	local spots: { [string]: { frame: Frame, scale: UIScale } } = {}
	local function rightButton(at: string, id: string, picture: UIArt.Picture, emoji: string, key: string, onClick: () -> ()): DockButton
		local spot = C.frame({
			Name = id .. "Spot",
			AnchorPoint = Vector2.new(1, 0.5),
			Size = UDim2.fromOffset(size, size),
			Parent = right,
		})
		local spotScale = Instance.new("UIScale")
		spotScale.Parent = spot
		spots[at] = { frame = spot, scale = spotScale }
		return hudButton(spot, id, if picture.id ~= "" then picture else emoji, id, key, 1, onClick)
	end
	local rebirth = rightButton("rebirth", "Rebirth", UIArt.Icons.Rebirth, "🔄", "U", call("onRebirth"))
	local shop = rightButton("shop", "Shop", UIArt.Icons.Shop, "🛒", "P", call("onShop"))
	rightButton("trade", "Trade", UIArt.Icons.Trade, "🤝", "T", call("onTrade"))
	local emotes = rightButton("emotes", "Emotes", UIArt.Emotes.Emotes, "👋", "C", call("onEmotes"))
	padHint(rebirth.button, Enum.KeyCode.DPadRight, "D-pad right")
	padHint(emotes.button, Enum.KeyCode.DPadDown, "D-pad down")
	local function arrangeRight()
		local screen = gui.AbsoluteSize / C.currentScale
		if screen.Y <= 1 then
			return -- not laid out yet
		end
		local layout: any = DockLayout.right(touch, screen.X, screen.Y, C.currentScale)
		for at, spot in spots do
			spot.frame.Position = UDim2.new(1, -DockLayout.EDGE, 0, layout[at])
			spot.scale.Scale = layout.scale
		end
	end
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(arrangeRight)
	root:GetPropertyChangedSignal("Size"):Connect(arrangeRight) -- C.currentScale changed
	arrangeRight()
	rightButtons = right

	---------------------------------------------------------------------------
	-- News and Settings, at the very top: in the strip beside Roblox's own buttons
	---------------------------------------------------------------------------
	local topGui, topRoot = C.screen("FV_HudTop", 10)
	topGui.ScreenInsets = Enum.ScreenInsets.TopbarSafeInsets
	local strip = C.frame({ Name = "Strip", AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), Parent = topRoot })
	local stripScale = Instance.new("UIScale") -- the strip is as high on every screen, so this undoes C.currentScale
	stripScale.Parent = strip
	local news = topButton(strip, "News", UIArt.Icons.News, "📰", "N", call("onNews"))
	local settings = topButton(strip, "Settings", UIArt.Icons.Settings, "⚙️", "L", call("onSettings"))
	local function arrangeStrip()
		local free = topGui.AbsoluteSize
		if free.X <= 1 then
			return -- not laid out yet
		end
		local layout = DockLayout.strip(free.X, free.Y)
		local gap = DockLayout.STRIP_GAP
		stripScale.Scale = 1 / C.currentScale
		strip.Size = UDim2.fromOffset(layout.width * 2 + gap * 2, layout.top + layout.height)
		for i, entry in { news, settings } do
			entry.button.Position = UDim2.fromOffset((i - 1) * (layout.width + gap), layout.top)
			entry.button.Size = UDim2.fromOffset(layout.width, layout.height)
			entry.label.Visible = layout.words
			local key = entry.button:FindFirstChild("KeyHint") :: GuiObject?
			if key then
				key.Visible = layout.words
			end
		end
	end
	topGui:GetPropertyChangedSignal("AbsoluteSize"):Connect(arrangeStrip)
	topRoot:GetPropertyChangedSignal("Size"):Connect(arrangeStrip)
	arrangeStrip()

	-- For a gamepad: up from the column on the right to these two, and down again.
	local highest = (if touch then shop else rebirth).button
	highest.NextSelectionUp = settings.button
	settings.button.NextSelectionDown, news.button.NextSelectionDown = highest, highest
	settings.button.NextSelectionLeft, news.button.NextSelectionRight = news.button, settings.button

	-- Nobody can dance in a race or on a bull, and the minigames have the top to themselves.
	local player = Context.player
	showIdle = function()
		local free = not covered and player:GetAttribute("InMinigame") ~= true
		spots.emotes.frame.Visible, strip.Visible = free, free
	end
	player:GetAttributeChangedSignal("InMinigame"):Connect(showIdle)
	showIdle()

	---------------------------------------------------------------------------
	-- Flying indicator (top right, left of the Admin button)
	---------------------------------------------------------------------------
	local indicator = C.frame({
		Name = "FlyingIndicator",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -120, 0, 12),
		Size = UDim2.fromOffset(0, 38),
		AutomaticSize = Enum.AutomaticSize.X,
		Visible = false,
		Parent = root,
	})
	Theme.woodSign(indicator, 999)
	Theme.padding(indicator, 0, 16, 0, 10)
	Theme.list(indicator, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	local dot = C.frame({
		Name = "Dot",
		Size = UDim2.fromOffset(12, 12),
		BackgroundColor3 = Colors.sky,
		BackgroundTransparency = 0,
		LayoutOrder = 1,
		Parent = indicator,
	})
	Theme.corner(dot, 999)
	local indicatorText = C.label({
		Name = "Text",
		Text = "Flying",
		FontFace = Fonts.western,
		TextSize = 16,
		TextColor3 = Colors.woodText,
		RichText = true,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromOffset(0, 38),
		TextWrapped = false,
		LayoutOrder = 2,
		Parent = indicator,
	})
	flyIndicator = indicator
	flyIndicatorText = indicatorText

	---------------------------------------------------------------------------
	-- State
	---------------------------------------------------------------------------
	local function refresh()
		local s = State.current
		onCoins(s.coins)
		devButton.Visible = s.isStudio
	end
	State.Changed:Connect(refresh)
	refresh()
end

-- Build mode is entered from the Inventory, so the Inventory button shows it.
function Hud.setBuildActive(on: boolean)
	local b = dock.Inventory
	if b then
		b.setActive(on)
	end
	-- On a touch screen the turn and place buttons need that side.
	if rightButtons then
		rightButtons.Visible = not (on and isTouch())
	end
end

export type Around = {
	isFree: () -> boolean, -- nothing else needs the D-pad
	isBusy: () -> boolean, -- a chase or another minigame has the screen
	window: () -> GuiObject?, -- the one that is open
	closeWindow: () -> (),
}

local PAD_BACK = "FV_HudBack"

-- On a gamepad D-pad right goes to Rebirth, on the right. From there the D-pad or the stick goes
-- on to the others, up to News and Settings, and to the dock. A presses one, and B goes back to walking. A window
-- opened that way gets the choice, and B closes it.
function Hud.start(around: Around)
	local function ours(object: Instance?): boolean
		for _, entry in dock do
			if entry.button == object then
				return true
			end
		end
		return false
	end
	local bound = false
	local function onChosen()
		local chosen = GuiService.SelectedObject
		local on = ours(chosen) or (bound and chosen ~= nil and around.window() ~= nil)
		if on == bound then
			return
		end
		bound = on
		if not on then
			ContextActionService:UnbindAction(PAD_BACK)
			return
		end
		ContextActionService:BindActionAtPriority(PAD_BACK, function(_, state: Enum.UserInputState)
			if state == Enum.UserInputState.Begin then
				if around.window() then
					around.closeWindow()
				end
				PadAim.letGo() -- so the stick walks again
			end
			return Enum.ContextActionResult.Sink
		end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.ButtonB)
	end
	GuiService:GetPropertyChangedSignal("SelectedObject"):Connect(onChosen)
	UserInputService.InputBegan:Connect(function(input, processed)
		if input.KeyCode == Enum.KeyCode.DPadRight and not processed and not GuiService.SelectedObject and not GuiService.MenuIsOpen and not around.window() and around.isFree() then
			GuiService.SelectedObject = dock.Rebirth.button
		end
	end)
	for _, entry in dock do
		entry.button.Activated:Connect(function()
			task.defer(function()
				local window = around.window()
				-- Some windows choose a button of their own.
				if window and PadAim.isOn() and ours(GuiService.SelectedObject) then
					pcall(function()
						(GuiService :: any):Select(window)
					end)
				end
			end)
		end)
	end
	local since = 0
	RunService.Heartbeat:Connect(function(dt: number)
		since += dt
		if since < 0.1 then
			return
		end
		since = 0
		local busy = around.isBusy()
		if busy ~= covered then
			covered = busy
			showIdle()
			if busy and ours(GuiService.SelectedObject) then
				PadAim.letGo()
			end
		end
	end)
end

function Hud.setMarketActive(on: boolean)
	local b = dock.Market
	if b then
		b.setActive(on)
	end
end

-- Lit up while the player is trading.
function Hud.setTradeActive(on: boolean)
	local b = dock.Trade
	if b then
		b.setActive(on)
	end
end

local rebirthAlert: { badge: Frame, pulse: Tween }? = nil
function Hud.setRebirthAlert(on: boolean)
	local b = dock.Rebirth
	if not b or on == (rebirthAlert ~= nil) then
		return
	end
	if rebirthAlert then
		rebirthAlert.pulse:Cancel()
		rebirthAlert.badge:Destroy()
		rebirthAlert = nil
		return
	end
	local badge = C.pill("Ready!", Colors.goldBright, Colors.text, {
		Name = "RebirthAlert",
		textSize = 15,
		stroke = Colors.goldDark,
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(0, -8, 0.5, 0),
		ZIndex = 4,
		Parent = b.button,
	})
	local scale = Instance.new("UIScale")
	scale.Parent = badge
	local pulse = TweenService:Create(scale, TweenInfo.new(0.7, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Scale = 1.12 })
	pulse:Play()
	rebirthAlert = { badge = badge, pulse = pulse }
end

local hint: { id: string, rim: Frame, arrow: TextLabel, pulse: Tween, nudge: Tween }? = nil
function Hud.button(id: string): TextButton?
	return dock[id] and dock[id].button
end

function Hud.setHint(id: string?)
	if hint and hint.id ~= id then
		hint.pulse:Cancel()
		hint.rim:Destroy()
		hint.nudge:Cancel()
		hint.arrow:Destroy()
		hint = nil
	end
	local b = if id then dock[id] else nil
	if not id or not b or hint then
		return
	end
	local rim = C.frame({
		Name = "HintRim",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.new(1, 8, 1, 8),
		BackgroundColor3 = Colors.goldBright,
		BackgroundTransparency = 0,
		ZIndex = 0,
		Parent = b.button.Parent,
	})
	Theme.corner(rim, 18)
	local pulse = TweenService:Create(rim, TweenInfo.new(0.6, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Size = UDim2.new(1, 20, 1, 20), BackgroundTransparency = 0.35 })
	pulse:Play()
	-- The same arrow as on the marker in the world, lying on its side.
	local arrow = HintArrow.new(HintArrow.ON_SCREEN, {
		Name = "HintArrow",
		Rotation = 90,
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(1, 8, 0.5, 0),
		ZIndex = 5,
		Parent = b.button.Parent,
	})
	local nudge = TweenService:Create(arrow, TweenInfo.new(0.45, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Position = UDim2.new(1, 36, 0.5, 0) })
	nudge:Play()
	hint = { id = id, rim = rim, arrow = arrow, pulse = pulse, nudge = nudge }
end

function Hud.setFlying(on: boolean, fast: boolean?)
	if flyIndicator and flyIndicatorText then
		flyIndicator.Visible = on
		local keys = if isTouch() then "" else string.format("  <font color=\"%s\">Space up · Ctrl down · V %s · F land</font>", Theme.hex(Colors.woodTextDim), if fast then "slow" else "fast")
		flyIndicatorText.Text = (if fast then "Flying fast" else "Flying") .. keys
	end
end

-- For tests.
function Hud._dock()
	return dock
end

return Hud
