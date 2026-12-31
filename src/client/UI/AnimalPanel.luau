-- The corner panel for an animal of a player: click it to open.
--   AnimalPanel.start(free, opening)     free(): nothing else has the screen or the clicks;
--                                        opening(): put away what else is up for a click
--   AnimalPanel.animals() -> { Model }   your animals that are out, which can be clicked
--   AnimalPanel.theirs() -> { Model }    those of other players
--   AnimalPanel.show(model) / AnimalPanel.hide()
--   AnimalPanel.shown() -> Model?   the one it is open for
--
-- Somebody else's only has its name, what it is, its size and whose it is. On a gamepad,
-- which can't point at one, D-pad up beside it opens that and B closes it.
--
-- Everything shown comes from the model's attributes, which the server updates
-- every few seconds (FarmAnimalService); in between the numbers run on here.
-- The panel closes by itself once you walk away from the animal.
local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local MorningBonus = require(script.Parent.MorningBonus)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local DockLayout = require(script.Parent.DockLayout)
local AnimalCard = require(script.Parent.AnimalCard)
local Notifications = require(script.Parent.Notifications)
local Window = require(script.Parent.Window)
local PadAim = require(script.Parent.Parent.Build.PadAim)
local Net = require(script.Parent.Parent.Net)
local Util = require(script.Parent.Parent.Util)
local Maid = require(script.Parent.Parent.Maid)
local Harvest = require(script.Parent.Parent.Harvest)
local Riding = require(script.Parent.Parent.Riding)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local DayCycle = require(Shared.DayCycle)
local Catalog = require(Shared.Config.Catalog)
local Feed = require(Shared.Config.Feed)
local Finishes = require(Shared.Config.Finishes)
local Animals = require(Shared.Animals)
local RidingRules = require(Shared.Riding)

local AnimalPanel = {}
AnimalPanel.PROMPT = "AnimalCardPrompt" -- the name of the gamepad's prompt
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local WIDTH = 356
-- Studs between you and the animal's body before the panel closes. Animals can
-- be clicked from much further off: then it closes once you are WALK_OFF
-- further away than the nearest you have been since.
local CLOSE_DISTANCE = 30
local WALK_OFF = 15
local PROMPT_DISTANCE = 8 -- the gamepad's prompt, from the animal's body
local PAD_ACTION = "FV_AnimalCard"

local root: Frame? = nil
local current: { maid: any, model: Model }? = nil
local isFree: () -> boolean = function()
	return true
end
local onOpening: () -> () = function() end

local function attr(model: Model, name: string): number
	return tonumber(model:GetAttribute(name)) or 0
end

local function isTheirs(model: Model): boolean
	local owner = model:GetAttribute("OwnerUserId")
	return owner ~= nil and owner ~= Players.LocalPlayer.UserId
end

local function listed(theirs: boolean): { Model }
	local list: { Model } = {}
	local folder = workspace:FindFirstChild("FarmAnimals")
	for _, model in if folder then folder:GetChildren() else {} do
		if model:IsA("Model") and model:GetAttribute("AnimalUid") ~= nil and model:GetAttribute("OwnerUserId") ~= nil and isTheirs(model) == theirs then
			table.insert(list, model)
		end
	end
	return list
end

function AnimalPanel.animals(): { Model }
	return listed(false)
end

function AnimalPanel.theirs(): { Model }
	return listed(true)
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

-- The bar under a row's text. Returns the part of it that fills up.
local function bar(row: Instance, color: Color3): Frame
	local track = C.frame({ Name = "Track", Position = UDim2.fromOffset(2, 24), Size = UDim2.new(1, -4, 0, 13), BackgroundTransparency = 0, BackgroundColor3 = Colors.paperInset, Parent = row })
	Theme.corner(track, 999)
	Theme.stroke(track, Colors.woodEdge, 2, 0)
	local fill = C.frame({ Name = "Fill", BackgroundTransparency = 0, BackgroundColor3 = color, Size = UDim2.fromScale(0, 1), Parent = track })
	Theme.corner(fill, 999)
	return fill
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
	local fill = bar(row, color)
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

-- The empty board in the corner, and the line round the animal.
local function open(model: Model): (any, Frame, TextLabel)
	if not root then
		local _, r = C.screen("FV_AnimalPanel", 15)
		root = r
	end
	local maid = Maid.new()
	current = { maid = maid, model = model }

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
	if not touch then
		maid:give(MorningBonus.keepAbove(holder, 16))
	end
	C.freeMouse(holder)
	Theme.list(body, Enum.FillDirection.Vertical, 6)

	local finish = Animals.finishOf(model)
	local outline = Instance.new("Highlight")
	outline.FillTransparency = 1
	outline.OutlineColor = if finish then (Finishes.get(finish) :: Finishes.Finish).color else Color3.fromRGB(255, 236, 170)
	outline.DepthMode = Enum.HighlightDepthMode.Occluded
	outline.Adornee = model
	outline.Parent = root
	maid:give(outline)
	return maid, body, sign
end

-- Keeps it up to date, until the animal is gone or you walk away from it.
local function follow(maid: any, model: Model, refresh: () -> (), mayStay: (() -> boolean)?)
	refresh()
	local radius = model:GetExtentsSize().Magnitude / 2
	local nearest = math.huge
	task.spawn(function()
		while current and current.maid == maid do
			if not model:IsDescendantOf(workspace) or not model:GetAttribute("AnimalUid") or (mayStay and not mayStay()) then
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

local function line(parent: Instance, name: string, text: string, order: number): TextLabel
	return C.label({
		Name = name,
		Text = text,
		FontFace = Fonts.bodyBold,
		TextSize = 17,
		TextColor3 = Colors.woodTextDim,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 22),
		LayoutOrder = order,
		Parent = parent,
	})
end

-- Somebody else's animal: only to look at.
local function showTheirs(model: Model)
	local maid, body, sign = open(model)
	local variant = tostring(model:GetAttribute("Variant") or model.Name)
	local size, finish = Animals.sizeOf(model), Animals.finishOf(model)
	if finish then
		local badge = C.frame({ Name = "Badge", Size = UDim2.new(1, 0, 0, 24), LayoutOrder = 1, Parent = body })
		Theme.list(badge, Enum.FillDirection.Vertical, 0, Enum.HorizontalAlignment.Center)
		AnimalCard.finishBadge(finish, { Parent = badge })
	end
	line(body, "Kind", AnimalInfo.label(variant, size, finish), 2)
	local plank = C.frame({ Name = "Size", Size = UDim2.new(1, 0, 0, 52), LayoutOrder = 3, Parent = body })
	Theme.woodSign(plank, 12)
	C.label({ Name = "Title", Text = "Size", FontFace = Fonts.western, TextSize = 20, TextColor3 = Colors.woodText, TextWrapped = false, Position = UDim2.fromOffset(16, 0), Size = UDim2.new(0.5, -16, 1, 0), Parent = plank })
	C.label({ Name = "Value", Text = AnimalInfo.sizeText(size), FontFace = Fonts.numberHeavy, TextSize = 28, TextColor3 = Colors.woodText, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, Position = UDim2.fromScale(0.5, 0), Size = UDim2.new(0.5, -16, 1, 0), Parent = plank })
	local owner = Players:GetPlayerByUserId(model:GetAttribute("OwnerUserId") :: number)
	line(body, "Owner", "Belongs to " .. (if owner then owner.DisplayName else tostring(model:GetAttribute("OwnerName") or "another player")), 4)

	if PadAim.isOn() then
		ContextActionService:BindActionAtPriority(PAD_ACTION, function(_, state: Enum.UserInputState)
			if state == Enum.UserInputState.Begin then
				AnimalPanel.hide()
			end
			return Enum.ContextActionResult.Sink
		end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.ButtonB)
		maid:give(function()
			ContextActionService:UnbindAction(PAD_ACTION)
		end)
	end
	follow(maid, model, function()
		sign.Text = tostring(model:GetAttribute("AnimalName") or AnimalInfo.label(variant, nil, finish))
	end, function()
		return isFree() and not Window.isOpen()
	end)
end

function AnimalPanel.show(model: Model)
	if current and current.model == model then
		return
	end
	AnimalPanel.hide()
	if isTheirs(model) then
		showTheirs(model)
		return
	end
	local maid, body, sign = open(model)

	local variant = tostring(model:GetAttribute("Variant") or model.Name)
	local size = Animals.sizeOf(model)
	local finish = Animals.finishOf(model)
	local info = AnimalInfo.derive(variant, size)
	local product = (if finish then finish .. " " else "") .. (info.product or "")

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

	local feed = Feed.BAGS[Feed.feedTierOfSpecies(AnimalInfo.speciesOf(variant), model:GetAttribute("OldFeed") == true)]
	local feedText = feed.rarity .. " feed" .. (if feed.tier < #Feed.BAGS then " or better" else "")
	local fenceText = Catalog.fenceNeed(AnimalInfo.speciesOf(variant))
	local setFood = meter(body, "Hunger", Colors.gold, 2)
	local setWater = meter(body, "Thirst", Colors.sky, 3)

	-- How far its item has grown, over a bar that is full when it can be collected.
	local harvest = C.frame({ Name = "Harvest", Size = UDim2.new(1, 0, 0, 40), LayoutOrder = 4, Visible = info.product ~= nil, Parent = body })
	C.label({ Text = product .. " in", FontFace = Fonts.western, TextSize = 16, TextColor3 = Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Size = UDim2.new(1, -70, 0, 22), Parent = harvest })
	local harvestText = C.label({
		Name = "Time",
		Text = "",
		FontFace = Fonts.number,
		TextSize = 16,
		TextColor3 = Colors.woodGood,
		TextXAlignment = Enum.TextXAlignment.Right,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.new(0.6, 0, 0, 22),
		Parent = harvest,
	})
	local harvestFill = bar(harvest, Colors.leaf)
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
		local pace, synced = AnimalInfo.growthPace(water, food), DayCycle.now() - since
		local left = DayCycle.growTime((info.growSeconds - attr(model, "Grow")) / pace, synced) - since
		-- By how much has grown, not by the time left: that jumps when the pace changes.
		local grown = attr(model, "Grow") + DayCycle.grown(since, synced) * pace
		harvestFill.Size = UDim2.fromScale(if left <= 0 then 1 else math.clamp(grown / info.growSeconds, 0, 1), 1)
		harvestText.Text = if left <= 0 then "Ready!" else Util.clock(left)
		collectButton.Visible = Harvest.isReady(model)
		local leashed = model:GetAttribute("Leashed") == true
		actions.Visible = not loose
		if leashApi.enabled then -- not while it says "..."
			leashApi.setText(if leashed then "Take off leash" else "Put on leash")
		end
		local ridden = model:GetAttribute(RidingRules.RIDER) ~= nil
		if rideApi and rideApi.enabled then
			rideApi.setText(if ridden then "Get off" else "Ride")
		end
		if loose then
			local time = tonumber(model:GetAttribute("LooseLeft"))
			status.Text = if time then "On the loose! Gone for good in " .. Util.clock(time) .. ".\nWin the chase to get it back." else "On the loose! Win the chase to get it back."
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
	follow(maid, model, refresh)
end

-- A gamepad can't point at an animal, so it gets a prompt on the closest one of another player.
local function closest(): Model?
	local best: Model?, bestGap = nil, PROMPT_DISTANCE
	for _, model in AnimalPanel.theirs() do
		local gap = gapTo(model, model:GetExtentsSize().Magnitude / 2)
		if gap and gap < bestGap then
			best, bestGap = model, gap
		end
	end
	return best
end

local function watchPad()
	local prompt: ProximityPrompt? = nil
	while true do
		local model = if PadAim.isOn() and not current and isFree() and not Window.isOpen() then closest() else nil
		local part = model and (model.PrimaryPart or model:FindFirstChildWhichIsA("BasePart", true))
		if prompt and prompt.Parent ~= part then
			prompt:Destroy()
			prompt = nil
		end
		if model and part and not prompt then
			local new = Instance.new("ProximityPrompt")
			new.Name = AnimalPanel.PROMPT
			new.GamepadKeyCode = Enum.KeyCode.DPadUp
			new.KeyboardKeyCode = Enum.KeyCode.KeypadEnter -- it has to have one; it is never up for a keyboard
			new.ActionText = "View"
			new.ObjectText = tostring(model:GetAttribute("AnimalName") or "")
			new.RequiresLineOfSight = false
			new.MaxActivationDistance = PROMPT_DISTANCE + 2 + model:GetExtentsSize().Magnitude / 2
			new.Triggered:Connect(function()
				if isFree() then
					onOpening()
					AnimalPanel.show(model)
				end
			end)
			new.Parent = part
			prompt = new
		end
		task.wait(0.2)
	end
end

function AnimalPanel.start(free: () -> boolean, opening: () -> ())
	isFree, onOpening = free, opening
	task.spawn(watchPad)
end

return AnimalPanel
