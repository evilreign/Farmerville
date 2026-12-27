-- The basics for someone who has never played Roblox, against a small stand-in for it.
--   lune run tests/tutorial/basics.luau
-- 1. On a computer, a phone and a gamepad: who does what it says gets through every step.
-- 2. Who does nothing at all gets through too, in under six minutes, and nothing is left over.
-- 3. Every step says something short and shows how: a picture, a finger, a button or a place.
-- 4. The pictures and the finger can be drawn, move, and go away.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Vector3, CFrame, Enum = roblox.Vector3, roblox.CFrame, roblox.Enum

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local function signal()
	local fns = {}
	return { count = function()
		return #fns
	end, Connect = function(_, f)
		table.insert(fns, f)
		return { Disconnect = function()
			table.remove(fns, table.find(fns, f))
		end }
	end, Fire = function(_, ...)
		for _, f in table.clone(fns) do
			f(...)
		end
	end }
end

-- An instance: remembers what is set, its parent and its children.
local parts = {}
local function make(class: string, props: { [string]: any }?): any
	local p: any = props or {}
	p.ClassName = class
	local children = {}
	local self: any
	self = setmetatable({}, {
		__index = function(_, key)
			if key == "Triggered" then
				p.Triggered = p.Triggered or signal()
			end
			return p[key]
		end,
		__newindex = function(_, key, value)
			if key == "Parent" and value ~= nil then
				table.insert(value.children or {}, self)
			end
			p[key] = value
		end,
	})
	p.children = children
	p.IsA = function(_, what)
		return what == class or what == "GuiObject" or (what == "BasePart" and class == "Part")
	end
	p.Destroy = function()
		p.gone = true
	end
	if p.Parent then
		table.insert(p.Parent.children, self)
	end
	if class == "Part" then
		table.insert(parts, self)
	end
	return self
end

local clock = 0
local device = "keys"
local menuOpened, menuClosed, jumped, frame = signal(), signal(), signal(), signal()
local gamepad: any = { MenuOpened = menuOpened, MenuClosed = menuClosed }
local services: { [string]: any } = {
	GuiService = gamepad,
	UserInputService = { JumpRequest = jumped },
	RunService = { RenderStepped = frame },
}
local fakeWorkspace: any = { Raycast = function(_, from, way)
	return if way.Y < 0 then { Position = Vector3.new(from.X, 0, from.Z) } else nil -- flat and open
end }
local stubs: { [string]: any }, loaded: { [string]: any } = {}, {}
local function node(path: string)
	return setmetatable({ path = path }, { __index = function(_, key)
		return node(if key == "Parent" then string.match(path, "^(.*)/[^/]+$") :: string else path .. "/" .. key)
	end })
end
local function load(path: string)
	if stubs[path] then
		return stubs[path]
	end
	if loaded[path] == nil then
		loaded[path] = luau.load(luau.compile(fs.readFile(path .. ".luau")), {
			debugName = path,
			environment = {
				game = { GetService = function(_, name)
					return services[name]
				end },
				script = node(path),
				require = function(n)
					return load(n.path)
				end,
				workspace = fakeWorkspace,
				os = { clock = function()
					return clock
				end },
				Instance = { new = make },
				RaycastParams = { new = function()
					return {}
				end },
				Vector3 = Vector3, Vector2 = roblox.Vector2, CFrame = CFrame, Color3 = roblox.Color3, UDim2 = roblox.UDim2, UDim = roblox.UDim, Enum = Enum,
			},
		})()
	end
	return loaded[path]
end

local C: any = { currentScale = 1, frame = function(p)
	return make("Frame", p)
end, label = function(p)
	return make("TextLabel", p)
end }
local screens = {}
function C.screen(name)
	local gui = make("ScreenGui", { Name = name })
	table.insert(screens, gui)
	return gui, make("Frame", { AbsoluteSize = roblox.Vector2.new(1033, 582) })
end
local colors = setmetatable({}, { __index = function()
	return roblox.Color3.new(1, 1, 1)
end })
stubs["src/client/UI/Components"] = C
stubs["src/client/UI/Theme"] = { Colors = colors, Fonts = {}, corner = function() end, stroke = function() end, textStroke = function() end }
stubs["src/client/Context"] = { playerGui = { FindFirstChild = function(_, name)
	return if name == "TouchGui" and device == "touch" then { FindFirstChild = function()
		return make("ImageButton")
	end } else nil
end } }
stubs["src/client/Tutorial/Tips"] = { device = function()
	return device
end }
local bagButton, closeButton = make("TextButton", { Name = "Inventory" }), make("TextButton", { Name = "Close" })
stubs["src/client/UI/Hud"] = { button = function()
	return bagButton
end }
local Window: any = { current = nil }
stubs["src/client/UI/Window"] = Window
stubs["src/client/Tutorial/Hands"] = { next = function()
	return if Window.current then { button = closeButton, text = "Close this" } else nil
end }

local Basics = load("src/client/Tutorial/Basics")
local root = make("Part", { Position = Vector3.new(0, 3, 0) })
root.Parent = {}
local humanoid = { MoveDirection = Vector3.zero }
local camera = { CFrame = CFrame.lookAt(Vector3.new(0, 10, 12), Vector3.new(0, 3, 0)), Focus = CFrame.new(0, 3, 0) }
fakeWorkspace.CurrentCamera = camera
local player: any = { Character = { FindFirstChild = function()
	return root
end, FindFirstChildOfClass = function()
	return humanoid
end } }

local DO: { [string]: (view: any) -> () } = {
	walk = function()
		humanoid.MoveDirection = Vector3.new(0, 0, -1)
		root.Position += Vector3.new(0, 0, -4)
	end,
	look = function()
		camera.CFrame *= CFrame.Angles(0, 0.3, 0)
	end,
	jump = function()
		jumped:Fire()
	end,
	zoom = function()
		camera.CFrame *= CFrame.new(0, 0, 3)
	end,
	prompt = function(view)
		local ball = parts[#parts]
		if view.label == "Walk here" then
			root.Position += (Vector3.new(view.at.X, 3, view.at.Z) - root.Position).Unit * 4
		else
			ball.children[1].Triggered:Fire()
		end
	end,
	bag = function(view)
		Window.current = if view.hint == "Inventory" then { name = "Inventory" } else nil
	end,
	close = function()
		Window.current = nil
	end,
	menu = function()
		menuOpened:Fire()
		menuClosed:Fire()
	end,
}

local function play(acts: boolean): (number, { string }, string?, number)
	root.Position, humanoid.MoveDirection, Window.current, gamepad.SelectedObject = Vector3.new(0, 3, 0), Vector3.zero, nil, nil
	table.clear(parts)
	local seconds, seen, bad, praise = 0, {}, nil, 0
	while seconds < 600 do
		humanoid.MoveDirection = Vector3.zero
		local view = Basics.look(player, 0.25)
		seconds += 0.25
		clock += 0.25
		if not view then
			break
		end
		if view.text == "Well done!" then
			praise += 1
			continue
		end
		local step = Basics.STEPS[tonumber(string.match(view.step, "^%d+")) :: number]
		if seen[#seen] ~= step then
			table.insert(seen, step)
		end
		if #view.text > 36 or #(view.detail or "") > 56 or not (view.picture or view.finger or view.hint or view.button or view.at) then
			bad = bad or view.text
		end
		if acts then
			DO[step](view)
		end
	end
	return seconds, seen, bad, praise
end

local all = table.concat(Basics.STEPS, " ")
for _, d in { "keys", "touch", "pad" } do
	device = d
	local seconds, seen, bad, praise = play(true)
	check(d .. ": gets through all of it, with praise for each", table.concat(seen, " ") == all and praise > 0 and seconds < 60, string.format("%.0f s", seconds))
	check(d .. ": few words, and always shows how", bad == nil, bad)
	seconds, seen, bad = play(false)
	check(d .. ": who does nothing isn't stuck", seconds < 360, string.format("%.0f s", seconds))
	check(d .. ": and that never needed more words either", bad == nil, bad)
	local left = 0
	for _, part in parts do
		left += if part.gone then 0 else 1
	end
	check(d .. ": nothing is left over", left == 0 and jumped.count() == 0 and menuOpened.count() == 0, left)
end
do
	device = "keys"
	local Raycast = fakeWorkspace.Raycast
	fakeWorkspace.Raycast = function(_, from, way)
		return { Position = from } -- walls all round
	end
	local seconds, seen = play(true)
	check("no room for the ball: goes on without it", not table.find(seen, "prompt") and seconds < 60, table.concat(seen, " "))
	fakeWorkspace.Raycast = Raycast
end

local KeyPictures = load("src/client/UI/KeyPictures")
local source = fs.readFile("src/client/Tutorial/Basics.luau")
local drawn, wrong = 0, nil
for name in string.gmatch(source, 'picture = "([^"]+)"') do
	local parent = make("Frame", {})
	local ok, clear = pcall(KeyPictures.draw, name, parent)
	if ok then
		for _ = 1, 100 do
			clock += 0.05
			ok = ok and pcall(frame.Fire, frame)
		end
		ok = ok and #parent.children[1].children > 0 and pcall(clear) and parent.children[1].gone == true
	end
	drawn += 1
	wrong = wrong or (if ok then nil else name)
end
check("every key, mouse and stick can be drawn", wrong == nil and drawn >= 9, wrong or drawn)
local FingerHint = load("src/client/UI/FingerHint")
for kind in string.gmatch(source, 'finger = "([^"]+)"') do
	FingerHint.set(kind)
	for _ = 1, 100 do
		clock += 0.05
		frame:Fire()
	end
end
FingerHint.set(nil)
local open = 0
for _, gui in screens do
	open += if gui.gone then 0 else 1
end
check("and every finger, one at a time", #screens >= 4 and open == 0 and frame.count() == 0, #screens)

if failed > 0 then
	error(failed .. " failed")
end
