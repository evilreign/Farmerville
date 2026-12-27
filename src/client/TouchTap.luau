--!strict
-- Taps on the world on a touch screen.
--   TouchTap.connect(ready, tapped)
--       ready() is asked when the finger lands: false ignores that touch.
--       tapped(point, onStick) gets a viewport point, and whether it was in the
--       corner of the screen that belongs to the thumbstick.
--
-- Roblox's own TouchTapInWorld says nothing usable about a tap in the
-- thumbstick's area, which covers much of the left of the screen while nothing
-- is drawn there. Here such a tap counts, if it is quicker and steadier than a
-- nudge of the stick. A finger that moves (camera, walking) is never a tap, and
-- each finger is followed by itself, so you can tap while you walk.
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local UserInputService = game:GetService("UserInputService")

local TouchTap = {}

local MAX_TIME, MAX_MOVE = 0.45, 14
local STICK_TIME, STICK_MOVE = 0.25, 8
local STICKS = { DynamicThumbstickFrame = true, ThumbstickFrame = true }

type Touch = { start: Vector2, began: number, moved: number, onStick: boolean }

function TouchTap.isTap(seconds: number, moved: number, onStick: boolean): boolean
	if onStick then
		return seconds <= STICK_TIME and moved <= STICK_MOVE
	end
	return seconds <= MAX_TIME and moved <= MAX_MOVE
end

local function shown(object: GuiObject): boolean
	local current: Instance? = object
	while current do
		if current:IsA("GuiObject") and not current.Visible then
			return false
		elseif current:IsA("LayerCollector") then
			return current.Enabled
		end
		current = current.Parent
	end
	return false
end

-- Whether a screen point is in the thumbstick's area, and whether a button or
-- panel lies over it there.
function TouchTap.under(position: Vector2): (boolean, boolean)
	local gui = Players.LocalPlayer:FindFirstChildOfClass("PlayerGui")
	local onStick, covered = false, false
	if gui then
		for _, object in gui:GetGuiObjectsAtPosition(position.X, position.Y) do
			if not shown(object) then
				continue
			end
			if STICKS[object.Name] then
				onStick = true
			elseif object:IsA("GuiButton") then
				covered = true
			elseif not object:FindFirstAncestor("TouchGui") and (object.Active or object.BackgroundTransparency < 1) then
				covered = true
			end
		end
	end
	return onStick, covered
end

function TouchTap.connect(ready: () -> boolean, tapped: (point: Vector2, onStick: boolean) -> ())
	local touches: { [InputObject]: Touch } = {}
	local promptAt = -math.huge

	local function prompted()
		promptAt = os.clock()
	end
	ProximityPromptService.PromptButtonHoldBegan:Connect(prompted)
	ProximityPromptService.PromptTriggered:Connect(prompted)

	local function at(input: InputObject): Vector2
		return Vector2.new(input.Position.X, input.Position.Y)
	end
	local function follow(input: InputObject): Touch?
		local touch = touches[input]
		if touch then
			touch.moved = math.max(touch.moved, (at(input) - touch.start).Magnitude)
		end
		return touch
	end

	UserInputService.TouchStarted:Connect(function(input, processed)
		touches[input] = nil
		if not ready() then
			return
		end
		local start = at(input)
		local onStick, covered = TouchTap.under(start)
		-- The thumbstick may claim the touch; anything else that does is UI.
		if processed and (covered or not onStick) then
			return
		end
		touches[input] = { start = start, began = os.clock(), moved = 0, onStick = onStick }
	end)
	UserInputService.TouchMoved:Connect(function(input)
		follow(input)
	end)
	UserInputService.TouchEnded:Connect(function(input)
		local touch = follow(input)
		touches[input] = nil
		if not touch or input.UserInputState == Enum.UserInputState.Cancel then
			return
		end
		-- A tap on a prompt (petting, collecting) is not for what is behind it.
		if promptAt >= touch.began - 0.05 then
			return
		end
		if TouchTap.isTap(os.clock() - touch.began, touch.moved, touch.onStick) then
			local inset = GuiService:GetGuiInset()
			tapped(touch.start + inset, touch.onStick)
		end
	end)
end

return TouchTap
