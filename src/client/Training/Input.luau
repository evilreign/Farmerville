--!strict
-- Buttons for the minigames on keyboard, gamepad, mouse and touch. While they
-- are bound nothing else hears those keys.

local ContextActionService = game:GetService("ContextActionService")
local UserInputService = game:GetService("UserInputService")

local TouchTap = require(script.Parent.Parent.TouchTap)

local Input = {}

local PRIORITY = 3000
local SWIPE = 18 -- pixels a finger moves before it is a swipe
local SWIPE_AGAIN = 44 -- and to turn into another one without letting go

export type Binding = { name: string, keys: { Enum.KeyCode | Enum.UserInputType }, on: (down: boolean) -> () }

-- Binds everything and returns the function that lets go again.
function Input.bind(bindings: { Binding }): () -> ()
	for _, b in bindings do
		ContextActionService:BindActionAtPriority("FV_Train_" .. b.name, function(_, state: Enum.UserInputState)
			if state == Enum.UserInputState.Begin then
				b.on(true)
			elseif state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel then
				b.on(false)
			end
			return Enum.ContextActionResult.Sink
		end, false, PRIORITY, table.unpack(b.keys))
	end
	return function()
		for _, b in bindings do
			ContextActionService:UnbindAction("FV_Train_" .. b.name)
		end
	end
end

type Swipe = { from: Vector2, last: string? }
local swipes: { [InputObject]: Swipe } = {} -- the fingers that came down beside every button

-- Calls on("left" | "right" | "up" | "down") as soon as a finger has clearly moved that way, once
-- for each swipe. A finger that stays down can go on in another direction. One that came down on
-- a button only presses it. Returns the function that stops it.
function Input.swipe(on: (way: string) -> ()): () -> ()
	local function follow(input: InputObject)
		local swipe = swipes[input]
		if not swipe then
			return
		end
		local at = Vector2.new(input.Position.X, input.Position.Y)
		local by = at - swipe.from
		local across = math.abs(by.X) > math.abs(by.Y)
		local way = if across then (if by.X > 0 then "right" else "left") else (if by.Y > 0 then "down" else "up")
		local far = math.max(math.abs(by.X), math.abs(by.Y))
		if way == swipe.last then
			swipe.from = at -- the same swipe, still going
		elseif far >= (if swipe.last then SWIPE_AGAIN else SWIPE) then
			swipe.from, swipe.last = at, way
			on(way)
		end
	end
	local connections = {
		UserInputService.TouchStarted:Connect(function(input, processed)
			swipes[input] = nil
			local at = Vector2.new(input.Position.X, input.Position.Y)
			local onStick, covered = TouchTap.under(at)
			-- Roblox's thumbstick may claim the touch; anything else that does is a button or a menu.
			if not covered and (onStick or not processed) then
				swipes[input] = { from = at, last = nil }
			end
		end),
		UserInputService.TouchMoved:Connect(follow),
		UserInputService.TouchEnded:Connect(function(input)
			if input.UserInputState ~= Enum.UserInputState.Cancel then
				follow(input) -- a flick can be over before it was seen to move
			end
			swipes[input] = nil
		end),
	}
	return function()
		for _, connection in connections do
			connection:Disconnect()
		end
		table.clear(swipes)
	end
end

-- Makes an on-screen button press and release like a key.
function Input.hold(button: GuiButton, on: (down: boolean) -> ())
	local down: InputObject? = nil
	button.InputBegan:Connect(function(input)
		if swipes[input] then
			return -- a swipe that passes over the button
		end
		if input.UserInputType == Enum.UserInputType.Touch or input.UserInputType == Enum.UserInputType.MouseButton1 then
			down = input
			on(true)
		end
	end)
	button.InputEnded:Connect(function(input)
		if input == down then
			down = nil
			on(false)
		end
	end)
end

return Input
