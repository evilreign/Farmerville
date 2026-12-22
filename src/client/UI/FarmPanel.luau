-- Your land and barn: what you have and the next tier.
-- "My Farm" (the HUD button or the U key) only shows them. They are bought from
-- Juniper at the upgrade shop, whose window (UpgradeUI.luau) mounts the same view.
--   FarmPanel.TITLE
--   FarmPanel.open() / FarmPanel.toggle() / FarmPanel.isOpen()
--   FarmPanel.mount(win, parent, canBuy)   fills `parent`; canBuy adds the buy buttons
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local Viewport = require(script.Parent.Viewport)
local Notifications = require(script.Parent.Notifications)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Progression = require(Shared.Config.Progression)
local Upgrades = require(Shared.Config.Upgrades)
local BarnPen = require(Shared.BarnPen)
local Models = require(Shared.Models)

local FarmPanel = {}
FarmPanel.TITLE = "My Farm"
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local function column(parent: Instance, name: string, position: UDim2, size: UDim2): Frame
	local _, body = C.panel({
		Name = name,
		Position = position,
		Size = size,
		style = "card",
		shadowStrength = 0.8,
		Parent = parent,
	})
	Theme.padding(body, 16, 18, 16, 18)
	Theme.list(body, Enum.FillDirection.Vertical, 6)
	return body
end

function FarmPanel.isOpen(): boolean
	return Window.current ~= nil and Window.current.title ~= nil and Window.current.title.Text == FarmPanel.TITLE
end

-- Shown instead of the upgrade columns while the player has no plot.
local function noPlotCard(win, parent: Instance)
	local _, card = C.panel({
		Name = "NoPlot",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.new(1, -40, 1, -30),
		style = "card",
		Parent = parent,
	})
	Theme.padding(card, 24)
	Theme.list(card, Enum.FillDirection.Vertical, 14, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	C.label({
		Name = "Icon",
		Text = "🏡",
		TextSize = 54,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 64),
		LayoutOrder = 1,
		Parent = card,
	})
	C.label({
		Name = "Headline",
		Text = if State.received then "All six farms are taken right now" else "Loading your farm...",
		FontFace = Fonts.heading,
		TextSize = 24,
		TextColor3 = Colors.text,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = 2,
		Parent = card,
	})
	C.label({
		Name = "Body",
		Text = if State.received
			then "As soon as a plot frees up it will be yours. Until then, enjoy the farmers market and explore the valley!"
			else "Hang on a moment while we fetch your land and barn.",
		FontFace = Fonts.body,
		TextSize = 17,
		TextColor3 = Colors.textDim,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = 3,
		Parent = card,
	})
	C.button({ text = "Okay!", style = "primary", Size = UDim2.fromOffset(160, 44), LayoutOrder = 4, Parent = card, onClick = win.close })
end

local function farmView(win, parent: Instance, canBuy: boolean)
	local scroll = C.scroll({ Name = "Scroll", Size = UDim2.fromScale(1, 1), Parent = parent })
	local inner = C.frame({ Name = "Inner", Size = UDim2.new(1, -12, 0, 520), Parent = scroll })

	---------------------------------------------------------------
	-- Land column
	---------------------------------------------------------------
	local land = column(inner, "Land", UDim2.new(0, 0, 0, 6), UDim2.new(0.42, -8, 1, -12))
	C.sectionTitle(land, "Your Land", 1)
	local setLandPips = C.pips(land, #Progression.LAND_TIERS, 2)

	-- a little map: the full 256 claim, the current land, and the next expansion
	local mapHolder = C.frame({ Name = "MapHolder", Size = UDim2.new(1, 0, 0, 200), LayoutOrder = 3, Parent = land })
	local map = C.frame({
		Name = "Map",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(190, 190),
		BackgroundTransparency = 0,
		BackgroundColor3 = Color3.new(1, 1, 1),
		Parent = mapHolder,
	})
	Theme.corner(map, 10)
	Theme.stroke(map, Colors.lineStrong, 1.5, 0)
	Theme.gradient(map, Color3.fromRGB(226, 236, 216), Color3.fromRGB(204, 218, 194), 45)
	local nextSquare = C.frame({
		Name = "Next",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		BackgroundTransparency = 0.55,
		BackgroundColor3 = Colors.leaf,
		Parent = map,
	})
	Theme.corner(nextSquare, 6)
	local nextStroke = Theme.stroke(nextSquare, Colors.leafDark, 2, 0.2)
	local currentSquare = C.frame({
		Name = "Current",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		BackgroundTransparency = 0,
		BackgroundColor3 = Color3.new(1, 1, 1),
		Parent = map,
	})
	Theme.corner(currentSquare, 6)
	Theme.gradient(currentSquare, Color3.fromRGB(150, 205, 110), Color3.fromRGB(98, 170, 82), 45)
	Theme.stroke(currentSquare, Colors.leafDark, 1.5, 0)
	local barnDot = C.frame({
		Name = "Barn",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(14, 18),
		BackgroundTransparency = 0,
		BackgroundColor3 = Color3.fromRGB(196, 82, 64),
		Parent = currentSquare,
	})
	Theme.corner(barnDot, 4)
	Theme.stroke(barnDot, Colors.white, 1.5, 0)

	local landSize = C.statRow(land, "Current size", 4)
	local landUnits = C.statRow(land, "Usable area", 5)
	local landNext = C.statRow(land, "Next expansion", 6)
	local landNextUnits = C.statRow(land, "Extra space", 7)
	local landBottom = C.frame({ Name = "Bottom", Size = UDim2.new(1, 0, 0, 50), LayoutOrder = 8, Parent = land })
	local _, landPrice = C.price(0, { textSize = 20, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 0, 0.5, 0), Parent = landBottom })
	local landBusy = false
	local landButton, landApi = C.button({
		Name = "UpgradeLand",
		text = "Expand Land",
		style = "success",
		Size = UDim2.fromOffset(170, 46),
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, 0, 0.5, 0),
		Parent = landBottom,
	})
	landButton.Visible = canBuy

	---------------------------------------------------------------
	-- Barn column
	---------------------------------------------------------------
	local barn = column(inner, "BarnInfo", UDim2.new(0.42, 8, 0, 6), UDim2.new(0.58, -8, 1, -12))
	C.sectionTitle(barn, "Your Barn", 1)
	local setBarnPips = C.pips(barn, #Progression.BARN_TIERS, 2)
	local barnTop = C.frame({ Name = "Top", Size = UDim2.new(1, 0, 0, 196), LayoutOrder = 3, Parent = barn })
	local previewArea = C.frame({
		Name = "PreviewArea",
		Size = UDim2.new(0.5, -6, 1, 0),
		ClipsDescendants = true,
		Parent = barnTop,
	})
	Theme.corner(previewArea, 10)
	Viewport.backdrop(previewArea, Colors.sky)
	Theme.stroke(previewArea, Colors.line, 1.5, 0)
	local previewCaption = C.pill("NEXT TIER", Colors.white, Colors.text, {
		Position = UDim2.fromOffset(6, 6),
		ZIndex = 3,
		textSize = 14,
		transparency = 0.05,
		stroke = Colors.line,
		Parent = previewArea,
	})
	local previewCaptionText = previewCaption:FindFirstChild("Text") :: TextLabel

	local nowBox = C.frame({
		Name = "Now",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.new(0.5, -6, 1, 0),
		Parent = barnTop,
	})
	Theme.list(nowBox, Enum.FillDirection.Vertical, 2)
	local barnName = C.label({
		Name = "BarnName",
		Text = "",
		FontFace = Fonts.heading,
		TextSize = 19,
		TextColor3 = Colors.text,
		Size = UDim2.new(1, 0, 0, 26),
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		LayoutOrder = 1,
		Parent = nowBox,
	})
	local barnSize = C.statRow(nowBox, "Barn size", 2)
	local barnFloor = C.statRow(nowBox, "Floor / level", 3)
	local barnSpace = C.statRow(nowBox, "Space for animals", 4)

	local divider = C.divider({ LayoutOrder = 4 })
	divider.Parent = barn
	local nextTitle = C.label({
		Name = "NextTitle",
		Text = "",
		FontFace = Fonts.heading,
		TextSize = 17,
		TextColor3 = Colors.text,
		Size = UDim2.new(1, 0, 0, 24),
		LayoutOrder = 5,
		Parent = barn,
	})
	local nextStats = C.label({
		Name = "NextStats",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Colors.textDim,
		Size = UDim2.new(1, 0, 0, 44),
		TextYAlignment = Enum.TextYAlignment.Top,
		RichText = true,
		LayoutOrder = 6,
		Parent = barn,
	})
	local barnBottom = C.frame({ Name = "Bottom", Size = UDim2.new(1, 0, 0, 50), LayoutOrder = 7, Parent = barn })
	local _, barnPrice = C.price(0, { textSize = 20, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 0, 0.5, 0), Parent = barnBottom })
	local barnBusy = false
	local barnButton, barnApi = C.button({
		Name = "UpgradeBarn",
		text = "Upgrade Barn",
		style = "success",
		Size = UDim2.fromOffset(170, 46),
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, 0, 0.5, 0),
		Parent = barnBottom,
	})
	barnButton.Visible = canBuy

	---------------------------------------------------------------
	-- Refresh from state
	---------------------------------------------------------------
	local previewTier = -1
	local previewVp: ViewportFrame? = nil
	local function refresh()
		local s = State.current
		local maxSize = Progression.LAND_TIERS[#Progression.LAND_TIERS].size
		local landTier = Progression.LAND_TIERS[s.landTier]
		local nextLand = Progression.LAND_TIERS[s.landTier + 1]
		setLandPips(s.landTier)
		local curFrac = landTier.size / maxSize
		currentSquare.Size = UDim2.fromScale(curFrac, curFrac)
		landSize.Text = string.format("%d x %d studs", landTier.size, landTier.size)
		landUnits.Text = Util.commas(Progression.areaToUnits(landTier.size * landTier.size)) .. " units"
		if nextLand then
			local nf = nextLand.size / maxSize
			nextSquare.Size = UDim2.fromScale(nf, nf)
			nextSquare.Visible = true
			nextStroke.Enabled = true
			landNext.Text = string.format("%d x %d studs", nextLand.size, nextLand.size)
			landNextUnits.Text = "+" .. Util.commas(Progression.areaToUnits(nextLand.size * nextLand.size - landTier.size * landTier.size)) .. " units"
			local affordable = s.coins >= nextLand.cost
			landPrice.set(nextLand.cost, affordable)
			landPrice.frame.Visible = true
			if not landBusy then
				landApi.setText("Expand Land")
				landApi.setEnabled(true)
				landApi.setStyle(if affordable then "primary" else "neutral")
			end
		else
			nextSquare.Visible = false
			landNext.Text = "Fully expanded!"
			landNextUnits.Text = "-"
			landPrice.frame.Visible = false
			landApi.setText("Max size")
			landApi.setEnabled(false)
		end

		local barnTier = Progression.BARN_TIERS[s.barnTier]
		local nextBarn = Progression.BARN_TIERS[s.barnTier + 1]
		setBarnPips(s.barnTier)
		local floorUnits = Progression.barnFloorUnits(barnTier)
		barnName.Text = string.format("Tier %d: %s", barnTier.tier, barnTier.name)
		barnSize.Text = string.format("%d x %d", barnTier.width, barnTier.depth)
		barnFloor.Text = Util.round1(floorUnits) .. " units"
		barnSpace.Text = Util.round1(Progression.areaToUnits(BarnPen.area(barnTier))) .. " units"

		local shownTier = if nextBarn then nextBarn.tier else barnTier.tier
		if shownTier ~= previewTier then
			previewTier = shownTier
			if previewVp then
				previewVp:Destroy()
			end
			previewVp = Viewport.create(previewArea, function()
				return Models.buildBarn(shownTier)
			end, { group = win.group, ZIndex = 2, yaw = 40, pitch = 24, speed = 16 })
		end
		previewCaptionText.Text = if nextBarn then "NEXT: TIER " .. nextBarn.tier else "TOP TIER"

		if nextBarn then
			nextTitle.Text = string.format("Next: %s (Tier %d)", nextBarn.name, nextBarn.tier)
			local landOk = s.landTier >= nextBarn.minLandTier
			local requirement = if landOk
				then string.format("<font color=\"%s\">Land tier %d needed - done</font>", Theme.hex(Colors.leafDeep), nextBarn.minLandTier)
				else string.format("<font color=\"%s\">Needs land tier %d (you have %d)</font>", Theme.hex(Colors.coralDeep), nextBarn.minLandTier, s.landTier)
			nextStats.Text = string.format(
				"%d x %d  |  %s units for animals\n%s",
				nextBarn.width,
				nextBarn.depth,
				Util.round1(Progression.areaToUnits(BarnPen.area(nextBarn))),
				requirement
			)
			local affordable = s.coins >= nextBarn.cost
			barnPrice.set(nextBarn.cost, affordable)
			barnPrice.frame.Visible = true
			if not barnBusy then
				barnApi.setText("Upgrade Barn")
				barnApi.setEnabled(true)
				barnApi.setStyle(if affordable and landOk then "primary" else "neutral")
			end
		else
			nextTitle.Text = "Your barn is the grandest in the valley!"
			nextStats.Text = "Royal Stables is the top tier. Keep decorating!"
			barnPrice.frame.Visible = false
			barnApi.setText("Max tier")
			barnApi.setEnabled(false)
		end
	end

	landButton.Activated:Connect(function()
		if landBusy or not landApi.enabled then
			return
		end
		landBusy = true
		landApi.setBusy(true)
		local result = Net.call("UpgradeLand", {})
		landBusy = false
		landApi.setBusy(false)
		if result.ok then
			Notifications.show("Your land has grown! New space is ready to build on.", "success")
		end
		refresh()
	end)
	barnButton.Activated:Connect(function()
		if barnBusy or not barnApi.enabled then
			return
		end
		barnBusy = true
		barnApi.setBusy(true)
		local result = Net.call("UpgradeBarn", {})
		barnBusy = false
		barnApi.setBusy(false)
		if result.ok then
			Notifications.show("Barn upgraded! Head home to see it.", "success")
		end
		refresh()
	end)

	refresh()
	win.maid:give(State.Changed:Connect(refresh))
end

function FarmPanel.mount(win, parent: Instance, canBuy: boolean)
	if State.current.plotId ~= nil then
		farmView(win, parent, canBuy)
		return
	end
	noPlotCard(win, parent)
	-- show the farm if a plot arrives while this is open
	local shown = false
	win.maid:give(State.Changed:Connect(function()
		if not shown and State.current.plotId ~= nil then
			shown = true
			parent:ClearAllChildren()
			farmView(win, parent, canBuy)
		end
	end))
end

local function visitJuniper()
	Window.close()
	local result = Net.call("TeleportToShop", { shopId = Upgrades.SHOPS.upgrades.id })
	if result.ok then
		Notifications.show("Talk to Juniper to upgrade your farm.", "success")
	end
end

function FarmPanel.open()
	local hasPlot = State.current.plotId ~= nil
	Window.open({
		title = FarmPanel.TITLE,
		subtitle = if hasPlot
			then string.format("Plot %d · your land, your barn and what comes next.", State.current.plotId)
			else "Your land, your barn and what comes next.",
		accent = Colors.leaf,
		width = if hasPlot then 1040 else 640,
		height = if hasPlot then 700 else 500,
		build = function(win)
			local view = C.frame({ Name = "View", Size = UDim2.new(1, 0, 1, -58), Parent = win.content })
			FarmPanel.mount(win, view, false)
			C.button({
				Name = "Visit",
				text = "Visit Juniper to upgrade",
				style = "primary",
				textSize = 18,
				AnchorPoint = Vector2.new(0.5, 1),
				Position = UDim2.fromScale(0.5, 1),
				Size = UDim2.fromOffset(320, 48),
				Parent = win.content,
				onClick = visitJuniper,
			})
		end,
	})
end

function FarmPanel.toggle()
	if FarmPanel.isOpen() then
		Window.close()
	else
		FarmPanel.open()
	end
end

return FarmPanel
