-- TicketService: zone tickets. Buying them from the ticket seller, and taking
-- one when a player walks into a zone.
--
--   TicketService.trySpend(player, worldId, zoneId) -> (ok, message?)
--       Checks for and removes one ticket without yielding, so two crossings
--       can never use the same ticket. message is ready to show the player.
--   TicketService.count(player, worldId, zoneId) -> number
--   TicketService.refund(player, worldId, zoneId)   entry failed after a spend
--   TicketService.load(player)   sets the attributes once the data is loaded
--
-- The Player attributes TicketsZone1, TicketsZone2 and TicketsZone3 mirror the
-- World 1 tickets, so the client can open a zone barrier without asking.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Worlds = require(ReplicatedStorage.Shared.Config.Worlds)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local TravelService = require(script.Parent.TravelService)

local TicketService = {}

local ATTRIBUTE_WORLD = 1

local function syncAttributes(player: any, tickets: { [string]: number })
	if typeof(player) ~= "Instance" then
		return
	end
	for _, zone in (Worlds.get(ATTRIBUTE_WORLD) :: Worlds.World).zones do
		player:SetAttribute("TicketsZone" .. zone.id, tickets[Worlds.ticketKey(ATTRIBUTE_WORLD, zone.id)] or 0)
	end
end

local function change(player: any, data: any, key: string, by: number)
	local count = (data.tickets[key] or 0) + by
	data.tickets[key] = if count > 0 then count else nil
	syncAttributes(player, data.tickets)
end

function TicketService.load(player: any)
	local data = PlayerData.get(player)
	if data then
		syncAttributes(player, data.tickets)
	end
end

function TicketService.count(player: any, worldId: number, zoneId: number): number
	local data = PlayerData.get(player)
	return data and data.tickets[Worlds.ticketKey(worldId, zoneId)] or 0
end

function TicketService.trySpend(player: any, worldId: number, zoneId: number): (boolean, string?)
	local zone = Worlds.zone(worldId, zoneId)
	if not (zone and zone.open) then
		return false, "That zone isn't open yet."
	end
	local data = PlayerData.get(player)
	if not data then
		return false, "Your farm is still loading. Try again in a moment."
	end
	if TicketService.count(player, worldId, zoneId) < 1 then
		return false, string.format("You need a %s ticket. Buy one from %s beside the portal.", zone.name, Worlds.TICKET_SELLER.name)
	end
	change(player, data, Worlds.ticketKey(worldId, zoneId), -1)
	PlayerData.markDirty(player)
	Net.pushState(player)
	return true, nil
end

function TicketService.refund(player: any, worldId: number, zoneId: number)
	local data = PlayerData.get(player)
	if data and Worlds.zone(worldId, zoneId) and Worlds.ticketTotal(data.tickets) < Worlds.MAX_TICKETS then
		change(player, data, Worlds.ticketKey(worldId, zoneId), 1)
		PlayerData.markDirty(player)
		Net.pushState(player)
	end
end

Net.register("BuyTicket", function(player, payload)
	local worldId = Net.check.int(payload.worldId, 1, 100)
	local zoneId = Net.check.int(payload.zoneId, 1, 100)
	local zone = worldId and zoneId and Worlds.zone(worldId, zoneId)
	if not zone then
		return Net.fail("That ticket doesn't exist.")
	end
	if not (zone.open and TravelService.isReady(worldId)) then
		return Net.fail(zone.name .. " isn't open yet, so its tickets aren't on sale.")
	end
	local data = PlayerData.get(player)
	if Worlds.ticketTotal(data.tickets) >= Worlds.MAX_TICKETS then
		return Net.fail("You can only carry " .. Worlds.MAX_TICKETS .. " tickets. Use one first.")
	end
	if data.coins < zone.price then
		return Net.fail("You need " .. zone.price - data.coins .. " more coins.")
	end
	data.coins -= zone.price
	change(player, data, Worlds.ticketKey(worldId :: number, zoneId :: number), 1)
	return { ok = true }
end)

function TicketService.start()
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		state.tickets = table.clone(data.tickets)
	end)
	-- World 1's zone barriers ask us for a ticket when someone walks in.
	local module = script.Parent:FindFirstChild("World1Service")
	if module then
		local World1Service = require(module) :: any
		World1Service.setTicketGate(function(player: any, zoneId: number)
			return TicketService.trySpend(player, ATTRIBUTE_WORLD, zoneId)
		end)
	end
end

return TicketService
