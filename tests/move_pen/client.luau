-- The "Move all" button and its preview, played through the real BuildMode with a mouse, a
-- finger and a gamepad on the small farm of tests/build_touch/farm.luau.
--   lune run tests/move_pen/client.luau
local roblox = require("@lune/roblox")
local F = require("../build_touch/farm")
local CFrame, Vector2, Vector3, Enum = roblox.CFrame, roblox.Vector2, roblox.Vector3, roblox.Enum
F.services.CollectionService = { GetTags = function()
	return {}
end }
F.stubs["src/client/Util"] = setmetatable({ round1 = tostring }, { __index = F.stubs["src/client/Util"] })
local BuildMode, Placement = F.load("src/client/Build/BuildMode"), F.load("src/client/Build/Placement")
local ui, items, UIS, INSET = F.ui, F.items, F.UIS, F.INSET

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local barn = F.barn()
F.barn = nil
barn.PrimaryPart.Size = Vector3.new(0.1, 0.1, 0.1)

-- A pen of 16 by 16 with a gnome in it, a fence that is part of none, and a tree.
local fences = {}
local function fence(x, z, yaw, gate)
	table.insert(fences, F.put("f" .. #fences + 1, F.buildFence("fence_t1", 8, gate), x, z, yaw))
end
for _, z in { -24, -8 } do
	fence(-4, z, 0, if z == -24 then 1 else nil)
	fence(4, z, 0)
end
for _, z in { -20, -12 } do
	fence(-8, z, 90)
	fence(8, z, 90)
end
fence(-30, -20, 0)
local loose = fences[#fences]
local gnome = F.put("gnome", F.build("deco_gnome", F.SIZES.deco_gnome), 0, -16)
local outside = F.put("outside", F.build("deco_gnome", F.SIZES.deco_gnome), 30, -16)
F.camera.CFrame = CFrame.new(0, 80, -10) * CFrame.Angles(math.rad(-90), 0, 0)

local function press(name: string): boolean
	for _, b in ui.actions or {} do
		if b.text == name then
			b.fn()
			F.frame()
			return true
		end
	end
	return false
end
local function session()
	return BuildMode.getSession()
end
local function near(p, x, z): boolean
	return math.abs(p.X - x) < 0.02 and math.abs(p.Z - z) < 0.02
end
local function isHidden(model): boolean
	return F.hidden[model:GetAttribute("Uid")] == true
end
F.hidden = {} -- by uid: Lune before 0.11 gives the same model as another key every time
local hide = Placement.setLocallyHidden
Placement.setLocallyHidden = function(model, on)
	F.hidden[model:GetAttribute("Uid")] = on or nil
	hide(model, on)
end

---------------------------------------------------------------------------
-- A finger
---------------------------------------------------------------------------
BuildMode.enter()
F.frame()
F.tap(F.screen(-30, 2, -20))
check("a loose fence has no Move all", session().selected.uid == loose:GetAttribute("Uid") and not press("Move all"))
F.tap(F.screen(-4, 2, -8))
check("a fence of a pen has it", session().selected ~= nil and press("Move all"))
local s = session()
check("the whole pen is in the hand", s.mode == "move" and #s.moving.pen.models == 9, s.mode)
check("in the middle of the screen", s.lastCF ~= nil and math.abs(F.screen(s.lastCF.Position.X, 0, s.lastCF.Position.Z).Y - F.camera.ViewportSize.Y / 2) < 90, s.lastCF.Position)
local function carry(x, z)
	local from = session().lastCF.Position
	F.drag(F.screen(from.X, from.Y, from.Z), F.screen(x, 0, z))
end
local hidden = 0
for _, model in items:GetChildren() do
	hidden += if isHidden(model) then 1 else 0
end
check("the real one is hidden meanwhile", hidden == 9 and not isHidden(outside), hidden)
carry(-20, -8)
check("a finger drags it over the grid", near(s.lastCF.Position, -20, -8) and s.valid, s.lastCF.Position)
carry(28, -16)
check("over something else it is red, with the reason", not s.valid and s.ghostHighlight.FillColor == Placement.INVALID_COLOR and s.ghostSign.gui.Enabled, s.refusal and s.refusal.sign)
F.sent, F.notices = {}, {}
ui.callbacks.onConfirm()
check("and a press moves nothing", #F.sent == 0 and #F.notices == 1, F.notices[1])
carry(-20, -8)
ui.callbacks.onSnap() -- on: a quarter turn. For fences it starts off.
F.frame()
ui.callbacks.onTurn(1)
F.frame()
ui.callbacks.onConfirm()
F.frame()
local sent = F.sent[1]
-- The fence at (-4, -8) was 4 left of and 8 behind the middle, and turned a quarter with the pen.
local at = sent and sent.payload.cframe
check("the check mark sends one request for all of it", #F.sent == 1 and sent.name == "MovePen" and near(at.Position, -20 + 8, -8 + 4), at and at.Position)
check("then it is out of the hand and nothing is hidden", session().mode == "select" and next(F.hidden) == nil)

---------------------------------------------------------------------------
-- Cancel, and leaving build mode half way
---------------------------------------------------------------------------
F.sent = {}
F.tap(F.screen(-4, 2, -8))
press("Move all")
ui.callbacks.onCancel()
F.frame()
check("the cross puts it back", #F.sent == 0 and session().mode == "select" and next(F.hidden) == nil)
press("Move all")
carry(-20, -8)
BuildMode.exit()
check("leaving build mode puts it back", #F.sent == 0 and next(F.hidden) == nil)

-- Held, the turn button turns the whole pen to any angle.
BuildMode.enter()
F.frame()
F.tap(F.screen(-4, 2, -8))
press("Move all")
carry(-20, -8)
local finger = { UserInputType = Enum.UserInputType.Touch }
ui.callbacks.onTurnHeld(1, finger)
for _ = 1, 40 do
	F.frame()
end
UIS.InputEnded:Fire(finger)
ui.callbacks.onTurn(1)
F.frame()
local free = session().yaw
check("a pen turns to any angle", free > 20 and free % 15 > 0.1 and session().valid, free)
ui.callbacks.onConfirm()
F.frame()
at = F.sent[1] and F.sent[1].payload.cframe
local spot = roblox.CFrame.Angles(0, math.rad(free), 0) * roblox.Vector3.new(-4, 0, 8)
check("and is sent like that", #F.sent == 1 and F.sent[1].name == "MovePen" and near(at.Position, -20 + spot.X, -8 + spot.Z), at and at.Position)
F.sent = {}
BuildMode.exit()

---------------------------------------------------------------------------
-- A mouse, and a gamepad
---------------------------------------------------------------------------
F.lastInput, UIS.MouseEnabled, UIS.TouchEnabled = Enum.UserInputType.MouseMovement, true, false
local function mouse(to)
	F.mouseAt = to + INSET
	UIS.InputChanged:Fire({ UserInputType = Enum.UserInputType.MouseMovement })
	F.frame()
end
local function click(to)
	mouse(to)
	UIS.InputBegan:Fire({ UserInputType = Enum.UserInputType.MouseButton1 }, false)
	UIS.InputEnded:Fire({ UserInputType = Enum.UserInputType.MouseButton1 })
	F.frame()
end
-- The buttons over the item go to the screen here, so that the test can press them.
local tiles = {}
F.stubs["src/client/Build/BuildUI"].tile = function(opts)
	tiles[opts.text] = opts.onClick
end
BuildMode.enter()
click(F.screen(-4, 2, -8))
check("with a mouse the button is over the fence", tiles["Move all"] ~= nil)
if tiles["Move all"] then
	tiles["Move all"]()
end
mouse(F.screen(-4, 0, -7))
s = session()
check("it doesn't jump to the mouse", near(s.lastCF.Position, 0, -16), s.lastCF.Position)
mouse(F.screen(-24, 0, 1))
check("but follows it", near(s.lastCF.Position, -20, -8), s.lastCF.Position)
F.sent = {}
click(F.screen(-24, 0, 1))
check("a click puts it down", #F.sent == 1 and F.sent[1].name == "MovePen" and near(F.sent[1].payload.cframe.Position, -24, 0))
BuildMode.exit()

F.lastInput = Enum.UserInputType.Gamepad1
local function pad(key)
	F.actions.FV_BuildPad("FV_BuildPad", Enum.UserInputState.Begin, { KeyCode = key })
	F.frame()
end
BuildMode.enter()
F.camera.CFrame = CFrame.new(-4, 80, -8) * CFrame.Angles(math.rad(-90), 0, 0)
F.frame()
pad(Enum.KeyCode.ButtonR2)
pad(Enum.KeyCode.ButtonL2)
check("LT takes the whole pen on a gamepad", session().mode == "move" and session().moving.pen ~= nil)
s = session()
F.camera.CFrame = CFrame.new(-24, 80, 0) * CFrame.Angles(math.rad(-90), 0, 0)
F.frame()
check("its middle goes where the middle of the screen points", near(s.lastCF.Position, -24, 0), s.lastCF.Position)
F.sent = {}
pad(Enum.KeyCode.ButtonR2)
check("RT puts it down", #F.sent == 1 and F.sent[1].name == "MovePen")
BuildMode.exit()

---------------------------------------------------------------------------
-- A whole path
---------------------------------------------------------------------------
local paths = {}
for i, at in { { -36, 20 }, { -28, 20 }, { -28, 28 }, { 0, 28 } } do
	paths[i] = F.put("p" .. i, F.build("path_brick", F.SIZES.path_brick), at[1], at[2])
end
local function whole(name: string)
	s = session()
	check(name, s.mode == "move" and s.moving.pen ~= nil and #s.moving.pen.models == 3 and isHidden(paths[3]) and not isHidden(paths[4]))
end
F.lastInput, UIS.MouseEnabled, UIS.TouchEnabled = Enum.UserInputType.Touch, false, true
F.camera.CFrame = CFrame.new(-10, 80, 20) * CFrame.Angles(math.rad(-90), 0, 0)
BuildMode.enter()
F.frame()
F.tap(F.screen(0, 0.4, 28))
check("a tile by itself has no Move all", session().selected.uid == "p4" and not press("Move all"))
F.tap(F.screen(-36, 0.4, 20))
press("Move all")
whole("a finger takes the whole path")
carry(-44, 24)
check("it is red over the edge of the land", not s.valid, s.refusal and s.refusal.sign)
carry(-12, 0)
F.sent = {}
ui.callbacks.onConfirm()
F.frame()
at = F.sent[1] and F.sent[1].payload.cframe
check("the check mark asks for all of it", #F.sent == 1 and F.sent[1].name == "MovePath" and F.sent[1].payload.uid == "p1" and near(at.Position, -16, -4) and math.abs(at.Y) < 1e-3, at and at.Position)
check("and nothing stays hidden", session().mode == "select" and next(F.hidden) == nil)
BuildMode.exit()
F.lastInput, UIS.MouseEnabled, UIS.TouchEnabled = Enum.UserInputType.MouseMovement, true, false
BuildMode.enter()
table.clear(tiles)
click(F.screen(-36, 0.4, 20))
check("with a mouse the button is over the tile", tiles["Move all"] ~= nil and tiles.Curved ~= nil)
tiles["Move all"]()
whole("and takes the whole path")
BuildMode.exit()
F.lastInput = Enum.UserInputType.Gamepad1
BuildMode.enter()
F.camera.CFrame = CFrame.new(-28, 80, 28) * CFrame.Angles(math.rad(-90), 0, 0)
F.frame()
pad(Enum.KeyCode.ButtonR2)
pad(Enum.KeyCode.ButtonL2)
whole("LT takes the whole path on a gamepad")
BuildMode.exit()
check("leaving puts the path back", next(F.hidden) == nil)
for _, model in paths do
	model:Destroy()
end

---------------------------------------------------------------------------
-- "Store all"
---------------------------------------------------------------------------
local function boxes(): number
	local n = 0
	for _, d in Placement.clientFolder():GetChildren() do
		n += if d.ClassName == "SelectionBox" then 1 else 0
	end
	return n
end
-- The server says which fences can go: all eight, until an animal is in the way.
local stuck, kept = 0, 0
local stored = 0
F.answers.StoreFences = function(payload)
	if stuck > 0 then
		return { ok = false, error = "stuck", animals = stuck }
	elseif not payload.check then
		stored = payload.count
		return { ok = true, stored = payload.count }
	end
	local uids = {}
	for i = 1, 8 - kept do
		table.insert(uids, "f" .. i)
	end
	return { ok = true, uids = uids, kept = kept }
end
F.answers.PickUpAnimals = function()
	local count = stuck
	stuck = 0
	return { ok = true, count = count }
end
F.lastInput, UIS.MouseEnabled, UIS.TouchEnabled = Enum.UserInputType.MouseMovement, true, false
F.camera.CFrame = CFrame.new(0, 80, -10) * CFrame.Angles(math.rad(-90), 0, 0)
BuildMode.enter()
F.frame()
table.clear(tiles)
F.sent = {}
click(F.screen(-30, 2, -20))
check("one fence by itself has no Store all", tiles.Store ~= nil and tiles["Store all"] == nil)
click(F.screen(-4, 2, -8))
check("with a mouse a pen has it", tiles["Store all"] ~= nil)
tiles["Store all"]()
check("the first press only asks, and shows which", #F.sent == 1 and F.sent[1].payload.check and stored == 0 and tiles["Sure? 8"] ~= nil and boxes() == 8, boxes())
click(F.screen(-30, 2, -20))
check("another click drops it", stored == 0 and boxes() == 0)
click(F.screen(-4, 2, -8))
tiles["Store all"]()
tiles["Sure? 8"]()
check("the second press stores them", stored == 8 and boxes() == 0 and session().selected == nil)
-- With an animal in there the button picks it up first, and then asks about the fences.
stuck, stored, F.notices = 2, 0, {}
click(F.screen(-4, 2, -8))
tiles["Pick up all"], tiles["Sure? 8"] = nil, nil
tiles["Store all"]()
check("animals in the way: Pick up all", tiles["Pick up all"] ~= nil and boxes() == 0 and session().selected ~= nil)
tiles["Pick up all"]()
check("that asks about the fences next, and stores none yet", stuck == 0 and stored == 0 and tiles["Sure? 8"] ~= nil and boxes() == 8, F.notices[1])
tiles["Sure? 8"]()
check("and then they go", stored == 8 and boxes() == 0)
kept, stored = 3, 0
click(F.screen(-4, 2, -8))
tiles["Store all"]()
check("only the ones that can go are red", tiles["Sure? 5"] ~= nil and boxes() == 5, F.notices[#F.notices])
kept = 0
BuildMode.exit()

F.lastInput, UIS.MouseEnabled, UIS.TouchEnabled = Enum.UserInputType.Touch, false, true
BuildMode.enter()
F.frame()
stored = 0
F.tap(F.screen(-4, 2, -8))
check("a phone has it", press("Store all") and stored == 0 and boxes() == 8)
check("and asks as well", press("Sure? 8") and stored == 8)
BuildMode.exit()

F.lastInput = Enum.UserInputType.Gamepad1
BuildMode.enter()
F.camera.CFrame = CFrame.new(-4, 80, -8) * CFrame.Angles(math.rad(-90), 0, 0)
F.frame()
stored = 0
pad(Enum.KeyCode.ButtonR2)
pad(Enum.KeyCode.ButtonR3)
check("a gamepad asks with the right stick", stored == 0 and boxes() == 8)
pad(Enum.KeyCode.ButtonB)
check("B drops it", boxes() == 0 and session().selected == nil)
pad(Enum.KeyCode.ButtonR2)
pad(Enum.KeyCode.ButtonR3)
pad(Enum.KeyCode.ButtonR3)
check("a second press stores them", stored == 8)
BuildMode.exit()
check("leaving takes the frames away", boxes() == 0)

check("no warnings", #F.problems == 0, table.concat(F.problems, "; "))
if failed > 0 then
	error(failed .. " failed")
end
