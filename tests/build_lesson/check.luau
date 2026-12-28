-- The lesson in build mode: a player who only does what the note says, through the real
-- BuildLesson, BuildMode, Practice, FenceTool and BuildUI, on a phone, a computer and a gamepad.
--   lune run tests/build_lesson/check.luau
-- 1. Every step can be done, in order, by doing what it says, and what it points at is there.
-- 2. Nothing goes to the server meanwhile, and the player's bag and farm stay as they were.
-- 3. It waits for the main tutorial and for empty hands, comes once, and can be closed, left,
--    seen again, and interrupted at every step without leaving anything behind.
local roblox = require("@lune/roblox")
local F = require("../build_touch/farm")
local Vector2, Vector3, CFrame, Enum, Instance = roblox.Vector2, roblox.Vector3, roblox.CFrame, roblox.Enum, roblox.Instance

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- What the screens need on top of the farm
---------------------------------------------------------------------------
local signals = {}
local nextId = 0
local function signalOf(inst, name: string)
	local id = inst:GetAttribute("TestId")
	if not id then
		nextId += 1
		id = tostring(nextId)
		inst:SetAttribute("TestId", id)
	end
	local key = id .. "/" .. name
	signals[key] = signals[key] or F.signal()
	return signals[key]
end
for class, names in { GuiObject = { "MouseEnter", "MouseLeave", "InputBegan" }, GuiButton = { "Activated", "MouseButton1Down", "MouseButton1Up" }, Instance = { "Destroying" } } do
	for _, name in names do
		roblox.implementProperty(class, name, function(self)
			return signalOf(self, name)
		end)
	end
end
roblox.implementMethod("Instance", "GetPropertyChangedSignal", function(self, name)
	return signalOf(self, "." .. name)
end)
roblox.implementProperty("GuiBase2d", "TestSize", function()
	return F.camera.ViewportSize - F.INSET
end)
roblox.implementProperty("GuiBase2d", "TestPosition", function()
	return Vector2.zero
end)
local sleeping = {}
local fakeTask = F.env.task
local function resume(co, ...)
	local ok, err = coroutine.resume(co, ...)
	if not ok then
		table.insert(F.problems, tostring(err))
	end
end
function fakeTask.spawn(f, ...)
	resume(coroutine.create(f), ...)
end
function fakeTask.wait(s)
	table.insert(sleeping, { at = F.clock + (s or 0), co = coroutine.running() })
	return coroutine.yield()
end
function fakeTask.delay(s, f)
	table.insert(sleeping, { at = F.clock + s, co = coroutine.create(f) })
end
F.env.TweenInfo = { new = function() end }
local function pass(seconds: number)
	local stop = F.clock + seconds
	while F.clock < stop do
		F.frame()
		for i = #sleeping, 1, -1 do
			if sleeping[i] and sleeping[i].at <= F.clock then
				resume(table.remove(sleeping, i).co)
			end
		end
	end
end
F.services.TweenService = { Create = function(_, inst, _, props)
	return { Play = function()
		for k, v in props do
			(inst :: any)[k] = v
		end
	end }
end }
F.GuiService.MenuIsOpen = false
F.camera.GetPropertyChangedSignal = function()
	return F.signal()
end
F.State.current.tutorial = { step = "done" }
F.State.current.buildLesson = false

local playerGui = Instance.new("Folder")
F.stubs["src/client/Context"].playerGui = playerGui
for _, path in { "src/client/UI/Theme", "src/client/UI/Components", "src/client/Build/BuildUI" } do
	F.stubs[path] = nil
end
F.stubs["src/client/UI/Viewport"] = { create = function(parent)
	return Instance.new("Frame", parent)
end, cancelGroup = function() end }
F.stubs["src/client/UI/ItemCard"] = { accentFor = function()
	return roblox.Color3.new()
end }
F.stubs["src/client/Util"] = setmetatable({ compact = tostring }, { __index = function()
	return function()
		return ""
	end
end })
F.stubs["src/client/UI/Bubble"] = { create = function()
	return { label = {}, setText = function() end }
end }
local requests = {}
F.stubs["src/client/Net"].request = function(name)
	table.insert(requests, name)
	return { ok = true }
end
local mainRuns = false
F.stubs["src/client/Tutorial/Guide"] = { isRunning = function()
	return mainRuns
end }
local note, hinted, pointed
F.stubs["src/client/UI/TutorialCard"] = { show = function(n)
	note = n
end, hide = function()
	note = nil
end, bounds = function()
	return nil
end }
F.stubs["src/client/Tutorial/Pointer"] = { set = function(at)
	pointed = at
end }
local function isShown(object)
	while object do
		if object:IsA("GuiObject") and not object.Visible then
			return false
		elseif object:IsA("LayerCollector") then
			return object.Enabled
		end
		object = object.Parent
	end
	return false
end
F.stubs["src/client/UI/ButtonHint"] = { isShown = isShown, set = function(button)
	hinted = button
end }
F.SIZES.deco_gnome = Vector3.new(2, 3, 2)
F.stubs["src/client/UI/EnclosurePopup"] = { show = function()
	error("asked the server about a fence")
end }

local BuildMode = F.load("src/client/Build/BuildMode")
local BuildLesson = F.load("src/client/Tutorial/BuildLesson")
BuildLesson.start()
F.barn()
local trough = F.put("trough", F.build("trough_wooden", F.SIZES.trough_wooden), -20, 4)
local fence = F.put("fence", F.buildFence("fence_t2", 8), -20, 12)
F.State.current.inventory = { trough_wooden = 2, path_brick = 5 }

local function farm(): string
	local out = {}
	for _, model in F.items:GetChildren() do
		table.insert(out, string.format("%s %s", tostring(model:GetAttribute("Uid")), tostring(F.pivotOf(model))))
	end
	for id, n in F.State.current.inventory do
		table.insert(out, id .. n)
	end
	table.sort(out)
	return table.concat(out, "; ")
end
local before = farm()

---------------------------------------------------------------------------
-- The player
---------------------------------------------------------------------------
local device = "keys"
local home = F.camera.CFrame
local function use(name: string)
	device = name
	F.camera.CFrame = home
	F.lastInput = if name == "touch" then Enum.UserInputType.Touch elseif name == "pad" then Enum.UserInputType.Gamepad1 else Enum.UserInputType.MouseMovement
	F.UIS.TouchEnabled, F.UIS.MouseEnabled = name == "touch", name == "keys"
	F.mouseAt = Vector2.new(422, 260)
end
local function typeKey(code)
	F.UIS.InputBegan:Fire({ UserInputType = Enum.UserInputType.Keyboard, KeyCode = code }, false)
	F.UIS.InputEnded:Fire({ UserInputType = Enum.UserInputType.Keyboard, KeyCode = code })
end
local function padKey(code)
	local f = F.actions.FV_BuildPad
	f("FV_BuildPad", Enum.UserInputState.Begin, { KeyCode = code })
	f("FV_BuildPad", Enum.UserInputState.End, { KeyCode = code })
end
local function click()
	F.UIS.InputBegan:Fire({ UserInputType = Enum.UserInputType.MouseButton1 }, false)
	F.UIS.InputEnded:Fire({ UserInputType = Enum.UserInputType.MouseButton1 })
end
local function lookAt(p: Vector3, near: boolean?)
	local from = if near then p + Vector3.new(0, 16, -5) else home.Position
	local flat = Vector3.new(p.X - from.X, 0, p.Z - from.Z)
	F.camera.CFrame = CFrame.new(from) * CFrame.Angles(0, math.atan2(-flat.X, -flat.Z), 0) * CFrame.Angles(math.atan2(p.Y - from.Y, flat.Magnitude), 0, 0)
end
local function aim(p: Vector3)
	if device == "pad" then
		lookAt(p)
	else
		F.mouseAt = F.screen(p.X, p.Y, p.Z) + F.INSET
	end
	F.frame()
end
local spots = { Vector3.new(4, 0, 4), Vector3.new(12, 0, 0), Vector3.new(-4, 0, 8), Vector3.new(8, 0, 12) }
local turn, looks = 0, 0
local function elsewhere()
	turn += 1
	if device == "touch" then
		F.drag(F.screen(0, 0, 0), F.screen(if turn % 2 == 1 then 8 else -8, 0, 4))
	else
		aim(spots[turn % #spots + 1])
	end
end
-- Does what the note says, and nothing else.
local function obey(): string?
	local text = note.text
	if text == "Well done!" then
		return nil
	elseif pointed then
		local p = pointed - Vector3.new(0, 3.5, 0)
		if device == "touch" then
			F.tap(F.screen(p.X, p.Y, p.Z))
		else
			aim(p)
			looks += 1
			if device == "pad" and looks % 2 == 0 then -- something may stand before it: they walk up to it
				lookAt(p, true)
				F.frame()
			end
			if device == "pad" then
				padKey(Enum.KeyCode.ButtonR2)
			else
				click()
			end
		end
	elseif hinted and hinted:IsA("TextButton") and not (device == "pad" and string.find(text, "^Press [RLXY][TB]? ")) then
		if not isShown(hinted) then
			return "a hidden button: " .. text
		elseif device == "pad" and F.GuiService.SelectedObject ~= hinted then
			return "the gamepad isn't on the button: " .. text
		end
		signalOf(hinted, "Activated"):Fire()
	elseif string.find(text, "Press RT") then
		padKey(Enum.KeyCode.ButtonR2)
	elseif string.find(text, "Press B") then
		padKey(Enum.KeyCode.ButtonB)
	elseif string.find(text, "Press RB") then
		padKey(Enum.KeyCode.ButtonR1)
	elseif string.find(text, "Press Y") then
		padKey(Enum.KeyCode.ButtonY)
	elseif device == "pad" and string.find(text, "Press X") then
		padKey(Enum.KeyCode.ButtonX)
	elseif string.find(text, "Press R") then
		typeKey(Enum.KeyCode.R)
	elseif string.find(text, "Press X") then
		typeKey(Enum.KeyCode.X)
	elseif string.find(text, "^Click") then
		click()
	elseif text == "Move it onto your grass" and device == "touch" then
		turn += 1
		local p = spots[turn % #spots + 1]
		F.tap(F.screen(p.X, p.Y, p.Z))
	elseif string.find(text, "^Move") or string.find(text, "^Drag") or string.find(text, "^Look") then
		elsewhere()
	else
		return "nothing to do for: " .. text
	end
	return nil
end
local function stepNow(): number?
	return note and tonumber(string.match(note.step, "^%d+"))
end
-- Plays until `stop` says so. The steps it saw, and what went wrong.
local function play(stop: () -> boolean): ({ number }, string?)
	local seen = {}
	for _ = 1, 200 do
		if stop() then
			return seen, nil
		elseif not note then
			return seen, "the note is gone"
		end
		local step = stepNow() :: number
		if seen[#seen] ~= step then
			table.insert(seen, step)
		end
		if BuildLesson.ORDER[step].onBoard and note.text ~= "Well done!" and BuildMode.getSession().selected then
			return seen, "step " .. step .. ": something is still selected"
		end
		local wrong = obey()
		if wrong then
			return seen, "step " .. step .. ": " .. wrong
		end
		pass(0.25)
	end
	return seen, "stuck at step " .. tostring(stepNow()) .. ": " .. (if note then note.text else "")
end
local function isClean(): boolean
	return farm() == before and #F.sent == 0 and note == nil and hinted == nil and pointed == nil and F.GuiService.SelectedObject == nil
end
local LAST = #BuildLesson.ORDER

---------------------------------------------------------------------------
-- When it comes
---------------------------------------------------------------------------
use("keys")
mainRuns = true
BuildMode.enter()
pass(3)
local function help()
	return playerGui:FindFirstChild("FV_Build"):FindFirstChild("Help", true)
end
check("the main tutorial goes first", note == nil and not help().Visible)
mainRuns = false
pass(2)
check("then it comes", stepNow() == 1 and help().Visible, note and note.text)
mainRuns = true
pass(0.5)
check("and gives way if the main one starts again", BuildMode.getSession().practice == nil)
mainRuns = false
BuildMode.exit()
note, hinted, pointed = nil, nil, nil
BuildMode.enter("trough_wooden")
pass(2)
check("it doesn't interrupt placing something", note == nil and BuildMode.getSession().itemId == "trough_wooden")
typeKey(Enum.KeyCode.X)
pass(1.5)
check("it comes after that", stepNow() == 1)
F.mouseAt = F.screen(-20, 1.5, 4) + F.INSET
click()
typeKey(Enum.KeyCode.Delete)
pass(0.3)
check("their own things can't be touched meanwhile", BuildMode.getSession().selected == nil and farm() == before)
BuildMode.enter("trough_wooden")
pass(0.5)
check("placing something of their own ends it", BuildMode.getSession().practice == nil and BuildMode.getSession().itemId == "trough_wooden" and isClean())
BuildMode.exit()
pass(1)

---------------------------------------------------------------------------
-- All of it, on each device
---------------------------------------------------------------------------
for _, name in { "keys", "touch", "pad" } do
	use(name)
	F.notices = {}
	BuildMode.enter()
	pass(1.5)
	if not note then -- had it: from the button
		signalOf(help(), "Activated"):Fire()
		pass(0.3)
	end
	local seen, wrong = play(function()
		return not BuildMode.active
	end)
	local inOrder = #seen == LAST
	for i, step in seen do
		inOrder = inOrder and step == i
	end
	for _, text in F.notices do
		wrong = wrong or if string.find(text, "Drag to move") then "the notice says it as well" else nil
	end
	check(name .. ": every step, in order, by doing what it says", inOrder and wrong == nil, wrong or table.concat(seen, " "))
	pass(1)
	check(name .. ": the farm and the bag are as they were, and the server heard nothing", isClean(), farm() .. " / sent " .. #F.sent)
	F.UIS.TouchEnabled = false
	if BuildMode.active then
		BuildMode.exit()
	end
	pass(1)
end
check("saved once", #requests == 1 and requests[1] == "BuildLessonDone", table.concat(requests, " "))
use("keys")
BuildMode.enter()
pass(3)
check("it doesn't come again", note == nil and help().Visible)
signalOf(help(), "Activated"):Fire()
pass(0.3)
check("but the ? brings it back", stepNow() == 1)
signalOf(help(), "Activated"):Fire()
pass(0.3)
check("and ends it", isClean() and BuildMode.active)

---------------------------------------------------------------------------
-- Stopping anywhere
---------------------------------------------------------------------------
local ways = {
	close = function()
		note.onClose()
	end,
	leave = function()
		BuildMode.exit()
	end,
	place = function()
		BuildMode.enter("path_brick")
	end,
}
for _, name in { "keys", "touch", "pad" } do
	use(name)
	for way, stop in ways do
		local bad = nil
		for step = 1, LAST do
			if not BuildMode.active then
				BuildMode.enter()
			end
			BuildMode.getSession().ui:setHelpShown(true)
			pass(0.3)
			if note then
				note.onClose()
			end
			signalOf(help(), "Activated"):Fire()
			pass(0.2)
			local _, wrong = play(function()
				return stepNow() == step
			end)
			if not wrong and note then
				if step < LAST then
					obey() -- half way
				end
				F.frame()
				stop()
				pass(0.4)
			end
			if wrong or not isClean() then
				bad = bad or string.format("step %d: %s", step, wrong or farm())
			end
			if BuildMode.active then
				BuildMode.exit()
			end
			pass(0.4)
		end
		check(name .. ": " .. way .. " at any step leaves nothing behind", bad == nil, bad)
	end
end

-- Someone who does anything but what it says.
math.randomseed(7)
for _, name in { "keys", "touch", "pad" } do
	use(name)
	local bad = nil
	for round = 1, 25 do
		BuildMode.enter()
		pass(0.3)
		if not note then
			signalOf(help(), "Activated"):Fire()
		end
		pass(0.2)
		for _ = 1, 25 do
			local what = math.random(7)
			if not note or not BuildMode.active then
				break
			elseif what <= 2 then
				elsewhere()
			elseif what == 3 then
				if name == "touch" then
					F.tap(F.screen(math.random(-24, 24), 0, math.random(-4, 20)))
				elseif name == "pad" then
					padKey(Enum.KeyCode.ButtonR2)
				else
					click()
				end
			elseif what == 4 then
				if name == "pad" then
					padKey(({ Enum.KeyCode.DPadUp, Enum.KeyCode.DPadDown, Enum.KeyCode.DPadLeft, Enum.KeyCode.ButtonB })[math.random(4)])
				else
					typeKey(({ Enum.KeyCode.Delete, Enum.KeyCode.M, Enum.KeyCode.X, Enum.KeyCode.Q, Enum.KeyCode.Return, Enum.KeyCode.G })[math.random(6)])
				end
				use(name)
			else
				local buttons = {}
				for _, d in playerGui:GetDescendants() do
					if d:IsA("TextButton") and d.Name ~= "Done" and d.Name ~= "Help" and isShown(d) then
						table.insert(buttons, d)
					end
				end
				signalOf(buttons[math.random(#buttons)], "Activated"):Fire()
			end
			pass(0.1)
		end
		pass(0.25) -- the note has caught up
		-- However it stands now, doing what the note says still leads to the end.
		local _, wrong = play(function()
			return not BuildMode.active
		end)
		if BuildMode.active then
			BuildMode.exit()
		end
		pass(0.5)
		if wrong or not isClean() then
			bad = bad or string.format("round %d: %s", round, wrong or farm() .. " sent " .. #F.sent)
		end
	end
	check(name .. ": pressing anything else never gets it stuck", bad == nil, bad)
end
check("snap is on again", (function()
	BuildMode.enter()
	local on = playerGui:FindFirstChild("FV_Build"):FindFirstChild("Snap", true):FindFirstChild("Label", true).Text == "Snap on"
	BuildMode.exit()
	return on
end)())
check("no warnings", #F.problems == 0, table.concat(F.problems, "; "))
if failed > 0 then
	error(failed .. " failed")
end
