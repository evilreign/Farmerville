-- Tells the player when it is time to rebirth, once both stats reach the level it needs.
--   RebirthGuide.start(player)   once, from App, after the HUD
--   RebirthGuide.go()            ends a training round if there is one and opens the rebirth menu
--
-- In a race or a bull ride a small sign stands by the Rebirth button (RebirthSign) for as long as
-- no XP counts there: time to rebirth, or this stat is maxed out and the other one is not. It
-- neither stops the round nor takes its buttons, and it is back in every round, also after
-- "Later". Training/LevelBar says the same in the middle of the screen. The full screen
-- (RebirthReady) comes after the round, or right away outside training: once each time a rebirth
-- becomes possible, and once when a player who can already rebirth joins. The Rebirth button
-- has a mark until they have done it.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Levels = require(Shared.Config.Levels)
local Hud = require(script.Parent.UI.Hud)
local Notifications = require(script.Parent.UI.Notifications)
local RebirthMenu = require(script.Parent.UI.RebirthMenu)
local RebirthReady = require(script.Parent.UI.RebirthReady)
local RebirthSign = require(script.Parent.UI.RebirthSign)
local NamingScreen = require(script.Parent.UI.NamingScreen)
local Window = require(script.Parent.UI.Window)
local BuildMode = require(script.Parent.Build.BuildMode)
local MapMode = require(script.Parent.Build.MapMode)
local State = require(script.Parent.State)
local Chase = require(script.Parent.Chase.Controller)
local Training = require(script.Parent.Training.Controller)

local RebirthGuide = {}

local CELEBRATION = 3 -- seconds of quiet before the full screen, so the level-up plays out

local told = false -- the player went to the menu themselves: no full screen any more
local going = false

local function busy(player: Player): boolean
	return player:GetAttribute("InMinigame") == true
		or Training.isActive()
		or Chase.isBusy()
		or BuildMode.active
		or MapMode.active
		or NamingScreen.isOpen()
		or Window.isOpen()
end

function RebirthGuide.go()
	if going then
		return
	end
	going = true
	told = true
	if Training.isPlaying() then
		Notifications.show("Leaving to rebirth...", "info")
	end
	Training.leave()
	going = false
	RebirthMenu.open()
end

-- The sign's button when the other stat has to come up first.
local function trainOther(other: Levels.Stat)
	if going then
		return
	end
	going = true
	Training.leave()
	going = false
	Notifications.show(Levels.trainFirst(other, State.current.levels[other].limit), "info")
end

-- What the sign should say now: "rebirth", the stat to train instead, or nothing.
local function advice(): string?
	local kind = Training.training()
	if not kind then
		return nil
	elseif State.current.rebirth.ready then
		return "rebirth"
	end
	local entry = State.current.levels[kind]
	return if entry.level >= entry.limit then Levels.OTHER[kind] else nil
end

local sign: RebirthSign.Sign? = nil
local says: string? = nil
local function updateSign()
	local now = advice()
	if now == says then
		return
	end
	says = now
	if sign then
		sign.hide()
		sign = nil
	end
	if now == "rebirth" then
		sign = RebirthSign.show(RebirthGuide.go)
	elseif now then
		local other = now :: Levels.Stat
		sign = RebirthSign.show(function()
			trainOther(other)
		end, other)
	end
end

function RebirthGuide.start(player: Player)
	local ready, waiting = false, false
	local function refresh()
		updateSign()
		local now = State.current.rebirth.ready
		if now == ready then
			return
		end
		ready = now
		Hud.setRebirthAlert(ready)
		if not ready then
			return
		end
		told = false
		if waiting then
			return
		end
		waiting = true
		task.spawn(function()
			local quiet = 0
			while ready and not told and quiet < CELEBRATION do
				local waited = task.wait(0.25)
				quiet = if busy(player) then 0 else quiet + waited
			end
			waiting = false
			if ready and not told then
				RebirthReady.open()
			end
		end)
	end
	State.Changed:Connect(refresh)
	refresh()
	task.spawn(function()
		while true do
			task.wait(0.25) -- rounds begin and end without a change of State
			updateSign()
		end
	end)
end

return RebirthGuide
