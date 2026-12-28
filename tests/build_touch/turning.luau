-- Turning what you hold in build mode: a short press is one step, a long one turns on
-- smoothly until it is let go. Keys, the buttons of a phone and a gamepad, played
-- through the real BuildMode on the farm of farm.luau.
--   lune run tests/build_touch/turning.luau
local roblox = require("@lune/roblox")
local F = require("./farm")
local CFrame, Vector3, Enum = roblox.CFrame, roblox.Vector3, roblox.Enum
local ui, UIS = F.ui, F.UIS
F.stubs["src/client/Util"] = setmetatable({ round1 = tostring }, { __index = F.stubs["src/client/Util"] })
local BuildMode = F.load("src/client/Build/BuildMode")
local Placement = F.load("src/client/Build/Placement")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function near(a: number, b: number, by: number?): boolean
	return math.abs((a - b + 180) % 360 - 180) < (by or 0.01)
end
local function yaw(): number
	return BuildMode.getSession().yaw
end
local function pass(seconds: number)
	local stop = F.clock + seconds
	while F.clock < stop do
		F.frame()
	end
end
local function key(code)
	UIS.InputBegan:Fire({ UserInputType = Enum.UserInputType.Keyboard, KeyCode = code }, false)
	return function()
		UIS.InputEnded:Fire({ UserInputType = Enum.UserInputType.Keyboard, KeyCode = code })
	end
end
local function hold(code, seconds: number)
	local release = key(code)
	pass(seconds)
	release()
	F.frame()
end
local function press(name: string)
	for _, b in ui.actions do
		if b.text == name then
			b.fn()
			F.frame()
			return
		end
	end
	error("no button " .. name)
end
local function pivotYaw(model): number
	return Placement.yawOf(F.pivotOf(model), CFrame.new())
end
local shift = false
UIS.IsKeyDown = function(_, code)
	return shift and code == Enum.KeyCode.LeftShift
end

local trough = F.put("trough", F.build("trough_wooden", F.SIZES.trough_wooden), 8, 4)
F.put("path", F.build("path_brick", F.SIZES.path_brick), -8, 0)
F.put("fence", F.buildFence("fence_t2", 5), -14, 8)
F.barn()
BuildMode.enter()
F.frame()

---------------------------------------------------------------------------
-- Keys
---------------------------------------------------------------------------
F.tap(F.screen(8, 1.5, 4))
press("Move")
hold(Enum.KeyCode.R, 0.05)
check("a short press of R is one step", near(yaw(), 15), yaw())
hold(Enum.KeyCode.T, 0.05)
check("T is one step back", near(yaw(), 0), yaw())
local release = key(Enum.KeyCode.R)
pass(0.5)
local last, even = yaw(), true
for _ = 1, 30 do
	F.frame()
	even = even and near(yaw() - last, 1.5)
	last = yaw()
end
check("held, it turns a little every frame", even and yaw() > 60, yaw())
check("and what you see turns with it", near(Placement.yawOf(BuildMode.getSession().lastCF, CFrame.new()), yaw()))
release()
pass(0.5)
check("let go, it stays at just that angle", near(yaw(), last) and yaw() % 15 > 0.1, yaw())
F.sent = {}
ui.callbacks.onConfirm()
F.frame()
check("the server is asked for that angle", #F.sent == 1 and near(Placement.yawOf(F.sent[1].payload.cframe, CFrame.new()), last) and near(pivotYaw(trough), last), pivotYaw(trough))
press("Move")
check("moved again, it is held as it stood", near(yaw(), last))
hold(Enum.KeyCode.R, 0.05)
check("the next short press lines it up", near(yaw(), math.ceil(last / 15) * 15), yaw())
last = yaw()
shift = true
hold(Enum.KeyCode.R, 0.6)
shift = false
check("Shift+R turns the other way", (last - yaw()) % 360 > 25 and (last - yaw()) % 360 < 45, yaw())
release = key(Enum.KeyCode.R)
pass(0.4)
UIS.WindowFocusReleased:Fire()
last = yaw()
pass(0.5)
check("it stops when the window loses the keyboard", near(yaw(), last))
release()
check("and the key coming up later does nothing", near(yaw(), last))
release = key(Enum.KeyCode.R)
pass(0.4)
ui.callbacks.onCancel()
press("Move")
last = yaw()
pass(0.5)
check("what is picked up next doesn't go on turning", near(yaw(), last))
release()
check("nor take a step", near(yaw(), last))

---------------------------------------------------------------------------
-- The buttons on a phone. The tap comes before or after the finger's own end.
---------------------------------------------------------------------------
for _, tapFirst in { true, false } do
	local when = if tapFirst then ", tap first" else ", tap last"
	local function button(way: number, seconds: number)
		local finger = { UserInputType = Enum.UserInputType.Touch }
		ui.callbacks.onTurnHeld(way, finger)
		pass(seconds)
		if tapFirst then
			ui.callbacks.onTurn(way)
		end
		UIS.InputEnded:Fire({ UserInputType = Enum.UserInputType.Touch }) -- another finger
		UIS.InputEnded:Fire(finger)
		if not tapFirst then
			ui.callbacks.onTurn(way)
		end
		F.frame()
	end
	ui.callbacks.onCancel()
	press("Move")
	pass(0.4)
	ui.callbacks.onTurn(1)
	last = yaw()
	check("a tap goes to the next quarter" .. when, near(last % 90, 0), last)
	button(1, 0.05)
	check("a tap is one step" .. when, near(yaw(), last + 90), yaw())
	last = yaw()
	button(-1, 0.6)
	local turned = (last - yaw()) % 360
	check("held, it turns and gives no step at the end" .. when, turned > 25 and turned < 45, turned)
end

---------------------------------------------------------------------------
-- A gamepad
---------------------------------------------------------------------------
ui.callbacks.onCancel()
press("Move")
pass(0.4)
ui.callbacks.onTurn(1)
local function pad(code, seconds: number)
	F.actions.FV_BuildPad("FV_BuildPad", Enum.UserInputState.Begin, { KeyCode = code })
	pass(seconds)
	F.actions.FV_BuildPad("FV_BuildPad", Enum.UserInputState.End, { KeyCode = code })
	F.frame()
end
last = yaw()
pad(Enum.KeyCode.DPadLeft, 0.05)
check("a press of the D-pad is one step", near(yaw(), last + 90), yaw())
last = yaw()
pad(Enum.KeyCode.ButtonL1, 0.05)
check("so is one of LB", near(yaw(), last + 90), yaw())
last = yaw()
pad(Enum.KeyCode.ButtonR1, 0.6)
check("held, it turns", (last - yaw()) % 360 > 25 and (last - yaw()) % 360 < 45, yaw())
ui.callbacks.onCancel()
F.frame()

---------------------------------------------------------------------------
-- Fences and paths keep to steps
---------------------------------------------------------------------------
for name, spot in { path = Vector3.new(-8, 0.4, -2), fence = Vector3.new(-14, 2.5, 8) } do
	F.tap(F.screen(spot.X, spot.Y, spot.Z))
	press("Move")
	local straight, seen = true, {}
	release = key(Enum.KeyCode.R)
	for _ = 1, 60 do
		F.frame()
		straight = straight and near(yaw() % 15, 0)
		seen[yaw()] = true
	end
	release()
	local n = 0
	for _ in seen do
		n += 1
	end
	check("a " .. name .. " goes on in steps", straight and n >= 5, n)
	ui.callbacks.onCancel()
	F.frame()
end
BuildMode.exit()
check("no warnings", #F.problems == 0, table.concat(F.problems, "; "))
if failed > 0 then
	error(failed .. " failed")
end
