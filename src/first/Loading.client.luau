-- Runs before anything else on a joining player's computer or phone (ReplicatedFirst):
-- puts our loading screen up in place of Roblox's own. Client/Loading takes it down
-- once the player stands on their farm and what is round them has loaded.
local GuiService = game:GetService("GuiService")
local ReplicatedFirst = game:GetService("ReplicatedFirst")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TeleportService = game:GetService("TeleportService")

local LONGEST = 45 -- seconds; it comes down by itself if the game's own scripts never get to it

-- Roblox's "Gameplay Paused" screen, which lies over everything. Client/Loading has its own.
pcall(function()
	GuiService:SetGameplayPausedNotificationEnabled(false)
end)

local Shared = ReplicatedStorage:WaitForChild("Shared")
local LoadingScreen = require(Shared:WaitForChild("LoadingScreen")) :: any
local Config = Shared:WaitForChild("Config")
-- A world in a place of its own comes with the look of the portal to it.
local here = (require(Config:WaitForChild("Places")) :: any).here()
local world = if here then (require(Config:WaitForChild("Worlds")) :: any).get(here) else nil
local release = LoadingScreen.hold(if world then "Traveling to " .. world.name .. "..." else "Welcome to Farmerville!", 0, here)
-- The picture that came along from the other place has done its work.
local brought = TeleportService:GetArrivingTeleportGui()
if brought then
	brought:Destroy()
end
LoadingScreen.joining = release
ReplicatedFirst:RemoveDefaultLoadingScreen()
task.delay(LONGEST, release)
