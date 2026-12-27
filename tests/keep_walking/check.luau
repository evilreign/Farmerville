-- Runs the real KeepWalking and WalkService against a small stand-in for Roblox.
--   lune run tests/keep_walking/check.luau
-- A held key that Roblox's controls lost has to go on walking, and nobody may ever walk by
-- themselves: not after letting go, in a chase, in a text box or with the window in the back.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local Vector3 = require("@lune/roblox").Vector3

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local clock = 100
local function signal()
	local fns = {}
	return { Connect = function(_, fn)
		table.insert(fns, fn)
	end, fire = function(...)
		for _, fn in fns do
			fn(...)
		end
	end }
end
local function load(path: string, env: any)
	env.os = { clock = function()
		return clock
	end }
	env.warn, env.print = function() end, function() end
	env.Vector3 = Vector3
	return luau.load(luau.compile(fs.readFile(path)), { debugName = path, environment = setmetatable(env, { __index = getfenv() }) })()
end
local KeyCode = { W = "W", A = "A", S = "S", D = "D", Up = "Up", Down = "Down" }

local function world()
	local w = { down = {}, controls = Vector3.zero, moved = nil, sent = {}, taken = false, box = nil } :: any
	local root = { Anchored = false, IsA = function()
		return true
	end }
	local humanoid = { Health = 100, PlatformStand = false, Sit = false, WalkSpeed = 16 }
	w.root, w.humanoid = root, humanoid
	local ui = {
		InputBegan = signal(), InputEnded = signal(), WindowFocusReleased = signal(), WindowFocused = signal(), TextBoxFocused = signal(),
		GetFocusedTextBox = function()
			return w.box
		end,
		IsKeyDown = function(_, key)
			return w.down[key] == true
		end,
	}
	local gui = { MenuOpened = signal() }
	w.ui, w.gui = ui, gui
	local paused = signal()
	local module = { GetControls = function()
		return { GetMoveVector = function()
			return w.controls
		end }
	end }
	w.player = {
		GameplayPaused = false,
		Character = { FindFirstChildOfClass = function()
			return humanoid
		end, FindFirstChild = function()
			return root
		end },
		GetPropertyChangedSignal = function()
			return paused
		end,
		Move = function(_, to, camera)
			w.moved = if camera then to else nil
		end,
	}
	function w.pause(on)
		w.player.GameplayPaused = on
		paused.fire()
	end
	local step
	local services = {
		GuiService = gui,
		UserInputService = ui,
		RunService = { BindToRenderStep = function(_, _, _, fn)
			step = fn
		end },
	}
	local KeepWalking = load("src/client/KeepWalking.luau", {
		game = { GetService = function(_, name)
			return services[name]
		end },
		script = { Parent = { Net = "Net", Controls = "Controls" } },
		require = function(what)
			return if what == "Net" then { request = function(_, payload)
				table.insert(w.sent, payload.what)
			end } elseif what == "Controls" then { get = module.GetControls } else what
		end,
		task = { spawn = function(fn, ...)
			fn(...)
		end },
		Enum = { KeyCode = KeyCode, RenderPriority = { Input = { Value = 100 } } },
	})
	KeepWalking.start(w.player, function()
		return w.taken
	end)
	function w.press(key, controls)
		w.down[key] = true
		ui.InputBegan.fire({ KeyCode = key })
		w.controls = controls or w.controls
	end
	function w.release(key)
		w.down[key] = nil
		ui.InputEnded.fire({ KeyCode = key })
	end
	function w.pass(seconds)
		for _ = 1, math.ceil(seconds * 60) do
			clock += 1 / 60
			w.moved = nil -- Roblox's own controls have just set theirs
			step(1 / 60)
		end
	end
	return w
end

local AHEAD = Vector3.new(0, 0, -1)

local w = world()
w.press("W", AHEAD)
w.pass(2)
check("a walk that works is left alone", w.moved == nil and #w.sent == 0)
w.controls = Vector3.zero
w.pass(0.05)
check("nothing in the first moment", w.moved == nil)
w.pass(0.2)
check("a lost W walks on", w.moved == AHEAD, w.moved)
check("and is reported once", #w.sent == 1 and w.sent[1] == "Lost", table.concat(w.sent, " "))
w.press("D", Vector3.new(1, 0, 0))
w.pass(0.3)
check("with D it goes diagonally", w.moved == Vector3.new(1, 0, -1), w.moved)
w.release("D")
w.controls = Vector3.zero
w.pass(0.3)
w.release("W")
w.pass(0.3)
check("letting go stops", w.moved == nil)

w = world()
w.press("W")
w.press("S")
w.pass(1)
check("W and S together stand still", w.moved == nil and #w.sent == 0)

w = world()
w.press("W", AHEAD)
w.pass(1)
w.taken, w.controls = true, Vector3.zero
w.pass(3)
check("a chase keeps its controls", w.moved == nil)
w.press("D")
w.pass(0.5)
w.taken = false
w.pass(0.5)
check("W from before the chase counts after it, the chase's D doesn't", w.moved == AHEAD, w.moved)
check("which is not reported", #w.sent == 0)

w = world()
w.press("W", AHEAD)
w.ui.WindowFocusReleased.fire()
w.controls = Vector3.zero
w.pass(1)
check("another window: stands still, even if the key seems down", w.moved == nil)
check("reported as Focus", w.sent[1] == "Focus" and #w.sent == 1)

w = world()
w.box = {}
w.press("W")
w.box = nil
w.pass(1)
check("a W typed in a text box doesn't walk", w.moved == nil)

for name, event in { ["the menu"] = "MenuOpened", ["a text box"] = "TextBoxFocused" } do
	w = world()
	w.press("W", AHEAD)
	local source = if event == "MenuOpened" then w.gui else w.ui
	source[event].fire()
	w.controls = Vector3.zero
	w.pass(1)
	check(name .. " opened on a walk ends it", w.moved == nil and #w.sent == 0)
end

w = world()
w.press("W", AHEAD)
w.pause(true)
w.controls = Vector3.zero
w.pass(1)
check("a pause: waits, reported as Paused", w.moved == nil and w.sent[1] == "Paused")
w.pause(false)
w.pass(0.5)
check("and walks on after it", w.moved == AHEAD)

w = world()
w.press("W", AHEAD)
w.humanoid.WalkSpeed = 0
w.pass(1)
check("no walk speed is reported as Frozen", w.sent[1] == "Frozen" and #w.sent == 1)

w = world()
w.press("W")
w.humanoid.PlatformStand = true
w.pass(1)
check("flying is left alone", w.moved == nil)

-- The server
local logged = {}
local handler
load("src/server/Services/WalkService.luau", {
	game = { GetService = function()
		return { LogCustomEvent = function(_, _, name)
			table.insert(logged, name)
		end }
	end },
	script = { Parent = { Net = "Net" } },
	require = function()
		return {
			register = function(_, fn)
				handler = fn
			end,
			fail = function(message)
				return { ok = false, error = message }
			end,
			check = { string = function(v)
				return if type(v) == "string" then v else nil
			end },
		}
	end,
}).start()
local someone = { Name = "Someone" }
local reply = handler(someone, { what = "Lost" })
handler(someone, { what = "Lost" })
check("the server counts it, not twice in a row", #logged == 1 and logged[1] == "WalkStopped_Lost")
check("and saves nothing for it", reply.ok and reply.noStateChange)
check("it refuses anything else", not handler(someone, { what = "Other" }).ok and not handler(someone, {}).ok and #logged == 1)

-- Roblox's own controls, in both places they can be (src/client/Controls.luau).
do
	local function folder(children: any)
		local one = {}
		function one.FindFirstChild(_, name)
			return children[name]
		end
		function one.FindFirstChildOfClass(_, name)
			return children[name]
		end
		function one.IsA(_, class)
			return class == "ModuleScript"
		end
		one.Parent = true
		return one
	end
	local function controls(player: any, starter: any)
		return load("src/client/Controls.luau", {
			game = { GetService = function(_, name)
				return if name == "Players" then { LocalPlayer = player } else starter
			end },
			typeof = function(value: any)
				return if type(value) == "table" and value.vector2 then "Vector2" else typeof(value)
			end,
			require = function(module)
				return module.returns
			end,
		})
	end
	local nothing = folder({})

	local on = true
	local oldModule = folder({})
	oldModule.returns = { GetControls = function()
		return { Enable = function()
			on = true
		end, Disable = function()
			on = false
		end, GetMoveVector = function()
			return Vector3.new(0, 0, -1)
		end }
	end }
	local scripts = {}
	local old = controls(folder({ PlayerScripts = folder(scripts) }), nothing)
	check("no controls yet: nil", old.get() == nil)
	scripts.PlayerModule = oldModule
	local c = old.get()
	check("the old controls, once they are there", c ~= nil and c:GetMoveVector() == Vector3.new(0, 0, -1))
	c:Disable()
	local off = on == false
	c:Enable()
	check("  switched off and on", off and on)
	check("  the same ones every time", old.get() == c)

	local module = { Enabled = true }
	local state: any = { vector2 = true, X = 0, Y = 1 }
	local action = { Parent = true, GetState = function()
		return state
	end }
	local newModule = folder({ InputContexts = folder({ CharacterContext = folder({ MoveAction = action }) }) })
	newModule.returns = { ControlModule = module }
	local new = controls(folder({ PlayerScripts = nothing }), folder({ PlayerModule = newModule }))
	c = new.get()
	check("the new controls: ahead is -Z", c ~= nil and c:GetMoveVector() == Vector3.new(0, 0, -1))
	state = { vector2 = true, X = 1, Y = 0 }
	check("  right is X", c:GetMoveVector() == Vector3.new(1, 0, 0))
	c:Disable()
	check("  off: nowhere", module.Enabled == false and c:GetMoveVector() == Vector3.zero)
	c:Enable()
	check("  and on", module.Enabled == true and c:GetMoveVector() == Vector3.new(1, 0, 0))

	local broken = folder({})
	broken.returns = {}
	new = controls(folder({ PlayerScripts = folder({ PlayerModule = broken }) }), folder({ PlayerModule = newModule }))
	c = new.get()
	check("an old module without GetControls: the new ones", c ~= nil and c:GetMoveVector() == Vector3.new(1, 0, 0))
end

if failed > 0 then
	error(failed .. " failed")
end
