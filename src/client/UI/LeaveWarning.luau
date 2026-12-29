-- Asks before a player leaves a zone any other way than through its gate. That
-- ends their trip, so the ticket is wasted (server TicketService). An animal on their
-- lasso goes home to their farm (server LeadService). Every teleport the player asks for goes through
-- here: the portal, My Farm (H) and the Market (K). So does Reset Character (client/World1).
--   LeaveWarning.check(go)   calls go() at once with nothing to lose, or after "Leave anyway"
local Shared = game:GetService("ReplicatedStorage").Shared
local AreYouSure = require(script.Parent.AreYouSure)
local Notifications = require(script.Parent.Notifications)
local Chase = require(script.Parent.Parent.Chase.Controller)
local Context = require(script.Parent.Parent.Context)

local OpenZones = require(Shared.OpenZones)
local Valleys = require(Shared.Valleys)

local LeaveWarning = {}

function LeaveWarning.check(go: () -> ())
	local player = Context.player
	local animal = player and player:GetAttribute("LeadingAnimal")
	-- 0 in a hub and nil outside Worlds 1 and 2: no trip there, so no ticket in use. Nor is
	-- there in a world without tickets, or on a visit through the old mine (NoCatch).
	local valley = player and Valleys.of(player)
	local ticketed = valley ~= nil and Valleys.hasTickets(valley)
	local zone = player and player:GetAttribute("World1Zone")
	local onTrip = ticketed and type(zone) == "number" and zone > 0 and not (player :: Player):GetAttribute("NoCatch")
	if not animal and not onTrip then
		go()
		return
	end
	if Chase.isBusy() then
		-- The catch is still on screen, and the server lets nobody leave before its end.
		Notifications.show("Finish the chase first!", "error")
		return
	end
	-- The way to a later zone took the tickets of the zones before it too.
	local many = onTrip and (zone :: number) - (valley :: Valleys.Valley).before > 1
	local win
	if animal then
		win = AreYouSure.ask({
			name = "LeaveWarning",
			subtitle = tostring(animal) .. " on your lasso",
			warning = string.format("Your %s is yours! It goes home to your farm.", tostring(animal)),
			detail = string.format("Leaving ends your trip, the same as walking out through the %s.", if valley then valley.gate else "gate"),
			last = if not ticketed then "" elseif many then "Your tickets are used up." else "Your ticket is used up.",
			noText = "Stay",
			yesText = "Leave anyway",
			noIsGreen = true,
			yesIsRed = true,
			yes = go,
		})
	else
		win = AreYouSure.ask({
			name = "LeaveWarning",
			subtitle = "You're in " .. OpenZones.label(zone :: number),
			warning = if many then "If you leave now, your tickets are wasted." else "If you leave now, your ticket is wasted.",
			detail = "You haven't caught an animal yet. Stay, and you can still catch one.",
			last = if many then "You need new tickets to come back." else "You need a new ticket to come back.",
			noText = "Stay",
			yesText = "Leave anyway",
			noIsGreen = true,
			yesIsRed = true,
			yes = go,
		})
		win.maid:give(player:GetAttributeChangedSignal("World1Zone"):Connect(win.close))
	end
	-- Claimed, caught or gone while the question was open: it is no longer the right one.
	win.maid:give(player:GetAttributeChangedSignal("LeadingAnimal"):Connect(win.close))
end

return LeaveWarning
