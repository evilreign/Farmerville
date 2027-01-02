--!strict
-- The animal index: which kinds of animal a player has caught, at which sizes,
-- and which of them in gold and diamond.
-- Pure tables with no Roblox services, used by the server (to record a catch)
-- and the client (to show the window, src/client/UI/IndexWindow.luau).
--
--   AnimalIndex.SECTIONS                          one per size, smallest first, then gold and diamond
--   AnimalIndex.shown(caught)                     -> the sections this player gets to see
--   AnimalIndex.sectionOf(2.3)                    -> "Big"
--   AnimalIndex.record(caught, "Horse_Bay", 2.3, "Gold")  a new catch: counts in Big and in Gold.
--                                                 Returns the refs of the cards it is the first on
--   AnimalIndex.cleanNew(raw, caught)             -> those refs from a save, without the ones that aren't real
--   AnimalIndex.split("Gold/Horse_Bay")           -> "Gold", "Horse_Bay": a ref is a section and a variant
--   AnimalIndex.count(caught, "Horse_Bay", "Big") -> how many were caught
--   AnimalIndex.cards(variants, section)          -> the cards on that section's page
--   AnimalIndex.inZones(variants, zones)          -> only those that live in a zone
--   AnimalIndex.group(variants, zones)            -> variants by species, in zone order
--
-- Nothing here lists animals or sizes: the sections follow
-- AnimalInfo.SIZE_CLASSES and Finishes.LIST, and the animals are whatever is imported
-- (Animals.list) and lives in a zone (AnimalIndex.inZones), so new ones show up in the index by themselves.

local AnimalInfo = require(script.Parent.AnimalInfo)
local Finishes = require(script.Parent.Config.Finishes)

local AnimalIndex = {}

-- Saved as PlayerData data.index: variant -> section id -> number caught.
export type Caught = { [string]: { [string]: number } }

-- Saved as PlayerData data.newIndex: the refs of what was found and not looked at yet.
export type Refs = { [string]: boolean }

export type Section = {
	id: string,
	name: string,
	above: number?, -- sizes over this; nil for the ordinary sizes
	finish: string?, -- "Gold" or "Diamond": any size of those
}

export type Card = {
	variant: string, -- the one to show
	variants: { string }, -- all it stands for: it is found if any of these was caught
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
AnimalIndex.SIZES = #AnimalIndex.SECTIONS -- the first this many are sizes
for i = #Finishes.LIST, 1, -1 do -- rarest first there
	local finish = Finishes.LIST[i]
	table.insert(AnimalIndex.SECTIONS, { id = finish.id, name = finish.name, finish = finish.id })
end

-- Gold and diamond each stay a secret until wild ones turn up, or this player has one.
function AnimalIndex.shown(caught: Caught): { Section }
	local out = {}
	for _, section in AnimalIndex.SECTIONS do
		local finish = Finishes.get(section.finish)
		local show = not finish or finish.wild
		for _, sections in caught do
			show = show or (sections[section.id] or 0) > 0
		end
		if show then
			table.insert(out, section)
		end
	end
	return out
end

function AnimalIndex.sectionOf(size: number): string
	local class = AnimalInfo.sizeClass(size)
	return if class then class.id else AnimalIndex.NORMAL
end

function AnimalIndex.count(caught: Caught, variant: string, section: string): number
	local sizes = caught[variant]
	return sizes and sizes[section] or 0
end

-- Whether any animal on this one's card in a section was caught: in gold and diamond
-- the colours that look the same share one (AnimalIndex.cards).
local function cardFound(caught: Caught, variant: string, section: string): boolean
	if AnimalIndex.count(caught, variant, section) > 0 then
		return true
	elseif not Finishes.get(section) then
		return false
	end
	local name = AnimalInfo.label(variant, 1, section)
	for other in caught do
		if AnimalIndex.count(caught, other, section) > 0 and AnimalInfo.label(other, 1, section) == name then
			return true
		end
	end
	return false
end

function AnimalIndex.record(caught: Caught, variant: string, size: number, finish: string?): { string }
	local first = {}
	local sections = { AnimalIndex.sectionOf(size) }
	local special = Finishes.clean(finish)
	if special then
		table.insert(sections, special)
	end
	for _, section in sections do
		if not cardFound(caught, variant, section) then
			table.insert(first, section .. "/" .. variant)
		end
		local sizes = caught[variant] or {}
		caught[variant] = sizes
		sizes[section] = (sizes[section] or 0) + 1
	end
	return first
end

function AnimalIndex.split(ref: any): (string?, string)
	if type(ref) ~= "string" then
		return nil, ""
	end
	local section, variant = string.match(ref, "^([^/]+)/(.+)$")
	return section, variant or ""
end

function AnimalIndex.cleanNew(raw: any, caught: Caught): Refs
	local out: Refs = {}
	for ref in if type(raw) == "table" then raw else {} do
		local section, variant = AnimalIndex.split(ref)
		if section and AnimalIndex.count(caught, variant, section) > 0 then
			out[ref] = true
		end
	end
	return out
end

-- Gold and diamond hide an animal's colour, so on those pages all the variants
-- that look and are called the same share a card. On the others each has its own.
-- A species held back from a finish (Finishes.HELD) has no card there.
function AnimalIndex.cards(variants: { string }, section: Section): { Card }
	local out: { Card } = {}
	local byName: { [string]: Card } = {}
	for _, variant in variants do
		if section.finish and not Finishes.allows(AnimalInfo.speciesOf(variant), section.finish) then
			continue
		end
		local name = if section.finish then AnimalInfo.label(variant, 1, section.finish) else variant
		local card = byName[name]
		if not card then
			card = { variant = variant, variants = {} }
			byName[name] = card
			table.insert(out, card)
		end
		table.insert(card.variants, variant)
	end
	return out
end

-- How many were caught of all a card stands for.
function AnimalIndex.countCard(caught: Caught, card: Card, section: string): number
	local n = 0
	for _, variant in card.variants do
		n += AnimalIndex.count(caught, variant, section)
	end
	return n
end

-- Marks every variant as caught in every section, keeping higher counts.
function AnimalIndex.fill(caught: Caught, variants: { string })
	for _, variant in variants do
		local sizes = caught[variant] or {}
		caught[variant] = sizes
		for _, section in AnimalIndex.SECTIONS do
			sizes[section.id] = math.max(sizes[section.id] or 0, 1)
		end
	end
end

-- The index these animals make. Nobody ever loses an animal they caught, so for
-- the ones a player owns this is all they have caught, by today's size classes.
function AnimalIndex.fromOwned(owned: { AnimalInfo.AnimalRecord }): Caught
	local out: Caught = {}
	for _, animal in owned do
		AnimalIndex.record(out, animal.variant, animal.size, animal.finish)
	end
	return out
end

-- A clean copy of a saved index. A save from before the index existed starts
-- with the animals the player owns. Any later save is taken as it is.
function AnimalIndex.clean(raw: any, owned: { AnimalInfo.AnimalRecord }): Caught
	if type(raw) ~= "table" then
		return AnimalIndex.fromOwned(owned)
	end
	local out: Caught = {}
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
-- in a bigger class than when it was caught, so it counts there too, and in its
-- finish's section. Nothing is
-- taken away, and a variant that isn't in the index stays out.
function AnimalIndex.addOwned(caught: Caught, owned: { AnimalInfo.AnimalRecord })
	for _, animal in owned do
		local sizes = caught[animal.variant]
		if sizes then
			local section = AnimalIndex.sectionOf(animal.size)
			sizes[section] = math.max(sizes[section] or 0, 1)
			local finish = Finishes.clean(animal.finish)
			if finish then
				sizes[finish] = math.max(sizes[finish] or 0, 1)
			end
		end
	end
end

-- The variants of species that live in a zone. The others can't be met yet.
function AnimalIndex.inZones(variants: { string }, zones: { { string } }): { string }
	local out = {}
	for _, variant in variants do
		local species = AnimalInfo.speciesOf(variant)
		for _, list in zones do
			if table.find(list, species) then
				table.insert(out, variant)
				break
			end
		end
	end
	return out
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
