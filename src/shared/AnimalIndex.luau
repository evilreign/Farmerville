--!strict
-- The animal index: which kinds of animal a player has caught, at which sizes.
-- Pure tables with no Roblox services, used by the server (to record a catch)
-- and the client (to show the window, src/client/UI/IndexWindow.luau).
--
--   AnimalIndex.SECTIONS                          one per size, smallest first
--   AnimalIndex.sectionOf(2.3)                    -> "Big"
--   AnimalIndex.record(caught, "Horse_Bay", 2.3)  a new catch
--   AnimalIndex.count(caught, "Horse_Bay", "Big") -> how many were caught
--   AnimalIndex.group(variants, zones)            -> variants by species, in zone order
--
-- Nothing here lists animals or sizes: the sections follow
-- AnimalInfo.SIZE_CLASSES, and the animals are whatever is imported
-- (Animals.list), so new ones show up in the index by themselves.

local AnimalInfo = require(script.Parent.AnimalInfo)

local AnimalIndex = {}

-- Saved as PlayerData data.index: variant -> section id -> number caught.
export type Caught = { [string]: { [string]: number } }

export type Section = {
	id: string,
	name: string,
	above: number?, -- sizes over this; nil for the ordinary sizes
}

export type SpeciesGroup = {
	species: string,
	zone: number?, -- nil when it doesn't live in any zone yet
	variants: { string },
}

AnimalIndex.NORMAL = "Normal"

AnimalIndex.SECTIONS = { { id = AnimalIndex.NORMAL, name = "Normal" } } :: { Section }
for i = #AnimalInfo.SIZE_CLASSES, 1, -1 do -- largest first there
	local class = AnimalInfo.SIZE_CLASSES[i]
	table.insert(AnimalIndex.SECTIONS, { id = class.id, name = class.name, above = class.above })
end

function AnimalIndex.sectionOf(size: number): string
	local class = AnimalInfo.sizeClass(size)
	return if class then class.id else AnimalIndex.NORMAL
end

function AnimalIndex.count(caught: Caught, variant: string, section: string): number
	local sizes = caught[variant]
	return sizes and sizes[section] or 0
end

function AnimalIndex.record(caught: Caught, variant: string, size: number)
	local sizes = caught[variant] or {}
	caught[variant] = sizes
	local section = AnimalIndex.sectionOf(size)
	sizes[section] = (sizes[section] or 0) + 1
end

-- Marks every variant as caught at every size, keeping higher counts.
function AnimalIndex.fill(caught: Caught, variants: { string })
	for _, variant in variants do
		local sizes = caught[variant] or {}
		caught[variant] = sizes
		for _, section in AnimalIndex.SECTIONS do
			sizes[section.id] = math.max(sizes[section.id] or 0, 1)
		end
	end
end

-- A clean copy of a saved index. A save from before the index existed starts
-- with the animals the player owns. Any later save is taken as it is, so an
-- index an admin has cleared stays clear.
function AnimalIndex.clean(raw: any, owned: { AnimalInfo.AnimalRecord }): Caught
	local out: Caught = {}
	if type(raw) ~= "table" then
		for _, animal in owned do
			AnimalIndex.record(out, animal.variant, animal.size)
		end
		return out
	end
	for variant, sizes in raw do
		if type(variant) ~= "string" or type(sizes) ~= "table" or not AnimalInfo.SPECIES[AnimalInfo.speciesOf(variant)] then
			continue
		end
		for _, section in AnimalIndex.SECTIONS do
			local n = sizes[section.id]
			if type(n) == "number" and n >= 1 and n < math.huge then
				local mine = out[variant] or {}
				out[variant] = mine
				mine[section.id] = math.floor(n)
			end
		end
	end
	return out
end

-- After a size class starts lower than it did: an animal the player owns can be
-- in a bigger class than when it was caught, so it counts there too. Nothing is
-- taken away, and a variant that isn't in the index stays out.
function AnimalIndex.addOwned(caught: Caught, owned: { AnimalInfo.AnimalRecord })
	for _, animal in owned do
		local sizes = caught[animal.variant]
		if sizes then
			local section = AnimalIndex.sectionOf(animal.size)
			sizes[section] = math.max(sizes[section] or 0, 1)
		end
	end
end

-- Variants grouped by species: zone by zone in the order `zones` lists them
-- (Animals.ZONES), then species without a zone, by name.
function AnimalIndex.group(variants: { string }, zones: { { string } }): { SpeciesGroup }
	local groups: { [string]: SpeciesGroup } = {}
	local order: { [string]: number } = {}
	local out: { SpeciesGroup } = {}
	for _, variant in variants do
		local species = AnimalInfo.speciesOf(variant)
		if not groups[species] then
			local new: SpeciesGroup = { species = species, zone = nil, variants = {} }
			groups[species] = new
			table.insert(out, new)
		end
		table.insert(groups[species].variants, variant)
	end
	for zone, list in zones do -- in any order: `zones` can have gaps
		for i, species in list do
			local group = groups[species]
			if group and not group.zone then
				group.zone = zone
				order[species] = zone * 1000 + i
			end
		end
	end
	for _, group in out do
		table.sort(group.variants)
	end
	table.sort(out, function(a, b)
		local oa, ob = order[a.species] or math.huge, order[b.species] or math.huge
		if oa ~= ob then
			return oa < ob
		end
		return a.species < b.species
	end)
	return out
end

return AnimalIndex
