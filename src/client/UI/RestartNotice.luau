-- A restart of the server (server RestartService): the countdown at the top of the screen, and
-- the loading screen while the player is moved.
--   RestartNotice.start(player)
local LoadingScreen = require(game:GetService("ReplicatedStorage").Shared.LoadingScreen)
local Notifications = require(script.Parent.Notifications)

local RestartNotice = {}

local AT = "RestartsAt" -- of Workspace: the server's time of the move
local MOVING = "MovingOn" -- of the player, until they are gone or have to stay

function RestartNotice.start(player: Player)
	local counting = false
	local function count()
		if counting or not workspace:GetAttribute(AT) then
			return
		end
		counting = true
		local pinned: any = nil
		while true do
			local at = workspace:GetAttribute(AT)
			if not at then
				break
			end
			local left = math.max(0, math.ceil(at - workspace:GetServerTimeNow()))
			local text = string.format("This server restarts in %d seconds. Your farm is saved, and you come along to the new one.", left)
			if pinned then
				pinned.setText(text)
			else
				pinned = Notifications.pin(text, "info")
			end
			task.wait(0.25)
		end
		pinned.remove()
		counting = false
	end
	workspace:GetAttributeChangedSignal(AT):Connect(count)
	task.spawn(count)

	local release: (() -> ())? = nil
	local function cover()
		local moving = player:GetAttribute(MOVING) == true
		if moving and not release then
			release = LoadingScreen.hold("Moving you to a new server...", 0.45)
		elseif not moving and release then
			release()
			release = nil
		end
	end
	player:GetAttributeChangedSignal(MOVING):Connect(cover)
	cover()
end

return RestartNotice
