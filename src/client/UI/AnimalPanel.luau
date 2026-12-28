-- The corner panel for one of your own animals: click it to open.
--   AnimalPanel.animals() -> { Model }   your animals that are out, which can be clicked
--   AnimalPanel.show(model, selling?) / AnimalPanel.hide()   selling: it opens on the question whether to sell it
--   AnimalPanel.isSelling() -> boolean   that question is up
--   AnimalPanel.shown() -> Model?   the one it is open for
--
-- Everything shown comes from the model's attributes, which the server updates
-- every few seconds (FarmAnimalService); in between the numbers run on here.
-- The panel closes by itself once you walk away from the animal.
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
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
local Riding = require(script.Parent.Parent.Riding)
local PadAim = require(script.Parent.Parent.Build.PadAim)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Catalog = require(Shared.Config.Catalog)
local Feed = require(Shared.Config.Feed)
local Finishes = require(Shared.Config.Finishes)
local Orders = require(Shared.Config.Orders)
local Animals = require(Shared.Animals)
local RidingRules = require(Shared.Riding)

local AnimalPanel = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local WIDTH = 356
-- Studs between you and the animal's body before the panel closes. Animals can
-- be clicked from much further off: then it closes once you are WALK_OFF
-- further away than the nearest you have been since.
local CLOSE_DISTANCE = 30
local WALK_OFF = 15
-- The button that sells comes up where the one before it was: a double click must not reach it.
local SELL_WAIT = 0.7
local PAD_ACTION = "FV_SellAnimal"

local root: Frame? = nil
local current: { maid: any, model: Model, selling: boolean, ask: (boolean) -> () }? = nil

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

function AnimalPanel.isSelling(): boolean
	return current ~= nil and current.selling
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
	local row = C.frame({ Name = name, Size = UDim2.new(1, 0, 0, 40), LayoutOrder = order, Parent = parent })
	C.label({ Text = name, FontFace = Fonts.western, TextSize = 16, TextColor3 = Colors.woodText, Size = UDim2.new(0.5, 0, 0, 22), Parent = row })
	local value = C.label({
		Name = "Value",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Right,
		RichText = true,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.new(0.85, 0, 0, 22),
		Parent = row,
	})
	local track = C.frame({ Name = "Track", Position = UDim2.fromOffset(2, 24), Size = UDim2.new(1, -4, 0, 13), BackgroundTransparency = 0, BackgroundColor3 = Colors.paperInset, Parent = row })
	Theme.corner(track, 999)
	Theme.stroke(track, Colors.woodEdge, 2, 0)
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
			Theme.hex(Colors.woodTextDim),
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

function AnimalPanel.show(model: Model, selling: boolean?)
	if current and current.model == model then
		if selling and not current.selling then
			current.ask(true)
		end
		return
	end
	AnimalPanel.hide()
	if not root then
		local _, r = C.screen("FV_AnimalPanel", 15)
		root = r
	end
	local maid = Maid.new()
	local me = { maid = maid, model = model, selling = false, ask = function(_: boolean) end }
	current = me

	local variant = tostring(model:GetAttribute("Variant") or model.Name)
	local size = Animals.sizeOf(model)
	local finish = Animals.finishOf(model)
	local info = AnimalInfo.derive(variant, size)
	local product = (if finish then finish .. " " else "") .. (info.product or "")

	-- Bottom right, left of the Rebirth button, which it is tall enough to reach; on touch screens the jump button is there, so higher up.
	local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	local holder, body, title = C.panel({
		Name = "AnimalPanel",
		AnchorPoint = if touch then Vector2.new(1, 0.5) else Vector2.new(1, 1),
		Position = if touch then UDim2.new(1, -DockLayout.RIGHT_CLEAR, 0.42, 0) else UDim2.new(1, -DockLayout.RIGHT_CLEAR, 1, -16),
		Size = UDim2.fromOffset(WIDTH, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		style = "board",
		sign = "",
		onClose = AnimalPanel.hide,
		Parent = root,
	})
	local sign = title :: TextLabel
	maid:give(holder)
	C.freeMouse(holder)
	Theme.list(body, Enum.FillDirection.Vertical, 6)

	-- The sign has its name; what it is comes under that, with gold or diamond first.
	local header = C.frame({ Name = "Header", Size = UDim2.new(1, 0, 0, if finish then 46 else 20), LayoutOrder = 1, Parent = body })
	Theme.list(header, Enum.FillDirection.Vertical, 2, Enum.HorizontalAlignment.Center)
	if finish then
		AnimalCard.finishBadge(finish, { LayoutOrder = 1, Parent = header })
	end
	C.label({
		Name = "Kind",
		Text = AnimalInfo.label(variant, size, finish) .. "  ·  " .. AnimalInfo.sizeText(size) .. "  ·  needs " .. Util.sqFt(info.space),
		FontFace = Fonts.bodyBold,
		TextSize = 15,
		TextColor3 = Colors.woodTextDim,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 20),
		LayoutOrder = 2,
		Parent = header,
	})

	local feed = Feed.BAGS[Feed.tierOfSpecies(AnimalInfo.speciesOf(variant))]
	local feedText = feed.rarity .. " feed" .. (if feed.tier < #Feed.BAGS then " or better" else "")
	local fenceText = Catalog.fenceNeed(AnimalInfo.speciesOf(variant))
	local setFood = meter(body, "Hunger", Colors.gold, 2)
	local setWater = meter(body, "Thirst", Colors.sky, 3)

	local harvest = C.frame({ Name = "Harvest", Size = UDim2.new(1, 0, 0, 24), LayoutOrder = 4, Visible = info.product ~= nil, Parent = body })
	C.label({ Text = product .. " in", FontFace = Fonts.western, TextSize = 16, TextColor3 = Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Size = UDim2.new(1, -70, 1, 0), Parent = harvest })
	local harvestText = C.label({
		Name = "Time",
		Text = "",
		FontFace = Fonts.number,
		TextSize = 16,
		TextColor3 = Colors.woodGood,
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
		TextColor3 = Colors.woodTextDim,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = 5,
		Parent = body,
	})
	local collectButton, collectApi
	collectButton, collectApi = C.button({
		Name = "Collect",
		text = "Collect " .. product,
		style = "gold",
		art = true,
		font = Fonts.western,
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
	-- One that is too small to ride has the other two over the whole width.
	local canRide = RidingRules.canCarry(model)
	local rideWide = if canRide then 0.27 else 0
	local rideApi: any = nil
	if canRide then
		local _
		_, rideApi = C.button({
			Name = "Ride",
			text = "Ride",
			style = "wood",
			art = true,
			font = Fonts.western,
			Size = UDim2.new(rideWide, -4, 1, 0),
			textSize = 15,
			Parent = actions,
			onClick = function()
				rideApi.setBusy(true)
				local on = Riding.animal() ~= model
				local done = false
				if on then
					done = Riding.getOn(model)
				else
					Riding.getOff()
				end
				rideApi.setBusy(false)
				if done and current and current.model == model then
					AnimalPanel.hide()
				end
			end,
		})
	end
	local leashButton, leashApi
	leashButton, leashApi = C.button({
		Name = "Leash",
		text = "Put on leash",
		style = "wood",
		art = true,
		font = Fonts.western,
		Position = UDim2.new(rideWide, if canRide then 4 else 0, 0, 0),
		Size = UDim2.new((1 - rideWide) / 2, if canRide then -6 else -4, 1, 0),
		textSize = 15,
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
		text = if canRide then "Put away" else "Put in inventory",
		style = "wood",
		art = true,
		font = Fonts.western,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.new((1 - rideWide) / 2, if canRide then -6 else -4, 1, 0),
		textSize = 15,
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

	-- Selling it: first the question, with the price, in the place of everything else.
	local class = AnimalInfo.sizeClass(size)
	local price = Util.commas(Orders.animalPrice(AnimalInfo.speciesOf(variant), class and class.id, finish))
	local sellButton = C.button({
		Name = "Sell",
		text = "Sell for " .. price .. " coins",
		style = "wood",
		art = true,
		font = Fonts.western,
		Size = UDim2.new(1, 0, 0, 38),
		textSize = 15,
		LayoutOrder = 8,
		Parent = body,
		onClick = function()
			me.ask(true)
		end,
	})
	local question = C.label({
		Name = "Question",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 18,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = 9,
		Visible = false,
		Parent = body,
	})
	local choices = C.frame({ Name = "Choices", Size = UDim2.new(1, 0, 0, 48), LayoutOrder = 10, Visible = false, Parent = body })
	local pad = PadAim.isOn()
	local straightIn = selling == true -- there is nothing to go back to
	local armed: any = nil
	local function cancel()
		if straightIn then
			AnimalPanel.hide()
		else
			me.ask(false)
		end
	end
	local keepButton = C.button({
		Name = "Keep",
		text = "Keep",
		style = "wood",
		art = true,
		font = Fonts.western,
		Size = UDim2.new(0.4, -4, 1, 0),
		textSize = 17,
		Parent = choices,
		onClick = cancel,
	})
	local yesButton, yesApi
	yesButton, yesApi = C.button({
		Name = "SellYes",
		text = "Yes, sell it",
		style = "danger",
		art = true,
		font = Fonts.western,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.new(0.6, -4, 1, 0),
		textSize = 17,
		Parent = choices,
		onClick = function()
			if not me.selling or not yesApi.enabled then
				return
			end
			local name = tostring(model:GetAttribute("AnimalName"))
			yesApi.setBusy(true)
			local result = Net.call("SellAnimal", { uid = model:GetAttribute("AnimalUid"), confirmed = true })
			yesApi.setBusy(false)
			if result.ok then
				Notifications.show(string.format("Sold %s for %s coins.", name, Util.commas(result.paid)), "success")
				if current == me then
					AnimalPanel.hide()
				end
			end
		end,
	})
	local function letGoOfPad()
		if pad then
			ContextActionService:UnbindAction(PAD_ACTION)
			if GuiService.SelectedObject == keepButton or GuiService.SelectedObject == yesButton then
				PadAim.letGo()
			end
		end
	end
	maid:give(letGoOfPad)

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
		sign.Text = tostring(model:GetAttribute("AnimalName") or AnimalInfo.label(variant, nil, finish))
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
		collectButton.Visible = Harvest.isReady(model) and not me.selling
		local leashed = model:GetAttribute("Leashed") == true
		actions.Visible = not loose and not me.selling
		sellButton.Visible = actions.Visible
		question.Text = string.format("Sell %s for %s coins?\nIt will be gone for good.", sign.Text, price)
		if leashApi.enabled then -- not while it says "..."
			leashApi.setText(if leashed then "Take off leash" else "Put on leash")
		end
		local ridden = model:GetAttribute(RidingRules.RIDER) ~= nil
		if rideApi and rideApi.enabled then
			rideApi.setText(if ridden then "Get off" else "Ride")
		end
		if loose then
			status.Text = "On the loose! Win the chase to get it back."
			status.TextColor3 = Colors.woodBad
		elseif ridden then
			status.Text = "You're riding it"
			status.TextColor3 = Colors.woodGood
		elseif leashed then
			status.Text = "On a walk with you"
			status.TextColor3 = Colors.woodGood
		elseif model:GetAttribute("WeakFence") then
			status.Text = "This fence is too weak to hold it!"
			status.TextColor3 = Colors.woodBad
		elseif model:GetAttribute("Penned") then
			status.Text = "Safe inside a fence"
			status.TextColor3 = Colors.woodGood
		else
			status.Text = "Not fenced in: it can run away"
			status.TextColor3 = Colors.woodBad
		end
		if (water <= 0 or food <= 0) and not loose and info.product then
			local out = if water > 0 then "food" elseif food > 0 then "water" else "food and water"
			status.Text ..= "\nOut of " .. out .. ": its items grow at half speed"
			status.TextColor3 = Colors.woodBad
		end
		if not loose then
			status.Text ..= "\nEats " .. feedText .. "\nFence: " .. fenceText
		end
	end
	function me.ask(on: boolean)
		on = on and model:GetAttribute("Loose") ~= true
		me.selling = on
		for _, name in { "Hunger", "Thirst", "Status" } do
			(body:FindFirstChild(name) :: GuiObject).Visible = not on
		end
		harvest.Visible = info.product ~= nil and not on
		question.Visible, choices.Visible = on, on
		refresh()
		if not on then
			letGoOfPad()
			return
		end
		local this = {}
		armed = this
		yesApi.setEnabled(false)
		task.delay(SELL_WAIT, function()
			if armed == this and current == me and me.selling then
				yesApi.setEnabled(true)
			end
		end)
		if pad then
			GuiService.SelectedObject = keepButton
			ContextActionService:BindActionAtPriority(PAD_ACTION, function(_, state: Enum.UserInputState)
				if state == Enum.UserInputState.Begin then
					cancel()
				end
				return Enum.ContextActionResult.Sink
			end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.ButtonB)
		end
	end
	me.ask(selling == true)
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
			if me.selling and model:GetAttribute("Loose") == true then
				me.ask(false) -- it ran off meanwhile
			end
			refresh()
			task.wait(0.25)
		end
	end)
end

return AnimalPanel
