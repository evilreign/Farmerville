-- Build mode on a phone, and moving fences: plays taps and drags through the real
-- BuildMode, Fingers, FenceTool and Placement on a small made-up farm.
--   lune run tests/build_touch/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local CFrame, Vector2, Vector3, Instance, Enum = roblox.CFrame, roblox.Vector2, roblox.Vector3, roblox.Instance, roblox.Enum

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function signal()
	local list = {}
	return {
		Connect = function(_, f)
			local entry = { f = f }
			table.insert(list, entry)
			return { Disconnect = function()
				entry.f = nil
			end }
		end,
		Fire = function(_, ...)
			for _, entry in table.clone(list) do
				if entry.f then
					entry.f(...)
				end
			end
		end,
	}
end

---------------------------------------------------------------------------
-- The parts of Roblox that build mode uses
---------------------------------------------------------------------------
local workspace = Instance.new("Folder")
local INSET = Vector2.new(0, 58)
local camera = { ViewportSize = Vector2.new(844, 390), CFrame = CFrame.new() }
local TAN = math.tan(math.rad(35))
function camera:ViewportPointToRay(x, y)
	local size = self.ViewportSize
	local way = Vector3.new((x / size.X * 2 - 1) * TAN * size.X / size.Y, (1 - y / size.Y * 2) * TAN, -1)
	return roblox.Ray.new(self.CFrame.Position, self.CFrame:VectorToWorldSpace(way).Unit)
end
function camera:ScreenPointToRay(x, y)
	return self:ViewportPointToRay(x + INSET.X, y + INSET.Y)
end
function camera:WorldToViewportPoint(p)
	local l, size = self.CFrame:PointToObjectSpace(p), self.ViewportSize
	local z = -l.Z
	return Vector3.new((l.X / z / (TAN * size.X / size.Y) + 1) / 2 * size.X, (1 - l.Y / z / TAN) / 2 * size.Y, z), z > 0
end
function camera:WorldToScreenPoint(p)
	local v = self:WorldToViewportPoint(p)
	return Vector3.new(v.X - INSET.X, v.Y - INSET.Y, v.Z)
end

local function pivotOf(model)
	return model:GetAttribute("Pivot") or CFrame.new()
end
roblox.implementMethod("Model", "GetPivot", pivotOf)
roblox.implementMethod("Model", "PivotTo", function(self, to)
	local by = to * pivotOf(self):Inverse()
	self:SetAttribute("Pivot", to)
	for _, d in self:GetDescendants() do
		if d:IsA("BasePart") then
			d.CFrame = by * d.CFrame
		end
	end
end)
roblox.implementProperty("Model", "AncestryChanged", function()
	return signal()
end)
roblox.implementProperty("BasePart", "LocalTransparencyModifier", function()
	return 0
end, function() end)
roblox.implementMethod("Folder", "TestCamera", function()
	return camera
end)
for _, name in { "ChildAdded", "ChildRemoved" } do
	roblox.implementProperty("Folder", name, function()
		return signal()
	end)
end
-- Boxes and flat ground at height 0 are all there is to hit.
roblox.implementMethod("Folder", "Raycast", function(_, from, way, params)
	local best, hit, normal = 1, nil, nil
	for _, part in workspace:GetDescendants() do
		if not part:IsA("BasePart") or part.CanQuery == false then
			continue
		end
		local listed = false
		for _, x in params.FilterDescendantsInstances do
			listed = listed or part == x or part:IsDescendantOf(x)
		end
		if listed ~= (params.FilterType == Enum.RaycastFilterType.Include) then
			continue
		end
		local o, d = part.CFrame:PointToObjectSpace(from), part.CFrame:VectorToObjectSpace(way)
		local near, far, side = -math.huge, math.huge, nil
		for _, axis in { "X", "Y", "Z" } do
			local half = part.Size[axis] / 2
			if math.abs(d[axis]) < 1e-9 then
				if math.abs(o[axis]) > half then
					near = math.huge
				end
			else
				local a, b = (-half - o[axis]) / d[axis], (half - o[axis]) / d[axis]
				if math.min(a, b) > near then
					near = math.min(a, b)
					local n = -math.sign(d[axis])
					side = Vector3.new(if axis == "X" then n else 0, if axis == "Y" then n else 0, if axis == "Z" then n else 0)
				end
				far = math.min(far, math.max(a, b))
			end
		end
		if near >= 0 and near <= far and near < best then
			best, hit, normal = near, part, part.CFrame:VectorToWorldSpace(side)
		end
	end
	return if hit then { Instance = hit, Position = from + way * best, Normal = normal, Distance = way.Magnitude * best } else nil
end)

local lastInput = Enum.UserInputType.Touch
local mouseAt = Vector2.zero
local UIS = { TouchEnabled = true, MouseEnabled = false }
for _, name in { "InputBegan", "InputChanged", "InputEnded", "TouchMoved", "TouchEnded" } do
	UIS[name] = signal()
end
function UIS.GetLastInputType()
	return lastInput
end
function UIS.GetMouseLocation()
	return mouseAt
end
function UIS.IsKeyDown()
	return false
end
local actions = {}
local GuiService = { TouchControlsEnabled = true, GetGuiInset = function()
	return INSET
end }
local hotbar = true
local rendered = signal()
local services = {
	UserInputService = UIS,
	GuiService = GuiService,
	RunService = { RenderStepped = rendered },
	StarterGui = { SetCoreGuiEnabled = function(_, _, on)
		hotbar = on
	end, GetCoreGuiEnabled = function()
		return hotbar
	end },
	ContextActionService = {
		BindActionAtPriority = function(_, name, f)
			actions[name] = f
		end,
		UnbindAction = function(_, name)
			actions[name] = nil
		end,
	},
	Players = { GetPlayers = function()
		return {}
	end },
}

---------------------------------------------------------------------------
-- The farm
---------------------------------------------------------------------------
local HALF = 48
local ground = Instance.new("Part")
ground.Name, ground.Size, ground.CFrame = "Ground", Vector3.new(600, 2, 600), CFrame.new(0, -1, 0)
ground.Parent = workspace
local plot = Instance.new("Model")
plot:SetAttribute("PlotId", 1)
plot.Parent = workspace
local items = Instance.new("Folder")
items.Name = "Items"
items.Parent = plot
local SIZES = { trough_wooden = Vector3.new(8, 3, 3), path_brick = Vector3.new(8, 0.4, 8), deco_gnome = Vector3.new(2, 3, 2) }
local function build(id: string, size)
	local model = Instance.new("Model")
	model:SetAttribute("ItemId", id)
	local root = Instance.new("Part")
	root.Name, root.Size, root.Transparency = "Root", size, 1
	root.CFrame = CFrame.new(0, size.Y / 2, 0)
	root.Parent = model
	model.PrimaryPart = root
	return model
end
local function buildFence(id, length, gate)
	local model = build(id, Vector3.new(length, 5, 1.2))
	model:SetAttribute("FenceLength", length)
	model:SetAttribute("Gate", gate)
	return model
end
local function put(uid: string, model, x, z, yaw)
	model:SetAttribute("Uid", uid)
	model.Parent = items
	model:PivotTo(CFrame.new(x, 0, z) * CFrame.Angles(0, math.rad(yaw or 0), 0))
	return model
end
local sent = {}
local State = { received = true, current = { plotId = 1, inventory = {}, barnTier = 1, upgrades = { well = 1 } }, Changed = signal() }
function State.plotModel()
	return plot
end
function State.landSize()
	return HALF * 2
end
function State.count(id)
	return State.current.inventory[id] or 0
end
local ui = {}
local notices = {}
local Net = { call = function(name, payload)
	table.insert(sent, { name = name, payload = payload })
	if name == "Move" then
		for _, model in items:GetChildren() do
			if model:GetAttribute("Uid") == payload.uid then
				model:PivotTo(payload.cframe)
			end
		end
	elseif name == "Place" then
		put("new" .. #sent, build(payload.itemId, SIZES[payload.itemId]), 0, 0):PivotTo(payload.cframe)
		State.current.inventory[payload.itemId] -= 1
	end
	return { ok = true }
end }

local node
node = function(path: string)
	return setmetatable({ path = path }, { __index = function(_, name)
		if name == "Parent" then
			return node((string.gsub(path, "/[^/]+$", "")))
		elseif name == "IsA" then
			return function()
				return true
			end
		elseif name == "FindFirstChild" or name == "WaitForChild" then
			return function(_, child)
				return node(path .. "/" .. child)
			end
		end
		return node(path .. "/" .. name)
	end })
end
services.ReplicatedStorage = { FindFirstChild = function(_, name)
	return if name == "Shared" then node("src/shared") else nil
end }
local anything = setmetatable({}, { __index = function()
	return function() end
end })
local covered = false
local stubs = {
	["src/client/State"] = State,
	["src/client/Net"] = Net,
	["src/client/Context"] = {},
	["src/client/TouchTap"] = {
		isTap = function(seconds, moved)
			return seconds <= 0.45 and moved <= 14
		end,
		under = function()
			return false, covered
		end,
	},
	["src/client/Build/Overlay"] = anything,
	["src/client/Build/Prompts"] = { inReach = function()
		return false
	end },
	["src/client/Build/BuildUI"] = { create = function(callbacks)
		ui.callbacks = callbacks
		return {
			setMode = function(_, mode)
				ui.mode = mode
			end,
			setActions = function(_, buttons)
				ui.actions = buttons
			end,
			setTouch = function() end,
			setSnap = function() end,
			destroy = function() end,
		}
	end, tile = function() end },
	["src/client/UI/Bubble"] = { create = function()
		return { label = {}, setText = function() end }
	end },
	["src/client/UI/Theme"] = { Colors = setmetatable({}, { __index = function()
		return roblox.Color3.new()
	end }), hex = function()
		return ""
	end, list = function() end },
	["src/client/UI/Components"] = { currentScale = 1, frame = function()
		return Instance.new("Frame")
	end },
	["src/client/UI/Notifications"] = { show = function(text)
		table.insert(notices, text)
	end },
	["src/client/UI/EnclosurePopup"] = anything,
	["src/client/Util"] = anything,
	["src/shared/AnimalNav"] = {},
	["src/shared/Models/Well"] = {},
	["src/shared/Models"] = { build = function(id)
		return build(id, SIZES[id])
	end, buildFence = buildFence },
	["src/shared/Config/WorldLayout"] = { GROUND_Y = 0, PLOTS = { { cframe = CFrame.new() } } },
}
local clock = 100
local problems = {}
local env = {
	game = { GetService = function(_, name)
		return services[name] or { PromptShown = signal(), PromptHidden = signal() }
	end },
	workspace = workspace,
	RaycastParams = { new = function()
		return {}
	end },
	task = { spawn = function(f, ...)
		f(...)
	end, defer = function(f)
		f()
	end, delay = function() end, wait = function()
		coroutine.yield()
	end },
	os = { clock = function()
		return clock
	end },
	warn = function(...)
		table.insert(problems, table.concat({ ... }, " "))
	end,
}
-- The one-second poll for the plot never comes round here.
env.task.spawn = function(f, ...)
	local co = coroutine.create(f)
	local ok, err = coroutine.resume(co, ...)
	if not ok then
		table.insert(problems, tostring(err))
	end
end
for name, value in roblox do
	env[name] = env[name] or value
end
local loaded = {}
local function load(path: string)
	if stubs[path] then
		return stubs[path]
	elseif loaded[path] == nil then
		local own = table.clone(env)
		own.script = node(path)
		own.require = function(at)
			return load(at.path)
		end
		local source = fs.readFile(path .. ".luau")
		-- Lune has no CurrentCamera, and no particles.
		source = string.gsub(source, "workspace%.CurrentCamera", "workspace:TestCamera()")
		source = string.gsub(source, "pcall%(sparkleAt, cf.Position%)", "")
		loaded[path] = luau.load(source, { debugName = path, environment = own })()
	end
	return loaded[path]
end
local BuildMode = load("src/client/Build/BuildMode")

---------------------------------------------------------------------------
-- Fingers. True: the camera or the thumbstick heard of it.
---------------------------------------------------------------------------
local function frame()
	clock += 1 / 60
	rendered:Fire()
end
local function send(input, state): boolean
	local result = Enum.ContextActionResult.Pass
	input.UserInputState = state
	if actions.FV_BuildDrag then
		result = actions.FV_BuildDrag("FV_BuildDrag", state, input)
	end
	if state == Enum.UserInputState.Change then
		UIS.TouchMoved:Fire(input)
	elseif state == Enum.UserInputState.End then
		UIS.TouchEnded:Fire(input)
	end
	frame()
	return result ~= Enum.ContextActionResult.Sink
end
local function down(at)
	local input = { Position = Vector3.new(at.X, at.Y, 0) }
	return input, send(input, Enum.UserInputState.Begin)
end
local function move(input, to): boolean
	local from, leaked = input.Position, false
	for i = 1, 12 do
		input.Position = from:Lerp(Vector3.new(to.X, to.Y, 0), i / 12)
		leaked = send(input, Enum.UserInputState.Change) or leaked
	end
	return leaked
end
local function up(input)
	send(input, Enum.UserInputState.End)
end
local function tap(at)
	local input = down(at)
	clock += 0.05
	up(input)
end
local function drag(from, to): boolean
	local input, leaked = down(from)
	leaked = move(input, to) or leaked
	up(input)
	return leaked
end
local function screen(x, y, z)
	local p = camera:WorldToScreenPoint(Vector3.new(x, y, z))
	return Vector2.new(p.X, p.Y)
end
local function selected(): string?
	local s = BuildMode.getSession()
	return s and s.selected and s.selected.uid
end
local function press(name: string)
	for _, b in ui.actions do
		if b.text == name then
			b.fn()
			frame()
			return
		end
	end
	error("no button " .. name)
end
local function at(model): string
	local p = pivotOf(model).Position
	return string.format("%.2f, %.2f, %.2f", p.X, p.Y, p.Z)
end
local function ghost()
	return BuildMode.getSession().lastCF.Position
end

local trough = put("trough", build("trough_wooden", SIZES.trough_wooden), 8, 4)
local gnome = put("gnome", build("deco_gnome", SIZES.deco_gnome), -8, 8)
local path = put("path", build("path_brick", SIZES.path_brick), -8, 0)
local barn = build("barn", Vector3.new(16, 12, 16))
barn:SetAttribute("Uid", "barn")
barn:SetAttribute("BarnTier", 1)
barn.Name = "Barn"
barn.Parent = plot
barn:PivotTo(CFrame.new(0, 0, 34))
camera.CFrame = CFrame.lookAt(Vector3.new(0, 26, -30), Vector3.new(0, 0, 6))
if camera.CFrame.LookVector.Z < 0 then -- Lune before 0.11 turns lookAt round
	camera.CFrame = CFrame.new(0, 26, -30) * CFrame.Angles(0, math.pi, 0) * CFrame.Angles(math.rad(-36), 0, 0)
end

BuildMode.enter()
frame()

---------------------------------------------------------------------------
-- Picking
---------------------------------------------------------------------------
tap(screen(8, 1.5, 4))
check("a tap selects what is under it", selected() == "trough", selected())
check("its buttons are on the screen, not over it", ui.actions ~= nil and #ui.actions == 3)
tap(screen(-8, 1.5, 8) + Vector2.new(20, 0))
check("a tap just beside a small thing selects it", selected() == "gnome", selected())
tap(screen(-8, 0.4, -2))
check("a tap on a path selects the path", selected() == "path", selected())
tap(screen(20, 0, 20))
check("a tap on the grass selects nothing", selected() == nil)
notices = {}
tap(screen(0, 6, 26))
check("the barn can't be picked, and says why", selected() == nil and notices[1] == "The barn can't be moved.", notices[1])

---------------------------------------------------------------------------
-- Moving
---------------------------------------------------------------------------
check("the thumbstick works while nothing is held", GuiService.TouchControlsEnabled)
sent = {}
local before = at(trough)
local leaked = drag(screen(8, 1.5, 4), screen(16, 1.5, 12))
check("dragging an item doesn't turn the camera or walk", not leaked)
check("the item went along", (ghost() - Vector3.new(16, 0, 12)).Magnitude < 2.9, ghost())
check("nothing is sent before the check button", #sent == 0 and at(trough) == before)
check("the check button and the turn buttons are there", ui.mode == "move")
check("the thumbstick is off while it is held", not GuiService.TouchControlsEnabled)
local was = ghost()
local view = camera.CFrame
camera.CFrame = CFrame.Angles(0, 0.4, 0) * view
frame()
check("it stays when the camera turns", (ghost() - was).Magnitude < 1e-3)
camera.CFrame = view
frame()
leaked = drag(screen(-20, 0, 0), screen(-24, 0, 0))
check("a finger anywhere else moves it as well", not leaked and math.abs(ghost().X - was.X + 4) < 0.1 and math.abs(ghost().Z - was.Z) < 0.1, ghost())
was = ghost()
local one = down(screen(0, 0, 0))
move(one, screen(4, 0, 0))
local held = ghost()
local two, passed = down(screen(20, 0, 0))
local turned = move(two, screen(0, 0, 0))
move(one, screen(20, 0, 0))
check("a second finger looks around, and the item stays", passed and turned and (ghost() - held).Magnitude < 1e-3)
up(two)
up(one)
check("and after both are up", (ghost() - held).Magnitude < 1e-3)
ui.callbacks.onTurn(-1)
frame()
check("it turns", BuildMode.getSession().yaw == 270)
lastInput = Enum.UserInputType.Accelerometer
frame()
check("tilting the phone changes nothing", BuildMode.getSession().touchMode and (ghost() - held).Magnitude < 1e-3)
lastInput = Enum.UserInputType.Touch
ui.callbacks.onConfirm()
frame()
check("the check button puts it there", #sent == 1 and sent[1].name == "Move" and (pivotOf(trough).Position - held).Magnitude < 1e-3 and selected() == "trough")
check("the thumbstick is back", GuiService.TouchControlsEnabled)
press("Move")
check("Move leaves it where it is", ui.mode == "move" and (ghost() - held).Magnitude < 1e-3)
tap(screen(0, 0, 8))
check("a tap sends it there", (ghost() - Vector3.new(0, 0, 8)).Magnitude < 0.1, ghost())
ui.callbacks.onCancel()
frame()
check("cancel leaves it where it was", #sent == 1 and (pivotOf(trough).Position - held).Magnitude < 1e-3 and ui.mode == "select")
tap(screen(-24, 0, 14))
check("grass is the camera's", selected() == nil and drag(screen(-24, 0, 14), screen(-24, 0, 4)))
check("so is a path that isn't selected", drag(screen(-8, 0.4, -2), screen(0, 0, -2)) and ui.mode == "select")
covered = true
check("a button keeps its own touch", drag(screen(-8, 1.5, 8), screen(0, 0, 0)) and ui.mode == "select")
covered = false

---------------------------------------------------------------------------
-- Placing
---------------------------------------------------------------------------
State.current.inventory.trough_wooden = 2
sent = {}
ui.callbacks.onPickItem("trough_wooden")
frame()
check("a new item starts on the land, in sight", BuildMode.getSession().valid, ghost())
was = ghost()
ui.callbacks.onConfirm()
frame()
check("placed", #sent == 1 and sent[1].name == "Place")
-- It is still turned: 3 studs wide, so one step of the grid further.
check("the next one stands beside it", math.abs(ghost().X - was.X) == 4 and ghost().Y == was.Y, ghost())
ui.callbacks.onConfirm()
frame()
check("after the last one the hand is empty", ui.mode == "select" and GuiService.TouchControlsEnabled)

---------------------------------------------------------------------------
-- Fences
---------------------------------------------------------------------------
for _, model in items:GetChildren() do
	model:Destroy()
end
barn:Destroy()
tap(screen(20, 0, 20))
-- A run of 5-stud sections, whose middles aren't on the grid.
local a = put("a", buildFence("fence_t2", 5), -5.5, 4)
put("b", buildFence("fence_t2", 5), -0.5, 4)
local c = put("c", buildFence("fence_t2", 5, 1), 4.5, 4)
sent = {}
leaked = drag(screen(-5.5, 2.5, 4), screen(3.6, 2.5, 13))
check("a fence can be dragged straight away", not leaked and ui.mode == "move")
drag(screen(0, 0, 0), screen(-0.3, 0, -0.4))
ui.callbacks.onCancel()
frame()
tap(screen(4.5, 2.5, 4))
check("a gate is selected with its buttons", selected() == "c" and #ui.actions == 5)
press("Move")
tap(screen(10, 0, 12))
ui.callbacks.onTurn(1)
frame()
tap(screen(1.4, 0, 6.8))
check("turned, its end meets the corner", (ghost() - Vector3.new(2, 0, 6.5)).Magnitude < 0.01, ghost())
ui.callbacks.onConfirm()
frame()
check("the corner is kept when placed", (pivotOf(c).Position - Vector3.new(2, 0, 6.5)).Magnitude < 0.01, at(c))
press("Move")
tap(screen(20, 0, 14))
local lone = ghost()
check("by itself its end is on the grid", math.abs((lone.Z + 2.5) % 4) < 0.01 or math.abs((lone.Z - 2.5) % 4) < 0.01, lone)
ui.callbacks.onCancel()
frame()
-- Back into its own gap, with a trough in the way of the finger.
put("t", build("trough_wooden", SIZES.trough_wooden), 4, 1)
tap(screen(-5.5, 2.5, 4))
press("Move")
tap(screen(-5, 0, 4.6))
check("a fence goes back into the run", (ghost() - Vector3.new(-5.5, 0, 4)).Magnitude < 0.01, ghost())
tap(screen(4.5, 0, 3.6))
check("it stands on the ground, not on what is in front", ghost().Y == 0 and (ghost() - Vector3.new(4.5, 0, 4)).Magnitude < 0.01, ghost())
ui.callbacks.onCancel()
frame()

-- At the edge of the land a fence stands 0.6 studs in.
local FenceTool = load("src/client/Build/FenceTool")
local function section(point, yaw, length, ends)
	return FenceTool.placeSection({ point = point, yaw = yaw, length = length, ends = ends or {}, barn = nil, items = items, step = 4, reach = 2, plotCF = CFrame.new(), landSize = HALF * 2, groundY = 0 })
end
local Placement = load("src/client/Build/Placement")
local inside = true
for _, yaw in { 0, 90, 180, 45 } do
	for _, p in { Vector3.new(0, 0, 47.4), Vector3.new(47.4, 0, 4), Vector3.new(-48, 0, -48), Vector3.new(44, 0, 47) } do
		local to = section(p, yaw, 8)
		local cf = Placement.makeCFrame(to, yaw, CFrame.new())
		local near = (to - p).Magnitude <= 6
		if yaw ~= 45 and math.abs(p.X) + math.abs(p.Z) < 90 and (yaw % 180 == 0) == (p.X == 0) then
			inside = inside and near and Placement.isValid(cf, Vector3.new(8, 5, 1.2), CFrame.new(), HALF * 2, 0)
		end
	end
end
check("a fence along the edge can be put back there", inside)

---------------------------------------------------------------------------
-- The same with a mouse
---------------------------------------------------------------------------
lastInput, UIS.MouseEnabled, UIS.TouchEnabled = Enum.UserInputType.MouseMovement, true, false
frame()
check("a mouse switches it to the computer's controls", not BuildMode.getSession().touchMode and GuiService.TouchControlsEnabled)
sent = {}
local home = pivotOf(a).Position
local function mouse(to)
	mouseAt = to
	UIS.InputChanged:Fire({ UserInputType = Enum.UserInputType.MouseMovement })
	frame()
end
local function mouseDrag(from, to)
	mouse(from + INSET)
	UIS.InputBegan:Fire({ UserInputType = Enum.UserInputType.MouseButton1 }, false)
	for i = 1, 12 do
		mouse(from:Lerp(to, i / 12) + INSET)
	end
	UIS.InputEnded:Fire({ UserInputType = Enum.UserInputType.MouseButton1 })
	frame()
end
mouseDrag(screen(-5.5, 2.5, 4), screen(4.2, 2.5, 4.4))
check("a mouse drag puts a fence in line at once", #sent == 1 and (pivotOf(a).Position - Vector3.new(4.5, 0, 4)).Magnitude < 0.01, at(a))
mouseDrag(screen(4.5, 4, 4), screen(-5.2, 4, 4.3))
check("and back", (pivotOf(a).Position - home).Magnitude < 0.01, at(a))
BuildMode.exit()
check("closed", actions.FV_BuildDrag == nil and hotbar and GuiService.TouchControlsEnabled)
check("no warnings", #problems == 0, table.concat(problems, "; "))
if failed > 0 then
	error(failed .. " failed")
end
