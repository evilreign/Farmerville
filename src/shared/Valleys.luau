--!strict
-- The valleys where wild animals live: World 1's (Config/World1Layout.luau) and the cave of
-- World 2 (Config/World2Layout.luau). They have the same shape, a hub and nine zones in a row
-- with a barrier in front of each, so the code for the animals, the chase and the lasso works
-- in both. Zones here are counted on through the worlds (OpenZones.luau): 10 is World 2's first.
--
--   Valleys.LIST
--   Valleys.at(position)      -> the valley a point is in, or nil
--   Valleys.zoneAt(position)  -> 0 in a hub, 1 to 18 in a zone, nil outside the valleys
--   Valleys.zone(zone)        -> its valley and its line in the layout's ZONES
--   Valleys.of(player)        -> the valley they are in (the attribute World1Service keeps), or nil
--   Valleys.hasTickets(valley)-> false while the world sells none: its gates are free
local OpenZones = require(script.Parent.OpenZones)
local World1Layout = require(script.Parent.Config.World1Layout)
local World2Layout = require(script.Parent.Config.World2Layout)
local Worlds = require(script.Parent.Config.Worlds)

local Valleys = {}

export type Zone = { id: number, name: string, top: number, bottom: number }
export type Valley = {
	world: number, -- its id in Config/Worlds
	before: number, -- how many zones the worlds before it have
	layout: any,
	barrier: string, -- the tag of its barriers
	gate: string, -- what players call the way out, where an animal is claimed
}

Valleys.ATTRIBUTE = "ValleyWorld" -- on a player: the world of the valley they are in

Valleys.LIST = {
	{ world = 1, before = 0, layout = World1Layout, barrier = "W1_Barrier", gate = "Meadow Gate" },
	{ world = 2, before = OpenZones.PER_WORLD, layout = World2Layout, barrier = "W2_Barrier", gate = "Mine Gate" },
} :: { Valley }

function Valleys.at(position: Vector3): Valley?
	for _, valley in Valleys.LIST do
		if valley.layout.contains(position) then
			return valley
		end
	end
	return nil
end

function Valleys.zoneAt(position: Vector3): number?
	local valley = Valleys.at(position)
	if not valley then
		return nil
	end
	local own = valley.layout.zoneAt(position)
	return if own and own > 0 then valley.before + own else own
end

function Valleys.zone(zone: number): (Valley?, Zone?)
	for _, valley in Valleys.LIST do
		local line = valley.layout.ZONES[zone - valley.before]
		if line then
			return valley, line
		end
	end
	return nil, nil
end

function Valleys.of(player: Player): Valley?
	local world = player:GetAttribute(Valleys.ATTRIBUTE)
	for _, valley in Valleys.LIST do
		if valley.world == world then
			return valley
		end
	end
	return nil
end

function Valleys.hasTickets(valley: Valley): boolean
	local world = Worlds.get(valley.world)
	return world ~= nil and #world.zones > 0
end

return Valleys
