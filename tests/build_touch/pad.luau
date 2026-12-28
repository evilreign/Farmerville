-- Build mode with a gamepad, as on a console: what you hold stands where the middle of the
-- screen points while the sticks walk and look around, and nothing on the screen takes the
-- sticks away. Played through the real BuildMode and PadAim on the farm of farm.luau.
--   lune run tests/build_touch/pad.luau
local roblox = require("@lune/roblox")
local F = require("./farm")
local CFrame, Vector3, Enum = roblox.CFrame, roblox.Vector3, roblox.Enum
local ui, State, GuiService = F.ui, F.State, F.GuiService
F.stubs["src/client/Util"] = setmetatable({ round1 = tostring }, { __index = F.stubs["src/client/Util"] })
local root = roblox.Instance.new("Part")
root.Position = Vector3.new(0, 3, -20)
root.Name = "HumanoidRootPart"
local character = roblox.Instance.new("Model")
root.Parent = character
F.stubs["src/client/Context"].player = { Character = character, RequestStreamAroundAsync = function() end }
local prompts = { Enabled = true, PromptShown = F.signal(), PromptHidden = F.signal() }
F.services.ProximityPromptService = prompts
local cursor = { GamepadCursorEnabled = false }
function cursor.DisableGamepadCursor()
	cursor.GamepadCursorEnabled = false
end
F.services.GamepadService = cursor
local BuildMode = F.load("src/client/Build/BuildMode")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function session()
	return BuildMode.getSession()
end
local function press(key): boolean
	local begun = F.actions.FV_BuildPad("FV_BuildPad", Enum.UserInputState.Begin, { KeyCode = key })
	F.frame()
	if F.actions.FV_BuildPad then
		F.actions.FV_BuildPad("FV_BuildPad", Enum.UserInputState.End, { KeyCode = key })
		F.frame()
	end
	return begun == Enum.ContextActionResult.Sink
end
-- The camera behind a player at x, z, looking along +Z and `down` degrees to the ground.
local function stand(x: number, z: number, down: number)
	root.Position = Vector3.new(x, 3, z)
	local turned = CFrame.new(x, 5, z) * CFrame.Angles(0, math.pi, 0) * CFrame.Angles(math.rad(-down), 0, 0)
	F.camera.CFrame = turned * CFrame.new(0, 0, 12)
	F.frame()
end
-- Where the middle of the screen meets the ground.
local function middle(): Vector3
	local at, way = F.camera.CFrame.Position, F.camera.CFrame.LookVector
	return at - way * (at.Y / way.Y)
end
local function isAt(p: Vector3, by: number?): boolean
	local g = session().lastCF.Position
	return math.abs(g.X - p.X) <= (by or 2.01) and math.abs(g.Z - p.Z) <= (by or 2.01)
end

local trough = F.put("trough", F.build("trough_wooden", F.SIZES.trough_wooden), 0, 4)
F.put("gnome", F.build("deco_gnome", F.SIZES.deco_gnome), 16, 4)
State.current.inventory = { deco_gnome = 2 }
F.lastInput = Enum.UserInputType.Gamepad1
F.mouseAt = roblox.Vector2.new(3, 3)
local button = roblox.Instance.new("TextButton")
GuiService.SelectedObject = button
BuildMode.enter()
stand(0, -20, 25)
check("starting lets go of the screen's buttons", GuiService.SelectedObject == nil)

---------------------------------------------------------------------------
-- Placing
---------------------------------------------------------------------------
GuiService.SelectedObject = button -- the slot, pressed with A
cursor.GamepadCursorEnabled = true
ui.callbacks.onPickItem("deco_gnome")
F.frame()
check("picking an item gives the sticks back", GuiService.SelectedObject == nil and not cursor.GamepadCursorEnabled)
check("walking stays on", GuiService.TouchControlsEnabled)
check("the item stands in the middle of the screen", isAt(middle()), session().lastCF.Position)
stand(12, -24, 30)
check("it comes along when the player walks", isAt(middle()), session().lastCF.Position)
stand(12, -24, 45)
check("and when they look around", isAt(middle()), session().lastCF.Position)
stand(0, -40, 1)
check("looking at the horizon it stands far ahead", isAt(Vector3.new(0, 0, 20)), session().lastCF.Position)
stand(0, -40, -20)
check("also when looking at the sky", isAt(Vector3.new(0, 0, 20)), session().lastCF.Position)
check("RB is for turning, not for the bar of tools", press(Enum.KeyCode.ButtonR1) and session().yaw == 270, session().yaw)
stand(-16, -24, 40)
F.sent = {}
press(Enum.KeyCode.ButtonR2)
check("RT places it", #F.sent == 1 and F.sent[1].name == "Place")
check("X stays with the prompts", not press(Enum.KeyCode.ButtonX) and prompts.Enabled)
F.lastInput = Enum.UserInputType.MouseMovement
cursor.GamepadCursorEnabled = true
F.frame()
check("the gamepad's cursor is no mouse", session().padMode)
F.lastInput = Enum.UserInputType.Gamepad1
cursor.GamepadCursorEnabled = false
GuiService.SelectedObject = button
press(Enum.KeyCode.ButtonB)
check("B first lets go of a button", GuiService.SelectedObject == nil and session().mode == "place")
press(Enum.KeyCode.ButtonB)
check("then of the item", session().mode == "select")

---------------------------------------------------------------------------
-- Something that stands there
---------------------------------------------------------------------------
local function lookAt(x: number, z: number)
	stand(x, z - 14, math.deg(math.atan2(4, 14)))
end
lookAt(0, 4)
press(Enum.KeyCode.ButtonR2)
check("RT picks what is in the middle", session().selected ~= nil and session().selected.uid == "trough")
check("without choosing a button, so walking goes on", GuiService.SelectedObject == nil)
check("prompts nearby are quiet meanwhile", not prompts.Enabled)
lookAt(16, 4)
press(Enum.KeyCode.ButtonR2)
check("on another thing it picks that", session().selected.uid == "gnome" and session().mode == "select")
lookAt(0, 4)
press(Enum.KeyCode.ButtonR2)
press(Enum.KeyCode.ButtonR2)
check("RT again takes it in the hand", session().mode == "move" and session().moving.uid == "trough")
check("and the prompts are back", prompts.Enabled)
stand(-20, -20, 35)
check("it follows", isAt(middle()), session().lastCF.Position)
local to = session().lastCF.Position
F.sent = {}
press(Enum.KeyCode.ButtonR2)
check("RT puts it down", #F.sent == 1 and (F.pivotOf(trough).Position - to).Magnitude < 0.01 and session().mode == "select" and session().selected == nil)
lookAt(to.X, to.Z)
press(Enum.KeyCode.ButtonR2)
F.sent = {}
press(Enum.KeyCode.ButtonY)
check("Y stores it", #F.sent == 1 and F.sent[1].name ~= "Move", F.sent[1] and F.sent[1].name)
check("LT is Snap with nothing chosen", press(Enum.KeyCode.ButtonL2))
press(Enum.KeyCode.ButtonL2)
while BuildMode.active and session().selected do
	press(Enum.KeyCode.ButtonB)
end
press(Enum.KeyCode.ButtonB)
check("B leaves build mode in the end", not BuildMode.active and prompts.Enabled)
check("no warnings", #F.problems == 0, table.concat(F.problems, "; "))
if failed > 0 then
	error(failed .. " failed")
end
