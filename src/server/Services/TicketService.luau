-- TicketService: zone tickets. Buying them from the ticket seller, and using
-- one when a player walks into a zone.
--
-- Every zone needs its own ticket, good for one trip: until the player is back in
-- the hub or leaves the world. The way to a zone leads through the ones before it,
-- so those tickets are needed too. With auto-buy on (SetAutoTickets, saved), a
-- missing ticket is bought as the player walks through the gate.
-- A ticket for a zone where the player can't match any animal (ZoneNeeds.tooHard) is
-- never bought unasked: BuyTicket wants confirmed = true, and auto-buy waits for
-- AllowAutoTicket, once a trip.
-- Admins never run out, but see the same messages.
-- RefundTicket takes back a ticket that isn't used yet for the coins it cost, which
-- data.ticketsPaid remembers. A free ticket has no price there, so it can't be sold.
--
--   TicketService.trySpend(player, worldId, zoneId) -> (ok, message?)
--       Lets a player into a zone, using or buying its ticket unless they already
--       did on this trip, and tells the player. Never yields, so two crossings
--       can't use the same ticket. message says why not.
--   TicketService.visit(player, worldId, zoneId)   just moved into a zone without paying (MineService):
--       they may walk about up to there until they are back in the hub, but not catch anything
--   TicketService.endTrip(player)               back in the hub, or gone
--   TicketService.count(player, worldId, zoneId) -> number
--   TicketService.isStuck(player) -> boolean    can't pay to get into Zone 1, and has no animal to
--                                               earn it with: the first zone's ticket is free
--   TicketService.onSale(worldId, zoneId) -> boolean   open, built, and can be reached
--   TicketService.load(player)      sets the attributes once the data is loaded
--   TicketService.release(player)   the player left
--
-- worldId and zoneId are as in Worlds.luau: each world starts at Zone 1. The Player attributes
-- and `brought` count the zones on through the worlds instead (OpenZones).
-- The Player attributes TicketsZone1, TicketsZone2, ... are above 0 when the
-- player may walk into that zone now, so the client can open a barrier
-- without asking. TripZone is the deepest zone of this trip's world they have used or still carry a
-- ticket for, 0 without a trip. NoCatch is true on a visit: animals of the zones before it don't start a chase by themselves
-- (client/Chase/Controller).

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local AnimalInfo = require(ReplicatedStorage.Shared.AnimalInfo)
local Goods = require(ReplicatedStorage.Shared.Config.Goods)
local Orders = require(ReplicatedStorage.Shared.Config.Orders)
local Worlds = require(ReplicatedStorage.Shared.Config.Worlds)
local OpenZones = require(ReplicatedStorage.Shared.OpenZones)
local Valleys = require(ReplicatedStorage.Shared.Valleys)
local ZoneNeeds = require(ReplicatedStorage.Shared.ZoneNeeds)

local AdminList = require(script.Parent.AdminList)
local LevelService = require(script.Parent.LevelService)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local TravelService = require(script.Parent.TravelService)

local TicketService = {}

local FIRST_WORLD = 1 -- where players start, and where the free ticket is for

-- How deep each player has paid their way on this trip.
-- `used`: the zones that took a ticket. Not those an admin went through or brought them to.
type Trip = { worldId: number, covers: number, used: { number }?, visit: boolean? }
local trips: { [any]: Trip } = {}
-- An admin just moved them: into the zones up to this one they need no ticket for a moment.
-- By time, because right after a teleport the server can still get positions from before it.
local passes: { [any]: { worldId: number, zone: number, till: number, visit: boolean? } } = {}
local PASS_TIME = 10 -- seconds
-- The zones that are too hard for a player, but that auto-buy may buy on this trip.
local allowed: { [any]: { [string]: boolean } } = {}

local function coveredZone(player: any, worldId: number): number
	local trip = trips[player]
	return if trip and trip.worldId == worldId then trip.covers else 0
end

-- A ticket unlocks its zone's items, and those of the zones before it, for orders
-- (data.unlockedZone). An admin's free pass doesn't, so testing leaves their own orders alone.
local function unlock(player: any, data: any, worldId: number, zoneId: number)
	local number = OpenZones.number(worldId, zoneId)
	if number > data.unlockedZone then
		data.unlockedZone = number
		PlayerData.markDirty(player)
	end
end

local function held(data: any, worldId: number, zoneId: number): number
	return data.tickets[Worlds.ticketKey(worldId, zoneId)] or 0
end

-- What the zone's ticket costs this player now.
local function priceFor(player: any, worldId: number, zoneId: number): number
	if worldId == FIRST_WORLD and zoneId == 1 and TicketService.isStuck(player) then
		return 0
	end
	return (Worlds.zone(worldId, zoneId) :: Worlds.Zone).price
end

-- Below what every animal of the zone needs: ask before selling them a ticket.
local function tooHard(data: any, worldId: number, zoneId: number): boolean
	return ZoneNeeds.tooHard(OpenZones.number(worldId, zoneId), data.levels.speed.level, data.levels.strength.level)
end

local function mustAsk(player: any, data: any, worldId: number, zoneId: number): boolean
	local zones = allowed[player]
	return tooHard(data, worldId, zoneId) and not (zones and zones[Worlds.ticketKey(worldId, zoneId)]) and priceFor(player, worldId, zoneId) > 0
end

-- Only at the next gate, so being thrown far into the valley can't buy a row of tickets.
local function canAutoBuy(player: any, data: any, worldId: number, zoneId: number): boolean
	return data.autoTickets
		and zoneId == coveredZone(player, worldId) + 1
		and TicketService.onSale(worldId, zoneId)
		and data.coins >= priceFor(player, worldId, zoneId)
		and not mustAsk(player, data, worldId, zoneId)
end

local function syncAttributes(player: any, data: any)
	local admin = AdminList.isAdmin(player)
	local tripZone = 0
	for _, world in Worlds.LIST do
		local covered = coveredZone(player, world.id)
		local heading = covered -- the deepest zone they have a ticket for
		local reach = world.open -- every ticket on the way to the zone is there
		for _, zone in world.zones do
			local count = held(data, world.id, zone.id)
			if count > 0 and covered > 0 then
				heading = math.max(heading, zone.id)
			end
			local may = admin or covered >= zone.id
			if not may and zone.open then
				reach = reach and count > 0
				may = reach or canAutoBuy(player, data, world.id, zone.id)
			end
			player:SetAttribute("TicketsZone" .. OpenZones.number(world.id, zone.id), if may then math.max(count, 1) else 0)
		end
		if covered > 0 then
			tripZone = OpenZones.number(world.id, heading)
		end
	end
	local trip = trips[player]
	local visit = trip ~= nil and trip.visit == true and not admin
	player:SetAttribute("TripZone", if visit then 0 else tripZone)
	player:SetAttribute("NoCatch", if visit then true else nil)
end

local function change(data: any, worldId: number, zoneId: number, by: number)
	local key = Worlds.ticketKey(worldId, zoneId)
	local count = (data.tickets[key] or 0) + by
	data.tickets[key] = if count > 0 then count else nil
	-- Free tickets are used first, then the one that was bought first.
	local paid = data.ticketsPaid[key]
	while paid and #paid > count do
		table.remove(paid, 1)
	end
end

-- The coins they would get for all their tickets.
local function refundValue(data: any): number
	local total = 0
	for _, paid in data.ticketsPaid do
		for _, price in paid do
			total += price
		end
	end
	return total
end

function TicketService.load(player: any)
	local data = PlayerData.get(player)
	if data then
		syncAttributes(player, data)
	end
end

-- Coins only come from what animals give. Without such an animal, a Zone 1 ticket, or the
-- coins for one (counting what is in the bag and what their tickets cost), a player could
-- never go on.
function TicketService.isStuck(player: any): boolean
	local data = PlayerData.get(player)
	if not data or AdminList.isAdmin(player) or trips[player] or held(data, FIRST_WORLD, 1) > 0 then
		return false
	end
	for _, animal in data.animals do
		if Goods.forSpecies(AnimalInfo.speciesOf(animal.variant)) then
			return false
		end
	end
	local cheapest = (Worlds.zone(FIRST_WORLD, 1) :: Worlds.Zone).price
	return data.coins + refundValue(data) + Orders.pileValue(data.goods) * LevelService.coinMultiplier(player) < cheapest
end

function TicketService.release(player: any)
	trips[player] = nil
	allowed[player] = nil
	passes[player] = nil
end

-- Just before an admin moves a player to `zone` (Valleys.zoneAt; nil and 0 are no zone). Lets
-- them into a zone for free. If it ends their trip there, they get back the tickets
-- it took, unless they have an animal on the lasso: that goes home with them, so the trip was
-- worth it.
function TicketService.brought(player: any, zone: number?)
	local data = PlayerData.get(player)
	local trip = trips[player]
	if zone and zone > 0 then
		local worldId, own = OpenZones.worldOf(zone)
		passes[player] = { worldId = worldId, zone = own, till = os.clock() + PASS_TIME }
	elseif data and trip then
		passes[player] = { worldId = trip.worldId, zone = trip.covers, till = os.clock() + PASS_TIME }
		if trip.used and not player:GetAttribute("LeadingAnimal") then
			for _, id in trip.used do
				change(data, trip.worldId, id, 1)
			end
			trip.used = nil
			syncAttributes(player, data)
			PlayerData.markDirty(player)
			Net.pushState(player)
		end
	end
end

function TicketService.visit(player: any, worldId: number, zoneId: number)
	passes[player] = { worldId = worldId, zone = zoneId, till = os.clock() + PASS_TIME, visit = true }
end

function TicketService.endTrip(player: any)
	allowed[player] = nil
	if trips[player] then
		trips[player] = nil
		TicketService.load(player)
		Net.pushState(player) -- they may be stuck now (state.freeTicket)
	end
end

function TicketService.count(player: any, worldId: number, zoneId: number): number
	local data = PlayerData.get(player)
	return if data then held(data, worldId, zoneId) else 0
end

-- Whether the zone's barrier stands there, and every zone before it is open, because the way in
-- leads through them.
local function isBuilt(worldId: number, zoneId: number): boolean
	for _, before in (Worlds.get(worldId) :: Worlds.World).zones do
		if before.id < zoneId and not before.open then
			return false
		end
	end
	for _, valley in Valleys.LIST do
		if valley.world == worldId then
			for _, barrier in CollectionService:GetTagged(valley.barrier) do
				if barrier:GetAttribute("Zone") == zoneId and barrier:IsDescendantOf(workspace) then
					return true
				end
			end
		end
	end
	return false
end

-- A place baked with an older world has fewer zones: never sell a ticket to
-- one that isn't there.
function TicketService.onSale(worldId: number, zoneId: number): boolean
	local zone = Worlds.zone(worldId, zoneId)
	if not (zone and zone.open and TravelService.isReady(worldId)) then
		return false
	end
	return isBuilt(worldId, zoneId)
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
	local pass = passes[player]
	if pass and worldId == pass.worldId and zoneId <= pass.zone and os.clock() < pass.till then
		local trip = trips[player]
		trips[player] = { worldId = worldId, covers = pass.zone, used = trip and trip.used, visit = pass.visit }
		if pass.visit then
			passes[player] = nil -- for this once: back at the first gate they pay like anyone
		end
		syncAttributes(player, data)
		return true, nil
	end

	if AdminList.isAdmin(player) then
		trips[player] = { worldId = worldId, covers = zoneId }
		syncAttributes(player, data)
		Net.notify(player, string.format("You used a %s ticket.", zone.name), "success")
		return true, nil
	end

	-- Every zone on the way needs its ticket. Normally that is one: the next zone's.
	local covered = coveredZone(player, worldId)
	local buy = false
	for id = covered + 1, zoneId do
		if held(data, worldId, id) < 1 then
			if canAutoBuy(player, data, worldId, zoneId) then
				buy = true
				continue
			end
			local need = Worlds.zone(worldId, id) :: Worlds.Zone
			local seller = Worlds.TICKET_SELLER.name
			local price = priceFor(player, worldId, id)
			if price == 0 then
				return false, string.format("You need a ticket. %s beside the gate has a free one for you.", seller)
			elseif data.autoTickets and data.coins < price then
				return false, string.format("You need %s more coins for a %s ticket.", Net.commas(price - data.coins), need.name)
			elseif data.autoTickets and mustAsk(player, data, worldId, id) then
				return false, string.format("The animals in %s are too strong for you, so auto-buy didn't buy a ticket.", need.name)
			end
			return false, string.format("You need a %s ticket. Buy one from %s beside the gate.", need.name, seller)
		end
	end

	local message: string
	local trip = trips[player]
	local used = if trip and trip.worldId == worldId and trip.used then table.clone(trip.used) else {}
	for id = covered + 1, zoneId do
		table.insert(used, id)
	end
	if buy then
		local price = priceFor(player, worldId, zoneId)
		data.coins -= price
		message = if price == 0 then string.format("You used a free %s ticket.", zone.name) else string.format("You bought and used a %s ticket for %s coins.", zone.name, Net.commas(price))
	else
		for id = covered + 1, zoneId do
			change(data, worldId, id, -1)
		end
		message = string.format("You used a %s ticket.", zone.name)
	end
	trips[player] = { worldId = worldId, covers = zoneId, used = used }
	unlock(player, data, worldId, zoneId)
	syncAttributes(player, data)
	PlayerData.markDirty(player)
	Net.pushState(player)
	Net.notify(player, message, "success")
	return true, nil
end

-- Payload { on = boolean }.
Net.register("SetAutoTickets", function(player, payload)
	if type(payload.on) ~= "boolean" then
		return Net.fail("Bad request.")
	end
	PlayerData.get(player).autoTickets = payload.on
	return { ok = true }
end)

-- Payload { worldId, zoneId }: the player said yes to a ticket for a zone that is too hard.
Net.register("AllowAutoTicket", function(player, payload)
	local worldId = Net.check.int(payload.worldId, 1, 100)
	local zoneId = Net.check.int(payload.zoneId, 1, 100)
	if not (worldId and zoneId and Worlds.zone(worldId, zoneId)) then
		return Net.fail("That ticket doesn't exist.")
	end
	allowed[player] = allowed[player] or {}
	allowed[player][Worlds.ticketKey(worldId, zoneId)] = true
	return { ok = true }
end)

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
	local price = priceFor(player, worldId :: number, zoneId :: number)
	-- The free one may come on top of the limit, or full pockets would lock them out.
	if price > 0 and Worlds.ticketTotal(data.tickets, worldId :: number) >= Worlds.MAX_TICKETS then
		return Net.fail("You can only carry " .. Worlds.MAX_TICKETS .. " tickets for this world. Use one first.")
	end
	if data.coins < price then
		return Net.needCoins(price - data.coins)
	end
	if price > 0 and payload.confirmed ~= true and tooHard(data, worldId :: number, zoneId :: number) then
		return { ok = false, needsConfirm = true, error = "The animals in " .. zone.name .. " are too strong for you. Are you sure?" }
	end
	data.coins -= price
	change(data, worldId :: number, zoneId :: number, 1)
	unlock(player, data, worldId :: number, zoneId :: number)
	if price > 0 then
		local key = Worlds.ticketKey(worldId :: number, zoneId :: number)
		data.ticketsPaid[key] = data.ticketsPaid[key] or {}
		table.insert(data.ticketsPaid[key], price)
	end
	syncAttributes(player, data)
	return { ok = true }
end)

-- Payload { worldId, zoneId }: gives back the ticket that was bought last, for what it cost.
-- One that is in use is no longer in data.tickets, so only unused ones can go back.
Net.register("RefundTicket", function(player, payload)
	local worldId = Net.check.int(payload.worldId, 1, 100)
	local zoneId = Net.check.int(payload.zoneId, 1, 100)
	local zone = worldId and zoneId and Worlds.zone(worldId, zoneId)
	if not zone then
		return Net.fail("That ticket doesn't exist.")
	end
	if AdminList.isAdmin(player) then
		return Net.fail("Admins have unlimited tickets.")
	end
	local data = PlayerData.get(player)
	if held(data, worldId :: number, zoneId :: number) < 1 then
		return Net.fail("You don't have an unused " .. zone.name .. " ticket.")
	end
	local paid = data.ticketsPaid[Worlds.ticketKey(worldId :: number, zoneId :: number)]
	local price = paid and table.remove(paid)
	if not price then
		return Net.fail("That ticket was free, so you can't sell it back.")
	end
	change(data, worldId :: number, zoneId :: number, -1)
	data.coins += price
	syncAttributes(player, data)
	return { ok = true, coins = price }
end)

function TicketService.start()
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		state.tickets = table.clone(data.tickets)
		state.ticketsPaid = Worlds.cleanPaid(data.ticketsPaid, data.tickets)
		state.freeTicket = TicketService.isStuck(player)
		state.autoTickets = data.autoTickets
		syncAttributes(player, data) -- auto-buy opens a gate as soon as the coins are there
		state.ticketsOnSale = {}
		for _, world in Worlds.LIST do
			for _, zone in world.zones do
				-- An admin sees the counter of a closed world as players will.
				local shown = TicketService.onSale(world.id, zone.id) or (zone.open and TravelService.mayVisit(player, world.id) and isBuilt(world.id, zone.id))
				state.ticketsOnSale[Worlds.ticketKey(world.id, zone.id)] = shown
			end
		end
	end)
	-- The zone barriers ask us for a ticket when someone walks in.
	local module = script.Parent:FindFirstChild("World1Service")
	if module then
		local World1Service = require(module) :: any
		World1Service.setTicketGate(function(player: any, zone: number)
			return TicketService.trySpend(player, OpenZones.worldOf(zone))
		end)
		World1Service.LeftZone.Event:Connect(function(player: any)
			if (World1Service.zoneOf(player) or 0) == 0 then
				TicketService.endTrip(player)
			end
		end)
	end
end

return TicketService
