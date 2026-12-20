-- The always-on HUD: coins, plot info chip, Build / Bag / Home buttons, dev tools.
--   Hud.init({ onBuild, onInventory, onHome, onDevCoins })
--   Hud.setBuildActive(on)
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Progression = require(Shared.Config.Progression)

local Hud = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local buildButtonApi: any = nil
local buildHalo: Frame? = nil

local function isTouch(): boolean
	local ok, touch = pcall(function()
		return UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	end)
	return ok and touch == true
end

-- A big square HUD button with an icon, a label and an optional key hint.
local function hudButton(parent: Instance, icon: string, label: string, key: string?, layoutOrder: number, onClick: () -> ())
	local size = if isTouch() then 92 else 82
	local holder = C.frame({
		Name = label .. "Holder",
		Size = UDim2.fromOffset(size, size),
		LayoutOrder = layoutOrder,
		Parent = parent,
	})
	local btn, api = C.button({
		Name = label,
		text = "",
		style = "wood",
		Size = UDim2.fromScale(1, 1),
		radius = 16,
		ZIndex = 1,
		Parent = holder,
		onClick = onClick,
	})
	C.label({
		Name = "Icon",
		Text = icon,
		FontFace = Fonts.bodyBold,
		TextSize = 34,
		TextColor3 = Colors.white,
		TextXAlignment = Enum.TextXAlignment.Center,
		Position = UDim2.fromOffset(0, 8),
		Size = UDim2.new(1, 0, 0, 40),
		ZIndex = 2,
		Parent = btn,
	})
	C.label({
		Name = "Label",
		Text = label,
		FontFace = Fonts.bodyHeavy,
		TextSize = 15,
		TextColor3 = Colors.text,
		TextStrokeTransparency = 0.6,
		TextXAlignment = Enum.TextXAlignment.Center,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 0, 1, -6),
		Size = UDim2.new(1, 0, 0, 18),
		ZIndex = 2,
		Parent = btn,
	})
	if key and not isTouch() then
		local hint = C.pill(key, Colors.woodDeep, Colors.goldBright, {
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.new(1, 4, 0, -4),
			textSize = 12,
			stroke = Colors.gold,
			ZIndex = 3,
			Parent = btn,
		})
		hint.Name = "KeyHint"
	end
	return btn, api
end

function Hud.init(handlers: { [string]: any })
	local _, root = C.screen("FV_Hud", 10)

	---------------------------------------------------------------------------
	-- Coins
	---------------------------------------------------------------------------
	local topLeft = C.frame({
		Name = "TopLeft",
		Position = UDim2.fromOffset(16, 12),
		Size = UDim2.fromOffset(340, 200),
		Parent = root,
	})
	Theme.list(topLeft, Enum.FillDirection.Vertical, 8)

	local coinHolder, coinBody = C.panel({
		Name = "Coins",
		Size = UDim2.fromOffset(240, 58),
		radius = 999,
		LayoutOrder = 1,
		shadowStrength = 1.2,
		shadowOffset = 4,
		Parent = topLeft,
	})
	local _ = coinHolder
	local coin = C.coin(40, { Position = UDim2.new(0, 9, 0.5, 0), AnchorPoint = Vector2.new(0, 0.5), ZIndex = 2 })
	coin.Parent = coinBody
	local amount = C.label({
		Name = "Amount",
		Text = "0",
		FontFace = Fonts.numberHeavy,
		TextSize = 28,
		TextColor3 = Colors.goldBright,
		TextStrokeColor3 = Color3.fromRGB(40, 24, 10),
		TextStrokeTransparency = 0.4,
		Position = UDim2.fromOffset(58, 0),
		Size = UDim2.new(1, -70, 1, 0),
		TextWrapped = false,
		TextScaled = false,
		ZIndex = 2,
		Parent = coinBody,
	})
	local amountScale = Instance.new("UIScale")
	amountScale.Parent = amount

	-- floating "+1,500" / "-300" text
	local deltaLabel = C.label({
		Name = "Delta",
		Text = "",
		FontFace = Fonts.numberHeavy,
		TextSize = 20,
		TextColor3 = Colors.green,
		TextStrokeTransparency = 0.3,
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(1, 10, 0.5, 0),
		Size = UDim2.fromOffset(160, 26),
		TextTransparency = 1,
		TextStrokeColor3 = Color3.fromRGB(20, 14, 8),
		TextWrapped = false,
		ZIndex = 3,
		Parent = coinBody,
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
		deltaLabel.TextColor3 = if delta > 0 then Color3.fromRGB(150, 230, 110) else Color3.fromRGB(255, 130, 110)
		deltaLabel.TextTransparency = 0
		deltaLabel.Position = UDim2.new(1, 10, 0.5, 0)
		Theme.tween(deltaLabel, 1.2, { TextTransparency = 1, Position = UDim2.new(1, 10, 0.5, -26) }, Enum.EasingStyle.Quad)
	end

	---------------------------------------------------------------------------
	-- Plot chip
	---------------------------------------------------------------------------
	local chip = C.frame({
		Name = "PlotChip",
		Size = UDim2.fromOffset(0, 32),
		AutomaticSize = Enum.AutomaticSize.X,
		BackgroundTransparency = 0.25,
		BackgroundColor3 = Colors.woodDeep,
		LayoutOrder = 2,
		Parent = topLeft,
	})
	Theme.corner(chip, 999)
	Theme.stroke(chip, Colors.brassStroke, 1.5, 0.35)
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
		style = "blue",
		Size = UDim2.fromOffset(170, 32),
		textSize = 14,
		LayoutOrder = 3,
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
	-- Main buttons (left middle, clear of the jump button on phones)
	---------------------------------------------------------------------------
	local stack = C.frame({
		Name = "Buttons",
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, 16, 0.46, 0),
		Size = UDim2.fromOffset(100, 320),
		Parent = root,
	})
	Theme.list(stack, Enum.FillDirection.Vertical, 12, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	local buildBtn, bApi = hudButton(stack, "🔨", "Build", "B", 1, function()
		if handlers.onBuild then
			handlers.onBuild()
		end
	end)
	buildButtonApi = bApi
	-- a soft gold halo behind the Build button while build mode is on
	local halo = C.glow(buildBtn.Parent :: Instance, Colors.goldBright, { Size = UDim2.fromScale(1.6, 1.6), ZIndex = 0, Visible = false })
	halo.Name = "ActiveHalo"
	buildHalo = halo
	hudButton(stack, "🎒", "Bag", "I", 2, function()
		if handlers.onInventory then
			handlers.onInventory()
		end
	end)
	hudButton(stack, "🏡", "My Plot", "H", 3, function()
		if handlers.onHome then
			handlers.onHome()
		end
	end)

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
			local size = State.landSize()
			chipText.Text = string.format(
				"<font color=\"#FCDA80\">Plot %d</font>  |  Land %dx%d  |  %s <font color=\"#CEBCA0\">(T%d)</font>",
				s.plotId,
				size,
				size,
				barn.name,
				barn.tier
			)
		else
			chipText.Text = "No free plot right now - you can still explore!"
		end
	end
	State.Changed:Connect(refresh)
	refresh()
end

function Hud.setBuildActive(on: boolean)
	if buildButtonApi then
		buildButtonApi.setStyle(if on then "primary" else "wood")
	end
	if buildHalo then
		buildHalo.Visible = on
	end
end

return Hud
