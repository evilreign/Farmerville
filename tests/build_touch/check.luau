-- Build mode on a phone, and moving fences: plays taps and drags through the real
-- BuildMode, Fingers, FenceTool and Placement on a small made-up farm (farm.luau).
--   lune run tests/build_touch/check.luau
local roblox = require("@lune/roblox")
local F = require("./farm")
local CFrame, Vector2, Vector3, Enum = roblox.CFrame, roblox.Vector2, roblox.Vector3, roblox.Enum
local camera, INSET, UIS, GuiService, actions = F.camera, F.INSET, F.UIS, F.GuiService, F.actions
local ui, State, items, HALF, SIZES, load = F.ui, F.State, F.items, F.HALF, F.SIZES, F.load
local pivotOf, build, buildFence, put = F.pivotOf, F.build, F.buildFence, F.put
local frame, down, move, up, tap, drag, screen = F.frame, F.down, F.move, F.up, F.tap, F.drag, F.screen
F.stubs["src/client/Util"] = setmetatable({ round1 = tostring, length = tostring }, { __index = F.stubs["src/client/Util"] })
local BuildMode = load("src/client/Build/BuildMode")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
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
-- Drags what is in the hand to a place on the ground.
local function carry(x: number, z: number)
	local from = ghost()
	drag(screen(from.X, from.Y, from.Z), screen(x, 0, z))
end
local trough = put("trough", build("trough_wooden", SIZES.trough_wooden), 8, 4)
local gnome = put("gnome", build("deco_gnome", SIZES.deco_gnome), -8, 8)
local path = put("path", build("path_brick", SIZES.path_brick), -8, 0)
local barn = F.barn()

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
F.notices = {}
tap(screen(0, 6, 26))
check("the barn can't be picked, and says why", selected() == nil and F.notices[1] == "The barn can't be moved.", F.notices[1])

---------------------------------------------------------------------------
-- Moving
---------------------------------------------------------------------------
check("the thumbstick works while nothing is held", GuiService.TouchControlsEnabled)
F.sent = {}
local before = at(trough)
check("a finger sliding over an item is the camera's, and moves nothing", drag(screen(8, 1.5, 4), screen(16, 1.5, 12)) and BuildMode.getSession().mode == "select" and selected() == nil and at(trough) == before)
tap(screen(8, 1.5, 4))
check("so is one over the selected item", drag(screen(8, 1.5, 4), screen(16, 1.5, 12)) and BuildMode.getSession().mode == "select" and selected() == "trough" and at(trough) == before)
press("Move")
local from = ghost()
local leaked = drag(screen(from.X, 0.5, from.Z), screen(16, 0.5, 12))
check("after Move, dragging it doesn't turn the camera or walk", not leaked)
check("the item went along", (ghost() - Vector3.new(16, 0, 12)).Magnitude < 2.9, ghost())
check("nothing is sent before the check button", #F.sent == 0 and at(trough) == before)
check("the check button and the turn buttons are there", ui.mode == "move")
check("and the thumbstick still works", GuiService.TouchControlsEnabled)
local was = ghost()
local view = camera.CFrame
camera.CFrame = view + Vector3.new(-8, 0, 0)
frame()
check("it goes along when the player walks", math.abs(math.abs(ghost().X - was.X) - 8) < 0.01 and math.abs(ghost().Z - was.Z) < 0.01, ghost())
camera.CFrame = view
frame()
check("and back", (ghost() - was).Magnitude < 1e-3)
check("a finger anywhere else is for the camera and the thumbstick", drag(screen(-20, 0, 0), screen(-24, 0, 0)) and (ghost() - was).Magnitude < 1e-3)
F.onStick = true
check("so is a thumb on the stick, unless it is right on the middle of the item", drag(screen(was.X, 0, was.Z) + Vector2.new(60, 0), screen(0, 0, 0)) and (ghost() - was).Magnitude < 1e-3)
F.onStick = false
carry(12, 8)
check("a finger on it drags it", (ghost() - Vector3.new(12, 0, 8)).Magnitude < 0.1, ghost())
local one = down(screen(ghost().X, 0.5, ghost().Z))
move(one, screen(8, 0, 4))
local held = ghost()
local two, passed = down(screen(20, 0, 0))
local turned = move(two, screen(0, 0, 0))
move(one, screen(20, 0, 0))
check("a second finger looks around, and lets go of the item", passed and turned and (ghost() - held).Magnitude < 1e-3, ghost())
up(two)
up(one)
check("and after both are up", (ghost() - held).Magnitude < 1e-3)
ui.callbacks.onTurn(-1)
frame()
check("it turns", BuildMode.getSession().yaw == 270)
F.lastInput = Enum.UserInputType.Accelerometer
frame()
check("tilting the phone changes nothing", BuildMode.getSession().touchMode and (ghost() - held).Magnitude < 1e-3)
F.lastInput = Enum.UserInputType.Touch
ui.callbacks.onConfirm()
frame()
check("the check button puts it there", #F.sent == 1 and F.sent[1].name == "Move" and (pivotOf(trough).Position - held).Magnitude < 1e-3 and selected() == "trough")
check("the thumbstick is back", GuiService.TouchControlsEnabled)
press("Move")
local function middle(): Vector3
	local from, way = camera.CFrame.Position, camera.CFrame.LookVector
	return from - way * (from.Y / way.Y)
end
local function inMiddle(): boolean
	local off = ghost() - middle()
	return math.abs(off.X) <= 2.01 and math.abs(off.Z) <= 2.01
end
check("Move takes it to the middle of the screen", ui.mode == "move" and inMiddle(), ghost())
was = ghost()
tap(screen(0, 0, -4))
check("a tap somewhere else does nothing", (ghost() - was).Magnitude < 1e-3)
ui.callbacks.onCancel()
frame()
check("cancel leaves it where it was", #F.sent == 1 and (pivotOf(trough).Position - held).Magnitude < 1e-3 and ui.mode == "select")
tap(screen(-24, 0, 14))
check("grass is the camera's", selected() == nil and drag(screen(-24, 0, 14), screen(-24, 0, 4)))
check("so is a path that isn't selected", drag(screen(-8, 0.4, -2), screen(0, 0, -2)) and ui.mode == "select")
F.covered = true
check("a button keeps its own touch", drag(screen(-8, 1.5, 8), screen(0, 0, 0)) and ui.mode == "select")
F.covered = false

---------------------------------------------------------------------------
-- Placing
---------------------------------------------------------------------------
State.current.inventory.deco_gnome = 2
F.sent = {}
ui.callbacks.onPickItem("deco_gnome")
frame()
check("a new item starts in the middle of the screen", BuildMode.getSession().valid and inMiddle(), ghost())
ui.callbacks.onConfirm()
frame()
check("placed", #F.sent == 1 and F.sent[1].name == "Place")
check("the next one is there too", ui.mode == "place" and inMiddle(), ghost())
ui.callbacks.onConfirm()
frame()
check("after the last one the hand is empty", ui.mode == "select" and GuiService.TouchControlsEnabled)

-- A new fence: its ball runs along the ground, also when the view passes over a thing.
do
	local before = camera.CFrame
	local tall = F.put("tall", build("deco_gnome", Vector3.new(3, 8, 3)), -20, -10)
	State.current.inventory.fence_t1 = 20
	ui.callbacks.onPickItem("fence_t1")
	local worst, passed = 0, false
	for i = 0, 40 do
		camera.CFrame = CFrame.new(-26 + i * 0.3, 14, 12) * CFrame.Angles(math.rad(-27), 0, 0)
		frame()
		local s = BuildMode.getSession()
		local off = s.fence.finish - middle()
		worst = math.max(worst, Vector2.new(off.X, off.Z).Magnitude)
		passed = passed or math.abs(middle().X + 20) < 1
	end
	check("the ball of a new fence isn't thrown off by things in the view", BuildMode.getSession().mode == "fence" and passed and worst < 1, worst)
	ui.callbacks.onCancel()
	tall:Destroy()
	State.current.inventory.fence_t1 = nil
	camera.CFrame = before
	frame()
end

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
F.sent = {}
check("a finger sliding over a fence moves nothing", drag(screen(-5.5, 2.5, 4), screen(3.6, 2.5, 13)) and ui.mode == "select" and #F.sent == 0)
tap(screen(4.5, 2.5, 4))
check("a gate is selected with its buttons", selected() == "c" and #ui.actions == 5)
ui.callbacks.onSnap() -- on, for the next few
press("Move")
carry(10, 12)
ui.callbacks.onTurn(1)
frame()
carry(1.4, 6.8)
check("turned, its end meets the corner", (ghost() - Vector3.new(2, 0, 6.5)).Magnitude < 0.01, ghost())
ui.callbacks.onConfirm()
frame()
check("the corner is kept when placed", (pivotOf(c).Position - Vector3.new(2, 0, 6.5)).Magnitude < 0.01, at(c))
press("Move")
carry(20, 14)
local lone = ghost()
check("by itself its end is on the grid", math.abs((lone.Z + 2.5) % 4) < 0.01 or math.abs((lone.Z - 2.5) % 4) < 0.01, lone)
ui.callbacks.onSnap()
ui.callbacks.onCancel()
frame()
-- Back into its own gap, with a trough in the way of the finger.
put("t", build("trough_wooden", SIZES.trough_wooden), 4, 1)
tap(screen(-5.5, 2.5, 4))
press("Move")
carry(-5, 4.6)
check("a fence goes back into the run", (ghost() - Vector3.new(-5.5, 0, 4)).Magnitude < 0.01, ghost())
carry(4.5, 3.6)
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
F.lastInput, UIS.MouseEnabled, UIS.TouchEnabled = Enum.UserInputType.MouseMovement, true, false
frame()
check("a mouse switches it to the computer's controls", not BuildMode.getSession().touchMode and GuiService.TouchControlsEnabled)
F.sent = {}
local home = pivotOf(a).Position
local function mouse(to)
	F.mouseAt = to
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
check("a mouse drag puts a fence in line at once", #F.sent == 1 and (pivotOf(a).Position - Vector3.new(4.5, 0, 4)).Magnitude < 0.01, at(a))
mouseDrag(screen(4.5, 4, 4), screen(-5.2, 4, 4.3))
check("and back", (pivotOf(a).Position - home).Magnitude < 0.01, at(a))

---------------------------------------------------------------------------
-- The barn is in the way
---------------------------------------------------------------------------
-- Straight down on its left wall (at x = -W). Its walls and roof are looked through.
local Progression = load("src/shared/Config/Progression")
local TIER = Progression.BARN_TIERS[1]
barn = F.barn()
barn:PivotTo(CFrame.new(0, 0, 10))
barn.PrimaryPart.Size = Vector3.new(0.1, 0.1, 0.1)
local LEFT, MIDDLE = -(TIER.width + TIER.penDepth) / 2, 10
local INNER = LEFT + 1
for _, model in items:GetChildren() do
	model:Destroy()
end
frame()
local function aim(tool, x, z)
	tool:update(Vector3.new(x, 0, z), false)
	return tool.finish
end
local function near(p, x, z): boolean
	return math.abs(p.X - x) < 0.02 and math.abs(p.Z - z) < 0.02
end
local called = {}
local function newTool()
	return FenceTool.new({
		itemId = "fence_t1", plotCF = CFrame.new(), groundY = 0,
		landSize = function() return HALF * 2 end, snapStep = function() return 4 end,
		itemsFolder = function() return items end, barn = function() return barn end,
		notify = function(text) table.insert(F.notices, text) end, count = function() return 99 end,
		call = function(_, payload)
			table.insert(called, payload)
			return { ok = true }
		end,
	})
end
local tool = newTool()
aim(tool, LEFT - 12, MIDDLE - 2)
tool:click()
local start = tool.start
local finish = aim(tool, 24, start.Z)
F.notices = {}
tool:click()
check("a fence drawn across the barn is red to where you point", near(finish, 24, start.Z) and not tool.runValid and tool.cursorMarker.Color == Placement.INVALID_COLOR, finish)
check("a press then builds nothing and says why", #called == 0 and F.notices[1] == "The barn is in the way.", F.notices[1])
finish = aim(tool, LEFT + 1.5, start.Z)
check("pointed at the wall it ends there", near(finish, LEFT, start.Z) and tool.runValid, finish)
tool:click()
check("and is built up to there", #called == 1 and near(called[1].b, LEFT, start.Z))
F.notices = {}
aim(tool, 0, start.Z)
tool:click()
check("from the wall it can't go on inwards", #called == 1 and F.notices[1] == "The barn is in the way.", F.notices[1])
tool:destroy()
tool = newTool()
aim(tool, -8, MIDDLE + 2)
tool:click()
start = tool.start
finish = aim(tool, LEFT - 0.5, start.Z)
check("a fence in the barn ends at the inside of its wall", near(finish, INNER, start.Z) and tool.runValid, finish)
tool:destroy()

-- At the border a fence stands just inside it, so a pen can be as wide as the land.
for _, fine in { false, true } do
	local by = if fine then "a finger or the middle of the screen" else "a mouse"
	local built, edge = barn, HALF - 0.6
	barn = nil
	local fence = newTool()
	local function to(x, z)
		fence:update(Vector3.new(x, 0, z), false, fine)
		return fence.finish
	end
	check(`with {by}: nothing pulls 4 studs further in`, near(to(HALF - 4, 0), HALF - 4, 0), fence.finish)
	check(`a corner goes to the inside of the border`, near(to(-HALF - 0.3, -HALF + 0.3), -edge, -edge) and fence.cursorValid, fence.finish)
	fence:click()
	check("the next corner too, and the fence is allowed", near(to(HALF - 0.2, -HALF + 0.2), edge, -edge) and fence.runValid, fence.finish)
	fence:click()
	check("and along the other side", math.abs(to(HALF - 0.2, 0).X - edge) < 0.02 and fence.runValid, fence.finish)
	to(HALF + 6, 0)
	check("and well outside is still outside", not fence.runValid, fence.finish)
	fence:destroy()
	barn = built
end

-- On a phone the white ball follows the view closely; with a mouse it keeps the big grid.
do
	local built = barn
	barn = nil -- its walls pull an end from further away
	local fence = newTool()
	local function off(x, z, fine): number
		fence:update(Vector3.new(x, 0, z), false, fine)
		return (fence.finish - Vector3.new(x, 0, z)).Magnitude
	end
	fence:update(Vector3.new(-30, 0, -30), false, true)
	fence:click()
	local worst, jump, last = 0, 0, nil
	for i = 0, 400 do -- a slow look round, far from the start
		local turn = math.rad(5 + i * 0.2)
		worst = math.max(worst, off(-30 + 30 * math.cos(turn), -30 + 30 * math.sin(turn), true))
		jump = math.max(jump, if last then (fence.finish - last).Magnitude else 0)
		last = fence.finish
	end
	check("the ball stays by where a phone's player looks", worst < 1.6 and jump < 2.5, `{worst} {jump}`)
	fence:update(Vector3.new(-5, 0, -29.3), false, true)
	check("a nearly straight fence still comes out straight", near(fence.finish, -5, fence.start.Z), fence.finish)
	off(-9.4, -21.3, false)
	local delta = fence.finish - fence.start
	local steps = math.deg(math.atan2(delta.Z, delta.X)) / 15
	check("with a mouse it keeps to steps of 15 degrees", math.abs(steps - math.round(steps)) < 0.01, steps)
	fence:destroy()
	barn = built
end

-- Snap has its own switch for fences, which starts off.
do
	camera.CFrame = CFrame.new(0, 60, -14) * CFrame.Angles(math.rad(-90), 0, 0)
	State.current.inventory.fence_t1, State.current.inventory.deco_gnome = 99, 1
	if not BuildMode.getSession() then
		BuildMode.enter()
	end
	ui.callbacks.onPickItem("deco_gnome")
	frame()
	check("snap is on for other things", ui.snap == true)
	ui.callbacks.onPickItem("fence_t1")
	frame()
	check("and off for a fence", ui.snap == false)
	local fence = BuildMode.getSession().fence
	local function to(x, z)
		mouse(screen(x, 0, z) + INSET)
		return fence.finish
	end
	to(-20, -26)
	fence:click()
	check("off: it ends where the mouse is, at any angle", (to(-5.6, -20.3) - Vector3.new(-5.6, 0, -20.3)).Magnitude < 0.3, fence.finish)
	ui.callbacks.onSnap()
	to(-5.6, -20.3)
	local delta = fence.finish - fence.start
	local steps = math.deg(math.atan2(delta.Z, delta.X)) / 15
	check("on: it goes in steps of 15 degrees", ui.snap == true and math.abs(steps - math.round(steps)) < 0.01, steps)
	ui.callbacks.onSnap()
	check("off again while drawing", (to(-5.6, -20.3) - Vector3.new(-5.6, 0, -20.3)).Magnitude < 0.3 and ui.snap == false, fence.finish)
	fence:endChain()
	local post = put("post", buildFence("fence_t1", 8), 10, -24)
	fence.endsDirty = true
	check("off: it joins a fence right beside it", near(to(14.6, -23.6), 14, -24), fence.finish)
	check("and not one further off", not near(to(15.4, -23.2), 14, -24), fence.finish)
	ui.callbacks.onSnap()
	check("on: it does", near(to(15.4, -23.2), 14, -24), fence.finish)
	ui.callbacks.onSnap()
	ui.callbacks.onPickItem("deco_gnome")
	frame()
	check("the other things kept theirs", ui.snap == true)
	ui.callbacks.onSelectTool()
	frame()
	post:Destroy()
end

camera.CFrame = CFrame.new(LEFT, 60, MIDDLE) * CFrame.Angles(math.rad(-90), 0, 0)
frame()
local thing = put("thing", build("deco_gnome", SIZES.deco_gnome), LEFT - 14, MIDDLE)
frame()
F.sent, F.notices = {}, {}
mouseDrag(screen(LEFT - 14, 0, MIDDLE), screen(LEFT, 0, MIDDLE))
check("a thing dropped in the wall goes back, and the player hears why", #F.sent == 0 and near(pivotOf(thing).Position, LEFT - 14, MIDDLE) and F.notices[1] == "The barn is in the way.", at(thing))
thing:PivotTo(CFrame.new(LEFT, 0, MIDDLE))
mouse(screen(LEFT, 0, MIDDLE) + INSET)
F.sent = {}
mouseDrag(screen(LEFT, 0, MIDDLE), screen(LEFT - 14, 0, MIDDLE))
check("one that is in the wall already can be moved away", #F.sent == 1 and pivotOf(thing).Position.X < LEFT - 8, at(thing))
thing:PivotTo(CFrame.new(LEFT - 14, 0, MIDDLE))
local pine = CFrame.new(-8, 0, MIDDLE)
check("a tree in the barn is in its way", Placement.inBarnWall("land_tree_pine", pine, Vector3.one, CFrame.new()))
State.current.inventory.deco_gnome = 1
BuildMode.enter("deco_gnome")
mouse(screen(LEFT, 0, MIDDLE) + INSET)
local held = BuildMode.getSession()
local function isRed(): boolean
	return held.ghostHighlight.FillColor == Placement.INVALID_COLOR and held.ghostHighlight.FillTransparency < 0.5
end
check("a thing in the wall is where you point, and red", isRed() and not held.valid and math.abs(held.lastCF.Position.X - LEFT) <= 2)
check("a sign over it says why", held.ghostSign.gui.Enabled and held.refusal.sign == "The barn is in the way", held.refusal.sign)
mouse(screen(LEFT - 14, 0, MIDDLE) + INSET)
check("it is fine again beside it", held.valid and not isRed() and not held.ghostSign.gui.Enabled)
mouse(screen(LEFT - 34, 0, MIDDLE) + INSET)
F.sent, F.notices = {}, {}
check("over the edge of the land it is red too", isRed() and held.refusal.sign == "Outside your land", held.lastCF.Position)
ui.callbacks.onConfirm()
check("and a press places nothing and says why", #F.sent == 0 and string.find(F.notices[1], "inside your unlocked land") ~= nil, F.notices[1])
BuildMode.exit()

-- No trough goes inside another one. A press puts one down, and what is held turns red there at once.
State.current.inventory.trough_wooden = 5
camera.CFrame = CFrame.new(LEFT - 20, 60, 0) * CFrame.Angles(math.rad(-90), 0, 0)
BuildMode.enter("trough_wooden")
mouse(screen(LEFT - 20, 0, 0) + INSET)
held = BuildMode.getSession()
check("a trough is fine on free ground", held.valid and not isRed(), held.refusal and held.refusal.sign)
F.sent, F.notices = {}, {}
ui.callbacks.onConfirm()
frame()
local first = held.lastCF.Position
check("it is put down", #F.sent == 1 and F.sent[1].name == "Place")
check("the next one is red there, without moving the mouse", isRed() and held.refusal.sign == "Another trough is in the way", held.refusal and held.refusal.sign)
ui.callbacks.onConfirm()
check("a press puts no trough in it, and says why", #F.sent == 1 and F.notices[#F.notices] == "Another trough is in the way.", F.notices[#F.notices])
mouse(screen(first.X, 0, first.Z + 12) + INSET)
check("it is fine again further on", held.valid and not isRed(), held.refusal and held.refusal.sign)
BuildMode.exit()
check("closed", actions.FV_BuildDrag == nil and F.hotbar() and GuiService.TouchControlsEnabled)
check("no warnings", #F.problems == 0, table.concat(F.problems, "; "))
if failed > 0 then
	error(failed .. " failed")
end
