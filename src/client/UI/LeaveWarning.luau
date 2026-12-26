-- Asks before a player teleports away from the animal on their lasso, which gets
-- loose when they do (server LeadService). Every teleport the player asks for goes
-- through here: the portal, My Farm (H) and the Market (K).
--   LeaveWarning.check(go)   calls go() at once with no animal, or after "Leave anyway"
local AreYouSure = require(script.Parent.AreYouSure)
local Notifications = require(script.Parent.Notifications)
local Chase = require(script.Parent.Parent.Chase.Controller)
local Context = require(script.Parent.Parent.Context)

local LeaveWarning = {}

function LeaveWarning.check(go: () -> ())
	local player = Context.player
	local animal = player and player:GetAttribute("LeadingAnimal")
	if not animal then
		go()
		return
	end
	if Chase.isBusy() then
		-- The catch is still on screen, and the server lets nobody leave before its end.
		Notifications.show("Finish the chase first!", "error")
		return
	end
	local win = AreYouSure.ask({
		name = "LeaveWarning",
		subtitle = tostring(animal) .. " on your lasso",
		warning = string.format("If you teleport away now, your %s gets loose and you lose it.", tostring(animal)),
		detail = "To keep it, walk it back to the Meadow Gate first.",
		last = "Leaving ends your ticket too.",
		noText = "Stay",
		yesText = "Leave anyway",
		yes = go,
	})
	-- Claimed or gone while the question was open: nothing left to ask.
	win.maid:give(player:GetAttributeChangedSignal("LeadingAnimal"):Connect(win.close))
end

return LeaveWarning
