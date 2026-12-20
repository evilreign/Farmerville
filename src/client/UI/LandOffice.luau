-- Land & Barn Office: expand the plot's land and upgrade the barn.
--   LandOffice.open(shop)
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
local Models = require(Shared.Models)

local LandOffice = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local function statRow(parent: Instance, label: string, layoutOrder: number): TextLabel
	local row = C.frame({ Name = label, Size = UDim2.new(1, 0, 0, 24), LayoutOrder = layoutOrder, Parent = parent })
	C.label({
		Text = label,
		FontFace = Fonts.bodyBold,
		TextSize = 15,
		TextColor3 = Colors.inkSoft,
		Size = UDim2.new(0.55, 0, 1, 0),
		TextWrapped = false,
		Parent = row,
	})
	local value = C.label({
		Name = "Value",
		Text = "",
		FontFace = Fonts.number,
		TextSize = 15,
		TextColor3 = Colors.ink,
		TextXAlignment = Enum.TextXAlignment.Right,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.new(0.45, 0, 1, 0),
		TextWrapped = false,
		Parent = row,
	})
	return value
end

local function sectionTitle(parent: Instance, text: string, layoutOrder: number)
	C.label({
		Text = text,
		FontFace = Fonts.headingHeavy,
		TextSize = 22,
		TextColor3 = Colors.ink,
		Size = UDim2.new(1, 0, 0, 28),
		LayoutOrder = layoutOrder,
		Parent = parent,
	})
end

-- Row of pips showing tier progress.
local function pips(parent: Instance, count: number, layoutOrder: number)
	local row = C.frame({ Name = "Pips", Size = UDim2.new(1, 0, 0, 14), LayoutOrder = layoutOrder, Parent = parent })
	Theme.list(row, Enum.FillDirection.Horizontal, 4, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	local list = {}
	for i = 1, count do
		local pip = C.frame({
			Name = "Pip" .. i,
			Size = UDim2.new(1 / count, -4, 0, 10),
			BackgroundTransparency = 0,
			BackgroundColor3 = Colors.parchmentDark,
			LayoutOrder = i,
			Parent = row,
		})
		Theme.corner(pip, 999)
		Theme.stroke(pip, Colors.goldDark, 1, 0.4)
		list[i] = pip
	end
	return function(filled: number)
		for i, pip in list do
			pip.BackgroundColor3 = if i <= filled then Colors.gold else Colors.parchmentDark
		end
	end
end

local function column(parent: Instance, name: string, position: UDim2, size: UDim2): Frame
	local _, body = C.panel({
		Name = name,
		Position = position,
		Size = size,
		style = "parchment",
		shadowStrength = 0.8,
		Parent = parent,
	})
	Theme.padding(body, 16, 18, 16, 18)
	Theme.list(body, Enum.FillDirection.Vertical, 6)
	return body
end

function LandOffice.open(shop: any)
	Window.open({
		title = shop.title,
		subtitle = shop.tagline,
		accent = shop.accent,
		width = 1040,
		height = 660,
		build = function(win)
			local content = win.content
			local scroll = C.scroll({ Name = "Scroll", Size = UDim2.fromScale(1, 1), Parent = content })
			local inner = C.frame({ Name = "Inner", Size = UDim2.new(1, -12, 0, 520), Parent = scroll })

			---------------------------------------------------------------
			-- Land column
			---------------------------------------------------------------
			local land = column(inner, "Land", UDim2.new(0, 0, 0, 6), UDim2.new(0.42, -8, 1, -12))
			sectionTitle(land, "Your Land", 1)
			local setLandPips = pips(land, #Progression.LAND_TIERS, 2)

			-- a little map: the full 256 claim, the current land, and the next expansion
			local mapHolder = C.frame({ Name = "MapHolder", Size = UDim2.new(1, 0, 0, 200), LayoutOrder = 3, Parent = land })
			local map = C.frame({
				Name = "Map",
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(0.5, 0.5),
				Size = UDim2.fromOffset(190, 190),
				BackgroundTransparency = 0,
				BackgroundColor3 = Color3.fromRGB(150, 138, 110),
				Parent = mapHolder,
			})
			Theme.corner(map, 8)
			Theme.stroke(map, Colors.goldDark, 2, 0.2)
			Theme.gradient(map, Color3.fromRGB(168, 150, 116), Color3.fromRGB(132, 118, 92), 45)
			local nextSquare = C.frame({
				Name = "Next",
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(0.5, 0.5),
				BackgroundTransparency = 0.55,
				BackgroundColor3 = Color3.fromRGB(150, 196, 96),
				Parent = map,
			})
			Theme.corner(nextSquare, 4)
			local nextStroke = Theme.stroke(nextSquare, Color3.fromRGB(240, 250, 210), 2, 0.1)
			local currentSquare = C.frame({
				Name = "Current",
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(0.5, 0.5),
				BackgroundTransparency = 0,
				BackgroundColor3 = Color3.new(1, 1, 1),
				Parent = map,
			})
			Theme.corner(currentSquare, 4)
			Theme.gradient(currentSquare, Color3.fromRGB(118, 164, 70), Color3.fromRGB(84, 128, 50), 45)
			Theme.stroke(currentSquare, Color3.fromRGB(46, 74, 30), 1.5, 0)
			local barnDot = C.frame({
				Name = "Barn",
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(0.5, 0.5),
				Size = UDim2.fromOffset(14, 18),
				BackgroundTransparency = 0,
				BackgroundColor3 = Color3.fromRGB(142, 52, 40),
				Parent = currentSquare,
			})
			Theme.corner(barnDot, 3)
			Theme.stroke(barnDot, Color3.fromRGB(70, 24, 18), 1, 0)

			local landSize = statRow(land, "Current size", 4)
			local landUnits = statRow(land, "Usable area", 5)
			local landNext = statRow(land, "Next expansion", 6)
			local landNextUnits = statRow(land, "Extra space", 7)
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

			---------------------------------------------------------------
			-- Barn column
			---------------------------------------------------------------
			local barn = column(inner, "BarnInfo", UDim2.new(0.42, 8, 0, 6), UDim2.new(0.58, -8, 1, -12))
			sectionTitle(barn, "Your Barn", 1)
			local setBarnPips = pips(barn, #Progression.BARN_TIERS, 2)
			local barnTop = C.frame({ Name = "Top", Size = UDim2.new(1, 0, 0, 196), LayoutOrder = 3, Parent = barn })
			local previewArea = C.frame({
				Name = "PreviewArea",
				Size = UDim2.new(0.5, -6, 1, 0),
				ClipsDescendants = true,
				Parent = barnTop,
			})
			Theme.corner(previewArea, 10)
			Viewport.backdrop(previewArea, Color3.fromRGB(150, 190, 220))
			Theme.stroke(previewArea, Colors.goldDark, 1.5, 0.3)
			local previewCaption = C.pill("NEXT TIER", Color3.fromRGB(40, 30, 22), Colors.goldBright, {
				Position = UDim2.fromOffset(6, 6),
				ZIndex = 3,
				textSize = 11,
				transparency = 0.2,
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
				TextColor3 = Colors.ink,
				Size = UDim2.new(1, 0, 0, 26),
				TextWrapped = false,
				TextTruncate = Enum.TextTruncate.AtEnd,
				LayoutOrder = 1,
				Parent = nowBox,
			})
			local barnSize = statRow(nowBox, "Barn size", 2)
			local barnFloor = statRow(nowBox, "Floor / level", 3)
			local barnLevels = statRow(nowBox, "Indoor (2 levels)", 4)
			local barnPen = statRow(nowBox, "Outdoor pen", 5)
			local barnTotal = statRow(nowBox, "Total space", 6)

			local divider = C.divider({ LayoutOrder = 4, BackgroundColor3 = Colors.goldDark })
			divider.Parent = barn
			local nextTitle = C.label({
				Name = "NextTitle",
				Text = "",
				FontFace = Fonts.heading,
				TextSize = 17,
				TextColor3 = Colors.ink,
				Size = UDim2.new(1, 0, 0, 24),
				LayoutOrder = 5,
				Parent = barn,
			})
			local nextStats = C.label({
				Name = "NextStats",
				Text = "",
				FontFace = Fonts.bodyBold,
				TextSize = 15,
				TextColor3 = Colors.inkSoft,
				Size = UDim2.new(1, 0, 0, 40),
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
						landApi.setStyle(if affordable then "success" else "wood")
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
				local penUnits = Progression.barnPenUnits(barnTier)
				barnName.Text = string.format("Tier %d: %s", barnTier.tier, barnTier.name)
				barnSize.Text = string.format("%d x %d", barnTier.width, barnTier.depth)
				barnFloor.Text = Util.round1(floorUnits) .. " units"
				barnLevels.Text = Util.round1(floorUnits * 2) .. " units"
				barnPen.Text = Util.round1(penUnits) .. " units"
				barnTotal.Text = Util.round1(floorUnits * 2 + penUnits) .. " units"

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
					local nFloor = Progression.barnFloorUnits(nextBarn)
					local nPen = Progression.barnPenUnits(nextBarn)
					nextTitle.Text = string.format("Next: %s (Tier %d)", nextBarn.name, nextBarn.tier)
					local landOk = s.landTier >= nextBarn.minLandTier
					local requirement = if landOk
						then string.format("<font color=\"#4E8C38\">Land tier %d needed - done</font>", nextBarn.minLandTier)
						else string.format("<font color=\"#C04A3A\">Needs land tier %d (you have %d)</font>", nextBarn.minLandTier, s.landTier)
					nextStats.Text = string.format(
						"%d x %d  |  %s units per level x2  |  pen %s units\n%s",
						nextBarn.width,
						nextBarn.depth,
						Util.round1(nFloor),
						Util.round1(nPen),
						requirement
					)
					local affordable = s.coins >= nextBarn.cost
					barnPrice.set(nextBarn.cost, affordable)
					barnPrice.frame.Visible = true
					if not barnBusy then
						barnApi.setText("Upgrade Barn")
						barnApi.setEnabled(true)
						barnApi.setStyle(if affordable and landOk then "success" else "wood")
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
			if not State.current.plotId then
				Notifications.show("You need a plot first. All plots are taken right now.", "info")
			end
		end,
	})
end

return LandOffice
