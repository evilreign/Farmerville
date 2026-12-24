-- The Upgrade Farm window (the side button or U) and Dusty's Training Gear.
--   UpgradeUI.openFarm(tab?)    tabs: Rebirth, Land & barn, Farm gear
--   UpgradeUI.toggleFarm()
--   UpgradeUI.openTraining(shop)  lassos and boots (ShopWindow opens it at the stall)
--
-- What is sold, and for how much, is in Shared/Config/Upgrades.luau; land and
-- barn tiers are in Progression.luau.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Levels = require(Shared.Config.Levels)
local Progression = require(Shared.Config.Progression)
local Upgrades = require(Shared.Config.Upgrades)
local Gear = require(Shared.Models.Gear)

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local Viewport = require(script.Parent.Viewport)
local Notifications = require(script.Parent.Notifications)
local LandBarn = require(script.Parent.LandBarn)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local UpgradeUI = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local GAP = 14

-- One of `count` equal cards side by side.
local function card(parent: Instance, name: string, order: number, count: number): Frame
	local _, body = C.panel({
		Name = name,
		Position = UDim2.new((order - 1) / count, math.floor((order - 1) * GAP / count), 0, 4),
		Size = UDim2.new(1 / count, -math.ceil(GAP * (count - 1) / count), 1, -12),
		style = "card",
		shadowStrength = 0.7,
		Parent = parent,
	})
	Theme.padding(body, 14, 16, 14, 16)
	return body
end

local function stack(body: Frame, gap: number)
	Theme.list(body, Enum.FillDirection.Vertical, gap)
end

---------------------------------------------------------------------------
-- A line of upgrades: the next tier turning in the middle, now and next, price
---------------------------------------------------------------------------
local function lineCard(win: any, parent: Instance, line: Upgrades.Line, order: number, count: number)
	local body = card(parent, line.id, order, count)
	stack(body, 6)
	C.sectionTitle(body, line.title, 1)
	C.label({ Name = "Blurb", Text = line.blurb, TextSize = 16, TextColor3 = Colors.textDim, Size = UDim2.new(1, 0, 0, 40), TextYAlignment = Enum.TextYAlignment.Top, LayoutOrder = 2, Parent = body })

	local area = C.frame({ Name = "Preview", Size = UDim2.new(1, 0, 1, -262), ClipsDescendants = true, LayoutOrder = 3, Parent = body })
	Theme.corner(area, 10)
	Viewport.backdrop(area, line.color)
	Theme.stroke(area, Colors.line, 1.5, 0)
	local caption = C.pill("NEXT", Colors.white, Colors.text, { Position = UDim2.fromOffset(6, 6), ZIndex = 3, textSize = 14, transparency = 0.05, stroke = Colors.line, Parent = area })
	local captionText = caption:FindFirstChild("Text") :: TextLabel

	local setPips = C.pips(body, #line.tiers, 4)
	local function tierText(name: string, layoutOrder: number): (TextLabel, TextLabel)
		local holder = C.frame({ Name = name, Size = UDim2.new(1, 0, 0, 42), LayoutOrder = layoutOrder, Parent = body })
		local title = C.label({ Name = "Name", FontFace = Fonts.heading, TextSize = 17, Size = UDim2.new(1, 0, 0, 22), TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Parent = holder })
		local effect = C.label({ Name = "Effect", FontFace = Fonts.bodyBold, TextSize = 16, TextColor3 = Colors.textDim, Position = UDim2.fromOffset(0, 22), Size = UDim2.new(1, 0, 0, 20), TextWrapped = false, Parent = holder })
		return title, effect
	end
	local nowName, nowEffect = tierText("Now", 5)
	local nextName, nextEffect = tierText("Next", 6)
	nextEffect.TextColor3 = Colors.leafDeep

	local bottom = C.frame({ Name = "Bottom", Size = UDim2.new(1, 0, 0, 48), LayoutOrder = 7, Parent = body })
	local _, price = C.price(0, { textSize = 22, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromScale(0, 0.5), Parent = bottom })

	local buying = false
	local shownTier = 0
	local preview: ViewportFrame? = nil
	local refresh: () -> ()
	local _, buy = C.button({
		Name = "Buy",
		style = "primary",
		textSize = 18,
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.fromScale(1, 0.5),
		Size = UDim2.fromOffset(190, 46),
		Parent = bottom,
		onClick = function()
			local tier = State.current.upgrades[line.id] + 1
			if buying or not line.tiers[tier] then
				return
			end
			buying = true
			refresh()
			local result = Net.call("BuyUpgrade", { id = line.id, tier = tier })
			buying = false
			if result.ok then
				Notifications.show(string.format("%s bought! %s.", line.tiers[tier].name, Upgrades.describe(line, tier)), "success")
			end
			if not win.closed then
				refresh()
			end
		end,
	})

	function refresh()
		local tier = State.current.upgrades[line.id]
		local nextTier = line.tiers[tier + 1]
		setPips(tier)
		nowName.Text = "Now: " .. line.tiers[tier].name
		nowEffect.Text = Upgrades.describe(line, tier)
		price.frame.Visible = nextTier ~= nil
		if nextTier then
			local afford = State.current.coins >= nextTier.cost
			nextName.Text = "Next: " .. nextTier.name
			nextEffect.Text = Upgrades.describe(line, tier + 1)
			price.set(nextTier.cost, afford)
			buy.setText(if buying then "Buying..." elseif afford then "Buy" else "Not enough coins")
			buy.setEnabled(afford and not buying)
		else
			nextName.Text = "You have the best one!"
			nextEffect.Text = ""
			buy.setText("Max tier")
			buy.setEnabled(false)
		end
		captionText.Text = if nextTier then "NEXT" else "YOURS"
		local show = math.min(tier + 1, #line.tiers)
		if show ~= shownTier then
			shownTier = show
			if preview then
				preview:Destroy()
			end
			preview = Viewport.create(area, function()
				return Gear.build(line.id, show)
			end, { group = win.group, ZIndex = 2, yaw = 205, pitch = 24, speed = 24 })
		end
	end
	refresh()
	win.maid:give(State.Changed:Connect(refresh))
end

local function linesView(win: any, parent: Instance, shopId: string)
	local lines = {}
	for _, line in Upgrades.LINES do
		if line.shop == shopId then
			table.insert(lines, line)
		end
	end
	for i, line in lines do
		lineCard(win, parent, line, i, #lines)
	end
end

---------------------------------------------------------------------------
-- Rebirth
---------------------------------------------------------------------------
local function times(n: number): string
	return Util.trimNumber(n, 2) .. "x"
end

-- { title, colour, lines } for what a rebirth does to this player right now.
local function rebirthLists(s: State.PlayerState): { { title: string, color: Color3, lines: { string } } }
	local now, after = Levels.rebirthPreview(s.rebirth.count), Levels.rebirthPreview(s.rebirth.count + 1)
	local start = Util.commas(Progression.STARTING_COINS)
	local land = Progression.LAND_TIERS[s.landTier]
	local gear = {}
	for _, line in Upgrades.LINES do
		table.insert(gear, line.tiers[s.upgrades[line.id]].name)
	end
	return {
		{
			title = "You lose",
			color = Colors.coralDeep,
			lines = {
				string.format("Coins: %s become %s", Util.commas(s.coins), start),
				string.format("Speed: %d becomes 1 (level %d to 1)", s.levels.speed.stat, s.levels.speed.level),
				string.format("Strength: %d becomes 1 (level %d to 1)", s.levels.strength.stat, s.levels.strength.level),
				"Running speed, until you train it back up",
			},
		},
		{
			title = "You keep",
			color = Colors.skyDeep,
			lines = {
				string.format("Your %d x %d land and %s", land.size, land.size, Progression.BARN_TIERS[s.barnTier].name),
				"Everything built on your farm and in your bag",
				string.format("Every animal you own (%d)", #s.animals),
				"Zone tickets",
				table.concat(gear, ", "),
			},
		},
		{
			title = "You gain, for good",
			color = Colors.leafDeep,
			lines = {
				string.format("Training XP: %s becomes %s", times(now.trainingMultiplier), times(after.trainingMultiplier)),
				string.format("Coins earned: %s becomes %s", times(now.coinMultiplier), times(after.coinMultiplier)),
				string.format("Level limit: %d becomes %d", now.limit, after.limit),
				string.format("Highest Speed and Strength: %d becomes %d", now.statLimit, after.statLimit),
			},
		},
	}
end

local function rebirthView(win: any, parent: Instance)
	local cards = C.frame({ Name = "Cards", Size = UDim2.new(1, 0, 1, -112), Parent = parent })
	local texts: { { title: TextLabel, list: TextLabel } } = {}
	for i = 1, 3 do
		local body = card(cards, "List" .. i, i, 3)
		stack(body, 10)
		texts[i] = {
			title = C.label({ Name = "Title", FontFace = Fonts.headingHeavy, TextSize = 22, Size = UDim2.new(1, 0, 0, 28), LayoutOrder = 1, Parent = body }),
			list = C.label({ Name = "List", FontFace = Fonts.bodyBold, TextSize = 18, LineHeight = 1.15, Size = UDim2.new(1, 0, 1, -38), TextYAlignment = Enum.TextYAlignment.Top, LayoutOrder = 2, Parent = body }),
		}
	end
	local status = C.label({ Name = "Status", FontFace = Fonts.bodyBold, TextSize = 18, TextXAlignment = Enum.TextXAlignment.Center, Position = UDim2.new(0, 0, 1, -106), Size = UDim2.new(1, 0, 0, 44), Parent = parent })

	local confirming, sending = false, false
	local refresh: () -> ()
	local row = C.frame({ Name = "Buttons", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 54), Parent = parent })
	Theme.list(row, Enum.FillDirection.Horizontal, 14, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	local cancelButton = C.button({
		Name = "Cancel",
		text = "Not yet",
		style = "neutral",
		textSize = 20,
		Size = UDim2.fromOffset(190, 50),
		LayoutOrder = 1,
		Parent = row,
		onClick = function()
			confirming = false
			refresh()
		end,
	})
	local _, go = C.button({
		Name = "Rebirth",
		style = "gold",
		textSize = 20,
		Size = UDim2.fromOffset(260, 50),
		LayoutOrder = 2,
		Parent = row,
		onClick = function()
			if sending or not State.current.rebirth.ready then
				return
			end
			if not confirming then
				confirming = true
				refresh()
				return
			end
			sending = true
			refresh()
			local result = Net.call("Rebirth", { confirmed = true })
			sending, confirming = false, false
			if win.closed then
				return
			end
			if result.ok then
				win.close() -- LevelUp.luau plays the celebration
			else
				refresh()
			end
		end,
	})

	function refresh()
		local s = State.current
		for i, list in rebirthLists(s) do
			texts[i].title.Text = list.title
			texts[i].title.TextColor3 = list.color
			texts[i].list.Text = "• " .. table.concat(list.lines, "\n• ")
		end
		if not s.rebirth.ready then
			confirming = false
		end
		status.TextColor3 = if confirming then Colors.coralDeep else Colors.text
		status.Text = if confirming
			then "This can't be undone. Are you sure?"
			elseif not s.rebirth.ready then s.rebirth.reason or "You can't rebirth yet."
			elseif s.coins > Progression.STARTING_COINS then "You're ready! Spend your coins first: whatever you buy, you keep."
			else "You're ready to start again, stronger."
		cancelButton.Visible = confirming and not sending
		go.setText(if sending then "Starting over..." elseif confirming then "Yes, rebirth" else "Rebirth")
		go.setStyle(if confirming then "danger" else "gold")
		go.setEnabled(s.rebirth.ready and not sending)
	end
	refresh()
	win.maid:give(State.Changed:Connect(refresh))
end

---------------------------------------------------------------------------
-- Windows
---------------------------------------------------------------------------
local FARM_TITLE = "Upgrade Farm"

local PAGES = {
	{ name = "Rebirth", build = rebirthView },
	{ name = "Land & barn", build = LandBarn.mount },
	{ name = "Farm gear", build = function(win: any, page: Frame)
		linesView(win, page, "farm")
	end },
}

function UpgradeUI.openFarm(tab: string?)
	local plotId = State.current.plotId
	Window.open({
		title = FARM_TITLE,
		subtitle = if plotId then string.format("Plot %d · rebirth, a bigger farm and better gear.", plotId) else "Rebirth, a bigger farm and better gear.",
		accent = Colors.leaf,
		width = 1040,
		height = 720,
		build = function(win)
			local names, frames = {}, {}
			for i, page in PAGES do
				names[i] = page.name
				local frame = C.frame({ Name = page.name, Position = UDim2.fromOffset(0, 48), Size = UDim2.new(1, 0, 1, -48), Visible = false, Parent = win.content })
				page.build(win, frame)
				frames[page.name] = frame
			end
			local coins, coinsApi = C.price(State.current.coins, { textSize = 20, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -4, 0, 6), Parent = win.content })
			coins.Name = "Coins"
			win.maid:give(State.Changed:Connect(function()
				coinsApi.set(State.current.coins)
			end))
			C.tabs(win.content, names, function(selected)
				for name, frame in frames do
					frame.Visible = name == selected
				end
			end, { width = 170 }).select(tab or names[1])
		end,
	})
end

function UpgradeUI.toggleFarm()
	local win = Window.current
	if win and win.title and win.title.Text == FARM_TITLE then
		Window.close()
	else
		UpgradeUI.openFarm()
	end
end

function UpgradeUI.openTraining(shop: any)
	Window.open({
		title = shop.title,
		subtitle = shop.tagline,
		accent = shop.accent,
		width = 860,
		height = 640,
		build = function(win)
			linesView(win, win.content, "training")
		end,
	})
end

return UpgradeUI
