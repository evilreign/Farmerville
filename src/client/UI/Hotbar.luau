-- The numbered bar at the bottom of the screen: what is in your hands or can be, and
-- whatever you dragged there from the inventory. In place of Roblox's own, which only takes tools.
--   Hotbar.start(player, handlers)
--     handlers.place(itemId), .placeAnimal(uid)   what the cards' Place buttons do
--     handlers.away() -> boolean                  something else has the screen: no bar, no keys
--   Hotbar.openWith() -> number, () -> ()     the inventory is open: how much room to leave
--                                                 under it (our own units), and what to call when it closes
--
-- A click, a tap or the slot's number does what the thing's card in the inventory does: hold
-- it, or start placing it. Again puts it away. The bumpers of a gamepad go through what can be held.
-- Empty slots only show while the inventory is open or something is being dragged.
-- The rules are in HotbarSlots, the dragging is in ItemDrag, the server keeps the slots (SetHotbar).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local StarterGui = game:GetService("StarterGui")
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local AnimalCard = require(script.Parent.AnimalCard)
local HotbarShown = require(script.Parent.HotbarShown)
local HotbarSlots = require(script.Parent.HotbarSlots)
local ItemCard = require(script.Parent.ItemCard)
local ItemDrag = require(script.Parent.ItemDrag)
local NamingScreen = require(script.Parent.NamingScreen)
local Notifications = require(script.Parent.Notifications)
local Viewport = require(script.Parent.Viewport)
local Window = require(script.Parent.Window)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared.Animals)
local Catalog = require(Shared.Config.Catalog)
local Finishes = require(Shared.Config.Finishes)
local Goods = require(Shared.Config.Goods)
local Config = require(Shared.Config.Hotbar)
local UIArt = require(Shared.Config.UIArt)
local Water = require(Shared.Config.Water)
local Models = require(Shared.Models)
local Bucket = require(Shared.Models.Bucket)
local Good = require(Shared.Models.Good)

local Hotbar = {}

local ORDER, ORDER_OPEN = 12, 22 -- over the windows (21) while the inventory is open
-- The bar is drawn in real pixels, so that a finger can hit it on any screen.
local SLOT, GAP = 60, 6
local LARGEST_PHONE, SMALLEST = 50, 42
local BOTTOM = 6
local EDGE = 8
local JUMP_PHONE, JUMP_TABLET = 95, 170 -- how far in from the right Roblox's jump button reaches
local REACH = 22 -- a drop this near the bar is still on it
local LOWEST_WINDOW = 430 -- our units: an inventory that would get lower than this keeps its room
local LIFT = 34 -- how far over a finger the thing hangs
local KEYS = { "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine" }

type Handlers = { place: (string) -> (), placeAnimal: (string) -> (), away: () -> boolean }
type Slot = { button: TextButton, scale: UIScale, holder: Frame, fade: Frame, count: Frame, countText: TextLabel, gauge: Frame, level: Frame }

local player: Player = nil :: any
local handlers: Handlers = nil :: any
local gui: ScreenGui, root: Frame, bar: Frame, barScale: UIScale
local slots: { Slot } = {}
local tip: Frame, tipText: TextLabel
local pictures: { [string]: Frame } = {}

local saved: Config.Slots = {}
local shown: { [number]: string } = {}
local limit = Config.SLOTS
local sending = 0
local busy = false
local inventory: { roomy: boolean }? = nil -- while it is open
local dragged: { ref: string, ghost: Frame, touch: boolean, fromSlot: boolean, over: number? }? = nil
local hovered: number? = nil

---------------------------------------------------------------------------
-- What a slot is for
---------------------------------------------------------------------------
local function animalOf(uid: string): any
	for _, rec in State.current.animals do
		if rec.uid == uid then
			return rec
		end
	end
	return nil
end

local function refOf(tool: Instance): string?
	if not tool:IsA("Tool") then
		return nil
	elseif tool:GetAttribute("FV_Hammer") then
		return "hammer"
	elseif tool:GetAttribute("FV_Bucket") then
		return "bucket"
	end
	local feed, good, crate = tool:GetAttribute("FV_FeedBag"), tool:GetAttribute("FV_Good"), tool:GetAttribute("FV_Crate")
	return if feed then "item/" .. feed elseif good then "good/" .. good elseif crate then "crate/" .. crate else nil
end

local function toolsIn(place: Instance?): { Tool }
	local out = {}
	for _, child in if place then place:GetChildren() else {} do
		if refOf(child) then
			table.insert(out, child)
		end
	end
	return out
end

local function findTool(ref: string): Tool?
	for _, place in { player.Character or false, player:FindFirstChildOfClass("Backpack") or false } do
		for _, tool in if place then toolsIn(place :: Instance) else {} do
			if refOf(tool) == ref then
				return tool
			end
		end
	end
	return nil
end

-- What there are tools for, the hammer first.
local function toolRefs(): { string }
	local out = {}
	for _, place in { player.Character or false, player:FindFirstChildOfClass("Backpack") or false } do
		for _, tool in if place then toolsIn(place :: Instance) else {} do
			local ref = refOf(tool) :: string
			if ref == "hammer" then
				table.insert(out, 1, ref)
			else
				table.insert(out, ref)
			end
		end
	end
	return out
end

-- How many the player has. The hammer and the bucket are always there.
local function countOf(ref: string): number
	local kind, id = Config.split(ref)
	if kind == "item" then
		return State.count(id)
	elseif kind == "crate" then
		return tonumber(State.current.crates[id]) or 0
	elseif kind == "good" then
		return tonumber(State.current.goods[id]) or 0
	elseif kind == "animal" then
		local rec = animalOf(id)
		return if rec and not rec.placed then 1 else 0
	end
	return 1
end

-- The water in the bucket and how much fits, also while the bucket isn't out.
local function bucketWater(): (number, number)
	local capacity = tonumber(player:GetAttribute("BucketCapacity")) or 0
	if capacity <= 0 then
		capacity = Water.BUCKETS[State.current.upgrades.bucket].capacity
	end
	return math.clamp(tonumber(player:GetAttribute("BucketWater")) or 0, 0, capacity), capacity
end

local function nameOf(ref: string): string
	local kind, id = Config.split(ref)
	if kind == "item" then
		return (Catalog.get(id) :: any).name
	elseif kind == "crate" then
		return Catalog.CRATES_BY_ID[id].name
	elseif kind == "good" then
		return Goods.label(id)
	elseif kind == "animal" then
		local rec = animalOf(id)
		return if rec then rec.name else "that animal"
	end
	return if kind == "bucket" then Water.BUCKETS[State.current.upgrades.bucket].name else "Hammer"
end

---------------------------------------------------------------------------
-- Pictures
---------------------------------------------------------------------------
-- What it looks like changes with this.
local function pictureKey(ref: string): string
	return if ref == "bucket" then ref .. State.current.upgrades.bucket else ref
end

local function bucketModel(): Model
	local tool = Bucket.build(Water.BUCKETS[State.current.upgrades.bucket])
	local model = Instance.new("Model")
	for _, part in tool:GetChildren() do
		if part.Name ~= "Handle" and part.Name ~= "BucketWater" then
			part.Parent = model
		end
	end
	tool:Destroy()
	return model
end

-- The colours are the ones of the thing's card, so a Big milk isn't taken for a plain one.
local function drawPicture(ref: string): Frame
	local kind, id = Config.split(ref)
	local accent, build = Theme.Colors.gold, nil :: (() -> Model?)?
	local yaw, pitch = 28, 18
	if kind == "item" then
		local item = Catalog.get(id) :: Catalog.Item
		accent = ItemCard.accentFor(item)
		build = function()
			return ItemCard.buildPreview(id)
		end
	elseif kind == "crate" then
		accent = Catalog.CRATES_BY_ID[id].color
		build = function()
			return Models.buildCrate(id)
		end
	elseif kind == "good" then
		local good, class, finishId = Goods.parse(id)
		local finish = Finishes.get(finishId)
		accent = if finish then finish.color elseif class then AnimalCard.CLASS_COLORS[class][1] else Theme.Colors.leaf
		build = function()
			return Good.build(Goods.key((good :: any).id, nil, finishId))
		end
	elseif kind == "animal" then
		local rec = animalOf(id)
		accent = if rec then AnimalCard.rarityColor(rec.variant) else Theme.Colors.leaf
		yaw, pitch = 55, 12
		build = rec and function()
			return Animals.build(rec.variant, nil, rec.finish)
		end
	elseif kind == "bucket" then
		accent = Theme.Colors.sky
		build = bucketModel
	end
	local picture = C.frame({ Name = "Picture", Size = UDim2.fromScale(1, 1), ClipsDescendants = true })
	Theme.corner(picture, 8)
	Viewport.backdrop(picture, accent)
	if build then
		Viewport.create(picture, build, { group = "hotbar", spin = false, yaw = yaw, pitch = pitch })
	elseif UIArt.Icons.Hammer.id ~= "" then
		C.make("ImageLabel", {
			Name = "Icon",
			Image = "rbxassetid://" .. UIArt.Icons.Hammer.id,
			BackgroundTransparency = 1,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromScale(0.86, 0.86),
			ZIndex = 2,
			Parent = picture,
		})
	end
	return picture
end

local function pictureFor(ref: string): Frame
	local key = pictureKey(ref)
	local picture = pictures[key]
	if not picture then
		picture = drawPicture(ref)
		pictures[key] = picture
	end
	return picture
end

---------------------------------------------------------------------------
-- Drawing the bar
---------------------------------------------------------------------------
local function isTouch(): boolean
	return UserInputService.TouchEnabled and not UserInputService.MouseEnabled
end

-- How big a slot is, how many fit and where their middle is, in pixels.
function Hotbar.measure(width: number, height: number, touch: boolean): (number, number, number)
	local function lengthOf(count: number, size: number): number
		return count * size + (count - 1) * GAP * size / SLOT
	end
	local phone = touch and math.min(width, height) <= 500
	local side = if not touch then EDGE elseif phone then JUMP_PHONE + EDGE else JUMP_TABLET + EDGE
	local largest = if phone then LARGEST_PHONE else SLOT
	local room = width - side * 2
	if room >= lengthOf(Config.SLOTS, SMALLEST) then
		return math.min(largest, SLOT * room / lengthOf(Config.SLOTS, SLOT)), Config.SLOTS, width / 2
	end
	-- A phone held upright: from the left edge up to the jump button.
	room = width - side - EDGE
	local count = 1
	while count < Config.SLOTS and lengthOf(count + 1, SMALLEST) <= room do
		count += 1
	end
	return math.min(largest, SLOT * room / lengthOf(count, SLOT)), count, EDGE + room / 2
end

local function barShown(): boolean
	if not HotbarShown.get() or handlers.away() then
		return false
	end
	-- Low screens have no room for it beside the inventory: it comes up to be dropped on.
	return dragged ~= nil or inventory == nil or inventory.roomy
end

local function paint(i: number)
	local slot, ref = slots[i], shown[i]
	local tool = ref and findTool(ref)
	local over = dragged ~= nil and dragged.over == i
	Theme.paintSign(slot.button, if over or (tool and tool.Parent == player.Character) then "woodOn" else "wood")
	slot.scale.Scale = if over then 1.1 else 1
end

local function setTip()
	local ref = if hovered and not dragged then shown[hovered] else nil
	local slot = if ref then slots[hovered :: number] else nil
	tip.Visible = slot ~= nil and slot.button.Visible
	if slot and ref then
		local text = nameOf(ref)
		if ref == "bucket" then
			local water, capacity = bucketWater()
			text ..= string.format(": %s / %s water", Util.commas(math.floor(water + 0.5)), Util.commas(capacity))
		end
		tipText.Text = text
		tip.Position = UDim2.fromOffset(slot.button.Position.X.Offset, -8)
	end
end

-- How full the bucket is, on its slot. On its own, because it changes all the time at a well.
local function paintWater()
	local water, capacity = bucketWater()
	for i, slot in slots do
		if shown[i] == "bucket" then
			slot.countText.Text = Util.compact(math.floor(water + 0.5))
			slot.level.Size = UDim2.fromScale(1, water / capacity)
			slot.level.Visible = water > 0
		end
	end
	setTip()
end

local function refresh()
	local size = root.AbsoluteSize
	if size.X < 1 or size.Y < 1 then
		return -- not laid out yet
	end
	local slotSize, count, middle = Hotbar.measure(size.X, size.Y, isTouch())
	limit = count
	shown = HotbarSlots.fill(saved, toolRefs(), shown, limit)
	local all = dragged ~= nil or inventory ~= nil
	local inUse: { [string]: boolean } = {}
	local visible = {}
	for i, slot in slots do
		local ref = shown[i]
		local n = if ref then countOf(ref) else 0
		local tool = ref and findTool(ref)
		local here = ref ~= nil and (n > 0 or tool ~= nil)
		slot.button.Visible = i <= limit and (all or here)
		if slot.button.Visible then
			table.insert(visible, slot)
		end
		for _, child in slot.holder:GetChildren() do
			if child.Name == "Picture" and (not ref or child ~= pictures[pictureKey(ref)]) then
				child.Parent = nil
			end
		end
		if ref then
			inUse[pictureKey(ref)] = true
			pictureFor(ref).Parent = slot.holder
			ItemDrag.source(slot.button, ref)
		else
			ItemDrag.noSource(slot.button)
		end
		local kind = if ref then Config.split(ref) else nil
		slot.count.Visible = kind == "item" or kind == "good" or kind == "crate" or kind == "bucket"
		slot.gauge.Visible = kind == "bucket"
		slot.countText.Text = "x" .. Util.compact(n)
		-- Ran out, or being dragged: still its slot, but there is nothing in it.
		local faded = ref ~= nil and (not here or (dragged ~= nil and dragged.ref == ref))
		slot.button.BackgroundTransparency = if faded or not ref then 0.45 else 0
		slot.fade.Visible = faded
		paint(i)
	end
	for key, picture in pictures do
		if not inUse[key] then
			picture:Destroy()
			pictures[key] = nil
		end
	end
	for at, slot in visible do
		slot.button.Position = UDim2.fromOffset((at - 1) * (SLOT + GAP) + SLOT / 2, SLOT / 2)
	end
	bar.Size = UDim2.fromOffset(math.max(#visible, 1) * (SLOT + GAP) - GAP, SLOT)
	barScale.Scale = slotSize / SLOT / C.currentScale
	bar.Position = UDim2.new(0, middle / C.currentScale, 1, -BOTTOM / C.currentScale)
	gui.DisplayOrder = if inventory or dragged then ORDER_OPEN else ORDER
	bar.Visible = barShown()
	paintWater()
end

local queued = false
local function refreshSoon()
	if not queued then
		queued = true
		task.defer(function()
			queued = false
			refresh()
		end)
	end
end

---------------------------------------------------------------------------
-- Using a slot
---------------------------------------------------------------------------
local function put(tool: Tool?)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not humanoid or humanoid.Health <= 0 then
		return
	end
	if not tool or tool.Parent == character then
		humanoid:UnequipTools()
	else
		humanoid:EquipTool(tool)
	end
end

local REQUESTS: { [string]: (id: string) -> (string, { [string]: any }) } = {
	bucket = function()
		return "HoldBucket", {}
	end,
	item = function(id)
		return "HoldFeed", { itemId = id }
	end,
	good = function(id)
		return "HoldGood", { key = id }
	end,
	crate = function(id)
		return "HoldCrate", { crateId = id }
	end,
}

local function use(ref: string)
	if busy then
		return
	end
	local tool = findTool(ref)
	if tool then
		if inventory then
			Window.close()
		end
		put(tool)
		return
	end
	if countOf(ref) < 1 then
		Notifications.show(string.format("You don't have %s in your inventory right now.", nameOf(ref)), "info")
		return
	end
	local kind, id = Config.split(ref)
	local item = if kind == "item" then Catalog.get(id) else nil
	if kind == "animal" or (item and item.placeable) then
		if Window.isOpen() and not inventory then
			return -- a shop or a trade is not to be closed by a key
		end
		Window.close()
		if kind == "animal" then
			handlers.placeAnimal(id)
		else
			handlers.place(id)
		end
		return
	end
	local ask = REQUESTS[kind :: string]
	if ask then
		busy = true
		local ok = Net.call(ask(id)).ok
		busy = false
		if ok and inventory then
			Window.close()
		end
	end
end

local function mayUse(): boolean
	return HotbarShown.get() and not handlers.away() and not NamingScreen.isOpen()
end

local function useSlot(i: number)
	local ref = shown[i]
	if ref and not dragged and mayUse() then
		use(ref)
	end
end

-- The next tool in the bar, or empty hands past either end.
local function step(way: number)
	local refs, at = {}, 0
	for i = 1, limit do
		local tool = shown[i] and findTool(shown[i])
		if tool then
			table.insert(refs, tool)
			if tool.Parent == player.Character then
				at = #refs
			end
		end
	end
	put(refs[(at + way) % (#refs + 1)])
end

---------------------------------------------------------------------------
-- Dragging
---------------------------------------------------------------------------
-- The slot under a spot on the screen, or the nearest one when it is just beside the bar.
local function slotAt(at: Vector2): number?
	local best, bestD = nil, math.huge
	for i, slot in slots do
		local button = slot.button
		if button.Visible then
			local from, size = button.AbsolutePosition, button.AbsoluteSize
			if at.X >= from.X - REACH and at.X <= from.X + size.X + REACH and at.Y >= from.Y - REACH then
				local d = math.abs(at.X - (from.X + size.X / 2))
				if d < bestD then
					best, bestD = i, d
				end
			end
		end
	end
	return best
end

local function save()
	sending += 1
	Net.call("SetHotbar", { slots = saved })
	sending -= 1
	if sending == 0 then
		saved = State.current.hotbar -- what the server made of it, or still has
		refresh()
	end
end

local function moveGhost(at: Vector2)
	local d = dragged
	if d then
		local spot = (at - root.AbsolutePosition) / C.currentScale
		d.ghost.Position = UDim2.fromOffset(spot.X, spot.Y - (if d.touch then LIFT / C.currentScale else 0))
	end
end

local function picked(ref: string, at: Vector2, touch: boolean, fromList: boolean)
	hovered = nil
	local ghost = C.frame({
		Name = "Ghost",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Size = UDim2.fromOffset(SLOT, SLOT),
		ZIndex = 20,
		Parent = root,
	})
	Theme.woodSign(ghost, 12, "woodOn")
	Theme.padding(ghost, 5, 5, 5, 5)
	drawPicture(ref).Parent = ghost
	local scale = Instance.new("UIScale")
	scale.Scale = 0.7 / C.currentScale
	scale.Parent = ghost
	Theme.tween(scale, 0.14, { Scale = 1.1 / C.currentScale }, Enum.EasingStyle.Back)
	dragged = { ref = ref, ghost = ghost, touch = touch, fromSlot = not fromList, over = nil }
	moveGhost(at)
	refresh()
end

local function moved(at: Vector2)
	local d = dragged
	if not d then
		return
	end
	moveGhost(at)
	local over = slotAt(at)
	if over ~= d.over then
		local before = d.over
		d.over = over
		for _, i in { before or 0, over or 0 } do
			if slots[i] then
				paint(i)
			end
		end
	end
end

local function dropped(at: Vector2?)
	local d = dragged
	if not d then
		return
	end
	local to = at and slotAt(at)
	dragged = nil
	d.ghost:Destroy()
	-- Only a slot can be emptied: a card that is let go of beside the bar changes nothing.
	-- The hammer and a bucket aren't things of the inventory, so there is nowhere else for them.
	local kind, tool = Config.split(d.ref), findTool(d.ref)
	local stays = tool ~= nil and (kind == "hammer" or kind == "bucket")
	if not at or (to and shown[to] == d.ref) or (not to and (stays or not d.fromSlot)) then
		refresh()
		return
	end
	saved = HotbarSlots.drop(saved, shown, d.ref, to)
	refresh()
	-- Back in the inventory: it isn't in the backpack either, or it would keep a slot.
	if not to and tool then
		local ask = REQUESTS[kind :: string]
		task.spawn(Net.call, (ask("")), {})
	end
	save()
end

---------------------------------------------------------------------------
-- The inventory
---------------------------------------------------------------------------
local told = false

function Hotbar.openWith(): (number, () -> ())
	local foot = (HotbarShown.HEIGHT + BOTTOM) / C.currentScale
	local mine = { roomy = Window.room().Y - foot >= LOWEST_WINDOW }
	inventory = mine
	refreshSoon()
	-- Until they have done it once.
	if not told and State.received and next(saved) == nil and State.current.tutorial.step == "done" then
		told = true
		Notifications.show(
			if isTouch() then "Hold an item for a moment, then drag it down to a slot in your bar." else "Drag an item down to a slot in your bar. Its number key takes it out.",
			"info"
		)
	end
	return if mine.roomy then foot else 0, function()
		if inventory == mine then
			inventory = nil
			refreshSoon()
		end
	end
end

---------------------------------------------------------------------------
-- Start
---------------------------------------------------------------------------
local function chip(parent: Instance, name: string, props: { [string]: any }): (Frame, TextLabel)
	props.Name = name
	props.AutomaticSize = Enum.AutomaticSize.X
	props.Size = UDim2.fromOffset(0, 17)
	props.ZIndex = 5
	props.Parent = parent
	local frame = C.frame(props)
	Theme.paper(frame, 6)
	Theme.padding(frame, 0, 4, 0, 4)
	local text = C.label({
		Name = "Text",
		Text = "",
		FontFace = Theme.Fonts.bodyHeavy,
		TextSize = 15,
		TextColor3 = Theme.ButtonText,
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Center,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		ZIndex = 5,
		Parent = frame,
	})
	return frame, text
end

local function makeSlot(i: number): Slot
	local button = C.make("TextButton", {
		Name = "Slot" .. i,
		Text = "",
		AutoButtonColor = false,
		Selectable = false, -- a gamepad has its bumpers
		AnchorPoint = Vector2.new(0.5, 0.5),
		Size = UDim2.fromOffset(SLOT, SLOT),
		Visible = false,
		Parent = bar,
	})
	Theme.woodSign(button, 12)
	local scale = Instance.new("UIScale")
	scale.Parent = button
	local holder = C.frame({ Name = "Holder", Position = UDim2.fromOffset(5, 5), Size = UDim2.new(1, -10, 1, -10), Parent = button })
	local fade = C.frame({
		Name = "Fade",
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 0.35,
		BackgroundColor3 = Theme.Colors.paperInset,
		ZIndex = 4,
		Visible = false,
		Parent = holder,
	})
	Theme.corner(fade, 8)
	local _, number = chip(button, "Number", { Position = UDim2.fromOffset(2, 2) })
	number.Text = tostring(i)
	local count, countText = chip(button, "Count", { AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -2, 1, -2) })
	-- For the bucket: a glass on the right, over the number, that the water rises in.
	local gauge = C.frame({
		Name = "Gauge",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -5, 0, 5),
		Size = UDim2.fromOffset(9, 33),
		BackgroundTransparency = 0,
		BackgroundColor3 = Theme.Colors.paperTop,
		ZIndex = 5,
		Visible = false,
		Parent = button,
	})
	Theme.corner(gauge, 3)
	Theme.stroke(gauge, Theme.Colors.woodEdge, 1.5, 0)
	local level = C.frame({
		Name = "Level",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.fromScale(0, 1),
		Size = UDim2.fromScale(1, 0),
		BackgroundTransparency = 0,
		BackgroundColor3 = Theme.Colors.skyDark,
		ZIndex = 5,
		Parent = gauge,
	})
	Theme.corner(level, 3)
	button.Activated:Connect(function()
		if not ItemDrag.wasDrag() then
			useSlot(i)
		end
	end)
	button.MouseEnter:Connect(function()
		hovered = i
		setTip()
	end)
	button.MouseLeave:Connect(function()
		if hovered == i then
			hovered = nil
			setTip()
		end
	end)
	return { button = button, scale = scale, holder = holder, fade = fade, count = count, countText = countText, gauge = gauge, level = level }
end

function Hotbar.start(localPlayer: Player?, with: Handlers)
	player, handlers = localPlayer or Players.LocalPlayer, with
	StarterGui:SetCoreGuiEnabled(Enum.CoreGuiType.Backpack, false)
	Viewport.setGroupActive("hotbar", true) -- smooth edges
	gui, root = C.screen("FV_Hotbar", ORDER)
	bar = C.frame({ Name = "Bar", AnchorPoint = Vector2.new(0.5, 1), Active = true, Parent = root }) -- a click between two slots is not for what is behind
	barScale = Instance.new("UIScale")
	barScale.Parent = bar
	for i = 1, Config.SLOTS do
		slots[i] = makeSlot(i)
	end
	tip = C.woodPill("", { Name = "Tip", textSize = 16, AnchorPoint = Vector2.new(0.5, 1), ZIndex = 8, Parent = bar })
	tipText = tip:FindFirstChild("Text") :: TextLabel
	tip.Visible = false

	-- What is in the hand and in the backpack, which a respawn makes anew.
	local function watch(place: Instance)
		place.ChildAdded:Connect(refreshSoon)
		place.ChildRemoved:Connect(refreshSoon)
		refreshSoon()
	end
	player.CharacterAdded:Connect(watch)
	if player.Character then
		watch(player.Character)
	end
	player.ChildAdded:Connect(function(child)
		if child:IsA("Backpack") then
			watch(child)
		end
	end)
	local backpack = player:FindFirstChildOfClass("Backpack")
	if backpack then
		watch(backpack)
	end

	local function takeState()
		if sending == 0 then
			saved = State.current.hotbar
		end
		refreshSoon()
	end
	State.Changed:Connect(takeState)
	for _, name in { "BucketWater", "BucketCapacity" } do
		player:GetAttributeChangedSignal(name):Connect(paintWater)
	end
	saved = State.current.hotbar
	HotbarShown.Changed:Connect(refreshSoon)
	root:GetPropertyChangedSignal("AbsoluteSize"):Connect(refreshSoon)
	local since = 0
	RunService.Heartbeat:Connect(function(dt: number)
		since += dt
		if since > 0.1 then
			since = 0
			bar.Visible = barShown()
		end
	end)

	UserInputService.InputBegan:Connect(function(input, processed)
		if processed or UserInputService:GetFocusedTextBox() then
			return
		end
		local number = table.find(KEYS, input.KeyCode.Name)
		if number then
			useSlot(number)
		elseif (input.KeyCode == Enum.KeyCode.ButtonL1 or input.KeyCode == Enum.KeyCode.ButtonR1) and mayUse() then
			step(if input.KeyCode == Enum.KeyCode.ButtonR1 then 1 else -1)
		end
	end)
	ItemDrag.start({
		may = mayUse,
		picked = picked,
		moved = moved,
		dropped = dropped,
	})
	refreshSoon()
end

return Hotbar
