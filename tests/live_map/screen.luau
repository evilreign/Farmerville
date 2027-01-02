-- Moving the map's pieces (src/client/Build/MapMode.luau) with a mouse, a finger and a gamepad.
--   lune run tests/live_map/screen.luau
-- The real screen on the made-up farm of tests/build_touch; the server here does what it is asked.
local roblox = require("@lune/roblox")
local F = require("../build_touch/farm")
local Vector2, Vector3, CFrame, Enum, Instance = roblox.Vector2, roblox.Vector3, roblox.CFrame, roblox.Enum, roblox.Instance

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

---------------------------------------------------------------------------
-- What the screen needs on top of the farm
---------------------------------------------------------------------------
local signals, nextId = {}, 0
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
for class, names in { GuiObject = { "MouseEnter", "MouseLeave", "InputBegan" }, GuiButton = { "Activated", "MouseButton1Down", "MouseButton1Up" }, Instance = { "Destroying", "DescendantAdded" } } do
	for _, name in names do
		roblox.implementProperty(class, name, function(self)
			return signalOf(self, name)
		end)
	end
end
roblox.implementMethod("Instance", "GetPropertyChangedSignal", function(self, name)
	return signalOf(self, "." .. name)
end)
local board: any = nil -- where the board is, if a test says so
roblox.implementProperty("GuiBase2d", "TestSize", function(self)
	return if self.Name == "Bar" then (if board then Vector2.new(400, 100) else Vector2.zero) else F.camera.ViewportSize - F.INSET
end)
roblox.implementProperty("GuiBase2d", "TestPosition", function(self)
	return if self.Name == "Bar" and board then board else Vector2.zero
end)
F.camera.GetPropertyChangedSignal = function()
	return F.signal()
end
F.GuiService.MenuIsOpen = false
F.env.TweenInfo = { new = function() end }
F.services.TweenService = { Create = function()
	return { Play = function() end }
end }
local prompts = { Enabled = true }
F.services.ProximityPromptService = prompts
F.services.Workspace = F.workspace
F.services.CollectionService = { GetTags = function(_, inst)
	return inst:GetTags()
end, RemoveTag = function(_, inst, tag)
	inst:RemoveTag(tag)
end }
local shift = false
F.UIS.IsKeyDown = function()
	return shift
end
local playerGui = Instance.new("Folder")
F.stubs["src/client/Context"].playerGui = playerGui
for _, path in { "src/client/UI/Theme", "src/client/UI/Components" } do
	F.stubs[path] = nil
end
F.stubs["src/shared/PathSurface"] = { still = function() end }
F.stubs["src/client/Util"] = nil
local ready: any, tapped: any
F.stubs["src/client/TouchTap"] = { connect = function(a, b)
	ready, tapped = a, b
end }
local windowOpen = false
local Window: any = { current = nil }
function Window.isOpen()
	return windowOpen or Window.current ~= nil
end
function Window.open(def)
	local win: any = { content = Instance.new("Frame"), group = "window", maid = { give = function(_, one)
		return one
	end } }
	win.close = function()
		if Window.current == win then
			Window.current = nil
		end
	end
	Window.current = win
	def.build(win)
	return win
end
F.stubs["src/client/UI/Window"] = Window
local previews: { () -> any } = {}
F.stubs["src/client/UI/Viewport"] = { create = function(_, build)
	table.insert(previews, build)
end }
local question: any = nil
F.stubs["src/client/UI/AreYouSure"] = { ask = function(q)
	question = q
	return {}
end }
F.State.current.isAdmin = true

-- The world
local world = Instance.new("Folder")
world.Name, world.Parent = "World", F.workspace
local props = Instance.new("Folder")
props.Name, props.Parent = "Props", world
local function piece(name: string, x: number, z: number, tag: string?)
	local model = F.build(name, Vector3.new(4, 4, 4))
	model.Name = name
	local part = model:FindFirstChild("Root")
	part.Name, part.Transparency = "Body", 0
	if tag then
		model:AddTag(tag)
	end
	model.Parent = props
	model:PivotTo(CFrame.new(x, 0, z))
	return model
end
local cart = piece("Prop_Cart", -8, 6, "FV_Spin")
local flower = piece("Flower", 8, 6)
flower:FindFirstChild("Body").CanQuery = false
piece("Prop_Shop", 0, 14, "FV_Shop")
F.barn().Parent = nil

-- The pieces that can be added, as they come from Assets: all are a box of 2, with its front marked
local imported = true
F.stubs["src/shared/Util/Assets"] = { get = function(category, name)
	assert(category == "Props")
	return if imported then { name = name } else nil
end, spawn = function(template)
	local model = F.build(template.name, Vector3.new(2, 2, 2))
	model.Name = template.name
	local part = model:FindFirstChild("Root")
	part.Name, part.Transparency = "Body", 0
	return model
end }
F.services.CollectionService.AddTag = function(_, inst, tag)
	inst:AddTag(tag)
end

-- The server
local open, reply = 0, {} :: { [string]: any }
for _, name in { "Move", "Add", "Delete", "Reset", "Undo", "BringBack", "Save", "Discard" } do
	F.answers["AdminMap" .. name] = function(payload)
		if reply[name] then
			return reply[name]
		end
		open = if name == "Save" or name == "Discard" then 0 else open + 1
		if name == "Move" then
			payload.thing:PivotTo(payload.cframe)
		end
		return { ok = true, unsaved = open, name = "Prop_Cart", distance = 12 }
	end
end

local MapMode = F.load("src/client/Build/MapMode")
MapMode.init()

local home = F.camera.CFrame
local function use(name: string)
	F.camera.CFrame = home
	F.lastInput = if name == "touch" then Enum.UserInputType.Touch elseif name == "pad" then Enum.UserInputType.Gamepad1 else Enum.UserInputType.MouseMovement
	F.UIS.TouchEnabled, F.UIS.MouseEnabled = name == "touch", name == "keys"
end
local function frames(n: number)
	for _ = 1, n do
		F.frame()
	end
end
local function mouse(x: number, y: number, z: number)
	F.mouseAt = F.screen(x, y, z) + F.INSET
	frames(2)
end
local function click(button: string?, processed: boolean?)
	local kind = (Enum.UserInputType :: any)[button or "MouseButton1"]
	F.UIS.InputBegan:Fire({ UserInputType = kind }, processed == true)
	F.UIS.InputEnded:Fire({ UserInputType = kind })
	frames(1)
end
local function key(name: string, seconds: number?)
	local input = { UserInputType = Enum.UserInputType.Keyboard, KeyCode = (Enum.KeyCode :: any)[name] }
	F.UIS.InputBegan:Fire(input, false)
	frames(math.floor((seconds or 0) * 60) + 1)
	F.UIS.InputEnded:Fire(input)
	frames(1)
end
local function pad(name: string, seconds: number?): any
	local f = F.actions.FV_MapPad
	local got = f("FV_MapPad", Enum.UserInputState.Begin, { KeyCode = (Enum.KeyCode :: any)[name] })
	frames(math.floor((seconds or 0) * 60) + 1)
	if F.actions.FV_MapPad then
		f("FV_MapPad", Enum.UserInputState.End, { KeyCode = (Enum.KeyCode :: any)[name] })
	end
	frames(1)
	return got
end
local function look(x: number, y: number, z: number)
	local from = home.Position
	local flat = Vector3.new(x - from.X, 0, z - from.Z)
	F.camera.CFrame = CFrame.new(from) * CFrame.Angles(0, math.atan2(-flat.X, -flat.Z), 0) * CFrame.Angles(math.atan2(y - from.Y, flat.Magnitude), 0, 0)
	frames(2)
end
local function find(name: string): any
	local gui = playerGui:FindFirstChild("FV_MapMode")
	return gui and gui:FindFirstChild(name, true)
end
local function press(name: string)
	signalOf(find(name), "Activated"):Fire()
	frames(1)
end
local function holding(): boolean
	return find("Holding").Visible
end
local function ghost(): any
	for _, d in F.workspace:FindFirstChild("FV_BuildClient"):GetChildren() do
		if d:IsA("Model") then
			return d
		end
	end
	return nil
end
local function last(): any
	local one = F.sent[#F.sent]
	return one and { name = string.gsub(one.name, "^AdminMap", ""), thing = one.payload.thing, asset = one.payload.asset, at = one.payload.cframe }
end
local function near(p: any, x: number, y: number, z: number): boolean
	return (p.Position - Vector3.new(x, y, z)).Magnitude < 0.6
end

---------------------------------------------------------------------------
-- A mouse
---------------------------------------------------------------------------
use("keys")
F.State.current.isAdmin = false
MapMode.start()
check("only for admins", not MapMode.active)
F.State.current.isAdmin = true
MapMode.start()
check("it opens, and prompts stay away", MapMode.active and not prompts.Enabled and not holding())
mouse(0, 2, 12)
click()
check("a stall can't be picked, and it says why", not holding() and #F.notices == 1)
mouse(-8, 2, 4.1)
click(nil, true)
check("a click on a button picks nothing", not holding())
click()
check("a click picks the cart", holding() and string.find(find("Status").Text, "^Cart") ~= nil, find("Status").Text)
check("its copy has no tags", #ghost():GetTags() == 0 and #cart:GetTags() == 1)
check("it stays until the mouse moves", near(F.pivotOf(ghost()), -8, 0, 6))
mouse(-20, 0, 10)
check("then follows it", near(F.pivotOf(ghost()), -20, 0, 10), F.pivotOf(ghost()))
board = Vector2.new(0, 0)
F.mouseAt = Vector2.new(100, 100)
frames(2)
check("but not to the buttons", near(F.pivotOf(ghost()), -20, 0, 10), F.pivotOf(ghost()))
board = nil
mouse(-20, 0, 10)
key("C") -- big steps
key("R")
key("T")
click()
local _, yaw = last().at:ToOrientation()
check("a click puts it down, turned and raised", last().name == "Move" and last().thing == cart and near(last().at, -20, 1, 10) and math.abs(math.deg(yaw) - 15) < 0.1, last().at)
check("and the hand is empty, with one change to save", not holding() and ghost() == nil and find("Save") ~= nil and #F.sent == 1)
mouse(-20, 3, 8.2)
click()
check("picked again", holding())
shift = true
key("R")
shift = false
key("E")
key("G", 0.75)
mouse(-20, 0, 2)
click()
_, yaw = last().at:ToOrientation()
check("turned back, a quarter on, and held down it sinks smoothly", math.abs(math.deg(yaw) - 90) < 0.1 and last().at.Y < -3 and last().at.Y > -6, last().at)
cart:PivotTo(CFrame.new(-8, 0, 6))

-- Fine steps, the ground and walls
local function at(): any
	return F.pivotOf(ghost())
end
local function wall(name: string, size, x, y, z)
	local part = Instance.new("Part")
	part.Name, part.Size, part.CFrame, part.Parent = name, size, CFrame.new(x, y, z), F.workspace
	return part
end
mouse(-8, 2, 4.1)
click()
key("C")
check("C goes round to fine steps", string.find(find("Steps").Text, "Fine") ~= nil, find("Steps").Text)
key("R")
key("T")
_, yaw = at():ToOrientation()
check("one degree and a hair up", math.abs(math.deg(yaw) - 1) < 0.01 and math.abs(at().Y - 0.05) < 0.001, at())
key("T", 1)
check("held down it still creeps", at().Y > 0.3 and at().Y < 0.6, at().Y)
key("B")
check("B sets it on the ground", math.abs(at().Y) < 0.001, at().Y)
key("X")
cart:PivotTo(CFrame.new(-8, -1.5, 6))
mouse(-8, 2, 4.1)
click()
key("B")
check("also one that was sunk in", math.abs(at().Y) < 0.001, at().Y)
key("X")
cart:PivotTo(CFrame.new(-8, 0, 6))
mouse(-8, 2, 4.1)
click()
local side = wall("Side", Vector3.new(1, 12, 30), -20.5, 6, 6) -- its face is at -20
mouse(-18.8, 0, 8)
check("it stops at a wall", math.abs(at().X + 18) < 0.05 and math.abs(at().Y) < 0.01, at())
side.Parent = nil
local hill = wall("Hill", Vector3.new(40, 2, 40), -20, 1, 10)
hill.CFrame = CFrame.new(-20, 1, 10) * CFrame.Angles(0, 0, math.rad(10))
mouse(-20, 2, 10)
local under = at().Position
local high = 1 + (under.X + 1.6 + 20) * math.tan(math.rad(10)) + 1 / math.cos(math.rad(10))
check("on a slope no corner is in the ground", math.abs(under.Y - high) < 0.1, string.format("%.2f %.2f", under.Y, high))
hill.Transparency = 1
frames(1)
check("nor does it fall through a floor that can't be seen", math.abs(at().Y - high) < 0.6, at().Y)
hill.Parent = nil
key("C")
key("C") -- big again
key("X")

local count = #F.sent
mouse(-8, 2, 4.1)
click()
click()
check("put down where it was: nothing to ask", #F.sent == count and not holding())
click()
mouse(-20, 0, 10)
click("MouseButton2")
check("a right-click lets go", #F.sent == count and not holding() and near(F.pivotOf(cart), -8, 0, 6))
mouse(8, 2, 4.1)
click()
check("a flower that lets rays through can be picked", holding() and string.find(find("Status").Text, "^Flower") ~= nil)
key("Delete")
check("Delete", last().name == "Delete" and last().thing == flower and not holding())
key("Z")
check("Z undoes", last().name == "Undo")
mouse(-8, 2, 4.1)
click()
reply.Move = { ok = false, error = "That's too far away." }
mouse(-20, 0, 10)
click()
check("when the server says no, it stays in the hand", holding() and ghost() ~= nil)
reply.Move = nil
cart.Parent = nil
frames(1)
check("and if somebody else takes the piece away it is let go", not holding() and ghost() == nil)
cart.Parent = props

press("Done")
check("leaving with changes asks", MapMode.active and question ~= nil and string.find(question.warning, "%d") ~= nil)
question.yes()
check("saves, and is gone", last().name == "Save" and not MapMode.active and prompts.Enabled and find("Bar") == nil)
check("the flower lets rays through again", flower:FindFirstChild("Body").CanQuery == false)
question = nil
MapMode.start()
press("Done")
check("with nothing to save it just ends", question == nil and not MapMode.active)

---------------------------------------------------------------------------
-- A touch screen
---------------------------------------------------------------------------
check("taps are nobody's while it is off", not ready())
use("touch")
MapMode.start()
check("and its own while it is on", ready())
local function tap(x: number, y: number, z: number)
	tapped(F.screen(x, y, z) + F.INSET)
	frames(1)
end
tap(-8, 2, 4.1)
check("a tap picks the cart", holding() and string.find(find("Status").Text, "^Cart") ~= nil)
look(10, 0, 20)
check("looking around leaves it there", near(F.pivotOf(ghost()), -8, 0, 6))
press("Move")
look(-14, 0, 12)
check("after Move it goes along", near(F.pivotOf(ghost()), -14, 0, 12), F.pivotOf(ghost()))
press("Move")
look(0, 0, 20)
check("and holds still again", near(F.pivotOf(ghost()), -14, 0, 12))
local finger = { UserInputType = Enum.UserInputType.Touch }
signalOf(find("Turn left"), "InputBegan"):Fire(finger)
frames(61)
F.UIS.InputEnded:Fire(finger)
frames(2)
press("Put down")
_, yaw = last().at:ToOrientation()
check("a held button turns it smoothly", last().name == "Move" and math.deg(yaw) > 60 and math.deg(yaw) < 85, math.deg(yaw))
F.camera.CFrame = home
cart:PivotTo(CFrame.new(-8, 0, 6))
tap(-8, 2, 4.1)
press("Put back")
check("Put back", last().name == "Reset" and not holding())
press("Bring back deleted")
check("Bring back deleted", last().name == "BringBack" and F.notices[#F.notices] == "Cart is back, 3 Ft from you.", F.notices[#F.notices])
press("Done")
question.no()
check("throwing away", last().name == "Discard" and not MapMode.active)

---------------------------------------------------------------------------
-- A gamepad
---------------------------------------------------------------------------
use("pad")
MapMode.start()
look(-8, 2, 4.1)
pad("ButtonR2")
check("RT picks what the middle points at", holding())
look(-14, 0, 12)
check("it waits for LT", near(F.pivotOf(ghost()), -8, 0, 6))
pad("ButtonL2")
frames(2)
check("then goes along", near(F.pivotOf(ghost()), -14, 0, 12))
pad("ButtonX")
check("X changes the steps", string.find(find("Steps").Text, "Fine") ~= nil)
pad("DPadUp", 0.5)
pad("ButtonY")
check("Y sets it on the ground", math.abs(at().Y) < 0.001)
pad("ButtonX")
pad("ButtonX")
pad("ButtonR1")
pad("DPadUp")
pad("ButtonR2")
_, yaw = last().at:ToOrientation()
check("RT puts it down, turned and raised", last().name == "Move" and near(last().at, -14, 1, 12) and math.abs(math.deg(yaw) + 15) < 0.1, last().at)
pad("DPadLeft")
check("D-pad left undoes", last().name == "Undo")
pad("DPadRight")
check("right brings back", last().name == "BringBack")
cart:PivotTo(CFrame.new(-8, 0, 6))
look(-8, 2, 4.1)
pad("ButtonR2")
pad("DPadRight")
check("with a piece in hand it deletes", last().name == "Delete" and not holding())
pad("ButtonR2")
pad("DPadLeft")
check("and left puts it back", last().name == "Reset")
pad("ButtonR2")
pad("ButtonB")
check("B lets go", MapMode.active and not holding())
pad("ButtonL2")
check("LT saves", last().name == "Save")
windowOpen = true
check("a window keeps its buttons", pad("ButtonB") == Enum.ContextActionResult.Pass and MapMode.active)
windowOpen = false
pad("ButtonB")
check("B leaves", not MapMode.active and F.actions.FV_MapPad == nil)

MapMode.start()
F.State.current.isAdmin = false
F.State.Changed:Fire()
check("it ends when the perks go off", not MapMode.active)

---------------------------------------------------------------------------
-- Adding a piece, and putting it on a table
---------------------------------------------------------------------------
F.State.current.isAdmin = true
local function choose(name: string)
	signalOf(Window.current.content:FindFirstChild(name, true), "Activated"):Fire()
	frames(1)
end
use("keys")
MapMode.start()
press("Add a piece")
check("the window has a card for every piece", Window.current ~= nil and #previews == 23, #previews)
check("and a picture on it", previews[1]() ~= nil)
mouse(-20, 0, 10)
choose("Prop_Mkt_Table")
frames(2)
check("the chosen one is in hand and follows the mouse, on the ground", Window.current == nil and holding() and near(at(), -20, 0, 10) and string.find(find("Status").Text, "^Market table") ~= nil, holding() and at())
check("without what only works on a piece that is there", not find("Delete").Visible and not find("Put back").Visible and find("Put down").Visible)
local sent = #F.sent
click()
check("a click asks for it", #F.sent == sent + 1 and last().name == "Add" and last().asset == "Prop_Mkt_Table" and near(last().at, -20, 0, 10) and not holding() and ghost() == nil)
key("N")
choose("Prop_Mkt_Pie")
key("Delete")
check("N works too, and Delete lets go of it", #F.sent == sent + 1 and not holding() and ghost() == nil)
local top = wall("Top", Vector3.new(8, 0.4, 8), -20, 2.8, 10) -- its top is at 3
key("N")
choose("Prop_Mkt_Pie")
mouse(-20, 3, 10)
check("it stands on a table", holding() and math.abs(at().Y - 3) < 0.01, at())
mouse(-20, 3, 13.2)
check("also at its edge", math.abs(at().Y - 3) < 0.01, at())
click()
check("and is put down there", last().name == "Add" and math.abs(last().at.Y - 3) < 0.01)
mouse(-8, 2, 4.1)
click()
mouse(-20, 3, 10)
check("a piece that was there already goes on it too", holding() and math.abs(at().Y - 3) < 0.01, at())
key("X")
local lid = wall("Lid", Vector3.new(8, 0.4, 8), -20, 6.2, 10) -- a shelf: 3 studs between the boards
key("N")
choose("Prop_Mkt_Honey")
mouse(-20, 3, 7)
check("and between two shelves", math.abs(at().Y - 3) < 0.01, at())
key("X")
top.Parent, lid.Parent = nil, nil
imported = false
key("N")
choose("Prop_Mkt_Pie")
check("one that isn't imported yet says so", not holding() and string.find(F.notices[#F.notices], "isn't in this version") ~= nil)
imported = true
MapMode.stop()

use("touch")
MapMode.start()
look(-14, 0, 12)
press("Add a piece")
choose("Prop_Mkt_Shelf")
check("on a phone it stands where the middle points", holding() and near(at(), -14, 0, 12), holding() and at())
press("Put down")
check("and Put down adds it", last().name == "Add" and last().asset == "Prop_Mkt_Shelf")
MapMode.stop()

use("pad")
MapMode.start()
look(-14, 0, 12)
pad("ButtonY")
check("Y opens the window with a card selected", Window.current ~= nil and F.GuiService.SelectedObject ~= nil)
pad("ButtonB")
check("B closes only that", Window.current == nil and MapMode.active and F.GuiService.SelectedObject == nil)
pad("ButtonY")
choose("Prop_Mkt_Clock")
look(-20, 0, 14)
check("the chosen one goes along", holding() and F.GuiService.SelectedObject == nil and near(at(), -20, 0, 14), holding() and at())
pad("ButtonR2")
check("RT puts it down", last().name == "Add" and last().asset == "Prop_Mkt_Clock" and not holding())
MapMode.stop()

-- The board on every screen
F.State.current.isAdmin = true
for name, one in { phone = { "touch", 844, 390 }, small_phone = { "touch", 667, 375 }, upright_phone = { "touch", 390, 844 }, tablet = { "touch", 1024, 768 }, pc = { "keys", 1920, 1080 }, tv = { "pad", 1920, 1080 } } do
	use(one[1])
	F.camera.ViewportSize = Vector2.new(one[2], one[3])
	F.load("src/client/UI/Components").currentScale = math.clamp(math.min(one[2] / 1280, one[3] / 760), 0.55, 1.25) -- as it works it out
	MapMode.start()
	look(-8, 2, 4.1)
	if one[1] == "touch" then
		tap(-8, 2, 4.1)
	elseif one[1] == "pad" then
		pad("ButtonR2")
	else
		mouse(-8, 2, 4.1)
		click()
	end
	local bar, grid = find("Bar"), find("Holding"):FindFirstChildOfClass("UIGridLayout")
	local scale = F.load("src/client/UI/Components").currentScale
	local wide, tall = bar.Size.X.Offset * scale, bar.Size.Y.Offset * scale
	local left, bottom = bar.Position.X.Offset * scale, -bar.Position.Y.Offset * scale
	check(name .. ": the board is on the screen, and leaves half of it free", holding() and left >= 0 and left + wide <= one[2] and bottom + tall <= (one[3] - 58) * 0.62, string.format("%s %.0f+%.0f of %d, %.0f+%.0f of %d", tostring(holding()), left, wide, one[2], bottom, tall, one[3]))
	local cell = grid.CellSize
	check(name .. ": its buttons are big enough", cell.X.Offset * scale >= 44 and cell.Y.Offset * scale >= (if one[1] == "touch" then 34 else 24), string.format("%.0f x %.0f", cell.X.Offset * scale, cell.Y.Offset * scale))
	MapMode.stop()
end

check("no errors", #F.problems == 0, F.problems[1])
print(if failed == 0 then "all fine" else failed .. " failed")
if failed > 0 then
	error("failed")
end
