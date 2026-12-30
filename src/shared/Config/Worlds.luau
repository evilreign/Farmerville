--!strict
-- The worlds behind the portal, their zones and the tickets that open them.
--
-- World 0 is the farm world (the market and the plots). The other worlds are
-- reached through the portal, each in a place of its own (Config/Places.luau). Every zone has its own
-- ticket, good for one trip, and a seller at its gate. The way to a zone leads
-- through the ones before it, so it costs their tickets too (TicketService).
--
-- To open a new world or zone, set open = true. A World 1 zone only goes on
-- sale once its barrier is built and every zone before it is open too, because
-- the way in leads through them. While it is closed only admins can walk in. Prices are placeholders:
-- change them here and nowhere else.

export type Zone = {
	id: number,
	name: string,
	price: number, -- coins per ticket, for this zone alone (Worlds.costTo adds up the way there)
	open: boolean, -- false = "Coming soon", no tickets sold
	blurb: string,
}
export type World = {
	id: number,
	name: string,
	subtitle: string?, -- a smaller line under the name, where there is room
	theme: string,
	blurb: string,
	open: boolean, -- false = "Coming soon" in the portal
	color: Color3,
	zones: { Zone },
	-- What a player has to have (one of Worlds.UNLOCKS) before the portals take them there,
	-- once the world is open. nil = nothing. The hint says how to get it.
	unlock: string?,
	unlockHint: string?,
	wayIn: string?, -- another of Worlds.UNLOCKS that gets them there, but not through the portals
}

local Worlds = {}

-- What a player has opened for themselves, saved as `unlocks` (server/Services/PlayerData).
Worlds.UNLOCKS = {
	mine = true, -- dug out the abandoned mine at the end of World 1 (World1Layout.MINE)
	world2 = true, -- linked the portal in World 2's hub (World2Layout.PORTAL_CFRAME)
	visited2 = true, -- been in World 2, portal linked or not: a second item to advertise (OrderService)
}

-- What each tool takes to dig out the mine with. An admin with their perks on needs neither.
Worlds.MINE_NEEDS = {
	Pickaxe = { stat = "strength", name = "Strength", level = 300 },
	Shovel = { stat = "speed", name = "Speed", level = 300 },
} :: { [string]: { stat: string, name: string, level: number } }

Worlds.HOME = 0
Worlds.MAX_TICKETS = 3 -- most tickets a player can carry for each world, all its zones together
-- What a new player starts with, by Worlds.ticketKey. Anyone who later has no way
-- to pay for a trip gets the first zone's ticket free (TicketService.isStuck).
Worlds.STARTING_TICKETS = { ["1_1"] = 1 } :: { [string]: number }

-- What a ticket cost, at least, in the saves from before the price was kept with it
-- (Worlds.cleanPaid). Not today's prices: leave these alone when those change.
local OLD_PRICES = {
	["1_2"] = 1850,
	["1_3"] = 8000,
	["1_4"] = 30000,
	["1_5"] = 110000,
	["1_6"] = 350000,
	["1_7"] = 1000000,
	["1_8"] = 3000000,
	["1_9"] = 3500000,
} :: { [string]: number }

Worlds.TICKET_SELLER = {
	name = "Tilly",
	title = "Zone Tickets",
	tagline = "Howdy! Each zone needs its own ticket, good for one trip. You can carry 3.",
	accent = Color3.fromRGB(96, 156, 208),
	figure = "NPC_Tickets", -- her mesh in Assets.NPCs
}

Worlds.LIST = {
	{
		id = 0,
		name = "Farmerville",
		theme = "Home",
		blurb = "The farmers market and everyone's farms.",
		open = true,
		color = Color3.fromRGB(232, 178, 84),
		zones = {},
	},
	{
		id = 1,
		name = "World 1 Earth", -- the name players see, everywhere
		theme = "Meadow",
		blurb = "Catch wild animals in the valley. Tilly sells tickets at every zone's gate.",
		open = true,
		color = Color3.fromRGB(112, 184, 92),
		zones = {
			{ id = 1, name = "Zone 1", price = 150, open = true, blurb = "Clover Meadow" },
			{ id = 2, name = "Zone 2", price = 1850, open = true, blurb = "Willow Brook" },
			{ id = 3, name = "Zone 3", price = 5000, open = true, blurb = "Mossy Ruins" },
			-- The jungle
			{ id = 4, name = "Zone 4", price = 18000, open = true, blurb = "Palm Thicket" },
			{ id = 5, name = "Zone 5", price = 80000, open = true, blurb = "Lost Lagoon" },
			{ id = 6, name = "Zone 6", price = 260000, open = true, blurb = "Sunken Temple" },
			-- The savannah
			{ id = 7, name = "Zone 7", price = 1000000, open = true, blurb = "Golden Plains" },
			{ id = 8, name = "Zone 8", price = 3000000, open = true, blurb = "Baobab Springs" },
			{ id = 9, name = "Zone 9", price = 3500000, open = true, blurb = "Red Rock Ridge" },
		},
	},
	{
		id = 2,
		name = "World 2 Agartha",
		subtitle = "Inner Earth",
		theme = "Caves",
		blurb = "A lost mine deep under the earth, with animals nobody has seen for ages.",
		open = true,
		color = Color3.fromRGB(232, 140, 72),
		zones = {
			-- One animal earns back the way to its zone in about 15 minutes, rebirth bonus included (docs/ORDERS.md).
			-- A zone goes on sale (open = true) with its animals: Animals.ZONES, tests/valleys.
			{ id = 1, name = "Zone 1", price = 20000000, open = true, blurb = "Mine Entrance" },
			{ id = 2, name = "Zone 2", price = 30000000, open = true, blurb = "Gem Tunnels" },
			{ id = 3, name = "Zone 3", price = 70000000, open = true, blurb = "The Breakthrough" },
			{ id = 4, name = "Zone 4", price = 120000000, open = true, blurb = "Glowcap Forest" },
			{ id = 5, name = "Zone 5", price = 300000000, open = true, blurb = "Crystal Caverns" },
			{ id = 6, name = "Zone 6", price = 600000000, open = true, blurb = "Frozen Vault" },
			{ id = 7, name = "Zone 7", price = 1300000000, open = true, blurb = "Bone Canyon" },
			{ id = 8, name = "Zone 8", price = 2600000000, open = true, blurb = "Lava Fields" },
			{ id = 9, name = "Zone 9", price = 6000000000, open = true, blurb = "Golden City" },
		},
		unlock = "world2",
		wayIn = "mine",
		unlockHint = "There must be a way down somewhere at the end of World 1.",
	},
	{
		id = 3,
		name = "World 3",
		theme = "Unexplored",
		blurb = "Strange lights have been seen here.",
		open = false, -- also lets everyone fly the rocket at the end of World 2 (RocketService), once its World3Layout is there
		color = Color3.fromRGB(158, 122, 200),
		zones = {},
	},
} :: { World }

function Worlds.get(worldId: any): World?
	for _, world in Worlds.LIST do
		if world.id == worldId then
			return world
		end
	end
	return nil
end

function Worlds.zone(worldId: any, zoneId: any): Zone?
	local world = Worlds.get(worldId)
	if world then
		for _, zone in world.zones do
			if zone.id == zoneId then
				return zone
			end
		end
	end
	return nil
end

-- A clean copy of saved unlocks: known ones only.
function Worlds.cleanUnlocks(raw: any): { [string]: boolean }
	local out = {}
	for name in Worlds.UNLOCKS do
		if type(raw) == "table" and raw[name] == true then
			out[name] = true
		end
	end
	return out
end

-- Coins for the tickets of every zone from the first up to this one: what a trip there costs.
function Worlds.costTo(worldId: number, zoneId: number): number
	local world = Worlds.get(worldId)
	local total = 0
	for _, zone in if world then world.zones else {} do
		if zone.id <= zoneId then
			total += zone.price
		end
	end
	return total
end

-- Key of a zone's tickets in saved data and in PlayerState.tickets.
function Worlds.ticketKey(worldId: number, zoneId: number): string
	return worldId .. "_" .. zoneId
end

-- How many of these tickets are for this world.
function Worlds.ticketTotal(tickets: { [string]: number }, worldId: number): number
	local world = Worlds.get(worldId)
	local total = 0
	for _, zone in if world then world.zones else {} do
		total += tickets[Worlds.ticketKey(worldId, zone.id)] or 0
	end
	return total
end

-- A clean copy of saved tickets: known zones only, never more for a world than the limit and
-- the free one that can come on top of it (TicketService.isStuck).
function Worlds.cleanTickets(raw: any): { [string]: number }
	local out = {}
	if type(raw) == "table" then
		for _, world in Worlds.LIST do
			local room = Worlds.MAX_TICKETS + 1
			for _, zone in world.zones do
				local key = Worlds.ticketKey(world.id, zone.id)
				local count = raw[key]
				if type(count) == "number" and count == count and count >= 1 then
					local kept = math.min(math.floor(count), room)
					if kept > 0 then
						out[key] = kept
						room -= kept
					end
				end
			end
		end
	end
	return out
end

-- A clean copy of what was paid for the tickets in `tickets` (from Worlds.cleanTickets):
-- a price for each one that wasn't free, the oldest first. Older saves don't have it.
-- There a Zone 1 ticket can be a free one, so it counts as free.
function Worlds.cleanPaid(raw: any, tickets: { [string]: number }): { [string]: { number } }
	local out = {}
	for key, count in tickets do
		local prices = {}
		if type(raw) ~= "table" then
			if OLD_PRICES[key] then
				prices = table.create(count, OLD_PRICES[key])
			end
		elseif type(raw[key]) == "table" then
			for _, price in raw[key] do
				if #prices < count and type(price) == "number" and price >= 1 and price < math.huge then
					table.insert(prices, math.floor(price))
				end
			end
		end
		if #prices > 0 then
			out[key] = prices
		end
	end
	return out
end

return Worlds
