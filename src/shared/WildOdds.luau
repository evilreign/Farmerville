--!strict
-- Which animal comes out in a World 1 zone, and how rare a find is.
--   WildOdds.pick(rng, zone)                  -> a variant's model, or nil
--   WildOdds.share(variant)                   -> 0..1: the share of its zone's animals that are this variant
--   WildOdds.chance(variant, size, finish)    -> 0..1: that, at least this big and in this finish
--   WildOdds.text(chance)                     -> "1 in 2,500"
-- A size counts as "this big or bigger", so an ordinary one costs nothing and every bit of size
-- makes a find rarer. An animal without a finish isn't counted as special either.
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

function WildOdds.share(variant: string): number
	local species = Animals.speciesOf(variant)
	for zone, list in Animals.ZONES do
		if table.find(list, species) then
			local choices, total = choicesOf(zone)
			for _, choice in choices do
				if choice.species == species then
					return choice.weight / total / #choice.list
				end
			end
		end
	end
	return 1
end

function WildOdds.chance(variant: string, size: number, finishId: string?): number
	local finish = Finishes.get(finishId)
	return WildOdds.share(variant) * AnimalInfo.chanceOfAtLeast(size) * (if finish then finish.chance else 1)
end

-- Two figures are plenty: 1 in 2,481 is "1 in 2,500".
function WildOdds.text(chance: number): string
	local oneIn = 1 / chance
	local step = 10 ^ math.max(math.floor(math.log10(oneIn)) - 1, 0)
	local s = string.format("%.0f", math.round(oneIn / step) * step)
	local found
	repeat
		s, found = string.gsub(s, "^(%d+)(%d%d%d)", "%1,%2")
	until found == 0
	return "1 in " .. s
end

return WildOdds
