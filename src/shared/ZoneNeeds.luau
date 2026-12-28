--!strict
-- What it takes to catch something in a zone. They count on through the worlds (OpenZones).
--   ZoneNeeds.of(zoneId)                        its easiest animal and highest stats, nil without animals
--   ZoneNeeds.tooHard(zoneId, speed, strength)  true if these levels are below what every animal there needs
local Animals = require(script.Parent.Animals)
local AnimalInfo = require(script.Parent.AnimalInfo)

export type Needs = { name: string, speed: number, strength: number, topSpeed: number, topStrength: number }

local ZoneNeeds = {}

function ZoneNeeds.of(zoneId: number): Needs?
	local list = Animals.ZONES[zoneId]
	if not list or #list == 0 then
		return nil
	end
	local easiest, topSpeed, topStrength = list[1], 0, 0
	for _, species in list do
		local stats, best = Animals.stats(species), Animals.stats(easiest)
		if stats.speed + stats.strength < best.speed + best.strength then
			easiest = species
		end
		topSpeed, topStrength = math.max(topSpeed, stats.speed), math.max(topStrength, stats.strength)
	end
	local stats = Animals.stats(easiest)
	return { name = AnimalInfo.speciesName(easiest), speed = stats.speed, strength = stats.strength, topSpeed = topSpeed, topStrength = topStrength }
end

function ZoneNeeds.tooHard(zoneId: number, speed: number, strength: number): boolean
	local list = Animals.ZONES[zoneId] or {}
	for _, species in list do
		local stats = Animals.stats(species)
		if speed >= stats.speed and strength >= stats.strength then
			return false
		end
	end
	return #list > 0
end

return ZoneNeeds
