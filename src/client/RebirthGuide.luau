-- Tells the player when it is time to rebirth, once both stats reach the level it needs.
--   RebirthGuide.start(player)   once, from App, after the HUD
--   RebirthGuide.go()            ends a training round if there is one and opens the rebirth menu
--
-- In a race or a bull ride a small sign pops up at once (RebirthSign), which neither stops
-- the round nor takes its buttons. It stays until you leave, so on Auto too. The full screen
-- (RebirthReady) comes after that, or right away outside training: once each time a rebirth
-- becomes possible, and once when a player who can already rebirth joins. The Rebirth button
-- has a mark until they have done it.
local Hud = require(script.Parent.UI.Hud)
local Notifications = require(script.Parent.UI.Notifications)
local RebirthMenu = require(script.Parent.UI.RebirthMenu)
local RebirthReady = require(script.Parent.UI.RebirthReady)
local RebirthSign = require(script.Parent.UI.RebirthSign)
local NamingScreen = require(script.Parent.UI.NamingScreen)
local Window = require(script.Parent.UI.Window)
local BuildMode = require(script.Parent.Build.BuildMode)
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

function RebirthGuide.start(player: Player)
	local ready, waiting = false, false
	local function refresh()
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
			local sign: RebirthSign.Sign? = nil
			while ready and not told and quiet < CELEBRATION do
				if Training.isPlaying() and not sign then
					sign = RebirthSign.show(RebirthGuide.go)
				elseif sign and not Training.isPlaying() then
					sign.hide()
					sign = nil
				end
				local waited = task.wait(0.25)
				quiet = if busy(player) then 0 else quiet + waited
			end
			if sign then
				sign.hide()
			end
			waiting = false
			if ready and not told then
				RebirthReady.open()
			end
		end)
	end
	State.Changed:Connect(refresh)
	refresh()
end

return RebirthGuide
