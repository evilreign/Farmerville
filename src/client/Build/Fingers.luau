--!strict
-- Taps, and carrying something with a finger, for build mode and for placing animals.
--   local stop = Fingers.watch(actionName, {
--       grab(at, onStick) -> any?   a finger came down: what does it take hold of? nil leaves
--                                it to the camera and the thumbstick. onStick: in the
--                                thumbstick's part of the screen
--       carry(held, from, at)    it moves on, every time from the first few pixels on
--       release(held)            it let go of what it carried, or another finger came down
--       tap(at, held?)           a finger came and went without moving
--   })
--   Fingers.onBox(ray, cf, size) -> boolean    does it touch what stands at cf (its base)?
--   Fingers.onHeld(at, onStick, cf, size) -> boolean   does a finger there mean what is in the
--                                hand? Most of the screen is for walking and looking around: a
--                                big thing, or one behind the thumbstick, is held by its middle
-- Positions are GUI points, without the top bar. What is held is taken before the camera
-- and the thumbstick hear of it, or the view would turn or the player walk along. A second
-- finger lets go of it and turns the view.
local ContextActionService = game:GetService("ContextActionService")
local UserInputService = game:GetService("UserInputService")

local TouchTap = require(script.Parent.Parent.TouchTap)

local Fingers = {}

local SLOP = 10 -- pixels a finger may move in a tap; further is a drag
local BIG = 14 -- studs
local MIDDLE = 45 -- pixels around the middle of a thing
local PAD = 0.5 -- studs around a thing that still count as on it

function Fingers.onBox(ray: Ray, cf: CFrame, size: Vector3): boolean
	local middle = cf * CFrame.new(0, size.Y / 2, 0)
	local from, way = middle:PointToObjectSpace(ray.Origin), middle:VectorToObjectSpace(ray.Direction)
	local near, far = 0, math.huge
	for _, axis in { "X", "Y", "Z" } do
		local half = (size :: any)[axis] / 2 + PAD
		local o, d = (from :: any)[axis], (way :: any)[axis]
		if math.abs(d) < 1e-6 then
			if math.abs(o) > half then
				return false
			end
		else
			local a, b = (-half - o) / d, (half - o) / d
			near, far = math.max(near, math.min(a, b)), math.min(far, math.max(a, b))
		end
	end
	return near <= far
end

function Fingers.onHeld(at: Vector2, onStick: boolean, cf: CFrame, size: Vector3): boolean
	local camera = workspace.CurrentCamera
	if not camera then
		return false
	end
	local middle = camera:WorldToScreenPoint(cf.Position + Vector3.new(0, size.Y / 2, 0))
	if middle.Z > 0 and (Vector2.new(middle.X, middle.Y) - at).Magnitude <= MIDDLE then
		return true
	end
	return not onStick and math.max(size.X, size.Z) <= BIG and Fingers.onBox(camera:ScreenPointToRay(at.X, at.Y), cf, size)
end

export type Hooks = {
	grab: (Vector2, boolean) -> any?,
	carry: (any, Vector2, Vector2) -> (),
	release: (any) -> (),
	tap: (Vector2, any?) -> (),
}
type Finger = { from: Vector2, began: number, moved: number, held: any?, onStick: boolean, carried: boolean, done: boolean }

function Fingers.watch(name: string, hooks: Hooks): () -> ()
	local fingers: { [InputObject]: Finger } = {}
	local holding: Finger? = nil

	local function letGo(finger: Finger)
		if not finger.done then
			finger.done = true
			hooks.release(finger.held)
		end
	end

	ContextActionService:BindActionAtPriority(name, function(_, state: Enum.UserInputState, input: InputObject)
		local at = Vector2.new(input.Position.X, input.Position.Y)
		local finger: Finger? = fingers[input]
		if state == Enum.UserInputState.Begin then
			local onStick, covered = TouchTap.under(at)
			if covered then
				return Enum.ContextActionResult.Pass
			end
			local held = nil
			if holding then
				letGo(holding)
			else
				held = hooks.grab(at, onStick)
			end
			finger = { from = at, began = os.clock(), moved = 0, held = held, onStick = onStick, carried = false, done = holding ~= nil }
			fingers[input] = finger
			if held == nil then
				return Enum.ContextActionResult.Pass
			end
			holding = finger
		elseif not finger or finger.held == nil then
			return Enum.ContextActionResult.Pass
		elseif state == Enum.UserInputState.Change and not finger.done then
			finger.carried = finger.carried or (at - finger.from).Magnitude > SLOP
			if finger.carried then
				hooks.carry(finger.held, finger.from, at)
			end
		end
		return Enum.ContextActionResult.Sink
	end, false, Enum.ContextActionPriority.High.Value + 1, Enum.UserInputType.Touch)

	-- These hear of every finger, also of one that the camera or the thumbstick took.
	local moved = UserInputService.TouchMoved:Connect(function(input)
		local finger = fingers[input]
		if finger then
			finger.moved = math.max(finger.moved, (Vector2.new(input.Position.X, input.Position.Y) - finger.from).Magnitude)
		end
	end)
	local ended = UserInputService.TouchEnded:Connect(function(input)
		local finger = fingers[input]
		if not finger then
			return
		end
		fingers[input] = nil
		if holding == finger then
			holding = nil
		end
		if finger.carried then
			letGo(finger)
		elseif finger.done or input.UserInputState == Enum.UserInputState.Cancel then
			return
		elseif finger.held ~= nil or TouchTap.isTap(os.clock() - finger.began, finger.moved, finger.onStick) then
			hooks.tap(finger.from, finger.held)
		end
	end)
	return function()
		ContextActionService:UnbindAction(name)
		moved:Disconnect()
		ended:Disconnect()
	end
end

return Fingers
