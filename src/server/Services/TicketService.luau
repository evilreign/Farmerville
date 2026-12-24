-- TicketService: zone tickets. Buying them from the ticket seller, and using
-- one when a player walks into a zone.
--
-- One ticket is one trip. It covers its own zone and every zone before it, and
-- lasts until the player is back in the hub or leaves the world. Entering a
-- zone uses the lowest ticket that covers it. Going on to a zone that ticket
-- doesn't cover uses a better one and gives the first one back.
-- Admins never run out, but see the same messages.
--
--   TicketService.trySpend(player, worldId, zoneId) -> (ok, message?)
--       Lets a player into a zone, using a ticket unless this trip already
--       covers it, and tells the player which one. Never yields, so two
--       crossings can't use the same ticket. message says why not.
--   TicketService.endTrip(player)               back in the hub, or gone
--   TicketService.count(player, worldId, zoneId) -> number
--   TicketService.isStuck(player) -> boolean    can't pay for any trip, and has no animal to
--                                               earn it with: the first zone's ticket is free
--   TicketService.onSale(worldId, zoneId) -> boolean   open, built, and can be reached
--   TicketService.load(player)      sets the attributes once the data is loaded
--   TicketService.release(player)   the player left
--
-- The Player attributes TicketsZone1, TicketsZone2, ... are above 0 when the
-- player may walk into that World 1 zone now, so the client can open a barrier
-- without asking. TripZone is the zone of the ticket they are travelling on, 0
-- without a trip: animals of the zones before it don't start a chase by themselves
-- (client/Chase/Controller).

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local AnimalInfo = require(ReplicatedStorage.Shared.AnimalInfo)
local Goods = require(ReplicatedStorage.Shared.Config.Goods)
local Orders = require(ReplicatedStorage.Shared.Config.Orders)
local Worlds = require(ReplicatedStorage.Shared.Config.Worlds)

local AdminList = require(script.Parent.AdminList)
local LevelService = require(script.Parent.LevelService)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local TravelService = require(script.Parent.TravelService)

local TicketService = {}

local BARRIER_WORLD = 1 -- the world with zone barriers
local BARRIER_TAG = "W1_Barrier" -- a part with the attribute Zone, one for each zone built

-- The ticket each player is travelling on. ticketZone is nil when nothing was
-- taken for it (admins).
type Trip = { worldId: number, covers: number, ticketZone: number? }
local trips: { [any]: Trip } = {}

local function coveredZone(player: any, worldId: number): number
	local trip = trips[player]
	return if trip and trip.worldId == worldId then trip.covers else 0
end

-- The lowest zone, from zoneId on, that the player has a ticket for.
local function ticketFor(tickets: { [string]: number }, worldId: number, zoneId: number): number?
	local best: number? = nil
	for _, zone in (Worlds.get(worldId) :: Worlds.World).zones do
		if zone.id >= zoneId and (tickets[Worlds.ticketKey(worldId, zone.id)] or 0) > 0 and (not best or zone.id < best) then
			best = zone.id
		end
	end
	return best
end

local function syncAttributes(player: any, tickets: { [string]: number })
	local admin = AdminList.isAdmin(player)
	local covered = coveredZone(player, BARRIER_WORLD)
	player:SetAttribute("TripZone", covered)
	for _, zone in (Worlds.get(BARRIER_WORLD) :: Worlds.World).zones do
		local usable = if admin or covered >= zone.id then 1 else 0
		if not zone.open and not admin then
			player:SetAttribute("TicketsZone" .. zone.id, 0)
			continue
		end
		for _, other in (Worlds.get(BARRIER_WORLD) :: Worlds.World).zones do
			if other.id >= zone.id then
				usable += tickets[Worlds.ticketKey(BARRIER_WORLD, other.id)] or 0
			end
		end
		player:SetAttribute("TicketsZone" .. zone.id, usable)
	end
end

local function change(data: any, worldId: number, zoneId: number, by: number)
	local key = Worlds.ticketKey(worldId, zoneId)
	local count = (data.tickets[key] or 0) + by
	data.tickets[key] = if count > 0 then count else nil
end

function TicketService.load(player: any)
	local data = PlayerData.get(player)
	if data then
		syncAttributes(player, data.tickets)
	end
end

-- Coins only come from what animals give. Without such an animal, a ticket, or the
-- coins for one (counting what is in the bag), a player could never go on.
function TicketService.isStuck(player: any): boolean
	local data = PlayerData.get(player)
	if not data or AdminList.isAdmin(player) or trips[player] or Worlds.ticketTotal(data.tickets) > 0 then
		return false
	end
	for _, animal in data.animals do
		if Goods.forSpecies(AnimalInfo.speciesOf(animal.variant)) then
			return false
		end
	end
	local cheapest = (Worlds.zone(BARRIER_WORLD, 1) :: Worlds.Zone).price
	return data.coins + Orders.pileValue(data.goods) * LevelService.coinMultiplier(player) < cheapest
end

function TicketService.release(player: any)
	trips[player] = nil
end

function TicketService.endTrip(player: any)
	if trips[player] then
		trips[player] = nil
		TicketService.load(player)
		Net.pushState(player) -- they may be stuck now (state.freeTicket)
	end
end

function TicketService.count(player: any, worldId: number, zoneId: number): number
	local data = PlayerData.get(player)
	return data and data.tickets[Worlds.ticketKey(worldId, zoneId)] or 0
end

-- A place baked with an older World 1 has fewer zones: never sell a ticket to
-- one that isn't there.
function TicketService.onSale(worldId: number, zoneId: number): boolean
	local zone = Worlds.zone(worldId, zoneId)
	if not (zone and zone.open and TravelService.isReady(worldId)) then
		return false
	end
	if worldId ~= BARRIER_WORLD then
		return true
	end
	-- The way in leads through every zone before it.
	for _, before in (Worlds.get(worldId) :: Worlds.World).zones do
		if before.id < zoneId and not before.open then
			return false
		end
	end
	for _, barrier in CollectionService:GetTagged(BARRIER_TAG) do
		if barrier:GetAttribute("Zone") == zoneId and barrier:IsDescendantOf(workspace) then
			return true
		end
	end
	return false
end

function TicketService.trySpend(player: any, worldId: number, zoneId: number): (boolean, string?)
	local zone = Worlds.zone(worldId, zoneId)
	if not zone or not (zone.open or AdminList.isAdmin(player)) then
		return false, "That zone isn't open yet."
	end
	local data = PlayerData.get(player)
	if not data then
		return false, "Your farm is still loading. Try again in a moment."
	end
	if coveredZone(player, worldId) >= zoneId then
		return true, nil
	end

	if AdminList.isAdmin(player) then
		trips[player] = { worldId = worldId, covers = zoneId }
		syncAttributes(player, data.tickets)
		Net.notify(player, string.format("You used a %s ticket.", zone.name), "success")
		return true, nil
	end

	local use = ticketFor(data.tickets, worldId, zoneId)
	if not use then
		if TicketService.isStuck(player) then
			return false, string.format("You need a ticket. %s beside the portal has a free one for you.", Worlds.TICKET_SELLER.name)
		end
		return false, string.format("You need a %s ticket. Buy one from %s beside the portal.", zone.name, Worlds.TICKET_SELLER.name)
	end
	local message = string.format("You used a %s ticket.", (Worlds.zone(worldId, use) :: Worlds.Zone).name)
	change(data, worldId, use, -1)
	local before = trips[player]
	if before and before.worldId == worldId and before.ticketZone then
		-- Still the same trip, so it only costs the better ticket.
		change(data, worldId, before.ticketZone, 1)
		message ..= string.format(" You got your %s ticket back.", (Worlds.zone(worldId, before.ticketZone) :: Worlds.Zone).name)
	end
	trips[player] = { worldId = worldId, covers = use, ticketZone = use }
	syncAttributes(player, data.tickets)
	PlayerData.markDirty(player)
	Net.pushState(player)
	Net.notify(player, message, "success")
	return true, nil
end

Net.register("BuyTicket", function(player, payload)
	local worldId = Net.check.int(payload.worldId, 1, 100)
	local zoneId = Net.check.int(payload.zoneId, 1, 100)
	local zone = worldId and zoneId and Worlds.zone(worldId, zoneId)
	if not zone then
		return Net.fail("That ticket doesn't exist.")
	end
	if AdminList.isAdmin(player) then
		return Net.fail("Admins have unlimited tickets.")
	end
	if not TicketService.onSale(worldId :: number, zoneId :: number) then
		return Net.fail(zone.name .. " isn't open yet, so its tickets aren't on sale.")
	end
	local data = PlayerData.get(player)
	if Worlds.ticketTotal(data.tickets) >= Worlds.MAX_TICKETS then
		return Net.fail("You can only carry " .. Worlds.MAX_TICKETS .. " tickets. Use one first.")
	end
	local free = worldId == BARRIER_WORLD and zoneId == 1 and TicketService.isStuck(player)
	local price = if free then 0 else zone.price
	if data.coins < price then
		return Net.fail("You need " .. price - data.coins .. " more coins.")
	end
	data.coins -= price
	change(data, worldId :: number, zoneId :: number, 1)
	syncAttributes(player, data.tickets)
	return { ok = true }
end)

function TicketService.start()
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		state.tickets = table.clone(data.tickets)
		state.freeTicket = TicketService.isStuck(player)
		state.ticketsOnSale = {}
		for _, world in Worlds.LIST do
			for _, zone in world.zones do
				state.ticketsOnSale[Worlds.ticketKey(world.id, zone.id)] = TicketService.onSale(world.id, zone.id)
			end
		end
	end)
	-- World 1's zone barriers ask us for a ticket when someone walks in.
	local module = script.Parent:FindFirstChild("World1Service")
	if module then
		local World1Service = require(module) :: any
		World1Service.setTicketGate(function(player: any, zoneId: number)
			return TicketService.trySpend(player, BARRIER_WORLD, zoneId)
		end)
		World1Service.LeftZone.Event:Connect(function(player: any)
			if (World1Service.zoneOf(player) or 0) == 0 then
				TicketService.endTrip(player)
			end
		end)
	end
end

return TicketService
