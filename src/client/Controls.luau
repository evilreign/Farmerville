--!strict
-- Roblox's own walking controls, in both shapes they come in:
--   the old PlayerModule in PlayerScripts, with GetControls()
--   the new one in StarterPlayer, which only has ControlModule.Enabled, and an InputAction
--   that knows which way the player wants to go
--   Controls.get() -> Controls?   nil: they aren't there (yet)
--     :Enable() / :Disable()      walking and jumping on or off
--     :GetMoveVector()            camera-local: X right, -Z ahead. Zero while they are off

local Players = game:GetService("Players")
local StarterPlayer = game:GetService("StarterPlayer")

export type Controls = {
	Enable: (any) -> (),
	Disable: (any) -> (),
	GetMoveVector: (any) -> Vector3,
}

local Controls = {}

local found: Controls? = nil

-- The new controls' (right, ahead) as the old ones counted it.
function Controls.fromAction(state: any): Vector3
	return if typeof(state) == "Vector2" then Vector3.new(state.X, 0, -state.Y) else Vector3.zero
end

local function old(): Controls?
	local player = Players.LocalPlayer
	local scripts = player and player:FindFirstChildOfClass("PlayerScripts")
	local module = scripts and scripts:FindFirstChild("PlayerModule")
	return if module and module:IsA("ModuleScript") then (require :: any)(module):GetControls() else nil
end

local function new(): Controls?
	local module = StarterPlayer:FindFirstChild("PlayerModule")
	if not module or not module:IsA("ModuleScript") then
		return nil
	end
	local control = (require :: any)(module).ControlModule
	if type(control) ~= "table" then
		return nil
	end
	local action: any = nil
	return {
		Enable = function()
			control.Enabled = true
		end,
		Disable = function()
			control.Enabled = false
		end,
		GetMoveVector = function()
			if not control.Enabled then
				return Vector3.zero
			end
			if not action or not action.Parent then
				local contexts = module:FindFirstChild("InputContexts")
				local character = contexts and contexts:FindFirstChild("CharacterContext")
				action = character and character:FindFirstChild("MoveAction")
			end
			return if action then Controls.fromAction(action:GetState()) else Vector3.zero
		end,
	}
end

function Controls.get(): Controls?
	if not found then
		for _, look in { old, new } do
			local ok, c = pcall(look)
			if ok and c then
				found = c
				break
			end
		end
	end
	return found
end

return Controls
