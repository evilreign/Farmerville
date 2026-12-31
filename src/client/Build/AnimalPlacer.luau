-- Puts an animal from the bag onto your farm: a see-through preview follows
-- the cursor and flashes softly green or red (SpotGlow), a bar says whether the
-- spot is fenced in, and a spot that isn't, or whose fence is too weak, asks first,
-- because the animal can run away. The server also looks at the spot as you aim, so
-- the bar says beforehand when the animal doesn't fit there.
--   AnimalPlacer.start(uid)   uid of an AnimalRecord that is in the bag
--   AnimalPlacer.stop()
--   AnimalPlacer.active       boolean
--   AnimalPlacer.aim()        where the animal would go now, if it can
--
-- Click to place, R / Shift+R / Q / E to turn (E only with no prompt in reach), X / Esc / right-click to cancel.
-- On a gamepad it stands where the middle of the screen points: RT places, LB and RB turn
-- (held, smoothly), B cancels.
-- On touch screens it stands where the middle of the screen points while you walk and look around,
-- a finger on it drags it somewhere else on the screen, and buttons turn, place and cancel.
local CollectionService = game:GetService("CollectionService")
local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Fingers = require(script.Parent.Fingers)
local Placement = require(script.Parent.Placement)
local Overlay = require(script.Parent.Overlay)
local PadAim = require(script.Parent.PadAim)
local BuildLayout = require(script.Parent.BuildLayout)
local BuildUI = require(script.Parent.BuildUI)
local Prompts = require(script.Parent.Prompts)
local SpotGlow = require(script.Parent.SpotGlow)
local State = require(script.Parent.Parent.State)
local Net = require(script.Parent.Parent.Net)
local Maid = require(script.Parent.Parent.Maid)
local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.UI.Theme)
local C = require(script.Parent.Parent.UI.Components)
local Notifications = require(script.Parent.Parent.UI.Notifications)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)
local AnimalNav = require(Shared.AnimalNav)
local FarmPens = require(Shared.FarmPens)
local Catalog = require(Shared.Config.Catalog)
local Feed = require(Shared.Config.Feed)
local Progression = require(Shared.Config.Progression)

local AnimalPlacer = {}
AnimalPlacer.active = false

local ASK_SECONDS = 0.25 -- between two questions about the spot

local PAD_ACTION = "FV_AnimalPad"
local PAD_TURNS: { [string]: number } = { ButtonL1 = 1, ButtonR1 = -1, DPadLeft = 1, DPadRight = -1 }
local TURN_HOLD, TURN_SPEED = 0.2, 90 -- a longer press turns smoothly, this many degrees a second

local Colors = Theme.Colors
local Fonts = Theme.Fonts

local session: any = nil

local function findRecord(uid: string): AnimalInfo.AnimalRecord?
	for _, rec in State.current.animals do
		if rec.uid == uid then
			return rec
		end
	end
	return nil
end

-- The player's barn as FarmPens wants it, plot-local.
local function barnOf(plotCF: CFrame): (any, any)
	local plot = State.plotModel()
	local barn = plot and plot:FindFirstChild("Barn")
	local tier = barn and Progression.BARN_TIERS[barn:GetAttribute("BarnTier")]
	if not barn or not barn:IsA("Model") or not tier then
		return nil, nil
	end
	local rel = plotCF:ToObjectSpace(barn:GetPivot())
	local look = rel.LookVector
	return { x = rel.X, z = rel.Z, yaw = math.atan2(-look.X, -look.Z) }, tier
end

-- Where the pointer meets a barn's loft floor, if that is the first thing it
-- meets.
local function loftPoint(ray: Ray, ghost: Instance): Vector3?
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	local skip: { Instance } = { ghost }
	local character = Players.LocalPlayer.Character
	if character then
		table.insert(skip, character)
	end
	for _, m in CollectionService:GetTagged("FV_Animal") do
		table.insert(skip, m)
	end
	params.FilterDescendantsInstances = skip
	local hit = workspace:Raycast(ray.Origin, ray.Direction.Unit * 600, params)
	-- The loft's floorboards lie on the tagged deck, so look just under the hit.
	local floorY = hit and hit.Normal.Y > 0.5 and AnimalNav.upperFloor(hit.Position.X, hit.Position.Z, hit.Position.Y)
	if hit and floorY and math.abs(floorY - hit.Position.Y) < 0.6 then
		return Vector3.new(hit.Position.X, floorY, hit.Position.Z)
	end
	return nil
end

-- The pens on the player's plot, the barn included, in plot-local space.
local function pensOn(plotCF: CFrame): any
	local segments = {}
	local plot = State.plotModel()
	local items = plot and plot:FindFirstChild("Items")
	for _, model in (if items then items:GetChildren() else {}) do
		local length = model:GetAttribute("FenceLength")
		if model:IsA("Model") and type(length) == "number" then
			local rel = plotCF:ToObjectSpace(model:GetPivot())
			local a, b = rel * Vector3.new(-length / 2, 0, 0), rel * Vector3.new(length / 2, 0, 0)
			local item = Catalog.get(tostring(model:GetAttribute("ItemId")))
			local tier = if item and item.stats then item.stats.tier else nil
			table.insert(segments, { id = model, a = Vector2.new(a.X, a.Z), b = Vector2.new(b.X, b.Z), tier = tier })
		end
	end
	return FarmPens.build(segments, barnOf(plotCF))
end

function AnimalPlacer.stop()
	local s = session
	if not s then
		return
	end
	session = nil
	AnimalPlacer.active = false
	Overlay.hide()
	s.maid:clean()
end

local send: (confirmed: boolean, weak: boolean?) -> ()

-- "No fence here!" with the choice to go ahead. `weak`: the name of the fence that is
-- there, when it can't hold this animal.
-- The 10 minutes in its texts are FarmAnimalService.STRAY_SECONDS.
local function warnUnsafe(weak: string?)
	local s = session
	local maid = Maid.new()
	s.warning = maid
	s.maid:give(maid)
	local function closeWarning()
		maid:clean()
		if session == s then
			s.warning = nil
			s.closeWarning = nil
		end
	end
	s.closeWarning = closeWarning
	local gui, root = C.screen("FV_AnimalWarning", 40, true)
	C.freeMouse(root)
	maid:give(gui)
	C.make("TextButton", {
		Name = "Dim",
		Text = "",
		AutoButtonColor = false,
		BackgroundColor3 = Colors.dim,
		BackgroundTransparency = 0.5,
		Size = UDim2.fromScale(1, 1),
		Parent = root,
	})
	local _, body = C.panel({
		Name = "Warning",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(500, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		style = "board",
		sign = if weak then "This fence is too weak!" else "This spot isn't fenced in!",
		onClose = closeWarning,
		ZIndex = 2,
		Parent = root,
	})
	Theme.list(body, Enum.FillDirection.Vertical, 14)
	C.label({
		Text = if weak then string.format(
			"A %s can't hold %s. It can walk out and run away. Catch it within 10 minutes, or it's gone for good. It needs a %s.",
			weak,
			s.record.name,
			Catalog.fenceNeed(AnimalInfo.speciesOf(s.record.variant))
		) else string.format(
			"Animals can run away if they're not enclosed, so you could lose %s! If it leaves your land, catch it within 10 minutes, or it's gone for good.",
			s.record.name
		),
		FontFace = Fonts.bodyBold,
		TextSize = 18,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = true,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = 2,
		Parent = body,
	})
	local row = C.frame({ Name = "Buttons", Size = UDim2.new(1, 0, 0, 50), LayoutOrder = 3, Parent = body })
	Theme.list(row, Enum.FillDirection.Horizontal, 12)
	local another = C.button({ text = "Pick another spot", style = "gold", art = true, font = Fonts.western, Size = UDim2.new(0.5, -6, 1, 0), LayoutOrder = 1, Parent = row, onClick = closeWarning })
	C.button({
		text = "Place anyway",
		style = "danger",
		art = true,
		font = Fonts.western,
		Size = UDim2.new(0.5, -6, 1, 0),
		LayoutOrder = 2,
		Parent = row,
		onClick = function()
			closeWarning()
			send(true, weak ~= nil)
		end,
	})
	if s.pad then
		GuiService.SelectedObject = another
		maid:give(PadAim.letGo)
	end
end

send = function(confirmed: boolean, weak: boolean?)
	local s = session
	if not s or s.busy or not s.cf then
		return
	end
	if not s.valid then
		Notifications.show("Animals can only live on land you've bought (the glowing border).", "error")
		return
	end
	s.busy = true
	local result = Net.call("PlaceAnimal", { uid = s.record.uid, cframe = s.cf, confirmed = confirmed })
	if session ~= s then
		return
	end
	s.busy = false
	if not result.ok then
		return
	end
	if result.needsConfirm then
		warnUnsafe(result.weak)
		return
	end
	if weak then
		Notifications.show(s.record.name .. " is on your farm, but it can walk out of that fence!", "info")
	else
		Notifications.show(s.record.name .. " is on your farm! Click it to see how it's doing.", "success")
	end
	AnimalPlacer.stop()
end

local function buildBar(s: any)
	local gui, root = C.screen("FV_AnimalPlacer", 16)
	C.freeMouse(root)
	s.maid:give(gui)
	local bar, body = C.panel({
		Name = "Bar",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -20),
		Size = UDim2.fromOffset(660, 104),
		style = "board",
		Parent = root,
	})
	C.label({
		Text = string.format("Placing %s  ·  needs %s", s.record.name, Util.sqFt(AnimalInfo.derive(s.record.variant, s.record.size).space)),
		FontFace = Fonts.western,
		TextSize = 18,
		TextColor3 = Colors.woodText,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, -220, 0, 26),
		Parent = body,
	})
	s.status = C.label({
		Name = "Status",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		Position = UDim2.fromOffset(0, 27),
		Size = UDim2.new(1, -220, 0, 22),
		Parent = body,
	})
	-- On a gamepad the keys stand on top of the board.
	local keys = C.frame({ Name = "Keys", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -132), Size = UDim2.fromOffset(660, 34), Visible = false, Parent = root })
	Theme.list(keys, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Center)
	for i, pair in { { "RT", "Place" }, { "RB", "Turn" }, { "B", "Cancel" } } do
		BuildUI.keySign(pair[1], pair[2], keys, i)
	end
	local buttons = C.frame({ Name = "Buttons", AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.fromScale(1, 0.5), Size = UDim2.fromOffset(206, 44), Parent = body })
	Theme.list(buttons, Enum.FillDirection.Horizontal, 8)
	s.keys = keys
	-- On a touch screen big buttons for a thumb take their place, as in build mode.
	s.touchControls = BuildUI.touchControls(root, {
		onTurn = function(way: number)
			-- The end of a long press is no tap.
			if not (s.turn and s.turn.last) and os.clock() - s.turnedAt > 0.3 then
				s.turn = nil
				s.yaw += way * 15
			end
		end,
		onTurnHeld = function(way: number, input: InputObject)
			s.turnedAt = -1
			s.turn = { key = input, way = way, since = os.clock(), last = nil }
		end,
		onCancel = AnimalPlacer.stop,
		onConfirm = function()
			send(false)
		end,
	})
	s.arrange = function()
		local touch = s.touch == true
		s.touchControls.Visible, buttons.Visible = touch, not touch
		local size = gui.AbsoluteSize / C.currentScale
		if size.Y > 1 then
			local layout = BuildLayout.place(size.X, size.Y, C.currentScale, touch)
			s.touchControls.Position = UDim2.new(1, -16, 1, -layout.controls)
			-- On a phone held upright the thumbstick and the jump button are under it.
			bar.Position = UDim2.new(0.5, 0, 1, -(if touch and size.X < size.Y then layout.bottom else 20))
		end
	end
	s.maid:give(gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(s.arrange))
	s.arrange()
	C.button({ text = "Cancel", style = "wood", art = true, font = Fonts.western, Size = UDim2.fromOffset(99, 44), textSize = 16, LayoutOrder = 1, Parent = buttons, onClick = AnimalPlacer.stop })
	C.button({
		text = "Place",
		style = "gold",
		art = true,
		font = Fonts.western,
		Size = UDim2.fromOffset(99, 44),
		textSize = 16,
		LayoutOrder = 2,
		Parent = buttons,
		onClick = function()
			send(false)
		end,
	})
end

-- Has the ghost moved or turned since the server looked at it?
local function sameSpot(a: CFrame?, b: CFrame?): boolean
	return a ~= nil and b ~= nil and (a.Position - b.Position).Magnitude < 0.05 and a.LookVector:Dot(b.LookVector) > 0.9999
end

-- Asks the server whether the animal fits where the ghost is, one question at a
-- time. s.problem is its answer for the spot s.asked.
local function askFit(s: any)
	if s.asking or os.clock() < s.nextAsk or sameSpot(s.cf, s.asked) then
		return
	end
	s.asking = true
	s.nextAsk = os.clock() + ASK_SECONDS
	local cf = s.cf
	task.spawn(function()
		local result = Net.request("PlaceAnimal", { uid = s.record.uid, cframe = cf, check = true })
		s.asking = false
		if result.ok then
			s.asked = cf
			s.problem = result.problem
		end
	end)
end

-- `now`: the answer for input that says nothing, such as a phone's tilt sensor.
local function isTouch(now: boolean?): boolean
	local kind = UserInputService:GetLastInputType()
	if kind == Enum.UserInputType.Touch then
		return true
	elseif kind == Enum.UserInputType.Keyboard or string.find(kind.Name, "^Mouse") or string.find(kind.Name, "^Gamepad") then
		return UserInputService.TouchEnabled and not UserInputService.MouseEnabled
	end
	return now == true
end

local function update()
	local s = session
	if not s or s.warning or s.busy then
		return
	end
	local ray
	s.pad = PadAim.isOn(s.pad)
	local touch = not s.pad and isTouch(s.touch)
	if s.touch ~= touch then
		s.touch, s.at = touch, nil
		s.arrange()
	end
	s.keys.Visible = s.pad
	local turn, clock = s.turn, os.clock()
	if turn and (turn.last or clock - turn.since >= TURN_HOLD) then
		s.yaw += turn.way * TURN_SPEED * math.min(clock - (turn.last or clock), 0.1)
		turn.last = clock
	end
	if s.pad or s.touch then
		ray = PadAim.ray(s.groundY, { s.ghost }, s.at and s.at * workspace.CurrentCamera.ViewportSize)
	else
		ray = Placement.screenRay(UserInputService:GetMouseLocation(), true)
	end
	local point = ray and Placement.rayPlane(ray, s.groundY)
	if not point then
		return
	end
	-- Pointing at the barn's loft floor (seen from inside the barn) puts it
	-- up there; anything else in front of the loft wins.
	local loft = ray and loftPoint(ray, s.ghost)
	if loft then
		point = loft
	else
		point = Vector3.new(point.X, AnimalNav.ground(point.X, point.Z, point.Y), point.Z)
	end
	s.cf = Placement.makeCFrame(point, s.yaw, s.plotCF)
	s.ghost:PivotTo(s.cf)

	local now = os.clock()
	if now >= s.nextGraph then
		s.nextGraph = now + 1
		s.pens = pensOn(s.plotCF)
	end
	local p = s.plotCF:PointToObjectSpace(point)
	local half = State.landSize() / 2
	s.valid = math.abs(p.X) <= half and math.abs(p.Z) <= half
	local pen = if s.valid then FarmPens.at(s.pens, p.X, p.Z, loft ~= nil) else nil
	local fenced = pen ~= nil
	local indoors = pen ~= nil and pen.inside
	local weak = false
	if pen and not indoors then
		weak = FarmPens.strengthAt(s.pens, p.X, p.Z) < Feed.tierOfSpecies(AnimalInfo.speciesOf(s.record.variant))
	end
	local safe = fenced and not weak
	if s.valid then
		askFit(s)
	end
	-- The last answer stays up while the next one is on its way.
	local problem: string? = if s.valid then s.problem else "Outside your land"
	s.glow.step(s.cf, if problem then Placement.INVALID_COLOR elseif safe then Placement.VALID_COLOR else Colors.gold, now)
	s.status.Text = if problem then problem elseif indoors and loft then "Up in the barn's loft" elseif indoors then "In the barn" elseif weak then "Too weak: needs " .. Catalog.fenceFor(AnimalInfo.speciesOf(s.record.variant)).name elseif fenced then "Fenced in" else "Not fenced in: it can run away!"
	s.status.TextColor3 = if safe and not problem then Colors.woodGood else Colors.woodBad
end

function AnimalPlacer.aim(): Vector3?
	local s = session
	return if s and s.valid and not s.problem and s.cf then s.cf.Position else nil
end

function AnimalPlacer.start(uid: string)
	AnimalPlacer.stop()
	local record = findRecord(uid)
	if not record or record.placed then
		return
	end
	local plotCF = Placement.plotFrame(State.current.plotId)
	if not plotCF then
		Notifications.show("You need a farm to put animals on.", "info")
		return
	end
	local model = Animals.build(record.variant, record.size, record.finish)
	if not model then
		Notifications.show("This animal's model hasn't been imported yet.", "error")
		return
	end
	local ghost, highlight = Placement.makeGhost(model)
	local maid = Maid.new()
	maid:give(ghost)
	local size = Placement.modelSize(ghost)
	local glow = SpotGlow.new(highlight, size)
	maid:give(glow.destroy)
	local s = {
		maid = maid,
		record = record,
		plotCF = plotCF,
		groundY = Placement.groundY(State.plotModel(), plotCF),
		ghost = ghost,
		glow = glow,
		yaw = 0,
		cf = nil,
		valid = false,
		busy = false,
		asking = false,
		nextAsk = 0,
		asked = nil,
		problem = nil,
		graph = nil,
		nextGraph = 0,
		pad = PadAim.isOn(),
		touch = isTouch(UserInputService.TouchEnabled and not UserInputService.MouseEnabled),
		at = nil, -- where a finger has dragged it, as a part of the viewport's size. nil: the middle
		size = size,
		turnedAt = -1,
		turn = nil,
	} :: any
	session = s
	AnimalPlacer.active = true
	buildBar(s)
	Overlay.show(plotCF, State.landSize(), s.groundY)
	maid:give(RunService.RenderStepped:Connect(update))

	local mouseDown: Vector2? = nil
	local rightDown: Vector2? = nil
	maid:give(UserInputService.InputBegan:Connect(function(input, processed)
		if input.UserInputType == Enum.UserInputType.MouseButton1 then
			mouseDown = if processed then nil else UserInputService:GetMouseLocation()
		elseif input.UserInputType == Enum.UserInputType.MouseButton2 then
			rightDown = UserInputService:GetMouseLocation()
		elseif not processed and input.UserInputType == Enum.UserInputType.Keyboard then
			local key = input.KeyCode
			local shift = UserInputService:IsKeyDown(Enum.KeyCode.LeftShift)
			if key == Enum.KeyCode.R then
				s.yaw += if shift then -15 else 15
			elseif key == Enum.KeyCode.Q then
				s.yaw -= 90
			elseif key == Enum.KeyCode.E then
				if not Prompts.inReach() then
					s.yaw += 90
				end
			elseif key == Enum.KeyCode.X or key == Enum.KeyCode.Escape then
				AnimalPlacer.stop()
			end
		end
	end))
	maid:give(UserInputService.InputEnded:Connect(function(input)
		local up = UserInputService:GetMouseLocation()
		if s.turn and s.turn.key == input then -- a turn button of the screen
			s.turnedAt = if s.turn.last then os.clock() else -1
			s.turn = nil
		end
		if input.UserInputType == Enum.UserInputType.MouseButton1 then
			local down = mouseDown
			mouseDown = nil
			if down and (up - down).Magnitude <= 8 and not s.warning then
				send(false)
			end
		elseif input.UserInputType == Enum.UserInputType.MouseButton2 then
			-- a quick right-click, not a camera drag
			local down = rightDown
			rightDown = nil
			if down and (up - down).Magnitude <= 6 and not s.warning then
				AnimalPlacer.stop()
			end
		end
	end))
	if s.pad then
		PadAim.letGo() -- of the button it was picked with
	end
	ContextActionService:BindActionAtPriority(PAD_ACTION, function(_, state: Enum.UserInputState, input: InputObject)
		local key = input.KeyCode
		local turn = s.turn
		if turn and turn.key == key and state ~= Enum.UserInputState.Begin then
			s.turn = nil
			if not turn.last then
				s.yaw += turn.way * 15
			end
		end
		if session ~= s or GuiService.MenuIsOpen or (GuiService.SelectedObject and key ~= Enum.KeyCode.ButtonB) then
			return Enum.ContextActionResult.Pass
		elseif state ~= Enum.UserInputState.Begin then
			return Enum.ContextActionResult.Sink
		end
		s.pad = true
		if key == Enum.KeyCode.ButtonB then
			if s.closeWarning then
				s.closeWarning()
			elseif GuiService.SelectedObject then
				PadAim.letGo()
			else
				AnimalPlacer.stop()
			end
		elseif s.warning then
			return Enum.ContextActionResult.Sink
		elseif key == Enum.KeyCode.ButtonR2 then
			task.spawn(send, false)
		else
			s.turn = { key = key, way = PAD_TURNS[key.Name], since = os.clock(), last = nil }
		end
		return Enum.ContextActionResult.Sink
	end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.ButtonR2, Enum.KeyCode.ButtonB, Enum.KeyCode.ButtonL1, Enum.KeyCode.ButtonR1, Enum.KeyCode.DPadLeft, Enum.KeyCode.DPadRight)
	maid:give(function()
		ContextActionService:UnbindAction(PAD_ACTION)
	end)
	-- A finger on it drags it along. The rest of the screen is for walking and looking around.
	maid:give(Fingers.watch("FV_AnimalDrag", {
		grab = function(at, onStick)
			return if session == s and s.cf and not s.warning and not s.busy and Fingers.onHeld(at, onStick, s.cf, s.size) then {} else nil
		end,
		carry = function(held, from, at)
			local camera = workspace.CurrentCamera
			if session ~= s or s.warning or s.busy or not camera then
				return
			end
			if not held.offset then
				local foot = camera:WorldToScreenPoint(s.cf.Position)
				held.offset = if foot.Z > 0 then Vector2.new(foot.X, foot.Y) - from else Vector2.zero
			end
			s.at = (at + held.offset + Placement.guiInset()) / camera.ViewportSize
		end,
		release = function() end,
		tap = function() end,
	}))
	-- Moved to another plot, or the animal went out some other way.
	maid:give(State.Changed:Connect(function()
		local rec = findRecord(uid)
		if session == s and not s.busy and (not rec or rec.placed or Placement.plotFrame(State.current.plotId) ~= plotCF) then
			AnimalPlacer.stop()
		end
	end))
end

return AnimalPlacer
