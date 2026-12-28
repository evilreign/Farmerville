--!strict
-- The zones are counted on through the worlds: 1 to 9 are World 1's, 10 to 18 are World 2's.
-- Animals.ZONES uses these numbers. On the gates and in the texts each world starts at Zone 1.
--   OpenZones.of(zones)         -> only the zones of worlds that are open (Config/Worlds.luau), by the
--                                  same numbers. For everything that tells players about animals they
--                                  could go and catch
--   OpenZones.worldOf(zone)     -> the world it is in, and its number there
--   OpenZones.number(world, own) -> the other way round: 10 for World 2's first
--   OpenZones.label(zone)       -> "Zone 3", "World 2 Zone 1"
local Worlds = require(script.Parent.Config.Worlds)

local OpenZones = {}

OpenZones.PER_WORLD = 9

function OpenZones.worldOf(zone: number): (number, number)
	return (zone - 1) // OpenZones.PER_WORLD + 1, (zone - 1) % OpenZones.PER_WORLD + 1
end

function OpenZones.number(world: number, own: number): number
	return (world - 1) * OpenZones.PER_WORLD + own
end

function OpenZones.of(zones: { { string } }): { { string } }
	local out = {}
	for zone, list in zones do
		local world = Worlds.get((OpenZones.worldOf(zone)))
		if world and world.open then
			out[zone] = list
		end
	end
	return out
end

function OpenZones.label(zone: number): string
	local world, own = OpenZones.worldOf(zone)
	return if world == 1 then "Zone " .. own else string.format("World %d Zone %d", world, own)
end

return OpenZones
