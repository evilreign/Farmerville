-- A small made-up farm, and as much of Roblox as build mode needs, for tests that play the real
-- BuildMode, Fingers, FenceTool and Placement with taps, a mouse or a gamepad.
--   local F = require("./farm")
--   F.stubs[path] = module    stands in for a file; before F.load(path)
-- What a test changes as it goes: F.lastInput, F.mouseAt, F.covered, F.sent, F.notices, F.clock,
-- F.answers (what the server says to a request, by name).
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local CFrame, Vector2, Vector3, Instance, Enum = roblox.CFrame, roblox.Vector2, roblox.Vector3, roblox.Instance, roblox.Enum

local F: any = { sent = {}, answers = {}, notices = {}, covered = false, clock = 100, problems = {} }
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

F.lastInput, F.mouseAt = Enum.UserInputType.Touch, Vector2.zero
local UIS = { TouchEnabled = true, MouseEnabled = false }
for _, name in { "InputBegan", "InputChanged", "InputEnded", "TouchMoved", "TouchEnded", "WindowFocusReleased" } do
	UIS[name] = signal()
end
function UIS.GetLastInputType()
	return F.lastInput
end
function UIS.GetMouseLocation()
	return F.mouseAt
end
function UIS.IsKeyDown()
	return false
end
local actions = {}
local GuiService = { TouchControlsEnabled = true, GetGuiInset = function()
	return INSET
end }
local rendered = signal()
local services = {
	UserInputService = UIS,
	GuiService = GuiService,
	RunService = { RenderStepped = rendered },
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
local Net = { call = function(name, payload)
	table.insert(F.sent, { name = name, payload = payload })
	if name == "Move" then
		for _, model in items:GetChildren() do
			if model:GetAttribute("Uid") == payload.uid then
				model:PivotTo(payload.cframe)
			end
		end
	elseif name == "Place" then
		put("new" .. #F.sent, build(payload.itemId, SIZES[payload.itemId]), 0, 0):PivotTo(payload.cframe)
		State.current.inventory[payload.itemId] -= 1
	end
	local answer = F.answers[name]
	return if answer then answer(payload) else { ok = true }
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
services.ReplicatedStorage.WaitForChild = services.ReplicatedStorage.FindFirstChild
local anything = setmetatable({}, { __index = function()
	return function() end
end })
local stubs = {
	["src/client/State"] = State,
	["src/client/Net"] = Net,
	["src/client/Context"] = {},
	["src/client/TouchTap"] = {
		isTap = function(seconds, moved)
			return seconds <= 0.45 and moved <= 14
		end,
		under = function()
			return F.onStick == true, F.covered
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
			setPad = function() end,
			setSnap = function(_, on)
				ui.snap = on
			end,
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
		table.insert(F.notices, text)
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
		return F.clock
	end },
	warn = function(...)
		table.insert(F.problems, table.concat({ ... }, " "))
	end,
}
-- The one-second poll for the plot never comes round here.
env.task.spawn = function(f, ...)
	local co = coroutine.create(f)
	local ok, err = coroutine.resume(co, ...)
	if not ok then
		table.insert(F.problems, tostring(err))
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
		-- It knows where things are on the screen, but nothing here works it out: a test can say.
		source = string.gsub(string.gsub(source, "%.AbsoluteSize", ".TestSize"), "%.AbsolutePosition", ".TestPosition")
		source = string.gsub(source, "pcall%(sparkleAt, cf.Position%)", "")
		loaded[path] = luau.load(source, { debugName = path, environment = own })()
	end
	return loaded[path]
end

---------------------------------------------------------------------------
-- Fingers. True: the camera or the thumbstick heard of it.
---------------------------------------------------------------------------
local function frame()
	F.clock += 1 / 60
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
	F.clock += 0.05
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

local parts = {
	workspace = workspace, camera = camera, INSET = INSET, UIS = UIS, GuiService = GuiService, actions = actions, services = services,
	stubs = stubs, env = env, load = load, node = node, signal = signal, State = State, ui = ui, plot = plot, items = items, HALF = HALF, SIZES = SIZES,
	pivotOf = pivotOf, build = build, buildFence = buildFence, put = put,
	frame = frame, down = down, move = move, up = up, tap = tap, drag = drag, screen = screen,
	hotbar = function()
		return load("src/client/UI/HotbarShown").get()
	end,
}
for name, value in parts do
	F[name] = value
end

-- The barn, and the camera in front of the farm.
function F.barn()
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
	return barn
end

return F
