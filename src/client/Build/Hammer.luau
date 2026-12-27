--!strict
-- The building hammer and build mode go together: taking it out (key 1) starts build
-- mode, putting it away or taking something else in hand ends it. Build mode started
-- another way, such as with B or by clicking a fence, takes the hammer out too.
--   Hammer.start(player, mayBuild)   mayBuild() is false while something else is going on
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local BuildMode = require(script.Parent.BuildMode)
local Notifications = require(script.Parent.Parent.UI.Notifications)
local Window = require(script.Parent.Parent.UI.Window)
local Model = require(ReplicatedStorage:WaitForChild("Shared").Models.Hammer)

local Hammer = {}

local function hammerIn(place: Instance?): Tool?
	for _, child in if place then place:GetChildren() else {} do
		if Model.isHammer(child) then
			return child :: Tool
		end
	end
	return nil
end

function Hammer.start(player: Player, mayBuild: () -> boolean)
	local function humanoid(): Humanoid?
		local character = player.Character
		return character and character:FindFirstChildOfClass("Humanoid")
	end

	local function putAway()
		local h = humanoid()
		if h and hammerIn(player.Character) then
			h:UnequipTools()
		end
	end

	local function takeOut()
		local h, tool = humanoid(), hammerIn(player:FindFirstChildOfClass("Backpack"))
		if h and tool and h.Health > 0 then
			h:EquipTool(tool)
		end
	end

	local function onHeld()
		if BuildMode.active or not hammerIn(player.Character) then
			return
		end
		if mayBuild() then
			if BuildMode.isHome() then
				Window.close()
				BuildMode.enter()
			else
				Notifications.show("The hammer is for building on your own farm. Press My Farm to go home.", "info")
			end
		end
		if not BuildMode.active then
			putAway()
		end
	end

	local function watch(character: Model)
		character.ChildAdded:Connect(function(child)
			if Model.isHammer(child) then
				task.defer(onHeld) -- a tool can't be put away while it is being taken out
			end
		end)
		character.ChildRemoved:Connect(function(child)
			if Model.isHammer(child) then
				BuildMode.exit()
			end
		end)
	end
	player.CharacterAdded:Connect(watch)
	player.CharacterRemoving:Connect(function()
		BuildMode.exit()
	end)
	if player.Character then
		watch(player.Character)
	end

	BuildMode.Changed:Connect(function(active)
		if active then
			if not hammerIn(player.Character) then
				takeOut()
			end
		else
			putAway()
		end
	end)
end

return Hammer
