-- Build mode: place, move, rotate and store items (and the barn) on your own plot.
--   BuildMode.toggle()
--   BuildMode.enter(itemId?)    optionally with an item selected for placing
--   BuildMode.edit(model, plot, viewportPosition) -> boolean   opens with a placed item of
--                               your own selected; false if this one can't be
--   BuildMode.exit()
--   BuildMode.active            boolean
--   BuildMode.Changed           Signal(active)
--   BuildMode.onClick           fn(viewportPosition, hit: BasePart?, touch) -> boolean, set by App:
--                               looks at a click before anything is selected. True: it was
--                               for something else, such as an animal
--
-- Controls (PC): click place / select, R +15deg, Shift+R or T -15deg, Q / E 90deg,
-- G cycle grid (4 / 1 / free), X / Esc / right-click cancel, Delete store,
-- M move selected, Enter confirm, Shift (fences) free angle.
--
-- Grounding: every model's pivot is its base (Build.root), so ghosts are
-- pivoted straight onto the surface found by Placement.groundPoint (the
-- placement raycast, then a downward probe at the snapped XZ). Moving an
-- item or the barn re-grounds it under the cursor; the CFrame sent to the
-- server is exactly the ghost's base CFrame.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Placement = require(script.Parent.Placement)
local Overlay = require(script.Parent.Overlay)
local FenceTool = require(script.Parent.FenceTool)
local BuildUI = require(script.Parent.BuildUI)
local Prompts = require(script.Parent.Prompts)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Signal = require(script.Parent.Parent.Signal)
local Maid = require(script.Parent.Parent.Maid)
local Context = require(script.Parent.Parent.Context)
local Theme = require(script.Parent.Parent.UI.Theme)
local C = require(script.Parent.Parent.UI.Components)
local Notifications = require(script.Parent.Parent.UI.Notifications)
local EnclosurePopup = require(script.Parent.Parent.UI.EnclosurePopup)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local Models = require(Shared.Models)
local PathLayers = require(Shared.PathLayers)
local Well = require(Shared.Models.Well)

local BuildMode = {}
BuildMode.active = false
BuildMode.Changed = Signal.new()
BuildMode.onClick = nil :: ((Vector2, BasePart?, boolean) -> boolean)?

local SNAPS = {
	{ step = 4, label = "4 studs", short = "4" },
	{ step = 1, label = "1 stud", short = "1" },
	{ step = 0.25, label = "free", short = "Free" },
}

local HOME_RANGE = 260 -- studs from the middle of your plot

local session: any = nil

local function notify(message: string, kind: string?)
	Notifications.show(message, kind or "info")
end

local function lastInputIsTouch(): boolean
	local ok, kind = pcall(function()
		return UserInputService:GetLastInputType()
	end)
	return ok and kind == Enum.UserInputType.Touch
end

local function shiftDown(): boolean
	local ok, down = pcall(function()
		return UserInputService:IsKeyDown(Enum.KeyCode.LeftShift) or UserInputService:IsKeyDown(Enum.KeyCode.RightShift)
	end)
	return ok and down == true
end

---------------------------------------------------------------------------
-- Session helpers
---------------------------------------------------------------------------
local function snapStep(): number
	return SNAPS[session.snapIndex].step
end

local function itemsFolder(): Instance?
	local plot = State.plotModel()
	return plot and plot:FindFirstChild("Items")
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

local function clearGhost()
	local s = session
	if s.ghost then
		s.ghost:Destroy()
	end
	s.ghost = nil
	s.ghostHighlight = nil
	s.ghostSize = nil
	s.lastCF = nil
	s.valid = false
end

-- On touch screens the ghost starts at the centre of the screen until a tap aims it.
local function aimAtScreenCentre()
	local s = session
	if not s or not s.touchMode or s.touchPoint then
		return
	end
	pcall(function()
		local camera = workspace.CurrentCamera
		if camera then
			s.touchPoint = camera.ViewportSize / 2 - Placement.guiInset()
		end
	end)
end

local function setGhost(model: Model?)
	clearGhost()
	if not model then
		return
	end
	local s = session
	local ghost, highlight = Placement.makeGhost(model)
	s.ghost = ghost
	s.ghostHighlight = highlight
	s.ghostSize = Placement.modelSize(ghost)
	-- start out of sight until the first update positions it
	ghost:PivotTo(CFrame.new(0, -500, 0))
	aimAtScreenCentre()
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
	local newCF = pivot * CFrame.Angles(0, math.rad(degrees), 0)
	local ok, reason = Placement.isValid(newCF, Placement.modelSize(model), s.plotCF, s.landSize, s.groundY)
	if not ok then
		notify(if reason == "outside" then "There isn't room to turn it here - it would poke outside your land." else "Can't rotate it there.", "error")
		return
	end
	s.busy = true
	Net.call("Move", { uid = sel.uid, cframe = newCF })
	s.busy = false
end

local function storeSelected()
	local s = session
	local sel = s.selected
	if not sel or s.busy then
		return
	end
	if sel.uid == "barn" then
		notify("The barn can be moved but not stored.", "info")
		return
	end
	s.busy = true
	local itemId = sel.model:GetAttribute("ItemId")
	local result = Net.call("Store", { uid = sel.uid })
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
	local result = Net.call("SetGate", { uid = sel.uid, gate = gate })
	s.busy = false
	if result.ok and session == s then
		deselect() -- the server swaps the model for another one
	end
end

local beginMove: (Model) -> ()

local function showActionBar(model: Model)
	hideActionBar()
	local s = session
	local root = model.PrimaryPart or model:FindFirstChild("Root")
	if not root or not root:IsA("BasePart") then
		return
	end
	local uid = model:GetAttribute("Uid")
	local isBarn = uid == "barn"
	local isFence = Placement.isFence(model)
	local buttons = {
		{ text = "Move", style = "primary", fn = function()
			beginMove(model)
		end },
	}
	if not isBarn then
		table.insert(buttons, { text = "Rotate", style = "neutral", fn = function()
			rotateSelected(90)
		end })
	end
	if not isBarn then
		table.insert(buttons, { text = "Store", style = "danger", fn = storeSelected })
	end
	if isFence then
		local isGate = model:GetAttribute("Gate") ~= nil
		table.insert(buttons, { text = if isGate then "No gate" else "Add gate", style = "neutral", fn = function()
			toggleGate(not isGate)
		end })
		table.insert(buttons, { text = "Pen info", style = "secondary", fn = function()
			local camera = workspace.CurrentCamera
			local pos = if camera then camera:WorldToViewportPoint(root.CFrame.Position) else Vector3.zero
			EnclosurePopup.show(model, Vector2.new(pos.X, pos.Y))
		end })
	end

	local scale = C.currentScale
	local gui = Instance.new("BillboardGui")
	gui.Name = "FV_ActionBar"
	gui.Adornee = root
	gui.AlwaysOnTop = true
	gui.Active = true
	gui.ResetOnSpawn = false
	gui.LightInfluence = 0
	gui.MaxDistance = 2000
	gui.StudsOffsetWorldSpace = Vector3.new(0, root.Size.Y / 2 + 1.5, 0)
	gui.Size = UDim2.fromOffset((#buttons * 96 + 16) * scale, 60 * scale)
	gui.ClipsDescendants = false
	local frame = C.frame({ Name = "Bar", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 0.06, BackgroundColor3 = Theme.Colors.panel, Parent = gui })
	Theme.corner(frame, 16)
	Theme.stroke(frame, Theme.Colors.line, 1, 0)
	local uiScale = Instance.new("UIScale")
	uiScale.Scale = scale
	local inner = C.frame({ Name = "Inner", Size = UDim2.fromScale(1 / scale, 1 / scale), Parent = frame })
	uiScale.Parent = inner
	Theme.padding(inner, 8)
	Theme.list(inner, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	for i, b in buttons do
		C.button({ text = b.text, style = b.style, Size = UDim2.fromOffset(88, 44), textSize = 16, LayoutOrder = i, Parent = inner, onClick = b.fn })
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
	destroyFence()
	deselect()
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
	s.moving = { model = model, uid = uid }
	s.yaw = if uid == "barn" then 0 else modelYaw(model)
	setGhost(ghostModel)
	Placement.setLocallyHidden(model, true)
	s.movingConn = model.AncestryChanged:Connect(function(_, parent)
		if parent == nil and session and session.moving and session.moving.model == model then
			deselectAndMode("select")
		end
	end)
	s.ui:setMode("move", nil)
end

local function endMove()
	local s = session
	if s.moving then
		if s.moving.model then
			Placement.setLocallyHidden(s.moving.model, false)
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
	if State.count(itemId) <= 0 then
		notify("You don't have any " .. item.name .. " left.", "error")
		return
	end
	deselect()
	endMove()
	destroyFence()
	clearGhost()
	s.itemId = itemId
	if item.category == "Fence" then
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
				return s.plotModel:FindFirstChild("Barn")
			end,
			notify = notify,
		})
		aimAtScreenCentre()
		s.ui:setMode("fence", itemId)
	else
		s.mode = "place"
		local ok, model = pcall(Models.build, itemId)
		if ok and model then
			setGhost(model)
		else
			warn("[BuildMode] could not build", itemId, model)
			deselectAndMode("select")
			return
		end
		s.ui:setMode("place", itemId)
	end
end

---------------------------------------------------------------------------
-- Per-frame update
---------------------------------------------------------------------------
local function currentRay(): Ray?
	local s = session
	if s.touchMode then
		if not s.touchPoint then
			return nil
		end
		return Placement.screenRay(s.touchPoint, false)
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

local function update()
	local s = session
	if not s then
		return
	end
	local touchNow = lastInputIsTouch()
	if touchNow ~= s.touchMode then
		s.touchMode = touchNow
		s.ui:setTouch(touchNow)
	end
	-- keep the selection valid
	if s.selected and not s.selected.model.Parent then
		deselect()
	end

	local ray = currentRay()
	if s.mode == "place" or s.mode == "move" then
		if not s.ghost or not ray then
			return
		end
		-- The ghost's pivot is its base: put it exactly on the surface under
		-- the (grid-snapped) cursor, every frame, for new items and moves alike.
		local exclude = if s.moving then { s.moving.model } else nil
		-- A path lies on the ground, also over other paths: the server stacks them in thin layers.
		local isPath = PathLayers.isPath(s.ghost:GetAttribute("ItemId") or "")
		if isPath then
			exclude = exclude or {}
			local items = s.plotModel:FindFirstChild("Items")
			for _, model in if items then items:GetChildren() else {} do
				if PathLayers.isPath(model:GetAttribute("ItemId") or "") then
					table.insert(exclude :: { Instance }, model)
				end
			end
		end
		local base = Placement.groundPoint(ray, snapStep(), s.plotCF, s.groundY, exclude)
		if not base then
			return
		end
		local cf = Placement.makeCFrame(base, s.yaw, s.plotCF)
		if s.lastCF ~= cf then
			s.lastCF = cf
			s.ghost:PivotTo(if isPath then cf + Vector3.new(0, PathLayers.MAX_LIFT, 0) else cf)
			local valid = Placement.isValid(cf, s.ghostSize, s.plotCF, s.landSize, s.groundY)
			s.valid = valid
			Placement.setGhostValid(s.ghostHighlight, valid)
		end
	elseif s.mode == "fence" then
		if s.fence then
			local point = if ray then surfacePoint(ray, nil) else nil
			s.fence:update(point, shiftDown())
		end
	elseif s.mode == "select" and not s.touchMode then
		-- hover outline
		local hovered: Model? = nil
		if ray then
			local result = Placement.raycast(ray, "select", nil)
			if result then
				local model, plot = Placement.placedModelFrom(result.Instance)
				if model and plot == s.plotModel then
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
			notify("Place it inside your unlocked land (the glowing border).", "error")
			return
		end
		local itemId = s.itemId
		if State.count(itemId) <= 0 then
			notify("You're out of that item.", "error")
			deselectAndMode("select")
			return
		end
		s.busy = true
		local cf = s.lastCF
		local result = Net.call("Place", { itemId = itemId, cframe = cf })
		s.busy = false
		if result.ok then
			pcall(sparkleAt, cf.Position)
			-- keep the item selected for quick repeats while some are left
			task.defer(function()
				if session == s and s.mode == "place" and s.itemId == itemId and State.count(itemId) <= 0 then
					deselectAndMode("select")
				end
			end)
		end
	elseif s.mode == "move" then
		if not s.lastCF or not s.moving then
			return
		end
		if not s.valid then
			notify("It has to stay inside your unlocked land.", "error")
			return
		end
		s.busy = true
		local cf = s.lastCF
		local uid = s.moving.uid
		local result = Net.call("Move", { uid = uid, cframe = cf })
		s.busy = false
		if result.ok and session == s then
			pcall(sparkleAt, cf.Position)
			local model = s.moving and s.moving.model
			deselectAndMode("select")
			if model and model.Parent then
				selectModel(model)
			end
		end
	elseif s.mode == "fence" then
		if s.fence then
			s.fence:click()
		end
	end
end

local function cancel(): boolean
	local s = session
	if not s then
		return false
	end
	if s.mode == "move" then
		local model = s.moving and s.moving.model
		deselectAndMode("select")
		if model and model.Parent then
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
		s.yaw = (s.yaw + degrees) % 360
		s.lastCF = nil -- force a refresh
	elseif s.mode == "select" and s.selected then
		rotateSelected(degrees)
	end
end

local function cycleGrid()
	local s = session
	s.snapIndex = s.snapIndex % #SNAPS + 1
	local snap = SNAPS[s.snapIndex]
	s.ui:setGrid(snap.label, snap.short)
	s.lastCF = nil
end

-- Selects one of your own items; a fence also shows its pen's space.
local function selectClicked(model: Model, viewportPos: Vector2)
	selectModel(model)
	if Placement.isFence(model) then
		EnclosurePopup.show(model, viewportPos)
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
			-- touch: a tap aims; the check button confirms
			s.touchPoint = position
			s.lastCF = nil
			return
		end
		confirm()
		return
	end
	local ray = Placement.screenRay(position, isViewportPoint)
	if not ray then
		return
	end
	local result = Placement.raycast(ray, "select", nil)
	local model, plot = nil, nil
	if result then
		model, plot = Placement.placedModelFrom(result.Instance)
	end
	local viewportPos = if isViewportPoint then position else position + Placement.guiInset()
	if BuildMode.onClick and BuildMode.onClick(viewportPos, result and result.Instance, not isViewportPoint) then
		return
	end
	if model and plot == s.plotModel and plot ~= nil then
		selectClicked(model, viewportPos)
	elseif model and Placement.isFence(model) then
		-- someone else's fence: just show the pen info
		deselect()
		EnclosurePopup.show(model, viewportPos)
	else
		deselect()
	end
end

---------------------------------------------------------------------------
-- Enter / exit
---------------------------------------------------------------------------
function BuildMode.enter(itemId: string?)
	if session then
		if itemId then
			pickItem(itemId)
		end
		return
	end
	local plotId = State.current.plotId
	if not plotId then
		notify(if State.received then "You don't have a farm yet - all 12 are taken. Try again soon!" else "Still loading your farm...", "info")
		return
	end
	local plotCF = Placement.plotFrame(plotId)
	if not plotCF then
		return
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
		snapIndex = 1,
		busy = false,
		touchMode = lastInputIsTouch(),
		touchPoint = nil,
	}
	session = s
	BuildMode.active = true

	s.selectHighlight = maid:give(Instance.new("Highlight"))
	s.selectHighlight.Name = "SelectHighlight"
	s.selectHighlight.FillColor = Placement.SELECT_COLOR
	s.selectHighlight.OutlineColor = Placement.SELECT_COLOR
	s.selectHighlight.FillTransparency = 0.82
	s.selectHighlight.OutlineTransparency = 0
	s.selectHighlight.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
	s.selectHighlight.Enabled = false
	s.selectHighlight.Parent = Placement.clientFolder()
	s.hoverHighlight = maid:give(Instance.new("Highlight"))
	s.hoverHighlight.Name = "HoverHighlight"
	s.hoverHighlight.FillColor = Placement.HOVER_COLOR
	s.hoverHighlight.OutlineColor = Placement.HOVER_COLOR
	s.hoverHighlight.FillTransparency = 0.93
	s.hoverHighlight.OutlineTransparency = 0.45
	s.hoverHighlight.DepthMode = Enum.HighlightDepthMode.Occluded
	s.hoverHighlight.Enabled = false
	s.hoverHighlight.Parent = Placement.clientFolder()

	s.ui = BuildUI.create({
		onSelectTool = function()
			deselectAndMode("select")
		end,
		onPickItem = pickItem,
		onCycleGrid = cycleGrid,
		onExit = function()
			BuildMode.exit()
		end,
		onRotate = rotate,
		onConfirm = confirm,
		onCancel = function()
			cancel()
		end,
	})
	s.ui:setTouch(s.touchMode)
	maid:give(function()
		s.ui:destroy()
	end)

	refreshPlot()
	if not s.plotModel then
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

	-- far from home? say how to get there
	local player = Context.player
	local character = player and player.Character
	local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if hrp and (hrp.CFrame.Position - plotCF.Position).Magnitude > HOME_RANGE then
		notify("Build mode works on your own farm. Press My Farm to go home.", "info")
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
		if s.mode == "place" and s.itemId and State.count(s.itemId) <= 0 then
			deselectAndMode("select")
		elseif s.mode == "fence" and s.itemId and State.count(s.itemId) <= 0 and not (s.fence and s.fence:hasStart()) then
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
	local rightDown: { pos: Vector2, t: number }? = nil
	maid:give(UserInputService.InputBegan:Connect(function(input, processed)
		if session ~= s then
			return
		end
		local t = input.UserInputType
		if t == Enum.UserInputType.MouseButton1 then
			if not processed then
				mouseDown = UserInputService:GetMouseLocation()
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
			if not cancel() then
				BuildMode.exit()
			end
			return
		end
		if processed then
			return
		end
		if key == Enum.KeyCode.G then
			cycleGrid()
		elseif key == Enum.KeyCode.R then
			rotate(if shiftDown() then -15 else 15)
		elseif key == Enum.KeyCode.T then
			rotate(-15)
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
		if t == Enum.UserInputType.MouseButton1 then
			local down = mouseDown
			mouseDown = nil
			if down then
				local up = UserInputService:GetMouseLocation()
				if (up - down).Magnitude <= 8 then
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
	maid:give(UserInputService.TouchTapInWorld:Connect(function(position, processedByUI)
		if session ~= s or processedByUI then
			return
		end
		s.touchMode = true
		s.ui:setTouch(true)
		worldClick(position, false)
	end))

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
