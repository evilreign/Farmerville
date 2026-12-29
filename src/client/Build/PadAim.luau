--!strict
-- Building with a gamepad or on a phone: what you hold stands where the middle of the screen
-- points, while the player walks and looks around as always.
--   PadAim.isOn(now?) -> boolean   is a gamepad being used? `now`: the answer while nothing says so
--   PadAim.letGo()                 no button of the screen is chosen any more, and Roblox's cursor
--                                  is away: either one keeps the sticks and the D-pad to itself
--   PadAim.ray(groundY, exclude?, at?, onGround?) -> Ray?   from the camera to that place, at most FAR away.
--                                  `at`: another point of the screen (viewport), nil: the middle.
--                                  `onGround`: look past everything that stands there
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local Placement = require(script.Parent.Placement)
local Context = require(script.Parent.Parent.Context)

local PadAim = {}

PadAim.FAR = 60 -- studs from the player: looking at the horizon, it stands there

local function cursor(): any
	return game:GetService("GamepadService")
end

function PadAim.isOn(now: boolean?): boolean
	local ok, kind = pcall(function()
		return UserInputService:GetLastInputType()
	end)
	local name = if ok then kind.Name else ""
	if string.find(name, "^Gamepad") then
		return true
	elseif string.find(name, "^Mouse") then
		-- The cursor that a gamepad moves may pass for a mouse.
		local moved, on = pcall(function()
			return cursor().GamepadCursorEnabled
		end)
		return moved and on == true
	elseif name == "Keyboard" or name == "Touch" then
		return false
	end
	return now == true
end

function PadAim.letGo()
	GuiService.SelectedObject = nil
	pcall(function()
		if cursor().GamepadCursorEnabled then
			cursor():DisableGamepadCursor()
		end
	end)
end

function PadAim.ray(groundY: number, exclude: { Instance }?, at: Vector2?, onGround: boolean?): Ray?
	local camera = workspace.CurrentCamera
	local ray = camera and Placement.screenRay(at or camera.ViewportSize / 2, true)
	if not camera or not ray then
		return nil
	end
	local eye = camera.CFrame.Position
	local player = Context.player
	local root = player and player.Character and player.Character:FindFirstChild("HumanoidRootPart")
	local from = if root and root:IsA("BasePart") then root.Position else eye
	local hit = if onGround then nil else Placement.raycast(ray, "surface", exclude)
	local point = if hit then hit.Position else Placement.rayPlane(ray, groundY)
	local flat = Vector3.new(1, 0, 1)
	local look = ray.Direction * flat
	if (point and ((point - from) * flat).Magnitude <= PadAim.FAR) or look.Magnitude < 0.01 then
		return ray
	end
	local far = from + look.Unit * PadAim.FAR
	return Ray.new(eye, (Vector3.new(far.X, groundY, far.Z) - eye).Unit)
end

return PadAim
