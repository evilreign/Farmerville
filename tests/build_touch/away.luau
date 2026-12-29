-- Build mode away from the player's own farm: they can look at what they have, but nothing is
-- placed. Played through the real BuildMode on the farm of farm.luau, with the farm itself not
-- there, as it is too far off to be streamed in.
--   lune run tests/build_touch/away.luau
local roblox = require("@lune/roblox")
local F = require("./farm")
local CFrame, Vector3, Enum = roblox.CFrame, roblox.Vector3, roblox.Enum
local ui, State = F.ui, F.State
F.stubs["src/client/Util"] = setmetatable({ round1 = tostring }, { __index = F.stubs["src/client/Util"] })
local root = roblox.Instance.new("Part")
root.Name = "HumanoidRootPart"
local character = roblox.Instance.new("Model")
root.Parent = character
local asked = 0
F.stubs["src/client/Context"].player = { Character = character, RequestStreamAroundAsync = function()
	asked += 1
end }
local BuildMode = F.load("src/client/Build/BuildMode")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local farm = State.plotModel
local function stand(x: number, y: number, down: number?)
	root.Position = Vector3.new(x, y + 3, 0)
	F.camera.CFrame = CFrame.new(x, y + 5, 0) * CFrame.Angles(0, math.pi, 0) * CFrame.Angles(math.rad(-(down or 25)), 0, 0) * CFrame.new(0, 0, 12)
	State.plotModel = if math.abs(x) > 400 then function() end else farm
	F.frame()
end
local function near(): number
	return (BuildMode.getSession().lastCF.Position - root.Position).Magnitude
end

State.current.inventory = { trough_wooden = 2, fence_t2 = 5, path_brick = 3 }
for _, way in { { "mouse", Enum.UserInputType.MouseMovement, false }, { "finger", Enum.UserInputType.Touch, true }, { "gamepad", Enum.UserInputType.Gamepad1, false } } do
	local name = way[1]
	F.lastInput = way[2]
	F.services.UserInputService.TouchEnabled, F.services.UserInputService.MouseEnabled = way[3], not way[3]
	F.mouseAt = F.camera.ViewportSize / 2
	F.sent, F.notices = {}, {}
	stand(5000, 40)
	BuildMode.enter()
	F.frame()
	local s = BuildMode.getSession()
	check(name .. ": build mode starts far from the farm", s ~= nil and s.away)
	for _, id in { "trough_wooden", "path_brick", "fence_t2" } do
		ui.callbacks.onPickItem(id)
		F.frame()
		check(name .. ": " .. id .. " shows close by", s.mode == "place" and s.ghost ~= nil and near() < 75, s.lastCF and near())
		check(name .. ": at the player's height", math.abs(s.lastCF.Position.Y - 40) < 0.1, s.lastCF.Position.Y)
		check(name .. ": and is not see-through or red", s.ghostHighlight.FillTransparency == 1)
		ui.callbacks.onConfirm()
		check(name .. ": it can't be placed", #F.sent == 0 and s.refusal.sign == "Only on your own farm")
	end
	ui.callbacks.onTurn(1)
	F.frame()
	check(name .. ": it turns", s.yaw ~= 0 and s.lastCF ~= nil)
	stand(5000, 40, -20)
	check(name .. ": looking up it stays close", near() < 75, near())
	stand(0, 0)
	check(name .. ": back home a fence is drawn again", not s.away and s.mode == "fence" and s.fence ~= nil and s.plotModel ~= nil)
	ui.callbacks.onPickItem("trough_wooden")
	stand(0, 0, 40)
	check(name .. ": and items can be placed", s.valid == true, s.refusal and s.refusal.sign)
	stand(255, 0)
	check(name .. ": not away yet at the edge", not s.away)
	stand(265, 0)
	stand(255, 0)
	check(name .. ": nor back yet", s.away and s.mode == "place" and s.refusal ~= nil and not s.valid)
	BuildMode.exit()
end
-- A thing on the farm that can still be seen from far off.
F.lastInput = Enum.UserInputType.Touch
stand(300, 0)
BuildMode.enter()
F.put("far", F.build("trough_wooden", F.SIZES.trough_wooden), 300, 20)
F.sent = {}
F.tap(F.screen(300, 1.5, 20))
check("nothing on the farm is picked up from far off", BuildMode.getSession().selected == nil and BuildMode.getSession().mode == "select")
stand(200, 0)
F.camera.CFrame = CFrame.new(300, 40, 20) * CFrame.Angles(math.rad(-90), 0, 0)
F.frame()
F.tap(F.screen(300, 1.5, 20))
check("near the farm it is", BuildMode.getSession().selected ~= nil)
stand(300, 0)
check("walking off lets go of it", BuildMode.getSession().selected == nil)
BuildMode.exit()
check("the far farm isn't loaded for it", asked == 0, asked)
check("no warnings", #F.problems == 0, F.problems[1])
if failed > 0 then
	error(failed .. " failed")
end
