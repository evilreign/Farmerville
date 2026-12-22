--!strict
-- Buttons for the minigames on keyboard, gamepad, mouse and touch. While they
-- are bound nothing else hears those keys.

local ContextActionService = game:GetService("ContextActionService")

local Input = {}

local PRIORITY = 3000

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

-- Makes an on-screen button press and release like a key.
function Input.hold(button: GuiButton, on: (down: boolean) -> ())
	local down: InputObject? = nil
	button.InputBegan:Connect(function(input)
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
