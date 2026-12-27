-- Runs before anything else on a joining player's computer or phone (ReplicatedFirst):
-- puts our loading screen up in place of Roblox's own. Client/Loading takes it down
-- once the player stands on their farm and what is round them has loaded.
local GuiService = game:GetService("GuiService")
local ReplicatedFirst = game:GetService("ReplicatedFirst")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local LONGEST = 45 -- seconds; it comes down by itself if the game's own scripts never get to it

-- Roblox's "Gameplay Paused" screen, which lies over everything. Client/Loading has its own.
pcall(function()
	GuiService:SetGameplayPausedNotificationEnabled(false)
end)

local LoadingScreen = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("LoadingScreen")) :: any
local release = LoadingScreen.hold("Welcome to Farmerville!", 0)
LoadingScreen.joining = release
ReplicatedFirst:RemoveDefaultLoadingScreen()
task.delay(LONGEST, release)
