-- The always-on HUD: coins, Speed and Strength levels (LevelBars), plot info chip, the button dock (Inventory / My Farm /
-- Market / My Plot), a "Flying" indicator and Studio dev tools. There is
-- no Build button: picking an item in the Inventory enters build mode (B still
-- toggles it from the keyboard), and the Inventory button lights up while building.
-- The Market button teleports straight to the farmers market.
--   Hud.init({ onInventory, onFarm, onMarket, onHome, onDevCoins })
--   Hud.setBuildActive(on)
--   Hud.setFlying(on, fast?)
--   Hud.setMarketActive(on)
--   Hud.setFarmAlert(on)   marks Upgrade Farm while the player can rebirth
-- Everything sits in a ScreenGui that respects the Roblox top bar
-- (CoreUISafeInsets). The dock is a vertical grid that wraps into a second
-- column when the screen is short, so it never runs into the coin panel.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local LevelBars = require(script.Parent.LevelBars)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Progression = require(Shared.Config.Progression)

local Hud = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

type DockButton = { button: TextButton, api: any, label: TextLabel, halo: Frame?, setActive: (boolean) -> () }

local dock: { [string]: DockButton } = {}
local flyIndicator: Frame? = nil
local flyIndicatorText: TextLabel? = nil

local function isTouch(): boolean
	local ok, touch = pcall(function()
		return UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	end)
	return ok and touch == true
end

Hud.BUTTON_SIZE = 80

-- A square dock button: soft white tile with an icon, a label and a key hint.
local function hudButton(parent: Instance, id: string, icon: string, label: string, key: string?, layoutOrder: number, onClick: () -> ()): DockButton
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
		style = "neutral",
		Size = UDim2.fromScale(1, 1),
		radius = 18,
		ZIndex = 1,
		Parent = holder,
		onClick = onClick,
	})
	-- soft drop shadow under the tile
	Theme.shadow(holder, 18, 0.9, 3)
	C.label({
		Name = "Icon",
		Text = icon,
		FontFace = Fonts.bodyBold,
		TextSize = 32,
		TextColor3 = Colors.text,
		TextXAlignment = Enum.TextXAlignment.Center,
		Position = UDim2.fromOffset(0, 8),
		Size = UDim2.new(1, 0, 0, 38),
		ZIndex = 2,
		Parent = btn,
	})
	local text = C.label({
		Name = "Label",
		Text = label,
		FontFace = Fonts.bodyHeavy,
		TextSize = 15,
		TextColor3 = Theme.ButtonText,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = false,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 0, 1, -6),
		Size = UDim2.new(1, 0, 0, 18),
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
		api.setStyle(if on then "primary" else "neutral")
		halo.Visible = on
	end
	dock[id] = entry
	return entry
end

function Hud.init(handlers: { [string]: any })
	local _, root = C.screen("FV_Hud", 10)
	dock = {}

	---------------------------------------------------------------------------
	-- Coins
	---------------------------------------------------------------------------
	local topLeft = C.frame({
		Name = "TopLeft",
		Position = UDim2.fromOffset(16, 12),
		Size = UDim2.fromOffset(420, 192),
		Parent = root,
	})
	Theme.list(topLeft, Enum.FillDirection.Vertical, 8)

	local _, coinBody = C.panel({
		Name = "Coins",
		Size = UDim2.fromOffset(236, 56),
		radius = 999,
		LayoutOrder = 1,
		shadowStrength = 1,
		shadowOffset = 4,
		Parent = topLeft,
	})
	local coin = C.coin(38, { Position = UDim2.new(0, 9, 0.5, 0), AnchorPoint = Vector2.new(0, 0.5), ZIndex = 2 })
	coin.Parent = coinBody
	local amount = C.label({
		Name = "Amount",
		Text = "0",
		FontFace = Fonts.numberHeavy,
		TextSize = 26,
		TextColor3 = Colors.text,
		Position = UDim2.fromOffset(56, 0),
		Size = UDim2.new(1, -68, 1, 0),
		TextWrapped = false,
		TextScaled = false,
		ZIndex = 2,
		Parent = coinBody,
	})
	local amountScale = Instance.new("UIScale")
	amountScale.Parent = amount

	-- floating "+1,500" / "-300" text, on its own little pill so it reads over the world
	local deltaPill = C.frame({
		Name = "DeltaPill",
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(1, 10, 0.5, 0),
		Size = UDim2.fromOffset(0, 28),
		AutomaticSize = Enum.AutomaticSize.X,
		BackgroundColor3 = Colors.white,
		BackgroundTransparency = 1,
		ZIndex = 3,
		Parent = coinBody,
	})
	Theme.corner(deltaPill, 999)
	Theme.padding(deltaPill, 0, 10, 0, 10)
	local deltaLabel = C.label({
		Name = "Delta",
		Text = "",
		FontFace = Fonts.numberHeavy,
		TextSize = 18,
		TextColor3 = Colors.leafDeep,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		TextTransparency = 1,
		TextWrapped = false,
		ZIndex = 3,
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
		amountScale.Scale = 1.12
		Theme.tween(amountScale, 0.35, { Scale = 1 }, Enum.EasingStyle.Back)
		deltaLabel.Text = (if delta > 0 then "+" else "-") .. Util.commas(math.abs(delta))
		deltaLabel.TextColor3 = if delta > 0 then Colors.leafDeep else Colors.coralDeep
		deltaLabel.TextTransparency = 0
		deltaPill.BackgroundTransparency = 0.08
		deltaPill.Position = UDim2.new(1, 10, 0.5, 0)
		Theme.tween(deltaLabel, 1.2, { TextTransparency = 1 }, Enum.EasingStyle.Quad)
		Theme.tween(deltaPill, 1.2, { BackgroundTransparency = 1, Position = UDim2.new(1, 10, 0.5, -24) }, Enum.EasingStyle.Quad)
	end

	LevelBars.mount(topLeft, 2)

	---------------------------------------------------------------------------
	-- Plot chip
	---------------------------------------------------------------------------
	local chip = C.frame({
		Name = "PlotChip",
		Size = UDim2.fromOffset(0, 32),
		AutomaticSize = Enum.AutomaticSize.X,
		BackgroundTransparency = 0.08,
		BackgroundColor3 = Colors.panel,
		LayoutOrder = 3,
		Parent = topLeft,
	})
	Theme.corner(chip, 999)
	Theme.stroke(chip, Colors.line, 1, 0)
	Theme.padding(chip, 0, 14, 0, 12)
	local chipText = C.label({
		Name = "Text",
		Text = "Finding your plot...",
		FontFace = Fonts.bodyBold,
		TextSize = 15,
		TextColor3 = Colors.text,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		TextWrapped = false,
		RichText = true,
		Parent = chip,
	})

	---------------------------------------------------------------------------
	-- Dev button (Studio only)
	---------------------------------------------------------------------------
	local devButton, devApi = C.button({
		Name = "DevCoins",
		text = "Dev: +100k coins",
		style = "secondary",
		Size = UDim2.fromOffset(170, 32),
		textSize = 14,
		LayoutOrder = 4,
		Parent = topLeft,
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
	-- Dock (left side, under the coin panel; wraps into two columns)
	---------------------------------------------------------------------------
	local size = if isTouch() then 84 else Hud.BUTTON_SIZE
	local stack = C.frame({
		Name = "Buttons",
		Position = UDim2.fromOffset(16, 216),
		Size = UDim2.new(0, size * 2 + 14, 1, -228),
		Parent = root,
	})
	local grid = Instance.new("UIGridLayout")
	grid.CellSize = UDim2.fromOffset(size, size)
	grid.CellPadding = UDim2.fromOffset(14, 12)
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
	hudButton(stack, "Inventory", "🎒", "Inventory", "I", 1, call("onInventory"))
	hudButton(stack, "Farm", "🌾", "My Farm", "U", 2, call("onFarm"))
	hudButton(stack, "Market", "🧺", "Market", "K", 3, call("onMarket"))
	hudButton(stack, "Home", "🏡", "My Plot", "H", 4, call("onHome"))

	---------------------------------------------------------------------------
	-- Flying indicator (top right, left of the Admin button)
	---------------------------------------------------------------------------
	local indicator = C.frame({
		Name = "FlyingIndicator",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -120, 0, 12),
		Size = UDim2.fromOffset(0, 38),
		AutomaticSize = Enum.AutomaticSize.X,
		BackgroundColor3 = Colors.panel,
		BackgroundTransparency = 0.06,
		Visible = false,
		Parent = root,
	})
	Theme.corner(indicator, 999)
	Theme.stroke(indicator, Colors.sky, 2, 0.1)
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
		FontFace = Fonts.bodyHeavy,
		TextSize = 16,
		TextColor3 = Colors.text,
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
		if not State.received then
			chipText.Text = "Connecting..."
		elseif s.plotId then
			local barn = Progression.BARN_TIERS[s.barnTier]
			local landSize = State.landSize()
			chipText.Text = string.format(
				"<font color=\"%s\"><b>Plot %d</b></font>  ·  Land %dx%d  ·  %s <font color=\"%s\">(T%d)</font>",
				Theme.hex(Colors.leafDeep),
				s.plotId,
				landSize,
				landSize,
				barn.name,
				Theme.hex(Colors.textFaint),
				barn.tier
			)
		else
			chipText.Text = "No free plot right now - you can still explore!"
		end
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
end

function Hud.setMarketActive(on: boolean)
	local b = dock.Market
	if b then
		b.setActive(on)
	end
end

local farmAlert: { badge: Frame, pulse: Tween }? = nil
function Hud.setFarmAlert(on: boolean)
	local b = dock.Farm
	if not b or on == (farmAlert ~= nil) then
		return
	end
	if farmAlert then
		farmAlert.pulse:Cancel()
		farmAlert.badge:Destroy()
		farmAlert = nil
		return
	end
	local badge = C.pill("Rebirth!", Colors.goldBright, Colors.text, {
		Name = "FarmAlert",
		textSize = 15,
		stroke = Colors.goldDark,
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(1, 8, 0.5, 0),
		ZIndex = 4,
		Parent = b.button,
	})
	local scale = Instance.new("UIScale")
	scale.Parent = badge
	local pulse = TweenService:Create(scale, TweenInfo.new(0.7, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Scale = 1.12 })
	pulse:Play()
	farmAlert = { badge = badge, pulse = pulse }
end

function Hud.setFlying(on: boolean, fast: boolean?)
	if flyIndicator and flyIndicatorText then
		flyIndicator.Visible = on
		local keys = if isTouch() then "" else string.format("  <font color=\"%s\">Space up · Ctrl down · V %s · F land</font>", Theme.hex(Colors.textFaint), if fast then "slow" else "fast")
		flyIndicatorText.Text = (if fast then "Flying fast" else "Flying") .. keys
	end
end

-- For tests.
function Hud._dock()
	return dock
end

return Hud
