-- Pops up the "What's new" board once for a player who comes back to a new update
-- (Shared/Config/Changelog.luau).
--   ChangelogGuide.start()   once, from App
-- It waits until they stand in the game with nothing else going on. New players don't get it:
-- their save begins with the newest version as seen (server PlayerData).
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Changelog = require(Shared.Config.Changelog)
local LoadingScreen = require(Shared.LoadingScreen)
local BuildMode = require(script.Parent.Build.BuildMode)
local MapMode = require(script.Parent.Build.MapMode)
local AnimalPlacer = require(script.Parent.Build.AnimalPlacer)
local Chase = require(script.Parent.Chase.Controller)
local CrateShow = require(script.Parent.CrateShow)
local RocketShow = require(script.Parent.RocketShow)
local State = require(script.Parent.State)
local Training = require(script.Parent.Training.Controller)
local TutorialGuide = require(script.Parent.Tutorial.Guide)
local ChangelogMenu = require(script.Parent.UI.ChangelogMenu)
local NamingScreen = require(script.Parent.UI.NamingScreen)
local Window = require(script.Parent.UI.Window)

local ChangelogGuide = {}

local QUIET = 1 -- seconds. Less than RebirthGuide's, so this one comes first

local function busy(): boolean
	return LoadingScreen.isShown()
		or TutorialGuide.isRunning()
		or Training.isActive()
		or Chase.isBusy()
		or BuildMode.active
		or MapMode.active
		or AnimalPlacer.active
		or CrateShow.watching()
		or RocketShow.riding()
		or NamingScreen.isOpen()
		or Window.isOpen()
end

function ChangelogGuide.start()
	task.spawn(function()
		while not State.received do
			task.wait(0.25)
		end
		local quiet = 0
		-- Opened with the button in the meantime, it is seen as well.
		while State.current.changelogSeen < Changelog.LATEST do
			if quiet >= QUIET then
				ChangelogMenu.open()
				return
			end
			local waited = task.wait(0.25)
			quiet = if busy() then 0 else quiet + waited
		end
	end)
end

return ChangelogGuide
