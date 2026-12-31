-- Build mode: place, move, rotate and store items (and the barn) on your own plot.
--   BuildMode.toggle()
--   BuildMode.enter(itemId?)    optionally with an item selected for placing
--   BuildMode.edit(model, plot, viewportPosition) -> boolean   opens with a placed item of
--                               your own selected; false if this one can't be
--   BuildMode.exit()
--   BuildMode.active            boolean
--   BuildMode.isHome()          is the player near their own farm?
--   BuildMode.Changed           Signal(active)
--   BuildMode.onClick           fn(viewportPosition, hit: BasePart?, touch) -> boolean, set by App:
--                               looks at a click before anything is selected. True: it was
--                               for something else, such as an animal
--   BuildMode.onStart           fn(), set by the training minigames: build mode is about to start
--   BuildMode.onHelp            fn(), set by the build lesson: the "?" button
--   BuildMode.setHelpShown(on)  whether that button is there; it isn't at first
--   BuildMode.startPractice(inventory) -> Practice   until stopPractice() or the end of build
--                               mode, only practice things can be placed and touched, and
--                               nothing goes to the server
--   BuildMode.stopPractice(), BuildMode.selectPractice(model?)
--
-- Controls (PC): click place / select, R +15deg, Shift+R or T -15deg, Q / E 90deg,
-- G snap on / off, press an item and drag to move it, X / Esc / right-click cancel, Delete store,
-- M move selected, Enter confirm, Shift (fences) free angle.
--
-- Controls (gamepad): what is in the middle of the screen counts, and what you hold follows it
-- while you walk and look around. RT place / select, LB and RB (or D-pad left and right) turn,
-- D-pad up and down take the previous / next item, LT snap, B cancel and then leave. A selected
-- item: RT move, LT move all, Y store, right stick pressed store all, X gate.
--
-- Controls (touch): tap an item to select it, or press it and drag it straight away. What you
-- place or move stands where the middle of the screen points while you walk and look around,
-- until the check button. A finger on it drags it somewhere else on the screen.
--
-- Grounding: every model's pivot is its base (Build.root), so ghosts are
-- pivoted straight onto the surface found by Placement.groundPoint (the
-- placement raycast, then a downward probe at the snapped XZ). Moving an
-- item or the barn re-grounds it under the cursor; the CFrame sent to the
-- server is exactly the ghost's base CFrame.
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Placement = require(script.Parent.Placement)
local Overlay = require(script.Parent.Overlay)
local FenceTool = require(script.Parent.FenceTool)
local Fingers = require(script.Parent.Fingers)
local PadAim = require(script.Parent.PadAim)
local PenMove = require(script.Parent.PenMove)
local BuildUI = require(script.Parent.BuildUI)
local Practice = require(script.Parent.Practice)
local Prompts = require(script.Parent.Prompts)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Signal = require(script.Parent.Parent.Signal)
local Maid = require(script.Parent.Parent.Maid)
local Context = require(script.Parent.Parent.Context)
local Theme = require(script.Parent.Parent.UI.Theme)
local C = require(script.Parent.Parent.UI.Components)
local Notifications = require(script.Parent.Parent.UI.Notifications)
local HotbarShown = require(script.Parent.Parent.UI.HotbarShown)
local Bubble = require(script.Parent.Parent.UI.Bubble)
local EnclosurePopup = require(script.Parent.Parent.UI.EnclosurePopup)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local BarnWalls = require(Shared.BarnWalls)
local Catalog = require(Shared.Config.Catalog)
local Places = require(Shared.Config.Places)
local Progression = require(Shared.Config.Progression)
local Models = require(Shared.Models)
local PathLayers = require(Shared.PathLayers)
local PenGroup = require(Shared.PenGroup)
local Well = require(Shared.Models.Well)
local UIArt = require(Shared.Config.UIArt)

local BuildMode = {}
BuildMode.active = false
BuildMode.Changed = Signal.new()
BuildMode.onClick = nil :: ((Vector2, BasePart?, boolean) -> boolean)?
BuildMode.onStart = nil :: (() -> ())?
BuildMode.onHelp = nil :: (() -> ())?

local SNAP_ON, SNAP_OFF = 4, 0.25 -- studs
local CLICK_SLOP = 8 -- pixels the mouse may move in a click; further is a drag
local DRAG_START = 1 -- studs an item has to be dragged before it leaves its place

local DRAG_ACTION = "FV_BuildDrag"
local PAD_ACTION = "FV_BuildPad"
local PAD_TURNS: { [string]: number } = { ButtonL1 = 1, ButtonR1 = -1, DPadLeft = 1, DPadRight = -1 }
local PAD_ACTIONS: { [string]: string } = { ButtonL2 = "LT", ButtonY = "Y", ButtonX = "X", ButtonR3 = "R3" } -- for the selected item
local NEAR = { 12, 24 } -- pixels a tap may miss an item by
local NEAR_PATH = { 12 } -- the same when it did hit a path
local QUICK_SIZE = 14 -- studs: a finger drags bigger things only once they are selected

-- Turning: a short press is one step, holding turns on until it is let go.
local TURN_HOLD = 0.2 -- seconds a press may take and still be a short one
local TURN_SPEED = 90 -- degrees a second
local TURN_GRID = 15 -- degrees: the smallest step
local TURN_REPEAT = 0.15 -- seconds between two of those, for what only turns in steps

local snaps = { fence = false, other = true } -- fences have their own; kept when build mode closes
local placingCurved = false -- too

local BARN_STAYS = "The barn can't be moved."
local HOME_RANGE = 260 -- studs from the middle of your plot
local HOME_AGAIN = 245 -- and this near to be back, so that it doesn't go to and fro at the edge
local NOT_HERE = { sign = "Only on your own farm", notice = "You can only place it on your own farm. Press My Farm to go home." }

local session: any = nil

local function notify(message: string, kind: string?)
	Notifications.show(message, kind or "info")
end

-- `now` is the answer for input that says nothing, such as a phone's tilt sensor.
local function lastInputIsTouch(now: boolean?): boolean
	local ok, kind = pcall(function()
		return UserInputService:GetLastInputType()
	end)
	if ok and kind == Enum.UserInputType.Touch then
		return true
	end
	local onlyTouch = UserInputService.TouchEnabled and not UserInputService.MouseEnabled
	local name = if ok then kind.Name else ""
	if name == "Keyboard" or string.find(name, "^Gamepad") then
		return false
	elseif string.find(name, "^Mouse") then
		return onlyTouch
	end
	return if now == nil then onlyTouch else now
end

local function shiftDown(): boolean
	local ok, down = pcall(function()
		return UserInputService:IsKeyDown(Enum.KeyCode.LeftShift) or UserInputService:IsKeyDown(Enum.KeyCode.RightShift)
	end)
	return ok and down == true
end

-- The barn, while it can't be moved.
local function isFixed(model: Model): boolean
	return model:GetAttribute("Uid") == "barn" and not Progression.BARN_MOVES
end

---------------------------------------------------------------------------
-- Session helpers
---------------------------------------------------------------------------
-- Which of the two switches the Snap button is: that of the thing in hand or selected, and with
-- neither that of the tab.
local function snapKind(): string
	local s = session
	local model = (s.moving and s.moving.model) or (s.selected and s.selected.model)
	if model then
		return if Placement.isFence(model) then "fence" else "other"
	end
	local item = s.itemId and Catalog.get(s.itemId)
	if item then
		return if item.category == "Fence" then "fence" else "other"
	end
	return if s.ui and s.ui.group == "Fence" then "fence" else "other"
end

local function snapOn(): boolean
	return snaps[snapKind()]
end

local function snapStep(): number
	return if snapOn() then SNAP_ON else SNAP_OFF
end

local function turnStep(): number
	return if snapOn() then 90 else 15
end

-- How near a fence's end has to be to another one to join it, when it is moved or turned.
local function joinReach(): number
	return (if session.touchMode then 3 else 2) - (if snapOn() then 0 else 1)
end

local function showSnap()
	local s = session
	local on = snapOn()
	if s.snapShown ~= on then
		s.snapShown = on
		s.ui:setSnap(on)
	end
end

-- The player's bag and the server, or what stands in for them during the lesson.
local function countOf(itemId: string): number
	local practice = session and session.practice
	return if practice then practice:count(itemId) else State.count(itemId)
end

local function call(name: string, payload: any): any
	local s = session
	local practice = s and s.practice
	if not practice then
		return Net.call(name, payload)
	end
	local result = practice:call(name, payload)
	s.ui:refreshSlots()
	return result
end

-- For the lesson: the player did this.
local function did(what: string)
	local practice = session and session.practice
	if practice then
		practice:note(what)
	end
end

-- Not a thing to touch now: during practice, the player's own, and from too far off everything.
local function isOff(model: Model): boolean
	local practice = session.practice
	return session.away or (practice ~= nil and not practice:owns(model))
end

-- What a click goes through: during practice, everything of the player's own.
local function outOfReach(): { Instance }?
	local s = session
	if not s.practice or not s.plotModel then
		return nil
	end
	local list = { s.plotModel:FindFirstChild("Barn") }
	local wanted = s.practice.wanted
	local items = s.plotModel:FindFirstChild("Items")
	for _, model in if items then items:GetChildren() else {} do
		-- What the lesson asks for can also be picked through something that stands before it.
		if isOff(model) or (wanted and wanted.Parent and model ~= wanted) then
			table.insert(list, model)
		end
	end
	return list
end

local function itemsFolder(): Instance?
	local plot = State.plotModel()
	return plot and plot:FindFirstChild("Items")
end

-- Your barn or your items. Nil while the farm isn't there, as it is too far off.
local function onPlot(name: string): Instance?
	local plot = session.plotModel
	return plot and plot:FindFirstChild(name)
end

local function refreshPlot()
	local s = session
	if not s then
		return
	end
	local plot = State.plotModel()
	s.plotModel = plot
	s.groundY = Placement.groundY(plot, s.plotCF)
	s.landSize = State.landSize()
	if s.fence then
		s.fence.ctx.groundY = s.groundY
	end
	Overlay.show(s.plotCF, s.landSize, s.groundY)
end

-- Something is in the hand now. The button it was picked with lets go of the gamepad.
local function showHeld(mode: string, itemId: string?)
	local s = session
	s.ui:setMode(mode, itemId)
	if s.padMode then
		PadAim.letGo()
	end
end

local function clearGhost()
	local s = session
	if s.ghost then
		s.ghost:Destroy()
	end
	s.ghost = nil
	s.ghostHighlight = nil
	s.ghostSize = nil
	s.ghostSign = nil
	s.lastCF = nil
	s.turn = nil
	s.refusal = nil
	s.valid = false
end

-- Once each time you play: a finger now moves the item, not the camera.
local told = false
local toldAway = false
local function tellFingers()
	if not told and not session.practice then -- the lesson says it itself
		told = true
		notify("Walk and look around to move it, or drag it with a finger.")
	end
end

-- On touch screens what you hold stands where the middle of the screen points, or where a
-- finger has dragged it on the screen: `aimPoint`, as a part of the viewport's size.
local function dropAim()
	local s = session
	s.drag = nil
	s.aimPoint = nil
end

-- shown: only to look at, so not see-through.
local function setGhost(model: Model?, shown: boolean?)
	clearGhost()
	if not model then
		return
	end
	local s = session
	local ghost, highlight = Placement.makeGhost(model, shown)
	s.ghost = ghost
	s.ghostHighlight = highlight
	s.ghostSize = Placement.modelSize(ghost)
	-- start out of sight until the first update positions it
	ghost:PivotTo(CFrame.new(0, -500, 0))
end

-- Says over the thing you hold why it can't stand there (nil: it can).
local function showRefusal(text: string?)
	local s = session
	if text and not s.ghostSign then
		local gui = Instance.new("BillboardGui")
		gui.Name = "Refusal"
		gui.Size = UDim2.fromOffset(320, 60)
		gui.StudsOffsetWorldSpace = Vector3.new(0, s.ghostSize.Y / 2 + 2, 0)
		gui.AlwaysOnTop = true
		gui.LightInfluence = 0
		gui.MaxDistance = 600
		gui.Adornee = s.ghost.PrimaryPart
		local bubble = Bubble.create({
			text = text,
			kind = "error",
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 1, -4),
			Parent = gui,
		})
		gui.Parent = s.ghost
		s.ghostSign = { gui = gui, setText = bubble.setText }
	end
	if s.ghostSign then
		s.ghostSign.gui.Enabled = text ~= nil
		if text then
			s.ghostSign.setText(text)
		end
	end
end

local function destroyFence()
	local s = session
	if s.fence then
		s.fence:destroy()
		s.fence = nil
	end
end

local function hideActionBar()
	local s = session
	if s.actionBar then
		s.actionBar:Destroy()
		s.actionBar = nil
	end
	for _, box in s.groupBoxes do
		box:Destroy()
	end
	table.clear(s.groupBoxes)
	s.ui:setActions(nil)
end

local function deselect()
	local s = session
	if not s then
		return
	end
	s.selected = nil
	s.selectHighlight.Enabled = false
	hideActionBar()
end

local deselectAndMode: (string) -> ()

---------------------------------------------------------------------------
-- Actions on placed items
---------------------------------------------------------------------------
local function modelYaw(model: Model): number
	return Placement.yawOf(model:GetPivot(), session.plotCF)
end

-- Fences and paths turn in steps only: at any other angle they don't meet the ones beside them.
local function inSteps(model: Model): boolean
	return Placement.isFence(model) or PathLayers.isPath(model:GetAttribute("ItemId") or "")
end

-- How far one step of `degrees` turns a thing that stands at `yaw`. After it was turned freely, a
-- step goes to the next straight angle, so that it can be brought in line again.
local function stepFrom(yaw: number, degrees: number): number
	if math.abs(yaw / TURN_GRID - math.round(yaw / TURN_GRID)) * TURN_GRID < 0.01 then
		return degrees
	end
	return math.ceil(yaw / degrees) * degrees - yaw
end

local function rotateSelected(degrees: number)
	local s = session
	local sel = s.selected
	if not sel or not sel.model.Parent or s.busy then
		return
	end
	if sel.uid == "barn" then
		notify("The barn always faces your gate, so it can be moved but not turned.", "info")
		return
	end
	local model: Model = sel.model
	local pivot = model:GetPivot()
	local turn = if inSteps(model) then degrees else stepFrom(modelYaw(model), degrees)
	local newCF = pivot * CFrame.Angles(0, math.rad(turn), 0)
	local items = itemsFolder()
	if Placement.isFence(model) and items then
		-- Its ends join up again after the turn.
		local at = FenceTool.placeSection({
			point = pivot.Position,
			yaw = Placement.yawOf(newCF, s.plotCF),
			length = model:GetAttribute("FenceLength"),
			ends = FenceTool.ends(items, model),
			barn = onPlot("Barn"),
			items = items,
			step = snapStep(),
			reach = joinReach(),
			plotCF = s.plotCF,
			landSize = s.landSize,
			groundY = s.groundY,
		})
		newCF = CFrame.new(at) * newCF.Rotation
	end
	local ok, reason = Placement.isValid(newCF, Placement.modelSize(model), s.plotCF, s.landSize, s.groundY)
	if not ok then
		notify(if reason == "outside" then "There isn't room to turn it here - it would poke outside your land." else "Can't rotate it there.", "error")
		return
	end
	if Placement.inBarnWall(model:GetAttribute("ItemId"), newCF, Placement.modelSize(model), s.plotCF) then
		notify(BarnWalls.MESSAGE, "error")
		return
	end
	s.busy = true
	if s.practice then
		sel.model:PivotTo(newCF)
		did("Turn")
	else
		call("Move", { uid = sel.uid, cframe = newCF })
	end
	s.busy = false
end

local function storeSelected()
	local s = session
	local sel = s.selected
	if not sel or s.busy then
		return
	end
	if sel.uid == "barn" then
		notify("The barn can't be stored.", "info")
		return
	end
	s.busy = true
	local itemId = sel.model:GetAttribute("ItemId")
	local result = call("Store", { uid = sel.uid })
	s.busy = false
	if result.ok then
		local item = itemId and Catalog.get(itemId)
		notify("Stored " .. (if item then item.name else "item") .. " in your inventory.", "success")
		deselect()
	end
end

-- Turns the selected fence into a gate, or back.
local function toggleGate(gate: boolean)
	local s = session
	local sel = s.selected
	if not sel or s.busy then
		return
	end
	s.busy = true
	local result = call("SetGate", { uid = sel.uid, gate = gate })
	s.busy = false
	if result.ok and session == s then
		deselect() -- the server swaps the model for another one
	end
end

-- The switch by the paths: are the ones you place from now on round?
local function toggleCurves()
	local s = session
	if not s or s.practice then
		return
	end
	placingCurved = not placingCurved
	s.ui:setCurves(placingCurved)
	notify(if placingCurved then "The path tiles you place now are curved." else "The path tiles you place now are straight.", "info")
end

local function isSelected(s: any, model: Model): boolean
	return session == s and s.selected ~= nil and s.selected.model == model
end

-- Round corners and bends for one path on the farm, or straight ones again.
local function curveTile(model: Model, on: boolean)
	local s = session
	if not s or s.busy or s.practice then
		return
	end
	s.busy = true
	local result = call("SetCurvedPath", { uid = model:GetAttribute("Uid"), on = on })
	s.busy = false
	if not result.ok then
		return
	end
	if on and not result.round then
		notify("This tile is curved now. It has no corner here, so you'll see it at a bend or an end.", "info")
	end
	if isSelected(s, model) then
		deselect()
	end
end

local beginMove: (Model) -> ()
local beginPenMove: (Model) -> ()

-- sure: the fences that the next press of "Store all" stores. stuck: "Pick up all" stands there
-- instead, for animals that have to go first.
local showActionBar: (Model, { sure: { Model }?, stuck: boolean? }?) -> ()

-- "Store all": the first press asks the server which fences can go, shows them and asks, the
-- second one stores them. Those that still have to hold an animal stay.
local function storeAll(model: Model, sure: { Model }?)
	local s = session
	if s.busy then
		return
	end
	local uid = model:GetAttribute("Uid")
	s.busy = true
	if sure then
		local result = call("StoreFences", { uid = uid, count = #sure })
		s.busy = false
		if result.ok then
			notify(string.format("Stored %d %s in your inventory.", #sure, if #sure == 1 then "fence" else "fences"), "success")
		end
		if session == s then
			deselect()
		end
		return
	end
	local result = call("StoreFences", { uid = uid, check = true })
	s.busy = false
	if not isSelected(s, model) then
		return
	elseif not result.ok then
		if result.animals then
			showActionBar(model, { stuck = true })
		end
		return
	end
	local goes, fences = {}, {}
	for _, one in result.uids do
		goes[one] = true
	end
	local items = s.plotModel and s.plotModel:FindFirstChild("Items")
	for _, one in if items then items:GetChildren() else {} do
		if goes[one:GetAttribute("Uid")] then
			table.insert(fences, one)
		end
	end
	showActionBar(model, { sure = fences })
	for _, one in fences do
		local box = Instance.new("SelectionBox")
		box.Adornee = one.PrimaryPart or one
		box.Color3 = Placement.INVALID_COLOR
		box.LineThickness = 0.08
		box.Parent = Placement.clientFolder()
		table.insert(s.groupBoxes, box)
	end
	if result.kept > 0 then
		notify("Only the fences in red can go. The others still keep your animals in.", "info")
	end
end

-- "Pick up all": the animals that keep the fence there go in the inventory. Then it asks about
-- the fences again.
local function pickUpAll(model: Model)
	local s = session
	if s.busy then
		return
	end
	s.busy = true
	local result = call("PickUpAnimals", { uid = model:GetAttribute("Uid") })
	s.busy = false
	if result.ok and result.count > 0 then
		notify(string.format("Picked up %d %s. You'll find them in your inventory.", result.count, if result.count == 1 then "animal" else "animals"), "success")
	end
	if result.ok and isSelected(s, model) then
		storeAll(model)
	end
end

-- What "Move all" takes from here: the pen of a fence, or the path of a tile.
local function wholeOf(model: Model): (any, string?)
	local s = session
	local of = if Placement.isFence(model) then PenMove.of else PenMove.ofPath
	return of(model, s.plotModel, s.plotCF, s.groundY)
end

showActionBar = function(model: Model, asked: { sure: { Model }?, stuck: boolean? }?)
	hideActionBar()
	local s = session
	s.actions = {}
	local root = model.PrimaryPart or model:FindFirstChild("Root")
	if not root or not root:IsA("BasePart") then
		return
	end
	local uid = model:GetAttribute("Uid")
	local isBarn = uid == "barn"
	local isFence = Placement.isFence(model)
	local icons = UIArt.Icons
	local buttons = {
		{ text = "Move", key = "RT", icon = icons.Move, emoji = "✥", fn = function()
			beginMove(model)
		end },
	}
	local isPath = PathLayers.isPath(model:GetAttribute("ItemId") or "")
	if (isFence or isPath) and not s.practice and s.plotModel then
		local pen, why = wholeOf(model)
		if pen or (isFence and why ~= "open") then
			table.insert(buttons, { text = "Move all", key = "LT", icon = icons.Move, emoji = "✥", fn = function()
				beginPenMove(model)
			end })
		end
	end
	if not isBarn then
		table.insert(buttons, { text = "Turn", key = "RB", icon = icons.Turn, emoji = "↻", fn = function()
			rotateSelected(-90)
		end })
		table.insert(buttons, { text = "Store", key = "Y", icon = icons.Store, emoji = "📦", fn = storeSelected })
	end
	if isFence and not s.practice and s.plotModel then
		local fences = PenMove.joined(model, s.plotModel, s.plotCF)
		if #fences > 1 then
			local sure = asked and asked.sure
			if asked and asked.stuck then
				table.insert(buttons, { text = "Pick up all", key = "R3", icon = icons.Store, emoji = "📦", fn = function()
					pickUpAll(model)
				end })
			else
				table.insert(buttons, { text = if sure then "Sure? " .. #sure else "Store all", key = "R3", style = if sure then "danger" else nil, icon = icons.Store, emoji = "📦", fn = function()
					storeAll(model, sure)
				end })
			end
		end
	end
	if not s.practice and isPath then
		local curved = model:GetAttribute("Curved") == true
		table.insert(buttons, { text = if curved then "Straight" else "Curved", key = "X", icon = icons.Path, emoji = "〰️", fn = function()
			curveTile(model, not curved)
		end })
	end
	if isFence then
		local isGate = model:GetAttribute("Gate") ~= nil
		table.insert(buttons, { text = if isGate then "No gate" else "Gate", key = "X", icon = if isGate then icons.Fence else icons.Gate, emoji = "🚪", fn = function()
			toggleGate(not isGate)
		end })
	end

	for _, b in buttons do
		s.actions[b.key] = b.fn
	end
	if s.touchMode or s.padMode then
		s.ui:setActions(buttons, s.padMode) -- next to the thumb, not on top of the item
		return
	end
	local scale = C.currentScale
	local tile, gap = 76, 6
	local gui = Instance.new("BillboardGui")
	gui.Name = "FV_ActionBar"
	gui.Adornee = root
	gui.AlwaysOnTop = true
	gui.Active = true
	gui.ResetOnSpawn = false
	gui.LightInfluence = 0
	gui.MaxDistance = 2000
	gui.StudsOffsetWorldSpace = Vector3.new(0, root.Size.Y / 2 + 1.5, 0)
	gui.Size = UDim2.fromOffset((#buttons * (tile + gap) + 10) * scale, (tile + 16) * scale)
	gui.ClipsDescendants = false
	local inner = C.frame({ Name = "Inner", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1 / scale, 1 / scale), Parent = gui })
	local uiScale = Instance.new("UIScale")
	uiScale.Scale = scale
	uiScale.Parent = inner
	Theme.list(inner, Enum.FillDirection.Horizontal, gap, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	for i, b in buttons do
		BuildUI.tile({ Name = b.text, style = b.style, icon = b.icon, emoji = b.emoji, text = b.text, Size = Vector2.new(tile, tile), LayoutOrder = i, Parent = inner, onClick = b.fn })
	end
	gui.Parent = Context.playerGui
	s.actionBar = gui
end

local function selectModel(model: Model)
	local s = session
	local uid = model:GetAttribute("Uid")
	if type(uid) ~= "string" then
		return
	end
	s.selected = { model = model, uid = uid }
	s.selectHighlight.Adornee = model
	s.selectHighlight.Enabled = true
	showActionBar(model)
end

beginMove = function(model: Model)
	local s = session
	if not s or not model.Parent then
		return
	end
	local uid = model:GetAttribute("Uid")
	if type(uid) ~= "string" then
		return
	end
	if isFixed(model) then
		notify(BARN_STAYS)
		return
	end
	destroyFence()
	deselect()
	dropAim()
	s.hovered = nil
	s.hoverHighlight.Enabled = false
	local ghostModel: Model? = nil
	local ok, err = pcall(function()
		if uid == "barn" then
			local tier = tonumber(model:GetAttribute("BarnTier")) or State.current.barnTier
			local barn = Models.buildBarn(tier)
			local well = barn:FindFirstChild("Well")
			if well then
				Well.replace(well, State.current.upgrades.well)
			end
			ghostModel = barn
		elseif Placement.isFence(model) then
			ghostModel = Models.buildFence(model:GetAttribute("ItemId"), model:GetAttribute("FenceLength"), model:GetAttribute("Gate"))
		else
			ghostModel = Models.build(model:GetAttribute("ItemId"))
		end
	end)
	if not ok or not ghostModel then
		warn("[BuildMode] could not build ghost:", err)
		ghostModel = model:Clone()
	end
	s.mode = "move"
	s.moving = { model = model, uid = uid, y = model:GetPivot().Position.Y }
	local items = itemsFolder()
	if Placement.isFence(model) and items then
		s.moving.length = model:GetAttribute("FenceLength")
		s.moving.ends = FenceTool.ends(items, model)
	end
	s.yaw = if uid == "barn" then 0 else modelYaw(model)
	setGhost(ghostModel)
	Placement.setLocallyHidden(model, true)
	s.movingConn = model.AncestryChanged:Connect(function(_, parent)
		if parent == nil and session and session.moving and session.moving.model == model then
			deselectAndMode("select")
		end
	end)
	showHeld("move", nil)
	if s.touchMode then
		tellFingers()
	end
end

-- "Move all": the closed pen that this fence belongs to, with all that is in it, or every tile
-- of this path. Both are `s.moving.pen` from here on (see PenMove).
beginPenMove = function(model: Model)
	local s = session
	if not s or s.busy or not model.Parent or not s.plotModel then
		return
	end
	local pen, why = wholeOf(model)
	if not pen then
		if why then
			notify(PenGroup.WHY[why], "info")
		end
		return
	end
	destroyFence()
	deselect()
	dropAim()
	s.hovered = nil
	s.hoverHighlight.Enabled = false
	s.mode = "move"
	s.moving = { model = model, uid = model:GetAttribute("Uid"), y = s.groundY, pen = pen }
	s.yaw = 0
	setGhost(pen:ghost())
	for _, part in pen.models do
		Placement.setLocallyHidden(part, true)
	end
	s.movingConn = model.AncestryChanged:Connect(function(_, parent)
		if parent == nil and session and session.moving and session.moving.model == model then
			deselectAndMode("select")
		end
	end)
	showHeld("move", nil)
	if s.touchMode then
		tellFingers()
	end
end

local function endMove()
	local s = session
	s.drag = nil
	if s.moving then
		for _, model in if s.moving.pen then s.moving.pen.models else { s.moving.model } do
			Placement.setLocallyHidden(model, false)
		end
		s.moving = nil
	end
	if s.movingConn then
		s.movingConn:Disconnect()
		s.movingConn = nil
	end
end

-- Leaves the current tool and switches mode.
deselectAndMode = function(mode: string)
	local s = session
	if not s then
		return
	end
	endMove()
	destroyFence()
	clearGhost()
	dropAim()
	s.mode = mode
	if mode == "select" then
		s.itemId = nil
		s.ui:setMode("select", nil)
	end
end

---------------------------------------------------------------------------
-- Picking an item to place
---------------------------------------------------------------------------
local function pickItem(itemId: string)
	local s = session
	local item = Catalog.get(itemId)
	if not item or not item.placeable then
		return
	end
	if countOf(itemId) <= 0 then
		notify("You don't have any " .. item.name .. " left.", "error")
		return
	end
	deselect()
	endMove()
	destroyFence()
	clearGhost()
	dropAim()
	s.itemId = itemId
	-- Away from the farm nothing is drawn or placed: one section of a fence is there to look at.
	if item.category == "Fence" and not s.away then
		s.mode = "fence"
		s.fence = FenceTool.new({
			itemId = itemId,
			plotCF = s.plotCF,
			groundY = s.groundY,
			landSize = function()
				return session and session.landSize or State.landSize()
			end,
			snapStep = snapStep,
			itemsFolder = itemsFolder,
			barn = function(): Instance?
				return onPlot("Barn")
			end,
			notify = notify,
			count = countOf,
			call = call,
		})
		showHeld("fence", itemId)
	else
		s.mode = "place"
		local ok, model = pcall(if item.category == "Fence" then Models.buildFence else Models.build, itemId, if item.category == "Fence" then Catalog.FENCE_SECTION_LENGTH else nil)
		if ok and model then
			setGhost(model, s.away)
		else
			warn("[BuildMode] could not build", itemId, model)
			deselectAndMode("select")
			return
		end
		showHeld("place", itemId)
	end
	if s.touchMode then
		tellFingers()
	end
end

local function setTouchMode(on: boolean)
	local s = session
	if s.touchMode == on then
		return
	end
	s.touchMode = on
	s.aimPoint = nil
	s.ui:setTouch(on)
	HotbarShown.set(not on) -- on a phone the board needs its place
	if s.selected then
		showActionBar(s.selected.model)
	end
end

local function setPadMode(on: boolean)
	local s = session
	if s.padMode == on then
		return
	end
	s.padMode = on
	s.ui:setPad(on)
	if s.selected then
		showActionBar(s.selected.model)
	end
end

---------------------------------------------------------------------------
-- Per-frame update
---------------------------------------------------------------------------
local function currentRay(): Ray?
	local s = session
	if s.padMode or s.touchMode or (s.away and s.mode == "place") then
		if s.mode == "select" then
			local camera = workspace.CurrentCamera
			return camera and Placement.screenRay(camera.ViewportSize / 2, true)
		end
		local at = s.aimPoint and s.aimPoint * workspace.CurrentCamera.ViewportSize
		if not s.padMode and not s.touchMode then
			at = UserInputService:GetMouseLocation()
		end
		return PadAim.ray(s.groundY, if s.moving then s.moving.pen and s.moving.pen.models or { s.moving.model } else nil, at, s.touchMode and s.mode == "fence")
	end
	return Placement.screenRay(UserInputService:GetMouseLocation(), true)
end

local function surfacePoint(ray: Ray, exclude: { Instance }?): Vector3?
	local s = session
	local result = Placement.raycast(ray, "surface", exclude)
	if result then
		return result.Position
	end
	return Placement.rayPlane(ray, s.groundY)
end

-- Where the preview of a path shows: over the ones that are there, as it will lie.
local function overPaths(cf: CFrame, ghost: Model, paths: { Model }, plotCF: CFrame): CFrame
	local function lying(at: CFrame, model: Model): any
		local l = plotCF:ToObjectSpace(at)
		local _, yaw = l:ToOrientation()
		return { id = model:GetAttribute("ItemId"), x = l.X, y = l.Y, z = l.Z, yaw = yaw, lift = 0, floor = "grass" }
	end
	local laid = {}
	for _, model in paths do
		local p = lying(model:GetPivot(), model)
		if p.y > PathLayers.HIDDEN / 2 then
			table.insert(laid, p)
		end
	end
	local rec = lying(cf, ghost)
	return cf + Vector3.new(0, PathLayers.over(rec, laid) - rec.y, 0)
end

local keepTurning: () -> ()

-- How far the player is from the middle of their plot. Nil while that isn't known yet.
local function fromHome(): (number?, BasePart?)
	local plotCF = Placement.plotFrame(State.current.plotId)
	local character = Context.player and Context.player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	return if plotCF and root then (root.Position - plotCF.Position).Magnitude else nil, root
end

-- Away from the farm the hammer only shows what the player has.
local function lookAway()
	local s = session
	local distance, root = fromHome()
	if not distance or not root then
		return
	end
	local away = distance > (if s.away then HOME_AGAIN else HOME_RANGE)
	if away then
		s.groundY = root.Position.Y - 3 -- where the player stands
	end
	if away == s.away or s.busy then
		return
	end
	s.away = away
	if away then
		deselect()
	else
		refreshPlot()
	end
	if s.mode == "place" or (s.mode == "fence" and not s.fence:hasStart()) then
		local yaw = s.yaw
		pickItem(s.itemId)
		s.yaw = yaw
	end
end

local function update()
	local s = session
	if not s then
		return
	end
	setTouchMode(lastInputIsTouch(s.touchMode))
	setPadMode(PadAim.isOn(s.padMode))
	lookAway()
	-- keep the selection valid
	if s.selected and not s.selected.model.Parent then
		deselect()
	end
	showSnap()
	-- X and Y are for the selected item on a gamepad, not for a well or a gate nearby.
	local prompts = not (s.padMode and s.selected)
	if s.prompts ~= prompts then
		s.prompts = prompts
		ProximityPromptService.Enabled = prompts
	end

	local drag = s.drag
	local ray = if drag then Placement.screenRay(drag.at + drag.offset, not drag.touch) else currentRay()
	if s.mode == "place" or s.mode == "move" then
		if not s.ghost or not ray or (drag and s.busy) then
			return
		end
		keepTurning()
		-- The ghost's pivot is its base: put it exactly on the surface under
		-- the (grid-snapped) cursor, every frame, for new items and moves alike.
		local exclude = if s.moving then { s.moving.model } else nil
		-- A path lies on the ground, also under other paths: the server stacks them in thin layers.
		local isPath = PathLayers.isPath(s.ghost:GetAttribute("ItemId") or "")
		local paths = {}
		if isPath then
			exclude = exclude or {}
			local items = onPlot("Items")
			for _, model in if items then items:GetChildren() else {} do
				local id = model:GetAttribute("ItemId") or ""
				if PathLayers.isPath(id) then
					table.insert(exclude :: { Instance }, model)
					if not (s.moving and s.moving.model == model) then
						table.insert(paths, model)
					end
				end
			end
		end
		local base, hit = nil, nil
		local at: Vector3? = nil -- what a drag points at, before any snapping
		if s.moving and s.moving.ends then
			-- A fence goes along the ground, past what stands in the way, and joins up.
			at = Placement.rayPlane(ray :: Ray, s.moving.y)
			base = at and FenceTool.placeSection({
				point = at,
				yaw = s.yaw,
				length = s.moving.length,
				ends = s.moving.ends,
				barn = onPlot("Barn"),
				items = onPlot("Items"),
				step = snapStep(),
				reach = joinReach(),
				plotCF = s.plotCF,
				landSize = s.landSize,
				groundY = s.groundY,
			})
		elseif s.moving and s.moving.pen then
			-- A pen goes along the ground, from where the mouse took hold of it.
			local pen = s.moving.pen
			at = Placement.rayPlane(ray :: Ray, s.groundY)
			if at and not s.touchMode and not s.padMode then
				pen.grip = pen.grip or at - pen.home
				at -= pen.grip
			end
			base = at and Placement.snapPoint(at, snapStep(), s.plotCF)
		else
			base, hit = Placement.groundPoint(ray :: Ray, snapStep(), s.plotCF, s.groundY, exclude)
		end
		if not base then
			return
		end
		if drag and not drag.away then
			-- Until it is really dragged it stays exactly where it stood.
			local moved = (at or (if hit then hit.Position else base)) - drag.home
			drag.away = Vector2.new(moved.X, moved.Z).Magnitude >= DRAG_START
			if not drag.away then
				base = drag.home
			end
		end
		local stays = drag ~= nil and not drag.away
		local cf = Placement.makeCFrame(base, s.yaw, s.plotCF)
		if s.lastCF ~= cf then
			s.lastCF = cf
			s.ghost:PivotTo(if isPath and not stays then overPaths(cf, s.ghost, paths, s.plotCF) else cf)
			-- It stands where the player points, also where it can't be put: there it is red.
			local itemId = if s.moving then s.moving.model:GetAttribute("ItemId") else s.itemId
			s.refusal = if s.away
				then NOT_HERE
				elseif s.moving and s.moving.pen then s.moving.pen:refusal(cf, s.landSize)
				else Placement.refusal(itemId, cf, s.ghostSize, s.plotCF, s.landSize, s.groundY)
			s.valid = s.refusal == nil
			showRefusal(if s.refusal then s.refusal.sign else nil)
			Placement.setGhostValid(s.ghostHighlight, s.valid, s.away and s.mode == "place")
		end
	elseif s.mode == "fence" then
		if s.fence then
			-- On a phone along the ground, past what stands in the way: the end would jump to
			-- each thing the view passes over.
			local point = nil
			if ray then
				point = if s.touchMode then Placement.rayPlane(ray, s.groundY) else surfacePoint(ray, nil)
			end
			s.fence:update(point, shiftDown() or not snapOn(), s.touchMode)
		end
	elseif s.mode == "select" and not s.touchMode then
		-- hover outline
		local hovered: Model? = nil
		if ray then
			local result = Placement.raycast(ray, "select", outOfReach())
			if result then
				local model, plot = Placement.placedModelFrom(result.Instance)
				if model and plot == s.plotModel and not isFixed(model) and not isOff(model) then
					hovered = model
				end
			end
		end
		if hovered == (s.selected and s.selected.model) then
			hovered = nil
		end
		if s.hovered ~= hovered then
			s.hovered = hovered
			if hovered then
				s.hoverHighlight.Adornee = hovered
			end
			s.hoverHighlight.Enabled = hovered ~= nil
		end
	end
end

---------------------------------------------------------------------------
-- Clicks / confirm / cancel
---------------------------------------------------------------------------
local function sparkleAt(position: Vector3)
	local p = Instance.new("Part")
	p.Name = "PlaceFx"
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.Transparency = 1
	p.Size = Vector3.new(1, 1, 1)
	p.CFrame = CFrame.new(position + Vector3.new(0, 1, 0))
	local e = Instance.new("ParticleEmitter")
	e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	e.Color = ColorSequence.new(Color3.fromRGB(255, 226, 150), Color3.fromRGB(255, 255, 240))
	e.LightEmission = 0.8
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.9), NumberSequenceKeypoint.new(1, 0) })
	e.Transparency = NumberSequence.new(0.1, 1)
	e.Lifetime = NumberRange.new(0.5, 0.9)
	e.Speed = NumberRange.new(6, 12)
	e.SpreadAngle = Vector2.new(180, 180)
	e.Acceleration = Vector3.new(0, -12, 0)
	e.Rate = 0
	e.Parent = p
	p.Parent = Placement.clientFolder()
	e:Emit(18)
	task.delay(1.5, function()
		p:Destroy()
	end)
end

local cancel: () -> boolean

local function confirm()
	local s = session
	if not s or s.busy then
		return
	end
	if s.mode == "place" then
		if not s.lastCF then
			return
		end
		if not s.valid then
			notify(s.refusal.notice, "error")
			return
		end
		local itemId = s.itemId
		if countOf(itemId) <= 0 then
			notify("You're out of that item.", "error")
			deselectAndMode("select")
			return
		end
		s.busy = true
		local cf = s.lastCF
		local result = call("Place", { itemId = itemId, cframe = cf, curved = placingCurved and PathLayers.isPath(itemId) or nil })
		s.busy = false
		if result.ok then
			pcall(sparkleAt, cf.Position)
			-- keep the item selected for quick repeats while some are left
			task.defer(function()
				if session == s and s.mode == "place" and s.itemId == itemId and countOf(itemId) <= 0 then
					deselectAndMode("select")
				end
			end)
		end
	elseif s.mode == "move" then
		if not s.lastCF or not s.moving then
			return
		end
		if not s.valid then
			notify(s.refusal.notice, "error")
			return
		end
		s.busy = true
		local cf = s.lastCF
		local uid, pen = s.moving.uid, s.moving.pen
		local result = if pen then call(pen.request, { uid = uid, cframe = pen:heldAt(cf) }) else call("Move", { uid = uid, cframe = cf })
		s.busy = false
		if result.ok and session == s then
			pcall(sparkleAt, cf.Position)
			local model = s.moving and s.moving.model
			deselectAndMode("select")
			if model and model.Parent and not s.padMode then
				selectModel(model)
			end
		end
	elseif s.mode == "fence" then
		if s.away then
			notify(NOT_HERE.notice, "error")
		elseif s.fence then
			s.fence:click()
			if s.practice and countOf(s.itemId) <= 0 then
				deselectAndMode("select")
			end
		end
	end
end

cancel = function(): boolean
	local s = session
	if not s then
		return false
	end
	if s.mode ~= "select" then
		did("Cancel")
	end
	if s.mode == "move" then
		local model = s.moving and s.moving.model
		deselectAndMode("select")
		if model and model.Parent and not s.padMode then
			selectModel(model)
		end
		return true
	elseif s.mode == "fence" then
		if s.fence and s.fence:hasStart() then
			s.fence:endChain()
		else
			deselectAndMode("select")
		end
		return true
	elseif s.mode == "place" then
		deselectAndMode("select")
		return true
	elseif s.selected then
		deselect()
		return true
	end
	return false
end

-- E turns what you hold or have selected, unless a prompt (a gate, a trough, the
-- bull) is in reach: then it is the prompt's. A fence is never turned by it: right
-- after closing a pen, or clicking on its gate, players expect it to open the gate.
local function turnsWithE(): boolean
	local s = session
	if not s or Prompts.inReach() then
		return false
	end
	if s.mode == "select" then
		return s.selected ~= nil and not Placement.isFence(s.selected.model)
	end
	return s.mode == "place" or s.mode == "move"
end

local function rotate(degrees: number)
	local s = session
	if s.mode == "move" and s.moving and s.moving.uid == "barn" then
		notify("The barn always faces your gate, so it can be moved but not turned.", "info")
	elseif s.mode == "place" or s.mode == "move" then
		local held = s.moving and s.moving.model or s.ghost
		local pen = s.moving and s.moving.pen
		if held and (pen or not inSteps(held)) then
			-- A whole pen is held as it stood: its own angle is that of its fence.
			degrees = stepFrom(s.yaw + (if pen then modelYaw(held) else 0), degrees)
		end
		s.yaw = (s.yaw + degrees) % 360
		did("Turn")
		s.lastCF = nil -- force a refresh
	elseif s.mode == "select" and s.selected then
		rotateSelected(degrees)
	end
end

-- `source` is what is pressed: a key, or the finger or mouse button on a button of the screen. The
-- short press of that one comes as onTurn.
local function pressTurn(source: any, way: number, step: number)
	local s = session
	if s.ghost and not (s.moving and s.moving.uid == "barn") then
		s.turnedAt = nil
		s.turn = { source = source, way = way, step = step, since = os.clock(), last = nil }
	elseif typeof(source) == "EnumItem" then
		rotate(way * step)
	end
end

local function releaseTurn(source: any)
	local s = session
	local turn = s.turn
	if not turn or turn.source ~= source then
		return
	end
	s.turn = nil
	if turn.last then
		s.turnedAt = os.clock()
	elseif typeof(source) == "EnumItem" then
		rotate(turn.way * turn.step)
	end
end

-- Every frame, while it is held.
keepTurning = function()
	local s = session
	local turn, now = s.turn, os.clock()
	if not turn or s.busy or (not turn.last and now - turn.since < TURN_HOLD) then
		return
	end
	local held = s.moving and s.moving.model or s.ghost
	if inSteps(held) and not (s.moving and s.moving.pen) then
		if not turn.last or now - turn.last >= TURN_REPEAT * turn.step / TURN_GRID then
			turn.last = now
			rotate(turn.way * turn.step)
		end
		return
	end
	if not turn.last then
		did("Turn")
	end
	s.yaw = (s.yaw + turn.way * TURN_SPEED * math.min(now - (turn.last or now), 0.1)) % 360
	turn.last = now
end

local function toggleSnap()
	local s = session
	local kind = snapKind()
	snaps[kind] = not snaps[kind]
	showSnap()
	s.lastCF = nil
	did("Snap")
end

-- Selects one of your own items; a fence also shows its pen's space.
local function selectClicked(model: Model, viewportPos: Vector2)
	selectModel(model)
	if Placement.isFence(model) and not session.practice then
		EnclosurePopup.show(model, viewportPos)
	end
end

---------------------------------------------------------------------------
-- Dragging: press one of your items and carry it. The mouse puts it down where you let
-- go. A finger leaves it there to be turned, dragged on, confirmed or cancelled. The barn
-- is so big that a careless click could shift it, and a finger on a fence, a path or
-- something big most likely wants to turn the camera: those have to be selected first.
---------------------------------------------------------------------------
local function fingerTakes(model: Model): boolean
	if model:GetAttribute("Uid") == "barn" or PathLayers.isPath(model:GetAttribute("ItemId") or "") then
		return false
	end
	local size = Placement.modelSize(model)
	return math.max(size.X, size.Z) <= QUICK_SIZE
end

local function ownItem(result: RaycastResult?): Model?
	local model, plot = Placement.placedModelFrom(result and result.Instance)
	return if model and plot ~= nil and plot == session.plotModel and not isOff(model) then model else nil
end

-- What a finger is on. It covers more than the one point Roblox reports, so when that
-- is on nothing that can be picked, the nearest item around it counts.
local function touched(position: Vector2): RaycastResult?
	local function look(at: Vector2): (RaycastResult?, boolean, boolean)
		local ray = Placement.screenRay(at, false)
		local result = ray and Placement.raycast(ray, "select", outOfReach())
		local model = ownItem(result)
		local path = model ~= nil and PathLayers.isPath(model:GetAttribute("ItemId") or "")
		return result, model ~= nil and not path and model:GetAttribute("Uid") ~= "barn", path
	end
	local straight, found, path = look(position)
	if found then
		return straight
	end
	for _, radius in if path then NEAR_PATH else NEAR do
		for i = 0, 7 do
			local angle = i * math.pi / 4
			local result, isItem = look(position + Vector2.new(math.cos(angle), math.sin(angle)) * radius)
			if isItem then
				return result
			end
		end
	end
	return straight
end

local function ownItemAt(position: Vector2, touch: boolean): Model?
	local s = session
	if not s or s.mode ~= "select" or s.busy then
		return nil
	end
	local ray = Placement.screenRay(position, not touch)
	local model = ownItem(ray and Placement.raycast(ray, "select", outOfReach()))
	if touch and s.selected and (not model or model ~= s.selected.model) then
		-- The selected one is easy to get hold of.
		local near = ownItem(touched(position))
		model = if near == s.selected.model then near else model
	end
	if not model or isFixed(model) then
		return nil
	end
	local selected = s.selected ~= nil and s.selected.model == model
	local quick = if touch then fingerTakes(model) else model:GetAttribute("Uid") ~= "barn"
	return if selected or quick then model else nil
end

-- Does a finger there take hold of what is in your hand?
local function isOnHeld(at: Vector2, onStick: boolean): boolean
	local s = session
	if s.busy then
		return false
	elseif s.fence then
		return s.fence.finish ~= nil and Fingers.onHeld(at, onStick, CFrame.new(s.fence.finish), Vector3.new(4, 6, 4))
	end
	return s.ghost ~= nil and s.lastCF ~= nil and Fingers.onHeld(at, onStick, s.lastCF, s.ghostSize)
end

-- Moves what is in your hand along with the finger, from where it stands.
local function dragHeld(from: Vector2)
	local s = session
	local home: Vector3 = if s.fence then s.fence.finish else s.lastCF.Position
	local foot = workspace.CurrentCamera:WorldToScreenPoint(home)
	s.drag = {
		at = from,
		offset = if foot.Z > 0 then Vector2.new(foot.X, foot.Y) - from else Vector2.zero,
		home = home,
		touch = true,
		yaw = s.yaw,
		away = false,
	}
end

local function startDrag(model: Model, from: Vector2, touch: boolean)
	local s = session
	if not s or s.mode ~= "select" or s.busy or not model.Parent then
		return
	end
	-- Aim at the item's foot from wherever on it the press was, so it doesn't jump.
	local camera = workspace.CurrentCamera
	local home = model:GetPivot().Position
	local foot = if touch then camera:WorldToScreenPoint(home) else camera:WorldToViewportPoint(home)
	beginMove(model)
	if s.mode == "move" then
		if not touch then
			s.ui:setMode("drag", nil)
		end
		s.drag = {
			at = from,
			offset = if foot.Z > 0 then Vector2.new(foot.X, foot.Y) - from else Vector2.zero,
			home = home,
			touch = touch,
			yaw = s.yaw, -- it may be turned on the way
			away = false,
		}
	end
end

local function dragTo(position: Vector2)
	local s = session
	if s and s.drag and not s.busy then
		s.drag.at = position
	end
end

local function drop(position: Vector2)
	local s = session
	if not s or not s.drag or s.busy then
		return
	end
	dragTo(position)
	update()
	local stays = not s.drag.away and s.yaw == s.drag.yaw
	if not stays then
		confirm()
	end
	-- Still in the hand: it wasn't moved, or it can't stand there.
	if session == s and s.drag then
		cancel()
	end
end

-- A click or tap in the world at a screen position.
local function worldClick(position: Vector2, isViewportPoint: boolean)
	local s = session
	if not s then
		return
	end
	if s.mode ~= "select" then
		if s.touchMode or not isViewportPoint then
			return -- touch: the check button confirms
		end
		confirm()
		return
	end
	local ray = Placement.screenRay(position, isViewportPoint)
	if not ray then
		return
	end
	local result = if isViewportPoint then Placement.raycast(ray, "select", outOfReach()) else touched(position)
	local model, plot = nil, nil
	if result then
		model, plot = Placement.placedModelFrom(result.Instance)
	end
	local viewportPos = if isViewportPoint then position else position + Placement.guiInset()
	if s.practice then
		if model and not isOff(model) then
			selectClicked(model, viewportPos)
		else
			deselect()
		end
		return
	end
	if BuildMode.onClick and BuildMode.onClick(viewportPos, result and result.Instance, not isViewportPoint) then
		return
	end
	if s.away then
		deselect()
	elseif model and plot == s.plotModel and plot ~= nil and isFixed(model) then
		deselect()
		notify(BARN_STAYS)
	elseif model and plot == s.plotModel and plot ~= nil then
		selectClicked(model, viewportPos)
	else
		deselect()
	end
end

---------------------------------------------------------------------------
-- Enter / exit
---------------------------------------------------------------------------
-- Is the player at their own farm? Also true while that isn't known yet.
function BuildMode.isHome(): boolean
	local distance = fromHome()
	return not distance or distance <= HOME_RANGE
end

function BuildMode.enter(itemId: string?)
	if session then
		if itemId then
			BuildMode.stopPractice() -- they want to place something of their own
			pickItem(itemId)
		end
		return
	end
	local plotId = State.current.plotId
	if not plotId then
		notify(if not Places.holds(0) then "You can build on your farm. Press H to go home!" elseif State.received then "You don't have a farm yet - they are all taken. Try again soon!" else "Still loading your farm...", "info")
		return
	end
	local plotCF = Placement.plotFrame(plotId)
	if not plotCF then
		return
	end
	if BuildMode.onStart then
		BuildMode.onStart()
	end
	local maid = Maid.new()
	local s = {
		maid = maid,
		plotId = plotId,
		plotCF = plotCF,
		plotModel = nil,
		groundY = plotCF.Position.Y,
		landSize = State.landSize(),
		mode = "select",
		itemId = nil,
		yaw = 0,
		busy = false,
		touchMode = lastInputIsTouch(),
		padMode = PadAim.isOn(),
		prompts = true,
		away = not BuildMode.isHome(), -- from the farm: only for looking at what you have
		groupBoxes = {}, -- round the fences that "Store all" asks about
		actions = {}, -- of the selected item, by the gamepad's button
		aimPoint = nil,
	}
	session = s
	BuildMode.active = true

	s.selectHighlight = maid:give(Instance.new("Highlight"))
	s.selectHighlight.Name = "SelectHighlight"
	s.selectHighlight.FillColor = Placement.SELECT_COLOR
	s.selectHighlight.OutlineColor = Placement.SELECT_COLOR
	s.selectHighlight.FillTransparency = 1
	s.selectHighlight.OutlineTransparency = 0
	s.selectHighlight.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
	s.selectHighlight.Enabled = false
	s.selectHighlight.Parent = Placement.clientFolder()
	s.hoverHighlight = maid:give(Instance.new("Highlight"))
	s.hoverHighlight.Name = "HoverHighlight"
	s.hoverHighlight.FillColor = Placement.HOVER_COLOR
	s.hoverHighlight.OutlineColor = Placement.HOVER_COLOR
	s.hoverHighlight.FillTransparency = 1 -- a fill greys whatever the mouse is over
	s.hoverHighlight.OutlineTransparency = 0.45
	s.hoverHighlight.DepthMode = Enum.HighlightDepthMode.Occluded
	s.hoverHighlight.Enabled = false
	s.hoverHighlight.Parent = Placement.clientFolder()

	s.ui = BuildUI.create({
		onSelectTool = function()
			deselectAndMode("select")
		end,
		onPickItem = pickItem,
		snap = snaps.other, -- showSnap sets it right
		curves = placingCurved,
		touch = s.touchMode,
		pad = s.padMode,
		inventory = function()
			if s.practice then
				return s.practice.inventory, true
			end
			return State.current.inventory, false
		end,
		onTab = function(id: string)
			did("Tab_" .. id)
		end,
		onHelp = function()
			if BuildMode.onHelp then
				BuildMode.onHelp()
			end
		end,
		onSnap = toggleSnap,
		onCurves = toggleCurves,
		onExit = function()
			BuildMode.exit()
		end,
		onTurn = function(way: number)
			-- The end of a long press is no tap.
			if (s.turn and s.turn.last) or os.clock() - (s.turnedAt or -1) < 0.3 then
				return
			end
			s.turn = nil
			rotate(way * turnStep())
		end,
		onTurnHeld = function(way: number, input: InputObject)
			pressTurn(if input.UserInputType == Enum.UserInputType.Touch then input else "mouse", way, turnStep())
		end,
		onConfirm = confirm,
		onCancel = function()
			cancel()
		end,
	})
	maid:give(function()
		s.ui:destroy()
	end)
	local hotbar = HotbarShown.get()
	maid:give(function()
		HotbarShown.set(hotbar)
	end)
	HotbarShown.set(not s.touchMode)
	maid:give(function()
		if not s.prompts then
			ProximityPromptService.Enabled = true
		end
	end)

	refreshPlot()
	if not s.plotModel and not s.away then
		-- StreamingEnabled: ask for the plot to stream in
		task.spawn(function()
			local player = Context.player
			if player then
				pcall(function()
					player:RequestStreamAroundAsync(plotCF.Position, 10)
				end)
			end
			if session == s then
				refreshPlot()
				if not s.plotModel then
					notify("Your farm is still loading - head home with My Farm to see it.", "info")
				end
			end
		end)
	end

	if s.away and not toldAway then
		toldAway = true
		notify("Have a look at your items! You can only place them on your own farm.", "info")
	end

	maid:give(RunService.RenderStepped:Connect(function()
		local ok, err = pcall(update)
		if not ok then
			warn("[BuildMode] update error:", err)
		end
	end))

	-- refresh land size / plot model when things change
	maid:give(State.Changed:Connect(function(newState)
		if session ~= s then
			return
		end
		if newState.plotId ~= s.plotId then
			BuildMode.exit()
			return
		end
		refreshPlot()
		s.lastCF = nil
		if s.mode == "place" and s.itemId and countOf(s.itemId) <= 0 then
			deselectAndMode("select")
		elseif s.mode == "fence" and s.itemId and countOf(s.itemId) <= 0 and not (s.fence and s.fence:hasStart()) then
			deselectAndMode("select")
		end
	end))
	task.spawn(function()
		-- poll for the plot model while it streams (cheap, once a second)
		while session == s do
			task.wait(1)
			if session == s and (not s.plotModel or not s.plotModel.Parent) then
				refreshPlot()
			end
		end
	end)

	-- input
	local mouseDown: Vector2? = nil
	local pressed: Model? = nil -- your own item under the mouse button
	local rightDown: { pos: Vector2, t: number }? = nil
	maid:give(UserInputService.InputBegan:Connect(function(input, processed)
		if session ~= s then
			return
		end
		local t = input.UserInputType
		if t == Enum.UserInputType.MouseButton1 then
			if not processed then
				local at = UserInputService:GetMouseLocation()
				mouseDown = at
				pressed = ownItemAt(at, false)
			end
			return
		elseif t == Enum.UserInputType.MouseButton2 then
			rightDown = { pos = UserInputService:GetMouseLocation(), t = os.clock() }
			return
		elseif t ~= Enum.UserInputType.Keyboard then
			return
		end
		local key = input.KeyCode
		if key == Enum.KeyCode.Escape then
			if UserInputService:GetFocusedTextBox() then
				return -- it only stops the search
			end
			if not cancel() then
				BuildMode.exit()
			end
			return
		end
		if processed then
			return
		end
		if key == Enum.KeyCode.G then
			toggleSnap()
		elseif key == Enum.KeyCode.R then
			pressTurn(key, if shiftDown() then -1 else 1, 15)
		elseif key == Enum.KeyCode.T then
			pressTurn(key, -1, 15)
		elseif key == Enum.KeyCode.Q then
			rotate(-90)
		elseif key == Enum.KeyCode.E then
			if turnsWithE() then
				rotate(90)
			end
		elseif key == Enum.KeyCode.X or key == Enum.KeyCode.Backspace then
			cancel()
		elseif key == Enum.KeyCode.Delete then
			storeSelected()
		elseif key == Enum.KeyCode.M then
			if s.mode == "select" and s.selected then
				beginMove(s.selected.model)
			end
		elseif key == Enum.KeyCode.Return or key == Enum.KeyCode.KeypadEnter then
			confirm()
		end
	end))
	maid:give(UserInputService.InputEnded:Connect(function(input)
		if session ~= s then
			return
		end
		local t = input.UserInputType
		if t == Enum.UserInputType.Keyboard then
			releaseTurn(input.KeyCode)
		elseif t == Enum.UserInputType.Touch then
			releaseTurn(input)
		elseif t == Enum.UserInputType.MouseButton1 then
			releaseTurn("mouse")
			local down = mouseDown
			mouseDown = nil
			pressed = nil
			if s.drag and not s.drag.touch then
				drop(UserInputService:GetMouseLocation())
			elseif down then
				local up = UserInputService:GetMouseLocation()
				if (up - down).Magnitude <= CLICK_SLOP then
					worldClick(up, true)
				end
			end
		elseif t == Enum.UserInputType.MouseButton2 then
			local down = rightDown
			rightDown = nil
			if down and os.clock() - down.t < 0.35 and (UserInputService:GetMouseLocation() - down.pos).Magnitude <= 6 then
				-- a quick right-click (not a camera drag) cancels
				cancel()
			end
		end
	end))
	-- The key may be let go in another window: that is never heard of here.
	maid:give(UserInputService.WindowFocusReleased:Connect(function()
		if session == s then
			s.turn = nil
		end
	end))
	maid:give(UserInputService.InputChanged:Connect(function(input)
		if session ~= s or input.UserInputType ~= Enum.UserInputType.MouseMovement then
			return
		end
		local at = UserInputService:GetMouseLocation()
		if s.drag and not s.drag.touch then
			dragTo(at)
		elseif pressed and mouseDown and (at - mouseDown).Magnitude > CLICK_SLOP then
			local model, from = pressed, mouseDown
			pressed, mouseDown = nil, nil
			startDrag(model, from, false)
			dragTo(at)
		end
	end))
	if s.padMode then
		PadAim.letGo()
	end
	-- With one of the screen's buttons chosen, the gamepad is for that. B lets go of it.
	ContextActionService:BindActionAtPriority(PAD_ACTION, function(_, state: Enum.UserInputState, input: InputObject)
		local key = input.KeyCode
		if session == s and state ~= Enum.UserInputState.Begin then
			releaseTurn(key)
		end
		if session ~= s or (GuiService.SelectedObject and key ~= Enum.KeyCode.ButtonB) or GuiService.MenuIsOpen then
			return Enum.ContextActionResult.Pass
		elseif (key == Enum.KeyCode.ButtonX or key == Enum.KeyCode.ButtonY or key == Enum.KeyCode.ButtonR3) and not (s.mode == "select" and s.selected) then
			return Enum.ContextActionResult.Pass -- for a prompt, or the camera
		elseif state ~= Enum.UserInputState.Begin then
			return Enum.ContextActionResult.Sink
		end
		setTouchMode(false)
		setPadMode(true)
		local camera = workspace.CurrentCamera
		local selected = s.mode == "select" and s.selected ~= nil
		if key == Enum.KeyCode.ButtonR2 and camera then
			if s.mode ~= "select" then
				confirm()
			elseif selected and not s.hovered and s.actions.RT then
				s.actions.RT()
			else
				worldClick(camera.ViewportSize / 2, true)
			end
		elseif key == Enum.KeyCode.ButtonL2 and not selected then
			toggleSnap()
		elseif PAD_ACTIONS[key.Name] then
			local action = selected and s.actions[PAD_ACTIONS[key.Name]]
			if action then
				action()
			end
		elseif PAD_TURNS[key.Name] then
			pressTurn(key, PAD_TURNS[key.Name], turnStep())
		elseif key == Enum.KeyCode.DPadUp or key == Enum.KeyCode.DPadDown then
			local id = s.ui:nextItem(if key == Enum.KeyCode.DPadUp then -1 else 1)
			if id then
				pickItem(id)
			end
		elseif key == Enum.KeyCode.ButtonB then
			if GuiService.SelectedObject then
				PadAim.letGo()
			elseif not cancel() then
				BuildMode.exit()
			end
		end
		return Enum.ContextActionResult.Sink
	end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.ButtonR2, Enum.KeyCode.ButtonL2, Enum.KeyCode.ButtonR1, Enum.KeyCode.ButtonL1, Enum.KeyCode.ButtonB, Enum.KeyCode.ButtonX, Enum.KeyCode.ButtonY, Enum.KeyCode.ButtonR3, Enum.KeyCode.DPadLeft, Enum.KeyCode.DPadRight, Enum.KeyCode.DPadUp, Enum.KeyCode.DPadDown)
	maid:give(function()
		ContextActionService:UnbindAction(PAD_ACTION)
	end)
	maid:give(Fingers.watch(DRAG_ACTION, {
		grab = function(at, onStick)
			if session ~= s then
				return nil
			elseif s.mode ~= "select" then
				return if isOnHeld(at, onStick) then { tried = false } else nil
			end
			local model = ownItemAt(at, true)
			if not model then
				return nil
			end
			s.hovered = model
			s.hoverHighlight.Adornee = model
			s.hoverHighlight.Enabled = true
			return { model = model, tried = false }
		end,
		carry = function(held, from, at)
			if session ~= s then
				return
			end
			setTouchMode(true)
			if not held.tried then
				held.tried = true
				if held.model then
					startDrag(held.model, from, true)
				elseif isOnHeld(from, false) then
					dragHeld(from)
				end
			end
			dragTo(at)
		end,
		release = function()
			if session ~= s then
				return
			end
			s.hovered = nil
			s.hoverHighlight.Enabled = false
			local drag = s.drag
			if not drag or not drag.touch then
				return
			end
			update()
			-- From here on it goes along with that point of the screen.
			s.aimPoint = (drag.at + drag.offset + Placement.guiInset()) / workspace.CurrentCamera.ViewportSize
			s.drag = nil
			s.lastCF = nil
			update()
		end,
		tap = function(at)
			if session == s then
				s.hovered = nil
				s.hoverHighlight.Enabled = false
				setTouchMode(true)
				worldClick(at, false)
			end
		end,
	}))

	BuildMode.Changed:Fire(true)
	if itemId then
		pickItem(itemId)
	end
end

-- With a bucket or a bag of feed in hand, a trough is for filling.
local function isFilling(character: Model, model: Model): boolean
	if model:GetAttribute("WaterCapacity") == nil and model:GetAttribute("FeedCapacity") == nil then
		return false
	end
	local tool = character:FindFirstChildOfClass("Tool")
	return tool ~= nil and (tool:GetAttribute("FV_Bucket") ~= nil or tool:GetAttribute("FV_FeedBag") ~= nil)
end

-- A click on a placed item outside build mode. The barn is left out: clicking it
-- shows its space, and players walk around inside it.
function BuildMode.edit(model: Model, plot: Model?, viewportPos: Vector2): boolean
	local plotCF = Placement.plotFrame(State.current.plotId)
	if session or not plotCF or not plot or plot ~= State.plotModel() or model:GetAttribute("Uid") == "barn" then
		return false
	end
	local character = Context.player and Context.player.Character
	local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not hrp or (hrp.Position - plotCF.Position).Magnitude > HOME_RANGE or isFilling(character, model) then
		return false
	end
	BuildMode.enter()
	if not session then
		return false
	end
	selectClicked(model, viewportPos)
	return true
end

function BuildMode.exit()
	local s = session
	if not s then
		return
	end
	BuildMode.stopPractice()
	endMove()
	destroyFence()
	clearGhost()
	hideActionBar()
	session = nil
	BuildMode.active = false
	Overlay.hide()
	s.maid:clean()
	BuildMode.Changed:Fire(false)
end

function BuildMode.setHelpShown(on: boolean)
	if session then
		session.ui:setHelpShown(on)
	end
end

function BuildMode.startPractice(inventory: { [string]: number }): any
	local s = session
	if not s then
		return nil
	end
	BuildMode.stopPractice()
	deselectAndMode("select")
	deselect()
	s.snapBefore = table.clone(snaps)
	s.practice = Practice.new(inventory, itemsFolder)
	s.ui:showAll()
	return s.practice
end

-- For a practice thing that the player can't get to, such as behind another one. nil: selects nothing.
function BuildMode.selectPractice(model: Model?)
	local s = session
	if s and s.practice and not model then
		deselect()
	elseif s and s.practice and s.practice:owns(model) and s.mode == "select" and not s.busy then
		selectModel(model)
	end
end

function BuildMode.stopPractice()
	local s = session
	if not s or not s.practice then
		return
	end
	deselectAndMode("select")
	deselect()
	s.practice:clean()
	s.practice = nil
	snaps = s.snapBefore
	s.ui:showAll()
	showSnap()
end

function BuildMode.toggle()
	if session then
		BuildMode.exit()
	else
		BuildMode.enter()
	end
end

-- Used by tests and other modules.
function BuildMode.getSession()
	return session
end

return BuildMode
