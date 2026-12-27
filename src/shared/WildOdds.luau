--!strict
-- Which animal comes out in a World 1 zone, and how rare a find is.
--   WildOdds.pick(rng, zone)                  -> a variant's model, or nil
--   WildOdds.share(species)                   -> 0..1: its share of its zone's animals
--   WildOdds.chance(variant, size, finish)    -> 0..1: how many of its zone's animals are what players call it
--   WildOdds.text(chance)                     -> "1 in 2,481"
-- The odds are those of the words on the sign: a 3.46x brown zebra is "a Big Zebra", so they count
-- every Big zebra. Its coat and its exact size don't make it rarer: every animal has some coat and
-- some size, and counting those made ordinary finds look like one in a thousand.
local Animals = require(script.Parent.Animals)
local AnimalInfo = require(script.Parent.AnimalInfo)
local Finishes = require(script.Parent.Config.Finishes)

local WildOdds = {}

-- How often the species of a zone turn up, from its weakest to its strongest (Animals.ZONES).
WildOdds.WEIGHTS = { 10, 9, 7, 5, 3 }

type Choice = { species: string, list: { Model }, weight: number }

-- The species of a zone that have a model, and their weights added up.
local function choicesOf(zone: number): ({ Choice }, number)
	local choices: { Choice } = {}
	local total = 0
	for i, species in Animals.ZONES[zone] or {} do
		local list = Animals.list(species)
		if #list > 0 then
			local weight = WildOdds.WEIGHTS[math.min(i, #WildOdds.WEIGHTS)]
			table.insert(choices, { species = species, list = list, weight = weight })
			total += weight
		end
	end
	return choices, total
end

-- `rng` is a Random. Every variant of a species is as likely as the others.
function WildOdds.pick(rng: Random, zone: number): Model?
	local choices, total = choicesOf(zone)
	local roll = rng:NextNumber() * total
	for i, choice in choices do
		roll -= choice.weight
		if roll <= 0 or i == #choices then
			return choice.list[rng:NextInteger(1, #choice.list)]
		end
	end
	return nil
end

function WildOdds.share(species: string): number
	for zone, list in Animals.ZONES do
		if table.find(list, species) then
			local choices, total = choicesOf(zone)
			for _, choice in choices do
				if choice.species == species then
					return choice.weight / total
				end
			end
		end
	end
	return 1
end

-- The share of animals in the same size class: Big ones, but not Huge ones, for a Big one.
local function classShare(size: number): number
	local class = AnimalInfo.sizeClass(size)
	local bigger = 0 -- the share of all the classes above it
	for _, c in AnimalInfo.SIZE_CLASSES do -- largest first
		local share = AnimalInfo.chanceOfAtLeast(c.above + 0.01) -- sizes come in steps of 0.01
		if c == class then
			return share - bigger
		end
		bigger = share
	end
	return 1 - bigger
end

local function finishShare(id: string?): number
	local plain = 1
	for _, finish in Finishes.LIST do
		if finish.id == id then
			return finish.chance
		elseif finish.wild then
			plain -= finish.chance
		end
	end
	return plain
end

function WildOdds.chance(variant: string, size: number, finishId: string?): number
	return WildOdds.share(Animals.speciesOf(variant)) * classShare(size) * finishShare(finishId)
end

-- The exact number, to the nearest whole one: "1 in 24,694". Below 10 a tenth still matters: "1 in 3.8".
function WildOdds.text(chance: number): string
	local oneIn = 1 / chance
	local s = if oneIn < 9.95 then (string.gsub(string.format("%.1f", oneIn), "%.0$", "")) else string.format("%.0f", oneIn)
	local found
	repeat
		s, found = string.gsub(s, "^(%d+)(%d%d%d)", "%1,%2")
	until found == 0
	return "1 in " .. s
end

return WildOdds
