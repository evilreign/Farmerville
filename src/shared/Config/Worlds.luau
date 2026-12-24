--!strict
-- The worlds behind the portal, their zones and the tickets that open them.
--
-- World 0 is the farm world (the market and the plots). The other worlds are
-- areas of the same place, reached through the portal. One ticket is good for one
-- trip, into its zone and every zone before it (TicketService).
--
-- To open a new world or zone, set open = true. A World 1 zone only goes on
-- sale once its barrier is built and every zone before it is open too, because
-- the way in leads through them. While it is closed only admins can walk in. Prices are placeholders:
-- change them here and nowhere else.

export type Zone = {
	id: number,
	name: string,
	price: number, -- coins per ticket
	open: boolean, -- false = "Coming soon", no tickets sold
	blurb: string,
}
export type World = {
	id: number,
	name: string,
	theme: string,
	blurb: string,
	open: boolean, -- false = "Coming soon" in the portal
	color: Color3,
	zones: { Zone },
}

local Worlds = {}

Worlds.HOME = 0
Worlds.MAX_TICKETS = 3 -- most tickets a player can carry, all zones together
-- What a new player starts with, by Worlds.ticketKey. Anyone who later has no way
-- to pay for a trip gets the first zone's ticket free (TicketService.isStuck).
Worlds.STARTING_TICKETS = { ["1_1"] = 1 } :: { [string]: number }

Worlds.TICKET_SELLER = {
	name = "Tilly",
	title = "Zone Tickets",
	tagline = "One ticket is one trip, into its zone and all zones before it. You can carry 3.",
	accent = Color3.fromRGB(96, 156, 208),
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
		name = "World 1",
		theme = "Meadow",
		blurb = "Catch wild animals in the valley.",
		open = true,
		color = Color3.fromRGB(112, 184, 92),
		zones = {
			{ id = 1, name = "Zone 1", price = 200, open = true, blurb = "Clover Meadow" },
			{ id = 2, name = "Zone 2", price = 2000, open = true, blurb = "Willow Brook" },
			{ id = 3, name = "Zone 3", price = 10000, open = true, blurb = "Mossy Ruins" },
			-- The jungle: open these once Animals.ZONES has animals for them.
			{ id = 4, name = "Zone 4", price = 40000, open = true, blurb = "Palm Thicket" },
			{ id = 5, name = "Zone 5", price = 150000, open = true, blurb = "Lost Lagoon" },
			{ id = 6, name = "Zone 6", price = 500000, open = true, blurb = "Sunken Temple" },
			-- The savannah: the same.
			{ id = 7, name = "Zone 7", price = 1500000, open = true, blurb = "Golden Plains" },
			{ id = 8, name = "Zone 8", price = 4500000, open = false, blurb = "Baobab Springs" },
			{ id = 9, name = "Zone 9", price = 12000000, open = false, blurb = "Red Rock Ridge" },
		},
	},
	{
		id = 2,
		name = "World 2",
		theme = "Unexplored",
		blurb = "Nobody has mapped this one yet.",
		open = false,
		color = Color3.fromRGB(232, 140, 72),
		zones = {},
	},
	{
		id = 3,
		name = "World 3",
		theme = "Unexplored",
		blurb = "Strange lights have been seen here.",
		open = false,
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

-- Key of a zone's tickets in saved data and in PlayerState.tickets.
function Worlds.ticketKey(worldId: number, zoneId: number): string
	return worldId .. "_" .. zoneId
end

function Worlds.ticketTotal(tickets: { [string]: number }): number
	local total = 0
	for _, count in tickets do
		total += count
	end
	return total
end

-- A clean copy of saved tickets: known zones only, never more than the limit.
function Worlds.cleanTickets(raw: any): { [string]: number }
	local out = {}
	local room = Worlds.MAX_TICKETS
	if type(raw) == "table" then
		for _, world in Worlds.LIST do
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

return Worlds
