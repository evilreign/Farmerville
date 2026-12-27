-- For a text box that takes the keyboard by itself: a key that is already down, such
-- as W while walking, repeats and would type into it.
--   HeldKeys.released(ready) -> cancel
--       Calls ready() once every key that is down now has been let go, at once when
--       there is none. A key pressed later doesn't matter.
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local HeldKeys = {}

-- Letters, digits, signs, Enter, Backspace, the keypad and the arrows. Past these come
-- Shift, Ctrl, Caps Lock and the like, which type nothing.
local LAST_TYPING_KEY = Enum.KeyCode.PageDown.Value

local function down(): { [Enum.KeyCode]: boolean }
	local keys = {}
	for _, input in UserInputService:GetKeysPressed() do
		if input.KeyCode ~= Enum.KeyCode.Unknown and input.KeyCode.Value <= LAST_TYPING_KEY then
			keys[input.KeyCode] = true
		end
	end
	return keys
end

function HeldKeys.released(ready: () -> ()): () -> ()
	local held = down()
	if next(held) == nil then
		ready()
		return function() end
	end
	local connections: { RBXScriptConnection } = {}
	local function cancel()
		for _, connection in connections do
			connection:Disconnect()
		end
		table.clear(connections)
	end
	table.insert(connections, UserInputService.InputEnded:Connect(function(input)
		held[input.KeyCode] = nil
	end))
	-- Another program took the keyboard: letting go is never heard here.
	table.insert(connections, UserInputService.WindowFocusReleased:Connect(function()
		table.clear(held)
	end))
	table.insert(connections, RunService.Heartbeat:Connect(function()
		local now = down()
		for key in held do
			if not now[key] then
				held[key] = nil
			end
		end
		if next(held) == nil then
			cancel()
			ready()
		end
	end))
	return cancel
end

return HeldKeys
