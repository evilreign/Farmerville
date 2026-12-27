-- The corner panel for one of your own animals: click it to open.
--   AnimalPanel.animals() -> { Model }   your animals that are out, which can be clicked
--   AnimalPanel.show(model) / AnimalPanel.hide()
--   AnimalPanel.shown() -> Model?   the one it is open for
--
-- Everything shown comes from the model's attributes, which the server updates
-- every few seconds (FarmAnimalService); in between the numbers run on here.
-- The panel closes by itself once you walk away from the animal.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local DockLayout = require(script.Parent.DockLayout)
local AnimalCard = require(script.Parent.AnimalCard)
local Notifications = require(script.Parent.Notifications)
local Net = require(script.Parent.Parent.Net)
local Util = require(script.Parent.Parent.Util)
local Maid = require(script.Parent.Parent.Maid)
local Harvest = require(script.Parent.Parent.Harvest)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Catalog = require(Shared.Config.Catalog)
local Feed = require(Shared.Config.Feed)
local Finishes = require(Shared.Config.Finishes)
local Animals = require(Shared.Animals)

local AnimalPanel = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local WIDTH = 330
-- Studs between you and the animal's body before the panel closes. Animals can
-- be clicked from much further off: then it closes once you are WALK_OFF
-- further away than the nearest you have been since.
local CLOSE_DISTANCE = 30
local WALK_OFF = 15

local root: Frame? = nil
local current: { maid: any, model: Model }? = nil

local function attr(model: Model, name: string): number
	return tonumber(model:GetAttribute(name)) or 0
end

function AnimalPanel.animals(): { Model }
	local list: { Model } = {}
	local folder = workspace:FindFirstChild("FarmAnimals")
	for _, model in if folder then folder:GetChildren() else {} do
		if model:IsA("Model") and model:GetAttribute("AnimalUid") ~= nil and model:GetAttribute("OwnerUserId") == Players.LocalPlayer.UserId then
			table.insert(list, model)
		end
	end
	return list
end

function AnimalPanel.shown(): Model?
	return current and current.model
end

function AnimalPanel.hide()
	if current then
		local c = current
		current = nil
		c.maid:clean()
	end
end

-- "Hunger   82 / 100   -20 per hour" over a bar.
local function meter(parent: Instance, name: string, color: Color3, order: number)
	local row = C.frame({ Name = name, Size = UDim2.new(1, 0, 0, 44), LayoutOrder = order, Parent = parent })
	C.label({ Text = name, FontFace = Fonts.bodyHeavy, TextSize = 16, TextColor3 = Colors.text, Size = UDim2.new(0.5, 0, 0, 22), Parent = row })
	local value = C.label({
		Name = "Value",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Colors.text,
		TextXAlignment = Enum.TextXAlignment.Right,
		RichText = true,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.new(0.85, 0, 0, 22),
		Parent = row,
	})
	local track = C.inset({ Name = "Track", radius = 999, Position = UDim2.fromOffset(0, 27), Size = UDim2.new(1, 0, 0, 12), Parent = row })
	local fill = C.frame({ Name = "Fill", BackgroundTransparency = 0, BackgroundColor3 = color, Size = UDim2.fromScale(0, 1), Parent = track })
	Theme.corner(fill, 999)
	return function(amount: number, full: number, perHour: number)
		local share = if full > 0 then math.clamp(amount / full, 0, 1) else 0
		fill.Size = UDim2.fromScale(share, 1)
		fill.BackgroundColor3 = if share <= 0.25 then Colors.coral else color
		value.Text = string.format(
			"%s / %s  <font color=\"%s\">-%s per hour</font>",
			Util.commas(amount),
			Util.commas(full),
			Theme.hex(Colors.textFaint),
			Util.round1(perHour)
		)
	end
end

-- Studs from your character to the animal's body, or nil without a character.
local function gapTo(model: Model, radius: number): number?
	local character = Players.LocalPlayer.Character
	local part = character and character:FindFirstChild("HumanoidRootPart")
	if not part or not part:IsA("BasePart") then
		return nil
	end
	return math.max(0, (model:GetPivot().Position - part.Position).Magnitude - radius)
end

function AnimalPanel.show(model: Model)
	if current and current.model == model then
		return
	end
	AnimalPanel.hide()
	if not root then
		local _, r = C.screen("FV_AnimalPanel", 15)
		root = r
	end
	local maid = Maid.new()
	current = { maid = maid, model = model }

	local variant = tostring(model:GetAttribute("Variant") or model.Name)
	local size = Animals.sizeOf(model)
	local finish = Animals.finishOf(model)
	local info = AnimalInfo.derive(variant, size)
	local product = (if finish then finish .. " " else "") .. (info.product or "")

	-- Bottom right, left of the Rebirth button, which it is tall enough to reach; on touch screens the jump button is there, so higher up.
	local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	local holder, body = C.panel({
		Name = "AnimalPanel",
		AnchorPoint = if touch then Vector2.new(1, 0.5) else Vector2.new(1, 1),
		Position = if touch then UDim2.new(1, -DockLayout.RIGHT_CLEAR, 0.42, 0) else UDim2.new(1, -DockLayout.RIGHT_CLEAR, 1, -16),
		Size = UDim2.fromOffset(WIDTH, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		style = "card",
		Parent = root,
	})
	maid:give(holder)
	C.freeMouse(holder)
	Theme.padding(body, 14, 16, 16, 16)
	Theme.list(body, Enum.FillDirection.Vertical, 8)

	local header = C.frame({ Name = "Header", Size = UDim2.new(1, 0, 0, 48), LayoutOrder = 1, Parent = body })
	local title = C.label({
		Name = "Name",
		Text = "",
		FontFace = Fonts.heading,
		TextSize = 22,
		TextColor3 = Colors.text,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, if finish then -146 else -40, 0, 26),
		Parent = header,
	})
	if finish then
		AnimalCard.finishBadge(finish, { AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -40, 0, 1), Parent = header })
	end
	C.label({
		Name = "Kind",
		Text = AnimalInfo.label(variant, size, finish) .. "  ·  " .. AnimalInfo.sizeText(size) .. "  ·  needs " .. Util.sqFt(info.space),
		FontFace = Fonts.bodyBold,
		TextSize = 15,
		TextColor3 = Colors.textDim,
		TextWrapped = false,
		Position = UDim2.fromOffset(0, 26),
		Size = UDim2.new(1, 0, 0, 20),
		Parent = header,
	})
	local close = C.closeButton(header, AnimalPanel.hide)
	close.Size = UDim2.fromOffset(30, 30)
	close.AnchorPoint = Vector2.new(1, 0)
	close.Position = UDim2.new(1, 0, 0, -2)

	local feed = Feed.BAGS[Feed.tierOfSpecies(AnimalInfo.speciesOf(variant))]
	local feedText = feed.rarity .. " feed" .. (if feed.tier < #Feed.BAGS then " or better" else "")
	local fenceText = Catalog.fenceNeed(AnimalInfo.speciesOf(variant))
	local setFood = meter(body, "Hunger", Colors.gold, 2)
	local setWater = meter(body, "Thirst", Colors.sky, 3)

	local harvest = C.frame({ Name = "Harvest", Size = UDim2.new(1, 0, 0, 24), LayoutOrder = 4, Visible = info.product ~= nil, Parent = body })
	C.label({ Text = product .. " in", FontFace = Fonts.bodyHeavy, TextSize = 16, TextColor3 = Colors.text, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Size = UDim2.new(1, -70, 1, 0), Parent = harvest })
	local harvestText = C.label({
		Name = "Time",
		Text = "",
		FontFace = Fonts.number,
		TextSize = 16,
		TextColor3 = Colors.leafDeep,
		TextXAlignment = Enum.TextXAlignment.Right,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.new(0.6, 0, 1, 0),
		Parent = harvest,
	})
	local status = C.label({
		Name = "Status",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 15,
		TextColor3 = Colors.textDim,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = 5,
		Parent = body,
	})
	local collectButton, collectApi
	collectButton, collectApi = C.button({
		Name = "Collect",
		text = "Collect " .. product,
		style = "success",
		Size = UDim2.new(1, 0, 0, 44),
		textSize = 17,
		LayoutOrder = 6,
		Parent = body,
		onClick = function()
			collectApi.setBusy(true)
			Harvest.collect(model)
			collectApi.setBusy(false)
		end,
	})
	-- Side by side, so the panel stays short enough for a phone.
	local actions = C.frame({ Name = "Actions", Size = UDim2.new(1, 0, 0, 44), LayoutOrder = 7, Parent = body })
	local leashButton, leashApi
	leashButton, leashApi = C.button({
		Name = "Leash",
		text = "Put on leash",
		style = "primary",
		Size = UDim2.new(0.5, -4, 1, 0),
		textSize = 16,
		Parent = actions,
		onClick = function()
			local on = model:GetAttribute("Leashed") ~= true
			local name = tostring(model:GetAttribute("AnimalName"))
			leashApi.setBusy(true)
			local result = Net.call("LeashAnimal", { uid = model:GetAttribute("AnimalUid"), on = on })
			leashApi.setBusy(false)
			if result.ok and on then
				Notifications.show(name .. " is on the leash. Take it for a walk around Farmerville!", "success")
				if current and current.model == model then
					AnimalPanel.hide()
				end
			end
		end,
	})
	local bagButton, bagApi
	bagButton, bagApi = C.button({
		Name = "ToBag",
		text = "Put in inventory",
		style = "neutral",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.new(0.5, -4, 1, 0),
		textSize = 16,
		Parent = actions,
		onClick = function()
			bagApi.setBusy(true)
			local name = model:GetAttribute("AnimalName")
			local result = Net.call("StoreAnimal", { uid = model:GetAttribute("AnimalUid") })
			if result.ok then
				Notifications.show(tostring(name) .. " is back in your inventory.", "success")
				if current and current.model == model then
					AnimalPanel.hide()
				end
			else
				bagApi.setBusy(false)
			end
		end,
	})

	local outline = Instance.new("Highlight")
	outline.FillTransparency = 1
	outline.OutlineColor = if finish then (Finishes.get(finish) :: Finishes.Finish).color else Color3.fromRGB(255, 236, 170)
	outline.DepthMode = Enum.HighlightDepthMode.Occluded
	outline.Adornee = model
	outline.Parent = root
	maid:give(outline)

	-- Grow, Water and Food arrive together, so one clock covers them all.
	local syncedAt = os.clock()
	for _, name in { "Water", "Food", "Grow" } do
		maid:give(model:GetAttributeChangedSignal(name):Connect(function()
			syncedAt = os.clock()
		end))
	end
	local function refresh()
		local loose = model:GetAttribute("Loose") == true
		local since = if loose then 0 else math.min(os.clock() - syncedAt, 10)
		title.Text = tostring(model:GetAttribute("AnimalName") or AnimalInfo.label(variant, nil, finish))
		-- Less than 1 with a better pasture (Config/Upgrades.luau).
		local appetite = tonumber(model:GetAttribute("Appetite")) or 1
		local foodRate, waterRate = info.foodPerHour * appetite, info.waterPerHour * appetite
		if info.product and attr(model, "Grow") >= info.growSeconds then
			foodRate *= AnimalInfo.READY_APPETITE
		end
		setFood(math.max(0, attr(model, "Food") - foodRate * since / 3600), info.maxFood, foodRate)
		setWater(math.max(0, attr(model, "Water") - waterRate * since / 3600), info.maxWater, waterRate)
		local water, food = attr(model, "Water"), attr(model, "Food")
		local left = (info.growSeconds - attr(model, "Grow")) / AnimalInfo.growthPace(water, food) - since
		harvestText.Text = if left <= 0 then "Ready!" else Util.clock(left)
		collectButton.Visible = Harvest.isReady(model)
		local leashed = model:GetAttribute("Leashed") == true
		actions.Visible = not loose
		if leashApi.enabled then -- not while it says "..."
			leashApi.setText(if leashed then "Take off leash" else "Put on leash")
		end
		if loose then
			status.Text = "On the loose! Win the chase to get it back."
			status.TextColor3 = Colors.coralDeep
		elseif leashed then
			status.Text = "On a walk with you"
			status.TextColor3 = Colors.leafDeep
		elseif model:GetAttribute("WeakFence") then
			status.Text = "This fence is too weak to hold it!"
			status.TextColor3 = Colors.coralDeep
		elseif model:GetAttribute("Penned") then
			status.Text = "Safe inside a fence"
			status.TextColor3 = Colors.leafDeep
		else
			status.Text = "Not fenced in: it can run away"
			status.TextColor3 = Colors.coralDeep
		end
		if (water <= 0 or food <= 0) and not loose and info.product then
			local out = if water > 0 then "food" elseif food > 0 then "water" else "food and water"
			status.Text ..= "\nOut of " .. out .. ": its items grow at half speed"
			status.TextColor3 = Colors.coralDeep
		end
		if not loose then
			status.Text ..= "\nEats " .. feedText .. "\nFence: " .. fenceText
		end
	end
	refresh()
	local radius = model:GetExtentsSize().Magnitude / 2
	local nearest = math.huge
	task.spawn(function()
		while current and current.maid == maid do
			if not model:IsDescendantOf(workspace) or not model:GetAttribute("AnimalUid") then
				AnimalPanel.hide()
				return
			end
			local gap = gapTo(model, radius)
			if gap then
				nearest = math.min(nearest, gap)
				if gap > math.max(CLOSE_DISTANCE, nearest + WALK_OFF) then
					AnimalPanel.hide()
					return
				end
			end
			refresh()
			task.wait(0.25)
		end
	end)
end

return AnimalPanel
