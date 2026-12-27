-- Asks before a player leaves a World 1 zone any other way than through its gate. That
-- ends their trip, so the ticket is wasted (server TicketService), and an animal on their
-- lasso gets loose (server LeadService). Every teleport the player asks for goes through
-- here: the portal, My Farm (H) and the Market (K). So does Reset Character (client/World1).
--   LeaveWarning.check(go)   calls go() at once with nothing to lose, or after "Leave anyway"
local AreYouSure = require(script.Parent.AreYouSure)
local Notifications = require(script.Parent.Notifications)
local Chase = require(script.Parent.Parent.Chase.Controller)
local Context = require(script.Parent.Parent.Context)

local LeaveWarning = {}

function LeaveWarning.check(go: () -> ())
	local player = Context.player
	local animal = player and player:GetAttribute("LeadingAnimal")
	-- 0 in the hub and nil outside World 1: no trip there, so no ticket in use.
	local zone = player and player:GetAttribute("World1Zone")
	local onTrip = type(zone) == "number" and zone > 0
	if not animal and not onTrip then
		go()
		return
	end
	if Chase.isBusy() then
		-- The catch is still on screen, and the server lets nobody leave before its end.
		Notifications.show("Finish the chase first!", "error")
		return
	end
	local win
	if animal then
		win = AreYouSure.ask({
			name = "LeaveWarning",
			subtitle = tostring(animal) .. " on your lasso",
			warning = string.format("If you teleport away now, your %s gets loose and you lose it.", tostring(animal)),
			detail = "To keep it, walk it back to the Meadow Gate first.",
			last = "Leaving ends your ticket too.",
			noText = "Stay",
			yesText = "Leave anyway",
			noIsGreen = true,
			yes = go,
		})
	else
		-- The way to a later zone took the tickets of the zones before it too.
		local many = (zone :: number) > 1
		win = AreYouSure.ask({
			name = "LeaveWarning",
			subtitle = string.format("You're in Zone %d", zone :: number),
			warning = if many then "If you leave now, your tickets are wasted." else "If you leave now, your ticket is wasted.",
			detail = "You haven't caught an animal yet. Stay, and you can still catch one.",
			last = if many then "You need new tickets to come back." else "You need a new ticket to come back.",
			noText = "Stay",
			yesText = "Leave anyway",
			noIsGreen = true,
			yes = go,
		})
		win.maid:give(player:GetAttributeChangedSignal("World1Zone"):Connect(win.close))
	end
	-- Claimed, caught or gone while the question was open: it is no longer the right one.
	win.maid:give(player:GetAttributeChangedSignal("LeadingAnimal"):Connect(win.close))
end

return LeaveWarning
