-- Upgrades in the market's shops: the whole of Dusty's stall (lassos, boots), and the page
-- with buckets and wells at Marina's. Land and barn have a page at Dusty's too when they
-- are sold (Progression.BY_REBIRTH is false). Rebirth has its own menu (RebirthMenu.luau).
--   UpgradeUI.open(shop)                ShopWindow opens it at Dusty's stall
--   UpgradeUI.lines(win, parent, shop)  fills `parent` with what a shop sells (Upgrades.soldAt)
--
-- What is sold, and for how much, is in Shared/Config/Upgrades.luau; land and
-- barn tiers are in Progression.luau.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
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
		style = "paper",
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
	C.label({ Name = "Blurb", Text = line.blurb, TextSize = 16, TextColor3 = Colors.woodTextDim, Size = UDim2.new(1, 0, 0, 40), TextYAlignment = Enum.TextYAlignment.Top, LayoutOrder = 2, Parent = body })

	local area = C.frame({ Name = "Preview", Size = UDim2.new(1, 0, 1, -262), ClipsDescendants = true, LayoutOrder = 3, Parent = body })
	C.shelf(area, line.color)
	local caption = C.woodPill("NEXT", { Position = UDim2.fromOffset(6, 6), ZIndex = 3, textSize = 14, Parent = area })
	local captionText = caption:FindFirstChild("Text") :: TextLabel

	local setPips = C.pips(body, #line.tiers, 4)
	local function tierText(name: string, layoutOrder: number): (TextLabel, TextLabel)
		local holder = C.frame({ Name = name, Size = UDim2.new(1, 0, 0, 42), LayoutOrder = layoutOrder, Parent = body })
		local title = C.label({ Name = "Name", FontFace = Fonts.western, TextSize = 17, TextColor3 = Colors.woodText, Size = UDim2.new(1, 0, 0, 22), TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Parent = holder })
		local effect = C.label({ Name = "Effect", FontFace = Fonts.bodyBold, TextSize = 16, TextColor3 = Colors.woodTextDim, Position = UDim2.fromOffset(0, 22), Size = UDim2.new(1, 0, 0, 20), TextWrapped = false, Parent = holder })
		return title, effect
	end
	local nowName, nowEffect = tierText("Now", 5)
	local nextName, nextEffect = tierText("Next", 6)
	nextEffect.TextColor3 = Colors.woodGood

	local bottom = C.frame({ Name = "Bottom", Size = UDim2.new(1, 0, 0, 48), LayoutOrder = 7, Parent = body })
	local _, price = C.price(0, { textSize = 22, compactFrom = 1e7, color = Colors.woodText, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromScale(0, 0.5), Parent = bottom })

	local buying = false
	local shownTier = 0
	local preview: ViewportFrame? = nil
	local refresh: () -> ()
	local buyButton, buy = C.button({
		Name = "Buy",
		style = "woodOn",
		textSize = 18,
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.fromScale(1, 0.5),
		Size = UDim2.new(1, -148, 0, 46), -- leaves room for a price in the millions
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
				local effect = Upgrades.xpStep(line, tier) or Upgrades.describe(line, tier)
				Notifications.show(string.format("%s bought! %s.", line.tiers[tier].name, effect), "success")
			end
			if not win.closed then
				refresh()
			end
		end,
	})

	local limit = Instance.new("UISizeConstraint")
	limit.MaxSize = Vector2.new(190, 46)
	limit.Parent = buyButton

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
			local flat = line.id == "lasso" -- from the side its loop can't be seen
			preview = Viewport.create(area, function()
				return Gear.build(line.id, show)
			end, { group = win.group, ZIndex = 2, yaw = if flat then 180 else 205, pitch = if flat then 12 else 24, speed = 24, sway = if flat then 35 else nil })
		end
	end
	refresh()
	win.maid:give(State.Changed:Connect(refresh))
end

function UpgradeUI.lines(win: any, parent: Instance, shopId: string)
	local lines = Upgrades.soldAt(shopId)
	for i, line in lines do
		lineCard(win, parent, line, i, #lines)
	end
end

---------------------------------------------------------------------------
-- The stall
---------------------------------------------------------------------------
local PAGES = {
	{ name = "Training Gear", build = function(win: any, page: Frame)
		UpgradeUI.lines(win, page, "training")
	end },
}
if not Progression.BY_REBIRTH then
	table.insert(PAGES, { name = "Land & Barn", build = LandBarn.mount })
end

function UpgradeUI.open(shop: any)
	Window.open({
		title = shop.title,
		subtitle = shop.tagline,
		accent = shop.accent,
		stall = { awning = shop.awning, figure = shop.figure },
		width = 1040,
		height = 720,
		build = function(win)
			if #PAGES == 1 then
				PAGES[1].build(win, win.content)
				return
			end
			local names, frames = {}, {}
			for i, page in PAGES do
				names[i] = page.name
				local frame = C.frame({ Name = page.name, Position = UDim2.fromOffset(0, 50), Size = UDim2.new(1, 0, 1, -50), Visible = false, Parent = win.content })
				page.build(win, frame)
				frames[page.name] = frame
			end
			C.tabs(win.content, names, function(selected)
				for name, frame in frames do
					frame.Visible = name == selected
				end
			end, { width = 170, wood = true }).select(names[1])
		end,
	})
end

return UpgradeUI
